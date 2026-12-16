# -*- coding: utf-8 -*-
"""Hình 2.10 (biểu đồ độ tin cậy) bản đen trắng, vẽ lại từ reports/tables/b1_reliability_points.csv.

Usage: python -I hinh_do_tin_cay.py [OUT.png]
Ba mô hình được phân biệt bằng kiểu nét và ký hiệu điểm, không dùng màu, để in đen trắng vẫn đọc được.
"""
import csv
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.ticker import FixedLocator, FuncFormatter  # noqa: E402

REPO = Path(__file__).resolve().parents[4]
TABLE = REPO / "reports" / "tables" / "b1_reliability_points.csv"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "docs" / "bao_cao" / "hinh" / "h2_10_do_tin_cay.png"

DATASETS = ["ASSISTments 2009", "ASSISTments 2012", "Junyi 2015"]
# model: (tên trong báo cáo, kiểu nét, ký hiệu, màu nền ký hiệu)
MODELS = {
    "ema": ("EMA cố định", (0, (5, 3)), "s", "white"),
    "ema_skill+isotonic": ("EMA-Skill + isotonic", (0, (1, 2)), "^", "#9a9a9a"),
    "ema_skill+item": ("EMA-Skill + Item", "-", "o", "black"),
}


def comma(v, d):
    return f"{v:.{d}f}".replace(".", ",")


def tick(v, _pos):
    return {0: "0", 1: "1"}.get(v, comma(v, 2).rstrip("0").rstrip(","))


def main():
    rows = list(csv.DictReader(TABLE.open(encoding="utf-8")))
    plt.rcParams.update({"font.family": "Times New Roman", "font.size": 11, "mathtext.fontset": "stix"})
    fig, axes = plt.subplots(1, 3, figsize=(6.3, 2.75), dpi=300, sharey=True)
    for ax, ds in zip(axes, DATASETS):
        ax.plot([0, 1], [0, 1], color="#b0b0b0", lw=0.8, zorder=1)
        for i, (model, (name, ls, mk, face)) in enumerate(MODELS.items()):
            pts = sorted((int(r["bin"]), float(r["mean_p"]), float(r["frac_correct"]))
                         for r in rows if r["dataset"] == ds and r["model"] == model)
            ece = next(float(r["ece"]) for r in rows if r["dataset"] == ds and r["model"] == model)
            ax.plot([p[1] for p in pts], [p[2] for p in pts], color="black", lw=0.9, ls=ls, marker=mk, ms=3.6,
                    mfc=face, mec="black", mew=0.6, zorder=3 + i, label=name)
            y = 0.07 + 0.085 * (2 - i)
            ax.plot([0.58], [y], marker=mk, ms=3.6, mfc=face, mec="black", mew=0.6, ls="none")
            ax.text(0.63, y, f"ECE {comma(ece, 3)}", va="center", fontsize=8.5)
        ax.set_title(ds, fontsize=10.5)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
        loc = FixedLocator([0, 0.25, 0.5, 0.75, 1])
        ax.xaxis.set_major_locator(loc)
        ax.yaxis.set_major_locator(loc)
        ax.xaxis.set_major_formatter(FuncFormatter(tick))
        ax.yaxis.set_major_formatter(FuncFormatter(tick))
        ax.tick_params(labelsize=8.5, length=3, width=0.6)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            ax.spines[side].set_linewidth(0.8)
        ax.set_xlabel("Xác suất dự đoán (trung bình khoảng)", fontsize=8)
    axes[0].set_ylabel("Tỷ lệ đúng thực tế", fontsize=8.5)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, fontsize=9, handlelength=3.2,
               bbox_to_anchor=(0.5, 0.0))
    fig.tight_layout(rect=(0, 0.08, 1, 1), w_pad=2.4)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, facecolor="white")
    print("wrote", OUT)


if __name__ == "__main__":
    main()
