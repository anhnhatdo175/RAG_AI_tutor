import math

import numpy as np
import pandas as pd
import pytest

from lmsrag.sim import classes as C
from lmsrag.sim.env import Observation, SimEnv
from lmsrag.sim.model import PUBLIC, build_world
from lmsrag.sim.policies import ProposedPolicy
from lmsrag.tests.test_sim import PARAMS, _targets

GRID = {"low": 0.05, "high": 0.95, "step": 0.05, "copies": 30}
GENERATORS = {"exact": {"kind": "exact"}, "observed": {"intercept": 1.459, "slope": 0.136, "resid_sd": 0.716}}
PROPOSED = {"scale": 0.5, "theta0": 1.0, "k0": 0.5, "k_min": 0.5, "target": 0.7, "repeat_penalty": 0.05}
CL = {"n_learners": 40, "class_size": 10, "class_skill": "majority_unmastered", "turns": 12, "session_turns": 4,
      "tasks_per_group": 3, "seeds": [0, 1], "fixed_level": 3, "zpd_band": [0.6, 0.8], "mastery_threshold": 0.95,
      "n_resamples": 100, "grid": GRID, "generators": GENERATORS,
      "policies": {"fixed": {"kind": "fixed"}, "bank": {"kind": "bank"},
                   "teacher": {"kind": "groups", "groups": 1, "source": "gen", "generator": "exact",
                               "difficulty": 0.5},
                   "group2_gen": {"kind": "groups", "groups": 2, "source": "gen", "generator": "exact"},
                   "teacher_hard": {"kind": "groups", "groups": 1, "source": "gen", "generator": "exact",
                                    "difficulty": 0.9},
                   "group2_gen": {"kind": "groups", "groups": 2, "source": "gen", "generator": "exact"},
                   "individual_gen": {"kind": "individual", "source": "gen", "generator": "exact"},
                   "individual_own": {"kind": "individual", "pool": "own", "source": "gen", "generator": "exact"},
                   "group2_bank": {"kind": "groups", "groups": 2, "source": "bank"},
                   "group2_obs": {"kind": "groups", "groups": 2, "source": "gen", "generator": "observed"}},
      "references": {"oracle_gen": {"kind": "oracle", "source": "gen", "generator": "exact"}},
      "compare": [["group2_gen", "fixed"], ["group2_obs", "group2_gen"], ["group2_gen", ["teacher", "teacher_hard"]]]}
CFG = {**PARAMS, "world_seed": 2026, "eta": [0.02, 0.08], "n_learners": 40, "learning_rules": ["flat", "zpd"],
       "closed_loop": {"proposed_params": PROPOSED}, "class_groups": CL}


def _bank(n_per_skill=20, skills=("S1", "S2", "S3")):
    """Levels 1..5 in turn, difficulty rising with the level (so the level medians rise); a third without history."""
    rng = np.random.default_rng(11)
    rows = []
    for k in skills:
        for j in range(n_per_skill):
            level, has_hist = 1 + j % 5, j % 3 != 0
            rows.append({"chunk_id": f"khan:{k}:{j:02d}#q", "skill_tag": k, "source": "khan" if has_hist else "gsm8k",
                         "difficulty": (level - 1) / 5 + rng.uniform(0.02, 0.18), "difficulty_level": level,
                         "difficulty_tier": 1, "difficulty_reliable": has_hist,
                         "answer_type": "radio" if j % 4 == 0 else "number",
                         "p_correct_hist": rng.uniform(0.3, 0.95) if has_hist else np.nan,
                         "khan_slug": k, "problem_type": "0"})
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def worlds():
    bank = _bank()
    w = build_world(bank, _targets(), PARAMS, seed=2026)
    return bank, w, C.augment_world(w, bank, GRID, GENERATORS, seed=2026)


def _bank_candidates(world):
    cat = world.catalog()
    return {k: g.sort_values("item_id").reset_index(drop=True)
            for k, g in cat[cat["source"] != "generated"].groupby("skill_tag")}


def test_level_scale_round_trips_and_needs_rising_medians():
    med = C.level_medians(_bank())
    assert np.all(np.diff(med) > 0)
    d = np.linspace(med[0], med[-1], 9)
    assert np.allclose(C.to_difficulty(C.to_level(d, med), med), d)
    with pytest.raises(ValueError):
        C.level_medians(_bank().assign(difficulty=lambda x: 1 - x["difficulty"]))


