"""H4 and H5 (card P2-10, review C4): learner bootstrap of the hybrid task ranker against the best CF on Junyi test.

The P2-06 run (``tasks.py``) reported means only, so the confidence intervals that H4 and H5 call for were missing.
This module adds them without changing any model, in two steps that must run in this order:

``select``  validation only. The CF models of ``tasks.py`` (``itemknn``, ``als``, ``bpr``) are scored on the val
            phase of ``tasks.build`` (fitted on ``history``, targets = ``validation``, ALS and BPR with ``data_seed``);
            LightGCN enters with the best val NDCG@10 of its own epoch search (``b4_lightgcn_choices_junyi2015.json``,
            same protocol, Kaggle). The best CF is the highest val NDCG@10, the metric every val choice of P2-06 used.
            Writes ``b4_h4h5_cf_choice_junyi2015.json``.
``test``    the frozen P2-06 configuration, run once more on test (same sample, LTR, lambda and seeds) to keep the
            NDCG of every learner. Refuses to run without the choice file, and refuses a LightGCN choice (its
            per-learner scores would need a Kaggle run). H4: ``hybrid_ltr`` minus the best CF, NDCG@5, all test
            learners. H5: the cold-start learners of ``tasks.py``, NDCG@5 averaged over k = 0, 1, 2 history events
            (each learner's mean over the k with targets). Per learner the 5 seeds are averaged first; then 1,000
            paired resamples of learners (``data_seed``), two-sided bootstrap p, Holm over H4 and H5 (family
            "xếp hạng" of ``prereg/hypotheses.md``). Each k and NDCG@10 are added as descriptive rows, outside Holm.
            Check: the per-learner means must give back the NDCG@10 of ``b4_task_ranking_junyi2015.csv``.

    python -m lmsrag.ranking.task_bootstrap select
    python -m lmsrag.ranking.task_bootstrap test

Outputs ``reports/tables/b4_h4h5_cf_choice_junyi2015.json``, ``b4_h4h5_bootstrap_junyi2015.csv`` and the per-learner
scores ``<output_dir>/predictions/b4_task_ranking_learners_junyi2015.csv``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from ..datasets.build import REPO, load_config
from ..stats.bootstrap import holm, p_two_sided
from . import tasks as T

DATASET = "junyi2015"
SAMPLE_USERS = 4000  # the P2-06 run: README, ``--sample-users 4000`` for junyi2015 and assist2012
CF_MODELS = ("itemknn", "als", "bpr")
HYBRID = "hybrid_ltr"
H5_KS = (0, 1, 2)
N_BOOT = 1000
CHOICE_FILE = f"b4_h4h5_cf_choice_{DATASET}.json"


def load(config: str):
    cfg = load_config(REPO / config)
    out_root = REPO / cfg["output_dir"]
    tables = REPO / cfg.get("tables_dir", "reports/tables")
    seed = int(cfg["data_seed"])
    df = pd.read_parquet(out_root / f"interactions_{DATASET}.parquet")
    from ..datasets.splits import sample_users
    return sample_users(df, SAMPLE_USERS, seed), seed, out_root, tables


def select_cf(df: pd.DataFrame, cfg_mastery: dict, seed: int, lightgcn_val: float | None) -> dict:
    """Val NDCG@10 of each CF model (no test row is read) and the best one."""
    df, item_index, item_skill_name, skills, item_skill = T.catalog(df)
    ph = T.Phase(df, ("history",), "validation", item_index, item_skill)
    ph.item_skill_name = item_skill_name
    mf = {}
    for kind in ("als", "bpr"):
        F = T.fit_mf(kind, ph.Xall, seed)
        mf[kind] = (T.user_factors(F, ph.X), F)
    sc = T.Scorer(df, ph, item_index, skills, cfg_mastery, seed, mf=mf)
    ranked, _ = T.run_phase(sc, ph, np.random.default_rng(seed))
    val = {m: round(float(T.metrics_for(ranked[m], ph, lambda u, it: sc.phat(ph.uidx[u], it))["ndcg@10"]), 5)
           for m in CF_MODELS}
    if lightgcn_val is not None:
        val["lightgcn"] = round(float(lightgcn_val), 5)
    best = max(sorted(val), key=lambda m: val[m])
    return {"dataset": DATASET, "phase": "validation", "metric": "ndcg@10", "val_ndcg@10": val, "best_cf": best,
            "n_learners": len(ph.targets), "seed": seed, "sample_users": SAMPLE_USERS}


def per_learner_means(res: pd.DataFrame) -> pd.DataFrame:
    """One row per (setting, model, learner): NDCG averaged over the seeds of that model."""
    return res.groupby(["setting", "model", "user_id"], as_index=False)[["ndcg@5", "ndcg@10"]].mean()


def paired_test(diff: np.ndarray, n: int, seed: int) -> dict:
    idx = np.random.default_rng(seed).integers(0, len(diff), size=(n, len(diff)))
    bs = diff[idx].mean(axis=1)
    sd = diff.std(ddof=1)
    return {"diff": diff.mean(), "ci_low": np.quantile(bs, 0.025), "ci_high": np.quantile(bs, 0.975),
            "p": p_two_sided(bs), "cohen_dz": diff.mean() / sd if sd > 0 else 0.0,
            "wins": int((diff > 0).sum()), "ties": int((diff == 0).sum()), "losses": int((diff < 0).sum()),
            "n_learners": len(diff)}


def hypothesis_tests(means: pd.DataFrame, cf: str, n: int, seed: int) -> pd.DataFrame:
    wide = means.pivot_table(index=["setting", "user_id"], columns="model", values=["ndcg@5", "ndcg@10"])
    rows = []

    def add(label, family, metric, settings):
        d = wide.loc[wide.index.get_level_values("setting").isin(settings), metric]
        # H5: a learner's difference is its mean over the cold settings in which it has targets
        diff = (d[HYBRID] - d[cf]).groupby(level="user_id").mean()
        a = d[HYBRID].groupby(level="user_id").mean()
        b = d[cf].groupby(level="user_id").mean()
        rows.append({"hypothesis": label, "family": family, "setting": "+".join(settings), "metric": metric,
                     "system": HYBRID, "baseline": cf, "mean_a": a.mean(), "mean_b": b.mean(),
                     **paired_test(diff.to_numpy(dtype=float), n, seed)})

    cold = [f"cold_k{k}" for k in H5_KS]
    add("H4", "xếp hạng", "ndcg@5", ["all"])
    add("H5", "xếp hạng", "ndcg@5", cold)
    out = pd.DataFrame(rows)
    out["p_holm"] = holm(out["p"].to_numpy())
    desc = []
    for metric in ("ndcg@5", "ndcg@10"):
        for settings in (["all"], *[[c] for c in cold], cold):
            if metric == "ndcg@5" and settings in (["all"], cold):
                continue  # these two are H4 and H5 above
            desc.append((metric, settings))
    for metric, settings in desc:
        add("mô tả", "", metric, settings)
    full = pd.concat([out, pd.DataFrame(rows[2:])], ignore_index=True)
    full["significant_holm_0.05"] = full["p_holm"].lt(0.05) & full["hypothesis"].ne("mô tả")
    return full


def check_against_table(means: pd.DataFrame, table: pd.DataFrame) -> pd.DataFrame:
    got = means.groupby(["setting", "model"], as_index=False)["ndcg@10"].mean()
    m = got.merge(table[["setting", "model", "ndcg@10"]], on=["setting", "model"], suffixes=("_rerun", "_p2_06"))
    m["abs_diff"] = (m["ndcg@10_rerun"] - m["ndcg@10_p2_06"]).abs()
    return m


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("step", choices=["select", "test"])
    ap.add_argument("--config", default="configs/data.yaml")
    args = ap.parse_args(argv)
    df, seed, out_root, tables = load(args.config)
    cfg_mastery = T.mastery_cfg(tables, DATASET)
    choice_path = tables / CHOICE_FILE
    t0 = time.time()
    if args.step == "select":
        lg = tables / f"b4_lightgcn_choices_{DATASET}.json"
        lightgcn_val = max(json.loads(lg.read_text(encoding="utf-8"))["val_ndcg_by_epoch"].values()) \
            if lg.exists() else None
        choice = select_cf(df, cfg_mastery, seed, lightgcn_val)
        choice_path.write_text(json.dumps(choice, indent=2), encoding="utf-8")
        print(json.dumps(choice, indent=2), f"\n{time.time() - t0:.0f} s")
        return 0
    if not choice_path.exists():
        raise SystemExit(f"run `select` first: {choice_path} is missing")
    cf = json.loads(choice_path.read_text(encoding="utf-8"))["best_cf"]
    if cf not in CF_MODELS:
        raise SystemExit(f"best CF on validation is {cf}: its per-learner test scores need the Kaggle run")
    res: list[dict] = []
    T.build(df, cfg_mastery, seed, cold=True, cold_ks=H5_KS, per_user=res)
    res_df = pd.DataFrame(res)
    (out_root / "predictions").mkdir(parents=True, exist_ok=True)
    res_df.round(6).to_csv(out_root / "predictions" / f"b4_task_ranking_learners_{DATASET}.csv", index=False)
    means = per_learner_means(res_df)
    check = check_against_table(means, pd.read_csv(tables / f"b4_task_ranking_{DATASET}.csv"))
    print(check.round(5).to_string(index=False))
    out = hypothesis_tests(means, cf, N_BOOT, seed)
    out.round(5).to_csv(tables / f"b4_h4h5_bootstrap_{DATASET}.csv", index=False)
    print(out.round(4).to_string(index=False), f"\n{time.time() - t0:.0f} s")
    if (check["abs_diff"] > 5e-5).any():
        print("WARNING: the re-run does not give back the P2-06 NDCG@10 table")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
