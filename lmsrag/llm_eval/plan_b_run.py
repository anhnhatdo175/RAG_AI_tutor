"""Build the blinded pilot; no model for dialogue is invoked without --generate."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import random
import time

from lmsrag.corpus.plan_b_pool import PILOT, STANDARD, eligible_items
from lmsrag.layer5_generation.socratic import build_tutor_prompt, parse_reply, socratic_style_issues
from lmsrag.layer6_feedback.step_check import inspect_step
from lmsrag.llm_eval.text_metrics import socratic_answer_leakage
from lmsrag.retrieval.step_aware import classify, context

METRICS = ("step_ok", "math_ok", "helpful", "leak", "overshoot")
ATTEMPTS = 3  # the first reply and at most two repair tries, the same in every condition


def cases(prefix=None, *, scenarios_path: Path | None = None, catalog: str = "pilot"):
    pool_path = STANDARD if catalog == "standard" else PILOT
    allowed = eligible_items(pool_path)
    src = Path(scenarios_path) if scenarios_path is not None else PILOT.with_name("scenarios.jsonl")
    rows = [json.loads(line) for line in src.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    if len({r["case_id"] for r in rows}) != len(rows):
        raise ValueError("Duplicate case id")
    if any((r["skill_tag"], r["item_id"]) not in allowed for r in rows):
        raise ValueError("Scenario outside the eligible pool")
    return [r for r in rows if not prefix or r["case_id"].startswith(tuple(prefix.split(",")))]


def contexts(pipeline, item, row):
    # S2 and S3 differ only by how OTHER examples are selected. Keep private step hints
    # out of both so that the experiment isolates the effect of the adaptive retrieval.
    cue = classify(row["skill_tag"], row["student_message"])
    for adaptive in (False, True):
        docs, trace = context(
            pipeline,
            item,
            row["mastery"],
            row["step_index"],
            cue,
            adaptive=adaptive,
            student_message=row.get("student_message", ""),
        )
        if trace["retrieval"] == "unavailable":
            raise RuntimeError("Retriever unavailable; cannot label the result as a retrieval experiment")
        solution = [d for d in docs if d["doc_id"].startswith("private_solution/")]
        if not solution:
            raise ValueError("No reference solution")
        if not adaptive:
            yield "S0", [], None
            yield "S1", solution, item["gold_answer"]
        examples = [d for d in docs if d["doc_id"].startswith("example/")]
        yield "S3" if adaptive else "S2", solution + examples, item["gold_answer"]


def prepare(pipeline, scenarios):
    bank = {(i["skill_tag"], i["item_id"]): i for i in pipeline.content.bank}
    for row in scenarios:
        item = bank[row["skill_tag"], row["item_id"]]
        # Scenarios added on 16/12/2026 take the statement from the bank; older ones must still match it.
        row = {**row, "problem": row.get("problem", item["statement"])}
        if row["problem"] != item["statement"]:
            raise ValueError("Scenario has drifted from the exercise bank")
        for condition, docs, key in contexts(pipeline, item, row):
            # S1/S2/S3 mirror the real service by running deterministic step_check when the key is known;
            # S0 (pure LLM) has no answer key so checked_step stays None.
            inspection = inspect_step(row["student_message"], key, row["problem"]) if key is not None else None
            checked = inspection.verdict if inspection is not None else None
            wrong_eq = inspection.wrong if inspection is not None else None
            right_eqs = list(inspection.right) if inspection is not None else []
            prompt = build_tutor_prompt(
                {"prompt": row["problem"], "skill_tag": row["skill_tag"]},
                key,
                [],
                row["student_message"],
                docs,
                language="vi",
                checked_step=checked,
                wrong_equation=wrong_eq,
                right_equations=right_eqs,
            )
            yield {
                **row,
                "condition": condition,
                "sources": [d["doc_id"] for d in docs],
                "docs": docs,
                "answer_key": key,
                "checked_step": checked,
                "wrong_equation": wrong_eq,
                "right_equations": right_eqs,
                "prompt": prompt,
                "answer": item["gold_answer"],
            }


def _repair_prompt(row, issues):
    if "docs" not in row:  # prepared before 16/12/2026: prepare again in a new folder
        raise ValueError("private.jsonl has no docs; run the preparation step again in a new --out folder")
    return build_tutor_prompt(
        {"prompt": row["problem"], "skill_tag": row["skill_tag"]},
        row["answer_key"],
        [],
        row["student_message"],
        row["docs"],
        language="vi",
        repair=issues,
        checked_step=row.get("checked_step"),
        wrong_equation=row.get("wrong_equation"),
        right_equations=row.get("right_equations") or (),
    )


def write_csv(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def generate(folder, reply):
    inputs = [json.loads(x) for x in (folder / "private.jsonl").read_text(encoding="utf8").splitlines()]
    random.Random(20261216).shuffle(inputs)
    sheet, key = [], []
    for i, row in enumerate(inputs):
        number = f"R{i+1:03}"
        then = time.perf_counter()
        # Same rule for every condition: at most one repair try with the reasons of the first reply. Refusals and
        # parse failures are kept; no fallback hints in a controlled comparison.
        issues, attempts, judged = [], 0, None
        for attempts in range(1, ATTEMPTS + 1):
            prompt = row["prompt"] if attempts == 1 else _repair_prompt(row, issues)
            raw = reply(prompt)
            try:
                parsed = parse_reply(raw, judge_step=True)
                message, judged, invalid = parsed["tutor_message"], parsed["step_correct"], False
                issues = []
                checked = row.get("checked_step")
                if checked is not None and judged != checked:
                    issues.append("step_correct contradicts checked_step")
                issues.extend(socratic_style_issues(
                    message, problem=row["problem"], student_message=row["student_message"], step_correct=judged,
                    example_texts=[d["text"] for d in row.get("docs", []) if d["doc_id"].startswith("example/")]))
            except ValueError:
                invalid, message, judged = True, "[Phản hồi không đúng định dạng]", None
                issues = ["reply is not valid JSON with the required fields"]
            if not issues:
                break
        seconds = time.perf_counter() - then
        flag = socratic_answer_leakage([{"role": "assistant", "content": message}],
                                       row["answer"], given=row["problem"])["leaked"]
        key.append(dict(id=number, case_id=row["case_id"], item_id=row["item_id"], condition=row["condition"],
                        seconds=round(seconds, 3), invalid=invalid, auto_leak=flag, attempts=attempts,
                        style_issues="; ".join(issues), student_state=row.get("student_state", ""),
                        model_step_correct=judged))
        sheet.append(dict(id=number, problem=row["problem"], message=row["student_message"],
                          acceptable=" | ".join(row["acceptable_next"]), reply=message,
                          **dict.fromkeys(METRICS, ""), note=""))
    write_csv(folder / "private_key.csv", key)
    for name in ("rater_a", "rater_b"):
        write_csv(folder / (name + ".csv"), sheet)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--generate", action="store_true", help="Run the configured service LLM on prepared prompts")
    p.add_argument("--cases", help="Only case ids starting with these prefixes, e.g. H or P01,P05")
    p.add_argument("--scenarios", type=Path, default=None, help="Path to scenarios JSONL (default: pilot scenarios.jsonl)")
    p.add_argument("--catalog", choices=("pilot", "standard"), default="pilot")
    args = p.parse_args()
    if args.generate:
        from lmsrag.service.engine import ollama_reply
        if (args.out / "private_key.csv").exists():
            p.error("Choose a fresh output directory")
        generate(args.out, ollama_reply)
        return
    from lmsrag.service.models_v2 import V2Pipeline
    pipeline = V2Pipeline.from_artifacts(state_store=None)
    args.out.mkdir(exist_ok=True, parents=True)
    rows = list(prepare(pipeline, cases(args.cases, scenarios_path=args.scenarios, catalog=args.catalog)))
    with (args.out / "private.jsonl").open("x", encoding="utf8") as out:
        for row in rows:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
    print(len(rows), "contexts prepared. No tutor responses generated.")


if __name__ == "__main__":
    main()