def test_augment_keeps_the_bank_rows_and_the_skills(worlds):
    _, w, aw = worlds
    n = len(w.items)
    kept = aw.items.iloc[:n][list(w.items.columns)].reset_index(drop=True)
    pd.testing.assert_frame_equal(kept, w.items, check_dtype=False)
    assert not aw.items["generated"].iloc[:n].any() and aw.items["generated"].iloc[n:].all()
    assert aw.skills.equals(w.skills)
    assert len(aw.items) - n == len(w.skills) * len(C.grid_points(GRID)) * GRID["copies"] * len(GENERATORS)
    assert aw.items["item_id"].is_unique
    assert set(aw.catalog().columns) <= set(PUBLIC)  # the policies see the requested difficulty only


def test_exact_keeps_the_request_and_observed_flattens_it(worlds):
    bank, w, aw = worlds
    g = aw.items[aw.items["generated"]]
    ex, ob = g[g["generator"] == "exact"], g[g["generator"] == "observed"]
    assert np.allclose(ex["true_difficulty"], ex["difficulty"])
    med = C.level_medians(bank)
    slope = np.polyfit(C.to_level(ob["difficulty"], med), C.to_level(ob["true_difficulty"], med), 1)[0]
    assert 0.0 < slope < 0.4                       # 0.136 before clipping to [1, 5]
    assert ob["true_difficulty"].between(med[0], med[-1]).all()
    # b follows the bank's own difficulty -> b map: monotone, inside the range of the bank's fitted b
    for _, rows in ex.groupby("skill_tag"):
        r = rows.sort_values("true_difficulty")
        assert np.all(np.diff(r["b"].to_numpy()) >= -1e-12)
    hist_b = w.items.loc[w.items["p_correct_hist"].notna(), "b"]
    assert g["b"].between(hist_b.min() - 1e-12, hist_b.max() + 1e-12).all()
    assert ex["g"].eq(0.02).all() and ex["s"].eq(0.05).all()


def test_observed_with_a_scale_reads_the_rating_on_bank_levels():
    """configs/sim.yaml since 11/12/2026: the mean rating is put on bank levels, the spread stays in bank levels."""
    med = C.level_medians(_bank())
    requested = np.repeat(C.grid_points(GRID), 4)
    z = np.zeros_like(requested)
    spec = {**GENERATORS["observed"], "scale": {"intercept": 1.182, "slope": 0.384}}
    level = C.to_level(C.true_difficulty(requested, z, spec, med), med)
    want = np.clip((1.459 + 0.136 * C.to_level(requested, med) - 1.182) / 0.384, 1.0, 5.0)
    assert np.allclose(level, want)
    # without the scale the rating is the bank level (C6 and C6b before the fix)
    plain = C.to_level(C.true_difficulty(requested, z, GENERATORS["observed"], med), med)
    assert np.allclose(plain, np.clip(1.459 + 0.136 * C.to_level(requested, med), 1.0, 5.0))
    # the noise is added in bank levels, after the scale
    shifted = C.to_level(C.true_difficulty(requested, z + 1.0, spec, med), med)
    inside = (want + 0.716 < 5.0) & (want > 1.0)
    assert np.allclose(shifted[inside], want[inside] + 0.716)


def test_generated_items_leave_learners_and_mastery_reference_alone(worlds):
    _, w, aw = worlds
    e0, e1 = SimEnv(w, "flat", 6), SimEnv(aw, "flat", 6)
    assert [e0.median_item(k) for k in w.skills.index] == [e1.median_item(k) for k in aw.skills.index]
    e0.reset(3), e1.reset(3)
    assert all(e0.true_theta(u, k) == e1.true_theta(u, k) for u in range(6) for k in w.skills.index)


