"""The v2 serving models (lmsrag.service.models_v2) and the service running on them."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.pool import StaticPool

from lmsrag import config
from lmsrag.layer1_data.learner_state import LearnerState
from lmsrag.service import flow
from lmsrag.service import models_v2 as M
from lmsrag.service.app import create_app
from lmsrag.service.db import DatabaseStateStore, ServiceDatabase, task_citations
from lmsrag.service.engine import ServiceEngine

SERVICE_TOKEN = "test-service-token-that-is-at-least-32-characters"
LEARNER_SALT = "test-learner-salt-that-is-at-least-32-characters"
COEF = (0.9917, 0.6779, 0.3301, -0.1365, -4.4278)  # b1_variants_choices_junyi2015.json at final-config
WORDS = ("apples", "rate", "hour", "price", "mean", "total")


def _text(i: int) -> str:
    return "Problem: " + " ".join(WORDS[(i + j) % len(WORDS)] for j in range(4)) + f". Answer: {i}"


def corpus_records() -> tuple[list[dict], list[dict]]:
    """12 Khan documents of Unit-Rate (4 templates x 3 levels) and 6 GSM8K documents of Mean."""
    chunks, bank = [], []
    docs = [(f"khan:t{t}:{n}", "khan", f"t{t}", "Unit-Rate", n + 1 + (t % 3)) for t in range(4) for n in range(3)]
    docs += [(f"gsm8k:train:{n}", "gsm8k", None, "Mean", 1 + n % 5) for n in range(6)]
    for i, (doc, source, template, skill, level) in enumerate(docs):
        level = min(level, 5)
        difficulty = round(0.18 * level - 0.08, 2)
        p_hist = round(1 - difficulty, 2) if source == "khan" and i % 2 else None
        tags = [skill, "Mean"] if doc == "khan:t0:0" else [skill]
        common = {"doc_id": doc, "source": source, "khan_slug": template, "skill_tag": skill, "skill_tags": tags,
                  "difficulty": difficulty, "difficulty_level": level, "p_correct_hist": p_hist,
                  "answer": str(i), "answer_type": "number"}
        chunks.append({**common, "chunk_id": f"{doc}#0", "content_type": "worked_example", "text": _text(i)})
        for h in range(1, 4):
            chunks.append({**common, "chunk_id": f"{doc}#h{h}", "content_type": "hint_step", "text": _text(i + h)})
        bank.append({**common, "chunk_id": f"{doc}#q", "content_type": "exercise", "text": f"Exercise {i}: {_text(i)}"})
    return chunks, bank


def params() -> M.ServingParams:
    return M.ServingParams(alpha=0.1, coef=COEF, lo=0.5, hi=0.8, target=0.7, priors={"Unit-Rate": 0.6},
                           data_seed=2026, files={}, built_at="test")


VOCAB = WORDS + ("student", "mastery", "unit", "level", "problem", "answer")


class WordEncoder:
    """Stands in for BGE: L2-normalised counts of a small vocabulary."""

    @staticmethod
    def encode(texts: list[str]) -> np.ndarray:
        rows = np.array([[text.lower().count(word) for word in VOCAB] for text in texts], dtype="float32") + 0.01
        return rows / np.linalg.norm(rows, axis=1, keepdims=True)

    def encode_queries(self, texts: list[str]) -> np.ndarray:
        return self.encode(texts)


class OverlapReranker:
    """Stands in for the cross-encoder: shared vocabulary words between query and document."""

    @staticmethod
    def score(query: str, documents: list[str]) -> list[float]:
        q = {word for word in VOCAB if word in query.lower()}
        return [float(sum(word in doc.lower() for word in q)) + 0.001 * len(doc) for doc in documents]


def adaptive_old_retriever(content: M.V2Content) -> M.AdaptiveOldRetriever:
    vectors = WordEncoder.encode(content.worked["text"].tolist())
    return M.AdaptiveOldRetriever(content, vectors, WordEncoder(), OverlapReranker())


class FakeGenerator:
    def __init__(self) -> None:
        self.contexts = []

    def generate(self, context) -> dict:
        self.contexts.append(context)
        mode = context.constraints["mode"]
        return {
            "schema_version": "1.0",
            "status": "ok",
            "mode": mode,
            "task": {
                "item_id": "new_task",
                "skill_tag": context.constraints["target_skill"],
                "difficulty": context.constraints["target_difficulty"],
                "prompt": "How many apples per hour?",
                "response_type": "exact",
                "hints": ["Divide the total by the hours."],
                "personalization_reason": "Practice at the chosen level.",
                "supporting_doc_ids": [context.retrieved_docs[0]["doc_id"]],
                "answer_key": "42",
            },
            "tutor_turn": {"question": "What do you divide?", "follow_up_questions": []} if mode == "socratic" else None,
            "safety": {"contains_final_answer": False, "grounded": True},
        }


def memory_database() -> ServiceDatabase:
    return ServiceDatabase(create_engine("sqlite+pysqlite:///:memory:", connect_args={"check_same_thread": False},
                                         poolclass=StaticPool))


class NoStates:
    """A state store with nobody in it (the synthetic learner of a teacher's generation has no state)."""

    @staticmethod
    def get(_user_id: int) -> None:
        return None

    def close(self) -> None:
        return None


def v2_pipeline(state_store=None) -> M.V2Pipeline:
    state_store = state_store if state_store is not None else NoStates()
    content = M.V2Content(*corpus_records())
    return M.V2Pipeline(state_store=state_store, content=content, params=params(),
                        retriever=adaptive_old_retriever(content), generator=FakeGenerator())


@pytest.fixture(scope="module")
def pipeline() -> M.V2Pipeline:
    return v2_pipeline()


# ---------------------------------------------------------------- formulas
def test_p_hat_band_and_fit() -> None:
    # cold learner at 0.5 on an exercise of success 0.5: only the intercept and the se term remain
    assert M.calibrated_p_hat(0.5, 0, 0.5, COEF) == pytest.approx(1 / (1 + math.exp(-(0.9917 - 4.4278 * 0.5))))
    # the same mastery backed by more answers is predicted higher (se shrinks faster than log1p n grows)
    assert M.calibrated_p_hat(0.7, 20, 0.6, COEF) > M.calibrated_p_hat(0.7, 0, 0.6, COEF)
    assert M.expected_correct(None, 0.3) == pytest.approx(0.7)
    assert M.expected_correct(0.999, 0.3) == 0.98
    assert M.expected_correct(float("nan"), 0.3) == pytest.approx(0.7)
    assert M.zpd_fit(0.7) == 1.0 and M.zpd_fit(0.0) == pytest.approx(0.0)
    bands = [M.zpd_band(p, 0.5, 0.8) for p in (0.2, 0.4, 0.5, 0.8, 0.85, 0.95)]
    assert bands == ["hard", "stretch", "in", "in", "near", "easy"]


# ---------------------------------------------------------------- content, Layer 3, Layer 4
def test_content_shapes_for_the_engine(pipeline) -> None:
    content = pipeline.content
    assert len(content.meta) == 18 * 4 and len(content.worked) == 18
    # a document key gives every chunk of the document; a chunk key gives that chunk alone
    assert len(content.chunk_ids_by_doc["khan:t1:0"]) == 4
    assert [content.meta[i]["chunk_id"] for i in content.chunk_ids_by_doc["khan:t1:0#0"]] == ["khan:t1:0#0"]
    # one bank entry per skill tag, every entry mapped, subject and grade fixed
    multi = [item for item in content.bank if item["item_id"] == "khan:t0:0#q"]
    assert sorted(item["skill_tag"] for item in multi) == ["Mean", "Unit-Rate"]
    assert {(item["subject"], item["grade"], item["mapping_status"]) for item in content.bank} == {
        ("Mathematics", "all", "mapped")}


def test_adaptive_old_retriever_is_the_gold_formula_without_cf(pipeline) -> None:
    from lmsrag.layer3_retrieval.query import QueryRewriter
    from lmsrag.layer4_recommender.recommender import zpd_score
    from lmsrag.retrieval.pool_runs import adaptive_old_scores

    retriever = pipeline.retriever
    assert isinstance(retriever, M.AdaptiveOldRetriever)
    worked = pipeline.content.worked
    unit = worked[worked["skill_tags"].map(lambda tags: "Unit-Rate" in tags)]
    for mastery in (0.2, 0.5, 0.8):
        hits = retriever.retrieve("Unit-Rate", mastery, 3, k=len(unit))
        # recomputed by hand: every candidate (fewer than 50), CE min-max, BGE centroid profile, old ZPD, no CF
        text = QueryRewriter().rewrite(retriever.query("Unit-Rate", mastery, 3))
        ce = np.asarray(OverlapReranker.score(text, unit["text"].tolist()))
        vectors = WordEncoder.encode(unit["text"].tolist())
        centroid = vectors.mean(0) / np.linalg.norm(vectors.mean(0))
        want = adaptive_old_scores(ce, vectors @ centroid, unit["difficulty"].to_numpy(), mastery)
        cos = np.clip((vectors @ centroid + 1) / 2, 0, 1)
        sem = (ce - ce.min()) / (ce.max() - ce.min())
        zpd = np.array([zpd_score(d - mastery) for d in unit["difficulty"]])
        assert want == pytest.approx(0.35 * sem + 0.65 * cos * zpd)  # beta 0.65, no CF term
        order = sorted(range(len(unit)), key=lambda j: (-want[j], unit["chunk_id"].iat[j]))
        assert [chunk for chunk, _ in hits] == unit["chunk_id"].iloc[order].tolist()
        assert [score for _, score in hits] == pytest.approx(want[order])
    first = retriever.retrieve("Unit-Rate", 0.5, 3)[0][0]
    excluded = retriever.retrieve("Unit-Rate", 0.5, 3, exclude_doc_ids={first.split("#")[0]})
    assert first not in [chunk for chunk, _ in excluded] and len(excluded) == M.DOCUMENTS
    assert retriever.retrieve("No-Such-Skill", 0.5, 2) == []
    assert "mastery 0.5 on Unit Rate" in retriever.query("Unit-Rate", 0.5, 2)  # the gold query form
    # a teacher's request reads like the gold query whose rule maps its mastery to the level
    from lmsrag.labels.rubric import target_level
    assert all(target_level(retriever.query_mastery(level, 0.5)) == level for level in (2, 3, 4, 5))


def test_adaptive_old_follows_the_learner_level(pipeline) -> None:
    """The ZPD term moves the top documents with mastery (what adaptive_ltr did not do on gold)."""
    levels = pipeline.content.worked.set_index("chunk_id")["difficulty_level"]
    mean_level = {m: np.mean([levels[c] for c, _ in pipeline.retriever.retrieve("Unit-Rate", m, 3, k=3)])
                  for m in (0.1, 0.7)}
    assert mean_level[0.7] > mean_level[0.1]


def test_recommend_orders_unseen_exercises_by_distance_to_the_target(pipeline) -> None:
    state = LearnerState(user_id=7)
    rows = pipeline.recommender.recommend(user_id=7, state=state, query_vector=None, target_subject="Mathematics",
                                          target_grade="all", target_skill="Unit-Rate", top_k=50)
    assert len(rows) == 12
    fits = [row["ranking_score"] for row in rows]
    assert fits == sorted(fits, reverse=True)
    first = rows[0]
    assert first["mastery"] == 0.6 and first["mastery_source"] == "skill_prior"
    expected = M.expected_correct(first["p_correct_hist"], first["difficulty"])
    assert first["cf_predicted_success"] == pytest.approx(M.calibrated_p_hat(0.6, 0, expected, COEF))
    assert first["cf_score"] is None and first["zpd_band"] in {"in", "near", "stretch", "easy", "hard"}
    state.seen.append(first["item_id"])
    again = pipeline.recommender.recommend(user_id=7, state=state, query_vector=None, target_subject="Mathematics",
                                           target_grade="all", target_skill="Unit-Rate", top_k=50)
    assert first["item_id"] not in {row["item_id"] for row in again}


def test_score_items_reads_one_minus_difficulty_and_practised_mastery(pipeline) -> None:
    state = LearnerState(user_id=8)
    state.canonical_M["Unit-Rate"] = 0.8
    state.canonical_attempts["Unit-Rate"] = 9
    items = [{"task_id": f"T{i}", "item_id": f"GEN-{i}", "skill_tag": "Unit-Rate", "difficulty": d, "doc_id": None}
             for i, d in enumerate((0.3, 0.6, 0.9))]
    rows = pipeline.recommender.score_items(user_id=8, state=state, query_vector=None, target_skill="Unit-Rate",
                                            items=items)
    by_task = {row["task_id"]: row for row in rows}
    assert by_task["T1"]["cf_predicted_success"] == pytest.approx(M.calibrated_p_hat(0.8, 9, 0.4, COEF))
    assert by_task["T1"]["delta"] == pytest.approx(0.6 - 0.8)
    assert {row["mastery_source"] for row in rows} == {"canonical_skill_ema"}
    assert [row["ranking_score"] for row in rows] == sorted((row["ranking_score"] for row in rows), reverse=True)


# ---------------------------------------------------------------- Layer 5, Layer 6
def test_prepare_activity_grounds_on_retrieved_documents_without_the_reference(pipeline) -> None:
    generator = pipeline.generator
    generator.contexts.clear()
    activity = pipeline.prepare_activity(
        user_id=99, query="unused", target_subject="Mathematics", target_grade="all", target_skill="Unit-Rate",
        mode="socratic", target_difficulty=0.46, issue_task=False,
    )
    context = generator.contexts[-1]
    reference = context.candidate_tasks[0]
    # the reference is the exercise closest to the teacher's difficulty (ties: smaller item id)
    unit_rate = [item for item in pipeline.content.bank if item["skill_tag"] == "Unit-Rate"]
    closest = min(unit_rate, key=lambda item: (abs(item["difficulty"] - 0.46), item["item_id"]))
    assert reference["item_id"] == closest["item_id"]
    docs = context.retrieved_docs
    assert 1 <= len(docs) <= M.DOCUMENTS
    assert all(doc["doc_id"] == doc["chunk_id"] and doc["doc_id"].endswith("#0") for doc in docs)
    assert closest["doc_id"] not in {doc["source_doc_id"] for doc in docs}  # the model cannot copy the reference
    assert context.constraints["target_difficulty"] == closest["difficulty"]
    # the answer key reaches only the internal task
    assert "answer_key" not in activity.generation["task"]
    assert activity.internal_task["answer_key"] == "42"
    assert activity.internal_task["reference_item_id"] == closest["item_id"]
    assert activity.item_id.startswith("GEN-")
    with pytest.raises(ValueError):
        pipeline.prepare_activity(user_id=99, query="", target_subject="Mathematics", target_grade="all",
                                  target_skill="Unit-Rate", issue_task=True)


def test_feedback_starts_a_skill_from_its_prior() -> None:
    database = memory_database()
    database.create_schema()
    store = DatabaseStateStore(database)
    loop = M.PriorFeedbackLoop(store, prior=params().prior, alpha=0.1)
    store.register_identity(5, "5" * 64)
    task = {"item_id": "GEN-1", "skill_tag": "Unit-Rate", "difficulty": 0.6, "response_type": "exact",
            "answer_key": "42", "user_id": 5, "status": "issued"}
    result = loop.submit(user_id=5, event_id="e1", task=task, response="42", rt_ms=1000.0)
    assert result["state"].canonical_M["Unit-Rate"] == pytest.approx(0.1 * 1 + 0.9 * 0.6)
    other = {**task, "item_id": "GEN-2", "skill_tag": "Mean"}  # no prior: neutral 0.5
    result = loop.submit(user_id=5, event_id="e2", task=other, response="0", rt_ms=1000.0)
    assert result["state"].canonical_M["Mean"] == pytest.approx(0.9 * 0.5)
    database.close()


# ---------------------------------------------------------------- the service on v2
RATED = (1.7, 1.7, 2.0, 2.4, 2.6)  # bank levels: a generator that writes about level 2 whatever it is asked


def fixed_curve(pipeline_: M.V2Pipeline, rated=RATED) -> flow.GeneratorCurve:
    return flow.GeneratorCurve.from_levels("test", rated, flow.level_medians(pipeline_.recommender.exercise_bank),
                                           flow.IDENTITY_SCALE)


@pytest.fixture
def v2_service():
    database = memory_database()
    pipeline = v2_pipeline(DatabaseStateStore(database))
    engine = ServiceEngine(database, pipeline, LEARNER_SALT, curve=fixed_curve(pipeline))
    app = create_app(service_engine=engine, service_token=SERVICE_TOKEN)
    with TestClient(app) as client:
        yield client, pipeline, database
    database.close()


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {SERVICE_TOKEN}"}


def test_service_flow_on_v2(v2_service) -> None:
    client, pipeline, database = v2_service
    assert client.get("/health").json() == {"status": "ok", "models": "v2"}

    catalog = client.get("/skills", headers=auth())
    assert catalog.status_code == 200
    assert catalog.json()["skills"] == ["Mean", "Unit-Rate"]
    assert client.get("/skills").status_code == 401

    # the grade has no meaning on corpus v2 and is ignored
    generated = client.post("/generate", headers=auth(), json={
        "teacher_id": "t1", "course_id": "c1", "skill_tag": "Unit-Rate", "difficulty": 0.46, "count": 2,
        "grade": "8", "mode": "socratic",
    })
    assert generated.status_code == 200, generated.text
    tasks = generated.json()["tasks"]
    assert [task["status"] for task in tasks] == ["draft", "draft"]
    assert "answer_key" not in generated.text
    refs = [call.candidate_tasks[0]["item_id"] for call in pipeline.generator.contexts[-2:]]
    assert refs[0] != refs[1]  # one source exercise per task of a batch
    # ... and one template: Khan exercises of one problem type differ only in their numbers
    assert flow.seed_template(refs[0]) != flow.seed_template(refs[1])
    citation = tasks[0]["citations"][0]
    assert citation["chunk_id"].endswith("#0") and citation["doc_id"] == citation["chunk_id"].split("#")[0]
    with database.engine.connect() as connection:
        stored = connection.execute(select(task_citations.c.chunk_id)).scalars().all()
    assert all(chunk.endswith("#0") for chunk in stored)  # exactly the cited chunk, not its whole document

    for task in tasks:
        assert client.post(f"/tasks/{task['task_id']}/review", headers=auth(), json={"action": "approve"}).status_code == 200

    profile = client.get("/profile/learner-1", headers=auth())
    assert profile.status_code == 200, profile.text
    assert profile.json()["mastery"]["Unit-Rate"] == 0.6  # the skill prior, not 0.5
    assert profile.json()["mastery"]["Mean"] == 0.5        # no Junyi prior: neutral

    ranked = client.post("/tasks/rank", headers=auth(), json={
        "user_id": "learner-1", "task_ids": [task["task_id"] for task in tasks], "k": 5,
    })
    assert ranked.status_code == 200, ranked.text
    reason = ranked.json()["ranked"][0]["reason"]
    assert reason["mastery_source"] == "skill_prior" and reason["cold_start"] is True
    assert reason["cf_score"] is None and reason["semantic_score"] is None and reason["profile_score"] is None
    # a new task starts from the generator curve's expected difficulty at 0.46, not from the request
    estimate = fixed_curve(pipeline).expected_at(0.46)
    assert tasks[0]["source"] == "generated" and tasks[0]["difficulty"] == 0.46
    assert tasks[0]["difficulty_estimate"] == pytest.approx(estimate)
    assert ranked.json()["ranked"][0]["difficulty"] == pytest.approx(estimate)
    assert reason["p_hat"] == pytest.approx(M.calibrated_p_hat(0.6, 0, 1 - estimate, COEF), abs=1e-9)
    assert reason["zpd_band"] == M.zpd_band(reason["p_hat"], 0.5, 0.8)

    submitted = client.post("/submit", headers=auth(), json={
        "user_id": "learner-1", "task_id": tasks[0]["task_id"], "answer": "42", "idempotency_key": "k1",
        "rt_ms": 1000,
    })
    assert submitted.status_code == 200, submitted.text
    body = submitted.json()
    assert body["correct"] is True
    assert body["mastery_before"] == {"Unit-Rate": 0.6}
    assert body["mastery_after"]["Unit-Rate"] == pytest.approx(0.64)

    recommended = client.post("/recommend", headers=auth(), json={"user_id": "learner-1", "k": 50})
    assert recommended.status_code == 200, recommended.text
    items = recommended.json()["recommendations"]
    assert len({item["item_id"] for item in items}) == len(items)  # a two-skill exercise appears once
    assert all(item["reason"]["cf_score"] is None for item in items)


def test_v2_unrepresented_difficulty_returns_needs_review(v2_service) -> None:
    client, _, _ = v2_service
    generated = client.post("/generate", headers=auth(), json={
        "teacher_id": "t1",
        "course_id": "c1",
        "skill_tag": "Unit-Rate",
        "difficulty": 1.0,
        "count": 1,
        "mode": "practice",
    })
    assert generated.status_code == 200, generated.text
    task = generated.json()["tasks"][0]
    assert task["status"] == "needs_review"
    assert task["prompt"] == ""
    assert "answer_key" not in generated.text


# ---------------------------------------------------------------- the class flow (lmsrag.service.flow)
CLASS = [f"learner-{i}" for i in range(6)]


def round_body(course: str = "c1", **extra) -> dict:
    return {"teacher_id": "t1", "course_id": course, "skill_tag": "Unit-Rate", "user_ids": CLASS, **extra}


def test_the_skill_catalog_says_what_a_round_can_do_with_each_skill(v2_service) -> None:
    """The teacher picks a topic from /skills; its catalog gives each skill's gradable bank exercises and the levels a
    round may ask the generator for, counted as plan_round counts them."""
    client, _pipeline, _ = v2_service
    engine = client.app.state.service_engine
    body = client.get("/skills", headers=auth()).json()
    assert [entry["skill_tag"] for entry in body["catalog"]] == body["skills"] == ["Mean", "Unit-Rate"]
    for entry in body["catalog"]:
        plan = client.post("/rounds/plan", headers=auth(), json={"course_id": "c-catalog", "skill_tag": entry["skill_tag"],
                                                                 "user_ids": CLASS}).json()["plan"]
        assert entry["bank"] == plan["pool_bank"] == len(engine._bank_candidates(entry["skill_tag"]))
        assert entry["levels"] == [level for level, n in zip(flow.LEVELS, plan["seeds_per_level"]) if n > 0]
    assert next(entry for entry in body["catalog"] if entry["skill_tag"] == "Unit-Rate")["bank"] == 12

    engine.curve = None  # no measured curve: a round generates nothing, the bank still serves
    assert all(entry["levels"] == [] for entry in client.get("/skills", headers=auth()).json()["catalog"])


def test_round_plan_cold_class_is_served_by_the_bank(v2_service) -> None:
    client, pipeline, _ = v2_service
    plan = client.post("/rounds/plan", headers=auth(), json={"course_id": "c1", "skill_tag": "Unit-Rate",
                                                             "user_ids": CLASS})
    assert plan.status_code == 200, plan.text
    plan = plan.json()["plan"]
    # the pool starts with the skill's gradable bank exercises (12 Unit-Rate exercises, one also tagged Mean)
    assert plan["pool_bank"] == 12 and plan["pool_generated"] == 0
    assert plan["band"] == [0.5, 0.8] and plan["need"] == flow.NEED and plan["class_size"] == 6
    # cold learners at the prior: no bank exercise has p_hat in the band, so all six lack tasks, three groups
    assert plan["lacking"] == 6
    # d* of a cold learner is below anything this generator writes: the bank serves the three groups (one decision,
    # one entry), nothing is generated
    assert [(group["action"], group["reason"], group["learners"]) for group in plan["groups"]] == \
        [("bank", "out_of_reach", 6)]
    assert plan["to_generate"] == 0 and plan["curve"]["model"] == "test"
    assert client.post("/rounds/plan", headers=auth(), json={"course_id": "c1", "skill_tag": "Nope",
                                                             "user_ids": CLASS}).status_code == 404


def test_round_adds_the_bank_and_generates_for_groups_in_reach(v2_service) -> None:
    client, pipeline, database = v2_service
    engine = client.app.state.service_engine
    engine.curve = fixed_curve(pipeline, rated=(1.0, 2.0, 3.0, 4.0, 5.0))  # an exact generator
    before = len(pipeline.generator.contexts)
    response = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=2, mode="practice"))
    assert response.status_code == 200, response.text
    body = response.json()
    plan, returned = body["plan"], body["tasks"]
    # the three groups ask for the same level (all learners are cold): one request of two tasks
    assert [(group["action"], group["level"], group["learners"]) for group in plan["groups"]] == \
        [("generate", 1, 6)]
    assert plan["to_generate"] == 2 and len(pipeline.generator.contexts) - before == 2
    bank = [task for task in returned if task["source"] == "bank"]
    generated = [task for task in returned if task["source"] == "generated"]
    assert len(bank) == 12 and all(task["status"] == "approved" and task["mode"] == "practice" for task in bank)
    assert all(task["task_id"].startswith("bank-") and task["response_type"] == "numeric" for task in bank)
    assert len(generated) == 2 and all(task["status"] == "draft" for task in generated)
    level1 = flow.level_medians(pipeline.recommender.exercise_bank)[0]
    assert all(task["difficulty"] == pytest.approx(level1) for task in generated)
    assert all(task["difficulty_estimate"] == pytest.approx(engine.curve.expected[0]) for task in generated)
    assert "answer_key" not in response.text

    # a second round does not add the bank twice
    again = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=1))
    assert again.status_code == 200, again.text
    assert sorted(task["task_id"] for task in again.json()["tasks"] if task["source"] == "bank") == \
        sorted(task["task_id"] for task in bank)
    assert again.json()["plan"]["pool_bank"] == 12


