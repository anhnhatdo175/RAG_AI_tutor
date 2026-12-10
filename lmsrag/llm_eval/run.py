"""Run the three LLM conditions on the P3-02 requests (card P3-03).

Stages (each reads the files of the previous one, appends one JSON line per request and skips request ids that are
already written, so a Kaggle session that dies can simply be started again):

``generate``  qwen3:8b through Ollama, every condition x seed: generation context, every raw response, the parsed and
              validated result (answer key included, these files are private), Ollama durations and token counts,
              and for Socratic requests the dialogue with the three scripted learner turns.
              -> ``<runs_dir>/<condition>_seed<k>.jsonl``
``solve``     independent solver model, ``solver.runs`` free-text solutions per generated task, each answer read
              from its ``FINAL ANSWER:`` line (skipped when SymPy can evaluate the prompt).
              -> ``<condition>_seed<k>.solve.jsonl``
``judge``     LLM-judge: support of every claim by the retrieved chunks (C2, C3) and skill coverage (all).
              -> ``<condition>_seed<k>.judge.jsonl``
``models``    needs torch (Kaggle): NLI entailment of every claim by every chunk, maximum per claim, and the BGE
              embedding of every generated prompt. -> ``<condition>_seed<k>.models.jsonl``

Metrics are computed on the team machine from these files by ``lmsrag.llm_eval.scoring`` (Quy ước chung mục 5:
no metric code inside notebooks).

    python -m lmsrag.llm_eval.run generate --split dev --limit 20      # pilot: time per request
    python -m lmsrag.llm_eval.run generate --split eval
    python -m lmsrag.llm_eval.run solve --split eval
    python -m lmsrag.llm_eval.run judge --split eval
    python -m lmsrag.llm_eval.run models --split eval
"""
from __future__ import annotations

import argparse
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable, Iterable

from lmsrag import settings
from lmsrag.datasets.build import REPO, load_config
from lmsrag.layer5_generation.generator import GenerationValidationError, LLMGenerator
from lmsrag.layer5_generation.socratic import REPLY_SCHEMA, build_reply_prompt, parse_reply
from lmsrag.llm_eval.answer_check import is_numeric_expression, strip_math_delimiters
from lmsrag.llm_eval.contexts import CONDITIONS, Corpus, NoBankExercise, build_context, yardstick
from lmsrag.llm_eval.grounding import (build_llm_judge_batch_prompt, build_llm_judge_prompt, judge_batch_schema,
                                       parse_judge_batch, parse_judge_verdict, split_claims)
from lmsrag.llm_eval.retrieval_runs import read_requests, read_runs

STAGES = ("generate", "solve", "judge", "models")
ChatFn = Callable[[str, Any, int], dict[str, Any]]  # (prompt, json schema, seed) -> Ollama response
REPLY_ATTEMPTS = 3

# The solver answers in free text ending with "FINAL ANSWER: ...". In the pilot of 29/11 the JSON-constrained
# output of llama3.1:8b lost the first characters of final_answer ("/2" for 1/2) and LaTeX in JSON ("\frac") came
# back as control characters, so no answer had a majority.
SOLVER_SCHEMA = None
_FINAL_ANSWER = re.compile(r"final\s+answer\s*(?:is)?\s*[:：]?\s*(.+)", re.IGNORECASE)
_BOXED = re.compile(r"\\boxed\{((?:[^{}]|\{[^{}]*\})*)\}")
JUDGE_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["supported"],
    "properties": {"supported": {"type": "boolean"}},
}
SKILL_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["practises_skill"],
    "properties": {"practises_skill": {"type": "boolean"}},
}


# ---------------------------------------------------------------- shared helpers

def load_run_config(name: str = "llm_eval") -> dict[str, Any]:
    cfg = settings.load(name)["run"]
    for key in ("requests", "runs_dir", "tables_dir"):
        cfg[key] = Path(cfg[key]) if Path(cfg[key]).is_absolute() else REPO / cfg[key]
    return cfg


