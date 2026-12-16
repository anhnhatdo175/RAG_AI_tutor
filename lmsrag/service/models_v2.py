"""Serving models v2 (``final-config``) for the Moodle REST service.

The service started (P3-05) on the v1 pipeline: an LSA index of 3,117 chunks, the v1 exercise bank and the hybrid
score of Layer 4. Since the switch it serves the models the report evaluates, frozen after Mốc B:

====================  ===========================================================================================
content               corpus v2 (P1-04): worked examples and hint steps; exercise bank v2 (Khan, GSM8K)
retrieval (Layer 3)   ``adaptive_old`` without CF (``reports/FINAL_CONFIG.md``; the best system on gold-v1): BGE
                      dense top 50 of the skill's worked examples, cross-encoder, then
                      ``(1 - beta) * minmax(CE) + beta * profile * zpd_score(difficulty - mastery)``, exactly
                      ``pool_runs.adaptive_old_scores``; profile = BGE centroid of the skill's worked examples, as
                      on the gold set. It is the service's only retriever: the ``final-config`` LTR ranker that
                      condition C3 used stays in the experiments (Phụ lục D)
mastery (Layer 1, 6)  EMA started at the skill prior, the P2-03 choice on Junyi (the log whose exercises are the
                      corpus' Khan templates). The per-skill alphas of ``ema_skill`` belong to Junyi exercises, so
                      the canonical skills of the service use its global alpha
p_hat, ZPD (Layer 4)  item-aware calibrated EMA ``p_hat(u, i)`` (P2-03 ``+item``) and the ZPD band of P2-04;
                      tasks are ordered by ``|p_hat - 0.7|``, the ZPD task selection of condition C3 (P3-03). A
                      skill's bank leaves out the exercises the bank review found off-skill
                      (``lmsrag.corpus.bank_review``, ``lmsrag/data/mappings/bank_skill_review.csv``)
generation (Layer 5)  the same ``LLMGenerator``; its documents are the top 5 of the retriever without the
                      reference exercise's own document, and each cites one chunk (as condition C3)
class flow            ``lmsrag.service.flow`` (C6b): a generation round per session for the class, groups by d*,
                      requests only at levels the generator's measured curve reaches; the class pool is the skill's
                      gradable bank plus the approved generated tasks; a generated task's difficulty moves with
                      every graded answer (item-side Elo)
====================  ===========================================================================================

``python -m lmsrag.service.models_v2 build`` writes ``<v2>/models/service_v2.json`` from the P2-03 and P2-04 tables
and the Junyi history (skill priors), and ``<v2>/models/service_v2_bge.npz`` (BGE vectors of the worked examples),
with a hash of every input. The service refuses to start when the corpus, the bank or the vectors no longer match
that file. ``SERVICE_MODELS=v1`` keeps the old pipeline.

    python -m lmsrag.service.models_v2 build
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Callable, Iterable

import numpy as np
import pandas as pd

from lmsrag import config
from lmsrag.application import LearningActivity, NoLearningContentError, split_generation
from lmsrag.corpus.bank_review import REVIEW_PATH, BankReview
from lmsrag.layer1_data.learner_state import LearnerState
from lmsrag.layer5_generation import GenerationContext, LLMGenerator
from lmsrag.layer6_feedback import FeedbackLoop

SERVING_FILE = "service_v2.json"
VECTORS_FILE = "service_v2_bge.npz"
RETRIEVER = "adaptive_old"  # reports/FINAL_CONFIG.md: Adaptive-Linear without CF
CANDIDATE_K = 50          # dense candidates the cross-encoder reranks (pool_runs --candidate-k, gold runs)
CHOICES_TABLE = "b1_variants_choices_junyi2015.json"
ZPD_TABLE = "b2_zpd_choice_junyi2015.json"
ZPD_TARGET = 0.7          # lmsrag.mastery.zpd.TARGET, the middle of the band
NEUTRAL_PRIOR = 0.5       # a skill without Junyi history
DOCUMENTS = 5             # generation documents, as in condition C3
DIFFICULTY_WINDOW = 0.10  # a reference exercise lies this close to the teacher's difficulty (as in v1)
SUBJECT = "Mathematics"
GRADE = "all"             # corpus v2 has no school grade
E_CLIP = (0.02, 0.98)


def v2_dir() -> Path:
    return Path(os.getenv("SERVICE_V2_DIR", str(config.ART / "v2")))


def _sha16(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()[:16]


def _logit(p: float) -> float:
    p = min(max(float(p), 1e-4), 1 - 1e-4)
    return math.log(p / (1 - p))


def _sigmoid(z: float) -> float:
    return 1.0 / (1.0 + math.exp(-z))


def _finite(value: Any) -> bool:
    return not isinstance(value, bool) and isinstance(value, (int, float)) and math.isfinite(value)


def expected_correct(p_correct_hist: Any, difficulty: float) -> float:
    """``e_i``: history success rate of the exercise's template, else ``1 - difficulty`` (rule of ltr and C3)."""
    e = float(p_correct_hist) if _finite(p_correct_hist) else 1.0 - float(difficulty)
    return min(max(e, E_CLIP[0]), E_CLIP[1])