def test_answers_move_a_generated_tasks_difficulty_not_a_bank_exercises(v2_service) -> None:
    client, pipeline, database = v2_service
    engine = client.app.state.service_engine
    engine.curve = fixed_curve(pipeline, rated=(1.0, 2.0, 3.0, 4.0, 5.0))
    returned = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=1)).json()["tasks"]
    task = next(task for task in returned if task["source"] == "generated")
    bank_task = next(task for task in returned if task["source"] == "bank")
    assert client.post(f"/tasks/{task['task_id']}/review", headers=auth(), json={"action": "approve"}).status_code == 200

    start = task["difficulty_estimate"]
    p_hat = M.calibrated_p_hat(0.6, 0, 1 - start, COEF)  # learner-0 at the Unit-Rate prior, no answer yet
    answer = client.post("/submit", headers=auth(), json={"user_id": "learner-0", "task_id": task["task_id"],
                                                           "answer": "42", "idempotency_key": "a1"})
    assert answer.status_code == 200 and answer.json()["correct"] is True
    first = client.get(f"/tasks/{task['task_id']}", headers=auth()).json()["task"]
    assert first["answers"] == 1
    assert first["difficulty_estimate"] == pytest.approx(flow.item_step(start, 0, 1.0, p_hat, COEF[2]))
    assert first["difficulty_estimate"] < start
    # the answer carries the new estimate, so Moodle's copy of the task shows what the system now works with
    assert answer.json()["difficulty_estimate"] == pytest.approx(first["difficulty_estimate"])
    # the same answer sent again (Moodle's retry) changes nothing
    client.post("/submit", headers=auth(), json={"user_id": "learner-0", "task_id": task["task_id"],
                                                 "answer": "42", "idempotency_key": "a1"})
    assert client.get(f"/tasks/{task['task_id']}", headers=auth()).json()["task"]["answers"] == 1
    # a wrong answer through /sync: K = max(k_min, k0 / 2) = 0.5, and the task looks harder again
    p_hat = M.calibrated_p_hat(0.6, 0, 1 - first["difficulty_estimate"], COEF)
    synced = client.post("/sync", headers=auth(), json={"events": [{"user_id": "learner-1", "task_id": task["task_id"],
                                                                    "answer": "7", "idempotency_key": "s1"}]})
    assert synced.status_code == 200 and synced.json()["accepted"] == 1
    second = client.get(f"/tasks/{task['task_id']}", headers=auth()).json()["task"]
    assert second["answers"] == 2
    assert second["difficulty_estimate"] == pytest.approx(
        flow.item_step(first["difficulty_estimate"], 1, 0.0, p_hat, COEF[2]))
    assert synced.json()["results"][0]["difficulty_estimate"] == pytest.approx(second["difficulty_estimate"])

    # a bank exercise keeps its difficulty; the learner's mastery still moves
    gold = pipeline.recommender.exercise_bank
    key = next(item["gold_answer"] for item in gold if item["item_id"] == bank_task["item_id"])
    graded = client.post("/submit", headers=auth(), json={"user_id": "learner-2", "task_id": bank_task["task_id"],
                                                           "answer": str(key), "idempotency_key": "b1"})
    assert graded.status_code == 200 and graded.json()["correct"] is True
    assert graded.json()["difficulty_estimate"] is None
    after = client.get(f"/tasks/{bank_task['task_id']}", headers=auth()).json()["task"]
    assert after["answers"] == 0 and after["difficulty_estimate"] == pytest.approx(bank_task["difficulty"])


