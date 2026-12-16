from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.pool import StaticPool

from lmsrag.application import LearningActivity
from lmsrag.layer4_recommender.recommender import zpd_score
from lmsrag.layer5_generation.generator import GenerationValidationError
from lmsrag.layer6_feedback.feedback import FeedbackLoop
from lmsrag.service.app import create_app
from lmsrag.service.db import (
    DatabaseStateStore,
    ServiceDatabase,
    applied_feedback_events,
    decision_log,
    learners,
    submissions,
    tutor_turns,
)
from lmsrag.service import engine as engine_module
from lmsrag.service.engine import ServiceEngine

SERVICE_TOKEN = "test-service-token-that-is-at-least-32-characters"
LEARNER_SALT = "test-learner-salt-that-is-at-least-32-characters"


class FakeEncoder:
    def encode_queries(self, queries: list[str]) -> np.ndarray:
        return np.asarray([[1.0, 0.0] for _ in queries], dtype="float32")


class FakeRecommender:
    exercise_bank = [{
        "item_id": "bank-item-1",
        "doc_id": "doc-1",
        "subject": "Mathematics",
        "grade": "8",
        "skill_tag": "Unit-Rate",
        "difficulty": 0.6,
        "statement": "A source exercise.",
        "response_type": "exact",
        "mapping_status": "mapped",
    }]
    chunk_ids_by_doc = {"doc-1": [0]}

    def __init__(self) -> None:
        self.store = SimpleNamespace(
            meta=[{
                "chunk_id": "chunk-1",
                "doc_id": "doc-1",
                "source": "test-source",
                "skill_tag": "Unit-Rate",
                "text": "Grounding text for the test.",
            }],
            vectors=np.asarray([[1.0, 0.0]], dtype="float32"),
        )

    def recommend(self, **_kwargs: object) -> list[dict[str, object]]:
        assert _kwargs["target_skill"] == "Unit-Rate"
        return [{
            **self.exercise_bank[0],
            "ranking_score": 0.9,
            "mastery": 0.5,
            "cf_predicted_success": 0.7,
            "zpd_score": 0.8,
            "cf_score": 0.9,
            "mastery_source": "neutral_cold_start",
        }]

    def score_items(self, *, user_id, state, query_vector, target_skill, items):
        """Stand-in for HybridRecommender.score_items: the ZPD term alone orders the items."""
        assert int(state.user_id) == int(user_id)
        mastery = float(state.canonical_M.get(target_skill, 0.5))
        rows = []
        for item in items:
            delta = float(item["difficulty"]) - mastery
            zpd = zpd_score(delta)
            rows.append({
                **item,
                "mastery": mastery,
                "mastery_source": "canonical_skill_ema" if target_skill in state.canonical_M
                else "neutral_cold_start",
                "delta": delta,
                "zpd_score": zpd,
                "cf_predicted_success": 0.7,
                "cf_score": 1.0,
                "semantic_score": 1.0 if item.get("doc_id") in self.chunk_ids_by_doc else 0.5,
                "profile_score": 0.5 * zpd,
                "ranking_score": zpd,
            })
        rows.sort(key=lambda row: row["ranking_score"], reverse=True)
        return rows


class FakePipeline:
    models_version = "v1"
    uses_grade = True

    @staticmethod
    def skill_prior(skill_tag: str) -> float:
        return 0.5

    def __init__(self, state_store: DatabaseStateStore) -> None:
        self.state_store = state_store
        self.feedback = FeedbackLoop(state_store)
        self.recommender = FakeRecommender()
        self.encoder = FakeEncoder()
        self.fail_generation = False
        self.generation_calls: list[dict[str, object]] = []

    def prepare_activity(self, **kwargs: object) -> LearningActivity:
        self.generation_calls.append(kwargs)
        if self.fail_generation:
            raise GenerationValidationError("model JSON remained invalid after repair")
        mode = str(kwargs["mode"])
        generation = {
            "schema_version": "1.0",
            "status": "ok",
            "mode": mode,
            "task": {
                "item_id": "new_task",
                "skill_tag": "Unit-Rate",
                "difficulty": 0.6,
                "prompt": "What is the answer?",
                "response_type": "exact",
                "hints": ["Check the arithmetic."],
                "personalization_reason": "Practice a mapped skill.",
                "supporting_doc_ids": ["doc-1"],
            },
            "tutor_turn": (
                {"question": "What operation should you use?", "follow_up_questions": []}
                if mode == "socratic" else None
            ),
            "safety": {"contains_final_answer": False, "grounded": True},
        }
        return LearningActivity(
            task_id=None,
            item_id=None,
            generation=generation,
            internal_task={
                "item_id": "GEN-test-task",
                "answer_key": "42",
                "skill_tag": "Unit-Rate",
                "difficulty": 0.6,
                "response_type": "exact",
                "reference_item_id": f"bank-item-{len(self.generation_calls)}",
            },
            stage_latency_ms={"retrieval": 1.0, "generation": 2.0},
        )

    def close(self) -> None:
        return None


@pytest.fixture
def service():
    raw_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    database = ServiceDatabase(raw_engine)
    state_store = DatabaseStateStore(database)
    pipeline = FakePipeline(state_store)
    service_engine = ServiceEngine(database, pipeline, LEARNER_SALT)
    app = create_app(service_engine=service_engine, service_token=SERVICE_TOKEN)
    with TestClient(app) as client:
        yield client, pipeline, database
    database.close()


def headers() -> dict[str, str]:
    return {"Authorization": f"Bearer {SERVICE_TOKEN}"}


def assert_no_answer_key(response) -> None:
    assert "answer_key" not in response.text


