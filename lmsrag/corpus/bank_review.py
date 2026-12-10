"""Reviewed skill tags of the exercise bank: which bank exercises ZPD task selection may pick for a skill.

The skill map tags a Khan exercise by its (template, problem type) and a GSM8K exercise by text rules (P1-04). The
H7 v2 judge found some of these tags wrong: tasks generated from an off-skill reference exercise were off-skill 57 % of
the time, against 5.4 % from an on-skill one (card ``llm_eval``, section 5). ``lmsrag/data/mappings/
bank_skill_review.csv`` records one decision per (skill, Khan template, problem type), or per (skill, GSM8K exercise):

========  ============================================================================================
decision  meaning
========  ============================================================================================
keep      reviewed: the exercises practise the skill (a judge flag that was too strict)
drop      the exercises do not practise the skill: left out of that skill's bank, kept in their other skills
========  ============================================================================================

Only the bank of a skill reads the review, that is ZPD task selection and the exercises the service recommends
(``V2Content``, and ``Corpus`` when a run config names the table). Corpus v2, its chunks, retrieval and the runs
already reported (H1-H7, H7 v2, C6) are unchanged.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import pandas as pd

REVIEW_PATH = Path(__file__).resolve().parents[1] / "data" / "mappings" / "bank_skill_review.csv"
COLUMNS = ("skill_tag", "source", "khan_slug", "problem_type", "chunk_id", "decision", "fits_skill", "reason",
           "flag", "reviewer", "reviewed_on")
DECISIONS = ("keep", "drop")


def _text(value: Any) -> str:
    return "" if value is None or (isinstance(value, float) and pd.isna(value)) else str(value).strip()


@dataclass(frozen=True)
class BankReview:
    """The ``drop`` decisions of the review table: (skill, template, problem type) and (skill, exercise) keys."""

    template_drops: frozenset[tuple[str, str, str]] = field(default_factory=frozenset)
    item_drops: frozenset[tuple[str, str]] = field(default_factory=frozenset)

    @classmethod
    def from_rows(cls, rows: Iterable[dict[str, Any]]) -> "BankReview":
        templates, items, seen = set(), set(), set()
        for number, row in enumerate(rows, start=2):  # line 1 is the header
            skill, decision = _text(row.get("skill_tag")), _text(row.get("decision"))
            slug, problem_type, chunk = (_text(row.get(key)) for key in ("khan_slug", "problem_type", "chunk_id"))
            if not skill or decision not in DECISIONS:
                raise ValueError(f"review line {number}: needs a skill_tag and a decision in {DECISIONS}")
            if chunk and (slug or problem_type):
                raise ValueError(f"review line {number}: give a chunk_id or a khan_slug and problem_type, not both")
            if not chunk and not (slug and problem_type):
                raise ValueError(f"review line {number}: needs a chunk_id, or a khan_slug and a problem_type")
            key = (skill, chunk) if chunk else (skill, slug, problem_type)
            if key in seen:
                raise ValueError(f"review line {number}: {key} is reviewed twice")
            seen.add(key)
            if decision == "drop":
                (items if chunk else templates).add(key)
        return cls(frozenset(templates), frozenset(items))

    @classmethod
    def load(cls, path: Path | str = REVIEW_PATH) -> "BankReview":
        frame = pd.read_csv(path, dtype=str, keep_default_na=False)
        missing = set(COLUMNS) - set(frame.columns)
        if missing:
            raise ValueError(f"{path} is missing columns {sorted(missing)}")
        return cls.from_rows(frame.to_dict("records"))

    def drops(self, skill_tag: str, chunk_id: Any, khan_slug: Any = None, problem_type: Any = None) -> bool:
        """True when the review leaves this exercise out of the bank of ``skill_tag``."""
        if (str(skill_tag), _text(chunk_id)) in self.item_drops:
            return True
        slug, kind = _text(khan_slug), _text(problem_type)
        return bool(slug and kind) and (str(skill_tag), slug, kind) in self.template_drops

    def keep_frame(self, bank_skill: pd.DataFrame, skill_tag: str) -> pd.DataFrame:
        """The rows of one skill's bank the review keeps."""
        if bank_skill.empty or not (self.template_drops or self.item_drops):
            return bank_skill
        columns = [bank_skill.get(name, pd.Series(None, index=bank_skill.index))
                   for name in ("chunk_id", "khan_slug", "problem_type")]
        dropped = [self.drops(skill_tag, chunk, slug, kind) for chunk, slug, kind in zip(*columns)]
        return bank_skill[[not value for value in dropped]]
