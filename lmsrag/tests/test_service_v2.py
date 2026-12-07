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
                           popularity={"t0": 50, "t1": 40, "t2": 30, "t3": 20}, data_seed=2026, files={},
                           built_at="test")


class LevelScorer:
    """Stands in for the LightGBM model: closer difficulty level scores higher (feature 2 = level_gap)."""

    def predict(self, features: np.ndarray) -> np.ndarray:
        return -np.asarray(features)[:, 2]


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


def v2_pipeline(state_store=None, retrieval: str = "adaptive_old") -> M.V2Pipeline:
    state_store = state_store if state_store is not None else NoStates()
    content = M.V2Content(*corpus_records())
    serving = params()
    if retrieval == "adaptive_ltr":
        retriever = M.LtrRetriever(content, serving.popularity, LevelScorer(), serving.data_seed)
    else:
        retriever = adaptive_old_retriever(content)
    return M.V2Pipeline(state_store=state_store, content=content, params=serving, retriever=retriever,
                        generator=FakeGenerator())


@pytest.fixture(scope="module")
def pipeline() -> M.V2Pipeline:
    return v2_pipeline()


@pytest.fixture(scope="module")
def ltr_pipeline() -> M.V2Pipeline:
    return v2_pipeline(retrieval="adaptive_ltr")


# ---------------------------------------------------------------- formulas
def test_p_hat_band_fit_and_ltr_query_mastery() -> None:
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
    for e in (0.1, 0.5, 0.9):
        m = M.ltr_query_mastery(e)
        logit = lambda p: math.log(p / (1 - p))  # noqa: E731
        assert 1 / (1 + math.exp(-(logit(m) + logit(e)))) == pytest.approx(0.7)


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


def test_ltr_retriever_orders_templates_first_and_drops_excluded_documents(ltr_pipeline) -> None:
    retriever = ltr_pipeline.retriever
    hits = retriever.retrieve("Unit-Rate", 0.5, 2, k=6)
    chunks = [chunk for chunk, _ in hits]
    templates = [chunk.split(":")[1] for chunk in chunks]
    assert len(set(templates[:4])) == 4  # one chunk per template before any second one
    assert all(chunk.endswith("#0") for chunk in chunks)  # worked examples only
    excluded = retriever.retrieve("Unit-Rate", 0.5, 2, exclude_doc_ids={chunks[0].split("#")[0]}, k=6)
    assert chunks[0] not in [chunk for chunk, _ in excluded]
    assert retriever.retrieve("No-Such-Skill", 0.5, 2) == []
    assert "mastery 0.5 on Unit Rate" in retriever.query("Unit-Rate", 0.5, 2)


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
@pytest.fixture
def v2_service():
    database = memory_database()
    pipeline = v2_pipeline(DatabaseStateStore(database))
    engine = ServiceEngine(database, pipeline, LEARNER_SALT)
    app = create_app(service_engine=engine, service_token=SERVICE_TOKEN)
    with TestClient(app) as client:
        yield client, pipeline, database
    database.close()


def auth() -> dict[str, str]:
    return {"Authorization": f"Bearer {SERVICE_TOKEN}"}


def test_service_flow_on_v2(v2_service) -> None:
    client, pipeline, database = v2_service
    assert client.get("/health").json() == {"status": "ok", "models": "v2"}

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
    assert reason["p_hat"] == pytest.approx(M.calibrated_p_hat(0.6, 0, 1 - 0.46, COEF), abs=1e-9)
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