def decision_count(database: ServiceDatabase, endpoint: str) -> int:
    with database.engine.connect() as connection:
        return int(connection.execute(
            select(func.count()).select_from(decision_log).where(
                decision_log.c.endpoint == endpoint
            )
        ).scalar_one())


def test_health_recommendation_and_bearer_auth(service) -> None:
    client, _, database = service
    health = client.get("/health")
    unauthorized = client.post("/recommend", json={"user_id": "moodle-user"})
    assert health.status_code == 200
    assert health.json() == {"status": "ok", "models": "v1"}
    assert unauthorized.status_code == 401
    assert_no_answer_key(health)
    assert_no_answer_key(unauthorized)

    response = client.post(
        "/recommend",
        headers=headers(),
        json={"user_id": "moodle-user", "skill_tag": "Unit-Rate", "k": 3},
    )
    assert response.status_code == 200
    recommendation = response.json()["recommendations"][0]
    assert recommendation["item_id"] == "bank-item-1"
    assert recommendation["citations"] == [{"chunk_id": "chunk-1", "source": "test-source"}]
    assert recommendation["reason"]["cold_start"] is True
    # v1 names the band from delta = 0.6 - 0.5 (Bảng 2.4: [0.05, 0.30] is in the zone)
    assert recommendation["reason"]["zpd_band"] == "in"
    assert_no_answer_key(response)
    assert decision_count(database, "health") == 1
    assert decision_count(database, "recommend") == 1
    assert decision_count(database, "/recommend") == 1


def test_review_gate_submission_idempotency_and_private_identity(service) -> None:
    client, _, database = service
    generated = client.post(
        "/generate",
        headers=headers(),
        json={
            "teacher_id": "teacher-1",
            "course_id": "course-1",
            "skill_tag": "Unit-Rate",
            "difficulty": 0.6,
            "count": 1,
        },
    )
    assert generated.status_code == 200
    task = generated.json()["tasks"][0]
    assert task["status"] == "draft"
    assert_no_answer_key(generated)

    submission = {
        "user_id": "moodle-user-42",
        "task_id": task["task_id"],
        "answer": "42",
        "idempotency_key": "attempt-1",
    }
    unapproved_submission = client.post("/submit", headers=headers(), json=submission)
    assert unapproved_submission.status_code == 409
    assert_no_answer_key(unapproved_submission)

    approved = client.post(
        f"/tasks/{task['task_id']}/review",
        headers=headers(),
        json={"action": "approve"},
    )
    assert approved.status_code == 200
    assert approved.json()["task"]["status"] == "approved"
    assert_no_answer_key(approved)

    cold_profile = client.get("/profile/moodle-user-42", headers=headers())
    assert cold_profile.status_code == 200
    assert_no_answer_key(cold_profile)
    assert cold_profile.json()["mastery"]["Unit-Rate"] == 0.5
    assert cold_profile.json()["variance"] == 0.25

    first = client.post("/submit", headers=headers(), json=submission)
    replay = client.post("/submit", headers=headers(), json=submission)
    assert first.status_code == replay.status_code == 200
    assert_no_answer_key(first)
    assert_no_answer_key(replay)
    assert first.json() == replay.json()
    assert first.json()["score"] == 1.0
    assert first.json()["mastery_after"]["Unit-Rate"] > first.json()["mastery_before"]["Unit-Rate"]

    changed_answer = {**submission, "answer": "not-42"}
    replay_conflict = client.post("/submit", headers=headers(), json=changed_answer)
    assert replay_conflict.status_code == 409
    assert_no_answer_key(replay_conflict)
    profile = client.get("/profile/moodle-user-42", headers=headers())
    assert profile.status_code == 200
    assert_no_answer_key(profile)
    assert profile.json()["total_attempts"] == 1
    assert profile.json()["attempts_by_skill"] == {"Unit-Rate": 1}

    with database.engine.connect() as connection:
        assert connection.execute(select(func.count()).select_from(submissions)).scalar_one() == 1
        assert connection.execute(
            select(func.count()).select_from(applied_feedback_events)
        ).scalar_one() == 1
        learner_hashes = connection.execute(
            select(learners.c.learner_hash)
        ).scalars().all()
        assert learner_hashes
        assert "moodle-user-42" not in learner_hashes
    assert decision_count(database, "generate") == 1
    assert decision_count(database, "review") == 1
    assert decision_count(database, "profile") == 2
    assert decision_count(database, "submit") == 2
    assert decision_count(database, "/submit") == 2


def test_malformed_generation_is_held_for_teacher_review(service) -> None:
    client, pipeline, database = service
    pipeline.fail_generation = True
    response = client.post(
        "/generate",
        headers=headers(),
        json={
            "teacher_id": "teacher-2",
            "course_id": "course-2",
            "skill_tag": "Unit-Rate",
            "difficulty": 0.6,
            "count": 1,
        },
    )
    assert response.status_code == 200
    assert_no_answer_key(response)
    task = response.json()["tasks"][0]
    assert task["status"] == "needs_review"

    blocked = client.post(
        "/submit",
        headers=headers(),
        json={
            "user_id": "moodle-user-2",
            "task_id": task["task_id"],
            "answer": "42",
            "idempotency_key": "attempt-needs-review",
        },
    )
    assert blocked.status_code == 409
    assert_no_answer_key(blocked)
    assert decision_count(database, "generate") == 1
    assert decision_count(database, "/submit") == 1