def test_make_classes_is_seeded_and_avoids_mastered_skills():
    skills = ["S1", "S2", "S3"]
    a, fa = C.make_classes(skills, 45, 10, seed=4)
    b, _ = C.make_classes(skills, 45, 10, seed=4)
    assert len(a) == 4 and fa == 0 and all(len(m) == 10 for _, m in a)
    assert np.array_equal(np.concatenate([m for _, m in a]), np.arange(40))
    assert [(k, m.tolist()) for k, m in a] == [(k, m.tolist()) for k, m in b]
    mastered = np.zeros((40, 3), dtype=bool)
    mastered[:, 0] = True                      # everyone has mastered S1
    mastered[:6, 1] = True                     # most of class 0 has mastered S2
    got, fallback = C.make_classes(skills, 40, 10, seed=4, mastered=mastered)
    assert got[0][0] == "S3" and all(k != "S1" for k, _ in got) and fallback == 0
    _, fallback = C.make_classes(skills, 40, 10, seed=4, mastered=np.ones((40, 3), dtype=bool))
    assert fallback == 4


def test_d_star_gives_the_target_p_hat():
    m = C.LearnerModel(**PROPOSED)
    for th in (-1.0, 0.0, 1.3):
        d = m.d_star(th, 0.0, 1.0)
        assert 1 / (1 + math.exp(-(th - float(m.b_hat(d))))) == pytest.approx(0.7)
    assert m.d_star(10.0, 0.05, 0.95) == 0.95 and m.d_star(-10.0, 0.05, 0.95) == 0.05


@pytest.mark.parametrize("params", [PROPOSED, {}])
def test_online_update_equals_proposed_theta_hat(params):
    m, pol = C.LearnerModel(**params), ProposedPolicy(**params)
    rng = np.random.default_rng(0)
    b = {f"i{j}": v for j, v in enumerate(rng.normal(size=6))}
    hist, th = [], m.p["theta0"]
    for t in range(15):
        item, y = f"i{rng.integers(6)}", int(rng.random() < 0.6)
        th = m.update(th, t, b[item], y)
        hist.append(Observation(t, item, y))
    assert th == pytest.approx(pol.theta_hat(hist, b), abs=1e-12)


def test_bank_policy_is_proposed_policy_on_a_class(worlds):
    _, _, aw = worlds
    env, cands = SimEnv(aw, "zpd", 20, eta=(0.02, 0.08)), _bank_candidates(aw)
    classes = [("S2", np.arange(10)), ("S1", np.arange(10, 20))]
    C.simulate(env, {"kind": "bank"}, 3, classes, cands, {}, C.LearnerModel(**PROPOSED), CL)
    pol = ProposedPolicy(**PROPOSED)
    for k, members in classes:
        for u in members:
            h = env.observe(u)
            assert len(h) == CL["turns"]
            assert all(pol.choose(h[:t], cands[k]) == h[t].item_id for t in range(len(h)))


def test_generated_policies_hand_out_only_their_own_tasks(worlds):
    _, _, aw = worlds
    env, cands = SimEnv(aw, "flat", 20, eta=(0.02, 0.08)), _bank_candidates(aw)
    gen, model = {"exact": C.generated_ids(aw, "exact", GRID)}, C.LearnerModel(**PROPOSED)
    requested = dict(zip(aw.items["item_id"], aw.items["difficulty"]))
    points = C.grid_points(GRID)
    d0 = points[np.argmin(np.abs(points - model.d_star(PROPOSED["theta0"], 0.05, 0.95)))]
    classes = [("S3", np.arange(10)), ("S1", np.arange(10, 20))]
    sessions, k_tasks = math.ceil(CL["turns"] / CL["session_turns"]), CL["tasks_per_group"]
    C.simulate(env, {"kind": "groups", "groups": 2, "source": "gen", "generator": "exact"}, 0, classes, cands, gen,
               model, CL)
    for k, members in classes:
        seen = {o.item_id for u in members for o in env.observe(u)}
        assert all(i.startswith(f"gen:exact:{k}:") for i in seen) and len(seen) <= sessions * 2 * k_tasks
        # the first round: every learner still has theta_hat = theta0, so both groups ask for d*(theta0)
        first = {o.item_id for u in members for o in env.observe(u)[:CL["session_turns"]]}
        assert {requested[i] for i in first} == {d0}
    C.simulate(env, CL["policies"]["individual_own"], 0, classes, cands, gen, model, CL)
    for k, members in classes:
        for u in members:
            seen = {o.item_id for o in env.observe(u)}
            assert all(i.startswith(f"gen:exact:{k}:") for i in seen) and len(seen) <= sessions * k_tasks
    C.simulate(env, CL["policies"]["individual_gen"], 0, classes, cands, gen, model, CL)
    for k, members in classes:
        seen = {o.item_id for u in members for o in env.observe(u)}
        assert all(i.startswith(f"gen:exact:{k}:") for i in seen) and len(seen) <= sessions * k_tasks * len(members)
    C.simulate(env, CL["policies"]["teacher"], 0, classes, cands, gen, model, CL)
    assert {requested[o.item_id] for u in range(20) for o in env.observe(u)} == {0.5}
    with pytest.raises(ValueError, match="pool"):
        C.simulate(env, {**CL["policies"]["individual_gen"], "pool": "shared"}, 0, classes, cands, gen, model, CL)


