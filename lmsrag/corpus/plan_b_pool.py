"""Build reproducible Plan B exercise inventories from the same numeric-answer filter as the LMS.

Two curated inventories are supported:
- ``pilot`` (3 Khan skills, ``pilot_items.csv``): initial pilot with Khan hint steps only.
- ``standard`` (9 audited skills, ``standard_items.csv``): multi-level ZPD spread (4-5 levels) and
  diverse worked-example pools (48-474 examples per skill across Khan, GSM8K, and MATH) with clean
  numeric answer keys and no broken visual references.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
from pathlib import Path

from lmsrag.corpus.bank_review import BankReview

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "plan_b" / "pilot_items.csv"
STANDARD = ROOT / "data" / "plan_b" / "standard_items.csv"
SKILLS = ("Order-of-Operations-All", "Division-Fractions", "Equivalent-Fractions")
STANDARD_SKILLS = (
    "Counting-Methods",
    "Division-Fractions",
    "Equivalent-Fractions",
    "Mean",
    "Order-of-Operations-All",
    "Percent-Of",
    "Probability-of-a-Single-Event",
    "Probability-of-Two-Distinct-Events",
    "Proportion",
)
# Exclude prompts that refer to external/unrendered diagrams or figures.
RISKY_VISUAL = re.compile(
    r"!\[|<img|\\includegraphics|https?://|\bdiagram\b|\bgraph\b|\bfigure\b|\bplot\b|\bnumber line\b|\bshaded\b|\bpicture\b",
    re.I,
)


def eligible_items(path=PILOT):
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        return {(r["skill_tag"], r["item_id"]) for r in csv.DictReader(handle)
                if r["status"] in {"candidate", "approved"}}


def inventory(folder, *, skills=SKILLS, require_hint_steps: bool = True):
    folder = Path(folder)
    review = BankReview.load()
    steps: dict[str, set[str]] = {}
    worked_docs: set[str] = set()
    with (folder / "corpus_chunks.jsonl").open(encoding="utf-8") as source:
        for chunk in map(json.loads, source):
            if chunk["content_type"] == "hint_step":
                steps.setdefault(chunk["doc_id"], set()).add(chunk["chunk_id"].split("#")[-1].split(".")[0])
            elif chunk["content_type"] == "worked_example":
                worked_docs.add(chunk["doc_id"])
    with (folder / "exercise_bank_v2.jsonl").open(encoding="utf-8") as source:
        for item in map(json.loads, source):
            try:
                if item["answer_type"] != "number" or not math.isfinite(float(str(item.get("answer")))):
                    continue
            except ValueError:
                continue
            if item["doc_id"] not in worked_docs:
                continue
            has_steps = item["doc_id"] in steps
            if require_hint_steps and not has_steps:
                continue
            for tag in item.get("skill_tags") or [item["skill_tag"]]:
                if tag not in skills:
                    continue
                if review.drops(tag, item["chunk_id"], item.get("khan_slug"), item.get("problem_type")):
                    continue
                risky = bool(RISKY_VISUAL.search(item["text"]))
                row = dict(
                    skill_tag=tag,
                    item_id=item["chunk_id"],
                    step_count=len(steps.get(item["doc_id"], ())),
                    status="exclude" if risky else "candidate",
                    note="check image" if risky else "",
                )
                if not require_hint_steps:
                    row = dict(
                        skill_tag=tag,
                        item_id=item["chunk_id"],
                        source=str(item.get("source", "")),
                        khan_slug=str(item.get("khan_slug") or ""),
                        difficulty=round(float(item.get("difficulty", 0.5)), 4),
                        difficulty_level=int(item.get("difficulty_level", 3)),
                        step_count=len(steps.get(item["doc_id"], ())),
                        status="exclude" if risky else "candidate",
                        note="check image" if risky else "",
                    )
                yield row


def build(folder=ROOT / "artifacts" / "v2", path=None, *, catalog: str = "pilot"):
    if catalog == "standard":
        skills, require_steps, default_path = STANDARD_SKILLS, False, STANDARD
    elif catalog == "pilot":
        skills, require_steps, default_path = SKILLS, True, PILOT
    else:
        raise ValueError("catalog must be 'pilot' or 'standard'")
    path = Path(path or default_path)
    rows = sorted(inventory(folder, skills=skills, require_hint_steps=require_steps),
                  key=lambda r: (r["skill_tag"], r["item_id"]))
    if not rows:
        raise ValueError("No eligible exercises")
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as old:
            prior = {(r["skill_tag"], r["item_id"]): r for r in csv.DictReader(old)}
        for row in rows:
            saved = prior.get((row["skill_tag"], row["item_id"]))
            if saved and row["status"] != "exclude":
                row.update(status=saved["status"], note=saved["note"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0].keys()), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    kept = sum(r["status"] != "exclude" for r in rows)
    print(f"{path.name}: {kept} eligible / {len(rows)} total across {len({r['skill_tag'] for r in rows})} skills")
    return path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", choices=("pilot", "standard"), default="pilot")
    parser.add_argument("--folder", type=Path, default=ROOT / "artifacts" / "v2")
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    build(args.folder, args.out, catalog=args.catalog)


if __name__ == "__main__":
    main()
