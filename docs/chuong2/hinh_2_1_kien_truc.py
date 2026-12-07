"""Hình 2.1: six-layer architecture and the learner-profile feedback loop (mục 2.1.2).

Boxes stay in layer order (heading of 2.1.2), arrows follow the run order of the code
(lmsrag/service/models_v2.py, engine.py at final-config): constraint C enters layer 4, which picks
the reference exercise; layer 3 retrieves from it; layer 5 generates. Approved tasks reach a
learner through layer 4's ranking. Solid arrows: data and the generation loop. Dashed: the learning loop.

    python docs/chuong2/hinh_2_1_kien_truc.py   # writes docs/chuong2/img/hinh_2_1.png
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent / "img" / "hinh_2_1.png"
W, H = 6.6, 6.45  # inches; the report shows it 5.93 in wide
INK, EDGE, ARROW = "#111111", "#222222", "#333333"
plt.rcParams.update({
    "font.family": "Times New Roman", "mathtext.fontset": "custom",
    "mathtext.rm": "Times New Roman", "mathtext.it": "Times New Roman:italic",
    "mathtext.bf": "Times New Roman:bold",
})

fig = plt.figure(figsize=(W, H), dpi=300)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")

# ---- layer boxes (x in inches from the left, y from the bottom)
LX0, LX1 = 0.95, 4.72
RX0, RX1 = 4.98, 6.38
CHANNEL = 6.49  # learning-loop path to the learner, right of the side boxes
TITLE, BODY, LINE = 10.2, 8.6, 0.165
rows = [  # (title, body lines, height)
    ("Tầng 1 · Dữ liệu và trạng thái (Data Layer)",
     ["3 nhật ký → một lược đồ chung; chia 70/15/15 theo sự kiện",
      "ma trận R từ history; kho trạng thái giữ P(u) = (M, Ā, σ, W, ST, pace)"], 0.66),
    ("Tầng 2 · Tiền xử lý và vector hóa",
     ["kho bài giải mẫu, ngân hàng nhiệm vụ: kỹ năng, độ khó liên tục, 5 mức",
      "BM25, LSA; BGE và vector hồ sơ p(u, k) chỉ cho đối chuẩn"], 0.66),
    ("Tầng 3 · Truy xuất thích ứng (RAG)",
     ["truy vấn từ bài tham chiếu và M*; lọc ứng viên theo kỹ năng",
      "Adaptive-LTR (BM25, LSA, ZPD, độ phổ biến) → D′: top-5 bài giải mẫu"], 0.66),
    ("Tầng 4 · Gợi ý và vùng phát triển gần",
     ["vòng sinh: chọn bài tham chiếu cùng kỹ năng, |d − d*| ≤ 0,10",
      r"vòng học: $\hat{p}$(u, i) hiệu chỉnh +Item, dải ZPD [$p_{lo}$; $p_{hi}$], mục tiêu 0,7",
      r"xếp nhiệm vụ đã duyệt theo |$\hat{p}$ − 0,7| → top-3 kèm lý do"], 0.83),
    ("Tầng 5 · Sinh nội dung bằng LLM",
     ["ngữ cảnh {D′, bài tham chiếu, P(u), C} → Qwen3 8B, lược đồ JSON",
      "bộ kiểm tra, sinh tối đa 3 lần; đáp án tách khỏi nội dung giao"], 0.66),
    ("Tầng 6 · Vòng phản hồi thích ứng",
     [r"chấm điểm S $\in$ [0, 1]; mỗi nhiệm vụ chỉ tính một lần",
      "EMA từ prior kỹ năng: M ← M + α(y − M); cập nhật W, ST"], 0.66),
]
gaps = [0.30, 0.34, 0.36, 0.52, 0.36]  # space under rows 1..5 (row 4 hosts two learning-loop paths)
top = H - 0.12
boxes = []  # (x0, y0, x1, y1)
y = top
for i, (title, body, h) in enumerate(rows):
    boxes.append((LX0, y - h, LX1, y))
    y -= h + (gaps[i] if i < len(gaps) else 0)


def box(x0, y0, x1, y1, title, body, center=False):
    ax.add_patch(FancyBboxPatch((x0, y0), x1 - x0, y1 - y0, boxstyle="round,pad=0,rounding_size=0.05",
                                linewidth=1.1, edgecolor=EDGE, facecolor="white", zorder=2))
    if center:  # title and lines centred as one block
        cx, block = (x0 + x1) / 2, 0.21 + len(body) * LINE
        ty = (y0 + y1) / 2 + block / 2 - 0.08
        ax.text(cx, ty, title, ha="center", va="center", fontsize=TITLE - 0.6, weight="bold", color=INK, zorder=3)
        for k, line in enumerate(body):
            ax.text(cx, ty - 0.23 - k * LINE, line, ha="center", va="center", fontsize=BODY, color=INK, zorder=3)
    else:
        ax.text(x0 + 0.08, y1 - 0.15, title, ha="left", va="center", fontsize=TITLE, weight="bold", color=INK, zorder=3)
        for k, line in enumerate(body):
            ax.text(x0 + 0.08, y1 - 0.36 - k * LINE, line, ha="left", va="center", fontsize=BODY, color=INK, zorder=3)


for (x0, y0, x1, y1), (title, body, _) in zip(boxes, rows):
    box(x0, y0, x1, y1, title, body)


def arrow(points, dashed=False, lw=1.1, head=True):
    """Polyline through points, arrow head on the last segment."""
    style = (0, (4, 2.5)) if dashed else "solid"
    for a, b in zip(points[:-2], points[1:-1]):
        ax.plot([a[0], b[0]], [a[1], b[1]], color=ARROW, linewidth=lw, linestyle=style, zorder=1,
                solid_capstyle="butt")
    ax.add_patch(FancyArrowPatch(points[-2], points[-1], arrowstyle="-|>" if head else "-", mutation_scale=9,
                                 color=ARROW, linewidth=lw, linestyle=style, zorder=1, shrinkA=0, shrinkB=0))


def label(x, yy, text, ha="left", rot=0, size=8.2, style="italic"):
    ax.text(x, yy, text, ha=ha, va="center", fontsize=size, style=style, color="#333333", rotation=rot, zorder=3,
            bbox=dict(facecolor="white", edgecolor="none", pad=0.6))


(b1, b2, b3, b4, b5, b6) = boxes
mid = lambda b: (b[1] + b[3]) / 2
CX = 2.55  # centre line of the layer column

# offline data flow
arrow([(CX, b1[1]), (CX, b2[3])])
arrow([(CX, b2[1]), (CX, b3[3])])
label(CX + 0.06, (b2[1] + b3[3]) / 2, "kho, chỉ mục, ngân hàng nhiệm vụ")

# generation loop: C -> layer 4 -> layer 3 -> layer 5
gv = (RX0, b4[3] - 0.74, RX1, b4[3] + 0.10)
box(*gv, "Giáo viên", ["ràng buộc C:", "kỹ năng, độ khó d*,", "số lượng, chế độ"], center=True)
yc = b4[3] - 0.22
arrow([(RX0, yc), (LX1, yc)])
label((RX0 + LX1) / 2, yc + 0.1, "C", ha="center", style="normal", size=8.6)
arrow([(1.75, b4[3]), (1.75, b3[1])])
label(1.81, (b4[3] + b3[1]) / 2, "bài tham chiếu, M*")
XL = 3.0
arrow([(XL, b4[1]), (XL, b5[3])])
label(XL - 0.06, (b4[1] + b5[3]) / 2, r"$L_{rec}$ (bài tham chiếu)", ha="right")
# D' bypasses layer 4 on the left
DX = LX0 - 0.15
arrow([(LX0, mid(b3) - 0.05), (DX, mid(b3) - 0.05), (DX, b5[3] - 0.2), (LX0, b5[3] - 0.2)])
label(DX - 0.02, mid(b4), "D′", ha="right", style="normal", size=8.8)

gvd = (RX0, b5[1], RX1, b5[3])
box(*gvd, "Giáo viên duyệt", ["nhiệm vụ nháp + lý do", "+ nguồn trích dẫn"], center=True)
arrow([(LX1, mid(b5)), (RX0, mid(b5))])

# learning loop (dashed): approved tasks -> layer 4 ranking -> learner -> layer 6 -> profile
# both paths run in the gap under layer 4: approved tasks low, top-3 high, so they never cross
y_app, y_top3 = b5[3] + 0.14, b4[1] - 0.12
x_app, x_in, x_out = RX0 + 0.37, 4.30, 4.55
arrow([(x_app, gvd[3]), (x_app, y_app), (x_in, y_app), (x_in, b4[1])], dashed=True)
label((x_in + x_app) / 2, y_app + 0.075, "nhiệm vụ đã duyệt", ha="center")
hs = (RX0, b6[1], RX1, b6[3])
box(*hs, "Học sinh", ["bài làm, thời gian", "làm bài"], center=True)
arrow([(x_out, b4[1]), (x_out, y_top3), (CHANNEL, y_top3), (CHANNEL, mid(hs)), (RX1, mid(hs))], dashed=True)
label(5.62, y_top3 + 0.075, "top-3 cho từng học sinh", ha="center")
arrow([(RX0, mid(b6)), (LX1, mid(b6))], dashed=True)
label((RX0 + LX1) / 2, mid(b6) + 0.1, "bài làm", ha="center")
FX = 0.42
arrow([(LX0, mid(b6)), (FX, mid(b6)), (FX, mid(b1) - 0.12), (LX0, mid(b1) - 0.12)], dashed=True, lw=1.5)
label(FX + 0.1, (mid(b1) + mid(b6)) / 2 + 0.6, "cập nhật P(u) sau mỗi lần nộp", rot=90, ha="center")

# brackets: where each layer mainly runs
def bracket(y0, y1, text):
    x = 0.2
    ax.plot([x + 0.07, x, x, x + 0.07], [y1, y1, y0, y0], color=EDGE, linewidth=1.2)
    ax.text(x - 0.08, (y0 + y1) / 2, text, rotation=90, ha="center", va="center", fontsize=9.2, weight="bold",
            color=INK)


bracket(b2[1], b1[3], "chủ yếu ngoại tuyến")
bracket(b6[1], b3[3], "chủ yếu trực tuyến")

# legend
ly = 0.12
ax.plot([LX0, LX0 + 0.35], [ly, ly], color=ARROW, linewidth=1.1)
ax.text(LX0 + 0.42, ly, "dữ liệu và vòng sinh nhiệm vụ", va="center", fontsize=8.2, color=INK)
ax.plot([LX0 + 2.25, LX0 + 2.6], [ly, ly], color=ARROW, linewidth=1.1, linestyle=(0, (4, 2.5)))
ax.text(LX0 + 2.67, ly, "vòng học", va="center", fontsize=8.2, color=INK)

OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT, dpi=300, facecolor="white")
print(OUT, f"{W}x{H} in", "bottom row at", round(b6[1], 2))
