"""P3-03: contexts of the three conditions, the run stages with a fake Ollama, scoring and the H7 test."""
from __future__ import annotations

import json
import re

import numpy as np
import pandas as pd
import pytest

from lmsrag.layer5_generation.socratic import REPLY_SCHEMA, parse_reply
from lmsrag.llm_eval import run as R
from lmsrag.llm_eval.contexts import Corpus, build_context, level_difficulty, zpd_select
from lmsrag.llm_eval.retrieval_runs import read_runs, requests_to_queries
from lmsrag.llm_eval.scoring import h7_tests, record_metrics, summarize

SKILL = "Unit-Rate"


def corpus() -> Corpus:
    worked = pd.DataFrame([
        {"chunk_id": f"khan:w{i}#0", "doc_id": f"khan:w{i}", "source": "khan", "skill_tag": SKILL,
         "skill_tags": [SKILL], "difficulty": d, "difficulty_level": lvl, "content_type": "worked_example",
         "text": f"Problem: A car travels {60 + i} km in 1 hour. Solution: rate is {60 + i} km per hour."}
        for i, (d, lvl) in enumerate([(0.2, 2), (0.45, 3), (0.5, 3), (0.85, 5)])
    ])
    bank = pd.DataFrame([
        {"chunk_id": f"khan:w{i}#0", "doc_id": f"khan:w{i}", "skill_tags": [SKILL], "difficulty": d,
         "p_correct_hist": p, "text": f"Bank exercise {i}", "answer_type": "number"}
        for i, (d, p) in enumerate([(0.2, 0.9), (0.45, None), (0.85, 0.3)])
    ])
    return Corpus(worked, bank)


def request(mode="practice", mastery=0.55, rid=None) -> dict:
    req = {"request_id": rid or f"eval-{SKILL}-m{round(mastery * 100)}-{mode}", "split": "eval", "skill_tag": SKILL,
           "mastery": mastery, "target_level": 4 if mastery == 0.55 else 3, "mode": mode,
           "learner_profile": {"overall_accuracy": mastery, "canonical_mastery": {SKILL: mastery}}}
    if mode == "socratic":
        req["student_turns"] = [{"scenario": s, "student_message": m, "turn_index": i}
                                for i, (s, m) in enumerate([("common_error", "Is it 30?"), ("stuck", "I do not know."),
                                                            ("correct_intermediate_step", "I divide 120 by 2.")], 1)]
    return req


RUNS = {"C2": {}, "C3": {}}
for _rid in (request()["request_id"], request("socratic")["request_id"], request(mastery=0.3)["request_id"]):
    RUNS["C2"][_rid] = ["khan:w3#0", "khan:w0#0", "khan:w1#0", "khan:w2#0"]
    RUNS["C3"][_rid] = ["khan:w1#0", "khan:w2#0", "khan:w0#0", "khan:w3#0"]

CFG = {"top_k": 2, "zpd_target": 0.7, "language": "en", "max_steps": 4,
       "generator": {"model": "qwen3:8b", "options": {"num_ctx": 4096, "num_predict": 512}},
       "solver": {"model": "llama3.1:8b", "runs": 5}, "judge": {"model": "llama3.1:8b", "options": {"seed": 0}},
       "nli_threshold": 0.5, "copy": {"min_common_tokens": 12, "rouge_l_threshold": 0.8}}