def test_rank_orders_the_class_pool_and_skips_exercises_answered_elsewhere(v2_service) -> None:
    client, pipeline, _ = v2_service
    first = client.post("/rounds", headers=auth(), json=round_body("c1")).json()["tasks"]
    other = client.post("/rounds", headers=auth(), json=round_body("c2")).json()["tasks"]
    bank1 = {task["item_id"]: task for task in first if task["source"] == "bank"}
    bank2 = {task["item_id"]: task for task in other if task["source"] == "bank"}
    assert bank1.keys() == bank2.keys() and all(bank1[k]["task_id"] != bank2[k]["task_id"] for k in bank1)

    ranked = client.post("/tasks/rank", headers=auth(), json={
        "user_id": "learner-3", "task_ids": [task["task_id"] for task in bank1.values()], "k": 50})
    assert ranked.status_code == 200, ranked.text
    rows = ranked.json()["ranked"]
    assert len(rows) == 12 and all(row["reason"]["source"] == "bank" for row in rows)
    # a bank exercise reads its template's history success rate when it has one (as /recommend does)
    by_item = {item["item_id"]: item for item in pipeline.recommender.exercise_bank}
    for row in rows:
        item = by_item[next(k for k, task in bank1.items() if task["task_id"] == row["task_id"])]
        expected = M.expected_correct(item.get("p_correct_hist"), item["difficulty"])
        assert row["reason"]["p_hat"] == pytest.approx(M.calibrated_p_hat(0.6, 0, expected, COEF))
    fits = [row["reason"]["zpd_score"] for row in rows]
    assert fits == sorted(fits, reverse=True)

    # learner-3 answers an exercise in course c1: course c2's copy of it is no longer offered
    item_id, task = next(iter(bank1.items()))
    key = by_item[item_id]["gold_answer"]
    assert client.post("/submit", headers=auth(), json={"user_id": "learner-3", "task_id": task["task_id"],
                                                        "answer": str(key), "idempotency_key": "x1"}).status_code == 200
    ranked = client.post("/tasks/rank", headers=auth(), json={
        "user_id": "learner-3", "task_ids": [task["task_id"] for task in bank2.values()], "k": 50}).json()
    assert bank2[item_id]["task_id"] in ranked["skipped"] and len(ranked["ranked"]) == 11