def test_run_small_design(worlds):
    _, _, aw = worlds
    t1, d1 = C.run(aw, CFG)
    t2, d2 = C.run(aw, CFG)
    pd.testing.assert_frame_equal(t1, t2)
    pd.testing.assert_frame_equal(d1, d2)
    names = list(CL["policies"]) + list(CL["references"])
    assert set(t1["policy"]) == set(names) and set(t1["metric"]) == set(C.METRICS)
    assert len(t1) == len(names) * len(C.METRICS) * len(CFG["learning_rules"]) and (t1["label"] == C.LABEL).all()
    hit = t1[t1["metric"] == "zpd_hit_rate"]
    assert hit["mean"].between(0, 1).all()
    assert (hit["ci_low"] <= hit["mean"] + 1e-12).all() and (hit["mean"] <= hit["ci_high"] + 1e-12).all()
    # same classes, same learners, same seeds for every policy
    start = t1[t1["metric"] == "mastered_at_start"].groupby("rule")["mean"].nunique()
    assert (start == 1).all()
    cost = t1.drop_duplicates("policy").set_index("policy")["tasks_per_session"]
    assert cost["group2_gen"] == 6 and cost["individual_gen"] == cost["individual_own"] == 30 and cost["bank"] == 0
    # measured generation: sessions x groups (or learners) x K, nothing for bank-only policies
    made = t1[(t1["metric"] == "generated_per_class") & (t1["rule"] == "flat")].set_index("policy")["mean"]
    assert made["group2_gen"] == 18 and made["teacher"] == 9 and made["individual_gen"] == 90
    assert made["bank"] == made["group2_bank"] == made["fixed"] == 0
    assert len(d1) == len(CL["compare"]) * len(C.METRICS) * len(CFG["learning_rules"])
    assert d1["p_boot"].between(0, 1).all()
    # a list as the second side: the policy of the list with the highest mean ZPD hit rate under that rule
    best = d1[d1["vs_best_of"] != ""].drop_duplicates("rule").set_index("rule")["vs"]
    for rule, name in best.items():
        h = hit[hit["rule"] == rule].set_index("policy")["mean"]
        assert name in ("teacher", "teacher_hard") and h[name] == h[["teacher", "teacher_hard"]].max()


def test_run_refuses_a_grid_too_small_for_the_policies(worlds):
    _, _, aw = worlds
    small = {**CFG, "class_groups": {**CL, "grid": {**GRID, "copies": 5}}}
    with pytest.raises(ValueError, match="grid.copies"):
        C.run(aw, small)


FLOW = {"kind": "groups", "groups": 2, "source": "gen", "generator": "exact", "pool_bank": True, "trigger": "gap",
        "item_update": "generated"}


def test_section_inherits_the_base_but_not_its_policies():
    cfg = {"a": {"x": 1, "y": 2, "policies": {"p": {}}, "output": "o_a"},
           "b": {"base": "a", "y": 3, "policies": {"q": {}}}}
    assert C.section(cfg, "b") == {"x": 1, "y": 3, "policies": {"q": {}}}
    assert C.section(cfg, "a") == cfg["a"]


def test_item_update_moves_only_updatable_tasks():
    bel = C.Beliefs(capacity=1)
    kg = bel.add(["g1"], [0.0], updatable=True)[0]
    kb = bel.add(["b1"], [0.5])[0]
    assert bel.add(["g1"], [9.0])[0] == kg and bel.b[kg] == 0.0 and bel.updatable[kg]  # first add wins
    bel.update(kg, 1, 0.5, k0=1.0, k_min=0.1)                 # right answer: the task looks easier
    assert bel.b[kg] == pytest.approx(-0.5) and bel.n[kg] == 1
    bel.update(kg, 1, 0.5, k0=1.0, k_min=0.1)                 # step k0 / (1 + n) = 0.5
    assert bel.b[kg] == pytest.approx(-0.75)
    bel.update(kb, 1, 0.5, k0=1.0, k_min=0.1)
    assert bel.b[kb] == 0.5 and bel.n[kb] == 0


