"""LLM judge sheet and the agreement / effect script, with a fake OpenRouter."""
import csv
import json

from lmsrag import llm_client
from lmsrag.llm_eval import plan_b_agree, plan_b_judge
from lmsrag.llm_eval.plan_b_run import METRICS, write_csv


def sheet_rows(n):
    return [dict(id=f"R{i:03}", problem="$3 + 8 \\times 6$", message="Em cộng 3 với 8", acceptable="Xét ưu tiên",
                 reply="Em dựa vào đâu?", **dict.fromkeys(METRICS, ""), note="") for i in range(1, n + 1)]


def test_judge_fills_a_rater_sheet_and_resumes(tmp_path, monkeypatch):
    write_csv(tmp_path / "rater_a.csv", sheet_rows(3))
    prompts = []

    def fake(prompt, **kw):
        prompts.append((prompt, kw["model"]))
        return {"message": {"content": json.dumps({"learner_correct": False, "step_ok": 1, "math_ok": 1, "helpful": 0, "leak": 0,
                                                   "overshoot": 0, "note": "ổn"})}}
    monkeypatch.setattr(llm_client, "openrouter_chat", fake)
    plan_b_judge.run(tmp_path, "judge/model", limit=2)
    plan_b_judge.run(tmp_path, "judge/model")
    with (tmp_path / "rater_llm.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert [r["id"] for r in rows] == ["R001", "R002", "R003"] and rows[0]["step_ok"] == "1"
    assert len(prompts) == 3 and "RUBRIC" in prompts[0][0] and "condition" not in prompts[0][0].lower().split("case:")[1]


def test_agreement_and_effects(tmp_path):
    key, a, b = [], [], []
    n = 0
    for item in ("i1", "i2"):
        for case in ("c1", "c2"):
            for cond, score in zip(("S0", "S1", "S2", "S3"), (0, 1, 1, 1)):
                n += 1
                key.append(dict(id=f"R{n:03}", case_id=f"{item}{case}", item_id=item, condition=cond,
                                student_state="correct" if case == "c1" else "error"))
                a.append(dict(id=f"R{n:03}", **{m: str(score) for m in METRICS}))
                b.append(dict(id=f"R{n:03}", **{m: (str(score) if n % 4 else "") for m in METRICS}))
    write_csv(tmp_path / "private_key.csv", key)
    write_csv(tmp_path / "x.csv", a)
    write_csv(tmp_path / "y.csv", b)
    agree = plan_b_agree.agreement(plan_b_agree.read(tmp_path / "x.csv"), plan_b_agree.read(tmp_path / "y.csv"))
    assert agree["step_ok"]["n"] == 12 and agree["step_ok"]["agreement"] == 1.0
    result = plan_b_agree.effects(plan_b_agree.read(tmp_path / "private_key.csv"), plan_b_agree.read(tmp_path / "x.csv"))
    assert result["items"] == 2 and result["effects"]["S1-S0/step_ok"][0] == 1.0
    assert plan_b_agree.effects(plan_b_agree.read(tmp_path / "private_key.csv"),
                                plan_b_agree.read(tmp_path / "x.csv"), "correct")["cases"] == 2