def test_socratic_task_returns_a_persisted_turn(service) -> None:
    client, _, database = service
    generated = client.post(
        "/generate",
        headers=headers(),
        json={
            "teacher_id": "teacher-3",
            "course_id": "course-3",
            "skill_tag": "Unit-Rate",
            "difficulty": 0.6,
            "mode": "socratic",
        },
    )
    assert_no_answer_key(generated)
    task = generated.json()["tasks"][0]
    assert generated.status_code == 200
    assert "What operation" in task["tutor_turn"]["question"]
    review = client.post(
        f"/tasks/{task['task_id']}/review",
        headers=headers(),
        json={"action": "approve"},
    )
    assert review.status_code == 200
    assert_no_answer_key(review)

    turn = client.post(
        "/tutor",
        headers=headers(),
        json={
            "user_id": "moodle-user-3",
            "task_id": task["task_id"],
            "session_id": "session-3",
            "message": "42",
        },
    )
    assert turn.status_code == 200
    assert_no_answer_key(turn)
    assert turn.json()["status"] == "correct"
    assert turn.json()["complete"] is True
    with database.engine.connect() as connection:
        assert connection.execute(
            select(func.count()).select_from(tutor_turns)
        ).scalar_one() == 2
        assert connection.execute(
            select(func.count()).select_from(decision_log).where(
                decision_log.c.endpoint == "tutor"
            )
        ).scalar_one() == 1
    assert decision_count(database, "generate") == 1
    assert decision_count(database, "review") == 1


def test_sync_accepts_submissions_and_persists_profile(service) -> None:
    client, _, database = service
    created = client.post(
        "/generate",
        headers=headers(),
        json={
            "teacher_id": "teacher-sync",
            "course_id": "course-sync",
            "skill_tag": "Unit-Rate",
            "difficulty": 0.6,
        },
    )
    assert created.status_code == 200
    assert_no_answer_key(created)
    task = created.json()["tasks"][0]
    approved = client.post(
        f"/tasks/{task['task_id']}/review",
        headers=headers(),
        json={"action": "approve"},
    )
    assert approved.status_code == 200
    assert_no_answer_key(approved)

    synced = client.post(
        "/sync",
        headers=headers(),
        json={
            "events": [{
                "user_id": "offline-user",
                "task_id": task["task_id"],
                "answer": "42",
                "idempotency_key": "offline-attempt",
                "rt_ms": 1200,
            }]
        },
    )
    assert synced.status_code == 200
    assert_no_answer_key(synced)
    assert synced.json()["accepted"] == 1
    assert synced.json()["rejected"] == 0
    assert synced.json()["results"][0]["idempotency_key"] == "offline-attempt"
    assert synced.json()["results"][0]["score"] == 1.0
    profile = client.get("/profile/offline-user", headers=headers())
    assert profile.status_code == 200
    assert_no_answer_key(profile)
    assert profile.json()["attempts_by_skill"] == {"Unit-Rate": 1}
    assert decision_count(database, "generate") == 1
    assert decision_count(database, "review") == 1
    assert decision_count(database, "sync") == 1
    assert decision_count(database, "profile") == 1


def generate_task(client, *, mode: str = "practice", teacher: str = "teacher-x") -> dict:
    response = client.post(
        "/generate",
        headers=headers(),
        json={
            "teacher_id": teacher,
            "course_id": "course-x",
            "skill_tag": "Unit-Rate",
            "difficulty": 0.6,
            "mode": mode,
        },
    )
    assert response.status_code == 200
    assert_no_answer_key(response)
    return response.json()["tasks"][0]


def approve(client, task_id: str):
    response = client.post(
        f"/tasks/{task_id}/review",
        headers=headers(),
        json={"action": "approve"},
    )
    assert_no_answer_key(response)
    return response


def test_exception_new_learner_starts_neutral_with_largest_variance(service) -> None:
    client, _, database = service
    recommended = client.post(
        "/recommend",
        headers=headers(),
        json={"user_id": 987654, "skill_tag": "Unit-Rate"},
    )
    profile = client.get("/profile/987654", headers=headers())
    assert recommended.status_code == profile.status_code == 200
    reason = recommended.json()["recommendations"][0]["reason"]
    assert reason["cold_start"] is True
    assert reason["mastery"] == 0.5
    assert profile.json()["mastery"] == {"Unit-Rate": 0.5}
    assert profile.json()["variance"] == 0.25
    assert profile.json()["total_attempts"] == 0
    assert_no_answer_key(recommended)
    assert_no_answer_key(profile)
    assert decision_count(database, "recommend") == 1
    assert decision_count(database, "profile") == 1


def test_exception_invalid_llm_json_is_logged_with_its_failure(service) -> None:
    client, pipeline, database = service
    pipeline.fail_generation = True
    task = generate_task(client)
    assert task["status"] == "needs_review"
    assert task["prompt"] == ""
    with database.engine.connect() as connection:
        reasons = connection.execute(
            select(decision_log.c.reasons).where(decision_log.c.endpoint == "generate")
        ).scalar_one()
    assert reasons["status"] == "needs_review"
    assert "invalid after repair" in reasons["failure"]


def test_exception_needs_review_task_is_withheld_until_teacher_fixes_it(service) -> None:
    client, pipeline, _ = service
    pipeline.fail_generation = True
    task = generate_task(client)

    premature = approve(client, task["task_id"])
    assert premature.status_code == 409

    edited = client.post(
        f"/tasks/{task['task_id']}/review",
        headers=headers(),
        json={
            "action": "edit",
            "edit": {
                "prompt": "Một xe đi 120 km trong 2 giờ. Vận tốc là bao nhiêu km/h?",
                "answer_key": "60",
            },
        },
    )
    assert edited.status_code == 200
    assert edited.json()["task"]["status"] == "draft"
    assert_no_answer_key(edited)

    blocked = client.post("/submit", headers=headers(), json={
        "user_id": "learner-review", "task_id": task["task_id"],
        "answer": "60", "idempotency_key": "draft-attempt",
    })
    assert blocked.status_code == 409

    assert approve(client, task["task_id"]).status_code == 200
    graded = client.post("/submit", headers=headers(), json={
        "user_id": "learner-review", "task_id": task["task_id"],
        "answer": "60", "idempotency_key": "approved-attempt",
    })
    assert graded.status_code == 200
    assert graded.json()["correct"] is True
    assert_no_answer_key(graded)


