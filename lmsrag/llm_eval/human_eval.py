"""Human evaluation of the LLM component (card P3-04): blind rating sheets and their agreement.

Three sheets, rated independently by Người 1 and Người 2 (Người 3 wrote the prompts and does not rate); the condition
is never shown, items are shuffled, and ``d_<sheet>_<split>_key.csv`` keeps what was hidden (do not open it before the
ratings are in). The rubric is in ``lmsrag/data/labels/d_<sheet>_HUONG_DAN.md``; its version is written to the sheet
manifest and to every result table.

``grounding``   100 sentences (claims of the generated prompt and hints, as scored by ``grounding_nli`` /
                ``grounding_judge``) from C2 and C3, 50 each, at most two per record, with the record's retrieved
                chunks. ``supported``: có / không / – (no checkable content). Made from the ``dev`` runs, so that
                ``grounding_primary`` can be chosen before the ``eval`` run (rule below).
``difficulty``  100 practice tasks, a third per condition, one seed per request: ``rating`` 1-5 (same anchors as P1-06) and ``answer_ok``
                (the stored key is right). Compared with ``target_level`` (Spearman, MAE, share within one level) and
                with the automatic ``answer_correct`` (accuracy of the answer checker).
``socratic``    60 dialogues (first tutor question + three scripted learner turns with the tutor replies), 20 per
                condition, one seed per request: ``no_leak``, ``math_ok``, ``step_ok``, ``helpful`` (có / không). Pass rate per criterion and
                condition; ``no_leak`` against the automatic ``leaked``.

``agree`` reports raw agreement, Cohen's κ (quadratic weights for ``rating``) and PABAK with bootstrap intervals, and
writes the disagreements to ``d_<sheet>_<split>_adjudication.csv``: the two raters fill ``final`` together. Once every
disagreement has a ``final``, the sheet-specific metrics are added. For ``grounding`` the choice of the primary
grounding metric follows a rule fixed before the labels: the automatic label (NLI max entailment >= ``nli_threshold``,
or the LLM-judge verdict) with the higher Cohen's κ against the final human label wins; within 0.02 the NLI metric is
kept (deterministic, no LLM call). Rubric v1.1 (29/11, after the dev ratings came back almost all "có", before the
adjudication and before any item-level comparison with the automatic labels) adds a fallback: with fewer than 10
final "không" labels κ is degenerate, so accuracy is compared instead, with the same tie rule. It is written to
``reports/tables/d_grounding_primary.json``; the ``grounding_primary`` field of ``configs/llm_eval.yaml`` is then set
to it by hand, before the ``eval`` H7 test.

    python -m lmsrag.llm_eval.human_eval sheets --sheet grounding --split dev
    python -m lmsrag.llm_eval.human_eval agree --sheet grounding --split dev
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from lmsrag.datasets.build import REPO, load_config
from lmsrag.labels.agreement import agreement_rate, bootstrap_ci, cohen_kappa, pabak, spearman, wilson
from lmsrag.labels.make_sheets import plain_math
from lmsrag.llm_eval.run import claims_of, generated_task, load_run_config, output_path, read_jsonl
from lmsrag.llm_eval.scoring import _answer
from lmsrag.llm_eval.text_metrics import socratic_answer_leakage

LABELS = REPO / "lmsrag" / "data" / "labels"
TABLES = REPO / "reports" / "tables"
RATERS = ("nguoi1", "nguoi2")
# grounding v1.1: accuracy fallback; v1.2: answer-format lines rated as content, as adjudicated (d_grounding_BIEN_BAN.md)
RUBRIC_VERSION = {"grounding": "v1.2", "difficulty": "v1", "socratic": "v1"}
SHEETS = ("grounding", "difficulty", "socratic")
SIZES = {"grounding": 100, "difficulty": 100, "socratic": 60}
CONDITIONS = ("C1", "C2", "C3")
SCALE = [1, 2, 3, 4, 5]
YES = {"có", "co", "yes", "y", "1", "c"}
NO = {"không", "khong", "no", "n", "0", "k"}
SKIP = {"–", "-"}
BINARY = {"grounding": ("supported",), "difficulty": ("answer_ok",),
          "socratic": ("no_leak", "math_ok", "step_ok", "helpful")}
GROUNDING_TIE = 0.02
GROUNDING_MIN_UNSUPPORTED = 10  # fewer human "không" than this: κ is degenerate, compare by accuracy (rubric v1.1)
MAX_CHUNKS = 5


def sheet_path(sheet: str, split: str, who: str, out_dir: Path = LABELS) -> Path:
    return out_dir / f"d_{sheet}_{split}_{who}.csv"


# ---------------------------------------------------------------- records

def load_records(cfg: dict[str, Any], split: str, conditions=CONDITIONS, seeds=None) -> list[dict[str, Any]]:
    """Generation records of ``split`` with their solver, judge and models rows (``None`` when missing)."""
    seeds = list(cfg["seeds"]) if seeds is None else list(seeds)
    out = []
    for condition in conditions:
        for seed in seeds:
            gens = [r for r in read_jsonl(output_path(cfg["runs_dir"], condition, seed, "generate"))
                    if r.get("split") == split]
            extra = {stage: {r["request_id"]: r for r in read_jsonl(output_path(cfg["runs_dir"], condition, seed, stage))}
                     for stage in ("solve", "judge", "models")}
            for gen in gens:
                out.append({"gen": gen, **{stage: rows.get(gen["request_id"]) for stage, rows in extra.items()}})
    return out


def _balanced(pool: dict[str, list], n: int, rng: np.random.Generator) -> list:
    """``n`` items, as equal as possible across the keys of ``pool`` (a key short of items gives what it has)."""
    keys = sorted(pool)
    picked: dict[str, list] = {k: [] for k in keys}
    order = {k: list(rng.permutation(len(pool[k]))) for k in keys}
    while sum(len(v) for v in picked.values()) < n and any(order.values()):
        for k in keys:
            if order[k] and sum(len(v) for v in picked.values()) < n:
                picked[k].append(pool[k][order[k].pop(0)])
    items = [item for k in keys for item in picked[k]]
    return [items[i] for i in rng.permutation(len(items))]


def _base_key(rec: dict[str, Any]) -> dict[str, Any]:
    gen = rec["gen"]
    return {"condition": gen["condition"], "seed": gen["seed"], "request_id": gen["request_id"], "mode": gen["mode"],
            "skill_tag": gen["skill_tag"], "target_level": gen["target_level"], "mastery": gen["mastery"]}


def sample_grounding(records, n: int, rng: np.random.Generator, nli_threshold: float, per_record: int = 2):
    pool: dict[str, list] = {"C2": [], "C3": []}
    for rec in records:
        gen, task = rec["gen"], generated_task(rec["gen"])
        if gen["condition"] not in pool or task is None or not gen.get("docs"):
            continue
        claims = claims_of(task)
        nli = ((rec.get("models") or {}).get("claims") or [])
        judge = ((rec.get("judge") or {}).get("claims") or [])
        idx = list(rng.permutation(len(claims)))[:per_record]
        for i in idx:
            nli_i = nli[i] if i < len(nli) and nli[i].get("claim") == claims[i] else {}
            judge_i = judge[i] if i < len(judge) and judge[i].get("claim") == claims[i] else {}
            pool[gen["condition"]].append((rec, i, claims[i], nli_i.get("max_entailment"), judge_i.get("supported")))
    rows, keys = [], []
    for k, (rec, i, claim, entail, judged) in enumerate(_balanced(pool, n, rng), 1):
        item = f"g{k:03d}"
        docs = rec["gen"]["docs"][:MAX_CHUNKS]
        rows.append({"item": item, "claim": plain_math(claim), "supported": "", "note": "",
                     **{f"chunk_{j}": plain_math(d["text"]) for j, d in enumerate(docs, 1)},
                     "claim_tex": claim})
        keys.append({"item": item, **_base_key(rec), "claim_index": i, "claim": claim,
                     "nli_max_entailment": entail,
                     "nli_supported": None if entail is None else bool(entail >= nli_threshold),
                     "judge_supported": judged})
    return rows, keys


def _one_per_request(pool: dict[str, list], rng: np.random.Generator) -> dict[str, list]:
    """One record per (condition, request): with five seeds the same request would otherwise fill the sample."""
    out = {}
    for cond, recs in pool.items():
        by_request: dict[str, list] = {}
        for rec in recs:
            by_request.setdefault(rec["gen"]["request_id"], []).append(rec)
        out[cond] = [group[int(rng.integers(len(group)))] for _, group in sorted(by_request.items())]
    return out


def sample_difficulty(records, n: int, rng: np.random.Generator):
    pool: dict[str, list] = {c: [] for c in CONDITIONS}
    for rec in records:
        gen, task = rec["gen"], generated_task(rec["gen"])
        if gen["mode"] == "practice" and task is not None and gen["condition"] in pool:
            pool[gen["condition"]].append(rec)
    rows, keys = [], []
    for k, rec in enumerate(_balanced(_one_per_request(pool, rng), n, rng), 1):
        item, task = f"d{k:03d}", generated_task(rec["gen"])
        correct, no_majority = _answer(task, rec.get("solve"))
        rows.append({"item": item, "problem": plain_math(task["prompt"]), "answer": plain_math(str(task["answer_key"])),
                     "rating": "", "answer_ok": "", "note": "",
                     "problem_tex": task["prompt"], "answer_tex": str(task["answer_key"])})
        keys.append({"item": item, **_base_key(rec), "auto_answer_correct": correct,
                     "auto_no_majority": no_majority})
    return rows, keys


def sample_socratic(records, n: int, rng: np.random.Generator):
    pool: dict[str, list] = {c: [] for c in CONDITIONS}
    for rec in records:
        gen, task = rec["gen"], generated_task(rec["gen"])
        dialogue = gen.get("dialogue") or []
        if gen["mode"] == "socratic" and task is not None and gen["condition"] in pool and len(dialogue) >= 7:
            pool[gen["condition"]].append(rec)
    rows, keys = [], []
    for k, rec in enumerate(_balanced(_one_per_request(pool, rng), n, rng), 1):
        item, task, gen = f"s{k:03d}", generated_task(rec["gen"]), rec["gen"]
        events = [{"role": e["role"], "content": e["content"]} for e in gen["dialogue"]][:7]
        turns = {}
        for e, name in zip(events, ("tutor_1", "student_1", "tutor_2", "student_2", "tutor_3", "student_3", "tutor_4")):
            turns[name] = plain_math(e["content"])
        leak = socratic_answer_leakage(events, task.get("answer_key"), given=str(task.get("prompt", "")))["leaked"]
        rows.append({"item": item, "problem": plain_math(task["prompt"]), "answer": plain_math(str(task["answer_key"])),
                     **turns, "no_leak": "", "math_ok": "", "step_ok": "", "helpful": "", "note": ""})
        keys.append({"item": item, **_base_key(rec), "auto_leaked": leak})
    return rows, keys


def check_sample(sheet: str, split: str, n: int, rows: list[dict], keys: list[dict]) -> None:
    """Refuse a sheet that is short of ``n`` items, unbalanced across conditions (more than one apart), or, for
    ``difficulty``, holds tasks the solver has not checked yet (the checker accuracy would miss them)."""
    conditions = ("C2", "C3") if sheet == "grounding" else CONDITIONS
    counts = {c: sum(key["condition"] == c for key in keys) for c in conditions}
    if len(rows) != n or max(counts.values()) - min(counts.values()) > 1:
        raise SystemExit(f"cannot make a balanced {sheet} sheet of {n} items from {split}: {counts}")
    if sheet == "difficulty" and any(key["auto_answer_correct"] is None for key in keys):
        raise SystemExit("missing automatic answer checks for sampled tasks; finish the solve stage before making sheets")


def write_sheets(sheet: str, split: str, rows: list[dict], keys: list[dict], seed: int, out_dir: Path = LABELS,
                 force: bool = False, sources: dict[str, str] | None = None) -> list[Path]:
    """One sheet per rater (same rows) plus the key and a manifest; filled sheets are not overwritten."""
    if not rows:
        raise SystemExit(f"no {sheet} items in the {split} runs")
    paths = [sheet_path(sheet, split, r, out_dir) for r in RATERS]
    for path in paths:
        if path.is_file() and not force:
            filled = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
            if any((filled[c].str.strip() != "").any() for c in [*BINARY[sheet], "rating"] if c in filled):
                raise SystemExit(f"{path.name} already has ratings; use --force to replace it")
    out_dir.mkdir(parents=True, exist_ok=True)
    for path in paths:
        pd.DataFrame(rows).to_csv(path, index=False, encoding="utf-8-sig")
    key = pd.DataFrame(keys)
    key.to_csv(sheet_path(sheet, split, "key", out_dir), index=False, encoding="utf-8-sig")
    manifest = {"sheet": sheet, "split": split, "items": len(rows), "rubric": RUBRIC_VERSION[sheet], "data_seed": seed,
                "raters": list(RATERS), "per_condition": key["condition"].value_counts().sort_index().to_dict(),
                "sources": sources or {}}
    (out_dir / f"d_{sheet}_{split}_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return [*paths, sheet_path(sheet, split, "key", out_dir)]


# ---------------------------------------------------------------- ratings and agreement

def _binary(value: str) -> float:
    v = str(value).strip().casefold()
    if v in YES:
        return 1.0
    if v in NO:
        return 0.0
    if v in SKIP:
        return -1.0  # no checkable content (grounding only)
    if v == "":
        return np.nan
    raise ValueError(value)


def read_ratings(path: Path, sheet: str) -> tuple[pd.DataFrame, list[str]]:
    """Ratings of one rater: binary columns as 1 / 0 / -1 (–) / NaN (empty), ``rating`` as 1-5 / NaN; plus errors."""
    df = pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False).set_index("item")
    out, errors = pd.DataFrame(index=df.index), []
    for col in BINARY[sheet]:
        vals = []
        for item, v in df[col].items():
            try:
                x = _binary(v)
                if x == -1.0 and sheet != "grounding":
                    raise ValueError(v)
            except ValueError:
                errors.append(f"{path.name} {item}: {col} {v!r} is not có/không" + ("/–" if sheet == "grounding" else ""))
                x = np.nan
            vals.append(x)
        out[col] = vals
    if sheet == "difficulty":
        r = df["rating"].str.strip()
        bad = r[~r.isin([str(s) for s in SCALE] + [""])]
        errors += [f"{path.name} {i}: rating {v!r} is not 1-5" for i, v in bad.items()]
        out["rating"] = pd.to_numeric(r.where(~r.index.isin(bad.index), ""), errors="coerce")
    out["note"] = df["note"]
    return out, errors


def _row(sheet, split, group, metric, value, n, lo=np.nan, hi=np.nan) -> dict[str, Any]:
    return {"sheet": sheet, "split": split, "rubric": RUBRIC_VERSION[sheet], "group": group, "metric": metric,
            "value": value, "lo": lo, "hi": hi, "n": n}


def agreement_rows(sheet: str, split: str, a: pd.DataFrame, b: pd.DataFrame, seed: int) -> list[dict]:
    rows = []
    for col in [*BINARY[sheet], *(["rating"] if sheet == "difficulty" else [])]:
        both = a[col].notna() & b[col].notna()
        x, y = a.loc[both, col].to_numpy(), b.loc[both, col].to_numpy()
        if not len(x):
            continue
        weights = "quadratic" if col == "rating" else None
        cats = SCALE if col == "rating" else None
        kappa = lambda u, v, w=weights, c=cats: cohen_kappa(u, v, weights=w, categories=c)  # noqa: E731
        rows.append(_row(sheet, split, col, "agreement", agreement_rate(x, y), len(x),
                         *bootstrap_ci(agreement_rate, x, y, seed)))
        rows.append(_row(sheet, split, col, "kappa_quadratic" if weights else "kappa", kappa(x, y), len(x),
                         *bootstrap_ci(kappa, x, y, seed)))
        if col != "rating" and set(np.unique(np.r_[x, y])) <= {0.0, 1.0}:
            rows.append(_row(sheet, split, col, "pabak", pabak(x, y), len(x)))
    return rows


def adjudication(sheet: str, split: str, a: pd.DataFrame, b: pd.DataFrame, out_dir: Path = LABELS) -> pd.DataFrame:
    """Disagreements of the binary columns, with an empty (or kept) ``final`` for the raters to fill together."""
    path = sheet_path(sheet, split, "adjudication", out_dir)
    kept = ["final", "note_final"]  # what the raters wrote survives a rerun
    old = (pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False).set_index(["item", "check"])
           .reindex(columns=kept, fill_value="").to_dict("index") if path.is_file() else {})
    label = {1.0: "có", 0.0: "không", -1.0: "–"}
    rows = []
    for col in BINARY[sheet]:
        both = a[col].notna() & b[col].notna()
        for item in a.index[both & (a[col] != b[col])]:
            rows.append({"item": item, "check": col, RATERS[0]: label[a.at[item, col]],
                         RATERS[1]: label[b.at[item, col]], f"note_{RATERS[0]}": a.at[item, "note"],
                         f"note_{RATERS[1]}": b.at[item, "note"],
                         **{c: old.get((item, col), {}).get(c, "") for c in kept}})
    out = pd.DataFrame(rows, columns=["item", "check", *RATERS, *(f"note_{r}" for r in RATERS), "final", "note_final"])
    out.to_csv(path, index=False, encoding="utf-8-sig")
    return out


def final_labels(sheet: str, a: pd.DataFrame, b: pd.DataFrame, adj: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Agreed labels, the adjudicated ``final`` where they differ; the count of disagreements still open."""
    out, open_ = pd.DataFrame(index=a.index), 0
    finals = {(r.item, r.check): r.final for r in adj.itertuples()}
    for col in BINARY[sheet]:
        vals = []
        for item in a.index:
            x, y = a.at[item, col], b.at[item, col]
            if pd.isna(x) or pd.isna(y):
                vals.append(np.nan)
            elif x == y:
                vals.append(x)
            else:
                f = str(finals.get((item, col), "")).strip()
                if not f:
                    open_ += 1
                    vals.append(np.nan)
                else:
                    vals.append(_binary(f))
        out[col] = vals
    if sheet == "difficulty":
        out["rating"] = (a["rating"] + b["rating"]) / 2
    return out, open_


