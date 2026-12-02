import pandas as pd
import pytest

from lmsrag.mastery import reliability_plot as R


def write_tables(folder, dataset):
    rows = []
    for model, shift in (("ema_skill+item", 0.0), ("ema", 0.05), ("ema_skill+isotonic", -0.01), ("bkt", -0.02)):
        for b in range(10):
            rows.append({"bin": b, "n": 10 if b == 0 else 200, "mean_p": b / 10 + 0.05,
                         "frac_correct": min(1.0, b / 10 + 0.05 + shift), "model": model})
    pd.DataFrame(rows).to_csv(folder / f"b1_variants_reliability_{dataset}.csv", index=False)
    pd.DataFrame([
        {"split": "validation", "model": "ema", "ECE": 0.9},
        {"split": "test", "model": "ema", "ECE": 0.05},
        {"split": "test", "model": "ema_skill+item", "ECE": 0.01},
        {"split": "test", "model": "ema_skill+isotonic", "ECE": 0.004},
        {"split": "test", "model": "bkt", "ECE": 0.02},
    ]).to_csv(folder / f"b1_variants_{dataset}.csv", index=False)


def test_points_keep_bins_with_enough_answers_in_order(tmp_path):
    write_tables(tmp_path, "assist2009")
    rel, ece = R.load(tmp_path, "assist2009")
    p = R.points(rel.sample(frac=1, random_state=0), "ema", min_n=50)
    assert p["bin"].tolist() == list(range(1, 10))  # bin 0 has 10 answers
    assert ece == {"ema": 0.05, "ema_skill+item": 0.01, "ema_skill+isotonic": 0.004, "bkt": 0.02}  # test split only


def test_main_writes_the_figure_and_its_table_view(tmp_path, capsys):
    for dataset in R.DATASETS:
        write_tables(tmp_path, dataset)
    assert R.main(["--tables", str(tmp_path), "--figures", str(tmp_path / "fig")]) == 0
    figure = tmp_path / "fig" / "b1_reliability.png"
    assert figure.exists() and figure.stat().st_size > 10_000
    assert "ECE 0.0100, 9 bins" in capsys.readouterr().out
    points = pd.read_csv(tmp_path / "b1_reliability_points.csv")
    assert len(points) == 3 * 3 * 9  # datasets x default models x bins with n >= 50
    assert set(points["model"]) == set(R.DEFAULT_MODELS)
    assert points.loc[points["model"] == "ema", "ece"].eq(0.05).all()


def test_models_that_share_a_colour_are_refused(tmp_path):
    with pytest.raises(SystemExit):
        R.main(["--tables", str(tmp_path), "--models", "ema", "bkt", "ema_skill+isotonic"])


def test_comma_uses_the_vietnamese_decimal_separator():
    assert R.comma(0.0387, 3) == "0,039"