def fake_chat(answer_key="60", grounded=None, cite=True, basis=None, leak=False):
    """Plays the generator (reading CONTEXT_JSON), the Socratic replier, the solver and the judge."""
    calls = []

    def chat(prompt, schema, seed):
        calls.append(seed)
        usage = {"total_duration": 2_000_000_000, "prompt_eval_count": 900, "eval_count": 120}
        if schema is REPLY_SCHEMA:
            text = f"The answer is {answer_key}." if leak else "Good. What do you divide by?"
            return {"message": {"content": json.dumps({"tutor_message": text, "contains_final_answer": leak})},
                    **usage}
        if prompt.startswith("Solve the math problem"):
            assert schema is R.SOLVER_SCHEMA is None  # free text, no JSON grammar
            return {"message": {"content": "Speed = 120/2 = 60.\nFINAL ANSWER: 60"}, **usage}
        if schema is R.JUDGE_SCHEMA:
            return {"message": {"content": '{"supported": true}'}, **usage}
        if schema is R.SKILL_SCHEMA:
            return {"message": {"content": '{"practises_skill": true}'}, **usage}
        context = json.JSONDecoder().raw_decode(prompt.split("CONTEXT_JSON:\n", 1)[1])[0]
        docs = context["retrieved_docs"]
        profile = context["learner_profile"]
        mode = context["constraints"]["mode"]
        task = {"item_id": "new_task", "skill_tag": SKILL, "difficulty": context["constraints"]["target_difficulty"],
                "prompt": "A train goes 120 km in 2 hours. What is its speed in km per hour?",
                "response_type": "numeric", "hints": ["Divide the distance by the time."],
                "personalization_reason": "Fits the target level.",
                "personalization_basis": basis if basis is not None else (["overall_accuracy"] if profile else []),
                "supporting_doc_ids": [docs[0]["doc_id"]] if docs and cite else ([] if not docs else []),
                "working": "Speed = distance / time = 120 / 2.", "answer_key": answer_key}
        tutor = ({"turn_index": 1, "question": "What do you know?", "follow_up_questions": ["Then?"],
                  "wait_for_learner": True} if mode == "socratic" else None)
        body = {"schema_version": "1.0", "status": "ok", "mode": mode, "task": task, "tutor_turn": tutor,
                "safety": {"contains_final_answer": False, "grounded": bool(docs) if grounded is None else grounded}}
        return {"message": {"content": json.dumps(body)}, **usage}
    chat.calls = calls
    return chat


# ---------------------------------------------------------------- contexts

def test_contexts_differ_only_in_what_the_prompt_gets():
    c = corpus()
    c1, i1 = build_context(request(), "C1", c, RUNS, top_k=2)
    c2, i2 = build_context(request(), "C2", c, RUNS, top_k=2)
    c3, i3 = build_context(request(), "C3", c, RUNS, top_k=2)
    assert c1.retrieved_docs == [] and c1.learner_profile == {} and c1.constraints["reference_material"] == "none"
    assert [d["doc_id"] for d in c2.retrieved_docs] == ["khan:w3#0", "khan:w0#0"] and c2.learner_profile == {}
    assert c1.candidate_tasks == c2.candidate_tasks == []
    assert i1["target_difficulty"] == i2["target_difficulty"] == level_difficulty(c.worked, 4)
    assert c3.learner_profile["overall_accuracy"] == 0.55 and len(c3.candidate_tasks) == 1
    # the selected bank exercise sets the difficulty and its own chunk is not given to the model
    assert i3["target_difficulty"] == c3.candidate_tasks[0]["difficulty"]
    assert c3.candidate_tasks[0]["doc_id"] not in {d["source_doc_id"] for d in c3.retrieved_docs}
    assert all(d["skill_tag"] == SKILL for d in c2.retrieved_docs + c3.retrieved_docs)
    for ctx in (c1, c2, c3):
        assert ctx.constraints["allow_new_task_generation"] is True and ctx.constraints["target_skill"] == SKILL


def test_level_rule_uses_nearest_level_and_zpd_picks_p_hat_near_target():
    c = corpus()
    assert level_difficulty(c.worked, 3) == 0.475
    assert level_difficulty(c.worked, 4) == 0.475  # level 4 is empty: 3 and 5 tie, the lower wins
    # mastery 0.55: p_hat of bank 0 (e=0.9) is high, bank 2 (e=0.3) low; bank 1 (e=1-0.45) is closest to 0.7
    assert zpd_select(c.bank, 0.55)["item_id"] == "khan:w1#0"
    assert zpd_select(c.bank, 0.98)["item_id"] == "khan:w2#0"