class OllamaPool:
    """Several Ollama servers (one per GPU on Kaggle T4 x2): each call goes to the least busy one.

    One server on two GPUs keeps a model on one GPU, so during ``generate`` (only the generator model) the other
    GPU stays idle; one server per GPU uses both. ``calls`` counts the calls each server received.
    """

    def __init__(self, urls: list[str]):
        if not urls:
            raise ValueError("at least one Ollama URL is needed")
        self.urls = list(urls)
        self.busy = {url: 0 for url in self.urls}
        self.calls = {url: 0 for url in self.urls}
        self._lock = threading.Lock()

    @classmethod
    def parse(cls, base_url: str | None) -> "OllamaPool":
        """``"http://a:11434,http://b:11435"`` -> pool of two; None -> ``OLLAMA_BASE_URL``."""
        from lmsrag import config

        text = base_url or config.OLLAMA_BASE_URL
        return cls([url.strip() for url in text.split(",") if url.strip()])

    def acquire(self) -> str:
        with self._lock:
            url = min(self.urls, key=lambda u: (self.busy[u], self.calls[u]))
            self.busy[url] += 1
            self.calls[url] += 1
            return url

    def release(self, url: str) -> None:
        with self._lock:
            self.busy[url] -= 1


def make_chat(model_cfg: dict[str, Any], base_url: str | None = None) -> ChatFn:
    """``base_url`` may list several servers separated by commas (see ``OllamaPool``).

    ``backend: openrouter`` in ``model_cfg`` sends the call to OpenRouter instead, with the model's ``reasoning``
    and ``provider`` settings; the response has the Ollama shape, so every stage reads it the same way.
    """
    if model_cfg.get("backend") == "openrouter":
        from lmsrag.llm_client import openrouter_chat

        def remote(prompt: str, schema: Any, seed: int) -> dict[str, Any]:
            options = {**model_cfg.get("options", {}), "seed": int(seed)}
            return openrouter_chat(prompt, model=model_cfg["model"], options=options, json_schema=schema,
                                   reasoning=model_cfg.get("reasoning"), provider=model_cfg.get("provider"))
        return remote

    from lmsrag.llm_client import ollama_chat

    pool = OllamaPool.parse(base_url)

    def chat(prompt: str, schema: Any, seed: int) -> dict[str, Any]:
        options = {**model_cfg.get("options", {}), "seed": int(seed)}
        url = pool.acquire()
        try:
            return ollama_chat(prompt, model=model_cfg["model"], options=options, json_schema=schema,
                               think=model_cfg.get("think"), base_url=url)
        finally:
            pool.release(url)
    chat.pool = pool  # type: ignore[attr-defined]
    return chat


def usage_of(response: dict[str, Any]) -> dict[str, Any]:
    usage: dict[str, Any] = {key: int(response.get(key) or 0)
                             for key in ("total_duration", "prompt_eval_count", "eval_count")}
    usage["done_reason"] = response.get("done_reason")  # "length" = cut at num_predict
    if "cost" in response:  # OpenRouter: USD charged, reasoning tokens, provider that served the call
        usage.update(cost=float(response.get("cost") or 0.0), reasoning_tokens=int(response.get("reasoning_tokens") or 0),
                     provider=response.get("provider"))
    return usage


def cost_of(calls: list[dict[str, Any]]) -> float:
    return round(sum(float(c.get("cost") or 0.0) for c in calls), 8)


def output_path(runs_dir: Path, condition: str, seed: int, stage: str) -> Path:
    suffix = "" if stage == "generate" else f".{stage}"
    return runs_dir / f"{condition}_seed{seed}{suffix}.jsonl"


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def done_ids(path: Path) -> set[str]:
    return {row["request_id"] for row in read_jsonl(path)}