def test_exception_duplicate_submission_does_not_update_mastery_twice(service) -> None:
    client, _, database = service
    task = generate_task(client)
    assert approve(client, task["task_id"]).status_code == 200
    payload = {
        "user_id": "learner-dup", "task_id": task["task_id"],
        "answer": "41", "idempotency_key": "same-key", "rt_ms": 900,
    }
    responses = [client.post("/submit", headers=headers(), json=payload) for _ in range(3)]
    assert {response.status_code for response in responses} == {200}
    assert responses[0].json() == responses[1].json() == responses[2].json()
    assert responses[0].json()["correct"] is False
    profile = client.get("/profile/learner-dup", headers=headers()).json()
    assert profile["total_attempts"] == 1
    with database.engine.connect() as connection:
        replays = connection.execute(
            select(decision_log.c.reasons).where(decision_log.c.endpoint == "submit")
        ).scalars().all()
    assert sum(bool(reason.get("idempotent_replay")) for reason in replays) == 2


def test_rejected_task_cannot_be_submitted_or_reviewed_again(service) -> None:
    client, _, _ = service
    task = generate_task(client)
    rejected = client.post(
        f"/tasks/{task['task_id']}/review",
        headers=headers(),
        json={"action": "reject"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["task"]["status"] == "rejected"
    assert approve(client, task["task_id"]).status_code == 409
    submitted = client.post("/submit", headers=headers(), json={
        "user_id": "learner-r", "task_id": task["task_id"],
        "answer": "42", "idempotency_key": "rejected-attempt",
    })
    assert submitted.status_code == 409
    assert_no_answer_key(submitted)


def test_edit_action_requires_edit_fields(service) -> None:
    client, _, database = service
    task = generate_task(client)
    response = client.post(
        f"/tasks/{task['task_id']}/review",
        headers=headers(),
        json={"action": "edit"},
    )
    assert response.status_code == 422
    assert decision_count(database, "/tasks/{task_id}/review") == 1


def test_unknown_task_and_skill_return_not_found(service) -> None:
    client, _, database = service
    missing = "00000000-0000-0000-0000-000000000000"
    responses = [
        client.post(f"/tasks/{missing}/review", headers=headers(), json={"action": "reject"}),
        client.post("/submit", headers=headers(), json={
            "user_id": "u", "task_id": missing, "answer": "1", "idempotency_key": "k",
        }),
        client.post("/tutor", headers=headers(), json={
            "user_id": "u", "task_id": missing, "session_id": "s", "message": "1",
        }),
        client.post("/recommend", headers=headers(), json={
            "user_id": "u", "skill_tag": "No-Such-Skill",
        }),
        client.post("/generate", headers=headers(), json={
            "teacher_id": "t", "course_id": "c", "skill_tag": "Unit-Rate", "difficulty": 0.05,
        }),
    ]
    assert [response.status_code for response in responses] == [404] * 5
    for response in responses:
        assert_no_answer_key(response)
    assert decision_count(database, "/submit") == 1
    assert decision_count(database, "/tutor") == 1


def test_tutor_rejects_practice_tasks_and_completed_sessions(service) -> None:
    client, _, _ = service
    practice = generate_task(client)
    assert approve(client, practice["task_id"]).status_code == 200
    wrong_mode = client.post("/tutor", headers=headers(), json={
        "user_id": "u", "task_id": practice["task_id"], "session_id": "s", "message": "42",
    })
    assert wrong_mode.status_code == 409

    socratic = generate_task(client, mode="socratic", teacher="teacher-s")
    assert approve(client, socratic["task_id"]).status_code == 200
    body = {"user_id": "u", "task_id": socratic["task_id"], "session_id": "s2", "message": "42"}
    assert client.post("/tutor", headers=headers(), json=body).json()["complete"] is True
    again = client.post("/tutor", headers=headers(), json=body)
    assert again.status_code == 409
    assert_no_answer_key(again)


def test_sync_rejects_bad_events_without_blocking_good_ones(service) -> None:
    client, _, database = service
    task = generate_task(client)
    assert approve(client, task["task_id"]).status_code == 200
    events = {"events": [
        {"user_id": "s1", "task_id": task["task_id"], "answer": "42", "idempotency_key": "e1"},
        {"user_id": "s2", "task_id": "missing-task", "answer": "42", "idempotency_key": "e2"},
        {"user_id": "s3", "task_id": task["task_id"], "answer": "7", "idempotency_key": "e3"},
    ]}
    first = client.post("/sync", headers=headers(), json=events)
    replay = client.post("/sync", headers=headers(), json=events)
    assert first.status_code == replay.status_code == 200
    assert first.json() == replay.json()
    assert first.json()["accepted"] == 2
    assert first.json()["rejected"] == 1
    statuses = {item["idempotency_key"]: item["status"] for item in first.json()["results"]}
    assert statuses == {"e1": "graded", "e2": "rejected", "e3": "graded"}
    assert first.json()["results"][1]["error"] == "Task was not found"
    assert_no_answer_key(first)
    with database.engine.connect() as connection:
        assert connection.execute(select(func.count()).select_from(submissions)).scalar_one() == 2
    assert client.get("/profile/s1", headers=headers()).json()["total_attempts"] == 1


def test_every_protected_endpoint_requires_the_bearer_token(service) -> None:
    client, _, database = service
    calls = [
        ("post", "/recommend", {"user_id": "u"}),
        ("post", "/generate", {"teacher_id": "t", "course_id": "c",
                               "skill_tag": "Unit-Rate", "difficulty": 0.6}),
        ("post", "/tasks/x/review", {"action": "approve"}),
        ("post", "/submit", {"user_id": "u", "task_id": "x", "answer": 1,
                             "idempotency_key": "k"}),
        ("get", "/profile/u", None),
        ("post", "/tutor", {"user_id": "u", "task_id": "x", "session_id": "s",
                            "message": "m"}),
        ("post", "/sync", {"events": []}),
        ("get", "/tasks/x", None),
        ("post", "/tasks/rank", {"user_id": "u", "task_ids": ["x"]}),
        ("post", "/profiles", {"user_ids": ["u"]}),
    ]
    for method, path, body in calls:
        kwargs = {"json": body} if body is not None else {}
        wrong = getattr(client, method)(
            path, headers={"Authorization": "Bearer wrong-token"}, **kwargs
        )
        missing = getattr(client, method)(path, **kwargs)
        assert wrong.status_code == missing.status_code == 401, path
    with database.engine.connect() as connection:
        logged = connection.execute(
            select(func.count()).select_from(decision_log)
        ).scalar_one()
    assert logged == 2 * len(calls)


def test_unexpected_errors_return_500_and_are_still_logged(service) -> None:
    client, pipeline, database = service

    def broken_encoder(_queries):
        raise RuntimeError("encoder crashed")

    pipeline.encoder.encode_queries = broken_encoder
    safe_client = TestClient(client.app, raise_server_exceptions=False)
    response = safe_client.post(
        "/recommend",
        headers=headers(),
        json={"user_id": "u", "skill_tag": "Unit-Rate"},
    )
    assert response.status_code == 500
    assert "encoder crashed" not in response.text
    with database.engine.connect() as connection:
        reasons = connection.execute(
            select(decision_log.c.reasons).where(decision_log.c.endpoint == "/recommend")
        ).scalar_one()
    assert reasons == {"http_status": 500}


def test_external_ids_are_validated(service) -> None:
    client, _, _ = service
    for user_id in ["", " ", "x" * 201, True]:
        response = client.post(
            "/recommend",
            headers=headers(),
            json={"user_id": user_id, "skill_tag": "Unit-Rate"},
        )
        assert response.status_code == 422, user_id


def test_generate_batch_uses_a_different_source_exercise_per_task(service) -> None:
    client, pipeline, _ = service
    response = client.post(
        "/generate",
        headers=headers(),
        json={"teacher_id": "t", "course_id": "c", "skill_tag": "Unit-Rate",
              "difficulty": 0.6, "count": 3},
    )
    assert response.status_code == 200
    excluded = [set(call["exclude_item_ids"]) for call in pipeline.generation_calls]
    assert excluded == [set(), {"bank-item-1"}, {"bank-item-1", "bank-item-2"}]


def generate_at(client, difficulty: float, *, mode: str = "practice") -> dict:
    response = client.post(
        "/generate",
        headers=headers(),
        json={"teacher_id": "teacher-r", "course_id": "course-r", "skill_tag": "Unit-Rate",
              "difficulty": difficulty, "mode": mode},
    )
    assert response.status_code == 200, response.text
    return response.json()["tasks"][0]


def test_rank_tasks_orders_approved_tasks_for_the_learner_and_skips_the_rest(service) -> None:
    client, pipeline, database = service
    bank_item = FakeRecommender.exercise_bank[0]
    pipeline.recommender.exercise_bank = [
        {**bank_item, "item_id": f"bank-{d}", "difficulty": d} for d in (0.3, 0.6, 0.9)
    ]
    easy, medium, hard, draft = (generate_at(client, d) for d in (0.3, 0.6, 0.9, 0.6))
    for task in (easy, medium, hard):
        assert approve(client, task["task_id"]).status_code == 200
    ids = [easy["task_id"], medium["task_id"], hard["task_id"], draft["task_id"], "no-such-task"]

    ranked = client.post("/tasks/rank", headers=headers(),
                         json={"user_id": "learner-r", "task_ids": ids, "k": 10})
    assert ranked.status_code == 200, ranked.text
    assert_no_answer_key(ranked)
    body = ranked.json()
    # A new learner has mastery 0.5: difficulty 0.6 is inside the ZPD band (delta 0.10 -> 1.0),
    # 0.9 is a stretch (delta 0.40 -> 0.5) and 0.3 is too easy (delta -0.20 -> 0.3).
    assert [row["task_id"] for row in body["ranked"]] == [medium["task_id"], hard["task_id"], easy["task_id"]]
    first = body["ranked"][0]
    assert first["reason"]["mastery"] == 0.5
    assert first["reason"]["delta"] == pytest.approx(0.1)
    assert first["reason"]["zpd_score"] == 1.0
    assert first["reason"]["cold_start"] is True
    assert first["reason"]["semantic_score"] == 1.0  # its citation doc-1 is indexed
    assert set(body["skipped"]) == {draft["task_id"], "no-such-task"}

    top = client.post("/tasks/rank", headers=headers(),
                      json={"user_id": "learner-r", "task_ids": ids, "k": 1}).json()
    assert [row["task_id"] for row in top["ranked"]] == [medium["task_id"]]

    # An answered task is no longer offered to that learner, but still to another one.
    submitted = client.post("/submit", headers=headers(), json={
        "user_id": "learner-r", "task_id": medium["task_id"], "answer": "42", "idempotency_key": "rank-1",
    })
    assert submitted.status_code == 200
    after = client.post("/tasks/rank", headers=headers(),
                        json={"user_id": "learner-r", "task_ids": ids}).json()
    assert medium["task_id"] not in [row["task_id"] for row in after["ranked"]]
    assert medium["task_id"] in after["skipped"]
    other = client.post("/tasks/rank", headers=headers(),
                        json={"user_id": "learner-other", "task_ids": ids}).json()
    assert other["ranked"][0]["task_id"] == medium["task_id"]
    assert decision_count(database, "rank_tasks") == 4


def test_rank_tasks_validates_its_request(service) -> None:
    client, _, _ = service
    for body in ({"user_id": "u", "task_ids": []},
                 {"user_id": "u", "task_ids": ["x" * 65]},
                 {"user_id": "u", "task_ids": ["x"], "k": 0}):
        assert client.post("/tasks/rank", headers=headers(), json=body).status_code == 422
    nothing = client.post("/tasks/rank", headers=headers(), json={"user_id": "u", "task_ids": ["x"]})
    assert nothing.status_code == 200
    assert nothing.json() == {"ranked": [], "skipped": ["x"]}


def test_profiles_summarise_several_learners_for_a_class_overview(service) -> None:
    client, _, database = service
    task = generate_task(client)
    assert approve(client, task["task_id"]).status_code == 200
    assert client.post("/submit", headers=headers(), json={
        "user_id": "learner-a", "task_id": task["task_id"], "answer": "42", "idempotency_key": "p-1",
    }).status_code == 200

    response = client.post("/profiles", headers=headers(),
                           json={"user_ids": ["learner-a", 77], "skills": ["Unit-Rate", "Mean"]})
    assert response.status_code == 200, response.text
    assert_no_answer_key(response)
    first, second = response.json()["profiles"]
    assert first["user_id"] == "learner-a" and second["user_id"] == 77
    assert set(first["mastery"]) == {"Unit-Rate", "Mean"}
    assert first["mastery"]["Unit-Rate"] > 0.5
    assert first["mastery"]["Mean"] == 0.5
    assert first["total_attempts"] == 1
    assert first["attempts_by_skill"] == {"Unit-Rate": 1}
    assert second["mastery"] == {"Mean": 0.5, "Unit-Rate": 0.5}
    assert second["variance"] == 0.25
    # The single-learner profile reads the same state.
    single = client.get("/profile/learner-a", headers=headers()).json()
    assert single["mastery"]["Unit-Rate"] == first["mastery"]["Unit-Rate"]
    everything = client.post("/profiles", headers=headers(), json={"user_ids": ["learner-a"]}).json()
    assert everything["profiles"][0]["mastery"] == single["mastery"]
    assert decision_count(database, "profiles") == 2


def test_public_task_carries_mode_and_citations(service) -> None:
    client, _, _ = service
    socratic = generate_task(client, mode="socratic")
    assert socratic["mode"] == "socratic"
    assert socratic["tutor_turn"]["question"] == "What operation should you use?"
    assert socratic["citations"] == [{
        "chunk_id": "chunk-1",
        "doc_id": "doc-1",
        "source": "test-source",
        "topic_label": None,
        "content_type": None,
        "text": "Grounding text for the test.",
    }]
    practice = generate_task(client)
    assert practice["mode"] == "practice"

    fetched = client.get(f"/tasks/{socratic['task_id']}", headers=headers())
    assert fetched.status_code == 200
    assert_no_answer_key(fetched)
    assert fetched.json()["task"] == socratic
    approved = approve(client, socratic["task_id"]).json()["task"]
    assert approved["citations"] == socratic["citations"]
    assert client.get("/tasks/no-such-task", headers=headers()).status_code == 404


def test_answer_key_is_available_only_through_review_details(service) -> None:
    client, _, _ = service
    task = generate_task(client)
    review_url = f"/tasks/{task['task_id']}/review"

    assert client.get(review_url).status_code == 401
    details = client.get(review_url, headers=headers())
    assert details.status_code == 200
    assert details.json() == {"answer_key": "42"}

    public_task = client.get(f"/tasks/{task['task_id']}", headers=headers())
    assert public_task.status_code == 200
    assert_no_answer_key(public_task)

    assert approve(client, task["task_id"]).status_code == 200
    assert client.get(review_url, headers=headers()).status_code == 409


class ScriptedReplies:
    """Stand-in for the LLM of /tutor: returns the scripted raw replies in order and keeps every prompt."""

    def __init__(self, *replies: str | Exception) -> None:
        self.replies = list(replies)
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        reply = self.replies.pop(0) if self.replies else self.replies_exhausted()
        if isinstance(reply, Exception):
            raise reply
        return reply

    @staticmethod
    def replies_exhausted() -> str:
        raise AssertionError("the tutor asked the LLM more often than scripted")


def reply_json(message: str, contains_final_answer: bool = False, step_correct: bool = False) -> str:
    import json

    return json.dumps({"step_correct": step_correct, "tutor_message": message,
                       "contains_final_answer": contains_final_answer})


@pytest.fixture
def tutor_service():
    """The service with a scripted LLM for /tutor; yields (client, database, set_replies)."""
    raw_engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    database = ServiceDatabase(raw_engine)
    pipeline = FakePipeline(DatabaseStateStore(database))
    script = ScriptedReplies()
    service_engine = ServiceEngine(database, pipeline, LEARNER_SALT, reply_fn=script)
    app = create_app(service_engine=service_engine, service_token=SERVICE_TOKEN)

    def set_replies(*replies: str | Exception) -> ScriptedReplies:
        script.replies = list(replies)
        script.prompts.clear()
        return script

    with TestClient(app) as client:
        yield client, database, set_replies
    database.close()


def tutor_turn(client, task_id: str, message: str, session: str = "s-llm"):
    response = client.post("/tutor", headers=headers(), json={
        "user_id": "learner-llm", "task_id": task_id, "session_id": session, "message": message,
    })
    assert_no_answer_key(response)
    return response


def tutor_reasons(database: ServiceDatabase) -> list[dict]:
    with database.engine.connect() as connection:
        return [row[0] for row in connection.execute(
            select(decision_log.c.reasons).where(decision_log.c.endpoint == "tutor").order_by(decision_log.c.created_at)
        )]


def test_tutor_answers_a_wrong_step_with_the_llm_reply(tutor_service) -> None:
    client, database, set_replies = tutor_service
    task = generate_task(client, mode="socratic", teacher="teacher-llm")
    assert approve(client, task["task_id"]).status_code == 200
    script = set_replies(reply_json("Đúng là phép chia. Bạn chia số nào cho số nào?"),
                         reply_json("Gần đúng rồi. Kết quả của phép chia đó là bao nhiêu?"))

    first = tutor_turn(client, task["task_id"], "phép chia")
    second = tutor_turn(client, task["task_id"], "chia 84 cho 2")

    assert first.status_code == second.status_code == 200
    assert first.json()["status"] == "hint" and first.json()["complete"] is False
    assert first.json()["message"] == "Đúng là phép chia. Bạn chia số nào cho số nào?"
    assert first.json()["hint"] is None  # the scripted hint is only the fallback
    # The reply prompt is the evaluated one: it carries the dialogue so far and the learner's message.
    assert '"student_message": "phép chia"' in script.prompts[0]
    assert "What operation should you use?" in script.prompts[0]
    assert "Đúng là phép chia. Bạn chia số nào cho số nào?" in script.prompts[1]
    assert [reason["reply"] for reason in tutor_reasons(database)] == ["llm", "llm"]
    with database.engine.connect() as connection:
        stored = [row.content for row in connection.execute(
            select(tutor_turns).where(tutor_turns.c.role == "assistant").order_by(tutor_turns.c.id))]
    assert stored == ["Đúng là phép chia. Bạn chia số nào cho số nào?",
                      "Gần đúng rồi. Kết quả của phép chia đó là bao nhiêu?"]


def test_tutor_refuses_a_leaking_reply_and_falls_back_to_the_hint(tutor_service) -> None:
    client, database, set_replies = tutor_service
    task = generate_task(client, mode="socratic", teacher="teacher-leak")
    assert approve(client, task["task_id"]).status_code == 200
    script = set_replies(reply_json("Đáp án là 42."),                            # detector: leak
                         reply_json("Bạn gần xong rồi.", contains_final_answer=True),  # model says it leaks
                         "not json")

    turn = tutor_turn(client, task["task_id"], "10")

    assert turn.status_code == 200
    assert len(script.prompts) == 3
    assert turn.json()["status"] == "hint"
    assert turn.json()["hint"] == "Check the arithmetic."
    assert "42" not in turn.text
    reason = tutor_reasons(database)[0]
    assert reason["reply"] == "state_machine" and reason["reply_failure"] == "invalid_reply"


def test_tutor_falls_back_at_once_when_the_llm_is_down(tutor_service) -> None:
    client, database, set_replies = tutor_service
    task = generate_task(client, mode="socratic", teacher="teacher-down")
    assert approve(client, task["task_id"]).status_code == 200
    script = set_replies(RuntimeError("Could not call Ollama"))

    turn = tutor_turn(client, task["task_id"], "10")

    assert turn.status_code == 200
    assert len(script.prompts) == 1
    assert turn.json()["hint"] == "Check the arithmetic."
    assert tutor_reasons(database)[0]["reply_failure"] == "llm_error: RuntimeError"


def test_tutor_ends_on_the_final_answer_or_the_turn_limit(tutor_service) -> None:
    client, database, set_replies = tutor_service
    task = generate_task(client, mode="socratic", teacher="teacher-end")
    assert approve(client, task["task_id"]).status_code == 200

    # The final answer after a reply ends the dialogue without another LLM call.
    script = set_replies(reply_json("Hãy kiểm tra lại phép tính."))
    assert tutor_turn(client, task["task_id"], "40").json()["status"] == "hint"
    done = tutor_turn(client, task["task_id"], "42")
    assert done.json()["status"] == "correct" and done.json()["complete"] is True
    assert len(script.prompts) == 1
    assert tutor_turn(client, task["task_id"], "42").status_code == 409

    # Four wrong messages: three replies, then the limit. The LLM still judges the fourth (a right step would not
    # have been a miss), but its reply is not shown.
    script = set_replies(*(reply_json(f"Câu hỏi gợi mở {n}?") for n in range(4)))
    statuses = [tutor_turn(client, task["task_id"], "1", session="s-limit").json()["status"] for _ in range(4)]
    assert statuses == ["hint", "hint", "hint", "limit_reached"]
    assert len(script.prompts) == 4
    assert tutor_turn(client, task["task_id"], "1", session="s-limit").status_code == 409


def test_tutor_moves_on_after_a_right_step_without_counting_a_miss(tutor_service) -> None:
    """Found on the demo Moodle: a learner solving step by step had every right step labelled a hint (each message
    is graded against the final key) and the dialogue ended at the turn limit before the answer."""
    client, database, set_replies = tutor_service
    task = generate_task(client, mode="socratic", teacher="teacher-steps")
    assert approve(client, task["task_id"]).status_code == 200
    set_replies(*(reply_json(f"Đúng rồi. Bước tiếp theo {n} là gì?", step_correct=True) for n in range(5)),
                *(reply_json("Kiểm tra lại phép tính.") for _ in range(4)))
    turns = [tutor_turn(client, task["task_id"], f"bước {n}", session="s-steps").json() for n in range(5)]
    assert [turn["status"] for turn in turns] == ["next_step"] * 5
    assert turns[0]["message"] == "Đúng rồi. Bước tiếp theo 0 là gì?" and turns[-1]["complete"] is False
    # five right steps used none of the four misses: the limit comes after four wrong messages
    statuses = [tutor_turn(client, task["task_id"], "1", session="s-steps").json()["status"] for _ in range(4)]
    assert statuses == ["hint", "hint", "hint", "limit_reached"]
    assert [reason["step_correct"] for reason in tutor_reasons(database)] == [True] * 5 + [False] * 4

    # the final answer still ends the dialogue after right steps
    set_replies(reply_json("Đúng. Còn bước cuối?", step_correct=True))
    assert tutor_turn(client, task["task_id"], "chia cho 2", session="s-final").json()["status"] == "next_step"
    assert tutor_turn(client, task["task_id"], "42", session="s-final").json()["status"] == "correct"

    # a dialogue that only ever moves on stops at the message cap
    set_replies(*(reply_json("Đúng. Tiếp?", step_correct=True) for _ in range(engine_module.TUTOR_MAX_MESSAGES)))
    statuses = [tutor_turn(client, task["task_id"], "bước", session="s-cap").json()["status"]
                for _ in range(engine_module.TUTOR_MAX_MESSAGES)]
    assert statuses == ["next_step"] * (engine_module.TUTOR_MAX_MESSAGES - 1) + ["limit_reached"]
    assert tutor_turn(client, task["task_id"], "bước", session="s-cap").status_code == 409


def equation_task(client, teacher: str) -> str:
    """An approved Socratic task on 2(x + 3) = 4x - 2 (x = 4), whose steps the service checks by substitution."""
    task = generate_task(client, mode="socratic", teacher=teacher)
    edited = client.post(f"/tasks/{task['task_id']}/review", headers=headers(), json={
        "action": "edit", "edit": {"prompt": "Giải phương trình $2(x + 3) = 4x - 2$.", "answer_key": "4"},
    })
    assert edited.status_code == 200
    assert approve(client, task["task_id"]).status_code == 200
    return task["task_id"]


def test_tutor_takes_a_skipped_step_as_right_by_the_check_by_substitution(tutor_service) -> None:
    """Found 12/12/2026: the LLM called right steps that skip the step it asked about wrong ("4x - 3 = 4" for
    5x/2 - (3 - 3x/2) = 4, 5 times out of 5). Putting the key into the learner's equation decides instead."""
    client, database, set_replies = tutor_service
    task_id = equation_task(client, "teacher-skip")

    # "2x = 8" skips expanding and moving the terms: right. The model contradicts the check once, then agrees.
    script = set_replies(reply_json("Bạn cần bỏ ngoặc trước.", step_correct=False),
                         reply_json("Đúng. Giờ bạn tìm x thế nào?", step_correct=True))
    skipped = tutor_turn(client, task_id, "2x = 8", session="s-skip").json()
    assert skipped["status"] == "next_step" and skipped["message"] == "Đúng. Giờ bạn tìm x thế nào?"
    assert len(script.prompts) == 2
    assert '"checked_step": "correct"' in script.prompts[0]
    assert "not against the question the tutor asked last" in script.prompts[0]

    # A wrong step the model keeps calling right is a miss, answered by the scripted hint. The prompt says where the
    # message goes wrong: its first false equation, after the true ones.
    script = set_replies(*(reply_json("Đúng rồi!", step_correct=True) for _ in range(3)))
    wrong = tutor_turn(client, task_id, "2x + 6 = 4x - 2 nên 2x = 4", session="s-skip")
    assert wrong.json()["status"] == "hint" and wrong.json()["hint"] == "Check the arithmetic."
    assert '"checked_step": "incorrect"' in script.prompts[0] and "Đúng rồi" not in wrong.text
    assert '"wrong_equation": "2x = 4", "right_equations": ["2x + 6 = 4x - 2"]' in script.prompts[0]

    # With the LLM down, a right step still moves on; the working and the answer in one message end the dialogue.
    set_replies(RuntimeError("Could not call the LLM"))
    down = tutor_turn(client, task_id, "8 = 2x", session="s-down").json()
    assert down["status"] == "next_step" and down["message"] == engine_module.TUTOR_STEP_RIGHT_MESSAGE
    script = set_replies()
    assert tutor_turn(client, task_id, "2x = 8 nên x = 4", session="s-down").json()["status"] == "correct"
    assert script.prompts == []

    # A message without an equation is judged by the LLM, as before.
    script = set_replies(reply_json("Bạn thử bỏ ngoặc ở vế trái xem.", step_correct=False))
    stuck = tutor_turn(client, task_id, "em không biết bắt đầu", session="s-stuck").json()
    assert stuck["status"] == "hint" and stuck["message"] == "Bạn thử bỏ ngoặc ở vế trái xem."
    assert '"checked_step":' not in script.prompts[0]

    reasons = tutor_reasons(database)
    assert [reason["step_check"] for reason in reasons] == [True, False, True, None, None]
    assert [reason["reply"] for reason in reasons] == ["llm", "state_machine", "step_check", "state_machine", "llm"]
    assert reasons[1]["reply_failure"] == "step_check_mismatch"
    assert [reason["step_wrong_equation"] for reason in reasons] == [None, "2x = 4", None, None, None]
