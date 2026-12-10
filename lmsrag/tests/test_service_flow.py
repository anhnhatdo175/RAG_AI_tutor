"""The class flow of the service (lmsrag.service.flow): d*, the curve gate, the gap groups and the item update."""
from __future__ import annotations

import json
import math

import numpy as np
import pytest

from lmsrag.service import flow
from lmsrag.service.models_v2 import calibrated_p_hat
from lmsrag.sim.classes import plan_groups as sim_plan_groups

COEF = (0.9917, 0.6779, 0.3301, -0.1365, -4.4278)  # final-config p_hat coefficients
MEDIANS = (0.13, 0.35, 0.63, 0.73, 0.88)


def test_d_star_is_where_p_hat_meets_the_target() -> None:
    for mastery, attempts in [(0.7, 10), (0.8, 10), (0.6, 25), (0.9, 40)]:
        d = flow.d_star(mastery, attempts, COEF, 0.7)
        assert flow.D_CLIP[0] < d < flow.D_CLIP[1]
        assert calibrated_p_hat(mastery, attempts, 1 - d, COEF) == pytest.approx(0.7, abs=1e-9)
    # stronger learners get harder tasks; a cold learner cannot reach 0.7 even on the easiest task (se term)
    assert flow.d_star(0.8, 10, COEF) > flow.d_star(0.7, 10, COEF)
    assert flow.d_star(0.6, 0, COEF) == flow.D_CLIP[0]


def test_item_step_is_elo_in_the_units_of_p_hat() -> None:
    p_hat = 0.6
    after = flow.item_step(0.4, 0, 1.0, p_hat, COEF[2])
    assert after < 0.4  # a right answer makes the task look easier
    # the task's own term of the p_hat logit, c_e * logit(e), moved by K (y - p_hat) with K = k0 = 1.0
    moved = COEF[2] * (math.log((1 - after) / after) - math.log(0.6 / 0.4))
    assert moved == pytest.approx(1.0 * (1.0 - p_hat))
    # K = max(k_min, k0 / (1 + n)): 0.5 after one answer, k_min 0.3 from the third on
    for answers, k in [(1, 0.5), (2, 1 / 3), (3, 0.3), (10, 0.3)]:
        after = flow.item_step(0.4, answers, 0.0, p_hat, COEF[2])
        moved = COEF[2] * (math.log((1 - after) / after) - math.log(0.6 / 0.4))
        assert moved == pytest.approx(k * (0.0 - p_hat))
    assert flow.item_step(0.97, 0, 0.0, 0.99, COEF[2]) == flow.D_CLIP[1]


def test_plan_groups_is_the_simulations_gap_rule() -> None:
    rng = np.random.default_rng(7)
    for size in (6, 10, 40):
        for _ in range(20):
            d = rng.uniform(0.05, 0.9, size)
            available = rng.integers(0, 9, size)
            rows = [{"id": f"u{i:02d}", "d_star": float(d[i]), "available": int(available[i])} for i in range(size)]
            groups = flow.plan_groups(rows, class_size=size)
            # same groups as sim.classes.plan_groups (theta_hat orders learners as d* does; ties by id)
            expected = sim_plan_groups(d, np.arange(size), 3, "gap", available, flow.NEED)
            assert [[row["id"] for row in group] for group in groups] == \
                [[f"u{i:02d}" for i in chunk] for chunk in expected]


def test_plan_requests_gate_merge_and_no_curve() -> None:
    curve = flow.GeneratorCurve.from_levels("test", (1.7, 1.7, 2.0, 2.4, 2.6), MEDIANS)
    assert curve.expected[0] == pytest.approx(0.13 + 0.7 * 0.22)
    groups = [
        [{"id": "a", "d_star": 0.02, "available": 0}],                     # below every level: the bank serves it
        [{"id": "b", "d_star": 0.28, "available": 0}],                     # level 1 or 2 reaches it
        [{"id": "c", "d_star": 0.29, "available": 1}],                     # the same level: merged with b
        [{"id": "d", "d_star": 0.47, "available": 2}, {"id": "e", "d_star": 0.49, "available": 2}],
    ]
    planned = flow.plan_requests(groups, curve, tasks_per_group=5)
    assert [entry["action"] for entry in planned] == ["bank", "generate", "generate"]
    assert planned[0]["reason"] == "out_of_reach" and planned[0]["count"] == 0
    assert planned[1]["learners"] == 2 and planned[1]["level"] == 1 and planned[1]["count"] == 5
    assert planned[1]["requested_difficulty"] == pytest.approx(0.13)
    assert planned[1]["expected_difficulty"] == pytest.approx(curve.expected[0], abs=1e-4)
    assert planned[2]["level"] == 4 and planned[2]["d_star"] == pytest.approx(0.48)
    assert all(abs(entry["expected_difficulty"] - entry["d_star"]) <= flow.CURVE_TOLERANCE
               for entry in planned if entry["action"] == "generate")
    unmeasured = flow.plan_requests(groups, None)  # one decision for everyone: one entry
    assert [(entry["reason"], entry["learners"], entry["count"]) for entry in unmeasured] == [("no_curve", 5, 0)]
    # no gradable bank exercise: a group out of reach still gets tasks, at the nearest level
    no_bank = flow.plan_requests(groups, curve, tasks_per_group=5, bank_tasks=0)
    assert [(entry["action"], entry["reason"], entry["level"], entry["learners"]) for entry in no_bank] == \
        [("generate", "in_reach", 1, 3), ("generate", "in_reach", 4, 2)]  # a joins level 1, which reaches b and c
    alone = flow.plan_requests(groups[:1], curve, tasks_per_group=5, bank_tasks=0)
    assert [(entry["action"], entry["reason"], entry["level"]) for entry in alone] == [("generate", "no_bank", 1)]


