"""Agreement between any two rater sheets and condition effects from one sheet (exploratory).

    python -m lmsrag.llm_eval.plan_b_agree output/plan_b/pilot --pair rater_llm.csv rater_human.csv
    python -m lmsrag.llm_eval.plan_b_agree output/plan_b/pilot --effects rater_llm.csv

Agreement is computed on the rows both sheets have scored (a hand-rated subset may leave the rest blank). Effects
pair the four conditions of each case and resample by exercise, as ``plan_b_score`` does; they are also split by
the scenario author's student_state (correct / error) from private_key.csv.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from lmsrag.llm_eval.plan_b_run import METRICS

PAIRS = (("S3", "S2"), ("S2", "S1"), ("S1", "S0"), ("S3", "S1"), ("S3", "S0"))


def read(path: Path) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def kappa(a: list[int], b: list[int]) -> float | None:
    same = mean(x == y for x, y in zip(a, b))
    pa, pb = mean(a), mean(b)
    chance = pa * pb + (1 - pa) * (1 - pb)
    return (same - chance) / (1 - chance) if chance < 1 else None


def agreement(left: dict, right: dict) -> dict:
    out = {}
    for m in METRICS:
        ids = [i for i in left if i in right and left[i].get(m) in {"0", "1"} and right[i].get(m) in {"0", "1"}]
        if not ids:
            continue
        a, b = [int(left[i][m]) for i in ids], [int(right[i][m]) for i in ids]
        out[m] = {"n": len(ids), "agreement": round(mean(x == y for x, y in zip(a, b)), 3),
                  "kappa": None if kappa(a, b) is None else round(kappa(a, b), 3)}
    return out


def effects(key: dict, sheet: dict, state: str | None = None, draws: int = 2000) -> dict:
    by_item = defaultdict(lambda: defaultdict(dict))
    for i, row in key.items():
        if state and row.get("student_state") != state:
            continue
        if any(sheet.get(i, {}).get(m) not in {"0", "1"} for m in METRICS):
            continue
        by_item[row["item_id"]][row["case_id"]][row["condition"]] = {m: int(sheet[i][m]) for m in METRICS}
    groups = {item: [c for c in cases.values() if {"S0", "S1", "S2", "S3"} <= set(c)] for item, cases in by_item.items()}
    groups = {item: cases for item, cases in groups.items() if cases}
    if not groups:
        return {"items": 0}
    rng = random.Random(20261216)
    result = {"items": len(groups), "cases": sum(map(len, groups.values())), "means": {}, "effects": {}}
    for cond in ("S0", "S1", "S2", "S3"):
        result["means"][cond] = {m: round(mean(c[cond][m] for cs in groups.values() for c in cs), 3) for m in METRICS}
        cond_rows = [
            row for row in key.values()
            if row.get("condition") == cond and (not state or row.get("student_state") == state)
        ]
        if cond_rows:
            judged = [
                (row.get("model_step_correct") == "True") == (row.get("student_state") == "correct")
                for row in cond_rows
                if row.get("model_step_correct") in {"True", "False"} and row.get("student_state") in {"correct", "error"}
            ]
            if judged:
                result["means"][cond]["step_judge_acc"] = round(mean(judged), 3)
            result["means"][cond]["style_clean"] = round(mean(not row.get("style_issues") for row in cond_rows), 3)
    for left, right in PAIRS:
        for m in METRICS:
            diffs = [mean(c[left][m] - c[right][m] for c in cs) for cs in groups.values()]
            samples = [mean(rng.choices(diffs, k=len(diffs))) for _ in range(draws)]
            low, high = np.quantile(samples, [.025, .975]).tolist()
            result["effects"][f"{left}-{right}/{m}"] = [round(mean(diffs), 3), round(low, 3), round(high, 3)]
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--pair", nargs=2, metavar=("SHEET_A", "SHEET_B"))
    p.add_argument("--effects", metavar="SHEET")
    args = p.parse_args()
    out = {}
    if args.pair:
        out["agreement"] = agreement(read(args.folder / args.pair[0]), read(args.folder / args.pair[1]))
    if args.effects:
        key, sheet = read(args.folder / "private_key.csv"), read(args.folder / args.effects)
        out["all"] = effects(key, sheet)
        for state in ("correct", "error"):
            out[state] = effects(key, sheet, state)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