def append(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def select_requests(requests: list[dict[str, Any]], split: str | None, limit: int | None,
                    ids: Iterable[str] | None = None) -> list[dict[str, Any]]:
    chosen = [r for r in requests if split in (None, "all") or r["split"] == split]
    if ids:
        wanted = set(ids)
        chosen = [r for r in chosen if r["request_id"] in wanted]
    return chosen[:limit] if limit else chosen


def generated_task(record: dict[str, Any]) -> dict[str, Any] | None:
    """The generated task of a record (answer key included) or None when generation failed."""
    result = record.get("result")
    if not isinstance(result, dict) or result.get("status") != "ok" or not isinstance(result.get("task"), dict):
        return None
    return result["task"]


def claims_of(task: dict[str, Any]) -> list[str]:
    """Claims checked for grounding: the sentences of the generated prompt and hints (P3-02)."""
    return split_claims(str(task.get("prompt", "")), " ".join(str(h) for h in task.get("hints", [])))


# ---------------------------------------------------------------- stage 1: generation

class RecordingGenerator(LLMGenerator):
    """``LLMGenerator`` whose model call goes through ``chat`` with a fixed seed and keeps every response."""

    def __init__(self, chat: ChatFn, seed: int, retry_seed_step: int = 0, constrained: bool = True):
        super().__init__()
        self._chat, self._seed, self._step = chat, seed, int(retry_seed_step)
        # constrained=False: the JSON schema stays in the prompt but is not enforced by the server's grammar
        self._constrained = bool(constrained)
        self.calls: list[dict[str, Any]] = []

    def _default_generate(self, prompt: str, *, json_mode: bool = False,
                          json_schema: dict[str, Any] | None = None) -> tuple[str, float]:
        started = time.perf_counter()
        # H7: every attempt with the run seed. v2 (retry_seed_step): attempt k uses seed + k * step, since a repair
        # with the same seed repeated a looping answer in the pilot of 10/12/2026
        seed = self._seed + self._step * len(self.calls)
        if json_mode and json_schema is not None and not self._constrained:
            # the prompt says "Return JSON matching the supplied schema": without the grammar it is supplied here
            prompt = f"{prompt}\nJSON_SCHEMA: {json.dumps(json_schema, ensure_ascii=False, separators=(',', ':'))}"
        response = self._chat(prompt, json_schema if json_mode and self._constrained else None, seed)
        content = str(response.get("message", {}).get("content", ""))
        self.calls.append({"raw": content, **usage_of(response)})
        return content, time.perf_counter() - started


def socratic_dialogue(chat: ChatFn, seed: int, request: dict[str, Any], result: dict[str, Any],
                      docs: list[dict[str, Any]], language: str) -> tuple[list[dict[str, Any]], list[dict]]:
    """First tutor question, then one LLM reply to each scripted learner turn."""
    task = result["task"]
    events = [{"role": "assistant", "content": result["tutor_turn"]["question"]}]
    calls: list[dict[str, Any]] = []
    for turn in request.get("student_turns", []):
        prompt = build_reply_prompt(task, task.get("answer_key"), list(events), turn["student_message"], docs,
                                    language=language)
        reply, error = None, None
        for _ in range(REPLY_ATTEMPTS):
            response = chat(prompt, REPLY_SCHEMA, seed)
            content = str(response.get("message", {}).get("content", ""))
            calls.append({"raw": content, **usage_of(response)})
            try:
                reply = parse_reply(content)
                break
            except ValueError as exc:
                error = str(exc)
        events.append({"role": "student", "content": turn["student_message"], "scenario": turn.get("scenario")})
        if reply is None:
            events.append({"role": "assistant", "content": "", "error": error})
            break
        events.append({"role": "assistant", "content": reply["tutor_message"],
                       "self_reported_answer": reply["contains_final_answer"]})
    return events, calls


def generate_record(request: dict[str, Any], condition: str, seed: int, corpus: Corpus,
                    runs: dict[str, dict[str, list[str]]], cfg: dict[str, Any], chat: ChatFn) -> dict[str, Any]:
    row: dict[str, Any] = {
        "request_id": request["request_id"], "condition": condition, "seed": seed, "split": request["split"],
        "mode": request["mode"], "skill_tag": request["skill_tag"], "mastery": request["mastery"],
        "target_level": request["target_level"], "model": cfg["generator"]["model"],
    }
    os.environ["GENERATION_MODEL"] = cfg["generator"]["model"]  # LLMGenerator adds /no_think for Qwen3
    try:
        context, info = build_context(request, condition, corpus, runs, top_k=int(cfg["top_k"]),
                                      zpd_target=float(cfg["zpd_target"]), language=cfg["language"],
                                      max_steps=int(cfg["max_steps"]))
    except NoBankExercise as exc:  # the service answers needs_review: no reference task, so nothing is generated
        row.update(target_difficulty=None, doc_ids=[], reference_item_id=None, reference_p_hat=None, docs=[],
                   result=None, error=str(exc), attempts=0, generation_seconds=0.0, calls=[],
                   usage={"total_duration": 0, "prompt_eval_count": 0, "eval_count": 0}, max_prompt_tokens=0,
                   truncated_calls=0, context_full=False)
        return row
    row.update(info)
    row["docs"] = [{"doc_id": d["doc_id"], "source_doc_id": d.get("source_doc_id"), "text": d.get("text"),
                    "difficulty": d.get("difficulty")} for d in context.retrieved_docs]
    if cfg.get("judge", {}).get("difficulty"):  # H7d: the bank exercise standing for the requested difficulty
        row["yardstick"] = yardstick(corpus.bank_of(request["skill_tag"]), condition, info["target_difficulty"],
                                     info.get("reference_item_id"))
    generator = RecordingGenerator(chat, seed, int(cfg["generator"].get("retry_seed_step", 0)),
                                   bool(cfg["generator"].get("constrained", True)))
    started = time.perf_counter()
    try:
        result = generator.generate(context)
        row.update(result=result, error=None, attempts=result["generation_attempts"])
    except GenerationValidationError as exc:
        row.update(result=None, error=str(exc), attempts=exc.attempts)
    row["generation_seconds"] = round(time.perf_counter() - started, 3)
    calls = list(generator.calls)
    # dialogue_seeds (v2): the three scripted learner turns only for these seeds; the other seeds keep the task and
    # the first tutor turn, which is all H7 uses. Not set: every seed (H7).
    dialogue_seeds = cfg.get("dialogue_seeds")
    if request["mode"] == "socratic" and generated_task(row) is not None:
        if dialogue_seeds is None or seed in dialogue_seeds:
            row["dialogue"], dialogue_calls = socratic_dialogue(chat, seed, request, row["result"],
                                                                context.retrieved_docs, cfg["language"])
            calls += dialogue_calls
        else:
            row["dialogue_skipped"] = True
    row["calls"] = calls
    options = cfg["generator"]["options"]
    row["usage"] = {key: sum(c[key] for c in calls) for key in ("total_duration", "prompt_eval_count", "eval_count")}
    if any("cost" in c for c in calls):
        row["usage"]["cost"] = cost_of(calls)
    row["max_prompt_tokens"] = max((c["prompt_eval_count"] for c in calls), default=0)
    row["truncated_calls"] = sum(c.get("done_reason") == "length" for c in calls)
    # num_ctx is an Ollama window; a remote model has none to fill here (qwen3-32b: 40k tokens)
    row["context_full"] = ("num_ctx" in options
                           and row["max_prompt_tokens"] >= int(options["num_ctx"]) - int(options["num_predict"]))
    return row


def run_parallel(fn: Callable[[Any], dict[str, Any]], items: list[Any], workers: int):
    """Results of ``fn`` over ``items`` as they finish; ``workers`` > 1 sends that many Ollama calls at once
    (start Ollama with ``OLLAMA_NUM_PARALLEL`` >= workers). The caller writes every result from this thread."""
    if workers <= 1:
        for item in items:
            yield fn(item)
        return
    from concurrent.futures import ThreadPoolExecutor, as_completed

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(fn, item) for item in items]
        for future in as_completed(futures):
            yield future.result()