def test_rounds_ask_only_for_levels_the_skill_can_be_seeded_at() -> None:
    """The generator rewrites a reference exercise near the requested difficulty, so a level without one is never
    asked for (Area-Rectangle: exercises at levels 1-2 only; a round asked for level 5 and every task failed)."""
    curve = flow.GeneratorCurve.from_levels("test", (1.7, 1.7, 2.0, 2.4, 2.6), MEDIANS)
    assert flow.seed_template("khan:area_of_squares_and_rectangles:1:38#q") == "khan:area_of_squares_and_rectangles:1"
    assert flow.seed_template("khan:t1:0#q") == "khan:t1" and flow.seed_template("gsm8k:test:7#q") == "gsm8k:test:7"
    items = [(0.05, "khan:a:0:1#q"), (0.06, "khan:a:0:2#q"), (0.20, "khan:b:1:3#q"), (0.30, "gsm8k:train:1#q")]
    # level 1 (0.13): two exercises of template a:0 and one of b:1 are two templates; level 2 (0.35): one
    assert flow.seed_counts(MEDIANS, items, window=0.10) == (2, 1, 0, 0, 0)
    assert flow.seed_counts(MEDIANS, [], window=0.10) == (0, 0, 0, 0, 0)
    assert curve.point(0.48) == 3 and curve.point(0.48, levels=(1, 2)) is None
    assert curve.point(0.48, math.inf, levels=(1, 2)) == 0  # levels 1 and 2 tie: the lower one
    group = [[{"id": "d", "d_star": 0.47, "available": 0}, {"id": "e", "d_star": 0.49, "available": 0}]]
    seeded = flow.plan_requests(group, curve, tasks_per_group=5, bank_tasks=0, seeds=(2, 1, 0, 0, 0))
    # level 1 has two references: two tasks, not five near-copies of them
    assert [(entry["action"], entry["reason"], entry["level"], entry["count"]) for entry in seeded] == \
        [("generate", "no_bank", 1, 2)]
    banked = flow.plan_requests(group, curve, tasks_per_group=5, bank_tasks=3, seeds=(2, 1, 0, 0, 0))
    assert [(entry["action"], entry["reason"]) for entry in banked] == [("bank", "out_of_reach")]
    nothing = flow.plan_requests(group, curve, tasks_per_group=5, bank_tasks=0, seeds=(0, 0, 0, 0, 0))
    assert [(entry["action"], entry["reason"], entry["count"], entry["learners"]) for entry in nothing] == \
        [("none", "no_source", 0, 2)]


def test_level_scale_and_model_keys() -> None:
    bank = [{"item_id": f"i{level}{n}", "difficulty_level": level, "difficulty": 0.1 * level + 0.01 * n}
            for level in flow.LEVELS for n in range(3)]
    bank += [{**bank[0]}]  # one exercise under a second skill counts once
    assert flow.level_medians(bank) == pytest.approx([0.11, 0.21, 0.31, 0.41, 0.51])
    assert flow.level_to_difficulty(2.5, MEDIANS) == pytest.approx(0.49)
    assert flow.level_to_difficulty(0.5, MEDIANS) == MEDIANS[0]
    assert flow.model_key("qwen/qwen3-32b") == flow.model_key("qwen3:32b") == "qwen3-32b"
    with pytest.raises(ValueError):
        flow.level_medians([row for row in bank if row["difficulty_level"] != 4])


def test_repository_curves_cover_the_service_generators() -> None:
    raw = json.loads(flow.CURVES_PATH.read_text(encoding="utf-8"))
    assert set(raw["curves"]) >= {"qwen3-32b", "qwen3-8b"}
    for key in ("qwen/qwen3-32b", "qwen3:8b"):
        curve = flow.curve_for(key, MEDIANS)
        assert curve is not None and all(1.0 <= level <= 5.0 for level in curve.rated_level)
    assert flow.curve_for("some/other-model", MEDIANS) is None
    # H7 v2: qwen3-32b writes about level 2 whatever is asked, so the top levels are out of reach
    curve = flow.curve_for("qwen/qwen3-32b", MEDIANS)
    assert max(curve.expected) < MEDIANS[3] - flow.CURVE_TOLERANCE
