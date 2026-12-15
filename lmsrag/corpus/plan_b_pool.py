"""Build a reproducible pilot inventory from the same numeric-answer filter as the LMS."""
from __future__ import annotations

import csv
import json
import math
import re
from pathlib import Path

from lmsrag.corpus.bank_review import BankReview

ROOT = Path(__file__).resolve().parents[1]
PILOT = ROOT / "data" / "plan_b" / "pilot_items.csv"
SKILLS = ("Order-of-Operations-All", "Division-Fractions", "Equivalent-Fractions")


def eligible_items(path=PILOT):
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return {(r["skill_tag"], r["item_id"]) for r in csv.DictReader(handle)
                if r["status"] in {"candidate", "approved"}}


def inventory(folder):
    review = BankReview.load()
    steps = {}
    with (folder / "corpus_chunks.jsonl").open(encoding="utf-8") as source:
        for chunk in map(json.loads, source):
            if chunk["content_type"] == "hint_step":
                steps.setdefault(chunk["doc_id"], set()).add(chunk["chunk_id"].split("#")[-1].split(".")[0])
    with (folder / "exercise_bank_v2.jsonl").open(encoding="utf-8") as source:
        for item in map(json.loads, source):
            try:
                if item["answer_type"] != "number" or not math.isfinite(float(str(item.get("answer")))):
                    continue
            except ValueError:
                continue
            for tag in item.get("skill_tags") or [item["skill_tag"]]:
                if tag not in SKILLS or item["doc_id"] not in steps:
                    continue
                if review.drops(tag, item["chunk_id"], item.get("khan_slug"), item.get("problem_type")):
                    continue
                risky = re.search(r"!\[|<img|\\includegraphics|https?://|\bdiagram\b", item["text"], re.I)
                yield dict(skill_tag=tag, item_id=item["chunk_id"], step_count=len(steps[item["doc_id"]]),
                           status="exclude" if risky else "candidate", note="check image" if risky else "")


def build(folder=ROOT / "artifacts" / "v2", path=PILOT):
    rows = sorted(inventory(folder), key=lambda r: (r["skill_tag"], r["item_id"]))
    if not rows:
        raise ValueError("No eligible exercises")
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as old:
            prior = {(r["skill_tag"], r["item_id"]): r for r in csv.DictReader(old)}
        for row in rows:
            saved = prior.get((row["skill_tag"], row["item_id"]))
            if saved and row["status"] != "exclude":
                row.update(status=saved["status"], note=saved["note"])
    with path.open("w", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=rows[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(len(rows), "candidates including exclusions")


if __name__ == "__main__":
    build()