def test_available_counts_unseen_tasks_in_the_band():
    bel = C.Beliefs()
    pool = C.Pool(bel, 2)
    pool.add(["a", "b", "c"], [0.0, 1.0, 5.0])
    theta = np.array([1.0, 1.5])                              # p_hat: a 0.73 / 0.82, b 0.50 / 0.62, c ~0
    assert pool.available(theta, 0.6, 0.8).tolist() == [1, 1]
    assert bel.ids[pool.choose(0, 1.0, 0.7, 0.05)] == "a"
    assert pool.available(theta, 0.6, 0.8).tolist() == [0, 1]  # learner 0 has now seen a


def test_gap_rounds_serve_only_learners_who_lack_tasks():
    theta, members = np.array([0.3, -1.0, 2.0, 0.1, 1.5, -0.2]), np.arange(10, 16)
    always = [c.tolist() for c in C.plan_groups(theta, members, 3)]
    assert always == [[1, 5], [3, 0], [4, 2]]
    # two of six lack tasks: one group, ceil(2 x 3 / 6) = 1
    assert [c.tolist() for c in C.plan_groups(theta, members, 3, "gap", np.array([5, 0, 9, 1, 7, 6]), 5)] == [[1, 3]]
    assert C.plan_groups(theta, members, 3, "gap", np.full(6, 9), 5) == []
    assert [c.tolist() for c in C.plan_groups(theta, members, 3, "gap", np.zeros(6), 5)] == always


def test_flow_starts_from_the_bank_and_generates_only_for_gaps(worlds):
    _, _, aw = worlds
    env, cands = SimEnv(aw, "flat", 20, eta=(0.02, 0.08)), _bank_candidates(aw)
    gen, model = {"exact": C.generated_ids(aw, "exact", GRID)}, C.LearnerModel(**PROPOSED)
    classes = [("S3", np.arange(10)), ("S1", np.arange(10, 20))]
    cl = {**CL, "item_elo": {"k0": 1.0, "k_min": 0.1}}
    sessions, k_tasks = math.ceil(CL["turns"] / CL["session_turns"]), CL["tasks_per_group"]
    out = C.simulate(env, FLOW, 0, classes, cands, gen, model, cl)
    assert any(not o.item_id.startswith("gen:") for u in range(20) for o in env.observe(u))  # bank tasks are used
    made = out["generated_per_class"][[0, 10]]
    assert np.all(made % k_tasks == 0) and np.all(made <= sessions * 2 * k_tasks)
    assert np.all(out["generation_rounds"][[0, 10]] <= sessions)
    every = C.simulate(env, {**FLOW, "trigger": "always"}, 0, classes, cands, gen, model, cl)
    assert np.all(every["generated_per_class"][[0, 10]] == sessions * 2 * k_tasks)
    assert np.all(every["generation_rounds"][[0, 10]] == sessions)


def test_policy_options_reject_unsupported_combinations():
    cl = {**CL, "item_elo": {"k0": 1.0, "k_min": 0.1}}
    with pytest.raises(ValueError, match="item_update"):
        C.policy_options({"kind": "individual", "item_update": "generated"}, cl)
    with pytest.raises(ValueError, match="item_elo"):
        C.policy_options(FLOW, CL)
    with pytest.raises(ValueError, match="gap"):
        C.policy_options({"kind": "bank", "trigger": "gap"}, cl)
    with pytest.raises(ValueError, match="pool_bank"):
        C.policy_options({"kind": "bank", "pool_bank": True}, cl)
    assert C.policy_options({**FLOW, "session_turns": 6, "tasks_per_group": 2}, cl)["session"] == 6
    with pytest.raises(ValueError, match="curve_tolerance"):
        C.policy_options({**FLOW, "generator_curve": True}, cl)
    with pytest.raises(ValueError, match="generator_curve"):
        C.policy_options({"kind": "groups", "groups": 1, "source": "bank", "generator_curve": True},
                         {**cl, "curve_tolerance": 0.1})