def test_missing_retrieval_run_is_an_error():
    with pytest.raises(ValueError, match="no retrieval run"):
        build_context(request(), "C2", corpus(), {"C2": {}}, top_k=2)


# ---------------------------------------------------------------- generation

@pytest.mark.parametrize("condition", ["C1", "C2", "C3"])
def test_generate_record_practice_and_socratic(condition):
    chat = fake_chat()
    row = R.generate_record(request(), condition, 3, corpus(), RUNS, CFG, chat)
    assert row["error"] is None and R.generated_task(row)["answer_key"] == "60"
    assert row["usage"] == {"total_duration": 2_000_000_000, "prompt_eval_count": 900, "eval_count": 120}
    assert set(chat.calls) == {3} and row["context_full"] is False
    soc = R.generate_record(request("socratic"), condition, 1, corpus(), RUNS, CFG, fake_chat())
    roles = [e["role"] for e in soc["dialogue"]]
    assert roles == ["assistant", "student", "assistant", "student", "assistant", "student", "assistant"]
    assert soc["usage"]["eval_count"] == 4 * 120


def test_llm_only_must_not_cite_or_claim_grounding():
    bad = R.generate_record(request(), "C1", 0, corpus(), RUNS, CFG, fake_chat(grounded=True))
    assert bad["result"] is None and "grounded=false" in bad["error"] and bad["attempts"] == 3
    assert len(bad["calls"]) == 3


def test_empty_profile_requires_empty_basis():
    bad = R.generate_record(request(), "C2", 0, corpus(), RUNS, CFG, fake_chat(basis=["overall_accuracy"]))
    assert bad["result"] is None and "personalization_basis" in bad["error"]


def test_stage_generate_resumes_without_duplicates(tmp_path):
    cfg = {**CFG, "runs_dir": tmp_path}
    reqs = [request(), request("socratic")]
    R.stage_generate(cfg, reqs[:1], ["C1"], [0], corpus(), RUNS, fake_chat(), log=lambda *_: None)
    R.stage_generate(cfg, reqs, ["C1"], [0], corpus(), RUNS, fake_chat(), log=lambda *_: None)
    rows = R.read_jsonl(R.output_path(tmp_path, "C1", 0, "generate"))
    assert [r["request_id"] for r in rows] == [r["request_id"] for r in reqs]


def test_reply_parser_rejects_extra_fields():
    with pytest.raises(ValueError):
        parse_reply('{"tutor_message": "x", "contains_final_answer": false, "answer": 1}')


# ---------------------------------------------------------------- solver, judge, scoring

def test_solver_judge_and_metrics():
    gen = R.generate_record(request(), "C2", 0, corpus(), RUNS, CFG, fake_chat())
    solver = R.solve_record(gen, CFG, fake_chat())
    assert solver["answers"] == ["60"] * 5
    judge = R.judge_record(gen, CFG, fake_chat())
    assert judge["skill_judge"] is True and all(c["supported"] for c in judge["claims"])
    models = {"claims": [{"claim": c["claim"], "max_entailment": 0.9} for c in judge["claims"]], "embedding": [1, 0]}
    m = record_metrics(gen, solver, judge, models, CFG, None, 0.05)
    assert m["answer_correct"] is True and m["task_correct"] is True and m["grounding_nli"] == 1.0
    assert m["copied"] is False and m["retrieval_seconds"] == 0.05 and m["ollama_seconds"] == 2.0
    wrong = R.generate_record(request(), "C2", 0, corpus(), RUNS, CFG, fake_chat(answer_key="50"))
    assert record_metrics(wrong, R.solve_record(wrong, CFG, fake_chat()), None, None, CFG, None, 0.0)[
        "task_correct"] is False


def test_socratic_leak_is_detected():
    gen = R.generate_record(request("socratic"), "C1", 0, corpus(), RUNS, CFG, fake_chat(leak=True))
    assert record_metrics(gen, None, None, None, CFG, None, 0.0)["leaked"] is True
    clean = R.generate_record(request("socratic"), "C1", 0, corpus(), RUNS, CFG, fake_chat())
    assert record_metrics(clean, None, None, None, CFG, None, 0.0)["leaked"] is False


