"""H4/H5 learner bootstrap (lmsrag.ranking.task_bootstrap) on a synthetic per-learner table."""
import numpy as np
import pandas as pd

from lmsrag.ranking import task_bootstrap as TB
from lmsrag.ranking.tasks import ndcg_at


def test_ndcg_at_matches_the_formula():
    assert ndcg_at([1.0, 0, 0], 1, 10) == 1.0
    assert abs(ndcg_at([0, 1.0, 0], 1, 10) - 1 / np.log2(3)) < 1e-12
    assert ndcg_at([0, 0, 0, 0, 0, 1.0], 1, 5) == 0.0  # the hit is below the cut-off


def _rows():
    rows = []
    rng = np.random.default_rng(0)
    for u in range(40):
        for seed in range(5):
            # hybrid beats ALS by 0.1 on every learner in "all"; equal on cold k=0, ahead by 0.2 on k=1
            base = rng.random() * 0.3
            rows += [{"setting": "all", "model": "hybrid_ltr", "seed": seed, "user_id": u, "ndcg@5": base + 0.1,
                      "ndcg@10": base + 0.1},
                     {"setting": "all", "model": "als", "seed": seed, "user_id": u, "ndcg@5": base, "ndcg@10": base}]
            if u < 10:
                rows += [{"setting": "cold_k0", "model": m, "seed": seed, "user_id": u, "ndcg@5": 0.2, "ndcg@10": 0.2}
                         for m in ("hybrid_ltr", "als")]
                rows += [{"setting": "cold_k1", "model": "hybrid_ltr", "seed": seed, "user_id": u, "ndcg@5": 0.4,
                          "ndcg@10": 0.4},
                         {"setting": "cold_k1", "model": "als", "seed": seed, "user_id": u, "ndcg@5": 0.2,
                          "ndcg@10": 0.2}]
                if u < 5:  # learners 5..9 have no target at k = 2
                    rows += [{"setting": "cold_k2", "model": m, "seed": seed, "user_id": u, "ndcg@5": 0.3,
                              "ndcg@10": 0.3} for m in ("hybrid_ltr", "als")]
    return pd.DataFrame(rows)


def test_hypothesis_rows_holm_and_cold_average():
    means = TB.per_learner_means(_rows())
    out = TB.hypothesis_tests(means, "als", n=200, seed=1)
    h4 = out[out["hypothesis"] == "H4"].iloc[0]
    h5 = out[out["hypothesis"] == "H5"].iloc[0]
    assert h4["n_learners"] == 40 and abs(h4["diff"] - 0.1) < 1e-9 and h4["wins"] == 40
    # H5: learners 0..4 average (0 + 0.2 + 0) / 3, learners 5..9 average (0 + 0.2) / 2
    assert h5["n_learners"] == 10
    assert abs(h5["diff"] - (5 * 0.2 / 3 + 5 * 0.1) / 10) < 1e-9
    assert h4["significant_holm_0.05"] and h5["significant_holm_0.05"]
    desc = out[out["hypothesis"] == "mô tả"]
    assert desc["p_holm"].isna().all() and not desc["significant_holm_0.05"].any()
    assert set(desc["setting"]) >= {"cold_k0", "cold_k1", "cold_k2", "all"}


def test_check_against_table_flags_a_mismatch():
    means = TB.per_learner_means(_rows())
    table = means.groupby(["setting", "model"], as_index=False)["ndcg@10"].mean()
    assert TB.check_against_table(means, table)["abs_diff"].max() < 1e-12
    table.loc[0, "ndcg@10"] += 0.01
    assert TB.check_against_table(means, table)["abs_diff"].max() > 5e-5