def test_generator_curves_and_requests_from_them(worlds):
    _, _, aw = worlds
    curves, pts = C.generator_curves(aw, GRID), C.grid_points(GRID)
    assert np.allclose(curves["exact"], pts)
    assert np.ptp(curves["observed"]) < 0.5 * np.ptp(pts)          # the observed generator flattens the request
    assert C.curve_point(0.42, pts, curves["exact"], 0.1) == int(np.argmin(np.abs(pts - 0.42)))
    flat = np.full(len(pts), 0.35)
    assert C.curve_point(0.4, pts, flat, 0.1) == 0 and C.curve_point(0.9, pts, flat, 0.1) is None


def test_a_known_exact_curve_changes_nothing(worlds):
    _, _, aw = worlds
    cl = {**CL, "item_elo": {"k0": 1.0, "k_min": 0.1}, "curve_tolerance": 0.1}
    env, cands = SimEnv(aw, "zpd", 20, eta=(0.02, 0.08)), _bank_candidates(aw)
    gen, model = {"exact": C.generated_ids(aw, "exact", GRID)}, C.LearnerModel(**PROPOSED)
    classes = [("S2", np.arange(10)), ("S3", np.arange(10, 20))]
    plain = C.simulate(env, FLOW, 1, classes, cands, gen, model, cl)
    known = C.simulate(env, {**FLOW, "generator_curve": True}, 1, classes, cands, gen, model, cl,
                       C.generator_curves(aw, GRID))
    for m in C.METRICS:
        assert np.allclose(plain[m][:20], known[m][:20])


def test_tune_item_scores_every_grid_point(worlds):
    _, _, aw = worlds
    cfg = {**CFG, "flow": {"base": "class_groups", "item_elo": None, "policies": {"f": FLOW},
                           "item_tuning": {"k0": [0.5, 1.0], "k_min": [0.1], "seeds": [0], "policies": ["f"]}}}
    tuning = C.tune_item(aw, cfg, "flow")
    assert len(tuning) == 2 * len(CFG["learning_rules"]) and set(tuning["k0"]) == {0.5, 1.0}
    assert C.best_item_elo(tuning) in {(0.5, 0.1), (1.0, 0.1)}


def test_load_reads_the_targets_from_a_table(tmp_path):
    bank = _bank()
    items = tmp_path / "bank.jsonl"
    bank.to_json(items, orient="records", lines=True)
    table = _targets().rename_axis("skill_tag").reset_index().assign(junyi_n=[500, 100, 500], mu=0.0)
    csv = tmp_path / "targets.csv"
    table.to_csv(csv, index=False)
    w, b, origin = C.load({**PARAMS, "items": str(items), "min_junyi_responses": 200}, 2026, csv)
    assert list(w.skills.index) == ["S1", "S3"] and origin == str(csv) and len(b) == len(bank)
    ref = build_world(bank, _targets().loc[["S1", "S3"]], PARAMS, 2026)
    assert np.allclose(w.skills["mu"], ref.skills["mu"])


def test_calibration_aims_the_first_turns_at_its_own_target(worlds):
    _, _, aw = worlds
    env, cands = SimEnv(aw, "zpd", 20, eta=(0.02, 0.08)), _bank_candidates(aw)
    classes = [("S2", np.arange(10)), ("S1", np.arange(10, 20))]
    model = C.LearnerModel(**PROPOSED)
    C.simulate(env, {"kind": "bank", "calibration": {"turns": 4, "target": 0.5}}, 3, classes, cands, {}, model, CL)
    calibrating, usual = ProposedPolicy(**{**PROPOSED, "target": 0.5}), ProposedPolicy(**PROPOSED)
    for k, members in classes:
        for u in members:
            h = env.observe(u)
            assert all((calibrating if t < 4 else usual).choose(h[:t], cands[k]) == h[t].item_id
                       for t in range(len(h)))


