"""Reliability diagrams of the mastery models (review C2): predicted probability against observed accuracy, test split.

Reads the tables written by ``mastery.variants``: ``b1_variants_reliability_<dataset>.csv`` (10 equal-width bins of the
predicted probability on the test split: ``bin``, ``n``, ``mean_p``, ``frac_correct``, ``model``) and the test ECE from
``b1_variants_<dataset>.csv``. One panel per dataset; a model's points are its bins with at least ``--min-n`` answers.
A well calibrated model lies on the diagonal; below it the model is over-confident (predicts more correct answers than
there are), above it under-confident.

    python -m lmsrag.mastery.reliability_plot

Outputs ``reports/figures/b1_reliability.png`` and its table view ``reports/tables/b1_reliability_points.csv`` (every
plotted point with the model's test ECE). Nothing is computed here beyond reading the two tables, so the figure
always matches them.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from ..datasets.build import REPO

DATASETS = {"assist2009": "ASSISTments 2009", "assist2012": "ASSISTments 2012", "junyi2015": "Junyi 2015"}
# Fixed colour per model, names as in Chương 2 (Bảng 2.12). The lines cross, so every pair of series must stay
# apart: the reference palette passes that check for its first three slots only, hence at most three models per
# figure. The marker shape is a second channel besides colour.
MODELS = {
    "ema_skill+item": ("EMA theo kỹ năng + hiệu chỉnh theo item", "#2a78d6", "o"),
    "ema": ("EMA cố định (bản trước)", "#eb6834", "s"),
    "ema_skill+isotonic": ("EMA theo kỹ năng + isotonic", "#1baf7a", "^"),
    "bkt": ("BKT", "#1baf7a", "D"),  # alternative to isotonic (same slot): pick one of the two
}
DEFAULT_MODELS = ["ema_skill+item", "ema", "ema_skill+isotonic"]
MAX_MODELS = 3
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e1e0d9", "#fcfcfb"


def comma(value: float, digits: int) -> str:
    """Vietnamese decimal comma, as in the thesis text."""
    return f"{value:.{digits}f}".replace(".", ",")


def load(tables: Path, dataset: str) -> tuple[pd.DataFrame, dict[str, float]]:
    rel = pd.read_csv(tables / f"b1_variants_reliability_{dataset}.csv")
    scores = pd.read_csv(tables / f"b1_variants_{dataset}.csv")
    test = scores[scores["split"] == "test"]
    return rel, dict(zip(test["model"], test["ECE"].astype(float)))


def points(rel: pd.DataFrame, model: str, min_n: int) -> pd.DataFrame:
    """The bins of one model with at least ``min_n`` answers, in bin order."""
    d = rel[(rel["model"] == model) & (rel["n"] >= min_n)]
    return d.sort_values("bin")[["bin", "n", "mean_p", "frac_correct"]].reset_index(drop=True)


def plot(data: dict[str, tuple[pd.DataFrame, dict[str, float]]], path: Path, models: list[str], min_n: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter, MultipleLocator

    fig, axes = plt.subplots(1, len(data), figsize=(3.9 * len(data) + 0.6, 4.4), sharey=True, dpi=150)
    axes = [axes] if len(data) == 1 else list(axes)
    tick = FuncFormatter(lambda v, _pos: comma(v, 1))
    for ax, (dataset, (rel, ece)) in zip(axes, data.items()):
        ax.set_facecolor(SURFACE)
        diagonal, = ax.plot([0, 1], [0, 1], color=MUTED, lw=1, zorder=1, label="Hiệu chỉnh hoàn hảo")
        for model in models:
            name, colour, marker = MODELS[model]
            p = points(rel, model, min_n)
            label = name if model not in ece else f"{name} · ECE {comma(ece[model], 3)}"
            ax.plot(p["mean_p"], p["frac_correct"], color=colour, lw=2, marker=marker, ms=6.5, mec=SURFACE, mew=1.5,
                    solid_capstyle="round", solid_joinstyle="round", label=label, zorder=3)
        ax.set_title(DATASETS.get(dataset, dataset), fontsize=10, color=INK, loc="left")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
        ax.xaxis.set_major_locator(MultipleLocator(0.2))
        ax.yaxis.set_major_locator(MultipleLocator(0.2))
        ax.xaxis.set_major_formatter(tick)
        ax.yaxis.set_major_formatter(tick)
        ax.grid(color=GRID, lw=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_color(GRID)
        ax.tick_params(colors=MUTED, labelsize=8)
        ax.set_xlabel("Xác suất đúng dự đoán (trung bình mỗi khoảng)", fontsize=8.5, color=MUTED)
        handles, labels = ax.get_legend_handles_labels()
        order = [i for i, h in enumerate(handles) if h is not diagonal] + [handles.index(diagonal)]
        legend = ax.legend([handles[i] for i in order], [labels[i] for i in order], loc="upper left", frameon=False,
                           fontsize=7, handlelength=1.8, handletextpad=0.5, borderaxespad=0.3)
        for text in legend.get_texts():
            text.set_color(INK)
    axes[0].set_ylabel("Tỷ lệ trả lời đúng thực tế", fontsize=8.5, color=MUTED)
    fig.suptitle("Biểu đồ độ tin cậy của mô hình mastery, tập test (10 khoảng đều; điểm có ít nhất "
                 f"{min_n} câu trả lời)", fontsize=10.5, color=INK, x=0.01, ha="left")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)


def plotted_points(data: dict[str, tuple[pd.DataFrame, dict[str, float]]], models: list[str],
                   min_n: int) -> pd.DataFrame:
    """The figure as a table: every plotted point with its model's test ECE (the chart's table view)."""
    rows = []
    for dataset, (rel, ece) in data.items():
        for model in models:
            for p in points(rel, model, min_n).itertuples():
                rows.append({"dataset": DATASETS.get(dataset, dataset), "model": model, "name": MODELS[model][0],
                             "bin": int(p.bin), "n": int(p.n), "mean_p": float(p.mean_p),
                             "frac_correct": float(p.frac_correct), "ece": ece.get(model)})
    return pd.DataFrame(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--datasets", nargs="+", default=list(DATASETS), choices=list(DATASETS))
    ap.add_argument("--models", nargs="+", default=DEFAULT_MODELS, choices=list(MODELS),
                    help=f"at most {MAX_MODELS}; bkt and ema_skill+isotonic share a colour")
    ap.add_argument("--min-n", type=int, default=50, help="hide bins with fewer answers than this")
    ap.add_argument("--tables", type=Path, default=REPO / "reports" / "tables")
    ap.add_argument("--figures", type=Path, default=REPO / "reports" / "figures")
    args = ap.parse_args(argv)
    colours = [MODELS[m][1] for m in args.models]
    if len(args.models) > MAX_MODELS or len(set(colours)) < len(colours):
        ap.error(f"choose at most {MAX_MODELS} models with different colours (bkt and ema_skill+isotonic share one)")

    data = {dataset: load(args.tables, dataset) for dataset in args.datasets}
    path = args.figures / "b1_reliability.png"
    plot(data, path, args.models, args.min_n)
    table = plotted_points(data, args.models, args.min_n)
    table.round(4).to_csv(args.tables / "b1_reliability_points.csv", index=False)
    for dataset, (rel, ece) in data.items():
        shown = {m: len(points(rel, m, args.min_n)) for m in args.models}
        print(dataset, {m: f"ECE {ece.get(m, float('nan')):.4f}, {k} bins" for m, k in shown.items()})
    print(f"wrote {path} and {args.tables / 'b1_reliability_points.csv'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
