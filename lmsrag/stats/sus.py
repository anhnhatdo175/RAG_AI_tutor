"""SUS score and the five own questions of the user survey (card P3-07, mục 3.6).

Input: one CSV row per respondent, anonymous code only (no name, no email, no Moodle id):

    respondent,sus1,...,sus10,q1,...,q5,comment

``sus1``–``sus10`` and ``q1``–``q5`` are answers on a 1–5 scale (1 = hoàn toàn không đồng ý, 5 = hoàn toàn đồng ý);
``comment`` is optional free text and is not scored. SUS per respondent (Brooke, 1996): odd items give ``x - 1``,
even items give ``5 - x``, the sum times 2.5, so 0–100. The report gives n, mean, standard deviation, the 95%
t interval and a 95% percentile bootstrap interval (10,000 resamples, seed 2026). A row with a missing or
out-of-range SUS answer is dropped and counted; the survey is a small convenience sample and the report says so.

    python -m lmsrag.stats.sus ket_qua_khao_sat.csv            # prints a Markdown summary
    python -m lmsrag.stats.sus ket_qua_khao_sat.csv --json out.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

SUS_ITEMS = [f"sus{i}" for i in range(1, 11)]
OWN_ITEMS = [f"q{i}" for i in range(1, 6)]
OWN_QUESTIONS = {
    "q1": "Bài được giao vừa sức với tôi",
    "q2": "Lý do giao bài dễ hiểu",
    "q3": "Gợi ý Socratic giúp tôi tự tìm ra cách giải",
    "q4": "Tài liệu trích dẫn giúp tôi hiểu bài",
    "q5": "Hồ sơ năng lực phản ánh đúng mức của tôi",
}
SEED = 2026
RESAMPLES = 10_000


def _valid_scale(values: pd.Series) -> pd.Series:
    numeric = pd.to_numeric(values, errors="coerce")
    return numeric.where(numeric.isin([1, 2, 3, 4, 5]))


def sus_scores(frame: pd.DataFrame) -> tuple[pd.Series, int]:
    """SUS of every complete row and the number of rows dropped for a missing or out-of-range answer."""
    missing = [column for column in SUS_ITEMS if column not in frame.columns]
    if missing:
        raise ValueError("Missing SUS columns: " + ", ".join(missing))
    answers = frame[SUS_ITEMS].apply(_valid_scale)
    complete = answers.notna().all(axis=1)
    answers = answers[complete]
    odd = answers[SUS_ITEMS[0::2]].sub(1).sum(axis=1)
    even = (5 - answers[SUS_ITEMS[1::2]]).sum(axis=1)
    return ((odd + even) * 2.5).astype("float64"), int((~complete).sum())


def mean_interval(values: np.ndarray, seed: int = SEED, resamples: int = RESAMPLES) -> dict[str, float | int | None]:
    values = np.asarray(values, dtype="float64")
    n = len(values)
    if n == 0:
        raise ValueError("No complete responses")
    mean = float(values.mean())
    out: dict[str, float | int | None] = {"n": n, "mean": round(mean, 2)}
    if n < 2:
        out.update(sd=None, t_ci=None, bootstrap_ci=None)
        return out
    sd = float(values.std(ddof=1))
    half = float(stats.t.ppf(0.975, n - 1) * sd / np.sqrt(n))
    rng = np.random.default_rng(seed)
    means = values[rng.integers(0, n, size=(resamples, n))].mean(axis=1)
    out.update(
        sd=round(sd, 2),
        t_ci=[round(mean - half, 2), round(mean + half, 2)],
        bootstrap_ci=[round(float(np.percentile(means, 2.5)), 2), round(float(np.percentile(means, 97.5)), 2)],
    )
    return out


def summarise(frame: pd.DataFrame) -> dict[str, object]:
    if "respondent" in frame.columns and frame["respondent"].duplicated().any():
        raise ValueError("Duplicate respondent codes")
    scores, dropped = sus_scores(frame)
    result: dict[str, object] = {"rows": int(len(frame)), "dropped": dropped, "sus": mean_interval(scores.to_numpy())}
    own = {}
    for item in OWN_ITEMS:
        if item not in frame.columns:
            continue
        answers = _valid_scale(frame[item]).dropna()
        if answers.empty:
            continue
        own[item] = {
            "question": OWN_QUESTIONS[item],
            "n": int(len(answers)),
            "mean": round(float(answers.mean()), 2),
            "agree_share": round(float((answers >= 4).mean()), 2),
        }
    result["own_questions"] = own
    return result


def to_markdown(result: dict[str, object]) -> str:
    sus = result["sus"]
    lines = [
        f"Phiếu hợp lệ: {sus['n']} / {result['rows']} (bỏ {result['dropped']} phiếu thiếu hoặc sai thang ở phần SUS).",
        "",
        "| Chỉ số | Giá trị |",
        "|---|---|",
        f"| SUS trung bình | {sus['mean']} |",
        f"| Độ lệch chuẩn | {sus['sd']} |",
        f"| KTC 95% (t) | {sus['t_ci']} |",
        f"| KTC 95% (bootstrap) | {sus['bootstrap_ci']} |",
        "",
        "| Câu | Nội dung | n | Trung bình (1–5) | Tỷ lệ đồng ý (4–5) |",
        "|---|---|---|---|---|",
    ]
    for item, row in result["own_questions"].items():
        lines.append(f"| {item} | {row['question']} | {row['n']} | {row['mean']} | {row['agree_share']} |")
    lines += ["", "Mẫu nhỏ, chọn thuận tiện trong lớp; không đại diện cho người dùng thật của hệ thống."]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--json", type=Path, help="also write the summary as JSON")
    args = parser.parse_args(argv)
    result = summarise(pd.read_csv(args.csv, dtype=str, keep_default_na=False, na_values=[""]))
    if args.json:
        args.json.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(to_markdown(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