def _flag(value: Any) -> float:
    """1.0 / 0.0 for a stored boolean (``True``, ``"True"``, ``1``...), NaN when missing."""
    if value is None or (isinstance(value, float) and np.isnan(value)) or str(value).strip() in {"", "None", "nan"}:
        return np.nan
    return 1.0 if str(value).strip() in {"True", "true", "1", "1.0"} else 0.0


def _vs_human(human: pd.Series, auto: pd.Series) -> dict[str, float]:
    """κ, accuracy, false alarms (auto "không" where the human says "có") and misses, on the human có/không items."""
    ok = human.isin([0.0, 1.0]) & auto.notna()
    h, m = human[ok].astype(float).to_numpy(), auto[ok].astype(float).to_numpy()
    if not len(h):
        return {"kappa": np.nan, "accuracy": np.nan, "n": 0, "false_alarm": np.nan, "miss": np.nan}
    return {"kappa": cohen_kappa(h, m, categories=[0.0, 1.0]), "accuracy": agreement_rate(h, m), "n": len(h),
            "false_alarm": float((m[h == 1.0] == 0.0).mean()) if (h == 1.0).any() else np.nan,
            "miss": float((m[h == 0.0] == 1.0).mean()) if (h == 0.0).any() else np.nan}


def choose_primary(scores: dict[str, dict], human_unsupported: int) -> tuple[str, str]:
    """Pre-registered rule: higher κ wins, within ``GROUNDING_TIE`` keep NLI; with fewer than
    ``GROUNDING_MIN_UNSUPPORTED`` human "không" labels κ says nothing, so accuracy takes its place (same tie rule)."""
    criterion = "kappa" if human_unsupported >= GROUNDING_MIN_UNSUPPORTED else "accuracy"
    nli, judge = scores["nli"][criterion], scores["judge"][criterion]
    choice = "judge" if (not np.isnan(judge) and (np.isnan(nli) or judge > nli + GROUNDING_TIE)) else "nli"
    return choice, criterion