def calibrated_p_hat(mastery: float, attempts: int, expected: float, coef: Iterable[float]) -> float:
    """P2-03 ``+item``: logistic on [logit M, logit e_i, log1p n, se], se = sqrt(M (1 - M) / (n + 1))."""
    c0, c_m, c_e, c_n, c_se = (float(value) for value in coef)
    se = math.sqrt(mastery * (1 - mastery) / (attempts + 1))
    return _sigmoid(c0 + c_m * _logit(mastery) + c_e * _logit(expected) + c_n * math.log1p(attempts) + c_se * se)


def zpd_fit(p_hat: float, target: float = ZPD_TARGET) -> float:
    """1 at ``p_hat == target``, 0 at the farthest end of [0, 1]."""
    return 1.0 - abs(p_hat - target) / max(target, 1.0 - target)


def scaffolding_target(mastery: float, item_difficulty: float) -> float:
    """Target difficulty of a comparison worked example for a learner stuck on an exercise.

    A weaker learner (``mastery < item_difficulty``) gets a simpler analogous example to scaffold
    transfer; a stronger learner gets a matched-level analogy rather than a harder problem.
    """
    m = min(max(float(mastery), 0.0), 1.0)
    d = min(max(float(item_difficulty), 0.0), 1.0)
    blended = min(max(0.55 * d + 0.45 * m, 0.05), 0.95)
    return min(d, blended)


def scaffolding_fit(
    difficulty: np.ndarray,
    mastery: float,
    item_difficulty: float,
    *,
    sigma: float = 0.25,
) -> np.ndarray:
    """Smooth [0, 1] fit around ``scaffolding_target``, penalising examples much harder than the task."""
    target = scaffolding_target(mastery, item_difficulty)
    diff = np.asarray(difficulty, dtype="float64")
    fit = np.exp(-0.5 * ((diff - target) / sigma) ** 2)
    too_hard = diff > float(item_difficulty) + 0.15
    return np.where(too_hard, 0.75 * fit, fit)


def tutor_adaptive_scores(
    sim: np.ndarray,
    ce: np.ndarray,
    difficulty: np.ndarray,
    mastery: float,
    item_difficulty: float,
    *,
    scaff_weight: float = 0.50,
) -> np.ndarray:
    """Relevance-first adaptive score for Socratic comparison examples.

    Combines scale-invariant BGE cosine similarity with standardised cross-encoder ranking (working
    uniformly on both Khan formulas and GSM8K word problems), then modulates multiplicatively by
    ``scaffolding_fit`` so an off-topic example can never outrank a genuine analogy via difficulty alone.
    """
    sim_arr = np.asarray(sim, dtype="float64")
    ce_arr = np.asarray(ce, dtype="float64")
    sim_norm = np.clip((sim_arr - 0.50) / 0.35, 0.0, 1.0)
    ce_std = max(float(ce_arr.std()), 1.0) if len(ce_arr) > 1 else 1.0
    ce_z = np.clip((ce_arr - float(ce_arr.mean())) / ce_std, -6.0, 6.0)
    ce_norm = 1.0 / (1.0 + np.exp(-ce_z))
    relevance = 0.50 * sim_norm + 0.50 * ce_norm
    fit = scaffolding_fit(difficulty, mastery, item_difficulty)
    return relevance * ((1.0 - scaff_weight) + scaff_weight * fit)


def zpd_band(p_hat: float, lo: float, hi: float) -> str:
    """Label of a predicted success for the plugin. ``in`` is the P2-04 band; the outer cut points only name how far
    outside it a task lies (above the band: ``near`` then ``easy``; below: ``stretch`` then ``hard``)."""
    if lo <= p_hat <= hi:
        return "in"
    if p_hat > hi:
        return "near" if p_hat <= hi + 0.10 else "easy"
    return "stretch" if p_hat >= lo - 0.15 else "hard"


# ---------------------------------------------------------------- frozen parameters
@dataclass(frozen=True)
class ServingParams:
    alpha: float
    coef: tuple[float, ...]
    lo: float
    hi: float
    target: float
    priors: dict[str, float]
    data_seed: int
    files: dict[str, str]
    built_at: str

    @classmethod
    def load(cls, path: Path) -> "ServingParams":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if raw.get("version") != "v2":
            raise ValueError(f"{path} is not a v2 serving file")
        return cls(
            alpha=float(raw["mastery"]["alpha"]),
            coef=tuple(float(value) for value in raw["mastery"]["item_coef"]),
            lo=float(raw["zpd"]["lo"]),
            hi=float(raw["zpd"]["hi"]),
            target=float(raw["zpd"]["target"]),
            priors={str(key): float(value) for key, value in raw["skill_prior"].items()},
            data_seed=int(raw["data_seed"]),
            files=dict(raw["files"]),
            built_at=str(raw["built_at"]),
        )

    def prior(self, skill_tag: str) -> float:
        return self.priors.get(str(skill_tag), NEUTRAL_PRIOR)


