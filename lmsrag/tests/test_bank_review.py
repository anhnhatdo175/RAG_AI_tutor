"""Bank review: the (skill, template, problem type) and (skill, exercise) pairs left out of a skill's bank."""
from __future__ import annotations

import pandas as pd
import pytest

from lmsrag.corpus.bank_review import COLUMNS, REVIEW_PATH, BankReview
from lmsrag.llm_eval.contexts import Corpus, zpd_select
from lmsrag.service import models_v2 as M


def row(skill, decision, *, slug="", kind="", chunk="", source="khan") -> dict:
    return {"skill_tag": skill, "source": source, "khan_slug": slug, "problem_type": kind, "chunk_id": chunk,
            "decision": decision, "fits_skill": "", "reason": "", "flag": "", "reviewer": "", "reviewed_on": ""}


REVIEW = BankReview.from_rows([
    row("Slope-From-Equation", "drop", slug="slope_intercept_form", kind="from-points"),
    row("Slope-From-Equation", "keep", slug="standard_form", kind="0"),
    row("Percent-Discount", "drop", chunk="gsm8k:test:308#q", source="gsm8k"),
])


def bank() -> pd.DataFrame:
    rows = [
        ("khan:slope_intercept_form:1:37#q", "khan", "slope_intercept_form", "from-points",
         ["Slope-From-Equation", "Line-From-Points"], 0.70),
        ("khan:slope_intercept_form:1:38#q", "khan", "slope_intercept_form", "from-points",
         ["Slope-From-Equation", "Line-From-Points"], 0.72),
        ("khan:standard_form:0:37#q", "khan", "standard_form", "0", ["Slope-From-Equation"], 0.40),
        ("gsm8k:test:308#q", "gsm8k", None, None, ["Percent-Discount"], 0.30),
        ("gsm8k:test:24#q", "gsm8k", None, None, ["Percent-Discount"], 0.50),
    ]
    return pd.DataFrame([
        {"chunk_id": chunk, "doc_id": chunk[:-2], "source": source, "khan_slug": slug, "problem_type": kind,
         "skill_tag": tags[0], "skill_tags": tags, "difficulty": difficulty, "difficulty_level": 3,
         "p_correct_hist": None, "text": chunk, "answer": "1", "answer_type": "number"}
        for chunk, source, slug, kind, tags, difficulty in rows
    ])


def test_a_template_drop_covers_every_exercise_of_the_type_for_that_skill_only():
    assert REVIEW.drops("Slope-From-Equation", "khan:slope_intercept_form:1:99#q", "slope_intercept_form",
                        "from-points")
    assert not REVIEW.drops("Line-From-Points", "khan:slope_intercept_form:1:99#q", "slope_intercept_form",
                            "from-points")
    assert not REVIEW.drops("Slope-From-Equation", "khan:standard_form:0:37#q", "standard_form", "0")  # keep
    assert REVIEW.drops("Percent-Discount", "gsm8k:test:308#q")
    assert not REVIEW.drops("Percent-Discount", "gsm8k:test:24#q", None, float("nan"))


def test_rows_must_name_one_key_and_a_known_decision_once():
    with pytest.raises(ValueError, match="decision"):
        BankReview.from_rows([row("S", "maybe", chunk="x#q")])
    with pytest.raises(ValueError, match="not both"):
        BankReview.from_rows([row("S", "drop", slug="t", kind="0", chunk="x#q")])
    with pytest.raises(ValueError, match="needs a chunk_id"):
        BankReview.from_rows([row("S", "drop", slug="t")])
    with pytest.raises(ValueError, match="twice"):
        BankReview.from_rows([row("S", "drop", chunk="x#q"), row("S", "keep", chunk="x#q")])


def test_the_eval_corpus_selects_only_reviewed_exercises_when_given_a_review():
    worked = pd.DataFrame(columns=["chunk_id", "skill_tags", "difficulty"])
    plain, reviewed = Corpus(worked, bank()), Corpus(worked, bank(), REVIEW)
    assert len(plain.bank_of("Slope-From-Equation")) == 3
    kept = reviewed.bank_of("Slope-From-Equation")
    assert kept["chunk_id"].tolist() == ["khan:standard_form:0:37#q"]
    assert reviewed.bank_of("Line-From-Points")["chunk_id"].str.startswith("khan:slope_intercept_form").all()
    assert reviewed.bank_of("Percent-Discount")["chunk_id"].tolist() == ["gsm8k:test:24#q"]
    # ZPD selection can only pick what is left: a strong learner no longer gets the off-skill hard exercise
    assert zpd_select(plain.bank_of("Slope-From-Equation"), 0.9)["item_id"].startswith("khan:slope_intercept_form")
    assert zpd_select(kept, 0.9)["item_id"] == "khan:standard_form:0:37#q"


def test_the_service_bank_drops_the_reviewed_skill_pairs_and_keeps_the_other_tags(tmp_path):
    records = bank().to_dict("records")
    chunks = [{**item, "chunk_id": item["doc_id"] + "#0", "content_type": "worked_example"} for item in records]
    content = M.V2Content(chunks, records, REVIEW)
    pairs = {(item["item_id"], item["skill_tag"]) for item in content.bank}
    assert ("khan:slope_intercept_form:1:37#q", "Slope-From-Equation") not in pairs
    assert ("khan:slope_intercept_form:1:37#q", "Line-From-Points") in pairs
    assert ("gsm8k:test:308#q", "Percent-Discount") not in pairs
    assert len(content.bank) == len(M.V2Content(chunks, records).bank) - 3


def test_the_repository_review_table_is_valid_and_drops_something():
    frame = pd.read_csv(REVIEW_PATH, dtype=str, keep_default_na=False)
    assert list(frame.columns) == list(COLUMNS)
    review = BankReview.load(REVIEW_PATH)
    assert review.template_drops or review.item_drops
    assert set(frame["reviewer"]) <= {"claude", "nguoi1"}


def test_c3_has_no_reference_task_and_generates_nothing_when_the_review_empties_the_skill():
    from lmsrag.llm_eval import run as R
    from lmsrag.llm_eval.contexts import NoBankExercise, build_context
    from lmsrag.llm_eval.scoring import record_metrics
    from lmsrag.tests.test_llm_eval_run import CFG, RUNS, SKILL, corpus, fake_chat, request

    full = corpus()
    every = BankReview.from_rows([row(SKILL, "drop", chunk=chunk, source="khan") for chunk in full.bank["chunk_id"]])
    emptied = Corpus(full.worked, full.bank, every)
    with pytest.raises(NoBankExercise, match="after the bank review"):
        build_context(request(), "C3", emptied, RUNS)
    calls = []
    chat = fake_chat()
    gen = R.generate_record(request(), "C3", 0, emptied, RUNS, CFG, lambda *a: calls.append(a) or chat(*a))
    assert calls == [] and gen["result"] is None and "no bank exercise" in gen["error"]
    assert gen["reference_item_id"] is None and gen["docs"] == []
    metrics = record_metrics(gen, None, None, None, CFG, None, 0.0)
    assert metrics["has_task"] is False and metrics["task_correct"] is False
    # C1 and C2 do not use the bank, so the review does not change them
    assert R.generate_record(request(), "C1", 0, emptied, RUNS, CFG, fake_chat())["result"] is not None
