"""Automatic metrics of the LLM runs and the H7 comparison (card P3-03).

Reads the four files of every ``<condition>_seed<k>`` written by ``lmsrag.llm_eval.run`` and computes, per generated
record, the metrics of P3-02 with the checkers of ``lmsrag.llm_eval``:

* ``json_valid``, ``retry_count``, ``normalized_safety``, ``insufficient_context``, ``context_full``;
* ``answer_correct``: the answer key agrees with SymPy (prompt is an expression) or with the strict majority of the
  independent solver (``evaluate_answer``); a task without a majority counts as not correct and is also counted in
  ``no_majority``. ``task_correct`` = a task was produced **and** its key is correct (0 when generation failed), the
  H7 outcome, so a condition cannot gain by failing on hard requests;
* ``grounding_nli`` / ``grounding_judge``: share of the claims (sentences of prompt and hints) supported by the
  retrieved chunks (NLI max entailment >= ``nli_threshold``; LLM-judge verdict). C1 has no chunks: not applicable;
* ``copied`` (longest common run >= 12 tokens or ROUGE-L >= 0.8 against a chunk), ``copied_exercise`` (the same,
  but the shared run must also carry 2 numbers: the operands, not only template wording), ``duplicate`` (another task of the
  same skill, condition and seed with BGE cosine > 0.9), ``skill_covered`` (rule and judge agree it is the target
  skill; ``None`` when they disagree), ``leaked`` (Socratic: the answer appears in a tutor turn before the learner
  said it; values already written in the task prompt do not count), Ollama seconds and tokens, ``truncated`` (a call stopped at ``num_predict``), retrieval seconds per query.

Outputs: ``<tables_dir>/d_llm_auto.csv`` (condition x mode x metric: mean of the per-seed means, sd over seeds, n) and,
for the ``eval`` split, ``<tables_dir>/d_llm_h7.csv``: paired bootstrap over requests (value of a request = mean over
seeds) of C3 - C2 and C3 - C1 on ``task_correct`` and C3 - C2 on the primary grounding metric, Holm-adjusted.

    python -m lmsrag.llm_eval.scoring --split eval
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from lmsrag.llm_eval.answer_check import (answers_equivalent, evaluate_answer, is_numeric_expression,
                                          strip_math_delimiters)
from lmsrag.llm_eval.run import claims_of, generated_task, load_run_config, output_path, read_jsonl
from lmsrag.llm_eval.text_metrics import copying_metrics, duplicate_pairs, socratic_answer_leakage
from lmsrag.stats.bootstrap import holm, p_two_sided

METRICS = ("json_valid", "retry_count", "normalized_safety", "insufficient_context", "has_task", "answer_correct",
           "task_correct", "no_majority", "grounding_nli", "grounding_judge", "copied", "copied_exercise", "duplicate",
           "skill_rule", "skill_judge", "skill_covered", "leaked", "generation_seconds", "ollama_seconds", "prompt_tokens",
           "output_tokens", "retrieval_seconds", "context_full", "truncated", "generated_difficulty", "target_difficulty",
           "difficulty_judge", "yardstick_judge", "difficulty_gap", "difficulty_fit", "solver_escalated",
           "cost_generate", "cost_solve", "cost_judge")
H7_PAIRS = (("H7a", "task_correct", "C3", "C2"), ("H7b", "task_correct", "C3", "C1"),
            ("H7c", "grounding", "C3", "C2"))
# H7 v2 (prereg/hypotheses.md): difficulty fit, its own Holm family
H7D_PAIRS = (("H7d", "difficulty_fit", "C3", "C2"), ("H7d", "difficulty_fit", "C3", "C1"))


def _answer(task: dict[str, Any], solver: dict[str, Any] | None) -> tuple[bool | None, bool]:
    """(answer key correct, no majority) for one generated task; (None, False) when the solver has not run.

    v2 cascade: the deciding answer (the first one when it matched the key, else the reasoning one) must match the
    key; no usable deciding answer counts as ``no_majority`` (not correct), as a split vote did in H7."""
    prompt, key = str(task.get("prompt", "")), task.get("answer_key")
    try:
        if is_numeric_expression(prompt):
            return bool(evaluate_answer(prompt, key, key)["correct"]), False
        answers = (solver or {}).get("answers")
        if not answers:
            return None, False
        if (solver or {}).get("cascade"):
            final = str(answers[0] or "").strip()
            if not final:
                return False, True
            return bool(answers_equivalent(strip_math_delimiters(final), strip_math_delimiters(key))), False
        verdict = evaluate_answer(prompt, key, key, solver_answers=answers)
    except ValueError:
        return False, False
    return bool(verdict["correct"]), verdict["consensus_answer"] is None


def _calls_cost(row: dict[str, Any] | None) -> float | None:
    calls = (row or {}).get("calls")
    if not calls or not any("cost" in c for c in calls):
        return None
    return float(sum(float(c.get("cost") or 0.0) for c in calls))


def _share(values: list[bool | None]) -> float:
    known = [v for v in values if v is not None]
    return float(np.mean(known)) if known else math.nan


def record_metrics(gen: dict[str, Any], solver: dict | None, judge: dict | None, models: dict | None,
                   cfg: dict[str, Any], mapper: Any, retrieval_seconds: float) -> dict[str, Any]:
    row = {key: gen[key] for key in ("request_id", "condition", "seed", "split", "mode", "skill_tag", "mastery",
                                     "target_level")}
    result, task = gen.get("result"), generated_task(gen)
    usage = gen.get("usage", {})
    row.update({
        "json_valid": result is not None,
        "retry_count": int(gen.get("attempts") or 1) - 1,
        "normalized_safety": result.get("normalized_safety") if result else None,
        "insufficient_context": bool(result and result.get("status") == "insufficient_context"),
        "has_task": task is not None,
        "generation_seconds": gen.get("generation_seconds"),
        "ollama_seconds": usage.get("total_duration", 0) / 1e9,
        "prompt_tokens": usage.get("prompt_eval_count", 0),
        "output_tokens": usage.get("eval_count", 0),
        "retrieval_seconds": retrieval_seconds,
        "context_full": bool(gen.get("context_full")),
        "truncated": int(gen.get("truncated_calls") or 0) > 0,
        "target_difficulty": gen.get("target_difficulty"),
        "cost_generate": (gen.get("usage") or {}).get("cost"),
        "cost_solve": _calls_cost(solver),
        "cost_judge": _calls_cost(judge),
        # H7d: bank level of the exercise standing for the requested difficulty (v2 records only)
        "requested_level": (gen.get("yardstick") or {}).get("difficulty_level"),
    })
    empty = {key: None for key in ("answer_correct", "no_majority", "grounding_nli", "grounding_judge", "copied",
                                   "copied_exercise", "skill_rule", "skill_judge", "skill_covered", "leaked", "generated_difficulty",
                                   "difficulty_judge", "yardstick_judge", "difficulty_gap", "difficulty_fit",
                                   "solver_escalated")}
    row.update(empty)
    row["task_correct"] = False
    if task is None:
        if (cfg.get("judge") or {}).get("difficulty"):
            row["difficulty_fit"] = 0.0  # as task_correct: a condition cannot gain by failing
        return row
    correct, no_majority = _answer(task, solver)
    row.update(answer_correct=correct, no_majority=no_majority, task_correct=bool(correct),
               generated_difficulty=task.get("difficulty"))
    if solver and solver.get("cascade"):
        row["solver_escalated"] = bool(solver.get("escalated"))
    if judge:
        rated, stick = judge.get("difficulty_judge"), judge.get("yardstick_judge")
        row["difficulty_judge"], row["yardstick_judge"] = rated, stick
        if rated is not None and stick is not None:
            # 1 = same judged level as the bank exercise at the requested difficulty; -0.25 per level apart
            row["difficulty_gap"] = int(rated) - int(stick)
            row["difficulty_fit"] = 1.0 - abs(int(rated) - int(stick)) / 4.0
    if gen["docs"]:
        threshold = float(cfg["nli_threshold"])
        if models and models.get("claims") is not None:
            row["grounding_nli"] = _share([c["max_entailment"] >= threshold for c in models["claims"]])
        if judge and judge.get("claims") is not None:
            row["grounding_judge"] = _share([c["supported"] for c in judge["claims"]])
        copy = cfg["copy"]
        copying = copying_metrics(str(task["prompt"]), gen["docs"], min_common_tokens=int(copy["min_common_tokens"]),
                                  rouge_l_threshold=float(copy["rouge_l_threshold"]),
                                  min_run_numbers=int(copy.get("min_run_numbers", 2)))
        row["copied"], row["copied_exercise"] = copying["copied"], copying["copied_exercise"]
    # subject "khan:..." lets every rule apply (generated tasks have no MATH subject or level)
    rule_tag = mapper.tag_text(str(task["prompt"]), "khan:generated", None, False)[0] if mapper else None
    row["skill_rule"] = rule_tag == gen["skill_tag"] if mapper else None
    row["skill_judge"] = judge.get("skill_judge") if judge else None
    if row["skill_rule"] is not None and row["skill_judge"] is not None:
        row["skill_covered"] = row["skill_rule"] if row["skill_rule"] == row["skill_judge"] else None
    if gen["mode"] == "socratic" and gen.get("dialogue"):
        events = [{"role": e["role"], "content": e["content"]} for e in gen["dialogue"]]
        row["leaked"] = socratic_answer_leakage(events, task.get("answer_key"),
                                                given=str(task.get("prompt", "")))["leaked"]
    return row


def score_runs(cfg: dict[str, Any], split: str, mapper: Any = None) -> pd.DataFrame:
    """One row per generated record of every condition and seed found in ``runs_dir``."""
    manifest_path = cfg["runs_dir"] / "retrieval_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    rows = []
    for condition in cfg["conditions"]:
        system = cfg["retrieval"].get(condition)
        retrieval_seconds = float(manifest.get(system, {}).get("seconds_per_query", math.nan)) if system else 0.0
        for seed in cfg["seeds"]:
            gens = [g for g in read_jsonl(output_path(cfg["runs_dir"], condition, seed, "generate"))
                    if split in ("all", g["split"])]
            if not gens:
                continue
            extra = {stage: {r["request_id"]: r for r in read_jsonl(output_path(cfg["runs_dir"], condition, seed,
                                                                                 stage))}
                     for stage in ("solve", "judge", "models")}
            group = [record_metrics(g, extra["solve"].get(g["request_id"]), extra["judge"].get(g["request_id"]),
                                    extra["models"].get(g["request_id"]), cfg, mapper, retrieval_seconds)
                     for g in gens]
            embedded = [(g, extra["models"][g["request_id"]]["embedding"]) for g in gens
                        if (extra["models"].get(g["request_id"]) or {}).get("embedding")]
            dup_ids: set[str] = set()
            if len(embedded) > 1:
                pairs = duplicate_pairs([{"request_id": g["request_id"], "skill_tag": g["skill_tag"]}
                                         for g, _ in embedded], [e for _, e in embedded],
                                        threshold=float(cfg["duplicate_threshold"]))
                dup_ids = {p["left_id"] for p in pairs} | {p["right_id"] for p in pairs}
            have_embedding = {g["request_id"] for g, _ in embedded}
            for row in group:
                if row["request_id"] in have_embedding:
                    row["duplicate"] = row["request_id"] in dup_ids
                else:
                    row["duplicate"] = None
            rows += group
    return pd.DataFrame(rows)


def summarize(records: pd.DataFrame) -> pd.DataFrame:
    """condition x mode x metric: mean of the per-seed means, sd over seeds, number of known values."""
    out = []
    for mode in ("all", "practice", "socratic"):
        sub = records if mode == "all" else records[records["mode"] == mode]
        for condition, by_cond in sub.groupby("condition"):
            for metric in METRICS:
                values = pd.to_numeric(by_cond[metric].map(lambda v: np.nan if v is None else float(v)),
                                       errors="coerce")
                per_seed = values.groupby(by_cond["seed"]).mean().dropna()
                out.append({"condition": condition, "mode": mode, "metric": metric,
                            "mean": round(float(per_seed.mean()), 4) if len(per_seed) else math.nan,
                            "sd_seeds": round(float(per_seed.std(ddof=1)), 4) if len(per_seed) > 1 else math.nan,
                            "seeds": int(len(per_seed)), "n": int(values.notna().sum())})
    return pd.DataFrame(out)


def h7_tests(records: pd.DataFrame, primary: str, n: int, seed: int, pairs=H7_PAIRS) -> pd.DataFrame:
    """Paired bootstrap over requests of the H7 comparisons (``pairs``), Holm-adjusted as one family."""
    rows = []
    rng = np.random.default_rng(seed)
    for code, metric, left, right in pairs:
        metric = f"grounding_{primary}" if metric == "grounding" else metric
        row = {"hypothesis": code, "metric": metric, "left": left, "right": right}
        values = pd.to_numeric(records[metric].map(lambda v: np.nan if v is None else float(v)), errors="coerce")
        per_request = values.groupby([records["condition"], records["request_id"]]).mean()
        a = per_request.get(left, pd.Series(dtype=float)).dropna()
        b = per_request.get(right, pd.Series(dtype=float)).dropna()
        common = a.index.intersection(b.index)
        if not len(common):
            rows.append({**row, "requests": 0})
            continue
        d = (a.loc[common] - b.loc[common]).to_numpy()
        boot = d[rng.integers(0, len(d), size=(n, len(d)))].mean(axis=1)
        rows.append({**row, "requests": int(len(common)),
                     "left_mean": round(float(a.loc[common].mean()), 4), "right_mean": round(float(b.loc[common].mean()), 4),
                     "diff": round(float(d.mean()), 4), "ci_low": round(float(np.quantile(boot, 0.025)), 4),
                     "ci_high": round(float(np.quantile(boot, 0.975)), 4), "p": p_two_sided(boot)})
    table = pd.DataFrame(rows)
    if "p" in table and table["p"].notna().any():
        mask = table["p"].notna()
        table.loc[mask, "p_holm"] = holm(table.loc[mask, "p"].to_numpy())
        table["supported"] = (table["p_holm"] < 0.05) & (table["diff"] > 0)
    return table


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="llm_eval")
    ap.add_argument("--split", choices=["dev", "eval", "all"], default="dev")
    ap.add_argument("--no-rule-mapper", action="store_true", help="skip SkillMapper (skill_rule stays empty)")
    args = ap.parse_args(argv)
    cfg = load_run_config(args.config)
    mapper = None
    if not args.no_rule_mapper:
        from lmsrag.skill_mapping import SkillMapper
        mapper = SkillMapper()
    records = score_runs(cfg, args.split, mapper)
    if records.empty:
        raise SystemExit(f"no generated records for split {args.split} in {cfg['runs_dir']}")
    tables = Path(cfg["tables_dir"])
    tables.mkdir(parents=True, exist_ok=True)
    suffix = "" if args.split == "eval" else f"_{args.split}"
    records.to_csv(cfg["runs_dir"] / f"d_llm_records{suffix}.csv", index=False)
    summary = summarize(records)
    summary.to_csv(tables / f"d_llm_auto{suffix}.csv", index=False)
    print(summary[summary["mode"] == "all"].pivot(index="metric", columns="condition", values="mean").to_string())
    if args.split == "eval":
        b = cfg["bootstrap"]
        h7 = h7_tests(records, cfg["grounding_primary"], int(b["n"]), int(b["seed"]))
        h7.to_csv(tables / "d_llm_h7.csv", index=False)
        print(h7.to_string(index=False))
        if records["difficulty_fit"].notna().any():
            h7d = h7_tests(records, cfg["grounding_primary"], int(b["n"]), int(b["seed"]), pairs=H7D_PAIRS)
            h7d.to_csv(tables / "d_llm_h7d.csv", index=False)
            print(h7d.to_string(index=False))
    if records["difficulty_judge"].notna().any():
        curve = difficulty_by_level(records)
        curve.to_csv(tables / f"d_llm_difficulty_by_level{suffix}.csv", index=False)
        print(curve.to_string(index=False))
    return 0


def difficulty_by_level(records: pd.DataFrame) -> pd.DataFrame:
    """Judged level of the generated task against the judged level of its yardstick, per condition and the bank
    level of the yardstick (the requested level): mean ratings, mean gap, fit, and records."""
    rated = records[records["difficulty_judge"].notna() & records["yardstick_judge"].notna()].copy()
    rows = []
    for (condition, level), group in rated.groupby(["condition", "requested_level"], dropna=False):
        rows.append({"condition": condition, "requested_level": level, "n": len(group),
                     "yardstick_judge": round(float(group["yardstick_judge"].astype(float).mean()), 3),
                     "difficulty_judge": round(float(group["difficulty_judge"].astype(float).mean()), 3),
                     "difficulty_gap": round(float(group["difficulty_gap"].astype(float).mean()), 3),
                     "difficulty_fit": round(float(group["difficulty_fit"].astype(float).mean()), 3)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    raise SystemExit(main())
