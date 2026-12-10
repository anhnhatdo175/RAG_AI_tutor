"""Generation contexts of the three LLM conditions (card P3-03).

Every condition uses the same prompt frame (``LLMGenerator`` with ``allow_new_task_generation``), the same target
skill and the same request; they differ only in what the prompt is given:

==== ==================================================== ================= ============================
cond retrieved_docs                                       learner_profile   target difficulty, reference
==== ==================================================== ================= ============================
C1   none ("no reference material")                       empty             level rule, no reference task
C2   top-k of ``bge_ce`` (Traditional RAG)                empty             level rule, no reference task
C3   top-k of the adaptive retriever (P2-06)              request profile   ZPD task selection (P2-07)
==== ==================================================== ================= ============================

*Level rule* (no learner model): the median ``difficulty`` of the skill's worked examples at the request's
``target_level`` (nearest level when that one is empty). *ZPD task selection*: the bank exercise of the skill whose
predicted success ``p_hat`` is closest to ``zpd_target`` (0.7), with the ``p_hat`` of ``lmsrag.retrieval.ltr``:
``sigmoid(logit M - logit(1 - e))``, ``e`` = the exercise's ``p_correct_hist`` (else ``1 - difficulty``). The
synthetic learners of P3-02 have no history, so the CF part of P2-07 has nothing to use; the request mastery is the
whole profile. The selected exercise becomes the reference task and sets the target difficulty, and its own chunk is
removed from the documents so the model cannot copy it.

A run config may name a bank review (``bank_review``, ``lmsrag.corpus.bank_review``): the bank of a skill then leaves
out the exercises reviewed as not practising it. H7 and H7 v2 ran without one. A skill left with no bank exercise
gives C3 no reference task: ``NoBankExercise``, which the service answers with ``needs_review``.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from lmsrag.corpus.bank_review import BankReview
from lmsrag.layer5_generation import GenerationContext

CONDITIONS = ("C1", "C2", "C3")


class NoBankExercise(ValueError):
    """The skill has no bank exercise (left after the bank review), so C3 has no reference task."""
DOC_FIELDS = ("doc_id", "chunk_id", "source", "skill_tag", "difficulty", "difficulty_level", "text")


@dataclass
class Corpus:
    """Worked-example chunks and the exercise bank of corpus v2, indexed by skill; ``review`` filters the bank."""

    worked: pd.DataFrame
    bank: pd.DataFrame
    review: BankReview | None = None

    def __post_init__(self) -> None:
        for name, frame in (("worked", self.worked), ("bank", self.bank)):
            missing = {"chunk_id", "skill_tags", "difficulty"} - set(frame.columns)
            if missing:
                raise ValueError(f"{name} is missing columns {sorted(missing)}")
        self._by_id = self.worked.set_index("chunk_id", drop=False)

    @classmethod
    def load(cls, chunks_path, bank_path, review_path=None) -> "Corpus":
        chunks = pd.read_json(chunks_path, lines=True, dtype={"chunk_id": str, "doc_id": str})
        worked = chunks[chunks["content_type"] == "worked_example"].sort_values("chunk_id").reset_index(drop=True)
        bank = pd.read_json(bank_path, lines=True, dtype={"chunk_id": str, "doc_id": str})
        review = BankReview.load(review_path) if review_path else None
        return cls(worked, bank.sort_values("chunk_id").reset_index(drop=True), review)

    def _of_skill(self, frame: pd.DataFrame, skill_tag: str) -> pd.DataFrame:
        return frame[frame["skill_tags"].map(lambda tags: skill_tag in tags)]

    def worked_of(self, skill_tag: str) -> pd.DataFrame:
        return self._of_skill(self.worked, skill_tag)

    def bank_of(self, skill_tag: str) -> pd.DataFrame:
        bank_skill = self._of_skill(self.bank, skill_tag)
        return self.review.keep_frame(bank_skill, skill_tag) if self.review is not None else bank_skill

    def doc(self, chunk_id: str, skill_tag: str) -> dict[str, Any]:
        """A retrieved chunk as the generator sees it; ``doc_id`` is the chunk id, so a citation names one chunk."""
        row = self._by_id.loc[str(chunk_id)]
        doc = {field: _plain(row[field]) for field in DOC_FIELDS if field in row.index}
        doc["source_doc_id"] = doc.get("doc_id")
        doc["doc_id"] = str(row["chunk_id"])
        doc["skill_tag"] = skill_tag  # the chunk was retrieved for this skill (one of its skill_tags)
        return doc


def _plain(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    return value


def level_difficulty(worked_skill: pd.DataFrame, level: int) -> float:
    """Median difficulty of the skill's worked examples at ``level`` (nearest non-empty level)."""
    if worked_skill.empty:
        raise ValueError("the skill has no worked examples")
    levels = worked_skill["difficulty_level"].astype(int)
    nearest = min(levels.unique(), key=lambda value: (abs(int(value) - int(level)), int(value)))
    return round(float(worked_skill.loc[levels == nearest, "difficulty"].median()), 4)


def p_hat(mastery: float, expected_correct: np.ndarray) -> np.ndarray:
    """Predicted success of ``lmsrag.retrieval.ltr.Featurizer``: sigmoid(logit M - logit(1 - e))."""
    m = float(np.clip(mastery, 0.02, 0.98))
    e = np.clip(np.asarray(expected_correct, dtype=float), 0.02, 0.98)
    return 1 / (1 + np.exp(-(math.log(m / (1 - m)) - np.log((1 - e) / e))))