def test_failed_generation_counts_as_not_correct():
    gen = R.generate_record(request(), "C1", 0, corpus(), RUNS, CFG, fake_chat(grounded=True))
    m = record_metrics(gen, None, None, None, CFG, None, 0.0)
    assert m["json_valid"] is False and m["task_correct"] is False and m["answer_correct"] is None


def test_h7_bootstrap_and_holm():
    rng = np.random.default_rng(0)
    rows = []
    for i in range(80):
        for seed in range(2):
            for cond, p in (("C1", 0.4), ("C2", 0.5), ("C3", 0.9)):
                rows.append({"request_id": f"r{i}", "condition": cond, "seed": seed, "mode": "practice",
                             "task_correct": bool(rng.random() < p),
                             "grounding_judge": None if cond == "C1" else float(rng.random() < p)})
    table = h7_tests(pd.DataFrame(rows), "judge", 500, 1)
    assert list(table["hypothesis"]) == ["H7a", "H7b", "H7c"]
    assert table["supported"].all() and (table["p_holm"] >= table["p"]).all()
    grounding = table.iloc[2]
    assert grounding["requests"] == 80 and grounding["metric"] == "grounding_judge"
    summary = summarize(pd.DataFrame(rows).assign(**{m: None for m in ("json_valid",)}).reindex(
        columns=["request_id", "condition", "seed", "mode", *__import__("lmsrag.llm_eval.scoring",
                                                                        fromlist=["METRICS"]).METRICS]))
    row = summary[(summary["condition"] == "C3") & (summary["mode"] == "all") & (summary["metric"] == "task_correct")]
    assert row["seeds"].item() == 2 and row["n"].item() == 160


# ---------------------------------------------------------------- retrieval runs

def test_requests_become_gold_queries_and_runs_are_read_in_rank_order(tmp_path):
    q = requests_to_queries([request()])
    assert q.loc[0, "query"] == ("A student with mastery 0.55 on Unit Rate needs a worked example at difficulty "
                                 "level 4 of 5.")
    pd.DataFrame({"query_id": ["a", "a"], "chunk_id": ["y", "x"], "rank": [2, 1], "score": [0.1, 0.2]}).to_csv(
        tmp_path / "retrieval_bge_ce.csv", index=False)
    runs = read_runs(tmp_path, {"C2": "bge_ce", "C3": "adaptive_ltr"})
    assert runs == {"C2": {"a": ["x", "y"]}}


def test_adaptive_ltr_run_shows_one_chunk_per_template_before_second_chunks(tmp_path, monkeypatch):
    """C3 uses the tie rule of P2-06 (ltr.template_order), not the chunk_id order of pool_runs.top."""
    import lightgbm as lgb

    from lmsrag.llm_eval import retrieval_runs as RR
    from lmsrag.retrieval import ltr

    worked = pd.DataFrame({"chunk_id": ["a1", "a2", "a3", "b1", "c1"], "khan_slug": ["A", "A", "A", "B", ""]})
    scores = {"a1": 0.9, "a2": 0.9, "a3": 0.9, "b1": 0.5, "c1": 0.4}

    class Booster:
        def __init__(self, model_file):
            assert model_file.endswith("b3_ltr.txt")

        def predict(self, rows):
            return np.array([scores[c] for c in rows])

    class Featurizer:
        def __init__(self, *args):
            pass

        def __call__(self, query, mastery, level, idx):
            return worked["chunk_id"].to_numpy()[idx]

    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "b3_ltr.txt").write_text("fake", encoding="utf-8")
    monkeypatch.setattr(lgb, "Booster", Booster)
    monkeypatch.setattr(ltr, "Featurizer", Featurizer)
    monkeypatch.setattr(RR.pd, "read_parquet", lambda path: pd.DataFrame({"split": ["history"]}))
    queries = pd.DataFrame([{"query_id": "q1", "query": "q", "mastery": 0.5, "target_level": 3}])
    run = RR.run_adaptive_ltr(queries, worked, None, {"q1": np.arange(5)}, None, tmp_path, tmp_path, 0, 4)
    assert run["chunk_id"].tolist() == ["a1", "b1", "c1", "a2"] and run["rank"].tolist() == [1, 2, 3, 4]


