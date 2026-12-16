"""Unit tests for the upgraded step-aware adaptive retrieval and standard topic catalog."""
from __future__ import annotations

import numpy as np
import pytest

from lmsrag.corpus.plan_b_pool import STANDARD, STANDARD_SKILLS, eligible_items
from lmsrag.retrieval.step_aware import (
    build_support_query,
    clean_example_text,
    context,
    extract_concepts,
    safe_questions,
)
from lmsrag.service import models_v2 as M
from lmsrag.tests.test_service_v2 import OverlapReranker, WordEncoder, corpus_records, v2_pipeline, v2_service  # noqa: F401


def test_scaffolding_target_simplifies_for_weak_and_matches_for_strong():
    # Weak learner stuck on a hard problem gets a simpler scaffolded example.
    weak = M.scaffolding_target(mastery=0.25, item_difficulty=0.75)
    assert 0.45 < weak < 0.60
    # Strong learner on a hard or easy problem never gets pushed harder than the task.
    assert M.scaffolding_target(mastery=0.90, item_difficulty=0.75) == pytest.approx(0.75)
    assert M.scaffolding_target(mastery=0.90, item_difficulty=0.25) == pytest.approx(0.25)


def test_tutor_adaptive_scores_keep_relevance_first_and_adapt_difficulty():
    # Irrelevant chunk (low sim & low CE) must never beat an on-topic analogy via difficulty match.
    sim = np.array([0.80, 0.80, 0.52])
    ce = np.array([2.0, 2.0, -3.0])
    diff = np.array([0.85, 0.45, 0.45])
    scores = M.tutor_adaptive_scores(sim, ce, diff, mastery=0.25, item_difficulty=0.75)
    assert scores[1] > scores[0] > scores[2]  # on-topic scaffold > on-topic hard > off-topic


def test_extract_concepts_and_support_query_cover_vietnamese_math_terms():
    concepts = extract_concepts("Em tính tổ hợp chọn nhóm và xác suất không hoàn lại")
    joined = " ".join(concepts)
    assert "combination" in joined and "probability" in joined and "dependent" in joined
    query = build_support_query("Counting-Methods", "Em đổi thứ tự sắp xếp chữ cái")
    assert "permutation" in query and "arrange" in query
    assert build_support_query("Mean", "", None, step_index=2) == "step 2"


def test_clean_example_text_strips_khan_display_macros_only():
    raw = r"$\blue{6} \div \red{\dfrac{1}{7}} = \large{42}$ \hphantom{abc} \qquad"
    cleaned = clean_example_text(raw)
    assert r"\blue" not in cleaned and r"\red" not in cleaned and r"\large" not in cleaned and r"\hphantom" not in cleaned
    assert r"6 \div \dfrac{1}{7} = 42" in cleaned


def test_family_diversification_and_visual_noise_filter():
    chunks, bank = corpus_records()
    # Add visual-noise chunk and duplicate slug chunks.
    noisy = {**chunks[0], "chunk_id": "khan:t1:99#0", "doc_id": "khan:t1:99", "khan_slug": "t1",
             "text": " ".join([r"\LARGE{3}"] * 6) + " apples rate hour price"}
    chunks.append(noisy)
    content = M.V2Content(chunks, bank)
    vectors = WordEncoder.encode(content.worked["text"].tolist())
    retriever = M.AdaptiveOldRetriever(content, vectors, WordEncoder(), OverlapReranker())
    hits = retriever.retrieve(
        "Unit-Rate", 0.35, 2,
        exclude_doc_ids={"khan:t0:0", "khan:t0:1", "khan:t0:2"},
        k=3, problem="apples rate hour price", adaptive=True, item_difficulty=0.60,
    )
    hit_ids = [cid for cid, _ in hits]
    assert "khan:t1:99#0" not in hit_ids
    slugs = [content.meta_by_chunk[cid]["khan_slug"] for cid in hit_ids]
    assert len(slugs) == len(set(slugs)) == 3  # one per distinct family (t1, t2, t3)


def test_relevance_gate_abstains_when_candidates_below_min_sim():
    pipe = v2_pipeline()
    hits = pipe.retriever.retrieve(
        "Unit-Rate", 0.4, 2,
        exclude_doc_ids={"khan:t0:0", "khan:t0:1", "khan:t0:2"},
        k=3, problem="apples rate", adaptive=True, item_difficulty=0.5, min_sim=0.9999,
    )
    assert hits == []


