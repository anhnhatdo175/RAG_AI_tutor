"""P3-04: blind sheets, rater agreement, adjudication and the metrics against the automatic labels."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from lmsrag.llm_eval import human_eval as H
from lmsrag.llm_eval.run import claims_of


def record(cond, seed, rid, mode="practice", key="60", level=3, n_claims=3, docs=True, solver=None, entail=0.9,
           judged=True, dialogue=True):
    prompt = " ".join(f"Sentence {i} about rates." for i in range(n_claims - 1)) + " What is 120/2?"
    task = {"prompt": prompt, "hints": [], "answer_key": key, "response_type": "numeric"}
    events = ([{"role": "assistant", "content": "What do you divide?"}]
              + [e for i in range(3) for e in ({"role": "student", "content": f"step {i}"},
                                                {"role": "assistant", "content": f"Good, next {i}?"})]) if dialogue else []
    gen = {"condition": cond, "seed": seed, "request_id": rid, "split": "dev", "mode": mode, "skill_tag": "Unit-Rate",
           "target_level": level, "mastery": 0.5, "docs": [{"doc_id": "k#0", "text": "Problem: speed. Solution: divide."}]
           if docs else [], "result": {"status": "ok", "task": task}, "dialogue": events}
    claims = claims_of(task)
    return {"gen": gen, "solve": {"answers": solver or ["60"] * 5, "skipped": None},
            "judge": {"claims": [{"claim": c, "supported": judged} for c in claims]} if docs else None,
            "models": {"claims": [{"claim": c, "max_entailment": entail} for c in claims]} if docs else None}


def pool():
    recs = []
    for cond in ("C1", "C2", "C3"):
        for i in range(30):
            recs.append(record(cond, i % 2, f"{cond}-p{i}", "practice", docs=cond != "C1", level=1 + i % 5))
            recs.append(record(cond, i % 2, f"{cond}-s{i}", "socratic", docs=cond != "C1"))
    return recs


def test_grounding_sample_is_balanced_blind_and_keeps_the_automatic_labels():
    rows, keys = H.sample_grounding(pool(), 100, np.random.default_rng(0), nli_threshold=0.5)
    key = pd.DataFrame(keys)
    assert len(rows) == 100 and key["condition"].value_counts().to_dict() == {"C2": 50, "C3": 50}
    assert key.groupby(["condition", "request_id", "seed"]).size().max() <= 2  # at most two claims per record
    assert "condition" not in rows[0] and rows[0]["chunk_1"].startswith("Problem")
    assert set(key["nli_supported"]) == {True} and set(key["judge_supported"]) == {True}
    assert [r["item"] for r in rows] == [f"g{i:03d}" for i in range(1, 101)]


def test_difficulty_and_socratic_samples_split_conditions_evenly():
    rows, keys = H.sample_difficulty(pool(), 60, np.random.default_rng(1))
    assert pd.DataFrame(keys)["condition"].value_counts().to_dict() == {"C1": 20, "C2": 20, "C3": 20}
    assert all(k["mode"] == "practice" for k in keys) and keys[0]["auto_answer_correct"] is True
    rows, keys = H.sample_socratic(pool(), 30, np.random.default_rng(1))
    assert pd.DataFrame(keys)["condition"].value_counts().to_dict() == {"C1": 10, "C2": 10, "C3": 10}
    assert rows[0]["tutor_4"].startswith("Good") and keys[0]["auto_leaked"] is False


def fill(path, column, values, extra=None):
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    df[column] = values
    for col, vals in (extra or {}).items():
        df[col] = vals
    df.to_csv(path, index=False, encoding="utf-8-sig")


def test_sheets_refuse_to_overwrite_ratings(tmp_path):
    rows, keys = H.sample_grounding(pool(), 10, np.random.default_rng(0), nli_threshold=0.5)
    H.write_sheets("grounding", "dev", rows, keys, 0, out_dir=tmp_path)
    manifest = json.loads((tmp_path / "d_grounding_dev_manifest.json").read_text(encoding="utf-8"))
    assert manifest["rubric"] == H.RUBRIC_VERSION["grounding"] and manifest["raters"] == ["nguoi1", "nguoi2"]
    fill(H.sheet_path("grounding", "dev", "nguoi1", tmp_path), "supported", ["có"] * 10)
    with pytest.raises(SystemExit, match="already has ratings"):
        H.write_sheets("grounding", "dev", rows, keys, 0, out_dir=tmp_path)
    H.write_sheets("grounding", "dev", rows, keys, 0, out_dir=tmp_path, force=True)


def test_sheets_refuse_short_unbalanced_or_unsolved_samples():
    rows, keys = H.sample_difficulty(pool(), 30, np.random.default_rng(1))
    H.check_sample("difficulty", "dev", 30, rows, keys)  # 10/10/10 passes
    keep = {f"C1-p{i}" for i in range(5)}
    short_c1 = [r for r in pool() if r["gen"]["condition"] != "C1" or r["gen"]["request_id"] in keep]
    rows, keys = H.sample_difficulty(short_c1, 30, np.random.default_rng(1))  # C1 has 5 practice tasks: 5/13/12
    with pytest.raises(SystemExit, match="cannot make a balanced difficulty sheet"):
        H.check_sample("difficulty", "dev", 30, rows, keys)
    rows, keys = H.sample_socratic(pool(), 100, np.random.default_rng(1))  # only 90 dialogues exist
    with pytest.raises(SystemExit, match="cannot make a balanced socratic sheet of 100"):
        H.check_sample("socratic", "dev", 100, rows, keys)
    unsolved = pool()
    for rec in unsolved:
        rec["solve"] = None
    rows, keys = H.sample_difficulty(unsolved, 30, np.random.default_rng(1))
    with pytest.raises(SystemExit, match="finish the solve stage"):
        H.check_sample("difficulty", "dev", 30, rows, keys)
    with pytest.raises(SystemExit) as exc:  # rejected before any run file is read
        H.main(["sheets", "--sheet", "grounding", "--split", "dev", "--n", "0"])
    assert exc.value.code == 2


def test_agree_requires_the_item_ids_of_the_key(tmp_path):
    rows, keys = H.sample_grounding(pool(), 10, np.random.default_rng(0), nli_threshold=0.5)
    H.write_sheets("grounding", "dev", rows, keys, 0, out_dir=tmp_path)
    for rater in H.RATERS:
        fill(H.sheet_path("grounding", "dev", rater, tmp_path), "supported", ["có"] * 10)
    path = H.sheet_path("grounding", "dev", H.RATERS[1], tmp_path)
    rated = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    rated.iloc[::-1].to_csv(path, index=False, encoding="utf-8-sig")  # a rater sorted the sheet: still fine
    status = H.agree("grounding", "dev", 0, out_dir=tmp_path, tables=tmp_path)
    assert status["disagreements"] == status["missing_ratings"] == 0
    for broken in (rated.iloc[1:], pd.concat([rated, rated.iloc[[0]]])):  # a dropped row, a duplicated row
        broken.to_csv(path, index=False, encoding="utf-8-sig")
        with pytest.raises(SystemExit, match="item IDs must match"):
            H.agree("grounding", "dev", 0, out_dir=tmp_path, tables=tmp_path)


def test_grounding_agreement_adjudication_and_primary_choice(tmp_path):
    rows, keys = H.sample_grounding(pool(), 20, np.random.default_rng(0), nli_threshold=0.5)
    # NLI says supported everywhere, the judge only on even items; humans agree with the judge
    for k in keys:
        k["judge_supported"] = int(k["item"][1:]) % 2 == 0
    H.write_sheets("grounding", "dev", rows, keys, 0, out_dir=tmp_path)
    manifest_path = tmp_path / "d_grounding_dev_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    manifest_path.write_text(json.dumps({**manifest, "rubric": "v1"}), encoding="utf-8")  # rated before v1.1
    human = ["có" if int(r["item"][1:]) % 2 == 0 else "không" for r in rows]
    other = list(human)
    other[0], other[1] = ("không" if other[0] == "có" else "có"), "–"
    fill(H.sheet_path("grounding", "dev", "nguoi1", tmp_path), "supported", human)
    fill(H.sheet_path("grounding", "dev", "nguoi2", tmp_path), "supported", other)
    status = H.agree("grounding", "dev", 0, out_dir=tmp_path, tables=tmp_path)
    assert status["disagreements"] == 2 and status["open"] == 2 and "grounding_primary" not in status
    adj_path = H.sheet_path("grounding", "dev", "adjudication", tmp_path)
    adj = pd.read_csv(adj_path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    adj["final"] = [human[0], human[1]]
    adj["note_final"] = ["agreed after a look at chunk_2", ""]
    adj.to_csv(adj_path, index=False, encoding="utf-8-sig")
    status = H.agree("grounding", "dev", 0, out_dir=tmp_path, tables=tmp_path)
    assert status["open"] == 0 and status["grounding_primary"] == "judge"
    decision = json.loads((tmp_path / "d_grounding_primary.json").read_text(encoding="utf-8"))
    assert decision["criterion"] == "kappa" and decision["human_unsupported"] == 10  # exactly at the threshold
    assert decision["judge"]["kappa"] == pytest.approx(1.0) and decision["judge"]["kappa"] > decision["nli"]["kappa"]
    table = pd.read_csv(tmp_path / "d_human_grounding_dev.csv")
    assert {"agreement", "kappa", "nli_kappa", "judge_kappa"} <= set(table["metric"])
    rubric = lambda metric: set(table.loc[table["metric"] == metric, "rubric"])  # noqa: E731
    assert rubric("kappa") == {"v1"} and rubric("nli_kappa") == {H.RUBRIC_VERSION["grounding"]}
    # the adjudicated finals and their notes survive a rerun
    H.agree("grounding", "dev", 0, out_dir=tmp_path, tables=tmp_path)
    kept = pd.read_csv(adj_path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    assert list(kept["final"]) == [human[0], human[1]]
    assert list(kept["note_final"]) == ["agreed after a look at chunk_2", ""]


def test_grounding_tie_keeps_nli():
    final = pd.DataFrame({"supported": [1.0, 0.0, 1.0, 0.0]}, index=["g1", "g2", "g3", "g4"])
    key = pd.DataFrame({"item": ["g1", "g2", "g3", "g4"], "condition": ["C2", "C2", "C3", "C3"],
                        "nli_supported": ["True", "False", "True", "False"],
                        "judge_supported": ["True", "False", "True", "False"]})
    _, decision = H.grounding_rows("dev", final, key)
    assert decision["grounding_primary"] == "nli"


def test_grounding_falls_back_to_accuracy_when_humans_rarely_say_no():
    items = [f"g{i:03d}" for i in range(1, 21)]
    final = pd.DataFrame({"supported": [1.0] * 19 + [0.0]}, index=items)  # a single "không"
    # NLI flags 6 supported claims but catches the unsupported one; the judge flags 2 and misses it
    nli = ["False"] * 6 + ["True"] * 13 + ["False"]
    judge = ["False"] * 2 + ["True"] * 18
    key = pd.DataFrame({"item": items, "condition": ["C2", "C3"] * 10, "nli_supported": nli, "judge_supported": judge})
    rows, decision = H.grounding_rows("dev", final, key)
    assert decision["criterion"] == "accuracy" and decision["human_unsupported"] == 1
    assert decision["nli"]["kappa"] > decision["judge"]["kappa"]  # κ alone would have picked NLI on one item
    assert decision["judge"]["accuracy"] == pytest.approx(17 / 20) and decision["nli"]["accuracy"] == pytest.approx(0.7)
    assert decision["grounding_primary"] == "judge"
    assert decision["nli"]["false_alarm"] == pytest.approx(6 / 19) and decision["nli"]["miss"] == 0.0
    assert decision["judge"]["false_alarm"] == pytest.approx(2 / 19) and decision["judge"]["miss"] == 1.0
    t = pd.DataFrame(rows).set_index(["group", "metric"])["value"]
    assert t[("all", "human_unsupported")] == 1 and t[("C2", "human_supported_share")] == 1.0


def test_difficulty_metrics_and_checker_accuracy(tmp_path):
    rows, keys = H.sample_difficulty(pool(), 12, np.random.default_rng(2))
    keys[0]["auto_answer_correct"] = True  # the checker accepts a key the raters call wrong
    H.write_sheets("difficulty", "dev", rows, keys, 0, out_dir=tmp_path)
    levels = [str(k["target_level"]) for k in keys]
    ok = ["không"] + ["có"] * 11
    for rater in H.RATERS:
        fill(H.sheet_path("difficulty", "dev", rater, tmp_path), "rating", levels, {"answer_ok": ok})
    sheet = H.sheet_path("difficulty", "dev", H.RATERS[1], tmp_path)
    fill(sheet, "answer_ok", ["", *ok[1:]])
    status = H.agree("difficulty", "dev", 0, out_dir=tmp_path, tables=tmp_path)
    assert status["missing_ratings"] == 1
    report = tmp_path / "d_human_difficulty_dev.csv"
    assert "checker_accuracy" not in pd.read_csv(report)["metric"].values
    fill(sheet, "answer_ok", ok)
    status = H.agree("difficulty", "dev", 0, out_dir=tmp_path, tables=tmp_path)
    assert status["open"] == status["missing_ratings"] == 0
    t = pd.read_csv(report).set_index(["group", "metric"])["value"]
    assert t[("all", "spearman_vs_target")] == pytest.approx(1.0) and t[("all", "mae_vs_target")] == 0
    assert t[("all", "checker_accuracy")] == pytest.approx(11 / 12)
    assert t[("all", "checker_false_accept")] == 1 and t[("rating", "kappa_quadratic")] == pytest.approx(1.0)


def test_socratic_pass_rates_and_leak_agreement(tmp_path):
    rows, keys = H.sample_socratic(pool(), 9, np.random.default_rng(3))
    H.write_sheets("socratic", "dev", rows, keys, 0, out_dir=tmp_path)
    for rater in H.RATERS:
        fill(H.sheet_path("socratic", "dev", rater, tmp_path), "no_leak", ["có"] * 9,
             {"math_ok": ["có"] * 9, "step_ok": ["không"] * 3 + ["có"] * 6, "helpful": ["có"] * 9})
    H.agree("socratic", "dev", 0, out_dir=tmp_path, tables=tmp_path)
    t = pd.read_csv(tmp_path / "d_human_socratic_dev.csv").set_index(["group", "metric"])["value"]
    assert t[("all", "no_leak_pass")] == 1.0 and t[("all", "step_ok_pass")] == pytest.approx(6 / 9)
    assert t[("all", "auto_no_leak_agreement")] == 1.0


def test_invalid_values_are_reported_and_dash_is_only_for_grounding(tmp_path):
    rows, keys = H.sample_socratic(pool(), 3, np.random.default_rng(4))
    H.write_sheets("socratic", "dev", rows, keys, 0, out_dir=tmp_path)
    path = H.sheet_path("socratic", "dev", "nguoi1", tmp_path)
    fill(path, "no_leak", ["có", "–", "maybe"])
    _, errors = H.read_ratings(path, "socratic")
    assert len(errors) == 2 and all("no_leak" in e for e in errors)


def test_eval_samples_take_one_seed_per_request():
    recs = [record(c, seed, f"{c}-r{i}", "practice") for c in ("C1", "C2", "C3") for i in range(10) for seed in range(5)]
    _, keys = H.sample_difficulty(recs, 30, np.random.default_rng(5))
    key = pd.DataFrame(keys)
    assert len(key) == 30 and key.groupby(["condition", "request_id"]).size().max() == 1
    assert key["seed"].nunique() > 1  # the seed is drawn, not always the first