def worked_examples(chunks: pd.DataFrame) -> pd.DataFrame:
    """The worked examples of the corpus in ``chunk_id`` order: the candidate list of every retriever."""
    frame = chunks.copy()
    frame["chunk_id"] = frame["chunk_id"].astype(str)
    return frame[frame["content_type"] == "worked_example"].sort_values("chunk_id").reset_index(drop=True)


def build_vectors(corpus_path: Path, target: Path, encoder: Any | None = None) -> Path:
    """BGE vectors (L2-normalised) of the worked examples, saved with their chunk ids."""
    if encoder is None:
        from lmsrag.retrieval.pool_runs import BGE_MODEL
        from lmsrag.embedder import BgeEmbedder

        encoder = BgeEmbedder(BGE_MODEL)
    worked = worked_examples(pd.DataFrame(_read_jsonl(corpus_path)))
    vectors = np.asarray(encoder.encode(worked["text"].tolist()), dtype="float32")
    if vectors.shape[0] != len(worked) or not np.isfinite(vectors).all():
        raise ValueError("the encoder must return one finite vector per worked example")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as handle:
        np.savez(handle, chunk_ids=worked["chunk_id"].to_numpy(dtype=str), vectors=vectors)
    return target


def build(out_dir: Path | None = None, tables: Path | None = None, data_config: Path | None = None,
          encoder: Any | None = None) -> Path:
    """Write ``<out_dir>/models/service_v2.json`` and the BGE vectors (see the module docstring). ``encoder``
    stands in for BGE in tests."""
    from lmsrag.datasets.build import load_config

    out_dir = Path(out_dir or v2_dir())
    tables = Path(tables or config.REPO / "reports" / "tables")
    data_config = Path(data_config or config.REPO / "configs" / "data.yaml")
    choices_path, zpd_path = tables / CHOICES_TABLE, tables / ZPD_TABLE
    junyi_path = out_dir / "interactions_junyi2015.parquet"
    inputs = {
        "corpus": out_dir / "corpus_chunks.jsonl",
        "bank": out_dir / "exercise_bank_v2.jsonl",
    }
    missing = [str(path) for path in [choices_path, zpd_path, junyi_path, *inputs.values()] if not path.is_file()]
    if missing:
        raise FileNotFoundError("missing inputs of the v2 serving file: " + ", ".join(missing))
    inputs["bge_vectors"] = build_vectors(inputs["corpus"], out_dir / "models" / VECTORS_FILE, encoder)

    choices = json.loads(choices_path.read_text(encoding="utf-8"))
    best = choices["best_raw"]
    if best == "ema_skill":
        alpha = float(choices["ema_skill"]["fallback_alpha"])
    elif "alpha" in choices.get(best, {}):
        alpha = float(choices[best]["alpha"])
    else:
        raise ValueError(f"the service serves fixed-alpha EMA variants, not {best!r}")
    zpd = json.loads(zpd_path.read_text(encoding="utf-8"))
    if zpd.get("p_hat_model") != f"{best}+item":
        raise ValueError(f"the ZPD band was chosen for {zpd.get('p_hat_model')!r}, not {best}+item")

    junyi = pd.read_parquet(junyi_path, columns=["split", "skill_tag", "correct"])
    history = junyi[junyi["split"] == "history"]
    canonical = history[history["skill_tag"].notna() & ~history["skill_tag"].astype(str).str.startswith("junyi:")]
    priors = canonical.groupby("skill_tag")["correct"].mean()

    payload = {
        "version": "v2",
        "built_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "data_seed": int(load_config(data_config)["data_seed"]),
        "mastery": {
            "rule": f"EMA started at the skill prior; alpha of {best} on junyi2015 (global alpha for canonical skills)",
            "alpha": alpha,
            "item_coef": [float(value) for value in choices["item_coef(intercept,logitM,logit_e,log1p_n,se)"]],
            "item_coef_order": ["intercept", "logit_M", "logit_e", "log1p_n", "se"],
        },
        "zpd": {"lo": float(zpd["lo"]), "hi": float(zpd["hi"]), "target": ZPD_TARGET, "p_hat_model": zpd["p_hat_model"]},
        "retrieval": {"method": RETRIEVER, "beta": config.RAG_PROFILE_WEIGHT, "cf": "none",
                      "candidate_k": CANDIDATE_K, "profile": "BGE centroid of the skill's worked examples"},
        "skill_prior": {str(key): round(float(value), 4) for key, value in priors.sort_index().items()},
        "files": {name: _sha16(path) for name, path in inputs.items()},
        "sources": {
            CHOICES_TABLE: _sha16(choices_path),
            ZPD_TABLE: _sha16(zpd_path),
            "interactions_junyi2015.parquet": _sha16(junyi_path),
        },
    }
    target = out_dir / "models" / SERVING_FILE
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=1, ensure_ascii=False), encoding="utf-8")
    return target