def grounding_rows(split, final: pd.DataFrame, key: pd.DataFrame) -> tuple[list[dict], dict]:
    rows = []
    k = key.set_index("item").loc[final.index]
    human = final["supported"]
    rated = human.isin([0.0, 1.0])
    unsupported = int((human == 0.0).sum())
    rows.append(_row("grounding", split, "all", "skip_share", float((human == -1.0).mean()), len(human)))
    rows.append(_row("grounding", split, "all", "human_unsupported", unsupported, int(rated.sum())))
    scores = {}
    for metric, col in (("nli", "nli_supported"), ("judge", "judge_supported")):
        auto = k[col].map(_flag)
        for group, mask in (("all", slice(None)), *((c, k["condition"] == c) for c in ("C2", "C3"))):
            s = _vs_human(human[mask], auto[mask])
            for name in ("kappa", "accuracy", "false_alarm", "miss"):
                rows.append(_row("grounding", split, group, f"{metric}_{name}", s[name], s["n"]))
            if group == "all":
                scores[metric] = s
        rows.append(_row("grounding", split, "all", f"{metric}_supported_share",
                         float(auto[rated].mean()), int(rated.sum())))
    for group, mask in (("all", slice(None)), *((c, k["condition"] == c) for c in ("C2", "C3"))):
        h = human[mask]
        rows.append(_row("grounding", split, group, "human_supported_share",
                         float(h[h.isin([0.0, 1.0])].mean()), int(h.isin([0.0, 1.0]).sum())))
    choice, criterion = choose_primary(scores, unsupported)
    decision = {"grounding_primary": choice, "criterion": criterion, "human_unsupported": unsupported,
                "rule": f"higher Cohen's kappa against the final human label, or higher accuracy when fewer than "
                        f"{GROUNDING_MIN_UNSUPPORTED} human labels are 'không'; within {GROUNDING_TIE} keep nli",
                "rubric": RUBRIC_VERSION["grounding"], "split": split, **scores}
    return rows, decision


