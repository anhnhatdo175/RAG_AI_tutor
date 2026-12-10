"""Learner fit of the generated tasks: does the task change with the learner? (exploratory, card llm_eval §5)

The metrics of P3-02 look at each task alone. The ``eval`` requests ask for every skill and mode at three mastery
levels (0.30, 0.55, 0.80), and every condition asks a stronger learner for a harder task (the level rule of C1 and
C2, the ZPD reference of C3). So the tasks of one skill, mode and seed for different learners can be compared, over
the three pairs of learners of such a group:

* ``mastery_order``: (pairs where the stronger learner's task is judged harder - pairs where it is judged easier) /
  rated pairs, i.e. Kendall's tau-a between mastery and the judge's difficulty rating. 0: the task does not follow
  the learner; 1: it always gets harder. Needs ``difficulty_judge`` (H7 v2 only).
* ``same_task``: share of the pairs whose two prompts are the same exercise: the same numbers in the same order and
  ROUGE-L >= 0.8 (the copy threshold of P3-02). Lower is better. ``same_prompt`` (identical text after case and
  whitespace folding) is reported next to it.

A pair counts only when both tasks exist (and both are rated, for ``mastery_order``). Value of a group = mean over
its seeds. C3 - C2 and C3 - C1: paired bootstrap over the groups (skill x mode), Holm over the four p-values.
Chosen after the H7 v2 results were known, so the numbers are descriptive, not a test of a preregistered hypothesis.

Outputs ``<tables_dir>/d_llm_learner_fit.csv`` (per condition) and ``d_llm_learner_fit_tests.csv``.

    python -m lmsrag.llm_eval.learner_fit --config llm_eval_v2
"""
from __future__ import annotations

import argparse
import math
import re
from collections.abc import Sequence
from itertools import combinations
from typing import Any

import numpy as np
import pandas as pd

from lmsrag.llm_eval.run import generated_task, load_run_config, output_path, read_jsonl
from lmsrag.llm_eval.text_metrics import rouge_l_f1, tokenize
from lmsrag.stats.bootstrap import holm, p_two_sided

SAME_TASK_ROUGE = 0.8
GROUP = ["skill_tag", "mode"]
METRICS = ("mastery_order", "same_task")
PAIRS = (("C3", "C2"), ("C3", "C1"))
_NUMBER = re.compile(r"\d+(?:\.\d+)?")


def numbers_in(text: str) -> list[str]:
    """The numbers of a prompt in reading order (``"1.345"`` is one number)."""
    return _NUMBER.findall(text)


def same_exercise(left: str, right: str, threshold: float = SAME_TASK_ROUGE) -> bool:
    """Two prompts pose the same exercise: the same numbers in the same order and ROUGE-L >= ``threshold``."""
    if numbers_in(left) != numbers_in(right):
        return False
    return rouge_l_f1(tokenize(left), tokenize(right)) >= threshold


def _is_text(value: Any) -> bool:
    """A prompt that exists (pandas turns a missing one into None or NaN)."""
    return isinstance(value, str) and bool(value.strip())


def _fold(text: str) -> str:
    return " ".join(text.casefold().split())


def group_pairs(tasks: pd.DataFrame) -> dict[str, float]:
    """Pair counts of one group (one skill, mode, condition and seed): ``tasks`` has ``mastery``, ``prompt`` (None
    when generation failed) and ``difficulty_judge`` (NaN when not rated)."""
    out = {"pairs": 0, "same_task_pairs": 0, "same_prompt_pairs": 0, "rated_pairs": 0, "harder": 0, "easier": 0}
    rows = list(tasks[["mastery", "prompt", "difficulty_judge"]].itertuples(index=False))
    for a, b in combinations(rows, 2):
        if a.mastery == b.mastery or not _is_text(a.prompt) or not _is_text(b.prompt):
            continue
        out["pairs"] += 1
        out["same_task_pairs"] += same_exercise(a.prompt, b.prompt)
        out["same_prompt_pairs"] += _fold(a.prompt) == _fold(b.prompt)
        if pd.notna(a.difficulty_judge) and pd.notna(b.difficulty_judge):
            out["rated_pairs"] += 1
            sign = np.sign((b.mastery - a.mastery) * (b.difficulty_judge - a.difficulty_judge))
            out["harder"] += sign > 0
            out["easier"] += sign < 0
    return out


def group_table(tasks: pd.DataFrame) -> pd.DataFrame:
    """One row per condition x skill x mode x seed: pair counts and the two metrics (NaN without pairs)."""
    rows = []
    for (condition, skill, mode, seed), group in tasks.groupby(["condition", *GROUP, "seed"]):
        counts = group_pairs(group)
        rows.append({"condition": condition, "skill_tag": skill, "mode": mode, "seed": seed, **counts,
                     "mastery_order": (counts["harder"] - counts["easier"]) / counts["rated_pairs"]
                     if counts["rated_pairs"] else math.nan,
                     "same_task": counts["same_task_pairs"] / counts["pairs"] if counts["pairs"] else math.nan})
    return pd.DataFrame(rows)