def run_jobs(jobs: list[tuple[Path, str, Any]], fn: Callable[[Any], dict[str, Any]], workers: int, log=print,
             every: int = 10) -> None:
    """Run ``fn(item)`` for every ``(path, label, item)`` in one shared queue and append each result to its path.

    All conditions and seeds share the queue, so the workers do not idle at the end of each condition's batch
    (pilot 3: about 6.7 of 8 calls busy). Only this thread writes files; progress is logged per label.
    """
    totals: dict[str, int] = {}
    for _, label, _ in jobs:
        totals[label] = totals.get(label, 0) + 1
    counts = {label: 0 for label in totals}
    started = time.perf_counter()

    def call(job):
        path, label, item = job
        return path, label, fn(item)

    for n, (path, label, row) in enumerate(run_parallel(call, jobs, workers), 1):
        append(path, row)
        counts[label] += 1
        if counts[label] % every == 0 or counts[label] == totals[label]:
            log(f"{label}: {counts[label]}/{totals[label]} (all: {n}/{len(jobs)}, "
                f"{(time.perf_counter() - started) / n:.1f} s each)")


def stage_generate(cfg, requests, conditions, seeds, corpus, runs, chat: ChatFn, log=print, workers: int = 1) -> None:
    jobs = []
    for condition in conditions:
        for seed in seeds:
            path = output_path(cfg["runs_dir"], condition, seed, "generate")
            done = done_ids(path)
            jobs += [(path, f"{condition} seed {seed}", (r, condition, seed))
                     for r in requests if r["request_id"] not in done]
    # Socratic records make three more calls (the dialogue): start them first so no long record runs alone at the end
    jobs.sort(key=lambda job: job[2][0].get("mode") != "socratic")
    run_jobs(jobs, lambda item: generate_record(item[0], item[1], item[2], corpus, runs, cfg, chat), workers, log)


