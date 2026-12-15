"""Plan B uses the actual v2 engine, SQLite, and local deterministic model doubles."""
import json
from sqlalchemy import select

from lmsrag.service.db import tutor_turns, submissions
from lmsrag.tests.test_service_v2 import auth, v2_service  # noqa: F401

TOPIC = {"teacher_id": "t", "course_id": "c", "skill_tag": "Unit-Rate"}


def post(client, path, **kw):
    response = client.post(path, headers=auth(), json=kw)
    assert response.status_code == 200, response.text
    return response.json()


def test_topic_lifecycle(v2_service):
    client, pipeline, _ = v2_service
    pipeline.generator.generate = lambda *_: 1 / 0
    assert client.post("/topics/open", json=TOPIC).status_code == 401
    a = post(client, "/topics/open", **TOPIC)["tasks"]
    b = post(client, "/topics/open", **dict(TOPIC, course_id="other"))["tasks"]
    ids = [t["task_id"] for t in a]
    assert len(set(ids)) == 12 and all(t["mode"] == "practice" and not t["hints"] for t in a)
    assert not set(ids).intersection(t["task_id"] for t in b)
    assert a == post(client, "/topics/open", **TOPIC)["tasks"]
    for _ in range(2):
        assert set(post(client, "/topics/close", **TOPIC)["closed_ids"]) == set(ids)
    assert client.app.state.service_engine.get_task(ids[0])["status"] == "closed"
    assert not post(client, "/tasks/rank", user_id=1, task_ids=ids)["ranked"]
    assert post(client, "/tasks/rank", user_id=1, task_ids=[b[0]["task_id"]])["ranked"]
    for path, body in [("/tutor", {"session_id": "s", "message": "?"}),
                       ("/submit", {"answer": "0", "idempotency_key": "k"})]:
        assert client.post(path, headers=auth(), json=dict(body, user_id=1, task_id=ids[0])).status_code == 409
    assert post(client, "/topics/open", **TOPIC)["tasks"] == a
    assert post(client, "/tasks/rank", user_id=1, task_ids=ids)["ranked"]


def test_bank_dialogue_and_feedback(v2_service):
    client, pipeline, db = v2_service
    engine = client.app.state.service_engine
    tasks = post(client, "/topics/open", **TOPIC)["tasks"]
    task = next(t for t in tasks if t["item_id"] == "khan:t0:2#q")
    data = dict(task_id=task["task_id"], user_id="learner")
    engine.reply_fn = lambda _: (_ for _ in ()).throw(OSError("offline"))
    for msg in ["Em chưa hiểu", "Em vẫn chưa hiểu"]:
        answer = post(client, "/tutor", **data, session_id="ss", message=msg)
        assert answer["source"] == "method_question" and answer["status"] == "hint"
        assert "Answer:" not in answer["hint"]
    with db.engine.connect() as con:
        traces = con.execute(select(tutor_turns.c.response).where(tutor_turns.c.role == "assistant")
                             .order_by(tutor_turns.c.id)).scalars().all()
    assert traces[0]["mastery"] == 0.6 and traces[1]["retrieval"] == "cache"
    assert traces[0]["examples"] and all("khan:t0:" not in e["chunk_id"] for e in traces[0]["examples"])
    assert "khan:t0:2#h1" in traces[0]["chunk_ids"]
    sub = dict(data, answer="2", idempotency_key="same")
    result = post(client, "/submit", **sub)
    assert result["correct"] and result["assisted"] and result["help_turns"] == 2
    assert result == post(client, "/submit", **sub)
    assert post(client, "/tasks/rank", user_id="learner", task_ids=[task["task_id"]])["ranked"] == []
    assert not post(client, "/submit", **dict(sub, user_id="another"))["assisted"]
    with db.engine.connect() as con:
        assert len(con.execute(select(submissions)).all()) == 2


def test_real_step_advances_context_and_refuses_leak(v2_service):
    client, _, db = v2_service
    engine = client.app.state.service_engine
    task = post(client, "/topics/open", **TOPIC)["tasks"][0]
    data = dict(user_id=7, task_id=task["task_id"], session_id="first")
    prompts = []

    def reply(prompt):
        prompts.append(json.loads(prompt.split("CONTEXT_JSON:\n")[1]))
        return json.dumps({"step_correct": True, "contains_final_answer": False,
                           "tutor_message": "Đúng rồi, em sẽ làm gì tiếp với kết quả đó?"})
    engine.reply_fn = reply
    for msg in ["Em đổi đơn vị", "Em đang tính"]:
        assert post(client, "/tutor", **data, message=msg)["status"] == "next_step"
    assert "#h1" in prompts[0]["private_reference"][1]["doc_id"]
    assert "#h2" in prompts[1]["private_reference"][1]["doc_id"]
    assert prompts[0]["comparison_examples"] and "retrieved_docs" not in prompts[0]
    engine.reply_fn = lambda _: json.dumps({"step_correct": False, "contains_final_answer": True,
                                              "tutor_message": "Không được hiện"})
    assert post(client, "/tutor", **data, message="Giúp em")["source"] == "method_question"