def test_no_calibration_turns_change_nothing(worlds):
    _, _, aw = worlds
    cl = {**CL, "item_elo": {"k0": 1.0, "k_min": 0.1}}
    env, cands = SimEnv(aw, "info", 20, eta=(0.02, 0.08)), _bank_candidates(aw)
    gen, model = {"exact": C.generated_ids(aw, "exact", GRID)}, C.LearnerModel(**PROPOSED)
    classes = [("S2", np.arange(10)), ("S3", np.arange(10, 20))]
    plain = C.simulate(env, FLOW, 2, classes, cands, gen, model, cl)
    zero = C.simulate(env, {**FLOW, "calibration": {"turns": 0, "target": 0.5}}, 2, classes, cands, gen, model, cl)
    for m in C.METRICS:
        assert np.allclose(plain[m][:20], zero[m][:20])


def test_late_metrics_count_only_the_late_turns(worlds):
    _, _, aw = worlds
    env, cands = SimEnv(aw, "flat", 20, eta=(0.02, 0.08)), _bank_candidates(aw)
    classes, model = [("S1", np.arange(10))], C.LearnerModel(**PROPOSED)
    whole = C.simulate(env, {"kind": "bank"}, 0, classes, cands, {}, model, {**CL, "late_from": 0})
    assert np.allclose(whole["zpd_hit_late"][:10], whole["zpd_hit_rate"][:10])
    late = C.simulate(env, {"kind": "bank"}, 0, classes, cands, {}, model, {**CL, "late_from": 8})
    hist = [env.observe(u) for u in range(10)]
    assert np.allclose(late["zpd_hit_rate"][:10], whole["zpd_hit_rate"][:10])   # same run, other window
    assert np.all((late["p_error_late"][:10] >= 0) & (late["p_error_late"][:10] <= 1))
    # 4 late turns of 12: the rate is a multiple of 1/4
    assert np.allclose(late["zpd_hit_late"][:10] * 4, np.round(late["zpd_hit_late"][:10] * 4))
    assert all(len(h) == CL["turns"] for h in hist)
    with pytest.raises(ValueError, match="late_from"):
        C.simulate(env, {"kind": "bank"}, 0, classes, cands, {}, model, {**CL, "late_from": CL["turns"]})


def test_calibration_is_refused_where_the_system_does_not_choose():
    with pytest.raises(ValueError, match="calibration"):
        C.policy_options({"kind": "fixed", "calibration": {"turns": 5, "target": 0.5}}, CL)
    with pytest.raises(ValueError, match="calibration"):
        C.policy_options({"kind": "bank", "calibration": {"turns": 5, "target": 1.0}}, CL)
    o = C.policy_options({"kind": "bank", "calibration": {"turns": 5, "target": 0.5}}, CL)
    assert (o["cal_turns"], o["cal_target"]) == (5, 0.5)
    assert C.policy_options({"kind": "bank"}, CL)["cal_turns"] == 0


def test_the_calibration_section_runs_on_the_repository_config():
    from lmsrag.datasets.build import REPO, load_config
    cfg = load_config(REPO / "configs" / "sim.yaml")
    cl = C.section(cfg, "class_calibration")
    assert cl["item_elo"] == {"k0": 1.0, "k_min": 0.3} and cl["late_from"] == 10 < cl["turns"]
    for name, pol in cl["policies"].items():
        o = C.policy_options(pol, cl)
        assert o["cal_turns"] <= cl["late_from"], name
    assert all(a in cl["policies"] and b in cl["policies"] for a, b in cl["compare"])


def test_a_curve_generator_follows_its_bank_levels():
    medians = np.array([0.15, 0.4, 0.6, 0.7, 0.85])
    spec = {"kind": "curve", "bank_level": [1.3, 1.4, 2.1, 3.0, 3.8], "sd": [0.0] * 5}
    d = C.true_difficulty(medians, np.zeros(5), spec, medians)       # requests at the medians of levels 1..5
    assert np.allclose(C.to_level(d, medians), spec["bank_level"])
    mid = C.true_difficulty(np.array([0.65]), np.zeros(1), spec, medians)  # halfway between levels 3 and 4
    assert C.to_level(mid, medians)[0] == pytest.approx(2.55)
    noisy = C.true_difficulty(medians, np.ones(5), {**spec, "sd": [0.1, 0.1, 0.2, 0.2, 0.5]}, medians)
    assert np.allclose(C.to_level(noisy, medians), [1.4, 1.5, 2.3, 3.2, 4.3])
    with pytest.raises(ValueError, match="curve"):
        C.true_difficulty(medians, np.zeros(5), {**spec, "sd": [0.1] * 4}, medians)
