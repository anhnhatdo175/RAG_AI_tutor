"""H7 v2: OpenRouter client, solver cascade, batched grounding judge, H7d difficulty fit (no network)."""
from __future__ import annotations

import io
import json
from urllib import error

import pytest

from lmsrag import llm_client
from lmsrag.llm_eval import run as R
from lmsrag.llm_eval.contexts import yardstick
from lmsrag.llm_eval.grounding import build_llm_judge_batch_prompt, judge_batch_schema, parse_judge_batch
from lmsrag.llm_eval.scoring import H7D_PAIRS, _answer, h7_tests, record_metrics
from lmsrag.tests.test_llm_eval_run import CFG, RUNS, corpus, fake_chat, request

# ---------------------------------------------------------------- OpenRouter client


class _Response(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _completion(content="hi", cost=0.0012, finish="stop", prompt_tokens=100, completion_tokens=20):
    return {"id": "gen-1", "provider": "DeepInfra", "model": "qwen/qwen3-32b",
            "choices": [{"message": {"role": "assistant", "content": content}, "finish_reason": finish}],
            "usage": {"prompt_tokens": prompt_tokens, "completion_tokens": completion_tokens, "cost": cost,
                      "completion_tokens_details": {"reasoning_tokens": 0}}}


@pytest.fixture
def no_sleep(monkeypatch):
    monkeypatch.setattr(llm_client.time, "sleep", lambda s: None)


def test_openrouter_payload_and_ollama_shaped_result(monkeypatch):
    sent = []

    def urlopen(req, timeout):
        sent.append((req.full_url, json.loads(req.data), dict(req.header_items())))
        return _Response(json.dumps(_completion(content='{"a": 1}', finish="length")).encode())

    monkeypatch.setattr(llm_client.request, "urlopen", urlopen)
    meter = llm_client.CostMeter()
    schema = {"type": "object", "properties": {"a": {"type": "integer"}}}
    out = llm_client.openrouter_chat("Q", model="qwen/qwen3-32b", api_key="sk-test", meter=meter,
                                     options={"temperature": 0.7, "top_p": 0.9, "seed": 3, "num_predict": 512,
                                              "num_ctx": 4096},
                                     json_schema=schema, reasoning={"enabled": False},
                                     provider={"only": ["deepinfra"], "quantizations": ["fp8"]})
    url, body, headers = sent[0]
    assert url.endswith("/chat/completions")
    assert headers["Authorization"] == "Bearer sk-test"
    assert body["model"] == "qwen/qwen3-32b" and body["messages"] == [{"role": "user", "content": "Q"}]
    assert (body["temperature"], body["top_p"], body["seed"], body["max_tokens"]) == (0.7, 0.9, 3, 512)
    assert "num_ctx" not in body and body["usage"] == {"include": True}
    assert body["response_format"] == {"type": "json_schema",
                                       "json_schema": {"name": "response", "strict": True, "schema": schema}}
    assert body["reasoning"] == {"enabled": False} and body["provider"]["only"] == ["deepinfra"]
    assert out["message"]["content"] == '{"a": 1}' and out["done_reason"] == "length"
    assert (out["prompt_eval_count"], out["eval_count"], out["cost"], out["provider"]) == (100, 20, 0.0012, "DeepInfra")
    assert meter.spent == pytest.approx(0.0012) and meter.calls == 1
    assert R.usage_of(out)["cost"] == 0.0012


def test_openrouter_retries_rate_limits_and_stops_on_request_errors(monkeypatch, no_sleep):
    replies = [error.HTTPError("u", 429, "Too Many", {"Retry-After": "1"}, io.BytesIO(b'{"error": {"message": "slow"}}')),
               _Response(json.dumps(_completion()).encode())]
    monkeypatch.setattr(llm_client.request, "urlopen", lambda req, timeout: _pop(replies))
    assert llm_client.openrouter_chat("Q", model="m", api_key="k", meter=llm_client.CostMeter())["message"][
        "content"] == "hi"
    bad = [error.HTTPError("u", 400, "Bad", {}, io.BytesIO(b'{"error": {"message": "invalid schema"}}'))]
    monkeypatch.setattr(llm_client.request, "urlopen", lambda req, timeout: _pop(bad))
    with pytest.raises(RuntimeError, match="invalid schema"):
        llm_client.openrouter_chat("Q", model="m", api_key="k", meter=llm_client.CostMeter())


def _pop(items):
    item = items.pop(0)
    if isinstance(item, Exception):
        raise item
    return item


def test_cost_cap_stops_before_the_next_request(monkeypatch):
    calls = []

    def urlopen(req, timeout):
        calls.append(1)
        return _Response(json.dumps(_completion(cost=0.002)).encode())

    monkeypatch.setattr(llm_client.request, "urlopen", urlopen)
    meter = llm_client.CostMeter(cap=0.001)
    llm_client.openrouter_chat("Q", model="m", api_key="k", meter=meter)
    with pytest.raises(llm_client.BudgetExceeded):
        llm_client.openrouter_chat("Q", model="m", api_key="k", meter=meter)
    assert len(calls) == 1


def test_make_chat_sends_reasoning_and_provider_of_the_model(monkeypatch):
    seen = {}

    def fake(prompt, **kw):
        seen.update(kw)
        return {"message": {"content": "ok"}, "cost": 0.0}

    monkeypatch.setattr(llm_client, "openrouter_chat", fake)
    chat = R.make_chat({"backend": "openrouter", "model": "deepseek/x", "reasoning": {"enabled": True},
                        "provider": {"only": ["deepinfra"]}, "options": {"temperature": 0.0}})
    chat("P", None, 4)
    assert seen["model"] == "deepseek/x" and seen["options"] == {"temperature": 0.0, "seed": 4}
    assert seen["reasoning"] == {"enabled": True} and seen["provider"] == {"only": ["deepinfra"]}


@pytest.mark.parametrize("content, key", [
    ("FINAL ANSWER: \\(x = 1, \\frac{1}{2}\\)", "1/2, 1"), ("FINAL ANSWER: \\[ 42 \\]", "42"),
    ("FINAL ANSWER: \\( (2, -1) \\)", "(2, -1)"), ("FINAL ANSWER: 37.5\\%", "37.5%"),
    ("FINAL ANSWER: \\(\\boxed{7}\\)", "7"), ("FINAL ANSWER: 1\\,000", "1000")])
def test_deepseek_math_delimiters_are_read(content, key):
    assert R._same_answer(R.parse_final_answer(content), key)


def test_config_v2_reads_and_differs_from_h7_only_where_planned():
    v2, h7 = R.load_run_config("llm_eval_v2"), R.load_run_config("llm_eval")
    assert v2["requests"] == h7["requests"] and v2["conditions"] == h7["conditions"]
    assert v2["runs_dir"] != h7["runs_dir"] and v2["tables_dir"] != h7["tables_dir"]
    assert v2["retrieval"]["C3"] == "adaptive_old" and v2["seeds"] == [0, 1] and v2["dialogue_seeds"] == [0]
    for role in ("generator", "solver", "judge"):
        assert v2[role]["backend"] == "openrouter" and v2[role]["provider"]["allow_fallbacks"] is False
    assert v2["generator"]["model"] == "qwen/qwen3-32b" and v2["generator"]["reasoning"] == {"enabled": False}
    assert (v2["generator"]["options"]["temperature"], v2["generator"]["options"]["top_p"]) == (
        h7["generator"]["options"]["temperature"], h7["generator"]["options"]["top_p"])
    assert v2["solver"]["cascade"]["reasoning"] == {"enabled": True} and v2["judge"]["difficulty"] is True


# ---------------------------------------------------------------- solver cascade

V2 = {**CFG, "solver": {"model": "deepseek", "cascade": {"reasoning": {"enabled": True}}},
      "judge": {"model": "deepseek", "options": {"seed": 0}, "batch_claims": True, "difficulty": True}}


def _solver(answer):
    def chat(prompt, schema, seed):
        assert prompt.startswith("Solve the math problem") and schema is None
        return {"message": {"content": f"Work.\nFINAL ANSWER: {answer}"}, "cost": 0.0001}
    return chat


def test_cascade_pays_for_reasoning_only_when_the_first_answer_differs():
    gen = R.generate_record(request(), "C2", 0, corpus(), RUNS, V2, fake_chat())
    agree = R.solve_record(gen, V2, _solver("60"), escalate=_solver("unused"))
    assert agree["escalated"] is False and agree["answers"] == ["60"] and len(agree["calls"]) == 1
    rescued = R.solve_record(gen, V2, _solver("59"), escalate=_solver("60"))
    assert rescued["escalated"] is True and rescued["first_answer"] == "59" and rescued["answers"] == ["60"]
    task = R.generated_task(gen)
    assert _answer(task, rescued) == (True, False)
    assert _answer(task, {**rescued, "answers": ["61"]}) == (False, False)
    assert _answer(task, {**rescued, "answers": [""]}) == (False, True)  # no deciding answer: like a split vote
    with pytest.raises(ValueError, match="cascade"):
        R.solve_record(gen, V2, _solver("59"))


# ---------------------------------------------------------------- judges


def test_batched_grounding_judge_needs_one_verdict_per_claim():
    claims = ["A train goes 120 km in 2 hours.", "Divide the distance by the time.", "Show your work."]
    prompt = build_llm_judge_batch_prompt(claims, [{"text": "Problem: rate"}], rubric="human_v1.2")
    assert "exactly 3 values" in prompt and "3. Show your work." in prompt and "no_math" in prompt
    assert judge_batch_schema(3)["properties"]["verdicts"]["minItems"] == 3
    assert parse_judge_batch('{"verdicts": ["supported", "unsupported", "no_math"]}', 3) == [True, False, None]
    for bad in ('{"verdicts": ["supported"]}', '{"verdicts": ["yes", "no", "no"]}', "not json"):
        with pytest.raises(ValueError):
            parse_judge_batch(bad, 3)
    with pytest.raises(ValueError, match="rubric"):
        build_llm_judge_batch_prompt(claims, ["x"], rubric="other")


def _judge(verdict="supported", rating=2, stick=3):
    calls = []

    def chat(prompt, schema, seed):
        calls.append(prompt)
        if schema is R.SKILL_SCHEMA:
            return {"message": {"content": '{"practises_skill": true}'}, "cost": 0.0001}
        if schema is R.DIFFICULTY_SCHEMA:
            value = stick if "Bank exercise" in prompt else rating
            return {"message": {"content": json.dumps({"rating": value})}, "cost": 0.0001}
        n = schema["properties"]["verdicts"]["minItems"]
        return {"message": {"content": json.dumps({"verdicts": [verdict] * n})}, "cost": 0.0002}
    chat.calls = calls
    return chat


def test_judge_record_v2_rates_task_and_yardstick_once(monkeypatch):
    monkeypatch.setattr(R, "_YARDSTICK_RATINGS", {})
    gen = R.generate_record(request(), "C2", 0, corpus(), RUNS, V2, fake_chat())
    # level 4 -> nearest worked level 3 (tie with 5 goes low): target 0.475, nearest bank difficulty 0.45
    assert gen["yardstick"]["item_id"] == "khan:w1#0"
    chat = _judge()
    row = R.judge_record(gen, V2, chat)
    assert [c["supported"] for c in row["claims"]] == [True] * len(R.claims_of(R.generated_task(gen)))
    assert (row["difficulty_judge"], row["yardstick_judge"]) == (2, 3) and len(chat.calls) == 4
    again = R.judge_record(gen, V2, chat)  # the yardstick rating is reused
    assert again["yardstick_judge"] == 3 and len(chat.calls) == 7
    metrics = record_metrics(gen, R.solve_record(gen, V2, _solver("60"), _solver("60")), row, None, V2, None, 0.0)
    assert metrics["difficulty_gap"] == -1 and metrics["difficulty_fit"] == 0.75
    assert metrics["task_correct"] is True and metrics["solver_escalated"] is False
    assert metrics["cost_judge"] == pytest.approx(0.0005) and metrics["requested_level"] is None


def test_yardstick_is_the_c3_reference_or_the_nearest_bank_exercise():
    bank = corpus().bank_of("Unit-Rate")
    assert yardstick(bank, "C3", 0.9, reference_item_id="khan:w1#0")["item_id"] == "khan:w1#0"
    assert yardstick(bank, "C1", 0.3, reference_item_id="khan:w1#0")["item_id"] == "khan:w0#0"
    assert yardstick(bank.iloc[0:0], "C1", 0.3) is None


def test_failed_generation_has_zero_difficulty_fit_only_with_the_difficulty_judge():
    bad = R.generate_record(request(), "C1", 0, corpus(), RUNS, V2, fake_chat(grounded=True))
    assert R.generated_task(bad) is None
    assert record_metrics(bad, None, None, None, V2, None, 0.0)["difficulty_fit"] == 0.0
    assert record_metrics(bad, None, None, None, CFG, None, 0.0)["difficulty_fit"] is None


def test_h7d_family_has_two_comparisons():
    import pandas as pd

    rows = [{"condition": c, "request_id": f"r{i}", "difficulty_fit": v, "task_correct": 1.0}
            for i in range(30) for c, v in (("C1", 0.5), ("C2", 0.5), ("C3", 0.75 if i % 3 else 0.5))]
    table = h7_tests(pd.DataFrame(rows), "judge", 500, 0, pairs=H7D_PAIRS)
    assert list(table["hypothesis"]) == ["H7d", "H7d"] and table["supported"].all()


# ---------------------------------------------------------------- dialogue seeds


def test_dialogue_only_for_the_dialogue_seeds():
    cfg = {**CFG, "dialogue_seeds": [0]}
    first = R.generate_record(request("socratic"), "C1", 0, corpus(), RUNS, cfg, fake_chat())
    second = R.generate_record(request("socratic"), "C1", 1, corpus(), RUNS, cfg, fake_chat())
    assert len(first["dialogue"]) == 7 and "dialogue_skipped" not in first
    assert "dialogue" not in second and second["dialogue_skipped"] is True
    assert len(second["calls"]) < len(first["calls"])
    assert second["context_full"] is False or "num_ctx" in cfg["generator"]["options"]


# ---------------------------------------------------------------- instrument checks (prereg, H7 v2)

def test_grounding_choice_prefers_the_earlier_tool_within_the_tie():
    from lmsrag.llm_eval.instruments import choose_grounding

    # the best by more than 0.02 wins; its rubric follows
    assert choose_grounding({"nli": 0.60, "judge_entailment": 0.80, "judge_human_v1.2": 0.83}) == \
        ("judge_human_v1.2", "human_v1.2")
    # within 0.02 of the best: NLI first, then entailment
    assert choose_grounding({"nli": 0.60, "judge_entailment": 0.815, "judge_human_v1.2": 0.83}) == \
        ("judge_entailment", "entailment")
    assert choose_grounding({"nli": 0.81, "judge_entailment": 0.77, "judge_human_v1.2": 0.83}) == \
        ("nli", "human_v1.2")
    assert choose_grounding({"nli": 0.90, "judge_entailment": 0.70, "judge_human_v1.2": 0.70}) == \
        ("nli", "entailment")
    # exactly 0.02 apart counts as a tie (floating point)
    assert choose_grounding({"nli": 0.70, "judge_entailment": 0.72, "judge_human_v1.2": 0.50}) == \
        ("nli", "entailment")


def test_judge_without_a_verdict_disagrees_with_the_human():
    import math

    from lmsrag.llm_eval.instruments import verdict_agreement

    human = [1.0, 1.0, 0.0, 1.0, -1.0]            # -1: the humans found nothing to check, left out
    auto = [1.0, float("nan"), 0.0, 0.0, 1.0]     # NaN: no_math or no answer
    s = verdict_agreement(human, auto)
    assert s["n"] == 4 and s["accuracy"] == 0.5
    assert s["no_verdict"] == 0.25 and s["false_alarm"] == pytest.approx(1 / 3) and s["miss"] == 0.0
    assert not math.isnan(s["kappa"])


def test_checker_agreement_counts_false_accepts_and_rejects():
    from lmsrag.llm_eval.instruments import checker_agreement

    s = checker_agreement([1.0, 1.0, 0.0, 0.0, 1.0], [1.0, 0.0, 1.0, 0.0, float("nan")])
    assert s["n"] == 4 and s["accuracy"] == 0.5 and s["false_accept"] == 1 and s["false_reject"] == 1
    assert s["ci_low"] < 0.5 < s["ci_high"]


def test_rating_agreement_is_the_mean_kappa_over_the_two_raters():
    from lmsrag.labels.agreement import cohen_kappa
    from lmsrag.llm_eval.instruments import rating_agreement

    judge = [1, 2, 3, 4, 5, float("nan")]
    r1, r2 = [1, 2, 3, 4, 5, 3], [2, 2, 3, 3, 5, 3]
    s = rating_agreement(judge, r1, r2)
    k2 = cohen_kappa([1, 2, 3, 4, 5], r2[:5], weights="quadratic", categories=[1, 2, 3, 4, 5])
    assert s["n"] == 5 and s["missing"] == 1
    assert s["kappa_rater_1"] == pytest.approx(1.0) and s["kappa_mean"] == pytest.approx((1.0 + k2) / 2)
    assert s["mean_gap"] == pytest.approx(0.0)  # judge − mean rating: (−0.5 + 0 + 0 + 0.5 + 0) / 5
    assert s["kappa_humans"] == pytest.approx(cohen_kappa(r1, r2, weights="quadratic", categories=[1, 2, 3, 4, 5]))


# ---------------------------------------------------------------- learner fit (exploratory, card llm_eval §5)

def test_same_exercise_needs_the_same_numbers_in_order_and_similar_wording():
    from lmsrag.llm_eval.learner_fit import numbers_in, same_exercise

    assert numbers_in("Compare $1.345$ and 1.354, then add 2") == ["1.345", "1.354", "2"]
    assert same_exercise("What is the prime factorization of 72?", "what is the prime  factorization of 72?")
    assert not same_exercise("What is the prime factorization of 72?", "What is the prime factorization of 60?")
    assert not same_exercise("Solve 2x + 3 = 7 for x.", "Solve 3x + 2 = 7 for x.")          # same numbers, reordered
    assert not same_exercise("Find the area of a circle of radius 7.",
                             "A round garden has a radius of 7 meters. How much ground does it cover?")


def test_group_pairs_score_only_pairs_of_different_learners_with_tasks():
    import pandas as pd

    from lmsrag.llm_eval.learner_fit import group_pairs

    tasks = pd.DataFrame({"mastery": [0.30, 0.55, 0.80, 0.80],
                          "prompt": ["Find 2 + 3.", "Find 2 + 3.", "Find 12 x 13.", None],
                          "difficulty_judge": [1.0, 1.0, 3.0, 5.0]})
    c = group_pairs(tasks)
    # pairs with both tasks and different mastery: (0.30, 0.55), (0.30, 0.80), (0.55, 0.80); the failed task is out
    assert c["pairs"] == 3 and c["same_task_pairs"] == 1 and c["same_prompt_pairs"] == 1
    assert c["rated_pairs"] == 3 and c["harder"] == 2 and c["easier"] == 0


def test_mastery_order_is_kendall_tau_a_and_tests_pair_groups_across_conditions():
    import pandas as pd

    from lmsrag.llm_eval.learner_fit import group_table, summary, tests

    rows = []
    for skill in ("A", "B"):
        for seed in (0, 1):
            for condition, ratings in (("C1", (2, 2, 1)), ("C3", (1, 2, 3))):
                for mastery, rating in zip((0.30, 0.55, 0.80), ratings):
                    rows.append({"condition": condition, "skill_tag": skill, "mode": "practice", "seed": seed,
                                 "mastery": mastery, "prompt": f"{skill} task {mastery} {condition}",
                                 "difficulty_judge": float(rating)})
    groups = group_table(pd.DataFrame(rows))
    table = summary(groups).set_index("condition")
    assert table.loc["C3", "mastery_order"] == 1.0                   # always harder for the stronger learner
    assert table.loc["C1", "mastery_order"] == pytest.approx(-2 / 3, abs=1e-4)  # one tie, two easier (rounded)
    assert table.loc["C3", "same_task"] == 0.0
    result = tests(groups, n=200, seed=1, pairs=(("C3", "C1"),)).set_index("metric")
    assert result.loc["mastery_order", "groups"] == 2
    assert result.loc["mastery_order", "diff"] == pytest.approx(5 / 3, abs=1e-4)
