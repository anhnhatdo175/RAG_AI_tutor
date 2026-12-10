"""C3 before and after the bank review, on the eval requests whose ZPD reference task changes (exploratory).

``configs/llm_eval_v2_review.yaml`` reran C3 (generate, solve, judge; no Socratic dialogue, no NLI) on the eval
requests whose reference task changes once the bank leaves out the exercises reviewed as off-skill
(``lmsrag.corpus.bank_review``), and on those of a skill the review leaves with no exercise: C3 then generates
nothing, as the service answers ``needs_review``. This compares those records with the same requests and seeds of
H7 v2 (``configs/llm_eval_v2.yaml``), per record: has_task, task_correct, skill_judge (off-skill share of the tasks).

    python -m lmsrag.llm_eval.review_rerun
Writes ``reports/tables/llm_v2_review/d_review_rerun.csv`` (records) and ``d_review_rerun_summary.csv``.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from typing import Sequence

import pandas as pd

from lmsrag.llm_eval.run import load_run_config, output_path, read_jsonl
from lmsrag.llm_eval.scoring import score_runs

KEYS = ["request_id", "seed"]
METRICS = ["has_task", "task_correct", "skill_judge"]


def compare(before: pd.DataFrame, after: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Records of ``after`` joined with the same (request, seed) of ``before``; a summary per group and in all."""
    columns = KEYS + ["skill_tag", "mode", "mastery", "has_reference"] + METRICS
    joined = after[columns].merge(
        before[KEYS + METRICS], on=KEYS, suffixes=("_after", "_before"), how="left", validate="one_to_one")
    if joined[[f"{m}_before" for m in METRICS]].isna().all(axis=1).any():
        raise ValueError("a rerun record has no H7 v2 record for the same request and seed")
    joined["group"] = joined["has_reference"].map({True: "reference changed", False: "skill left with no exercise"})

    def summary(frame: pd.DataFrame, name: str) -> dict:
        out = {"group": name, "records": len(frame)}
        for when in ("before", "after"):
            tasks = frame[frame[f"has_task_{when}"] == True]  # noqa: E712
            out[f"tasks_{when}"] = len(tasks)
            out[f"off_skill_{when}"] = int((tasks[f"skill_judge_{when}"] == False).sum())  # noqa: E712
            out[f"task_correct_{when}"] = int((frame[f"task_correct_{when}"] == True).sum())  # noqa: E712
        return out

    rows = [summary(group, name) for name, group in joined.groupby("group")]
    rows.append(summary(joined, "all"))
    return joined, pd.DataFrame(rows)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--before", default="llm_eval_v2")
    parser.add_argument("--after", default="llm_eval_v2_review")
    args = parser.parse_args(argv)
    before_cfg, after_cfg = load_run_config(args.before), load_run_config(args.after)
    before = pd.read_csv(Path(before_cfg["runs_dir"]) / "d_llm_records.csv")
    before = before[before["condition"] == "C3"]
    after = score_runs(after_cfg, "eval")
    referenced = {(g["request_id"], seed): g.get("reference_item_id") is not None for seed in after_cfg["seeds"]
                  for g in read_jsonl(output_path(after_cfg["runs_dir"], "C3", seed, "generate"))}
    after["has_reference"] = [referenced[(r, s)] for r, s in zip(after["request_id"], after["seed"])]
    records, table = compare(before, after)
    target = Path(after_cfg["tables_dir"])
    target.mkdir(parents=True, exist_ok=True)
    records.to_csv(target / "d_review_rerun.csv", index=False)
    table.to_csv(target / "d_review_rerun_summary.csv", index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
