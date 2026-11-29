"""Score ties of the LTR retriever (P2-05/P2-06 model ``models/b3_ltr.txt``) and the tie-break rule, validation only.

Why: the model leans on template-level signals (popularity, difficulty, level), so chunks of one Khan template get the
same score and the top 5 is often one or two templates repeated (``pool_runs/adaptive_ltr.csv``: 2.5 distinct scores
and 1.6 distinct templates in a top 5 on the gold queries). The order inside a tie is then decided by ``chunk_id``.

Data: the held-out learners of ``ltr.py`` (20%, ``data_seed``), the same queries, features and log labels (validation
split); the gold set is not read. A log label belongs to a template (what the learner did on it), so two metrics:

* ``ndcg@5`` per chunk, as in training (chunks of one template share the template's label);
* ``novel_ndcg@5``: a template's gain counts once, at its first chunk in the list; the ideal list has one chunk per
  template. It measures what the learner is shown, not how often.

Part 1, sensitivity of the current model and rule: NDCG@5 with ties ordered best (label descending), worst (label
ascending), the current rule (chunk_id) and the mean over 100 random orders (min and max for ``novel_ndcg@5``).

Part 2, candidate rules on the same scores (no retraining, the model file does not change):

``chunk_id``        current rule: score, then chunk_id
``cap1``            one chunk per template first (``ltr.template_order``: every template's best chunk before any second
                    chunk), option (a) with a cap of 1
``cap2``            at most 2 chunks per template in the top 5 (greedy in the current order), option (a) with a cap of 2
``bm25`` ``lsa``    ties broken by the query's BM25 / LSA score of the chunk, then chunk_id, option (b) as a rule
``cap1+bm25``       both

Option (b) as a model feature is not tried: within a template every chunk has the same log label, so LambdaRank gets
no pair to learn a within-template order from; a BGE/CE feature could only be ranked by template-level effects.

Rule fixed before the run: pick the rule with the highest mean ``novel_ndcg@5``; if another is within 0.005 of it, the
simplest of those (order of the list above). Outputs ``reports/tables/b3_ltr_ties.csv`` and ``b3_ltr_ties_choice.json``.

    python -m lmsrag.retrieval.ltr_ties
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

from ..datasets.build import REPO, load_config
from ..labels.gold_queries import TEMPLATE
from . import ltr

RULES = ["chunk_id", "cap1", "cap2", "bm25", "lsa", "cap1+bm25"]
K = 5


def dcg(g: np.ndarray, k: int = K) -> float:
    g = np.asarray(g, dtype=float)[:k]
    return float(((2.0 ** g - 1) / np.log2(np.arange(2, len(g) + 2))).sum())


def ndcg_chunk(order: np.ndarray, lab: np.ndarray) -> float:
    ideal = dcg(np.sort(lab)[::-1])
    return dcg(lab[order]) / ideal if ideal > 0 else 0.0


def ndcg_novel(order: np.ndarray, lab: np.ndarray, tpl: np.ndarray, ideal: float | None = None) -> float:
    if ideal is None:
        first = pd.Series(tpl).drop_duplicates().index.to_numpy()
        ideal = dcg(np.sort(lab[first])[::-1])
    seen, g = set(), []
    for j in order[:K]:
        g.append(0 if tpl[j] in seen else lab[j])
        seen.add(tpl[j])
    return dcg(np.array(g)) / ideal if ideal > 0 else 0.0


def cap(order: np.ndarray, tpl: np.ndarray, c: int) -> np.ndarray:
    """Greedy: keep the order, at most ``c`` chunks per template in the first K, the rest after."""
    count: dict = {}
    head, tail = [], []
    for j in order:
        if count.get(tpl[j], 0) < c and len(head) < K:
            head.append(j); count[tpl[j]] = count.get(tpl[j], 0) + 1
        else:
            tail.append(j)
    return np.array(head + tail)


def rule_order(rule: str, s: np.ndarray, cid_rank: np.ndarray, bm: np.ndarray, ls: np.ndarray, tpl: np.ndarray,
               tie: np.ndarray | None = None) -> np.ndarray:
    """Order of one query under a rule; ``tie`` (a random key) replaces the chunk_id key when given."""
    last = cid_rank if tie is None else tie
    if rule in ("bm25", "cap1+bm25"):
        o = np.lexsort((last, -bm, -s))
    elif rule == "lsa":
        o = np.lexsort((last, -ls, -s))
    else:
        o = np.lexsort((last, -s))
    if rule.startswith("cap1"):
        pos = np.empty(len(o)); pos[o] = np.arange(len(o))
        o = ltr.template_order(-pos, np.arange(len(o)), tpl)  # the rule of the retriever on this base order
    elif rule == "cap2":
        o = cap(o, tpl, 2)
    return o


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="configs/data.yaml")
    ap.add_argument("--max-learners", type=int, default=5000)
    ap.add_argument("--n-random", type=int, default=100)
    args = ap.parse_args(argv)
    import lightgbm as lgb
    cfg = load_config(REPO / args.config)
    seed = int(cfg["data_seed"])
    out_root = REPO / cfg["output_dir"]
    tables = REPO / cfg.get("tables_dir", "reports/tables")
    chunks = pd.read_json(out_root / "corpus_chunks.jsonl", lines=True, dtype={"chunk_id": str})
    worked = chunks[chunks["content_type"] == "worked_example"].sort_values("chunk_id").reset_index(drop=True)
    junyi = pd.read_parquet(out_root / "interactions_junyi2015.parquet")
    alpha = json.loads((tables / "b1_variants_choices_junyi2015.json").read_text(encoding="utf-8"))["ema"]["alpha"]
    fz = ltr.Featurizer(chunks, worked, junyi[junyi["split"] == "history"], seed)
    qs = ltr.training_queries(junyi, worked, alpha, args.max_learners, seed)
    users = np.array([q["user_id"] for q in qs])
    held = set(np.random.default_rng(seed).choice(np.unique(users), size=len(np.unique(users)) // 5, replace=False))
    qs = [q for q, u in zip(qs, users) if u in held]  # the held-out learners of ltr.py
    model = lgb.Booster(model_file=str(out_root / "models" / "b3_ltr.txt"))
    slug = worked["khan_slug"].to_numpy()
    rng = np.random.default_rng(seed)
    rows, stats = [], []
    for q in qs:
        idx, lab = q["idx"], q["label"].astype(float)
        F = fz(TEMPLATE.format(mastery=q["mastery"], skill=ltr.skill_name(q["skill_tag"]), level=q["level"]),
               q["mastery"], q["level"], idx)
        s = np.round(model.predict(F), 9)
        tpl, bm, ls = slug[idx], F[:, 0], F[:, 1]
        ideal_n = dcg(np.sort(lab[pd.Series(tpl).drop_duplicates().index.to_numpy()])[::-1])
        cid_rank = np.arange(len(idx))  # worked is sorted by chunk_id, idx ascending
        top = np.lexsort((cid_rank, -s))[:K]
        stats.append({"distinct_scores_top5": len(np.unique(s[top])), "distinct_templates_top5": len(set(tpl[top])),
                      "tie_at_cut": bool(len(s) > K and s[np.lexsort((cid_rank, -s))][K - 1] ==
                                         s[np.lexsort((cid_rank, -s))][K])})
        r = {"best": ndcg_chunk(np.lexsort((-lab, -s)), lab), "worst": ndcg_chunk(np.lexsort((lab, -s)), lab)}
        for rule in RULES:
            o = rule_order(rule, s, cid_rank, bm, ls, tpl)
            r[f"{rule}|ndcg@5"] = ndcg_chunk(o, lab)
            r[f"{rule}|novel_ndcg@5"] = ndcg_novel(o, lab, tpl, ideal_n)
            rnd_c, rnd_n = [], []
            for _ in range(args.n_random):
                o = rule_order(rule, s, cid_rank, bm, ls, tpl, tie=rng.random(len(idx)))
                rnd_c.append(ndcg_chunk(o, lab)); rnd_n.append(ndcg_novel(o, lab, tpl, ideal_n))
            r[f"{rule}|random_ndcg@5"] = float(np.mean(rnd_c))
            r[f"{rule}|random_novel_ndcg@5"] = float(np.mean(rnd_n))
            r[f"{rule}|random_novel_min"] = float(np.min(rnd_n))
            r[f"{rule}|random_novel_max"] = float(np.max(rnd_n))
        rows.append(r)
    per = pd.DataFrame(rows)
    st = pd.DataFrame(stats)
    out = []
    for rule in RULES:
        out.append({"rule": rule, "ndcg@5": per[f"{rule}|ndcg@5"].mean(),
                    "ndcg@5_random_ties": per[f"{rule}|random_ndcg@5"].mean(),
                    "novel_ndcg@5": per[f"{rule}|novel_ndcg@5"].mean(),
                    "novel_ndcg@5_random_ties": per[f"{rule}|random_novel_ndcg@5"].mean(),
                    "novel_ndcg@5_tie_min": per[f"{rule}|random_novel_min"].mean(),
                    "novel_ndcg@5_tie_max": per[f"{rule}|random_novel_max"].mean()})
    res = pd.DataFrame(out)
    res.insert(1, "ndcg@5_ties_best", np.where(res["rule"] == "chunk_id", per["best"].mean(), np.nan))
    res.insert(2, "ndcg@5_ties_worst", np.where(res["rule"] == "chunk_id", per["worst"].mean(), np.nan))
    res["n_queries"] = len(per)
    best = res["novel_ndcg@5"].max()
    pick = next(r for r in RULES if res.loc[res["rule"] == r, "novel_ndcg@5"].iat[0] >= best - 0.005)
    choice = {"rule": pick, "selection": "max mean novel_ndcg@5 on held-out validation learners, simplest within 0.005",
              "n_queries": len(per), "model": "models/b3_ltr.txt",
              "ties_current_model": {k: float(v) for k, v in st.mean(numeric_only=True).items()}}
    res.round(4).to_csv(tables / "b3_ltr_ties.csv", index=False)
    (tables / "b3_ltr_ties_choice.json").write_text(json.dumps(choice, indent=2), encoding="utf-8")
    with pd.option_context("display.width", 220):
        print(res.round(4).to_string(index=False))
    print(json.dumps(choice, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