def test_a_teacher_hides_a_bank_exercise_of_the_class_pool_and_shows_it_again(v2_service) -> None:
    client, pipeline, _ = v2_service
    bank = [task for task in client.post("/rounds", headers=auth(), json=round_body("c1")).json()["tasks"]
            if task["source"] == "bank"]
    other = [task for task in client.post("/rounds", headers=auth(), json=round_body("c2")).json()["tasks"]
             if task["source"] == "bank"]
    hidden = bank[0]
    review = lambda task_id, action: client.post(f"/tasks/{task_id}/review", headers=auth(), json={"action": action})
    plan = lambda course: client.post("/rounds/plan", headers=auth(), json={
        "course_id": course, "skill_tag": "Unit-Rate", "user_ids": CLASS}).json()["plan"]
    rank = lambda tasks: client.post("/tasks/rank", headers=auth(), json={
        "user_id": "learner-4", "task_ids": [task["task_id"] for task in tasks], "k": 50}).json()

    response = review(hidden["task_id"], "hide")
    assert response.status_code == 200, response.text
    assert response.json()["task"]["status"] == "hidden"
    # out of the class pool: not counted by a round, not ranked, no answers
    assert plan("c1")["pool_bank"] == 11 and plan("c2")["pool_bank"] == 12   # course c2's copy is not touched
    ranked = rank(bank)
    assert hidden["task_id"] in ranked["skipped"] and len(ranked["ranked"]) == 11
    assert len(rank(other)["ranked"]) == 12
    key = next(item["gold_answer"] for item in pipeline.recommender.exercise_bank if item["item_id"] == hidden["item_id"])
    assert client.post("/submit", headers=auth(), json={"user_id": "learner-4", "task_id": hidden["task_id"],
                                                        "answer": str(key), "idempotency_key": "h1"}).status_code == 409
    # a later round keeps it hidden
    again = client.post("/rounds", headers=auth(), json=round_body("c1")).json()
    assert next(task for task in again["tasks"] if task["task_id"] == hidden["task_id"])["status"] == "hidden"
    assert again["plan"]["pool_bank"] == 11
    # hide only what is shown, show only what is hidden
    assert review(hidden["task_id"], "hide").status_code == 409
    assert review(bank[1]["task_id"], "show").status_code == 409

    response = review(hidden["task_id"], "show")
    assert response.status_code == 200 and response.json()["task"]["status"] == "approved"
    assert plan("c1")["pool_bank"] == 12 and len(rank(bank)["ranked"]) == 12


