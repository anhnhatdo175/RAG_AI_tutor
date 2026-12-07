"""Retrieval runs of the LLM requests for conditions C2 and C3 (card P3-03).

The requests of P3-02 are turned into the query table of the gold set (``query_id`` = ``request_id``, the same
``TEMPLATE`` sentence with the request's mastery and target level), so the retrieval systems run exactly as in their
own evaluation:

``bge_ce``        C2, Traditional RAG of P2-02 (``lmsrag.retrieval.pool_runs.run_dense``);
``adaptive_ltr``  C3, the learning-to-rank retriever of P2-06 (``lmsrag.retrieval.ltr``): features of
                  ``ltr.Featurizer`` scored by the saved model ``<output_dir>/models/b3_ltr.txt`` and ordered by
                  ``ltr.top_run`` (``ltr.template_order``: one chunk per Khan template before any second chunk,
                  the rule P2-06 chose on validation for score ties). After Mốc B the final model of P2-06
                  replaces this file; nothing else changes.
``adaptive_old``  C3 of the configuration chosen after the gold evaluation (07/12/2026, ``configs/llm_eval_adaptive_old.yaml``):
                  the Adaptive-Linear formula of ``lmsrag.retrieval.pool_runs`` without the CF term, exactly the run
                  scored on the gold set and the retriever of the v2 service.

Output: ``<runs_dir>/retrieval_<system>.csv`` (``query_id, chunk_id, rank, score``, the P2-02 format) and
``<runs_dir>/retrieval_manifest.json`` (model, corpus hash, seconds per query).

    python -m lmsrag.llm_eval.retrieval_runs --systems bge_ce adaptive_ltr
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path
from typing import Any

import pandas as pd

from lmsrag import settings
from lmsrag.datasets.build import REPO, load_config
from lmsrag.labels.gold_queries import TEMPLATE
from lmsrag.layer3_retrieval.query import QueryRewriter

SYSTEMS = ("bge_ce", "adaptive_ltr", "adaptive_old")


def read_requests(path: Path) -> list[dict[str, Any]]:
    with Path(path).open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def requests_to_queries(requests: list[dict[str, Any]]) -> pd.DataFrame:
    """Gold-format query table of the requests."""
    rows = []
    for request in requests:
        name = request["skill_tag"].replace("-", " ")
        rows.append({
            "query_id": request["request_id"],
            "skill_tag": request["skill_tag"],
            "skill_name": name,
            "mastery": float(request["mastery"]),
            "target_level": int(request["target_level"]),
            "query": TEMPLATE.format(mastery=request["mastery"], skill=name, level=request["target_level"]),
        })
    return pd.DataFrame(rows)


def read_runs(runs_dir: Path, retrieval_cfg: dict[str, Any]) -> dict[str, dict[str, list[str]]]:
    """``{condition: {request_id: [chunk_id, ...]}}`` for the conditions that use retrieval."""
    out: dict[str, dict[str, list[str]]] = {}
    for condition in ("C2", "C3"):
        path = Path(runs_dir) / f"retrieval_{retrieval_cfg[condition]}.csv"
        if not path.is_file():
            continue
        run = pd.read_csv(path, dtype={"query_id": str, "chunk_id": str}).sort_values(["query_id", "rank"])
        out[condition] = {qid: group["chunk_id"].tolist() for qid, group in run.groupby("query_id", sort=False)}
    return out


def run_adaptive_ltr(queries, worked, chunks, cand, texts, out_root: Path, tables: Path, seed: int,
                     depth: int) -> pd.DataFrame:
    import lightgbm as lgb

    from lmsrag.retrieval import ltr

    model_path = out_root / "models" / "b3_ltr.txt"
    if not model_path.is_file():
        raise SystemExit(f"adaptive_ltr needs the P2-06 model {model_path} (python -m lmsrag.retrieval.ltr)")
    booster = lgb.Booster(model_file=str(model_path))
    junyi = pd.read_parquet(out_root / "interactions_junyi2015.parquet")
    featurizer = ltr.Featurizer(chunks, worked, junyi[junyi["split"] == "history"], seed)
    frames = []
    for q in queries.itertuples():
        idx = cand[q.query_id]
        scores = booster.predict(featurizer(q.query, float(q.mastery), int(q.target_level), idx))
        frames.append(ltr.top_run(q.query_id, worked, idx, scores, depth))
    return pd.concat(frames, ignore_index=True)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--config", default="llm_eval")
    ap.add_argument("--data-config", default="configs/data.yaml")
    ap.add_argument("--systems", nargs="+", choices=SYSTEMS, default=["bge_ce", "adaptive_ltr"])
    args = ap.parse_args(argv)
    run_cfg = settings.load(args.config)["run"]
    data_cfg = load_config(REPO / args.data_config)
    seed = int(data_cfg["data_seed"])
    out_root = REPO / data_cfg["output_dir"]
    tables = REPO / data_cfg.get("tables_dir", "reports/tables")
    runs_dir = REPO / run_cfg["runs_dir"]
    runs_dir.mkdir(parents=True, exist_ok=True)
    depth, candidate_k = int(run_cfg["retrieval"]["depth"]), int(run_cfg["retrieval"]["candidate_k"])

    from lmsrag.retrieval import pool_runs as P

    queries = requests_to_queries(read_requests(REPO / run_cfg["requests"]))
    corpus_path = out_root / "corpus_chunks.jsonl"
    chunks = pd.read_json(corpus_path, lines=True, dtype={"chunk_id": str})
    worked = chunks[chunks["content_type"] == "worked_example"].sort_values("chunk_id").reset_index(drop=True)
    cand = P.candidates(queries, worked)
    empty = [q for q, i in cand.items() if not len(i)]
    if empty:
        raise SystemExit(f"{len(empty)} requests have no worked example of their skill: {empty[:5]}")
    rewriter = QueryRewriter()
    texts = {q.query_id: rewriter.rewrite(q.query) for q in queries.itertuples()}
    sha = hashlib.sha256(corpus_path.read_bytes()).hexdigest()[:16]
    manifest_path = runs_dir / "retrieval_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    for system in args.systems:
        started = time.perf_counter()
        if system in ("bge_ce", "adaptive_old"):
            run = P.run_dense(queries, worked, cand, texts, depth, candidate_k, [system])[system]
            model = {"encoder": P.BGE_MODEL, "reranker": P.CE_MODEL, "candidate_k": candidate_k}
            if system == "adaptive_old":
                from lmsrag import config as lmsrag_config
                model |= {"beta": lmsrag_config.RAG_PROFILE_WEIGHT, "cf": "none",
                          "profile": "BGE centroid of the skill's worked examples"}
        else:
            run = run_adaptive_ltr(queries, worked, chunks, cand, texts, out_root, tables, seed, depth)
            model = {"ltr_model": "models/b3_ltr.txt", "order": "ltr.template_order"}
        seconds = time.perf_counter() - started
        P.check_run(run, queries, worked, cand, depth)
        run.to_csv(runs_dir / f"retrieval_{system}.csv", index=False)
        manifest[system] = {**model, "queries": int(run["query_id"].nunique()), "depth": depth,
                            "corpus_sha256_16": sha, "seconds_per_query": round(seconds / len(queries), 4)}
        print(f"{system}: {len(run)} rows, {seconds:.0f} s")
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