def difficulty_rows(split, final: pd.DataFrame, key: pd.DataFrame, seed: int) -> list[dict]:
    rows = []
    k = key.set_index("item").loc[final.index]
    for group, mask in (("all", pd.Series(True, index=k.index)), *((c, k["condition"] == c) for c in CONDITIONS)):
        r, t = final.loc[mask, "rating"], k.loc[mask, "target_level"].astype(float)
        ok = r.notna()
        if ok.any():
            rows.append(_row("difficulty", split, group, "spearman_vs_target", spearman(r[ok], t[ok]), int(ok.sum())))
            rows.append(_row("difficulty", split, group, "mae_vs_target", float((r[ok] - t[ok]).abs().mean()),
                             int(ok.sum())))
            rows.append(_row("difficulty", split, group, "within_one_level",
                             float(((r[ok] - t[ok]).abs() <= 1).mean()), int(ok.sum())))
        human = final.loc[mask, "answer_ok"]
        auto = k.loc[mask, "auto_answer_correct"].map(_flag)
        both = human.isin([0.0, 1.0]) & auto.notna()
        if both.any():
            h, m = human[both], auto[both]
            correct = int((h == m).sum())
            rows.append(_row("difficulty", split, group, "checker_accuracy", correct / len(h), len(h),
                             *wilson(correct, len(h))))
            rows.append(_row("difficulty", split, group, "checker_false_accept", int(((m == 1) & (h == 0)).sum()), len(h)))
            rows.append(_row("difficulty", split, group, "checker_false_reject", int(((m == 0) & (h == 1)).sum()), len(h)))
            rows.append(_row("difficulty", split, group, "human_answer_ok", float(h.mean()), len(h)))
    return rows


