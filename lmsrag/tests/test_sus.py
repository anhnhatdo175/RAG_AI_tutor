import numpy as np
import pandas as pd
import pytest

from lmsrag.stats import sus


def row(code, sus_answers, own=(4, 4, 4, 4, 4)):
    values = {"respondent": code}
    values.update({f"sus{i + 1}": str(a) for i, a in enumerate(sus_answers)})
    values.update({f"q{i + 1}": str(a) for i, a in enumerate(own)})
    return values


def test_sus_score_follows_the_odd_even_rule():
    frame = pd.DataFrame([
        row("A", [5, 1] * 5),  # best answer on every item
        row("B", [1, 5] * 5),  # worst answer on every item
        row("C", [3] * 10),    # neutral
    ])
    scores, dropped = sus.sus_scores(frame)
    assert scores.tolist() == [100.0, 0.0, 50.0]
    assert dropped == 0


def test_rows_with_missing_or_out_of_range_answers_are_dropped_and_counted():
    bad_range = row("D", [6] + [3] * 9)
    missing = row("E", [3] * 10)
    missing["sus4"] = None
    frame = pd.DataFrame([row("A", [4, 2] * 5), bad_range, missing])
    scores, dropped = sus.sus_scores(frame)
    assert scores.tolist() == [75.0]
    assert dropped == 2


def test_summary_reports_intervals_and_own_questions():
    rng = np.random.default_rng(0)
    rows = [row(f"R{i:02d}", rng.integers(1, 6, size=10).tolist(), own=(5, 4, 2, 3, 1)) for i in range(12)]
    result = sus.summarise(pd.DataFrame(rows))
    stats = result["sus"]
    assert stats["n"] == 12
    assert stats["t_ci"][0] < stats["mean"] < stats["t_ci"][1]
    assert stats["bootstrap_ci"][0] <= stats["mean"] <= stats["bootstrap_ci"][1]
    own = result["own_questions"]
    assert own["q1"]["agree_share"] == 1.0 and own["q3"]["agree_share"] == 0.0
    assert "không đại diện" in sus.to_markdown(result)


def test_duplicate_codes_and_missing_columns_are_refused():
    with pytest.raises(ValueError, match="Duplicate"):
        sus.summarise(pd.DataFrame([row("A", [3] * 10), row("A", [3] * 10)]))
    with pytest.raises(ValueError, match="sus10"):
        sus.sus_scores(pd.DataFrame([{f"sus{i}": "3" for i in range(1, 10)}]))


def test_cli_reads_the_template_header(tmp_path):
    path = tmp_path / "ket_qua.csv"
    pd.DataFrame([row("A", [4, 2] * 5), row("B", [5, 1] * 5)]).assign(comment="").to_csv(path, index=False)
    assert sus.main([str(path), "--json", str(tmp_path / "out.json")]) == 0
    assert (tmp_path / "out.json").is_file()