def test_only_bank_exercises_can_be_hidden(v2_service) -> None:
    client, pipeline, _ = v2_service
    engine = client.app.state.service_engine
    engine.curve = fixed_curve(pipeline, rated=(1.0, 2.0, 3.0, 4.0, 5.0))  # an exact generator: one draft at least
    tasks = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=1)).json()["tasks"]
    generated = next(task for task in tasks if task["source"] == "generated")
    response = client.post(f"/tasks/{generated['task_id']}/review", headers=auth(), json={"action": "hide"})
    assert response.status_code == 409
    approved = client.post(f"/tasks/{generated['task_id']}/review", headers=auth(), json={"action": "approve"})
    assert approved.status_code == 200
    assert client.post(f"/tasks/{generated['task_id']}/review", headers=auth(),
                       json={"action": "hide"}).status_code == 409


def test_a_teacher_deletes_a_generated_task_no_learner_has_answered(v2_service) -> None:
    client, pipeline, _ = v2_service
    engine = client.app.state.service_engine
    engine.curve = fixed_curve(pipeline, rated=(1.0, 2.0, 3.0, 4.0, 5.0))  # an exact generator: two drafts
    tasks = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=2)).json()["tasks"]
    draft, answered = [task for task in tasks if task["source"] == "generated"]
    bank = next(task for task in tasks if task["source"] == "bank")

    response = client.delete(f"/tasks/{draft['task_id']}", headers=auth())
    assert response.status_code == 200, response.text
    assert response.json() == {"deleted": draft["task_id"]}
    assert client.get(f"/tasks/{draft['task_id']}", headers=auth()).status_code == 404
    assert client.delete(f"/tasks/{draft['task_id']}", headers=auth()).status_code == 404
    assert client.delete(f"/tasks/{draft['task_id']}").status_code == 401

    # approved without answers: deletable; with an answer: part of the learner's history, so it stays
    assert client.post(f"/tasks/{answered['task_id']}/review", headers=auth(), json={"action": "approve"}).status_code == 200
    assert client.post("/submit", headers=auth(), json={"user_id": "learner-0", "task_id": answered["task_id"],
                                                        "answer": "42", "idempotency_key": "d1"}).status_code == 200
    assert client.delete(f"/tasks/{answered['task_id']}", headers=auth()).status_code == 409
    assert client.get(f"/tasks/{answered['task_id']}", headers=auth()).status_code == 200
    # a bank exercise is hidden from the class, not deleted
    assert client.delete(f"/tasks/{bank['task_id']}", headers=auth()).status_code == 409