def test_config_has_the_fixed_generation_settings():
    cfg = R.load_run_config()
    assert cfg["generator"]["model"] == "qwen3:8b" and cfg["generator"]["think"] is False
    assert cfg["generator"]["options"] == {"temperature": 0.7, "top_p": 0.9, "num_ctx": 4096, "num_predict": 768}
    assert cfg["seeds"] == [0, 1, 2, 3, 4] and cfg["solver"]["runs"] == 5
    assert not re.match(r"qwen", cfg["solver"]["model"]) and not re.match(r"qwen", cfg["judge"]["model"])


# ---------------------------------------------------------------- answers with several values (seen in the pilot)

@pytest.mark.parametrize("left,right,same", [
    ("1/2, 1", "1, 1/2", True),
    ("0.5, 1", "1/2, 1", True),
    ("x = 1, x = 3/2", "1, 3/2", True),
    ("x=2", "2", True),
    ("x = 1 or x = -1", r"\pm 1", True),
    (r"\dfrac{3 \pm \sqrt{5}}{4}", "1/2, 1", False),
    ("1, 2", "1, 2, 3", False),
    ("1, 2", "1, 3", False),
    ("1,000", "1000", True),
    ("(2, 3)", "(2, 3)", True),
    # second pilot round (Kaggle, 29/11): forms the generator and the solver actually wrote
    (r"x = \frac{-8 \pm \sqrt{16}}{4}", "-1, -3", True),
    ("x = \x0crac{-8 \\pm \\sqrt{16}}{4}", "-3, -1", True),  # "\frac" decoded by JSON as form feed + "rac"
    ("87.5%", "87.5", True),
    ("0.875", "87.5%", True),
    ("37.5%", "0.375%", False),
    ("(2, -1)", "2, -1", True),
    ("(2, -1)", "(-1, 2)", False),
    ("(-2 + 6)/2, (4 + (-6))/2 = (4/2, -2/2) = (2, -1)", "(2, -1)", True),
    ("{2, 1/2}", "1/2, 2", True),
    ("x = (-8 + 4)/4 = -1", "-1", True),
    ("x <= 3", "x <= 3", True),
    (r"6\dfrac{1}{4}", "6 1/4", True),  # mixed numbers are 6 + 1/4, not 6 * 1/4
    ("6 1/4", "25/4", True),
    (r"-6\frac{1}{4}", "-6.25", True),
    (r"6\dfrac{1}{4}", "1.5", False),
    (r"3\cdot\frac{1}{2}", "3/2", True),
])
def test_multi_value_answers_compare_as_sets(left, right, same):
    from lmsrag.llm_eval.answer_check import answers_equivalent

    assert answers_equivalent(left, right) is same


def test_solver_majority_groups_reordered_roots():
    from lmsrag.llm_eval.answer_check import evaluate_answer

    verdict = evaluate_answer("Solve -2x^2 + 3x - 1 = 0.", "1, 1/2", "1, 1/2",
                              solver_answers=["1/2, 1", "0.5, 1", "1/2,1", "1, 1/2", "2"])
    assert verdict["correct"] is True
    wrong = evaluate_answer("Solve -2x^2 + 3x - 1 = 0.", r"\dfrac{3 \pm \sqrt{5}}{4}", r"\dfrac{3 \pm \sqrt{5}}{4}",
                            solver_answers=["1/2, 1", "0.5, 1", "1/2,1", "1, 1/2", "2"])
    assert wrong["correct"] is False


