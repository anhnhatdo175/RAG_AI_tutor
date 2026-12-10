"""Skill check of the exercise bank: does a bank exercise practise the skill it is tagged with? (exploratory)

The H7 v2 judge found 21 of the 98 skill-reference pairs of C3 off-skill, and the tasks generated from those references
were off-skill 57 % of the time against 5.4 % (card llm_eval, section 5). This module rates the whole bank the same way,
so the review in ``lmsrag/data/mappings/bank_skill_review.csv`` covers every problem type ZPD selection can pick, not
only the references the eval happened to use.

The judge is the eval's ``skill_judge``: same model, prompt, schema and seed. Khan exercises are tagged per (template,
problem type) by the skill map, so two exercises of each (skill, template, type) are rated (smallest chunk ids);
GSM8K exercises are tagged one by one by text rules, so each one is rated. Pseudo tags (``khan:<slug>``,
``junyi:<topic>``) name the template itself and are not rated. The output only flags: a person decides in the review
table, since the judge reads skill names narrowly (card llm_eval, section 5).

Output: ``<tables_dir>/d_v2_bank_skill.csv``, one row per rated (exercise, skill). Calls are cached in
``<runs_dir>/bank_skill.judge.jsonl``, so a stopped run resumes.

    python -m lmsrag.llm_eval.bank_skill --config llm_eval_v2 [--budget 0.08]
"""
from __future__ import annotations

import argparse
import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Sequence

import pandas as pd

from lmsrag.datasets.build import REPO, load_config
from lmsrag.llm_eval.run import SKILL_SCHEMA, append, load_run_config, make_chat, read_jsonl, skill_prompt, usage_of

KHAN_SAMPLES = 2
PSEUDO_PREFIXES = ("khan:", "junyi:")


def is_canonical(tag: Any) -> bool:
    return isinstance(tag, str) and bool(tag) and not tag.startswith(PSEUDO_PREFIXES)


def rating_plan(bank: pd.DataFrame, samples: int = KHAN_SAMPLES) -> pd.DataFrame:
    """(exercise, skill) pairs to rate: ``samples`` exercises per Khan (skill, template, type), every other one."""
    long = bank.explode("skill_tags").rename(columns={"skill_tags": "rated_skill"})
    long = long[long["rated_skill"].map(is_canonical)].sort_values(["rated_skill", "chunk_id"])
    khan = long["source"] == "khan"
    picked = long[khan].groupby(["rated_skill", "khan_slug", "problem_type"], dropna=False).head(samples)
    plan = pd.concat([picked, long[~khan]])
    columns = ["rated_skill", "source", "khan_slug", "problem_type", "chunk_id", "text"]
    return plan[columns].rename(columns={"rated_skill": "skill_tag"}).reset_index(drop=True)


def verdict_of(response: dict[str, Any]) -> bool | None:
    try:
        value = json.loads(response["message"]["content"])["practises_skill"]
    except (ValueError, KeyError, TypeError):
        return None
    return value if isinstance(value, bool) else None


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--config", default="llm_eval_v2")
    parser.add_argument("--budget", type=float, default=0.08, help="stop starting calls past this many USD")
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--data-config", default="configs/data.yaml")
    args = parser.parse_args(argv)

    cfg = load_run_config(args.config)
    out_root = REPO / load_config(REPO / args.data_config)["output_dir"]
    bank = pd.read_json(out_root / "exercise_bank_v2.jsonl", lines=True,
                        dtype={"chunk_id": str, "doc_id": str, "problem_type": str})
    plan = rating_plan(bank)
    cache = Path(cfg["runs_dir"]) / "bank_skill.judge.jsonl"
    done = {(row["chunk_id"], row["skill_tag"]): row for row in read_jsonl(cache)}
    todo = [row for row in plan.itertuples(index=False) if (row.chunk_id, row.skill_tag) not in done]
    print(f"{len(plan)} (exercise, skill) pairs, {len(done)} cached, {len(todo)} to rate")

    chat = make_chat(cfg["judge"])
    seed = int(cfg["judge"].get("options", {}).get("seed", 0))
    spent = sum(float(row.get("cost") or 0.0) for row in done.values())
    lock = threading.Lock()

    def rate(row) -> None:
        nonlocal spent
        with lock:
            if spent >= args.budget:
                return
        response = chat(skill_prompt(row.text, row.skill_tag), SKILL_SCHEMA, seed)
        record = {"chunk_id": row.chunk_id, "skill_tag": row.skill_tag, "practises_skill": verdict_of(response),
                  "cost": float(usage_of(response).get("cost") or 0.0)}
        with lock:
            spent += record["cost"]
            append(cache, record)
            done[(row.chunk_id, row.skill_tag)] = record

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(rate, todo))

    plan["practises_skill"] = [done.get((c, s), {}).get("practises_skill") for c, s in
                               zip(plan["chunk_id"], plan["skill_tag"])]
    table = plan.drop(columns="text")
    target = Path(cfg["tables_dir"]) / "d_v2_bank_skill.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(target, index=False)
    rated = table["practises_skill"].notna()
    print(f"rated {int(rated.sum())}/{len(table)}, off-skill {int((table['practises_skill'] == False).sum())}, "  # noqa: E712
          f"cost {spent:.5f} USD -> {target}")


if __name__ == "__main__":
    main()