def test_context_logs_scaffolding_trace_and_cleans_examples():
    pipe = v2_pipeline()
    item = pipe.content.bank[0]
    docs, trace = context(
        pipe, item, mastery=0.30, step=1, adaptive=True,
        student_message="Em tính đơn giá mỗi người theo bài toán lời văn",
    )
    assert trace["concepts"] and "word problem" in trace["support_query"]
    assert trace["target_difficulty"] <= float(item["difficulty"])
    assert len(trace["families"]) == len(set(trace["families"])) == 3
    assert any(d["doc_id"].startswith("example/") for d in docs)


def test_standard_catalog_and_fallback_questions():
    assert STANDARD.is_file()
    items = eligible_items(STANDARD)
    skills = {sk for sk, _ in items}
    assert skills == set(STANDARD_SKILLS)
    assert len(items) >= 800
    for skill in STANDARD_SKILLS:
        qs = safe_questions(skill)
        assert len(qs) >= 3 and all(isinstance(q, str) and q.strip() for q in qs)


def test_tutor_endpoint_returns_reference_examples_on_hint_only(v2_service):
    import json
    from lmsrag.tests.test_service_v2 import auth

    client, _, _ = v2_service
    engine = client.app.state.service_engine
    opened = client.post("/topics/open", headers=auth(),
                         json={"teacher_id": "t", "course_id": "c", "skill_tag": "Unit-Rate"}).json()["tasks"]
    task = opened[0]
    engine.reply_fn = lambda _: json.dumps({
        "step_correct": False, "contains_final_answer": False,
        "tutor_message": "Trong ví dụ 1, người giải làm bước nào trước, còn em làm thế nào?",
    })
    hint_turn = client.post("/tutor", headers=auth(), json={
        "user_id": "u-ex", "task_id": task["task_id"], "session_id": "s-ex", "message": "Em chưa hiểu",
    }).json()
    assert hint_turn["status"] == "hint"
    assert len(hint_turn["examples"]) == 3
    assert hint_turn["examples"][0]["name"] == "ví dụ 1"
    assert hint_turn["examples"][0]["text"]

    engine.reply_fn = lambda _: json.dumps({
        "step_correct": True, "contains_final_answer": False,
        "tutor_message": "Đúng rồi, em làm gì tiếp theo?",
    })
    ok_turn = client.post("/tutor", headers=auth(), json={
        "user_id": "u-ex", "task_id": task["task_id"], "session_id": "s-ex", "message": "Em đã chia xong",
    }).json()
    assert ok_turn["status"] == "next_step" and ok_turn["examples"] == []


def test_misconceptions_cover_all_nine_standard_skills():
    from lmsrag.corpus.plan_b_pool import STANDARD_SKILLS
    from lmsrag.retrieval import step_aware

    step_aware.rules.cache_clear()
    skills = {row["skill_tag"] for row in step_aware.rules()}
    assert set(STANDARD_SKILLS).issubset(skills)


def test_rank_tasks_diversifies_skills_and_templates_in_zpd():
    from lmsrag.service.engine import ServiceEngine
    from lmsrag.service.models_v2 import zpd_band

    in_band = zpd_band(0.70, 0.50, 0.80)
    hard_band = zpd_band(0.30, 0.50, 0.80)
    scored = [
        {"task_id": "a1", "skill_tag": "Mean", "khan_slug": "mean_a", "zpd_band": in_band, "delta": 0.1},
        {"task_id": "a2", "skill_tag": "Mean", "khan_slug": "mean_a", "zpd_band": in_band, "delta": 0.1},
        {"task_id": "a3", "skill_tag": "Mean", "khan_slug": "mean_b", "zpd_band": in_band, "delta": 0.1},
        {"task_id": "b1", "skill_tag": "Percent-Of", "khan_slug": "pct_a", "zpd_band": in_band, "delta": 0.1},
        {"task_id": "c1", "skill_tag": "Proportion", "khan_slug": "prop_a", "zpd_band": in_band, "delta": 0.1},
        {"task_id": "d1", "skill_tag": "Mean", "khan_slug": "mean_c", "zpd_band": hard_band, "delta": 0.4},
    ]
    top4 = ServiceEngine._diversify_ranked(scored, 4)
    assert [row["task_id"] for row in top4] == ["a1", "b1", "c1", "a3"]
    assert ServiceEngine._diversify_ranked(scored, 1) == [scored[0]]