# ---------------------------------------------------------------- content
def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


class V2Content:
    """Corpus v2 chunks and the exercise bank in the shapes the service engine reads."""

    def __init__(self, chunks: list[dict[str, Any]], bank: list[dict[str, Any]], review: BankReview | None = None):
        self.frame = pd.DataFrame(chunks)
        self.frame["chunk_id"] = self.frame["chunk_id"].astype(str)
        self.worked = worked_examples(self.frame)
        # Engine view: every chunk, JSON-safe (nulls stay None).
        self.meta = [{**chunk, "chunk_id": str(chunk["chunk_id"]), "doc_id": str(chunk["doc_id"])} for chunk in chunks]
        # Keys are document ids (every chunk of the document: where a bank exercise comes from) and chunk ids
        # (that chunk alone: a generated task cites the single chunks it was given, as in condition C3).
        self.chunk_ids_by_doc: dict[str, list[int]] = {}
        for index, chunk in enumerate(self.meta):
            self.chunk_ids_by_doc.setdefault(chunk["doc_id"], []).append(index)
            self.chunk_ids_by_doc[chunk["chunk_id"]] = [index]
        self.family_docs: dict[str, set[str]] = {}
        for row in self.meta:
            if row.get("khan_slug"):
                self.family_docs.setdefault(row["khan_slug"], set()).add(row["doc_id"])
        self.meta_by_chunk = {chunk["chunk_id"]: chunk for chunk in self.meta}
        # One bank entry per (exercise, skill tag), like Corpus.bank_of in the LLM evaluation, without the (exercise,
        # skill) pairs the bank review drops.
        review = review or BankReview()
        self.bank = [
            {
                "item_id": str(item["chunk_id"]),
                "doc_id": str(item["doc_id"]),
                "subject": SUBJECT,
                "grade": GRADE,
                "skill_tag": str(tag),
                "mapping_status": "mapped",
                "difficulty": float(item["difficulty"]),
                "difficulty_level": int(item["difficulty_level"]),
                "p_correct_hist": item.get("p_correct_hist") if _finite(item.get("p_correct_hist")) else None,
                "statement": str(item.get("text", "")),
                "response_type": "numeric" if str(item.get("answer_type", "")) == "number" else "exact",
                "gold_answer": item.get("answer"),
                "source": str(item.get("source", "")),
            }
            for item in bank
            for tag in (item.get("skill_tags") or [item["skill_tag"]])
            if not review.drops(tag, item["chunk_id"], item.get("khan_slug"), item.get("problem_type"))
        ]

    @classmethod
    def load(cls, corpus_path: Path, bank_path: Path, review_path: Path | None = REVIEW_PATH) -> "V2Content":
        review = BankReview.load(review_path) if review_path is not None else None
        return cls(_read_jsonl(corpus_path), _read_jsonl(bank_path), review)


