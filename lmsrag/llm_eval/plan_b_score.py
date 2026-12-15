"""Two blinded raters, explicit adjudication and exploratory paired bootstrap by exercise."""
import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from lmsrag.llm_eval.plan_b_run import METRICS, write_csv


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if len({r["id"] for r in rows}) != len(rows) or not rows:
        raise ValueError(f"Duplicate or missing rows: {path}")
    return {r["id"]: r for r in rows}


def analyse(folder: Path):
    key = read(folder / "private_key.csv")
    a, b = [read(folder / f"rater_{n}.csv") for n in ("a", "b")]
    if set(a) != set(b) or set(key) != set(a):
        raise ValueError("Rater ids do not match the blind key")
    conflicts = []
    agreement = {}
    for m in METRICS:
        if any(sheet[i][m] not in {"0", "1"} for sheet in (a, b) for i in key):
            raise ValueError(f"Complete all binary ratings for {m} before analysis")
        same = mean(a[i][m] == b[i][m] for i in key)
        pa, pb = (mean(int(sheet[i][m]) for i in key) for sheet in (a, b))
        chance = pa * pb + (1 - pa) * (1 - pb)
        agreement[m] = {"agreement": same, "kappa": (same - chance) / (1 - chance) if chance < 1 else None}
    adjudication = folder / "adjudication.csv"
    final = read(adjudication) if adjudication.exists() else {}
    by_item = defaultdict(lambda: defaultdict(dict))
    for i, row in key.items():
        score = {}
        for m in METRICS:
            value = a[i][m]
            if value != b[i][m]:
                cid = f"{i}-{m}"
                conflicts.append(dict(id=cid, metric=m, a=value, b=b[i][m], final="", reason=""))
                if cid in final and final[cid]["reason"].strip() and final[cid]["final"] in {"0", "1"}:
                    value = final[cid]["final"]
                else:
                    value = None
            score[m] = int(value) if value is not None else None
        case = by_item[row["item_id"]][row["case_id"]]
        if row["condition"] in case:
            raise ValueError("Duplicate condition")
        case[row["condition"]] = score
    if conflicts and not adjudication.exists():
        write_csv(adjudication, conflicts)
    if any(v is None for items in by_item.values() for c in items.values() for s in c.values() for v in s.values()):
        return {"agreement": agreement, "pending": "Complete adjudication.csv with reasons"}
    if any(set(c) != {"S0", "S1", "S2", "S3"} for items in by_item.values() for c in items.values()):
        raise ValueError("Every case needs four paired conditions")
    rng = random.Random(20261216)
    effects = {}
    for left, right in (("S3", "S2"), ("S2", "S1"), ("S1", "S0"), ("S3", "S1")):
        for m in METRICS:
            diffs = [mean(c[left][m] - c[right][m] for c in group.values()) for group in by_item.values()]
            samples = [mean(rng.choices(diffs, k=len(diffs))) for _ in range(2000)]
            effects[f"{left}-{right}/{m}"] = [mean(diffs), *np.quantile(samples, [.025, .975]).tolist()]
    return {"items": len(by_item), "agreement": agreement, "effect_and_95pct_interval": effects}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    print(json.dumps(analyse(parser.parse_args().folder), indent=2))