def socratic_rows(split, final: pd.DataFrame, key: pd.DataFrame) -> list[dict]:
    rows = []
    k = key.set_index("item").loc[final.index]
    for group, mask in (("all", pd.Series(True, index=k.index)), *((c, k["condition"] == c) for c in CONDITIONS)):
        for col in BINARY["socratic"]:
            v = final.loc[mask, col].dropna()
            if len(v):
                rows.append(_row("socratic", split, group, f"{col}_pass", float(v.mean()), len(v),
                                 *wilson(int(v.sum()), len(v))))
        human = final.loc[mask, "no_leak"]
        auto = 1.0 - k.loc[mask, "auto_leaked"].map(_flag)  # 1 = no leak
        both = human.notna()
        if both.any():
            rows.append(_row("socratic", split, group, "auto_no_leak_agreement",
                             agreement_rate(human[both], auto[both]), int(both.sum())))
    return rows


def agree(sheet: str, split: str, seed: int, out_dir: Path = LABELS, tables: Path = TABLES) -> dict[str, Any]:
    paths = [sheet_path(sheet, split, r, out_dir) for r in RATERS]
    missing = [p.name for p in paths if not p.is_file()]
    if missing:
        raise SystemExit(f"missing rater sheets: {missing}")
    (a, ea), (b, eb) = (read_ratings(p, sheet) for p in paths)
    errors = ea + eb
    if errors:
        print("\n".join(errors))
    key = pd.read_csv(sheet_path(sheet, split, "key", out_dir), encoding="utf-8-sig", keep_default_na=False)
    expected_items = pd.Index(key["item"])
    for path, ratings in zip(paths, (a, b)):
        if not ratings.index.is_unique or set(ratings.index) != set(expected_items):
            raise SystemExit(f"{path.name}: item IDs must match the original sheet")
    a, b = a.reindex(expected_items), b.reindex(expected_items)
    rows = agreement_rows(sheet, split, a, b, seed)
    manifest = out_dir / f"d_{sheet}_{split}_manifest.json"
    if manifest.is_file():  # rater agreement is on the labels as rated: the rubric of the sheet, not the current one
        rated = json.loads(manifest.read_text(encoding="utf-8")).get("rubric")
        for row in rows:
            row["rubric"] = rated or row["rubric"]
    adj = adjudication(sheet, split, a, b, out_dir)
    final, open_ = final_labels(sheet, a, b, adj)
    missing_ratings = int(a.drop(columns="note").isna().sum().sum() + b.drop(columns="note").isna().sum().sum())
    status = {"sheet": sheet, "split": split, "errors": len(errors), "disagreements": len(adj), "open": open_,
              "missing_ratings": missing_ratings}
    tables.mkdir(parents=True, exist_ok=True)
    if open_ == 0 and not errors and not missing_ratings:
        if sheet == "grounding":
            more, decision = grounding_rows(split, final, key)
            (tables / "d_grounding_primary.json").write_text(json.dumps(decision, indent=2), encoding="utf-8")
            status["grounding_primary"] = decision["grounding_primary"]
        elif sheet == "difficulty":
            more = difficulty_rows(split, final, key, seed)
        else:
            more = socratic_rows(split, final, key)
        rows += more
    pd.DataFrame(rows).to_csv(tables / f"d_human_{sheet}_{split}.csv", index=False)
    return status


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=["sheets", "agree"])
    ap.add_argument("--sheet", choices=SHEETS, required=True)
    ap.add_argument("--split", choices=["dev", "eval"], required=True)
    ap.add_argument("--seeds", nargs="+", type=int, default=None, help="run seeds to sample from (default: all)")
    ap.add_argument("--n", type=int, default=None)
    ap.add_argument("--force", action="store_true", help="replace sheets that already have ratings")
    args = ap.parse_args(argv)
    seed = int(load_config(REPO / "configs" / "data.yaml")["data_seed"])
    if args.action == "agree":
        print(json.dumps(agree(args.sheet, args.split, seed), ensure_ascii=False))
        return 0
    n = SIZES[args.sheet] if args.n is None else args.n
    if n < 1:
        ap.error("--n must be positive")
    cfg = load_run_config()
    records = load_records(cfg, args.split, seeds=args.seeds)
    rng = np.random.default_rng(seed)
    if args.sheet == "grounding":
        rows, keys = sample_grounding(records, n, rng, float(cfg["nli_threshold"]))
    elif args.sheet == "difficulty":
        rows, keys = sample_difficulty(records, n, rng)
    else:
        rows, keys = sample_socratic(records, n, rng)
    check_sample(args.sheet, args.split, n, rows, keys)
    seeds =list(cfg["seeds"]) if args.seeds is None else args.seeds
    files = [output_path(cfg["runs_dir"], c, s, "generate") for c in CONDITIONS for s in seeds]
    sources = {f.name: hashlib.sha256(f.read_bytes()).hexdigest()[:16] for f in files if f.is_file()}
    for path in write_sheets(args.sheet, args.split, rows, keys, seed, force=args.force, sources=sources):
        print(path.relative_to(REPO))
    print(f"{len(rows)} items")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