def test_a_delete_raced_by_an_answer_is_a_conflict_and_deletes_nothing(v2_service, monkeypatch) -> None:
    """An answer saved between the check and the delete makes the delete fail on the foreign key: 409, rolled back."""
    import lmsrag.service.engine as engine_module
    from sqlalchemy.exc import IntegrityError

    client, pipeline, database = v2_service
    engine = client.app.state.service_engine
    engine.curve = fixed_curve(pipeline, rated=(1.0, 2.0, 3.0, 4.0, 5.0))
    draft = next(task for task in client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=1)).json()["tasks"]
                 if task["source"] == "generated")
    real_delete = engine_module.delete

    def rows(table):
        with database.engine.connect() as connection:
            return len(connection.execute(select(table).where(table.c.task_id == draft["task_id"])).fetchall())

    before = (rows(engine_module.task_citations), rows(engine_module.assignments))
    assert before[1] == 1

    def racing_delete(table):
        if table is engine_module.tasks:
            raise IntegrityError("DELETE FROM tasks", {}, Exception("submissions_task_id_fkey"))
        return real_delete(table)

    monkeypatch.setattr(engine_module, "delete", racing_delete)
    response = client.delete(f"/tasks/{draft['task_id']}", headers=auth())
    assert response.status_code == 409 and "meanwhile" in response.text
    monkeypatch.setattr(engine_module, "delete", real_delete)
    assert client.get(f"/tasks/{draft['task_id']}", headers=auth()).status_code == 200
    assert (rows(engine_module.task_citations), rows(engine_module.assignments)) == before  # rolled back too