# ---------------------------------------------------------------- Layer 3
class AdaptiveOldRetriever:
    """``adaptive_old`` without CF over the worked examples of one skill, exactly as the gold run
    (``pool_runs.run_dense``): BGE dense top ``CANDIDATE_K`` (ties by chunk_id), cross-encoder logits, score
    ``pool_runs.adaptive_old_scores`` with the BGE centroid of the skill's worked examples as profile, ordered by score
    then chunk_id. ``encoder`` needs ``encode_queries``, ``reranker`` needs ``score`` (BGE and the cross-encoder in
    service; fakes in tests)."""

    def __init__(self, content: V2Content, vectors: np.ndarray, encoder: Any, reranker: Any,
                 candidate_k: int = CANDIDATE_K):
        from lmsrag.layer3_retrieval.query import QueryRewriter
        from lmsrag.retrieval import pool_runs

        self._score = pool_runs.adaptive_old_scores
        self.rewriter = QueryRewriter()
        self.worked = content.worked
        self.vectors = np.asarray(vectors, dtype="float32")
        if self.vectors.shape[0] != len(self.worked):
            raise ValueError("one vector per worked example is required")
        self.encoder, self.reranker, self.candidate_k = encoder, reranker, int(candidate_k)
        self._tags = self.worked["skill_tags"].map(set)
        self._ids = self.worked["chunk_id"].astype(str).to_numpy()
        self._docs = self.worked["doc_id"].astype(str).to_numpy()
        self._texts = self.worked["text"].astype(str).tolist()
        self._diff = self.worked["difficulty"].to_numpy(dtype="float64")
        self._slugs = [
            None if pd.isna(v) or not str(v).strip() else str(v).strip()
            for v in self.worked.get("khan_slug", pd.Series([None] * len(self.worked)))
        ]
        # Khan long-division ASCII/TeX art uses many \LARGE layout cells that confuse the LLM.
        self._visual_noise = np.asarray([t.count("\\LARGE") >= 5 for t in self._texts], dtype=bool)
        self._candidates: dict[str, np.ndarray] = {}
        self._profiles: dict[str, np.ndarray] = {}

    def candidates(self, skill_tag: str) -> np.ndarray:
        if skill_tag not in self._candidates:
            idx = np.flatnonzero(self._tags.map(lambda tags: skill_tag in tags).to_numpy())
            self._candidates[skill_tag] = idx
            if len(idx):
                centroid = self.vectors[idx].mean(0)
                self._profiles[skill_tag] = centroid / max(float(np.linalg.norm(centroid)), 1e-12)
        return self._candidates[skill_tag]

    @staticmethod
    def query(skill_tag: str, mastery: float, level: int) -> str:
        """The gold query form (``labels.gold_queries.TEMPLATE``) for a skill, a mastery and a level."""
        from lmsrag.labels.gold_queries import TEMPLATE

        return TEMPLATE.format(mastery=round(float(mastery), 2), skill=skill_tag.replace("-", " "), level=int(level))

    def query_mastery(self, level: int, expected: float, target: float = ZPD_TARGET) -> float:
        """Mastery of the synthetic learner of a teacher's request: the middle of the mastery range that the gold
        rule ``rubric.target_level`` maps to ``level``, so the request reads like a gold query."""
        return min(max((int(level) - 1) / 5.0, E_CLIP[0]), E_CLIP[1])

    def retrieve(self, skill_tag: str, mastery: float, level: int, *, exclude_doc_ids: Iterable[str] = (),
                 k: int = DOCUMENTS, support_query: str = "", problem: str = "",
                 adaptive: bool = True, item_difficulty: float | None = None,
                 diversify: bool = True, min_sim: float = 0.52) -> list[tuple[str, float]]:
        """``(chunk_id, score)`` of the ``k`` best worked examples, excluded documents dropped after ranking.

        When ``problem`` is empty, runs ``adaptive_old`` verbatim (reproducing the gold-v1 run).
        When ``problem`` is given (Socratic bank tutoring), filters excluded/noisy chunks up front and,
        with ``adaptive=True``, ranks by ``tutor_adaptive_scores`` with a relevance floor (``min_sim``)
        and greedy family diversification (at most one example per Khan slug and near-duplicate cap).
        """
        idx = self.candidates(skill_tag)
        if not len(idx):
            return []
        if not problem:
            text = self.rewriter.rewrite(self.query(skill_tag, mastery, level))
            qvec = np.asarray(self.encoder.encode_queries([text]), dtype="float32")[0]
            sim = self.vectors[idx] @ qvec
            keep = idx[sorted(range(len(idx)), key=lambda j: (-float(sim[j]), self._ids[idx[j]]))[:self.candidate_k]]
            ce = np.asarray(self.reranker.score(text, [self._texts[i] for i in keep]), dtype="float64")
            if ce.shape != (len(keep),) or not np.isfinite(ce).all():
                raise ValueError("the reranker must return one finite score per candidate")
            scores = (self._score(ce, self.vectors[keep] @ self._profiles[skill_tag], self._diff[keep], float(mastery))
                      if adaptive else ce)
            order = sorted(range(len(keep)), key=lambda j: (-float(scores[j]), self._ids[keep[j]]))
            excluded = {str(doc) for doc in exclude_doc_ids}
            hits = []
            for j in order:
                if self._docs[keep[j]] in excluded:
                    continue
                hits.append((str(self._ids[keep[j]]), float(scores[j])))
                if len(hits) == k:
                    break
            return hits

        # Step-aware Socratic tutoring mode (problem is given).
        excluded = {str(doc) for doc in exclude_doc_ids}
        idx = np.asarray([i for i in idx if self._docs[i] not in excluded and not self._visual_noise[i]], dtype=int)
        if not len(idx):
            return []
        skill_words = skill_tag.replace("-", " ").replace(":", " ").replace("_", " ")
        support = " ".join(support_query.split())
        if adaptive and support:
            text = self.rewriter.rewrite(f"{skill_words}. {support}. {problem}")
        else:
            text = self.rewriter.rewrite(f"{skill_words}. {problem}")
        qvec = np.asarray(self.encoder.encode_queries([text]), dtype="float32")[0]
        sim_all = self.vectors[idx] @ qvec
        top_pos = sorted(range(len(idx)), key=lambda j: (-float(sim_all[j]), self._ids[idx[j]]))[:self.candidate_k]
        keep = idx[top_pos]
        sim_keep = np.asarray(sim_all[top_pos], dtype="float64")
        ce = np.asarray(self.reranker.score(text, [self._texts[i] for i in keep]), dtype="float64")
        if ce.shape != (len(keep),) or not np.isfinite(ce).all():
            raise ValueError("the reranker must return one finite score per candidate")
        if adaptive:
            item_diff = (float(item_difficulty) if item_difficulty is not None
                         else min(max((int(level) - 0.5) / 5.0, 0.05), 0.95))
            scores = tutor_adaptive_scores(sim_keep, ce, self._diff[keep], float(mastery), item_diff)
        else:
            scores = ce
        order = sorted(range(len(keep)), key=lambda j: (-float(scores[j]), self._ids[keep[j]]))
        if adaptive:
            # Relevance gate: refuse off-topic examples instead of polluting the tutor prompt.
            order = [j for j in order if float(sim_keep[j]) >= float(min_sim)]
        if not order:
            return []
        if not (adaptive and diversify):
            return [(str(self._ids[keep[j]]), float(scores[j])) for j in order[:k]]

        # Greedy diversification: at most one example per Khan slug and no near-duplicate vectors.
        dedup_vectors = self.vectors.shape[1] >= 64
        picked: list[int] = []
        seen_slugs: set[str] = set()
        seen_docs: set[str] = set()

        def is_near_dup(row_idx: int, threshold: float) -> bool:
            if not dedup_vectors or not picked:
                return False
            sims = self.vectors[picked] @ self.vectors[row_idx]
            return bool(np.max(sims) >= threshold)

        for j in order:
            row_idx = int(keep[j])
            doc = str(self._docs[row_idx])
            slug = self._slugs[row_idx]
            if doc in seen_docs or (slug is not None and slug in seen_slugs) or is_near_dup(row_idx, 0.92):
                continue
            picked.append(row_idx)
            seen_docs.add(doc)
            if slug is not None:
                seen_slugs.add(slug)
            if len(picked) == k:
                break

        # Narrow skills (only 1 other Khan slug left): allow up to 2 structurally distinct examples, never clones.
        if len(picked) < min(k, 2):
            for j in order:
                row_idx = int(keep[j])
                doc = str(self._docs[row_idx])
                if doc in seen_docs or is_near_dup(row_idx, 0.96):
                    continue
                picked.append(row_idx)
                seen_docs.add(doc)
                if len(picked) == min(k, 2):
                    break

        score_by_row = {int(keep[j]): float(scores[j]) for j in order}
        return [(str(self._ids[row_idx]), score_by_row[row_idx]) for row_idx in picked]