def summary(groups: pd.DataFrame) -> pd.DataFrame:
    """Per condition: the two metrics (mean over groups of the mean over seeds) and the pooled pair shares."""
    rows = []
    for condition, g in groups.groupby("condition"):
        per_group = g.groupby(GROUP)[list(METRICS)].mean()
        pairs, rated = int(g["pairs"].sum()), int(g["rated_pairs"].sum())
        rows.append({"condition": condition, "groups": int(len(per_group)),
                     "mastery_order": round(float(per_group["mastery_order"].mean()), 4),
                     "same_task": round(float(per_group["same_task"].mean()), 4),
                     "rated_pairs": rated,
                     "harder_share": round(g["harder"].sum() / rated, 4) if rated else math.nan,
                     "easier_share": round(g["easier"].sum() / rated, 4) if rated else math.nan,
                     "pairs": pairs,
                     "same_task_pairs": int(g["same_task_pairs"].sum()),
                     "same_prompt_pairs": int(g["same_prompt_pairs"].sum())})
    return pd.DataFrame(rows)


def tests(groups: pd.DataFrame, n: int, seed: int, pairs: Sequence[tuple[str, str]] = PAIRS) -> pd.DataFrame:
    """Paired bootstrap over the groups present in both conditions, Holm over every comparison of the table."""
    rng = np.random.default_rng(seed)
    per_group = groups.groupby(["condition", *GROUP])[list(METRICS)].mean()
    rows = []
    for metric in METRICS:
        for left, right in pairs:
            row: dict[str, Any] = {"metric": metric, "left": left, "right": right}
            a = per_group[metric].get(left, pd.Series(dtype=float)).dropna()
            b = per_group[metric].get(right, pd.Series(dtype=float)).dropna()
            common = a.index.intersection(b.index)
            if not len(common):
                rows.append({**row, "groups": 0})
                continue
            d = (a.loc[common] - b.loc[common]).to_numpy()
            boot = d[rng.integers(0, len(d), size=(n, len(d)))].mean(axis=1)
            rows.append({**row, "groups": int(len(common)), "left_mean": round(float(a.loc[common].mean()), 4),
                         "right_mean": round(float(b.loc[common].mean()), 4), "diff": round(float(d.mean()), 4),
                         "ci_low": round(float(np.quantile(boot, 0.025)), 4),
                         "ci_high": round(float(np.quantile(boot, 0.975)), 4), "p": p_two_sided(boot)})
    table = pd.DataFrame(rows)
    if "p" in table and table["p"].notna().any():
        mask = table["p"].notna()
        table.loc[mask, "p_holm"] = holm(table.loc[mask, "p"].to_numpy())
    return table


def load_tasks(cfg: dict[str, Any], split: str) -> pd.DataFrame:
    """One row per generated record: condition, seed, request, skill, mode, mastery, prompt, judged difficulty."""
    suffix = "" if split == "eval" else f"_{split}"
    scored = cfg["runs_dir"] / f"d_llm_records{suffix}.csv"
    judged: dict[tuple[str, int, str], float] = {}
    if scored.is_file():
        records = pd.read_csv(scored)
        if "difficulty_judge" in records:
            judged = {(r.condition, int(r.seed), r.request_id): r.difficulty_judge
                      for r in records.itertuples() if pd.notna(r.difficulty_judge)}
    rows = []
    for condition in cfg["conditions"]:
        for seed in cfg["seeds"]:
            for g in read_jsonl(output_path(cfg["runs_dir"], condition, seed, "generate")):
                if split not in ("all", g["split"]):
                    continue
                task = generated_task(g)
                rows.append({"condition": condition, "seed": seed, "request_id": g["request_id"],
                             "skill_tag": g["skill_tag"], "mode": g["mode"], "mastery": float(g["mastery"]),
                             "prompt": str(task["prompt"]) if task and task.get("prompt") else None,
                             "difficulty_judge": judged.get((condition, seed, g["request_id"]), math.nan)})
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="llm_eval")
    ap.add_argument("--split", choices=["dev", "eval", "all"], default="eval")
    args = ap.parse_args(argv)
    cfg = load_run_config(args.config)
    tasks = load_tasks(cfg, args.split)
    if tasks.empty:
        raise SystemExit(f"no generated records for split {args.split} in {cfg['runs_dir']}")
    groups = group_table(tasks)
    table = summary(groups)
    b = cfg["bootstrap"]
    result = tests(groups, int(b["n"]), int(b["seed"]))
    suffix = "" if args.split == "eval" else f"_{args.split}"
    cfg["tables_dir"].mkdir(parents=True, exist_ok=True)
    table.to_csv(cfg["tables_dir"] / f"d_llm_learner_fit{suffix}.csv", index=False)
    result.to_csv(cfg["tables_dir"] / f"d_llm_learner_fit_tests{suffix}.csv", index=False)
    print(table.to_string(index=False))
    print(result.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