def test_a_skill_without_gradable_bank_exercises_still_gets_tasks(v2_service, monkeypatch) -> None:
    client, pipeline, _ = v2_service
    engine = client.app.state.service_engine
    monkeypatch.setattr(engine, "_bank_candidates", lambda skill: [])  # e.g. a skill whose keys are all choices
    before = len(pipeline.generator.contexts)
    body = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=1)).json()
    assert body["plan"]["pool_bank"] == 0
    assert [(group["action"], group["reason"], group["level"]) for group in body["plan"]["groups"]] == \
        [("generate", "no_bank", 1)]
    assert len(pipeline.generator.contexts) - before == 1 and len(body["tasks"]) == 1


def test_a_round_asks_only_for_levels_the_skill_has_a_reference_at(v2_service, monkeypatch) -> None:
    """Found on the demo Moodle: Area-Rectangle has exercises at levels 1-2 only, the round asked for level 5 and all
    five tasks failed ("No unused exercise of corpus v2 matches the skill and difficulty")."""
    client, pipeline, _ = v2_service
    engine = client.app.state.service_engine
    monkeypatch.setattr(engine, "_bank_candidates", lambda skill: [])
    difficulties = sorted(item["difficulty"] for item in pipeline.recommender.exercise_bank
                          if item["skill_tag"] == "Unit-Rate")
    seed, far = difficulties[len(difficulties) // 2], 1.5  # no exercise lies near 1.5
    exact = fixed_curve(pipeline, rated=(1.0, 2.0, 3.0, 4.0, 5.0))
    engine.curve = flow.GeneratorCurve(model="test", rated_level=exact.rated_level,
                                       requested=(far, far, seed, far, far), expected=exact.expected)
    before = len(pipeline.generator.contexts)
    body = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=1)).json()
    near = len({flow.seed_template(item["item_id"]) for item in pipeline.recommender.exercise_bank
                 if item["skill_tag"] == "Unit-Rate" and abs(item["difficulty"] - seed) <= M.DIFFICULTY_WINDOW + 1e-12})
    assert body["plan"]["seeds_per_level"] == [0, 0, near, 0, 0]
    assert [(group["action"], group["level"]) for group in body["plan"]["groups"]] == [("generate", 3)]
    assert len(pipeline.generator.contexts) - before == 1
    assert [task["status"] for task in body["tasks"]] == ["draft"]  # generated from a reference, not a failure

    # no reference near any level and no gradable bank: the round asks for nothing and says so
    engine.curve = flow.GeneratorCurve(model="test", rated_level=exact.rated_level, requested=(far,) * 5,
                                       expected=exact.expected)
    body = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=1)).json()
    assert body["plan"]["seeds_per_level"] == [0] * 5 and body["plan"]["to_generate"] == 0
    assert [(group["action"], group["reason"]) for group in body["plan"]["groups"]] == [("none", "no_source")]
    assert len(pipeline.generator.contexts) - before == 1 and body["tasks"] == []


def test_a_round_asks_one_task_per_template_and_rewrites_each_once(v2_service) -> None:
    """Found on the demo Moodle: five Area-Rectangle tasks rewritten from four exercises of one template came out
    nearly the same (the area of a square is 64, 81 or 100; find the side)."""
    client, pipeline, _ = v2_service
    engine = client.app.state.service_engine
    engine.curve = fixed_curve(pipeline, rated=(1.0, 2.0, 3.0, 4.0, 5.0))
    before = len(pipeline.generator.contexts)
    body = client.post("/rounds", headers=auth(), json=round_body(tasks_per_group=5)).json()
    level1 = body["plan"]["seeds_per_level"][0]
    assert level1 == 2  # the fixture's level-1 exercises come from templates t0 and t3
    assert [(group["level"], group["count"]) for group in body["plan"]["groups"]] == [(1, 2)]
    refs = [call.candidate_tasks[0]["item_id"] for call in pipeline.generator.contexts[before:]]
    assert len(refs) == 2 and len({flow.seed_template(ref) for ref in refs}) == 2