def zpd_select(bank_skill: pd.DataFrame, mastery: float, target: float = 0.7) -> dict[str, Any]:
    """Bank exercise whose p_hat is closest to ``target``; ties go to the smaller chunk id."""
    if bank_skill.empty:
        raise ValueError("the skill has no bank exercise")
    hist = pd.to_numeric(bank_skill.get("p_correct_hist"), errors="coerce").to_numpy(dtype=float)
    expected = np.where(np.isnan(hist), 1 - bank_skill["difficulty"].to_numpy(dtype=float), hist)
    gap = np.abs(p_hat(mastery, expected) - target)
    order = sorted(range(len(gap)), key=lambda j: (round(float(gap[j]), 12), str(bank_skill["chunk_id"].iat[j])))
    row = bank_skill.iloc[order[0]]
    return {
        "item_id": str(row["chunk_id"]),
        "doc_id": str(row.get("doc_id", row["chunk_id"])),
        "skill_tag": None,  # filled by the caller with the request skill
        "mapping_status": "mapped",
        "difficulty": round(float(row["difficulty"]), 4),
        "statement": str(row.get("text", "")),
        "response_type": "numeric" if str(row.get("answer_type", "")) == "number" else "exact",
        "p_hat": round(float(p_hat(mastery, [expected[order[0]]])[0]), 4),
    }


def yardstick(bank_skill: pd.DataFrame, condition: str, target_difficulty: float,
              reference_item_id: str | None = None) -> dict[str, Any] | None:
    """H7d (v2): the bank exercise that stands for the requested difficulty of a record, rated by the same judge as
    the generated task. C3: its reference task (the prompt showed it). C1, C2: the skill's bank exercise whose
    ``difficulty`` is closest to the target (ties: smaller chunk id); the prompt did not show it."""
    if bank_skill.empty:
        return None
    ids = bank_skill["chunk_id"].astype(str)
    if condition == "C3" and reference_item_id is not None and (ids == str(reference_item_id)).any():
        row = bank_skill[ids == str(reference_item_id)].iloc[0]
    else:
        gap = (bank_skill["difficulty"].astype(float) - float(target_difficulty)).abs().round(12)
        row = bank_skill.assign(_gap=gap.to_numpy(), _id=ids.to_numpy()).sort_values(["_gap", "_id"]).iloc[0]
    level = row.get("difficulty_level")
    return {"item_id": str(row["chunk_id"]), "difficulty": round(float(row["difficulty"]), 4),
            "difficulty_level": int(level) if level is not None and not pd.isna(level) else None,
            "text": str(row.get("text", ""))}


def build_context(
    request: dict[str, Any],
    condition: str,
    corpus: Corpus,
    runs: dict[str, dict[str, list[str]]],
    *,
    top_k: int = 5,
    zpd_target: float = 0.7,
    language: str = "en",
    max_steps: int = 4,
) -> tuple[GenerationContext, dict[str, Any]]:
    """The generation context of ``request`` under ``condition`` and a record of what went into it.

    ``runs`` maps a condition to ``{request_id: [chunk_id, ...]}`` (rank order), read from the retrieval runs.
    """
    if condition not in CONDITIONS:
        raise ValueError(f"condition must be one of {CONDITIONS}")
    skill = request["skill_tag"]
    mode = request["mode"]
    worked_skill = corpus.worked_of(skill)
    docs: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []
    profile: dict[str, Any] = {}
    constraints: dict[str, Any] = {
        "mode": mode,
        "target_skill": skill,
        "language": language,
        "allow_new_task_generation": True,
        "max_steps": max_steps,
        # retrieval keeps only chunks of the request's skill (pool_runs.candidates), so a refusal is always a model
        # error here (pilots 3-6: C2 Socratic refused 3-4 of 20); every condition must produce a task. The service
        # does not set it, so it can still refuse when its documents do not support the skill.
        "require_task": True,
    }
    if condition == "C1":
        constraints["reference_material"] = "none"
    else:
        ranked = runs.get(condition, {}).get(request["request_id"])
        if not ranked:
            raise ValueError(f"no retrieval run for {request['request_id']} under {condition}")
        docs_pool = [corpus.doc(chunk_id, skill) for chunk_id in ranked]
    if condition == "C3":
        profile = dict(request["learner_profile"])
        bank_skill = corpus.bank_of(skill)
        if bank_skill.empty:
            reviewed = " after the bank review" if corpus.review is not None else ""
            raise NoBankExercise(f"{skill} has no bank exercise{reviewed}: no reference task")
        selected = zpd_select(bank_skill, float(request["mastery"]), zpd_target)
        selected["skill_tag"] = skill
        candidates = [{key: value for key, value in selected.items() if key != "p_hat"}]
        target_difficulty = selected["difficulty"]
        docs = [doc for doc in docs_pool if doc.get("source_doc_id") != selected["doc_id"]][:top_k]
    else:
        target_difficulty = level_difficulty(worked_skill, int(request["target_level"]))
        if condition == "C2":
            docs = docs_pool[:top_k]
    constraints["target_difficulty"] = target_difficulty
    context = GenerationContext(
        retrieved_docs=docs, candidate_tasks=candidates, learner_profile=profile, constraints=constraints,
    )
    record = {
        "target_difficulty": target_difficulty,
        "doc_ids": [doc["doc_id"] for doc in docs],
        "reference_item_id": candidates[0]["item_id"] if candidates else None,
        "reference_p_hat": selected["p_hat"] if condition == "C3" else None,
    }
    return context, record