def load_vectors(path: Path, content: V2Content) -> np.ndarray:
    with np.load(path, allow_pickle=False) as data:
        ids, vectors = data["chunk_ids"].astype(str), data["vectors"]
    if not np.array_equal(ids, content.worked["chunk_id"].astype(str).to_numpy()):
        raise RuntimeError(f"{path.name} does not list the corpus' worked examples; rebuild the serving file")
    return vectors


# ---------------------------------------------------------------- Layer 4
class V2Recommender:
    """Orders bank exercises and course tasks by the calibrated p_hat's distance from the ZPD target."""

    def __init__(self, content: V2Content, params: ServingParams):
        self.store = SimpleNamespace(meta=content.meta)
        self.chunk_ids_by_doc = content.chunk_ids_by_doc
        self.exercise_bank = content.bank
        self.params = params

    def mastery(self, state: LearnerState, skill_tag: str) -> tuple[float, int, str]:
        attempts = int(state.canonical_attempts.get(skill_tag, 0))
        if skill_tag in state.canonical_M:
            return float(state.canonical_M[skill_tag]), attempts, "canonical_skill_ema"
        return self.params.prior(skill_tag), attempts, "skill_prior"

    def _score(self, state: LearnerState, skill_tag: str, difficulty: float, expected: float) -> dict[str, Any]:
        mastery, attempts, source = self.mastery(state, skill_tag)
        p_hat = calibrated_p_hat(mastery, attempts, expected, self.params.coef)
        fit = zpd_fit(p_hat, self.params.target)
        return {
            "mastery": mastery,
            "mastery_source": source,
            "attempts": attempts,
            "delta": float(difficulty) - mastery,
            "expected_correct": expected,
            "cf_predicted_success": p_hat,  # the engine's name for p_hat
            "zpd_score": fit,
            "zpd_band": zpd_band(p_hat, self.params.lo, self.params.hi),
            "cf_score": None,
            "semantic_score": None,
            "profile_score": None,
            "ranking_score": fit,
        }

    def recommend(self, *, user_id: int, state: LearnerState, query_vector: Any, target_subject: str,
                  target_grade: str, target_skill: str, top_k: int) -> list[dict[str, Any]]:
        """Unseen bank exercises of the skill, closest predicted success to the target first. ``query_vector`` is
        unused: v2 ranks by the learner model alone (C3 picks its reference task the same way)."""
        seen = set(map(str, state.seen))
        rows = [
            {**item, **self._score(state, target_skill, item["difficulty"],
                                   expected_correct(item.get("p_correct_hist"), item["difficulty"]))}
            for item in self.exercise_bank
            if item["skill_tag"] == target_skill and item["subject"] == target_subject
            and str(item["grade"]) == str(target_grade) and item["item_id"] not in seen
        ]
        rows.sort(key=lambda row: (-row["ranking_score"], row["item_id"]))
        return rows[:top_k]

    def score_items(self, *, user_id: int, state: LearnerState, query_vector: Any, target_skill: str,
                    items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Course tasks of one skill (the class pool). A bank exercise reads its template's history success rate,
        as ``recommend`` does; a generated task has no answer history, so ``e_i = 1 - difficulty``, where the
        difficulty is the system's current one (the engine passes the item-side estimate)."""
        rows = [
            {**item, **self._score(state, target_skill, item["difficulty"],
                                   expected_correct(item.get("p_correct_hist"), item["difficulty"]))}
            for item in items
        ]
        rows.sort(key=lambda row: (-row["ranking_score"], str(row.get("task_id", row.get("item_id", "")))))
        return rows


# ---------------------------------------------------------------- Layer 6
class PriorFeedbackLoop(FeedbackLoop):
    """Layer 6 with the v2 mastery rule: a skill's first answer moves the EMA from the skill prior, not 0.5."""

    def __init__(self, state_store: Any, *, prior: Callable[[str], float], alpha: float):
        super().__init__(state_store, alpha=alpha)
        self.prior_of = prior

    def submit(self, *, prior: float | None = None, **kwargs: Any) -> dict[str, Any]:
        if prior is None:
            task = kwargs.get("task")
            skill = task.get("skill_tag") if isinstance(task, dict) else None
            prior = self.prior_of(str(skill)) if isinstance(skill, str) else NEUTRAL_PRIOR
        return super().submit(prior=prior, **kwargs)


# ---------------------------------------------------------------- pipeline
class V2Pipeline:
    """What ``ServiceEngine`` needs from a pipeline, on the v2 models."""

    models_version = "v2"
    uses_grade = False  # corpus v2 has no school grade; /generate ignores the grade

    def __init__(self, *, state_store: Any, content: V2Content, params: ServingParams,
                 retriever: AdaptiveOldRetriever, generator: LLMGenerator | None = None):
        self.state_store = state_store
        self.content = content
        self.params = params
        self.retriever = retriever
        self.recommender = V2Recommender(content, params)
        self.encoder = None  # the retriever encodes its own gold-form query; the v2 ranker needs no query vector
        self.generator = generator or LLMGenerator()
        self.feedback = PriorFeedbackLoop(state_store, prior=params.prior, alpha=params.alpha)

    def skill_prior(self, skill_tag: str) -> float:
        return self.params.prior(skill_tag)

    @classmethod
    def from_artifacts(cls, *, state_store: Any, directory: Path | None = None,
                       generator: LLMGenerator | None = None,
                       models: tuple[Any, Any] | None = None) -> "V2Pipeline":
        """``models``: the (query encoder, reranker) of ``adaptive_old``; BGE and the cross-encoder of the gold runs
        when omitted."""
        directory = Path(directory or v2_dir())
        paths = {
            "corpus": directory / "corpus_chunks.jsonl",
            "bank": directory / "exercise_bank_v2.jsonl",
            "bge_vectors": directory / "models" / VECTORS_FILE,
            "serving": directory / "models" / SERVING_FILE,
        }
        missing = [str(path) for path in paths.values() if not path.is_file()]
        if missing:
            raise FileNotFoundError(
                "Missing v2 serving artifacts: " + ", ".join(missing)
                + " (corpus: python -m lmsrag.corpus.build_corpus;"
                " serving file and vectors: python -m lmsrag.service.models_v2 build)"
            )
        params = ServingParams.load(paths["serving"])
        changed = [name for name in ("corpus", "bank", "bge_vectors")
                   if _sha16(paths[name]) != params.files.get(name)]
        if changed:
            raise RuntimeError(
                f"{', '.join(changed)} changed since {SERVING_FILE} was built; "
                "rebuild it with python -m lmsrag.service.models_v2 build"
            )
        content = V2Content.load(paths["corpus"], paths["bank"])
        if models is None:
            from lmsrag.retrieval.pool_runs import load_models

            models = load_models()
        retriever = AdaptiveOldRetriever(content, load_vectors(paths["bge_vectors"], content), *models)
        return cls(state_store=state_store, content=content, params=params, retriever=retriever, generator=generator)

    def _document(self, chunk_id: str, score: float, skill_tag: str, subject: str, grade: str) -> dict[str, Any]:
        chunk = self.content.meta_by_chunk[chunk_id]
        return {
            "doc_id": chunk_id,  # one citation names one chunk (condition C3)
            "source_doc_id": chunk["doc_id"],
            "chunk_id": chunk_id,
            "source": chunk.get("source"),
            "skill_tag": skill_tag,  # retrieved for this skill (one of its skill_tags)
            "subject": subject,
            "grade": grade,
            "content_type": chunk.get("content_type"),
            "difficulty": chunk.get("difficulty"),
            "difficulty_level": chunk.get("difficulty_level"),
            "text": chunk.get("text", ""),
            "retrieval_score": round(score, 6),
        }

    def prepare_activity(
        self,
        *,
        user_id: int,
        query: str,
        target_subject: str,
        target_grade: str,
        target_skill: str,
        mode: str = "practice",
        language: str = "vi",
        allow_new_task_generation: bool = True,
        target_difficulty: float | None = None,
        issue_task: bool = False,
        exclude_item_ids: set[str] | frozenset[str] | None = None,
    ) -> LearningActivity:
        """A task for teacher review. ``query`` is unused: the retriever asks in the gold-query form, built from
        the skill, a mastery and the reference exercise's level."""
        if issue_task:
            raise ValueError("the v2 service pipeline prepares tasks for teacher review only (issue_task=False)")
        if not isinstance(allow_new_task_generation, bool):
            raise ValueError("allow_new_task_generation must be a boolean")
        if target_difficulty is not None and (not _finite(target_difficulty) or not 0 <= target_difficulty <= 1):
            raise ValueError("target_difficulty must be finite and in [0, 1]")
        state = self.state_store.get(user_id) or LearnerState(user_id=user_id)
        stage_latency_ms: dict[str, float] = {}

        started = time.perf_counter()
        if target_difficulty is None:
            bank = self.recommender.recommend(
                user_id=user_id, state=state, query_vector=None, target_subject=target_subject,
                target_grade=target_grade, target_skill=target_skill, top_k=len(self.recommender.exercise_bank),
            )
        else:
            seen = set(map(str, state.seen))
            bank = [
                item for item in self.recommender.exercise_bank
                if item["skill_tag"] == target_skill and item["item_id"] not in seen
                and abs(item["difficulty"] - float(target_difficulty)) <= DIFFICULTY_WINDOW
            ]
            bank.sort(key=lambda item: (abs(item["difficulty"] - float(target_difficulty)), item["item_id"]))
        if exclude_item_ids:
            # Several tasks generated in one batch must not reuse the same source exercise.
            bank = [item for item in bank if item["item_id"] not in exclude_item_ids] or bank
        stage_latency_ms["recommendation"] = (time.perf_counter() - started) * 1000
        if not bank:
            raise NoLearningContentError("No unused exercise of corpus v2 matches the skill and difficulty.")
        selected = bank[0]
        if not allow_new_task_generation and not selected.get("gold_answer"):
            raise ValueError(f"Exercise {selected['item_id']!r} has no answer key and cannot be auto-graded.")

        expected = expected_correct(selected.get("p_correct_hist"), selected["difficulty"])
        if target_difficulty is None:
            mastery = self.recommender.mastery(state, target_skill)[0]
        else:
            mastery = self.retriever.query_mastery(int(selected["difficulty_level"]), expected, self.params.target)
        started = time.perf_counter()
        hits = self.retriever.retrieve(
            target_skill, mastery, int(selected["difficulty_level"]),
            exclude_doc_ids={selected["doc_id"]} if allow_new_task_generation else (),
        )
        stage_latency_ms["retrieval"] = (time.perf_counter() - started) * 1000
        documents = [self._document(chunk_id, score, target_skill, target_subject, target_grade)
                     for chunk_id, score in hits]
        if not documents:
            raise NoLearningContentError("No worked example of the skill remains to ground a new exercise.")

        candidate_fields = ("item_id", "doc_id", "skill_tag", "mapping_status", "subject", "grade", "difficulty",
                            "statement", "response_type")
        context = GenerationContext.from_sources(
            retrieved_docs=documents,
            candidate_tasks=[{field: selected[field] for field in candidate_fields}],
            learner_state=state,
            constraints={
                "mode": mode,
                "target_skill": target_skill,
                "target_subject": target_subject,
                "target_grade": target_grade,
                "target_difficulty": float(selected["difficulty"]),
                "language": language,
                "allow_new_task_generation": allow_new_task_generation,
            },
            top_k=DOCUMENTS,
            top_n=1,
        )
        started = time.perf_counter()
        generation = self.generator.generate(context)
        stage_latency_ms["generation"] = (time.perf_counter() - started) * 1000
        if generation["status"] == "insufficient_context":
            return LearningActivity(None, None, generation, stage_latency_ms=stage_latency_ms)
        item_id, public_generation, issued_task = split_generation(
            generation, selected, allow_new_task_generation=allow_new_task_generation, user_id=user_id,
        )
        return LearningActivity(None, item_id, public_generation, internal_task=issued_task,
                                stage_latency_ms=stage_latency_ms)

    def close(self) -> None:
        self.state_store.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="write <v2>/models/service_v2.json")
    b.add_argument("--out-dir", type=Path, default=None)
    b.add_argument("--tables", type=Path, default=None)
    b.add_argument("--data-config", type=Path, default=None)
    args = ap.parse_args(argv)
    started = time.perf_counter()
    path = build(args.out_dir, args.tables, args.data_config)
    params = ServingParams.load(path)
    print(f"{path}: alpha {params.alpha}, ZPD [{params.lo}, {params.hi}], {len(params.priors)} skill priors - "
          f"{time.perf_counter() - started:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