# ---------------------------------------------------------------- stage 2: independent solver

def solver_prompt(problem: str) -> str:
    return ("Solve the math problem below. Work it out step by step, briefly. End with one line of the form\n"
            "FINAL ANSWER: <answer>\n"
            "where <answer> is only the final simplified result: a number or expression, no words and no units. "
            "Use a percent sign if the problem asks for a percent. If the problem has several answers (for "
            "example two roots), list every value separated by commas. Write a point as (x, y).\n"
            f"Problem:\n{problem}")


def parse_final_answer(content: str) -> str:
    """The answer on the last ``FINAL ANSWER:`` line (else the last ``\\boxed{}``); ``""`` when there is none."""
    matches = [m.group(1) for line in content.splitlines() if (m := _FINAL_ANSWER.search(line))]
    if matches:
        answer = matches[-1]
    else:
        boxed = _BOXED.findall(content)
        if not boxed:
            return ""
        answer = boxed[-1]
    answer = strip_math_delimiters(answer)  # "\(x = 1, \frac{1}{2}\)" (DeepSeek); H7 answers had 31 of 44,235
    boxed = _BOXED.search(answer)
    if boxed:
        answer = boxed.group(1)
    return answer.strip().strip("*").strip().strip("$").strip().rstrip(".").strip()


def _same_answer(answer: str, key: Any) -> bool:
    from lmsrag.llm_eval.answer_check import answers_equivalent

    if not str(answer).strip():
        return False
    try:
        return bool(answers_equivalent(strip_math_delimiters(answer), strip_math_delimiters(key)))
    except ValueError:
        return False


def solve_cascade(task: dict[str, Any], chat: ChatFn, escalate: ChatFn) -> dict[str, Any]:
    """v2 solver: one solution without reasoning; when its answer differs from the key, one solution with reasoning
    decides. ``answers`` holds the deciding answer (scored by ``scoring._answer``), ``first_answer`` the first one.

    The human labels of P3-04 found no wrongly accepted key and 12 % wrongly rejected ones, so only a disagreement
    pays for reasoning (validated against those labels before the eval run, ``lmsrag.llm_eval.instruments``).
    """
    prompt = solver_prompt(str(task["prompt"]))
    response = chat(prompt, SOLVER_SCHEMA, 0)
    first = parse_final_answer(str(response.get("message", {}).get("content", "")))
    calls = [usage_of(response)]
    if _same_answer(first, task.get("answer_key")):
        return {"cascade": True, "first_answer": first, "escalated": False, "answers": [first], "calls": calls}
    response = escalate(prompt, SOLVER_SCHEMA, 0)
    final = parse_final_answer(str(response.get("message", {}).get("content", "")))
    calls.append(usage_of(response))
    return {"cascade": True, "first_answer": first, "escalated": True, "answers": [final], "calls": calls}


def solve_record(record: dict[str, Any], cfg: dict[str, Any], chat: ChatFn,
                 escalate: ChatFn | None = None) -> dict[str, Any]:
    task = generated_task(record)
    row: dict[str, Any] = {"request_id": record["request_id"], "model": cfg["solver"]["model"]}
    if task is None:
        return {**row, "skipped": "no_task", "answers": None}
    if is_numeric_expression(str(task["prompt"])):
        return {**row, "skipped": "sympy", "answers": None}
    if cfg["solver"].get("cascade"):
        if escalate is None:
            raise ValueError("solver.cascade needs the reasoning chat (make_chat of the cascade settings)")
        return {**row, "skipped": None, **solve_cascade(task, chat, escalate)}
    answers, calls = [], []
    for run in range(int(cfg["solver"]["runs"])):
        response = chat(solver_prompt(str(task["prompt"])), SOLVER_SCHEMA, run)
        content = str(response.get("message", {}).get("content", ""))
        calls.append(usage_of(response))
        answers.append(parse_final_answer(content))
    return {**row, "skipped": None, "answers": answers, "calls": calls}


# ---------------------------------------------------------------- stage 3: LLM-judge

