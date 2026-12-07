"""Zip what the Kaggle LLM runs of P3-03 need, and unpack their outputs.

    python -m lmsrag.llm_eval.kaggle pack D:\\llm_eval_bundle.zip      # upload as a private Kaggle Dataset
    python -m lmsrag.llm_eval.kaggle unpack D:\\llm_runs.zip           # zip written by notebooks/kaggle/llm_eval.ipynb
    python -m lmsrag.llm_eval.kaggle pack D:\\bundle.zip --config llm_eval_adaptive_old   # another run config

With ``--config`` the bundle carries that config under the name ``configs/llm_eval.yaml`` (the name the notebook and
``run.py`` read), and ``unpack`` writes into that config's ``runs_dir``.

``pack`` takes the Python package (no artifacts), ``configs/``, the request set, corpus v2 (``corpus_chunks.jsonl``,
``exercise_bank_v2.jsonl``) and the retrieval runs already made. The P2-06 retrieval model and the Junyi interactions
its features read (35 MB) are added only when the C3 run ``retrieval_adaptive_ltr.csv`` is missing, since nothing
else reads them. ``unpack`` only writes files of ``run.runs_dir`` named like the run outputs
(``C1_seed0.jsonl``, ``C3_seed4.solve.jsonl``, ``retrieval_bge_ce.csv``, ``retrieval_manifest.json``).
"""
from __future__ import annotations

import argparse
import re
import zipfile
from pathlib import Path

from lmsrag.datasets.build import REPO, load_config
from lmsrag.llm_eval.run import load_run_config

OUTPUT_NAME = re.compile(r"(C[1-3]_seed\d+(\.(solve|judge|models))?\.jsonl|retrieval_[a-z_]+\.csv"
                         r"|retrieval_manifest\.json)")


def bundle_files(data_config: str = "configs/data.yaml", config: str = "llm_eval") -> list[Path]:
    cfg = load_config(REPO / data_config)
    out_root = REPO / cfg["output_dir"]
    run_cfg = load_run_config(config)
    files = [p for p in (REPO / "lmsrag").rglob("*.py") if "artifacts" not in p.parts and "__pycache__" not in p.parts]
    files += [p for p in (REPO / "configs").rglob("*") if p.is_file()]
    files += [REPO / "requirements.txt", run_cfg["requests"]]
    files += [REPO / "lmsrag" / "data" / "mappings" / name for name in ("skill_map_v1.csv",)]
    needed = [out_root / "corpus_chunks.jsonl", out_root / "exercise_bank_v2.jsonl"]
    runs = sorted(run_cfg["runs_dir"].glob("retrieval_*"))
    optional = list(runs)
    if not (run_cfg["runs_dir"] / "retrieval_adaptive_ltr.csv").is_file():  # only the C3 retrieval reads these
        optional += [out_root / "models" / "b3_ltr.txt", out_root / "interactions_junyi2015.parquet"]
    missing = [p for p in needed if not p.is_file()]
    if missing:
        raise SystemExit(f"corpus v2 is missing: {[str(p) for p in missing]} (python -m lmsrag.corpus.build_corpus)")
    return files + needed + [p for p in optional if p.is_file()]


def pack(dest: Path, data_config: str = "configs/data.yaml", config: str = "llm_eval") -> list[str]:
    names = []
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for path in bundle_files(data_config, config):
            name = path.relative_to(REPO).as_posix()
            if config != "llm_eval" and name == "configs/llm_eval.yaml":
                continue  # replaced by the chosen run config below
            z.write(path, "configs/llm_eval.yaml" if name == f"configs/{config}.yaml" else name)
            names.append(name)
    return names


def unpack(src: Path, config: str = "llm_eval") -> list[str]:
    runs_dir = load_run_config(config)["runs_dir"]
    rel_dir = runs_dir.resolve().relative_to(REPO.resolve()).as_posix()
    written = []
    with zipfile.ZipFile(src) as z:
        for info in z.infolist():
            if info.is_dir():
                continue
            parent, _, name = info.filename.rpartition("/")
            if parent.rstrip("/") not in ("", rel_dir) or not OUTPUT_NAME.fullmatch(name) or ".." in info.filename:
                raise SystemExit(f"unexpected file in {src.name}: {info.filename}")
            target = runs_dir / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(z.read(info))
            written.append(target.relative_to(REPO).as_posix())
    return written


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["pack", "unpack"])
    ap.add_argument("path", type=Path)
    ap.add_argument("--data-config", default="configs/data.yaml")
    ap.add_argument("--config", default="llm_eval", help="run config in configs/ (default llm_eval)")
    args = ap.parse_args(argv)
    names = (pack(args.path, args.data_config, args.config) if args.action == "pack"
             else unpack(args.path, args.config))
    print("\n".join(names))
    print(f"{len(names)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