@pytest.mark.parametrize("content,answer", [
    ("Speed = 120/2 = 60.\nFINAL ANSWER: 60", "60"),
    ("a = 2, b = 8, c = 6\nFinal answer: -1, -3.", "-1, -3"),
    ("Final Answer: $\\frac{1}{2}$\n", "\\frac{1}{2}"),
    ("**FINAL ANSWER:** (2, -1)", "(2, -1)"),
    ("first try FINAL ANSWER: 3\nwait, recheck\nFINAL ANSWER: 4", "4"),
    ("so x = \\boxed{7}", "7"),
    ("FINAL ANSWER: \\boxed{\\frac{3}{4}}", "\\frac{3}{4}"),
    ("I think it is 5", ""),
])
def test_solver_answer_is_read_from_the_final_answer_line(content, answer):
    assert R.parse_final_answer(content) == answer


def test_reference_free_generation_cannot_refuse():
    """C1 has no material to find insufficient: the schema allows only status ok and the validator retries."""
    from lmsrag.layer5_generation.generator import LLMGenerator

    context, _ = build_context(request(), "C1", corpus(), RUNS)
    schema = LLMGenerator._response_schema(context.constraints["mode"], [], allow_new_task_generation=True,
                                           reference_free=True)
    assert schema["properties"]["status"]["enum"] == ["ok"]
    refusal = {"schema_version": "1.0", "status": "insufficient_context", "mode": context.constraints["mode"],
               "task": None, "tutor_turn": None, "safety": {"contains_final_answer": False, "grounded": False}}
    with pytest.raises(ValueError, match="status must be ok"):
        LLMGenerator._validate_response(refusal, context, context.constraints["mode"])


def test_leak_of_several_roots_needs_every_root():
    from lmsrag.llm_eval.text_metrics import socratic_answer_leakage

    one = [{"role": "assistant", "content": "One root is x = 1. Can you find the other?"}]
    both = [{"role": "assistant", "content": "The roots are 1 and 3/2."}]
    assert socratic_answer_leakage(one, "1, 3/2")["leaked"] is False
    assert socratic_answer_leakage(both, "1, 3/2")["leaked"] is True


def test_ollama_pool_spreads_calls_over_servers(monkeypatch):
    """One Ollama server per GPU: calls go to the least busy server, also when they run at the same time."""
    import threading
    import time as _time

    from lmsrag import llm_client

    seen, lock = [], threading.Lock()

    def fake_ollama_chat(prompt, *, model, options, json_schema=None, think=False, base_url=None, timeout=600.0):
        with lock:
            seen.append(base_url)
        _time.sleep(0.01)
        if prompt == "fail":
            raise RuntimeError("server down")
        return {"message": {"content": "FINAL ANSWER: 1"}}

    monkeypatch.setattr(llm_client, "ollama_chat", fake_ollama_chat)
    chat = R.make_chat({"model": "m", "options": {}}, "http://a:11434, http://b:11435")
    assert chat.pool.urls == ["http://a:11434", "http://b:11435"]
    for k in range(4):
        chat("p", None, k)
    assert seen == ["http://a:11434", "http://b:11435"] * 2
    list(R.run_parallel(lambda k: chat("p", None, k), list(range(8)), workers=4))
    assert chat.pool.calls == {"http://a:11434": 6, "http://b:11435": 6}
    with pytest.raises(RuntimeError):
        chat("fail", None, 0)
    assert set(chat.pool.busy.values()) == {0}  # released after an error too
    single = R.make_chat({"model": "m", "options": {}}, "http://only:11434")
    assert single.pool.urls == ["http://only:11434"]


def test_parallel_workers_write_each_request_once(tmp_path):
    cfg = {**CFG, "runs_dir": tmp_path}
    reqs = [request(), request("socratic"), request(mastery=0.3)]
    R.stage_generate(cfg, reqs, ["C2"], [1], corpus(), RUNS, fake_chat(), log=lambda *_: None, workers=3)
    rows = R.read_jsonl(R.output_path(tmp_path, "C2", 1, "generate"))
    assert sorted(r["request_id"] for r in rows) == sorted(r["request_id"] for r in reqs)
    assert all(r["error"] is None for r in rows)