def skill_prompt(problem: str, skill_tag: str) -> str:
    return ("Does solving this exercise mainly practise the skill below? Answer from the exercise text only. "
            'Return only JSON: {"practises_skill": true} or {"practises_skill": false}.\n'
            f"Skill: {skill_tag.replace('-', ' ')}\nExercise:\n{problem}")


DIFFICULTY_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["rating"],
    "properties": {"rating": {"type": "integer", "enum": [1, 2, 3, 4, 5]}},
}


def difficulty_prompt(problem: str) -> str:
    """H7d judge: the 1-5 scale of the human difficulty sheet (P3-04 rubric v1, same as P1-06), in English."""
    return (
        "Rate how hard this math exercise is for an ordinary lower-secondary (middle school) student who has "
        "already learned the knowledge it needs. Rate the mathematics only: the number of steps, how abstract it "
        "is, whether it needs an idea. Do not rate the English or the length of the text. If the exercise is wrong "
        "or cannot be solved, rate the difficulty it intends.\n"
        "1 = very easy: one familiar operation or step, can be done mentally (36 + 47; 10% of 50).\n"
        "2 = easy: two familiar steps (solve 3x - 4 = 11; buy 3 pens at 5 each, pay 20, find the change).\n"
        "3 = medium: three or four steps, or the student must choose the method; a word problem with several data "
        "(solve 2(x + 3) = 5x - 9; 4 workers take 6 days, how many days for 3 workers).\n"
        "4 = hard: many steps with a step that is not obvious, easy to get wrong (a word problem that needs a "
        "system of two equations; the probability of drawing 2 balls in a row without replacement).\n"
        "5 = very hard: needs an unfamiliar idea, end-of-school or beyond-middle-school knowledge, or a long chain "
        "of reasoning (the remainder of 2^100 divided by 7; counting arrangements with conditions).\n"
        'Return only JSON: {"rating": <1, 2, 3, 4 or 5>}.\n'
        f"Exercise:\n{problem}")


def parse_difficulty(content: str) -> int | None:
    try:
        rating = json.loads(content)["rating"]
    except (ValueError, KeyError, TypeError):
        return None
    return int(rating) if isinstance(rating, int) and not isinstance(rating, bool) and 1 <= rating <= 5 else None


def judge_claims(chat: ChatFn, claims: list[str], docs: list[dict[str, Any]], seed: int,
                 batch: bool, calls: list[dict[str, Any]], rubric: str = "entailment") -> list[dict[str, Any]]:
    """Verdict per claim: one call per claim (H7), or one call for all the claims of a task (``batch``, v2)."""
    if not batch:
        out = []
        for claim in claims:
            response = chat(build_llm_judge_prompt(claim, docs), JUDGE_SCHEMA, seed)
            calls.append(usage_of(response))
            try:
                supported = parse_judge_verdict(response["message"]["content"])
            except ValueError:
                supported = None
            out.append({"claim": claim, "supported": supported})
        return out
    if not claims:
        return []
    response = chat(build_llm_judge_batch_prompt(claims, docs, rubric=rubric), judge_batch_schema(len(claims)), seed)
    calls.append(usage_of(response))
    try:
        verdicts = parse_judge_batch(response["message"]["content"], len(claims))
    except ValueError:
        verdicts = [None] * len(claims)
    return [{"claim": claim, "supported": v} for claim, v in zip(claims, verdicts)]


def judge_record(record: dict[str, Any], cfg: dict[str, Any], chat: ChatFn) -> dict[str, Any]:
    task = generated_task(record)
    jcfg = cfg["judge"]
    row: dict[str, Any] = {"request_id": record["request_id"], "model": jcfg["model"]}
    if task is None:
        return {**row, "claims": None, "skill_judge": None}
    seed = int(jcfg.get("options", {}).get("seed", 0))
    calls: list[dict[str, Any]] = []
    claims = None
    if record["docs"]:
        claims = judge_claims(chat, claims_of(task), record["docs"], seed, bool(jcfg.get("batch_claims")), calls,
                              rubric=jcfg.get("grounding_rubric", "entailment"))
    response = chat(skill_prompt(str(task["prompt"]), record["skill_tag"]), SKILL_SCHEMA, seed)
    calls.append(usage_of(response))
    try:
        skill_judge = json.loads(response["message"]["content"])["practises_skill"]
        skill_judge = skill_judge if isinstance(skill_judge, bool) else None
    except (ValueError, KeyError, TypeError):
        skill_judge = None
    row.update(claims=claims, skill_judge=skill_judge)
    if jcfg.get("difficulty"):
        response = chat(difficulty_prompt(str(task["prompt"])), DIFFICULTY_SCHEMA, seed)
        calls.append(usage_of(response))
        row["difficulty_judge"] = parse_difficulty(response["message"]["content"])
        stick = record.get("yardstick")
        if stick and str(stick.get("text", "")).strip():
            row["yardstick_judge"] = rate_yardstick(chat, stick, seed, calls)
    if any("cost" in c for c in calls):
        row["calls"] = calls
    return row