def test_rounds_need_a_measured_curve(v2_service) -> None:
    client, pipeline, _ = v2_service
    client.app.state.service_engine.curve = None  # GENERATION_MODEL without a measured curve
    before = len(pipeline.generator.contexts)
    body = client.post("/rounds", headers=auth(), json=round_body()).json()
    assert [group["reason"] for group in body["plan"]["groups"]] == ["no_curve"]
    assert body["plan"]["curve"] is None and body["plan"]["to_generate"] == 0
    assert len(pipeline.generator.contexts) == before
    assert len(body["tasks"]) == 12  # the bank still opens the class pool


# ---------------------------------------------------------------- build and guard
def test_build_writes_the_serving_file_and_the_service_refuses_changed_inputs(tmp_path, monkeypatch) -> None:
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    pytest.importorskip("yaml")
    v2, tables = tmp_path / "v2", tmp_path / "tables"
    (v2 / "models").mkdir(parents=True)
    tables.mkdir()
    chunks, bank = corpus_records()
    (v2 / "corpus_chunks.jsonl").write_text("\n".join(json.dumps(c) for c in chunks), encoding="utf-8")
    (v2 / "exercise_bank_v2.jsonl").write_text("\n".join(json.dumps(b) for b in bank), encoding="utf-8")
    (tables / M.CHOICES_TABLE).write_text(json.dumps({
        "ema": {"alpha": 0.1}, "ema_skill": {"fallback_alpha": 0.1}, "best_raw": "ema_skill",
        "item_coef(intercept,logitM,logit_e,log1p_n,se)": list(COEF)}), encoding="utf-8")
    (tables / M.ZPD_TABLE).write_text(json.dumps({"lo": 0.5, "hi": 0.8, "p_hat_model": "ema_skill+item"}),
                                      encoding="utf-8")
    pd.DataFrame({
        "split": ["history"] * 5 + ["validation"],
        "skill_tag": ["Unit-Rate", "Unit-Rate", "junyi:x", "Mean", None, "Mean"],
        "khan_slug": ["t0", "t0", "t1", None, "t2", "t3"],
        "correct": [1, 0, 1, 1, 0, 0],
    }).to_parquet(v2 / "interactions_junyi2015.parquet")

    path = M.build(v2, tables, config.REPO / "configs" / "data.yaml", encoder=WordEncoder())
    frozen = json.loads(path.read_text(encoding="utf-8"))
    assert frozen["skill_prior"] == {"Mean": 1.0, "Unit-Rate": 0.5}  # canonical history rows only
    assert "template_popularity" not in frozen  # an LTR feature: the service has no LTR ranker
    assert frozen["mastery"]["alpha"] == 0.1 and frozen["zpd"] == {
        "lo": 0.5, "hi": 0.8, "target": 0.7, "p_hat_model": "ema_skill+item"}
    assert frozen["retrieval"]["method"] == "adaptive_old" and frozen["retrieval"]["cf"] == "none"
    assert set(frozen["files"]) == {"corpus", "bank", "bge_vectors"}  # no LTR model among the inputs
    with np.load(v2 / "models" / M.VECTORS_FILE) as data:
        assert list(data["chunk_ids"]) == sorted(c["chunk_id"] for c in chunks if c["content_type"] == "worked_example")

    loaded = M.V2Pipeline.from_artifacts(state_store=None, directory=v2, generator=FakeGenerator(),
                                         models=(WordEncoder(), OverlapReranker()))
    assert isinstance(loaded.retriever, M.AdaptiveOldRetriever)
    assert loaded.retriever.retrieve("Unit-Rate", 0.5, 2)

    with (v2 / "corpus_chunks.jsonl").open("a", encoding="utf-8") as handle:
        handle.write("\n")
    with pytest.raises(RuntimeError, match="corpus changed"):
        M.V2Pipeline.from_artifacts(state_store=None, directory=v2, generator=FakeGenerator(),
                                    models=(WordEncoder(), OverlapReranker()))
    monkeypatch.setenv("SERVICE_MODELS", "v3")
    with pytest.raises(ValueError, match="SERVICE_MODELS"):
        ServiceEngine.from_artifacts(memory_database(), LEARNER_SALT)


# ---------------------------------------------------------------- the real artifacts
REAL = config.ART / "v2"
GOLD_RUN = REAL / "pool_runs" / "adaptive_old.csv"
GOLD_QUERIES = config.REPO / "lmsrag" / "data" / "gold" / "queries_v1.csv"


@pytest.mark.skipif(not ((REAL / "models" / M.VECTORS_FILE).is_file() and GOLD_RUN.is_file()),
                    reason="needs corpus v2, the BGE vectors of service_v2 and the gold run of adaptive_old")
def test_real_artifacts_reproduce_the_gold_adaptive_old_run() -> None:
    """The served retriever is the system scored on gold-v1 (its top 10 for a sample of gold queries)."""
    pd = pytest.importorskip("pandas")
    pytest.importorskip("sentence_transformers")
    loaded = M.V2Pipeline.from_artifacts(state_store=None, generator=FakeGenerator())
    run = pd.read_csv(GOLD_RUN, dtype={"query_id": str, "chunk_id": str})
    queries = pd.read_csv(GOLD_QUERIES, dtype={"query_id": str})
    for q in queries.iloc[::9].itertuples():
        want = run[run["query_id"] == q.query_id].sort_values("rank")["chunk_id"].tolist()
        got = loaded.retriever.retrieve(q.skill_tag, float(q.mastery), int(q.target_level), k=len(want))
        assert [chunk for chunk, _ in got] == want, q.query_id