def test_views_and_course_scope(v2_service):
    client, _, _ = v2_service
    a = post(client, "/topics/open", **TOPIC)["tasks"]
    b = post(client, "/topics/open", **dict(TOPIC, course_id="b"))["tasks"]
    view = dict(user_id="a", view_id="V" * 32, course_id="c")
    ids = [a[0]["task_id"], b[0]["task_id"]]
    ranking = post(client, "/tasks/rank", **view, task_ids=ids)
    assert ranking["skipped"] == ids[1:]
    choose = "/recommendations/select"
    assert not post(client, choose, **view, task_id=ids[1])["recorded"]
    assert not post(client, choose, **dict(view, user_id="b"), task_id=ids[0])["recorded"]
    assert post(client, choose, **view, task_id=ids[0])["recorded"]
    assert not post(client, choose, **view, task_id=ids[0])["recorded"]


def test_controlled_contexts(v2_service):
    from lmsrag.llm_eval.plan_b_run import prepare, cases
    from lmsrag.retrieval.step_aware import classify
    _, pipeline, _ = v2_service
    assert len(cases()) == 44 and len(cases("P")) == 24 and len(cases("H")) == 20
    assert {r["student_state"] for r in cases()} == {"correct", "error"}
    assert classify("Division-Fractions", "Em đảo số bị chia")["code"] == "invert_first"
    assert classify("Division-Fractions", "Em chưa làm được") is None
    item = pipeline.content.bank[0]
    scenario = dict(case_id="test", item_id=item["item_id"], skill_tag=item["skill_tag"], mastery=.35,
                    problem=item["statement"], step_index=1, student_message="Em thử nhân")
    contexts = list(prepare(pipeline, [scenario]))
    assert [r["condition"] for r in contexts] == ["S0", "S1", "S2", "S3"]
    scenario.pop("problem")  # scenarios of round 2 take the statement from the bank
    assert {r["problem"] for r in prepare(pipeline, [scenario])} == {item["statement"]}
    assert not contexts[0]["sources"]
    assert json.loads(contexts[0]["prompt"].split("CONTEXT_JSON:\n")[1])["private_answer_key"] is None
    assert len(contexts[1]["sources"]) == 1
    for r in contexts[2:]:
        assert len(r["sources"]) == 4
        assert not any("private_step" in x or "example/khan:t0" in x for x in r["sources"])


def test_migration_keeps_legacy_assistance_unknown():
    from sqlalchemy import text, inspect
    from lmsrag.tests.test_service_v2 import memory_database
    db = memory_database()
    try:
        with db.engine.begin() as conn:
            conn.execute(text("CREATE TABLE submissions (id INTEGER PRIMARY KEY)"))
            conn.execute(text("INSERT INTO submissions (id) VALUES (1)"))
        db.create_schema()
        db.create_schema()
        with db.engine.connect() as conn:
            assert conn.execute(text("SELECT assisted FROM submissions")).scalar_one() is None
            assert "help_turns" in {c["name"] for c in inspect(conn).get_columns("submissions")}
    finally:
        db.close()


def test_exploration_is_repeatable_and_pilot_restricts_topics(v2_service, monkeypatch):
    client, pipeline, _ = v2_service
    engine = client.app.state.service_engine
    pool = [t for t in pipeline.content.bank if t["skill_tag"] == "Unit-Rate"]
    engine.pilot_items = {("Unit-Rate", t["item_id"]) for t in pool[:6]}
    assert engine.topic_skills() == ["Unit-Rate"]
    opened = post(client, "/topics/open", **TOPIC)["tasks"]
    assert len(opened) == 6
    monkeypatch.setenv("PLAN_B_EXPLORE", "1")
    data = dict(user_id=9, task_ids=[t["task_id"] for t in opened])
    assert post(client, "/tasks/rank", **data) == post(client, "/tasks/rank", **data)