_YARDSTICK_RATINGS: dict[str, int | None] = {}
_YARDSTICK_LOCK = threading.Lock()


def rate_yardstick(chat: ChatFn, stick: dict[str, Any], seed: int, calls: list[dict[str, Any]]) -> int | None:
    """Judge rating of a yardstick bank exercise, once per exercise in this process (records share them)."""
    with _YARDSTICK_LOCK:
        if stick["item_id"] in _YARDSTICK_RATINGS:
            return _YARDSTICK_RATINGS[stick["item_id"]]
    response = chat(difficulty_prompt(str(stick["text"])), DIFFICULTY_SCHEMA, seed)
    calls.append(usage_of(response))
    rating = parse_difficulty(response["message"]["content"])
    with _YARDSTICK_LOCK:
        _YARDSTICK_RATINGS[stick["item_id"]] = rating
    return rating


# ---------------------------------------------------------------- stage 4: NLI and embeddings (torch)

class TorchModels:
    def __init__(self, nli_model: str, embedder: str):
        from sentence_transformers import CrossEncoder

        from lmsrag.embedder import BgeEmbedder

        self.nli = CrossEncoder(nli_model)
        labels = {v.lower(): k for k, v in self.nli.model.config.id2label.items()}
        if "entailment" not in labels:
            raise ValueError(f"{nli_model} has no entailment label: {self.nli.model.config.id2label}")
        self.entailment = labels["entailment"]
        self.embedder = BgeEmbedder(embedder)

    def entailment_probs(self, pairs: list[tuple[str, str]]) -> list[float]:
        import numpy as np

        probs = np.asarray(self.nli.predict(pairs, batch_size=32, apply_softmax=True), dtype="float64")
        if probs.ndim != 2 or not np.allclose(probs.sum(axis=1), 1.0, atol=1e-4):
            raise ValueError("NLI model must return one probability per label")
        return probs[:, self.entailment].tolist()

    def embed(self, text: str) -> list[float]:
        return [round(float(x), 6) for x in self.embedder.encode([text])[0]]


def models_record(record: dict[str, Any], models: TorchModels) -> dict[str, Any]:
    task = generated_task(record)
    row: dict[str, Any] = {"request_id": record["request_id"]}
    if task is None:
        return {**row, "claims": None, "embedding": None}
    claims = None
    if record["docs"]:
        texts = [str(doc["text"]) for doc in record["docs"]]
        claims = []
        for claim in claims_of(task):
            probs = models.entailment_probs([(text, claim) for text in texts])
            claims.append({"claim": claim, "max_entailment": round(max(probs), 6)})
    return {**row, "claims": claims, "embedding": models.embed(str(task["prompt"]))}


# ---------------------------------------------------------------- CLI