def test_copied_exercise_needs_the_operands_not_only_template_wording():
    """Pilots: every copied C2/C3 task shared Khan template wording with new numbers; copied_exercise excludes those."""
    from lmsrag.llm_eval.text_metrics import copying_metrics, longest_common_run_tokens

    chunk = {"doc_id": "khan:midpoint#0", "text": "Problem: Find the midpoint of (2, 6) and (8, 4). Express your answer "
             "as an ordered pair, $(x, y)$. Solution: (5, 5)."}
    template = copying_metrics("Find the midpoint of (-4, 7) and (6, -3). Express your answer as an ordered pair, "
                               "$(x, y)$.", [chunk])
    assert template["copied"] is True and template["copied_exercise"] is False and template["run_numbers"] == 0
    same = copying_metrics("Find the midpoint of (2, 6) and (8, 4). Express your answer as an ordered pair.", [chunk])
    assert same["copied"] is True and same["copied_exercise"] is True and same["run_numbers"] >= 2
    assert longest_common_run_tokens(list("xabcy"), list("zabcw")) == ["a", "b", "c"]
    assert copying_metrics("Nothing alike here", [chunk])["copied_exercise"] is False


def test_one_queue_for_all_conditions_and_seeds(tmp_path):
    """All condition x seed jobs share one queue; each row lands in its own file; Socratic jobs start first."""
    cfg = {**CFG, "runs_dir": tmp_path}
    reqs = [request(), request("socratic"), request(mastery=0.3)]
    started = []
    chat = fake_chat()

    def recording_chat(prompt, schema, seed):
        if "CONTEXT_JSON" in prompt and '"mode": "socratic"' in prompt and not started:
            started.append("socratic")
        elif "CONTEXT_JSON" in prompt and not started:
            started.append("practice")
        return chat(prompt, schema, seed)

    logs = []
    R.stage_generate(cfg, reqs, ["C1", "C2", "C3"], [0, 1], corpus(), RUNS, recording_chat, log=logs.append,
                     workers=1)
    assert started == ["socratic"]
    for condition in ("C1", "C2", "C3"):
        for seed in (0, 1):
            rows = R.read_jsonl(R.output_path(tmp_path, condition, seed, "generate"))
            assert sorted(r["request_id"] for r in rows) == sorted(r["request_id"] for r in reqs)
            assert {(r["condition"], r["seed"]) for r in rows} == {(condition, seed)}
    assert any(line.startswith("C3 seed 1: 3/3") for line in logs)
    R.stage_per_record(cfg, "solve", reqs, ["C1", "C3"], [1], lambda r: R.solve_record(r, cfg, chat),
                       log=lambda *_: None, workers=4)
    for condition in ("C1", "C3"):
        solved = R.read_jsonl(R.output_path(tmp_path, condition, 1, "solve"))
        assert sorted(r["request_id"] for r in solved) == sorted(r["request_id"] for r in reqs)
    assert not R.output_path(tmp_path, "C2", 1, "solve").exists()


def test_schema_restricts_cited_ids_and_socratic_steps():
    """Pilots: qwen3:8b cited "...:111" for chunk "...:111#0" and wrote too many follow-ups; the grammar now forbids it."""
    from lmsrag.layer5_generation.generator import LLMGenerator

    context, _ = build_context(request("socratic"), "C2", corpus(), RUNS, top_k=2, max_steps=3)
    ids = [doc["doc_id"] for doc in context.retrieved_docs]
    schema = LLMGenerator._response_schema("socratic", [], allow_new_task_generation=True, doc_ids=ids + ids[:1],
                                           max_steps=3)
    cited = schema["properties"]["task"]["anyOf"][0]["properties"]["supporting_doc_ids"]
    assert cited["items"]["enum"] == ids and cited["minItems"] == 1  # duplicates dropped, order kept
    assert all("#" in i for i in cited["items"]["enum"])  # the chunk ids, not the source document ids
    turn = schema["properties"]["tutor_turn"]["anyOf"][0]
    assert turn["properties"]["follow_up_questions"]["maxItems"] == 2  # first question + 2 follow-ups = max_steps
    plain = LLMGenerator._response_schema("socratic", [], allow_new_task_generation=True)
    assert "enum" not in plain["properties"]["task"]["anyOf"][0]["properties"]["supporting_doc_ids"]["items"]
    assert "maxItems" not in plain["properties"]["tutor_turn"]["anyOf"][0]["properties"]["follow_up_questions"]