def test_two_rater_paired_analysis(tmp_path):
    from lmsrag.llm_eval.plan_b_run import write_csv, METRICS
    from lmsrag.llm_eval.plan_b_score import analyse
    key = [dict(id=str(i), condition=f"S{i}", case_id="x", item_id="ex") for i in range(4)]
    write_csv(tmp_path / "private_key.csv", key)
    for name in ("rater_a", "rater_b"):
        rows = [dict(id=str(i), **dict.fromkeys(METRICS, 0)) for i in range(4)]
        rows[-1]["step_ok"] = 1
        write_csv(tmp_path / (name + ".csv"), rows)
    result = analyse(tmp_path)
    assert result["agreement"]["step_ok"]["kappa"] == 1
    assert result["effect_and_95pct_interval"]["S3-S2/step_ok"] == [1, 1, 1]


def test_real_pilot_offline(monkeypatch):
    """Opt in to the CPU test with real retrieval, but no external student calls or dialogue model."""
    import os
    import pytest
    if os.getenv("PLAN_B_REAL_TEST") != "1":
        pytest.skip("Set PLAN_B_REAL_TEST=1 with the local v2 artifacts and cached BGE + cross-encoder")
    from lmsrag.tests.test_service_v2 import memory_database
    from lmsrag.service.engine import ServiceEngine
    from lmsrag.service.models_v2 import V2Pipeline
    from lmsrag.service.db import DatabaseStateStore

    monkeypatch.setenv("PLAN_B_PILOT_ONLY", "1")
    monkeypatch.delenv("PLAN_B_EXPLORE", raising=False)
    db = memory_database()
    try:
        pipeline = V2Pipeline.from_artifacts(state_store=DatabaseStateStore(db))
        engine = ServiceEngine(db, pipeline, "x"*40,
                               reply_fn=lambda _: (_ for _ in ()).throw(OSError("offline")))
        assert len(engine.topic_skills()) == 3
        topic = dict(TOPIC, skill_tag="Division-Fractions")
        pool = engine.open_topic(**topic)["tasks"]
        assert len(pool) == 32
        task = next(t for t in pool if t["item_id"] == "khan:dividing_fractions:0:37#q")
        data = dict(task_id=task["task_id"], user_id="anon")
        for msg in ("Em đảo số bị chia", "Em nhân thẳng hai phân số"):
            result = engine.tutor(**data, session_id="attempt", message=msg)
            assert result["source"] == "method_question" and "21" not in result["hint"]
        with db.engine.connect() as con:
            turns = con.execute(select(tutor_turns.c.response).where(tutor_turns.c.role == "assistant")
                                .order_by(tutor_turns.c.id)).scalars().all()
        assert [t["error_code"] for t in turns] == ["invert_first", "multiply_direct"]
        assert all(t["retrieval"] == "retrieved" and len(t["examples"]) > 0 for t in turns)
        assert all("khan:dividing_fractions:" not in e["chunk_id"] for t in turns for e in t["examples"])
        sub = dict(data, answer="21", idempotency_key="one", rt_ms=1000)
        graded = engine.submit(**sub)
        assert graded == engine.submit(**sub)
        assert graded["correct"] and graded["assisted"] and graded["help_turns"] == 2
        assert engine.profile("anon")["total_attempts"] == 1
        ranked = engine.rank_tasks("anon", [t["task_id"] for t in pool], 32)
        assert task["task_id"] in ranked["skipped"]
    finally:
        db.close()


def test_rule_stating_reply_is_asked_again_then_falls_back(v2_service):
    client, _, _ = v2_service
    engine = client.app.state.service_engine
    task = post(client, "/topics/open", **TOPIC)["tasks"][0]
    data = dict(user_id=8, task_id=task["task_id"])
    bad = json.dumps({"step_correct": False, "contains_final_answer": False,
                      "tutor_message": "Bạn cần nhân trước, cộng sau. Hãy tính 8 × 6 trước."})
    good = json.dumps({"step_correct": False, "contains_final_answer": False,
                       "tutor_message": "Trong ví dụ, người giải làm phép tính nào đầu tiên, còn em làm phép nào?"})
    prompts = []
    replies = iter([bad, good])
    engine.reply_fn = lambda prompt: prompts.append(prompt) or next(replies)
    answer = post(client, "/tutor", **data, session_id="a", message="Em cộng trước")
    assert answer["source"] == "retrieval" and answer["message"].startswith("Trong ví dụ")
    assert "rejected for: " in prompts[1] and "rejected for" not in prompts[0]
    engine.reply_fn = lambda _: bad
    assert post(client, "/tutor", **data, session_id="b", message="Em cộng trước")["source"] == "method_question"
