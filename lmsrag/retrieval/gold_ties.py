"""Gold score of the LTR retriever with its tie range (card P2-11, after P2-05 and P2-06).

The LTR model (``models/b3_ltr.txt``) gives the chunks of one Khan template, and often of several templates, the same
score, so the order inside a tie decides which chunk is shown. P2-06 fixed the rule on validation only
(``ltr.template_order``: one chunk per template first, ties by ``chunk_id``) and asked that the gold score of the LTR
retriever be reported with the range the tie order allows:

``rule``   the run as submitted: ``template_order``, equal scores ordered by ``chunk_id``
           (the same order as ``pool_runs/adaptive_ltr.csv``, checked below);
``best``   the same rule, equal scores ordered by gold label descending (the luckiest tie order);
``worst``  the same rule, equal scores ordered by gold label ascending (the unluckiest).

Two views, as in ``gold_eval``:

1. ``runs``: every candidate of the query (the worked examples of its skill). An unjudged chunk counts 0, so ``best``
   puts judged relevant chunks first inside a tie. Metrics ``ndcg@5``, ``ndcg@10``, ``condensed_ndcg@5``, ``p@5``,
   ``judged@5``, plus ``distinct_scores@5`` and ``templates@5`` of the ``rule`` list.
2. ``pool_rerank``: the judged pool only (every chunk labelled), ranked by score as in ``gold_eval`` (``score``) and
   by ``template_order`` (``template_order``), each with the three tie orders. Metric ``ndcg@5``.

Nothing is tuned here: the model and the rule were fixed on validation, and the gold file is checked against its
SHA-256 before it is read. The 95% interval of each mean is a bootstrap over queries (``n_boot``, ``data_seed``).

    python -m lmsrag.retrieval.gold_ties --config configs/data.yaml

Output ``reports/tables/b3_gold_ltr_ties.csv``.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from ..datasets.build import REPO, load_config
from . import pool_runs as P
from .gold_eval import load_gold, query_metrics

TIE_ORDERS = ("rule", "best", "worst")


def ordered(scores: np.ndarray, chunk_ids: np.ndarray, templates: np.ndarray | None, key: np.ndarray) -> np.ndarray:
    """Positions in ranked order. Equal scores are ordered by ``key`` (smaller first), then ``chunk_id``.

    With ``templates`` the order is ``ltr.template_order`` (one chunk per template before any second chunk; the
    occurrence of a chunk inside its template counts in the same tie order); without, plain score order. With a
    constant ``key`` this is exactly the submitted rule."""
    s = np.asarray(scores, dtype="float64")
    cid = np.asarray(chunk_ids).astype(str)
    k = np.asarray(key, dtype="float64")
    base = sorted(range(len(cid)), key=lambda j: (-s[j], k[j], cid[j]))
    if templates is None:
        return np.array(base, dtype=int)
    tpl = np.array([t if isinstance(t, str) and t else c for t, c in zip(templates, cid)], dtype=object)
    occ, seen = np.zeros(len(cid), dtype=int), {}
    for j in base:
        occ[j] = seen.get(tpl[j], 0)
        seen[tpl[j]] = occ[j] + 1
    return np.array(sorted(range(len(cid)), key=lambda j: (occ[j], -s[j], k[j], cid[j])), dtype=int)


def tie_keys(labels: np.ndarray) -> dict[str, np.ndarray]:
    lab = np.asarray(labels, dtype="float64")
    return {"rule": np.zeros(len(lab)), "best": -lab, "worst": lab}


def bootstrap_summary(per_q: pd.DataFrame, metrics: list[str], n: int, seed: int) -> pd.DataFrame:
    rows = []
    for (view, system, order), g in per_q.groupby(["view", "system", "tie_order"], sort=False):
        g = g.sort_values("query_id")
        idx = np.random.default_rng(seed).integers(0, len(g), size=(n, len(g)))
        for m in metrics:
            if m not in g or g[m].isna().all():
                continue
            v = g[m].to_numpy(dtype=float)
            bs = v[idx].mean(axis=1)
            rows.append({"view": view, "system": system, "tie_order": order, "metric": m, "mean": v.mean(),
                         "ci_low": np.quantile(bs, 0.025), "ci_high": np.quantile(bs, 0.975), "n_queries": len(v)})
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    import lightgbm as lgb

    from .ltr import Featurizer

    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/data.yaml")
    ap.add_argument("--n-boot", type=int, default=1000)
    args = ap.parse_args(argv)
    cfg = load_config(REPO / args.config)
    seed = int(cfg["data_seed"])
    out_root = REPO / cfg["output_dir"]
    tables = REPO / cfg.get("tables_dir", "reports/tables")
    depth = int(cfg["gold"]["fill_depth"])

    gold = load_gold()
    judged_by_q = {q: dict(zip(g["chunk_id"], g["label_final"].astype(int))) for q, g in gold.groupby("query_id")}
    chunks = pd.read_json(out_root / "corpus_chunks.jsonl", lines=True, dtype={"chunk_id": str})
    worked = chunks[chunks["content_type"] == "worked_example"].sort_values("chunk_id").reset_index(drop=True)
    junyi = pd.read_parquet(out_root / "interactions_junyi2015.parquet")
    fz = Featurizer(chunks, worked, junyi[junyi["split"] == "history"], seed)
    model = lgb.Booster(model_file=str(out_root / "models" / "b3_ltr.txt"))
    queries = pd.read_csv(REPO / "lmsrag" / "data" / "gold" / "queries_v1.csv", dtype={"query_id": str})
    cand = P.candidates(queries, worked)
    pos = pd.Series(np.arange(len(worked)), index=worked["chunk_id"])
    all_ids, all_tpl = worked["chunk_id"].to_numpy(), worked["khan_slug"].to_numpy()

    submitted = None
    run_path = out_root / "pool_runs" / "adaptive_ltr.csv"
    if run_path.exists():
        r = pd.read_csv(run_path, dtype={"query_id": str, "chunk_id": str})
        submitted = {q: g.sort_values("rank")["chunk_id"].tolist() for q, g in r.groupby("query_id")}

    rows, mismatches = [], 0
    for q in queries.itertuples():
        judged = judged_by_q.get(q.query_id)
        if judged is None:
            continue
        # view 1: every candidate of the query, unjudged = 0
        idx = cand[q.query_id]
        ids, tpl = all_ids[idx], all_tpl[idx]
        s = model.predict(fz(q.query, float(q.mastery), int(q.target_level), idx))
        lab = np.array([judged.get(c, 0) for c in ids])
        for name, key in tie_keys(lab).items():
            order = ordered(s, ids, tpl, key)
            ranked = ids[order].tolist()
            row = {"view": "runs", "system": "adaptive_ltr", "tie_order": name, "query_id": q.query_id,
                   **query_metrics(ranked, judged)}
            if name == "rule":
                top5 = order[:5]
                row["distinct_scores@5"] = float(len(np.unique(np.round(s[top5], 12))))
                row["templates@5"] = float(len(set(tpl[top5])))
                if submitted is not None and submitted.get(q.query_id) != ranked[:depth]:
                    mismatches += 1
            rows.append(row)
        # view 2: the judged pool only (every chunk labelled)
        g = gold[gold["query_id"] == q.query_id].sort_values("chunk_id")
        pids = g["chunk_id"].to_numpy()
        pidx = pos.loc[pids].to_numpy()
        ps = model.predict(fz(q.query, float(q.mastery), int(q.target_level), pidx))
        plab = g["label_final"].astype(int).to_numpy()
        for system, ptpl in (("ltr_score_order", None), ("ltr_template_order", all_tpl[pidx])):
            for name, key in tie_keys(plab).items():
                ranked = pids[ordered(ps, pids, ptpl, key)].tolist()
                m = query_metrics(ranked, judged)
                rows.append({"view": "pool_rerank", "system": system, "tie_order": name, "query_id": q.query_id,
                             "ndcg@5": m["ndcg@5"], "ndcg@10": m["ndcg@10"], "p@5": m["p@5"]})

    per_q = pd.DataFrame(rows)
    metrics = ["ndcg@5", "ndcg@10", "condensed_ndcg@5", "p@5", "judged@5", "distinct_scores@5", "templates@5"]
    summ = bootstrap_summary(per_q, metrics, args.n_boot, seed)
    summ.round(4).to_csv(tables / "b3_gold_ltr_ties.csv", index=False)
    (out_root / "predictions").mkdir(parents=True, exist_ok=True)
    per_q.round(4).to_csv(out_root / "predictions" / "b3_gold_ltr_ties_per_query.csv", index=False)
    if submitted is None:
        print("pool_runs/adaptive_ltr.csv missing: the submitted order was not checked")
    else:
        print(f"rule order differs from pool_runs/adaptive_ltr.csv on {mismatches} queries (expected 0)")
    with pd.option_context("display.width", 200):
        print(summ.pivot_table(index=["view", "system", "tie_order"], columns="metric", values="mean").round(4)
              .to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