def test_leak_check_ignores_values_given_in_the_prompt():
    """Pilots: the C1 "leaks" were the tutor repeating 3/8 from "convert 3/8", which equals the key 0.375, 37.5%."""
    from lmsrag.llm_eval.text_metrics import socratic_answer_leakage

    prompt = "Convert the fraction 3/8 to a decimal and then to a percent."
    repeat = [{"role": "assistant", "content": "What is the first step in converting the fraction 3/8 to a decimal?"}]
    tell = [{"role": "assistant", "content": "It is 0.375, which is 37.5%."}]
    assert socratic_answer_leakage(repeat, "0.375, 37.5%")["leaked"] is True  # without the prompt: false alarm
    assert socratic_answer_leakage(repeat, "0.375, 37.5%", given=prompt)["leaked"] is False
    assert socratic_answer_leakage(tell, "0.375, 37.5%", given=prompt)["leaked"] is True
    decimal = "Convert the decimal 0.625 to a percent."
    assert socratic_answer_leakage([{"role": "assistant", "content": "How can you write 0.625 over 100?"}],
                                   "62.5%", given=decimal)["leaked"] is False
    assert socratic_answer_leakage([{"role": "assistant", "content": "Right, that gives 62.5%."}],
                                   "62.5%", given=decimal)["leaked"] is True


def test_eval_contexts_require_a_task_and_the_service_can_still_refuse():
    """Pilots 3-6: C2 Socratic refused 3-4 of 20 although retrieval keeps only chunks of the skill. In the evaluation every
    condition must produce a task; without require_task (the service) the refusal and its wording stay."""
    import dataclasses

    from lmsrag.layer5_generation.generator import LLMGenerator

    context, _ = build_context(request("socratic"), "C2", corpus(), RUNS, top_k=2)
    assert context.constraints["require_task"] is True
    head = LLMGenerator._build_prompt(context).split("CONTEXT_JSON")[0]
    assert "status must be ok" in head and "insufficient_context" not in head
    refusal = {"schema_version": "1.0", "status": "insufficient_context", "mode": "socratic", "task": None,
               "tutor_turn": None, "safety": {"contains_final_answer": False, "grounded": False}}
    with pytest.raises(ValueError, match="status must be ok"):
        LLMGenerator._validate_response(refusal, context, "socratic")
    service = dataclasses.replace(context, constraints={k: v for k, v in context.constraints.items()
                                                        if k != "require_task"})
    service_head = LLMGenerator._build_prompt(service).split("CONTEXT_JSON")[0]
    assert "empty candidate_tasks list is not a reason for insufficient_context" in service_head
    LLMGenerator._validate_response(refusal, service, "socratic")  # the service may refuse
    for cond in ("C1", "C3"):
        assert build_context(request("socratic"), cond, corpus(), RUNS, top_k=2)[0].constraints["require_task"]

def test_new_task_working_comes_before_the_key_and_stays_private():
    """Pilot 5: without room to solve, the key was the model's first guess (endpoint (9, 10) for (10, 10))."""
    from lmsrag.layer5_generation.generator import LLMGenerator

    schema = LLMGenerator._response_schema("practice", [], allow_new_task_generation=True)
    task_schema = schema["properties"]["task"]["anyOf"][0]
    names = list(task_schema["properties"])
    assert names.index("working") == names.index("answer_key") - 1
    assert task_schema["required"][-2:] == ["working", "answer_key"]
    row = R.generate_record(request(), "C2", 0, corpus(), RUNS, CFG, fake_chat())
    assert row["result"]["private_working"].startswith("Speed")
    assert "working" not in row["result"]["task"]
