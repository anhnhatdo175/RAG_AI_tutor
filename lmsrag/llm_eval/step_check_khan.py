"""Held-out check of the Socratic step check (``layer6_feedback.step_check``) on Khan's worked solutions.

Every equation in the hints of a rendered Khan problem is a right step of its solution; the same equation with its
last number raised by one is a wrong step. The check was written on one demo task, so these 3,313 problems were not
seen while writing it. Lettered equations are counted apart when the problem's own equation confirms the unknown
(task_unknowns: "Solve for x: 4x + 5 = 7"), the only case where a false one is judged wrong. Counts the verdicts on both, and lists the
errors: a right step judged wrong (the learner is told a right step is wrong) and a wrong step judged right.

    python -m lmsrag.llm_eval.step_check_khan [--problems lmsrag/data/khan_v2/khan_rendered.jsonl]

No LLM, no network. Results: reports/RESULTS.md (12/12/2026).
"""
from __future__ import annotations

import argparse
import collections
import json
import random
import re
from pathlib import Path

from lmsrag.layer6_feedback.step_check import _key_value, check_step, task_unknowns

DEFAULT_PROBLEMS = Path(__file__).resolve().parents[1] / "data" / "khan_v2" / "khan_rendered.jsonl"
_SEGMENT = re.compile(r"\$([^$]+)\$")
# Hint segments that are not one plain equation: text, layout, relations other than "=", the "?" of the question.
_SKIP = re.compile(r"\\(?:text|begin|end|underline|overline|boxed|mathrm|cancel|approx|neq|le|ge|lt|gt|pm)|[<>?]|\\\\")
_NUMBER = re.compile(r"(?<![\d.])(\d+)(?![\d.])")


def hint_equations(hints: list[str]) -> list[str]:
    """The equations of a problem's hints, as written (the step check removes the colours itself)."""
    found = []
    for hint in hints:
        for segment in _SEGMENT.findall(hint):
            if "=" in segment and not _SKIP.search(segment):
                found.append(segment.strip())
    return list(dict.fromkeys(found))


def perturbed(equation: str) -> str | None:
    """The equation with its last number raised by one: a wrong step."""
    numbers = list(_NUMBER.finditer(equation))
    if not numbers:
        return None
    last = numbers[-1]
    return equation[:last.start()] + str(int(last.group(1)) + 1) + equation[last.end():]


def has_letter(equation: str) -> bool:
    return bool(re.search(r"[A-Za-z]", re.sub(r"\\[A-Za-z]+", "", equation)))


def evaluate(problems: list[dict]) -> tuple[collections.Counter, dict[str, list[tuple[str, str, str]]], dict]:
    counts: collections.Counter = collections.Counter()
    errors: dict[str, list[tuple[str, str, str]]] = collections.defaultdict(list)
    info = {"one_number_key": 0, "other_key": 0, "confirmed": 0, "types": set()}
    for problem in problems:
        if _key_value(problem.get("answer")) is None:
            info["other_key"] += 1
            continue
        info["one_number_key"] += 1
        # The statement as the bank builds it (build_khan_corpus): the work area holds the equation of "Solve for x".
        question = (problem.get("workarea_text") or problem.get("question") or "").strip()
        key = problem["answer"]
        confirmed = bool(task_unknowns(question, key))
        info["confirmed"] += confirmed
        for equation in hint_equations(problem.get("hints") or []):
            kind = ("letter, unknown confirmed" if confirmed else "letter") if has_letter(equation) else "numbers"
            info["types"].add(problem["slug"])
            verdict = check_step(f"${equation}$", key, question)
            counts[(kind, "right step", verdict)] += 1
            if verdict is False:
                errors[f"{kind}: right step judged wrong"].append((problem["slug"], key, equation))
            wrong = perturbed(equation)
            if wrong and wrong != equation:
                verdict = check_step(f"${wrong}$", key, question)
                counts[(kind, "wrong step", verdict)] += 1
                if verdict is True:
                    errors[f"{kind}: wrong step judged right"].append((problem["slug"], key, wrong))
    return counts, errors, info


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--problems", type=Path, default=DEFAULT_PROBLEMS)
    args = parser.parse_args()
    problems = [json.loads(line) for line in args.problems.open(encoding="utf-8")]
    counts, errors, info = evaluate(problems)
    print(f"{len(problems)} problems: {info['one_number_key']} with a key of one real number, {info['other_key']} "
          f"without; {len(info['types'])} exercise types with hint equations; the task's own equation confirms "
          f"the unknown in {info['confirmed']}")
    for kind in ("letter, unknown confirmed", "letter", "numbers"):
        for case in ("right step", "wrong step"):
            total = sum(n for key, n in counts.items() if key[:2] == (kind, case))
            if total:
                shares = [100 * counts[(kind, case, verdict)] / total for verdict in (True, False, None)]
                print(f"{kind:25} {case:10} n={total:5}  right {shares[0]:5.1f}%  wrong {shares[1]:5.1f}%  "
                      f"left to the LLM {shares[2]:5.1f}%")
    random.seed(0)
    for name, items in sorted(errors.items()):
        types = collections.Counter(slug for slug, _, _ in items)
        print(f"\n{name}: {len(items)} in {len(types)} exercise types {types.most_common(6)}")
        for slug, key, equation in random.sample(items, min(6, len(items))):
            print(f"   {slug[:38]:38} key={key:<10} {equation[:90]!r}")


if __name__ == "__main__":
    main()