# ---------------------------------------------------------------- build and guard
def test_build_writes_the_serving_file_and_the_service_refuses_changed_inputs(tmp_path, monkeypatch) -> None:
    pd = pytest.importorskip("pandas")
    pytest.importorskip("pyarrow")
    pytest.importorskip("yaml")
    lgb = pytest.importorskip("lightgbm")
    v2, tables = tmp_path / "v2", tmp_path / "tables"
    (v2 / "models").mkdir(parents=True)
    tables.mkdir()
    chunks, bank = corpus_records()
    (v2 / "corpus_chunks.jsonl").write_text("\n".join(json.dumps(c) for c in chunks), encoding="utf-8")
    (v2 / "exercise_bank_v2.jsonl").write_text("\n".join(json.dumps(b) for b in bank), encoding="utf-8")
    rng = np.random.default_rng(0)
    X, y = rng.random((60, 7)), rng.integers(0, 3, 60)
    ranker = lgb.LGBMRanker(n_estimators=5, min_child_samples=2, verbose=-1).fit(X, y, group=[10] * 6)
    ranker.booster_.save_model(str(v2 / "models" / "b3_ltr.txt"))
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
    assert frozen["template_popularity"] == {"t0": 2, "t1": 1, "t2": 1}  # history rows only
    assert frozen["mastery"]["alpha"] == 0.1 and frozen["zpd"] == {
        "lo": 0.5, "hi": 0.8, "target": 0.7, "p_hat_model": "ema_skill+item"}
    assert frozen["retrieval"]["default"] == "adaptive_old" and frozen["retrieval"]["cf"] == "none"
    assert set(frozen["files"]) == {"corpus", "bank", "ltr_model", "bge_vectors"}
    with np.load(v2 / "models" / M.VECTORS_FILE) as data:
        assert list(data["chunk_ids"]) == sorted(c["chunk_id"] for c in chunks if c["content_type"] == "worked_example")

    loaded = M.V2Pipeline.from_artifacts(state_store=None, directory=v2, generator=FakeGenerator(),
                                         models=(WordEncoder(), OverlapReranker()))
    assert isinstance(loaded.retriever, M.AdaptiveOldRetriever)
    assert loaded.retriever.retrieve("Unit-Rate", 0.5, 2)
    ltr = M.V2Pipeline.from_artifacts(state_store=None, directory=v2, generator=FakeGenerator(),
                                      retrieval="adaptive_ltr")
    assert isinstance(ltr.retriever.scorer, lgb.Booster)
    assert ltr.retriever.retrieve("Unit-Rate", 0.5, 2)  # the real booster scores the features
    with pytest.raises(ValueError, match="SERVICE_RETRIEVAL"):
        M.V2Pipeline.from_artifacts(state_store=None, directory=v2, retrieval="bm25")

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
C3_RUN = REAL / "llm_runs" / "retrieval_adaptive_ltr.csv"
REQUESTS = config.REPO / "lmsrag" / "data" / "llm_eval" / "requests_v1.jsonl"


@pytest.mark.skipif(not ((REAL / "models" / M.SERVING_FILE).is_file() and C3_RUN.is_file() and REQUESTS.is_file()),
                    reason="needs corpus v2, the P2-06 model, service_v2.json and the C3 retrieval run")
def test_real_artifacts_reproduce_the_c3_retrieval_run() -> None:
    pd = pytest.importorskip("pandas")
    pytest.importorskip("lightgbm")
    loaded = M.V2Pipeline.from_artifacts(state_store=None, generator=FakeGenerator(), retrieval="adaptive_ltr")
    run = pd.read_csv(C3_RUN, dtype={"query_id": str, "chunk_id": str})
    requests = [json.loads(line) for line in REQUESTS.read_text(encoding="utf-8").splitlines() if line.strip()]
    for request in requests[:: max(1, len(requests) // 40)]:
        want = run[run["query_id"] == request["request_id"]].sort_values("rank")["chunk_id"].tolist()
        got = loaded.retriever.retrieve(request["skill_tag"], float(request["mastery"]), int(request["target_level"]),
                                        k=len(want))
        assert [chunk for chunk, _ in got] == want, request["request_id"]


GOLD_RUN = REAL / "pool_runs" / "adaptive_old.csv"
GOLD_QUERIES = config.REPO / "lmsrag" / "data" / "gold" / "queries_v1.csv"


@pytest.mark.skipif(not ((REAL / "models" / M.VECTORS_FILE).is_file() and GOLD_RUN.is_file()),
                    reason="needs corpus v2, the BGE vectors of service_v2 and the gold run of adaptive_old")
def test_real_artifacts_reproduce_the_gold_adaptive_old_run() -> None:
    """The served retriever is the system scored on gold-v1 (its top 10 for a sample of gold queries)."""
    pd = pytest.importorskip("pandas")
    pytest.importorskip("sentence_transformers")
    loaded = M.V2Pipeline.from_artifacts(state_store=None, generator=FakeGenerator(), retrieval="adaptive_old")
    run = pd.read_csv(GOLD_RUN, dtype={"query_id": str, "chunk_id": str})
    queries = pd.read_csv(GOLD_QUERIES, dtype={"query_id": str})
    for q in queries.iloc[::9].itertuples():
        want = run[run["query_id"] == q.query_id].sort_values("rank")["chunk_id"].tolist()
        got = loaded.retriever.retrieve(q.skill_tag, float(q.mastery), int(q.target_level), k=len(want))
        assert [chunk for chunk, _ in got] == want, q.query_id