def stage_per_record(cfg, stage: str, requests, conditions, seeds, fn, log=print, workers: int = 1) -> None:
    wanted = {r["request_id"] for r in requests}
    jobs = []
    for condition in conditions:
        for seed in seeds:
            source = [r for r in read_jsonl(output_path(cfg["runs_dir"], condition, seed, "generate"))
                      if r["request_id"] in wanted]
            path = output_path(cfg["runs_dir"], condition, seed, stage)
            done = done_ids(path)
            jobs += [(path, f"{stage} {condition} seed {seed}", r) for r in source if r["request_id"] not in done]
    run_jobs(jobs, fn, workers, log, every=20)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("stage", choices=STAGES)
    ap.add_argument("--config", default="llm_eval")
    ap.add_argument("--data-config", default="configs/data.yaml")
    ap.add_argument("--split", choices=["dev", "eval", "all"], default="dev")
    ap.add_argument("--conditions", nargs="+", choices=CONDITIONS, default=None)
    ap.add_argument("--seeds", nargs="+", type=int, default=None)
    ap.add_argument("--limit", type=int, default=None, help="first N requests of the split (pilot)")
    ap.add_argument("--ids", nargs="+", default=None, help="only these request ids")
    ap.add_argument("--ollama", default=None,
                    help="Ollama base URL, or several separated by commas (one per GPU); default OLLAMA_BASE_URL")
    ap.add_argument("--workers", type=int, default=1, help="parallel Ollama calls (not for models)")
    ap.add_argument("--budget", type=float, default=None,
                    help="OpenRouter: stop this stage once it has spent this many USD (written rows are kept)")
    args = ap.parse_args(argv)
    cfg = load_run_config(args.config)
    conditions = args.conditions or list(cfg["conditions"])
    seeds = args.seeds if args.seeds is not None else list(cfg["seeds"])
    requests = select_requests(read_requests(cfg["requests"]), args.split, args.limit, args.ids)
    print(f"{args.stage}: {len(requests)} requests x {conditions} x seeds {seeds}")
    remote = args.stage != "models" and cfg.get(
        {"generate": "generator", "solve": "solver", "judge": "judge"}[args.stage], {}).get("backend") == "openrouter"
    if remote:
        from lmsrag import llm_client

        if args.budget is not None:
            llm_client.COST.cap = float(args.budget)
        info = llm_client.openrouter_key_info()
        print(f"OpenRouter key before: used {info['usage']} USD, limit {info['limit']}, "
              f"remaining {info['limit_remaining']}; cap of this stage {llm_client.COST.cap}")
    from lmsrag.llm_client import BudgetExceeded

    started, chat, status = time.perf_counter(), None, 0
    try:
        chat = run_stage(args, cfg, requests, conditions, seeds)
    except BudgetExceeded as exc:  # rows written so far stay; the same command resumes after them
        print(f"{args.stage} stopped: {exc}")
        status = 2
    pool = getattr(chat, "pool", None)
    calls = f", calls per Ollama server {list(pool.calls.values())}" if pool and len(pool.urls) > 1 else ""
    print(f"{args.stage}: {time.perf_counter() - started:.0f} s, workers {args.workers}{calls}")
    if remote:
        info = llm_client.openrouter_key_info()
        print(f"OpenRouter: this stage {llm_client.COST.spent:.4f} USD in {llm_client.COST.calls} calls; key used "
              f"{info['usage']} USD, remaining {info['limit_remaining']}")
    return status


def run_stage(args, cfg, requests, conditions, seeds) -> ChatFn | None:
    """Run one stage over the selected requests; returns the chat function it used (None for ``models``)."""
    chat = None
    if args.stage == "generate":
        out_root = REPO / load_config(REPO / args.data_config)["output_dir"]
        review = cfg.get("bank_review")  # lmsrag.corpus.bank_review; H7 and H7 v2 ran without one
        corpus = Corpus.load(out_root / "corpus_chunks.jsonl", out_root / "exercise_bank_v2.jsonl",
                             REPO / review if review else None)
        runs = read_runs(cfg["runs_dir"], cfg["retrieval"])
        missing = [c for c in conditions if c != "C1" and c not in runs]
        if missing:
            raise SystemExit(f"no retrieval run for {missing}: python -m lmsrag.llm_eval.retrieval_runs")
        chat = make_chat(cfg["generator"], args.ollama)
        stage_generate(cfg, requests, conditions, seeds, corpus, runs, chat, workers=args.workers)
    elif args.stage == "solve":
        chat = make_chat(cfg["solver"], args.ollama)
        escalate = None
        if cfg["solver"].get("cascade"):  # the same model with the cascade's overrides (reasoning on, more tokens)
            escalate = make_chat({**cfg["solver"], **cfg["solver"]["cascade"]}, args.ollama)
        stage_per_record(cfg, "solve", requests, conditions, seeds,
                         lambda r: solve_record(r, cfg, chat, escalate), workers=args.workers)
    elif args.stage == "judge":
        chat = make_chat(cfg["judge"], args.ollama)
        stage_per_record(cfg, "judge", requests, conditions, seeds, lambda r: judge_record(r, cfg, chat),
                         workers=args.workers)
    else:
        models = TorchModels(cfg["nli_model"], cfg["embedder"])
        stage_per_record(cfg, "models", requests, conditions, seeds, lambda r: models_record(r, models))
    return chat


if __name__ == "__main__":
    raise SystemExit(main())
