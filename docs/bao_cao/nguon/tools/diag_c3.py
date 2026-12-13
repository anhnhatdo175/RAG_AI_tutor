"""Sơ đồ Chương 3 (draw.io), khổ dọc: rộng tối đa khoảng 720 px, chữ 11–12 px."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from dio import Diagram, PAL, link, FONT  # noqa: E402

OUT = Path(sys.argv[1])
BLUE = "#1F5FA8"
RED = "#B03A2E"
GRAY = "#555555"
NOTE = ("#FFFFFF", "#999999")
SYS = ("#FAFAFA", "#666666")


def H(title, body):
    return f"<b>{title}</b><br>{body}"


def uc(d, x, y, w, h, text, pal="white", fs=11):
    return d.ellipse(x, y, w, h, text, pal=pal, fs=fs)


def include(d, a, b, exit=None, entry=None, label="«include»", lpos=None, pts=None, loff=None):
    return d.edge(a, b, label, exit=exit, entry=entry, dashed=True, arrow="open", end_fill=0, fs=10, color=GRAY,
                  lpos=lpos, pts=pts, loff=loff)


def assoc(d, a, b, exit=None, entry=None, pts=None):
    return d.edge(a, b, "", exit=exit, entry=entry, arrow="none", color="#333333", sw=1.2, pts=pts)


def mult(d, x, y, text, w=30, align="center"):
    return d.text(x, y, w, 16, text, fs=10, align=align)


# ---------------------------------------------------------------- Hình 3.1: use case tổng quát
def h3_1():
    d = Diagram("h3_1_use_case", font_size=11)
    d.group(95, 10, 480, 610, "Trợ giảng AI trong Moodle (plugin local_aitutor + dịch vụ trợ giảng)", pal=SYS,
            fs=11)
    W, Hh = 190, 44
    ax, bx, bw = 112, 385, 175
    gv = d.actor(14, 95, "Giáo viên")
    hs = d.actor(14, 345, "Học sinh")
    qt = d.actor(14, 535, "Quản trị viên")
    llm = d.actor(612, 196, "Dịch vụ LLM<br>«hệ ngoài»", w=34, h=60)
    md = d.actor(612, 470, "Moodle cron<br>«hệ ngoài»", w=34, h=60)
    u = {}
    ys_a = {"u1": 50, "u2": 104, "u3": 158, "u4": 212, "u5": 290, "u6": 344, "u7": 398, "u8": 452, "u9": 520,
            "u10": 574}
    names_a = {"u1": "UC01. Tạo vòng bài tập cho lớp", "u2": "UC02. Duyệt, sửa, loại bài sinh",
               "u3": "UC03. Ẩn / hiện bài ngân hàng", "u4": "UC04. Xem tổng quan năng lực lớp",
               "u5": "UC05. Xem bài gợi ý kèm lý do", "u6": "UC06. Hội thoại Socratic",
               "u7": "UC07. Làm bài và nộp đáp án", "u8": "UC08. Xem hồ sơ năng lực",
               "u9": "UC09. Cấu hình kết nối dịch vụ", "u10": "UC10. Phân quyền manage / practice"}
    for k, y in ys_a.items():
        u[k] = uc(d, ax, y, W, Hh, names_a[k])
    ys_b = {"ia": 36, "ic": 110, "ib": 184, "id": 290, "ig": 344, "ie": 398, "u11": 470}
    names_b = {"ia": "Lập kế hoạch nhóm theo ZPD", "ic": "Sinh nhiệm vụ có kiểm tra",
               "ib": "Truy xuất ví dụ mẫu (RAG)", "id": "Xếp bài theo p̂ và dải ZPD",
               "ig": "Phản hồi Socratic (kiểm tra bước, gợi ý)", "ie": "Chấm bài, cập nhật hồ sơ",
               "u11": "UC11. Đồng bộ bài làm (/sync)"}
    for k, y in ys_b.items():
        u[k] = uc(d, bx, y, bw, Hh, names_b[k], pal=("#E6E6E6", "#666666") if k != "u11" else "white")
    for actor, keys in ((gv, ("u1", "u2", "u3", "u4")), (hs, ("u5", "u6", "u7", "u8")), (qt, ("u9", "u10"))):
        for k in keys:
            assoc(d, actor, u[k], exit=(1, 0.35), entry=(0, 0.5))
    include(d, u["u1"], u["ia"], exit=(1, 0.5), entry=(0, 0.5), loff=(0, -8))
    include(d, u["u1"], u["ic"], exit=(1, 0.5), entry=(0, 0.5), loff=(0, 8))
    include(d, u["ic"], u["ib"], exit=(0.5, 1), entry=(0.5, 0))
    include(d, u["u5"], u["id"], exit=(1, 0.5), entry=(0, 0.5))
    include(d, u["u6"], u["ig"], exit=(1, 0.5), entry=(0, 0.5))
    include(d, u["u7"], u["ie"], exit=(1, 0.5), entry=(0, 0.5))
    include(d, u["u11"], u["ie"], exit=(0.5, 0), entry=(0.5, 1))
    assoc(d, llm, u["ic"], exit=(0, 0.35), entry=(1, 0.5))
    assoc(d, llm, u["ig"], exit=(0, 0.35), entry=(1, 0.5))
    assoc(d, md, u["u11"], exit=(0, 0.35), entry=(1, 0.5))
    d.save(OUT / "h3_1_use_case.drawio")


# ---------------------------------------------------------------- Hình 3.2: lớp thực thể pha phân tích
def h3_2():
    d = Diagram("h3_2_lop_phan_tich", font_size=11)
    c1, c2, c3, w = 25, 245, 465, 185

    def hname(a, b, text, exit, entry, y, x1, x2, m1, m2):
        """Horizontal association: name above the line, multiplicities below it at both ends."""
        d.edge(a, b, text, exit=exit, entry=entry, arrow="none", fs=10, loff=(0, -9), label_bg=False)
        mult(d, x1 + 2, y + 1, m1, w=30, align="left")
        mult(d, x2 - 32, y + 1, m2, w=30, align="right")

    hs, hhs = d.uml(c1, 10, w, "Hồ sơ năng lực", ["mastery M theo kỹ năng", "số lượt n theo kỹ năng",
                                                  "Ā, σ, W, ST, pace", "phiên bản"], fs=11)
    kn, hkn = d.uml(c2, 10, w, "Kỹ năng", ["mã kỹ năng (skill_tag)", "nhãn chủ đề", "prior (Junyi)"], fs=11)
    tl, htl = d.uml(c3, 10, w, "Đoạn tri thức", ["mã đoạn, mã tài liệu", "nguồn: Khan, GSM8K, MATH",
                                                 "loại: giải mẫu / bước gợi ý", "nội dung, vector BGE",
                                                 "độ khó d, mức 1–5"], fs=11)
    r2 = 184
    bn, hbn = d.uml(c1, r2, w, "Bài ngân hàng", ["mã bài, đề, đáp án", "kiểu đáp án", "độ khó d, mức 1–5",
                                                 "tỷ lệ đúng lịch sử"], fs=11)
    nv, hnv = d.uml(c2, r2, w, "Nhiệm vụ", ["đề, gợi ý, nguồn trích dẫn", "đáp án (chỉ ở dịch vụ)",
                                            "chế độ: luyện tập, Socratic", "trạng thái", "độ khó yêu cầu",
                                            "lý do, căn cứ cá nhân hóa"], fs=11)
    dk, hdk = d.uml(c3, r2, w, "Độ khó nhiệm vụ", ["nguồn: ngân hàng / sinh", "độ khó yêu cầu, ban đầu",
                                                   "độ khó ước lượng d̂", "số câu trả lời n"], fs=11)
    gb, hgb = d.uml(c3, r2 + hdk + 24, w, "Giao bài cho khóa", ["khóa học (giả danh)", "giáo viên (giả danh)",
                                                              "trạng thái: active, hidden"], fs=11)
    r3 = 440
    nh, hnh = d.uml(c1, r3, w, "Người học", ["mã giả danh (HMAC)", "ngày tạo"], fs=11)
    ln, hln = d.uml(c2, r3, w, "Lượt nộp", ["khóa idempotency", "đáp án, điểm, phản hồi", "mastery trước / sau",
                                            "trạng thái"], fs=11)
    lh, hlh = d.uml(c3, r3, w, "Lượt hội thoại", ["phiên, thứ tự lượt", "vai: học sinh / trợ giảng",
                                                  "nội dung, kết quả"], fs=11)
    nk, hnk = d.uml(c1, 590, w, "Nhật ký quyết định", ["endpoint, truy vấn", "tài liệu, điểm, lý do",
                                                       "mô hình, độ trễ từng tầng"], fs=11)
    y_kn = 10 + hkn / 2
    hname(hs, kn, "theo", (1, (y_kn - 10) / hhs), (0, 0.5), y_kn, c1 + w, c2, "*", "*")
    hname(tl, kn, "gắn", (0, (y_kn - 10) / htl), (1, 0.5), y_kn, c2 + w, c3, "1..*", "*")
    d.edge(kn, nv, "", exit=(0.5, 1), entry=(0.5, 0), arrow="none")
    mult(d, c2 + w / 2 + 4, 10 + hkn + 1, "1", w=14, align="left")
    mult(d, c2 + w / 2 + 4, r2 - 17, "*", w=14, align="left")
    yg = 159
    d.edge(bn, kn, "", exit=(0.85, 0), entry=(0.15, 1), arrow="none",
           pts=[(c1 + 0.85 * w, yg), (c2 + 0.15 * w, yg)])
    mult(d, c1 + 0.85 * w + 3, r2 - 17, "*", w=14, align="left")
    mult(d, c2 + 0.15 * w + 3, 10 + hkn + 1, "1..*", w=30, align="left")
    d.edge(tl, nv, "trích dẫn", exit=(0.15, 1), entry=(0.85, 0), arrow="none", fs=10, lpos=0.0,
           pts=[(c3 + 0.15 * w, yg), (c2 + 0.85 * w, yg)])
    mult(d, c3 + 0.15 * w + 3, 10 + htl + 1, "0..5", w=30, align="left")
    mult(d, c2 + 0.85 * w + 3, r2 - 17, "*", w=14, align="left")
    y_b = r2 + hbn / 2
    hname(bn, nv, "bài gốc", (1, 0.5), (0, (y_b - r2) / hnv), y_b, c1 + w, c2, "1", "*")
    y_d = r2 + 0.3 * hnv
    hname(nv, dk, "", (1, 0.3), (0, (y_d - r2) / hdk), y_d, c2 + w, c3, "1", "1")
    y_g = r2 + hdk + 24 + hgb / 2
    xg = c2 + w + 17
    d.edge(nv, gb, "", exit=(1, 0.9), entry=(0, 0.5), arrow="none", pts=[(xg, r2 + 0.9 * hnv), (xg, y_g)])
    mult(d, c2 + w + 2, r2 + 0.9 * hnv + 1, "1", w=14, align="left")
    mult(d, c3 - 16, y_g + 1, "*", w=14, align="right")
    d.edge(nv, ln, "", exit=(0.3, 1), entry=(0.3, 0), arrow="none")
    mult(d, c2 + 0.3 * w + 4, r2 + hnv + 1, "1", w=14, align="left")
    mult(d, c2 + 0.3 * w + 4, r3 - 17, "*", w=14, align="left")
    yh = 420
    d.edge(nv, lh, "", exit=(0.8, 1), entry=(0.5, 0), arrow="none", pts=[(c2 + 0.8 * w, yh), (c3 + 0.5 * w, yh)])
    mult(d, c2 + 0.8 * w + 4, r2 + hnv + 1, "1", w=14, align="left")
    mult(d, c3 + 0.5 * w + 4, r3 - 17, "*", w=14, align="left")
    y_n = r3 + hnh / 2
    hname(nh, ln, "nộp", (1, 0.5), (0, (y_n - r3) / hln), y_n, c1 + w, c2, "1", "*")
    yb = 566
    d.edge(nh, lh, "hỏi đáp", exit=(1, 0.85), entry=(0.5, 1), arrow="none", fs=10, lpos=0.1,
           pts=[(c1 + w + 17, r3 + 0.85 * hnh), (c1 + w + 17, yb), (c3 + 0.5 * w, yb)])
    mult(d, c1 + w + 2, r3 + 0.85 * hnh + 1, "1", w=14, align="left")
    mult(d, c3 + 0.5 * w + 4, r3 + hlh + 1, "*", w=14, align="left")
    d.edge(hs, nh, "có", exit=(0, 0.5), entry=(0, 0.5), arrow="none", fs=10,
           pts=[(10, 10 + hhs / 2), (10, y_n)])
    mult(d, 11, 10 + hhs / 2 + 1, "1", w=14, align="left")
    mult(d, 11, y_n - 17, "1", w=14, align="left")
    d.edge(nk, nh, "ghi cho", exit=(0.5, 0), entry=(0.5, 1), arrow="none", fs=10)
    mult(d, c1 + w / 2 + 4, 590 - 17, "*", w=14, align="left")
    mult(d, c1 + w / 2 + 4, r3 + hnh + 1, "0..1", w=30, align="left")
    d.save(OUT / "h3_2_lop_phan_tich.drawio")


# ---------------------------------------------------------------- tiện ích biểu đồ tuần tự
class Seq2:
    """Biểu đồ tuần tự: đường đời ở x cố định, thông điệp đánh số, khung loop/alt/opt, tự gọi có nhãn bên phải."""

    def __init__(self, d, top=10, head_h=40, gap=30, fs=11):
        self.d, self.top, self.head_h, self.gap, self.fs = d, top, head_h, gap, fs
        self.x, self.parts, self.n = {}, [], 0
        self.y = top + head_h + 30
        self.xmin, self.xmax = 10 ** 9, 0

    def part(self, key, x, label, kind="box", w=104, pal="white"):
        self.x[key] = x
        self.parts.append((key, x, label, kind, w, pal))
        self.xmin, self.xmax = min(self.xmin, x - w / 2), max(self.xmax, x + w / 2)

    def _label(self, text, number):
        if number:
            self.n += 1
            return f"{self.n}. {text}"
        return text

    @staticmethod
    def _wrap(label, span, fs):
        """Xuống dòng ở khoảng trắng gần giữa khi nhãn dài hơn hẳn khoảng cách hai đường đời."""
        plain = re.sub(r"<[^>]+>", "", label)
        if "<br>" in label or len(plain) * fs * 0.55 <= span + 60:
            return label, 1
        mid = len(label) / 2
        cuts = [i for i, ch in enumerate(label) if ch == " " and "<" not in label[:i].rsplit(">", 1)[-1]]
        if not cuts:
            return label, 1
        i = min(cuts, key=lambda k: abs(k - mid))
        return label[:i] + "<br>" + label[i + 1:], 2

    def msg(self, a, b, text, ret=False, lines=1, number=True, color="#333333"):
        x1, x2 = self.x[a], self.x[b]
        label, auto = self._wrap(self._label(text, number), abs(x2 - x1), self.fs)
        lines = max(lines, auto)
        self.y += (lines - 1) * 14
        y = self.y
        off = 3 if x2 > x1 else -3
        # nhãn nâng 6 px để nền trắng của nhãn không che đầu mũi tên
        self.d.arrow(x1 + off, y, x2 - off, y, label, dashed=ret, open_arrow=ret, fs=self.fs,
                     sw=1.2, color=color, loff=(0, -6))
        self.y += self.gap
        return y

    def self_(self, a, text, w=210, lines=1, number=True):
        x = self.x[a]
        y = self.y - 8
        h = 14
        self.d.free_edge(x + 3, y, x + 3, y + h, "",
                         "endArrow=block;endFill=1;rounded=0;strokeColor=#333333;strokeWidth=1.2;",
                         pts=[(x + 24, y), (x + 24, y + h)])
        th = lines * 14 + 4
        self.d.box(x + 30, y + h / 2 - th / 2, w, th, self._label(text, number), pal=("#FFFFFF", "none"),
                   fs=self.fs, align="left", rounded=False, spacing=1, sw=0)
        self.y += max(self.gap, th + 10)
        return y

    def frame(self, kind, guard, x1, x2):
        return {"kind": kind, "guard": guard, "x1": x1, "x2": x2, "y": self._open(), "elses": []}

    def _open(self):
        y0 = self.y - 18
        self.y += 26
        return y0

    def els(self, fr, guard):
        self.y += 2
        fr["elses"].append((self.y - 16, guard))
        self.y += 24

    def end(self, fr):
        y1 = self.y - 12
        d = self.d
        st = (f"shape=umlFrame;whiteSpace=wrap;html=1;width=44;height=18;fontFamily={FONT};fontSize=10;"
              "fontStyle=1;strokeColor=#666666;fillColor=none;swimlaneFillColor=none;")
        d.raw_vertex(fr["x1"], fr["y"], fr["x2"] - fr["x1"], y1 - fr["y"], fr["kind"], st)
        if fr["guard"]:
            d.text(fr["x1"] + 48, fr["y"] + 1, fr["x2"] - fr["x1"] - 52, 16, fr["guard"], fs=10, italic=True,
                   align="left")
        for ye, g in fr["elses"]:
            d.hline(fr["x1"], fr["x2"], ye, color="#666666", dashed=True)
            d.text(fr["x1"] + 6, ye + 1, fr["x2"] - fr["x1"] - 12, 16, g, fs=10, italic=True, align="left")
        self.y += 14

    def divider(self, text, x1, x2):
        y = self.y - 10
        self.d.hline(x1, x2, y + 10, color="#999999", dashed=False, sw=1)
        self.d.box((x1 + x2) / 2 - 70, y, 140, 20, f"<b>{text}</b>", pal=("#F2F2F2", "#999999"), fs=self.fs,
                   rounded=True, arc=10)
        self.y += 26

    def finish(self, pad=16):
        bottom = self.y + pad - self.gap
        d = self.d
        n_before = len(d.cells)
        for key, x, label, kind, w, pal in self.parts:
            if kind == "actor":
                d.actor(x - 13, self.top, label, w=26, h=self.head_h - 14, fs=self.fs)
                y0 = self.top + self.head_h + 4
            elif kind == "db":
                d.cylinder(x - w / 2, self.top, w, self.head_h, label, pal=pal, fs=self.fs, bold=True)
                y0 = self.top + self.head_h
            else:
                d.box(x - w / 2, self.top, w, self.head_h, label, pal=pal, fs=self.fs, bold=True, rounded=False,
                      spacing=2)
                y0 = self.top + self.head_h
            d.free_edge(x, y0, x, bottom, "", "endArrow=none;dashed=1;dashPattern=4 4;strokeColor=#808080;"
                                              "strokeWidth=1;")
        added = d.cells[n_before:]
        del d.cells[n_before:]
        d.cells[0:0] = added
        return bottom


# ---------------------------------------------------------------- Hình 3.3: tuần tự vòng sinh và duyệt bài
def h3_3():
    d = Diagram("h3_3_tuan_tu_vong_sinh", font_size=11)
    q = Seq2(d, gap=28)
    q.part("gv", 28, "Giáo viên", "actor")
    q.part("pl", 135, "Plugin<br>trang giáo viên", w=96)
    q.part("en", 262, "ServiceEngine<br>(Tầng 4)", w=106)
    q.part("db", 384, "PostgreSQL", "db", w=92)
    q.part("pi", 498, "V2Pipeline<br>(Tầng 3, 5)", w=100)
    q.part("lm", 604, "LLM<br>qwen3-32b", w=84)
    q.msg("gv", "pl", "chọn chủ đề, chế độ, K")
    q.msg("pl", "en", "POST /rounds")
    q.msg("en", "db", "hồ sơ, kho lớp, bài đã làm")
    q.self_("en", "đếm bài vừa sức chưa làm của mỗi<br>học sinh; thiếu khi &lt; 5; tính d*", w=200, lines=2)
    q.self_("en", "chia ≤ 3 nhóm theo d*; khớp đường<br>cong bộ sinh (lệch ≤ 0,10)", w=200, lines=2)
    q.msg("en", "db", "thêm bài ngân hàng<br>tự chấm (approved)", lines=2)
    f1 = q.frame("loop", "[mỗi nhóm cần sinh, K bài]", 210, 650)
    q.msg("en", "pi", "prepare_activity(kỹ năng, d yêu cầu)")
    q.self_("pi", "chọn bài gốc;<br>truy xuất top-5", w=104, lines=2)
    f2 = q.frame("loop", "[tối đa 3 lần]", 440, 646)
    q.msg("pi", "lm", "prompt + JSON schema")
    q.msg("lm", "pi", "JSON", ret=True)
    q.self_("pi", "kiểm tra đầu ra", w=100)
    q.end(f2)
    q.msg("pi", "en", "nhiệm vụ + đáp án nội bộ", ret=True)
    q.msg("en", "db", "lưu draft / needs_review,<br>trích dẫn, độ khó ban đầu", lines=2)
    q.end(f1)
    q.msg("en", "db", "ghi decision_log")
    q.msg("en", "pl", "kế hoạch + bài mới<br>(không có đáp án)", ret=True, lines=2)
    q.msg("pl", "gv", "tóm tắt vòng, bài nháp", ret=True)
    q.divider("Duyệt bài", 10, 650)
    q.msg("gv", "pl", "duyệt / sửa / loại")
    q.msg("pl", "en", "POST /tasks/{id}/review")
    f3 = q.frame("alt", "[approve, đã có đáp án]", 210, 440)
    q.msg("en", "db", "approved; giao bài active")
    q.els(f3, "[edit]")
    q.msg("en", "db", "sửa đề, đáp án; draft")
    q.els(f3, "[reject]")
    q.msg("en", "db", "rejected")
    q.end(f3)
    q.msg("en", "pl", "bài sau duyệt", ret=True)
    q.msg("pl", "gv", "bài vào kho của lớp", ret=True)
    q.finish()
    d.save(OUT / "h3_3_tuan_tu_vong_sinh.drawio")


# ---------------------------------------------------------------- Hình 3.4: tuần tự xếp bài, nộp bài, cập nhật EMA
def h3_4():
    d = Diagram("h3_4_tuan_tu_nop_bai", font_size=11)
    q = Seq2(d, gap=28)
    q.part("hs", 28, "Học sinh", "actor")
    q.part("pl", 140, "Plugin<br>trang luyện tập", w=100)
    q.part("en", 280, "ServiceEngine", w=104)
    q.part("fb", 420, "FeedbackLoop<br>(Tầng 6)", w=104)
    q.part("db", 560, "PostgreSQL", "db", w=92)
    q.msg("hs", "pl", "mở trang Luyện tập")
    q.msg("pl", "en", "POST /tasks/rank")
    q.msg("en", "db", "M, n, độ khó các bài")
    q.self_("en", "p̂ hiệu chỉnh; xếp theo |p̂ − 0,7|;<br>nhãn dải và lý do", w=200, lines=2)
    q.msg("en", "pl", "bài xếp hạng + lý do", ret=True)
    q.msg("pl", "hs", "danh sách bài", ret=True)
    q.divider("Nộp bài", 10, 610)
    q.msg("hs", "pl", "nhập đáp án, Nộp")
    q.self_("pl", "ghi attempt pending<br>+ khóa idempotency", w=118, lines=2)
    q.msg("pl", "en", "POST /submit")
    f1 = q.frame("alt", "[dịch vụ không phản hồi]", 8, 612)
    q.msg("pl", "hs", "đã lưu, chấm sau<br>(cron /sync)", ret=True, lines=2)
    q.els(f1, "[có phản hồi]")
    q.msg("en", "db", "INSERT submissions (UNIQUE người học, khóa)")
    f2 = q.frame("alt", "[khóa đã có, cùng nội dung]", 100, 600)
    q.msg("en", "pl", "kết quả cũ", ret=True)
    q.els(f2, "[khóa đã có, khác nội dung]")
    q.msg("en", "pl", "409 Conflict", ret=True)
    q.els(f2, "[lượt mới]")
    q.msg("en", "fb", "grader: chấm theo answer_key")
    q.msg("fb", "en", "S ∈ {0, 1} hoặc needs_review", ret=True)
    f3 = q.frame("opt", "[chấm được, bài chưa tính cho người học]", 220, 596)
    q.msg("en", "fb", "submit(sự kiện)")
    q.self_("fb", "EMA:<br>M ← 0,1·S + 0,9·M", w=106, lines=2)
    q.msg("fb", "db", "mastery_state,<br>applied_feedback_events", lines=2)
    q.msg("en", "db", "bài sinh: Elo cập nhật d̂")
    q.end(f3)
    q.msg("en", "db", "submissions, decision_log")
    q.msg("en", "pl", "điểm, phản hồi, M trước → sau", ret=True)
    q.end(f2)
    q.self_("pl", "cập nhật attempt", w=110)
    q.msg("pl", "hs", "đúng/sai, phản hồi,<br>M mới", ret=True, lines=2)
    q.end(f1)
    q.finish()
    d.save(OUT / "h3_4_tuan_tu_nop_bai.drawio")


# ---------------------------------------------------------------- Hình 3.5: tuần tự hội thoại Socratic
def h3_5():
    d = Diagram("h3_5_tuan_tu_socratic", font_size=11)
    q = Seq2(d, gap=28)
    q.part("hs", 28, "Học sinh", "actor")
    q.part("pl", 132, "Plugin<br>trang luyện tập", w=100)
    q.part("en", 258, "ServiceEngine", w=104)
    q.part("ck", 380, "Bộ chấm,<br>kiểm tra bước", w=92)
    q.part("lm", 492, "LLM<br>qwen3-32b", w=84)
    q.part("db", 596, "PostgreSQL", "db", w=92)
    q.msg("hs", "pl", "gửi tin nhắn")
    q.msg("pl", "en", "POST /tutor (phiên, tin nhắn)")
    q.msg("en", "db", "bài Socratic đã duyệt? các lượt cũ")
    q.self_("en", "phát lại phiên: số lượt sai, n", w=180)
    f1 = q.frame("alt", "[phiên đã kết thúc]", 8, 642)
    q.msg("en", "pl", "409 Conflict", ret=True)
    q.els(f1, "[còn lượt]")
    q.msg("en", "ck", "chấm theo đáp án cuối")
    q.msg("ck", "en", "0 hoặc 1", ret=True)
    f2 = q.frame("alt", "[khớp đáp án cuối]", 196, 636)
    q.self_("en", "correct, kết thúc", w=110)
    q.els(f2, "[chưa khớp]")
    q.msg("en", "ck", "thay đáp án vào phương trình")
    q.msg("ck", "en", "đúng / sai / không kết luận", ret=True)
    f3 = q.frame("loop", "[tối đa 3 lần]", 206, 540)
    q.msg("en", "lm", "hội thoại + kết quả kiểm tra bước")
    q.msg("lm", "en", "step_correct, tutor_message", ret=True)
    q.self_("en", "loại nếu sai schema hoặc lộ đáp án", w=200)
    q.end(f3)
    f4 = q.frame("alt", "[bước đúng và n &lt; 12]", 206, 630)
    q.self_("en", "next_step (không tính lượt sai)", w=190)
    q.els(f4, "[ngược lại]")
    q.self_("en", "lượt sai + 1 → hint; limit_reached khi<br>đủ 4 lượt sai hoặc n = 12", w=220, lines=2)
    q.end(f4)
    q.end(f2)
    q.msg("en", "db", "tutor_turns, decision_log")
    q.msg("en", "pl", "trạng thái + lời trợ giảng", ret=True)
    q.self_("pl", "lưu local_aitutor_turn", w=124)
    q.msg("pl", "hs", "hiển thị phản hồi", ret=True)
    q.end(f1)
    q.finish()
    d.save(OUT / "h3_5_tuan_tu_socratic.drawio")


# ---------------------------------------------------------------- Hình 3.6: ánh xạ sáu tầng sang mô-đun
def h3_6():
    d = Diagram("h3_6_kien_truc_mo_dun", font_size=11)
    d.group(10, 10, 670, 132, "Moodle 5.3: plugin local_aitutor", pal=("#F7F7F7", "#888888"), fs=11)
    pages = [("Trang giáo viên", "vòng bài tập, duyệt, kho"), ("Trang luyện tập", "luyện tập, Socratic"),
             ("Trang hồ sơ", "hồ sơ, tổng quan lớp"), ("Tác vụ đồng bộ", "cron 15 phút → /sync")]
    pw, xs = 151, [25, 188, 351, 514]
    pg = [d.box(x, 38, pw, 40, H(t, b_), pal="white", fs=11) for (t, b_), x in zip(pages, xs)]
    cl = d.box(25, 96, 640, 32, "<b>Lớp client</b>: gọi REST/JSON kèm Bearer token; mã người dùng Moodle → HMAC",
               pal=("#EEF3FA", BLUE), fs=11)
    for b_ in pg:
        d.edge(b_, cl, "", exit=(0.5, 1), entry=((d.P(b_, 0.5, 1)[0] - 25) / 640, 0))
    d.group(10, 166, 670, 372, "Dịch vụ trợ giảng (FastAPI + uvicorn)", pal=("#FFFFFF", "#555555"),
            fs=11, align="right")
    app = d.box(25, 194, 200, 48, H("Lớp API", "16 endpoint, Bearer, lược đồ dữ liệu"), fs=11)
    eng = d.box(245, 194, 230, 48, H("ServiceEngine", "giả danh, idempotency, nhật ký quyết định"), fs=11)
    dbm = d.box(495, 194, 170, 48, H("Lớp CSDL", "ServiceDatabase, StateStore"), fs=11)
    pipe = d.box(25, 260, 640, 30, "<b>V2Pipeline</b>: nạp tệp mô hình, kiểm tra mã băm, ghép các tầng", pal=("#F2F2F2", "#666666"), fs=11)
    d.edge(cl, app, "HTTPS, JSON", exit=((125 - 25) / 640, 1), entry=(0.5, 0), fs=10, color=BLUE)
    d.edge(app, eng, "")
    d.edge(eng, dbm, "")
    d.edge(eng, pipe, "", exit=(0.5, 1), entry=((360 - 25) / 640, 0))
    cont = d.group(20, 304, 650, 222, "", pal=("#FAFAFA", "#BBBBBB"), dashed=True)
    d.edge(pipe, cont, "ghép", exit=(0.5, 1), entry=(0.5, 0), fs=10, label_bg=True)
    lw, lxs, ly = 206, [27, 242, 457], [318, 422]
    texts = [
        ("l1", H("Tầng 1. Dữ liệu và hồ sơ", "LearnerState<br>ServingParams: α, hệ số p̂, prior<br>"
                                           "<i>ngoại tuyến: xử lý nhật ký</i>")),
        ("l2", H("Tầng 2. Kho tri thức", "V2Content: đoạn, ngân hàng bài<br>BankReview: bài bị loại<br>"
                                       "<i>ngoại tuyến: dựng kho, vector BGE</i>")),
        ("l3", H("Tầng 3. Truy xuất thích ứng", "AdaptiveOldRetriever<br>QueryRewriter, BGE,<br>cross-encoder")),
        ("l4", H("Tầng 4. Gợi ý, kế hoạch ZPD", "V2Recommender: p̂, dải ZPD<br>luồng vòng sinh: d*, chia nhóm,<br>"
                                              "GeneratorCurve")),
        ("l5", H("Tầng 5. Sinh, Socratic", "LLMGenerator, GenerationContext<br>SocraticTutor<br>kết nối LLM "
                                         "(OpenRouter, Ollama)")),
        ("l6", H("Tầng 6. Chấm, cập nhật", "bộ chấm, bộ kiểm tra bước<br>PriorFeedbackLoop (EMA)<br>"
                                         "cập nhật Elo bài sinh")),
    ]
    L = {}
    for i, (pal, t) in enumerate(texts):
        L[pal] = d.box(lxs[i % 3], ly[i // 3], lw, 92, t, pal=pal, fs=11, spacing=4)
    art = d.doc(25, 566, 270, 72, "<b>Tệp mô hình (chỉ đọc)</b><br>tham số · kho đoạn · ngân hàng bài<br>"
                                  "ma trận vector · đường cong bộ sinh",
                pal=("#FFFFFF", "#666666"), fs=10)
    llm = d.cloud(305, 562, 170, 80, "LLM qwen/qwen3-32b<br>(OpenRouter)", fs=11)
    pg_ = d.cylinder(495, 566, 170, 72, H("PostgreSQL 16", "11 bảng"), fs=11)
    d.edge(L["l5"], llm, "HTTPS", exit=((390 - 242) / lw, 1), entry=(0.5, 0.06), fs=10)
    d.edge(dbm, pg_, "", exit=(1, 0.5), entry=(1, 0.5),
           pts=[(692, d.P(dbm, 1, 0.5)[1]), (692, d.P(pg_, 1, 0.5)[1])])
    d.text(560, 541, 128, 20, "SQLAlchemy", fs=10, align="right")
    d.edge(art, pipe, "", exit=(0, 0.5), entry=(0, 0.5), dashed=True,
           pts=[(4, d.P(art, 0, 0.5)[1]), (4, d.P(pipe, 0, 0.5)[1])])
    d.text(8, 541, 150, 20, "nạp khi khởi động", fs=10, align="left")
    d.save(OUT / "h3_6_kien_truc_mo_dun.drawio")


# ---------------------------------------------------------------- Hình 3.7: sơ đồ triển khai
def h3_7():
    d = Diagram("h3_7_trien_khai", font_size=11)
    br = d.box(250, 10, 190, 40, H("Trình duyệt web", "giáo viên, học sinh"), pal="white", fs=11)
    d.cube(10, 76, 670, 420, "Máy chủ demo: Docker Desktop", pal=("#F7F7F7", "#888888"), fs=11, align="left")
    d.cube(25, 110, 310, 372, "moodle-docker", pal=("#FFFFFF", "#777777"), fs=11, align="left")
    d.cube(355, 110, 310, 372, "deploy (docker compose)", pal=("#FFFFFF", "#777777"), fs=11, align="left")
    web = d.box(40, 146, 280, 184, "<b>webserver</b>: php-apache 8.3, Moodle 5.3.1+", pal=("#F5F5F5", "#666666"),
                fs=11, valign="top", spacing=6)
    d.doc(55, 180, 250, 50, "<b>cron Moodle</b>: tác vụ đồng bộ<br>của plugin (15 phút/lần)",
          pal="white", fs=10)
    plg = d.doc(55, 244, 250, 72, "<b>plugin local_aitutor</b> (2026121101)<br>trang giáo viên, luyện tập, hồ sơ<br>"
                                  "lớp client → host.docker.internal:8800", pal=("#EEF3FA", BLUE),
                fs=10)
    mdb = d.cylinder(40, 360, 280, 96, H("db: PostgreSQL", "CSDL Moodle + 3 bảng local_aitutor_*"), fs=11)
    sdb = d.cylinder(370, 146, 280, 80, H("db: postgres:16-alpine", "rag_ai_tutor, 11 bảng"), fs=11)
    svc = d.box(370, 256, 280, 206, "<b>service</b>: FastAPI + uvicorn, Python 3.11<br>cổng 8800 → 8000",
                pal=("#F5F5F5", "#666666"), fs=11, valign="top", spacing=6)
    d.doc(385, 304, 250, 42, "mã dịch vụ: API, ServiceEngine, V2Pipeline, CSDL", pal="white", fs=10)
    d.doc(385, 354, 250, 42, "tệp mô hình và dữ liệu<br>(gắn chỉ đọc)", pal="white", fs=10)
    d.doc(385, 404, 250, 42, "volume service-data: bộ đệm mô hình<br>BGE và cross-encoder", pal="white", fs=10)
    orr = d.cloud(355, 522, 170, 84, "<b>OpenRouter</b><br>qwen/qwen3-32b", fs=11)
    oll = d.cloud(530, 522, 160, 84, "<b>Ollama</b> qwen3:8b<br>(Kaggle T4 qua<br>cloudflared)", fs=10)
    d.edge(br, web, "HTTPS", exit=((300 - 250) / 190, 1), entry=((300 - 40) / 280, 0), fs=10)
    d.edge(web, mdb, "SQL", exit=(0.5, 1), entry=(0.5, 0), fs=10)
    d.edge(plg, svc, "REST/JSON<br>+ Bearer", exit=(1, 0.5), entry=(0, (280 - 256) / 206), fs=10, color=BLUE,
           loff=(0, -18))
    d.edge(svc, sdb, "SQLAlchemy", exit=(0.5, 0), entry=(0.5, 1), fs=10)
    d.edge(svc, orr, "HTTPS", exit=((440 - 370) / 280, 1), entry=(0.5, 0.05), fs=10)
    d.edge(svc, oll, "tùy chọn", exit=((610 - 370) / 280, 1), entry=(0.5, 0.05), fs=10, dashed=True)
    d.save(OUT / "h3_7_trien_khai.drawio")


# ---------------------------------------------------------------- Hình 3.8: lớp pha thiết kế
def h3_8():
    d = Diagram("h3_8_lop_thiet_ke", font_size=11)
    c = [10, 180, 350, 520]
    w = 160
    A, B = 10, 254
    sdb, h_sdb = d.uml(c[0], A, w, "ServiceDatabase", ["engine: SQLAlchemy"],
                       ["create_schema()", "health()", "ensure_learner()", "add_decision()"], fs=11)
    eng, h_eng = d.uml(c[1], A, 330, "ServiceEngine", ["database, pipeline", "socratic_tutor, curve", "id_salt"],
                       ["recommend(), rank_tasks()", "plan_round(), run_round()", "review(), delete_task()",
                        "submit(), sync()", "tutor()", "profile(), profiles()"], fs=11)
    gcv, h_gcv = d.uml(c[3], A, w, "GeneratorCurve", ["model", "levels[5]"], ["point(d*)", "expected_at(d)"],
                       fs=11)
    dss, h_dss = d.uml(c[0], B, w, "DatabaseStateStore", [], ["get(user_id)", "apply_canonical_event()",
                                                             "register_identity()"], fs=11)
    pip, h_pip = d.uml(c[1], B, 330, "V2Pipeline", ["content, params", "retriever, recommender",
                                                     "generator, feedback"],
                       ["from_artifacts()", "prepare_activity()", "skill_prior()"], fs=11)
    soc, h_soc = d.uml(c[3], B, w, "SocraticTutor", [], ["start(generation)", "submit(session, score)"], fs=11)
    C = B + h_pip + 40
    v2c, h_v2c = d.uml(c[0], C, w, "V2Content", ["frame, worked"], ["load(corpus, bank)"], fs=11)
    spm, h_spm = d.uml(c[1], C, w, "ServingParams", ["alpha = 0,1", "lo, hi, target", "coef[5], priors"],
                       ["load()", "prior(skill)"], fs=11)
    ret, h_ret = d.uml(c[2], C, w, "AdaptiveOldRetriever", ["vectors, encoder", "reranker, rewriter"],
                       ["candidates()", "query_mastery()", "retrieve(k = 5)"], fs=11)
    ses, h_ses = d.uml(c[3], C, w, "SocraticSession", ["question", "follow_up_questions", "turn_index, hint_level",
                                                       "attempts, complete"], fs=11)
    Dy = C + max(h_v2c, h_spm, h_ret, h_ses) + 40
    pfl, h_pfl = d.uml(c[0], Dy, w, "PriorFeedbackLoop", [], ["submit(prior, ...)"], fs=11)
    rec, h_rec = d.uml(c[1], Dy, w, "V2Recommender", ["exercise_bank"], ["mastery()", "recommend()",
                                                                        "score_items()"], fs=11)
    gen, h_gen = d.uml(c[2], Dy, w, "LLMGenerator", ["client, model"], ["generate(context)"], fs=11)
    ctx, h_ctx = d.uml(c[3], Dy, w, "GenerationContext", ["retrieved_docs", "candidate_tasks", "learner_state",
                                                         "constraints"], fs=11)
    Ey = Dy + max(h_pfl, h_rec, h_gen, h_ctx) + 36
    fbl, h_fbl = d.uml(c[0], Ey, w, "FeedbackLoop", [], ["grader(task, answer)", "submit(...)"], fs=11)
    comp = dict(arrow="none", start_arrow="diamond", color="#333333", sw=1.2)
    # ServiceEngine
    d.edge(eng, pip, "", exit=(0.5, 1), entry=(0.5, 0), **comp)
    y_soc = A + h_eng - 30
    d.edge(eng, soc, "", exit=(1, (y_soc - A) / h_eng), entry=(0.5, 0), pts=[(c[3] + w / 2, y_soc)], **comp)
    d.edge(eng, sdb, "", exit=(0, 0.25), entry=(1, (A + 0.25 * h_eng - A) / h_sdb), arrow="open", end_fill=0)
    d.edge(eng, gcv, "", exit=(1, 0.25), entry=(0, (A + 0.25 * h_eng - A) / h_gcv), arrow="open",
           end_fill=0, dashed=True)
    d.edge(dss, sdb, "", exit=(0.5, 0), entry=(0.5, 1), arrow="open", end_fill=0)
    y_p = B + h_dss / 2
    d.edge(pip, dss, "", exit=(0, (y_p - B) / h_pip), entry=(1, 0.5), arrow="open", end_fill=0)
    d.edge(soc, ses, "«tạo»", exit=(0.5, 1), entry=(0.5, 0), arrow="open", end_fill=0, dashed=True, fs=10)
    # V2Pipeline ◆ các thành phần (cây chung gốc)
    x0, yb1, yb2 = c[1] + 165, B + h_pip + 20, Dy - 20
    for tgt, cx in ((v2c, c[0]), (spm, c[1]), (ret, c[2])):
        d.edge(pip, tgt, "", exit=(0.5, 1), entry=(0.5, 0), pts=[(x0, yb1), (cx + w / 2, yb1)], **comp)
    gx = c[1] - 5
    for tgt, cx, gap in ((pfl, c[0], gx), (rec, c[1], gx), (gen, c[2], c[2] - 5)):
        d.edge(pip, tgt, "", exit=(0.5, 1), entry=(0.5, 0),
               pts=[(x0, yb1), (gap, yb1), (gap, yb2), (cx + w / 2, yb2)], **comp)
    d.edge(gen, ctx, "", exit=(1, 0.5), entry=(0, (Dy + h_gen / 2 - Dy) / h_ctx), arrow="open", end_fill=0,
           dashed=True)
    d.edge(pfl, fbl, "", exit=(0.5, 1), entry=(0.5, 0), arrow="block", end_fill=0)
    d.edge(pfl, dss, "", exit=(0, 0.5), entry=(0, 0.5), arrow="open", end_fill=0,
           pts=[(3, d.P(pfl, 0, 0.5)[1]), (3, d.P(dss, 0, 0.5)[1])])
    d.save(OUT / "h3_8_lop_thiet_ke.drawio")


def er_table(d, x, y, w, name, cols, fs=11, pal=("#DAE8FC", "#6C8EBF")):
    return d.uml(x, y, w, name, cols, fs=fs, row_h=17, head_h=24, pal=pal)


# ---------------------------------------------------------------- Hình 3.9: lược đồ CSDL của dịch vụ
def h3_9():
    d = Diagram("h3_9_csdl_dich_vu", font_size=11)
    w = 190
    x1, x2, x3 = 10, 240, 470
    PK = "<u>{}</u>"
    LP, TP, OP = ("#DAE8FC", "#6C8EBF"), ("#FFF2CC", "#D6B656"), ("#F5F5F5", "#666666")
    ms, h_ms = er_table(d, x1, 10, w, "mastery_state", [PK.format("learner_hash") + " PK, FK", "state_json: JSON",
                                                         "version: int", "updated_at"], pal=LP)
    ln_, h_ln = er_table(d, x1, 10 + h_ms + 34, w, "learners", [PK.format("learner_hash") + ": varchar(64)",
                                                                 "created_at"], pal=LP)
    y_af = 10 + h_ms + 34 + h_ln + 34
    af, h_af = er_table(d, x1, y_af, w, "applied_feedback_events",
                        [PK.format("learner_hash, event_id"), "event_fingerprint", "task_id",
                         "applied_at", "UNIQUE (learner_hash, task_id)"], pal=LP)
    y_dl = y_af + h_af + 34
    dl, h_dl = er_table(d, x1, y_dl, w, "decision_log",
                        [PK.format("decision_id"), "learner_hash FK (có thể rỗng)", "endpoint, query",
                         "retrieved_chunks, scores: JSON", "reasons: JSON", "model",
                         "stage_latency_ms: JSON", "latency_ms, created_at"], pal=OP)
    sb, h_sb = er_table(d, x2, 10, w, "submissions",
                        [PK.format("id") + ": bigserial", "task_id FK", "learner_hash FK", "idempotency_key",
                         "request_hash", "answer: JSON", "status, score", "feedback",
                         "mastery_before, mastery_after", "created_at, updated_at",
                         "UNIQUE (learner_hash,", "\u00a0\u00a0\u00a0\u00a0idempotency_key)"], pal=LP)
    y_tt = 10 + h_sb + 40
    tt, h_tt = er_table(d, x2, y_tt, w, "tutor_turns",
                        [PK.format("id") + ": bigserial", "session_id", "learner_hash FK", "task_id FK",
                         "turn_index, role", "content", "score, response: JSON", "created_at"], pal=LP)
    y_ch = y_tt + h_tt + 40
    ch, h_ch = er_table(d, x2, y_ch, w, "chunks", [PK.format("chunk_id"), "doc_id, source", "skill_tag", "text",
                                                    "metadata: JSON"], pal=("#D5E8D4", "#82B366"))
    tk, h_tk = er_table(d, x3, 10, w, "tasks",
                        [PK.format("task_id") + ": varchar(64)", "item_id, skill_tag", "difficulty", "prompt",
                         "response_type", "answer_key (không trả ra API)", "hints, generation: JSON",
                         "mode: practice | socratic", "status", "created_by_hash", "created_at, updated_at"], pal=TP)
    y_td = 10 + h_tk + 34
    td, h_td = er_table(d, x3, y_td, w, "task_difficulty",
                        [PK.format("task_id") + " PK, FK", "source: bank | generated", "requested, initial",
                         "estimate", "answers", "updated_at"], pal=TP)
    y_tc = y_td + h_td + 34
    tc, h_tc = er_table(d, x3, y_tc, w, "task_citations",
                        [PK.format("id") + ": bigserial", "task_id FK", "chunk_id, source, doc_id",
                         "UNIQUE (task_id, chunk_id)"], pal=TP)
    y_as = y_tc + h_tc + 34
    as_, h_as = er_table(d, x3, y_as, w, "assignments",
                         [PK.format("id") + ": bigserial", "task_id FK", "teacher_hash, course_hash",
                          "status: active | hidden", "created_at", "UNIQUE (task_id, course_hash)"], pal=TP)
    one, many = "ERmandOne", "ERzeroToMany"
    er = dict(arrow=one, end_fill=0, color="#555555", sw=1.2)
    # learners side
    d.edge(ms, ln_, "", exit=(0.5, 1), entry=(0.5, 0), arrow=one, start_arrow="ERzeroToOne", end_fill=0,
           color="#555555", sw=1.2)
    d.edge(af, ln_, "", exit=(0.5, 0), entry=(0.5, 1), start_arrow=many, **er)
    y_l = 10 + h_ms + 34 + 24 + 17 * 0.5
    d.edge(dl, ln_, "", exit=(0, 0.5), entry=(0, (y_l - (10 + h_ms + 34)) / h_ln), start_arrow=many,
           pts=[(4, d.P(dl, 0, 0.5)[1]), (4, y_l)], **er)
    d.edge(sb, ln_, "", exit=(0, (y_l - 10) / h_sb), entry=(1, (y_l - (10 + h_ms + 34)) / h_ln),
           start_arrow=many, **er)
    y_l2 = 10 + h_ms + 34 + h_ln - 10
    d.edge(tt, ln_, "", exit=(0, 0.3), entry=(1, (y_l2 - (10 + h_ms + 34)) / h_ln), start_arrow=many,
           pts=[(x1 + w + 14, d.P(tt, 0, 0.3)[1]), (x1 + w + 14, y_l2)], **er)
    # tasks side
    y_t = 10 + 24 + 17 * 0.5
    d.edge(sb, tk, "", exit=(1, (y_t - 10) / h_sb), entry=(0, (y_t - 10) / h_tk), start_arrow=many, **er)
    y_t2 = 10 + h_tk - 20
    d.edge(tt, tk, "", exit=(1, 0.3), entry=(0, (y_t2 - 10) / h_tk), start_arrow=many,
           pts=[(x2 + w + 14, d.P(tt, 1, 0.3)[1]), (x2 + w + 14, y_t2)], **er)
    d.edge(td, tk, "", exit=(0.5, 0), entry=(0.5, 1), arrow=one, start_arrow="ERzeroToOne", end_fill=0,
           color="#555555", sw=1.2)
    xr1, xr2 = x3 + w + 12, x3 + w + 24
    y_tk_a, y_tk_c = 10 + 0.3 * h_tk, 10 + 0.55 * h_tk
    d.edge(tc, tk, "", exit=(1, 0.5), entry=(1, 0.55), start_arrow=many,
           pts=[(xr1, d.P(tc, 1, 0.5)[1]), (xr1, y_tk_c)], **er)
    d.edge(as_, tk, "", exit=(1, 0.5), entry=(1, 0.3), start_arrow=many,
           pts=[(xr2, d.P(as_, 1, 0.5)[1]), (xr2, y_tk_a)], **er)
    d.edge(ch, tc, "", exit=(1, 0.3), entry=(0, 0.5), arrow="none", dashed=True, color="#777777",
           pts=[(x2 + w + 20, d.P(ch, 1, 0.3)[1]), (x2 + w + 20, d.P(tc, 0, 0.5)[1])])
    d.text(x2, y_ch + h_ch + 6, w + 30, 30, "nét đứt: chunk_id liên kết logic,<br>không khai báo khóa ngoại", fs=10,
           italic=True, align="left")
    d.save(OUT / "h3_9_csdl_dich_vu.drawio")


# ---------------------------------------------------------------- Hình 3.10: bảng của plugin và liên kết với dịch vụ
def h3_10():
    d = Diagram("h3_10_csdl_plugin", font_size=11)
    w = 200
    xs = [12, 242, 472]
    PK = "<u>id</u>: bigint"
    MP = ("#E1D5E7", "#9673A6")
    Y = 10
    tk, h_tk = er_table(d, xs[0], Y, w, "local_aitutor_task",
                        [PK, "courseid FK, createdby FK", "taskid (UNIQUE)", "itemid, skilltag", "difficulty",
                         "prompt, hints, question", "reason, docids, citations", "mode, status",
                         "timecreated, timemodified"], pal=MP)
    at, h_at = er_table(d, xs[1], Y, w, "local_aitutor_attempt",
                        [PK, "courseid FK, userid FK", "taskid", "idempotencykey (UNIQUE)", "source, answer, rtms",
                         "status: pending | graded | …", "correct, score, feedback", "masterybefore, masteryafter",
                         "error, timecreated, timemodified"], pal=MP)
    tu, h_tu = er_table(d, xs[2], Y, w, "local_aitutor_turn",
                        [PK, "courseid FK, userid FK", "taskid, sessionid", "clientkey", "role, content",
                         "status, complete", "timecreated"], pal=MP)
    Ys = Y + max(h_tk, h_at, h_tu) + 70
    SP = ("#FFFFFF", "#888888")
    s1 = d.box(xs[0], Ys, w, 44, H("tasks (dịch vụ)", "task_id; answer_key chỉ ở đây"), pal=SP, fs=11, dashed=True)
    s2 = d.box(xs[1], Ys, w, 44, H("submissions (dịch vụ)", "idempotency_key, learner_hash"), pal=SP, fs=11,
               dashed=True)
    s3 = d.box(xs[2], Ys, w, 44, H("tutor_turns (dịch vụ)", "session_id, learner_hash"), pal=SP, fs=11, dashed=True)
    for a, b_, lab in ((tk, s1, "taskid = task_id"), (at, s2, "idempotencykey = idempotency_key;<br>"
                                                               "userid → HMAC (plugin) → HMAC (dịch vụ)"),
                       (tu, s3, "sessionid → HMAC = session_id")):
        d.edge(a, b_, lab, exit=(0.5, 1), entry=(0.5, 0), arrow="none", dashed=True, color="#777777", fs=10)
    d.text(12, Ys + 52, 660, 34, "courseid → course.id, userid và createdby → user.id (bảng lõi của Moodle). Nét đứt: "
                                 "khớp qua REST, không có khóa ngoại giữa hai CSDL; đáp án không lưu ở Moodle.",
           fs=10, italic=True, align="left")
    d.save(OUT / "h3_10_csdl_plugin.drawio")


# ---------------------------------------------------------------- Hình 3.11: CSDL vector và metadata
def h3_11():
    d = Diagram("h3_11_vector_metadata", font_size=11)
    TL = ("#D0F0EF", "#3A8F8B")
    GR = ("#D5E8D4", "#82B366")
    npz, h_npz = er_table(d, 10, 10, 190, "Ma trận vector", [
        "<u>chunk_ids</u>: str[4 702]", "vectors: float32[4 702 × 384]", "bge-small-en-v1.5, chuẩn hóa L2",
        "cùng thứ tự với bài giải mẫu:", "Khan 2 349, GSM8K 1 892,", "MATH 461"], pal=TL)
    cor, h_cor = er_table(d, 250, 10, 205, "Kho đoạn tri thức", [
        "14 931 đoạn", "<u>chunk_id</u>: khan:…#0, …#h1", "doc_id (bài gốc)", "source: khan | gsm8k | math",
        "content_type: worked_example |", "\u00a0\u00a0hint_step", "skill_tag, skill_tags[]",
        "khan_slug, problem_type", "difficulty ∈ (0; 1), level 1–5", "difficulty_source, _n, _reliable",
        "p_correct_hist (Junyi)", "answer, answer_type", "text, token_count ≤ 512", "licence"], pal=GR)
    bank, h_bank = er_table(d, 505, 10, 185, "Ngân hàng bài tập", [
        "3 956 bài: Khan 2 064,", "\u00a0\u00a0GSM8K 1 892", "<u>chunk_id</u>: …#q", "doc_id (bài gốc)", "source: khan | gsm8k", "content_type = exercise",
        "skill_tag, skill_tags[]", "difficulty, difficulty_level", "p_correct_hist", "text (đề bài)",
        "answer, answer_type", "licence"], pal=GR)
    rv = d.box(505, 10 + h_bank + 24, 185, 56, H("Rà soát bài–kỹ năng", "bỏ 546 / 4 105 cặp bài–kỹ năng lệch khi chọn bài"),
               pal=("#F8CECC", "#B85450"), fs=11)
    d.edge(rv, bank, "", exit=(0.5, 0), entry=(0.5, 1), arrow="open", end_fill=0, dashed=True)
    y1 = 10 + 24 + 17 * 0.5
    d.edge(npz, cor, "", exit=(1, (y1 - 10) / h_npz), entry=(0, (y1 + 17 - 10) / h_cor), arrow="none",
           pts=[(225, y1), (225, y1 + 17)])
    d.text(201, y1 - 15, 24, 12, "1–1", fs=9)
    y2 = 10 + 24 + 17 * 2.5
    d.edge(bank, cor, "doc_id", exit=(0, (y2 - 10) / h_bank), entry=(1, (y2 - 10) / h_cor), arrow="none",
           fs=10, loff=(0, -9), label_bg=False)
    qn = ("<b>Tra cứu khi truy xuất</b><br>1. candidates(k): chỉ số các bài giải mẫu có kỹ năng k "
          "(lưu đệm cùng tâm cụm centroid<sub>k</sub>)<br>2. q = BGE(tiền tố truy vấn + câu truy vấn), 384 chiều<br>"
          "3. sim = vectors[idx] · q (cosine vì đã chuẩn hóa)<br>4. 50 đoạn cao nhất → cross-encoder")
    d.box(10, 10 + h_npz + 24, 190, 140, qn, pal=NOTE, fs=10, align="left", valign="top", dashed=True, spacing=6)
    yb = max(10 + h_cor, 10 + h_bank + 24 + 56) + 16
    d.box(250, yb, 440, 40, "Bảng <b>chunks</b> (PostgreSQL): dịch vụ chép chunk_id, doc_id, source, skill_tag, text, "
                           "metadata lúc khởi động để tra nguồn trích dẫn", pal=("#F5F5F5", "#666666"), fs=10)
    d.save(OUT / "h3_11_vector_metadata.drawio")


# ---------------------------------------------------------------- Hình 3.12: từ điển ánh xạ kỹ năng
def h3_12():
    d = Diagram("h3_12_tu_dien_ky_nang", font_size=11)
    s1 = d.box(10, 20, 170, 70, H("ASSISTments 2009, 2012", "tên kỹ năng trong nhật ký (199)<br>"
                                                           "<i>Addition and Subtraction Fractions</i>"), fs=10)
    s2 = d.box(10, 130, 170, 70, H("Khan Academy / Junyi", "slug của mẫu bài<br><i>adding_fractions</i>"), fs=10)
    s3 = d.box(10, 280, 170, 60, H("GSM8K, MATH", "nội dung đề bài"), fs=10)
    dic, h_dic = er_table(d, 240, 10, 215, "Từ điển kỹ năng (v1.1, 403 dòng)", [
        "source_dataset, source_skill", "canonical_tag", "khan_slug, khan_types",
        "method: manual_review, rule_confirmed,", "\u00a0\u00a0template_only, …", "confidence: high | medium | low",
        "template_status, review", "junyi_responses, junyi_accuracy", "note: lý do khi không ánh xạ"],
        pal=("#E1D5E7", "#9673A6"))
    fb = d.box(240, 10 + h_dic + 20, 215, 50, "Mẫu Khan không có trong từ điển: <b>khan:&lt;slug&gt;</b> hoặc "
                                             "<b>junyi:&lt;chủ đề&gt;</b>", pal=("#F5F5F5", "#666666"), fs=10)
    rl = d.box(240, 280, 215, 60, H("SkillMapper.tag_text", "luật regex include / exclude theo môn và mức"), fs=10,
               pal=("#F5F5F5", "#666666"))
    tg = d.box(505, 110, 185, 120, "<b>skill_tag chuẩn</b><br>144 nhãn trong kho: 85 từ từ điển, 35 khan:…, "
                                    "24 junyi:…; 138 nhãn còn bài sau rà soát", pal=("#FFF2CC", "#D6B656"), fs=11)
    uses = ["nhật ký tương tác (interactions_*.parquet)", "đoạn tri thức, ngân hàng bài (skill_tags)",
            "hồ sơ: M theo kỹ năng, prior Junyi", "chủ đề giáo viên chọn khi tạo vòng"]
    ys = [256, 298, 340, 382]
    ub = [d.box(505, y, 185, 34, t, fs=10, pal="white") for t, y in zip(uses, ys)]
    d.edge(s1, dic, "source_skill", exit=(1, 0.5), entry=(0, (55 - 10) / h_dic), fs=10, lpos=-0.1)
    d.edge(s2, dic, "khan_slug", exit=(1, 0.5), entry=(0, (165 - 10) / h_dic), fs=10, lpos=-0.1)
    d.edge(s2, fb, "", exit=(0.5, 1), entry=(0, 0.5), pts=[(95, d.P(fb, 0, 0.5)[1])])
    d.edge(s3, rl, "", exit=(1, 0.5), entry=(0, 0.5))
    d.edge(dic, tg, "", exit=(1, (140 - 10) / h_dic), entry=(0, (140 - 110) / 120))
    yt = d.P(tg, 0, 0.8)[1]
    d.edge(fb, tg, "", exit=(1, 0.5), entry=(0, 0.8), pts=[(480, d.P(fb, 1, 0.5)[1]), (480, yt)])
    d.edge(rl, tg, "", exit=(1, 0.5), entry=(0, 0.8), pts=[(480, d.P(rl, 1, 0.5)[1]), (480, yt)])
    for b_ in ub:
        d.edge(tg, b_, "", exit=(1, 0.9), entry=(1, 0.5), pts=[(700, d.P(tg, 1, 0.9)[1]), (700, d.P(b_, 1, 0.5)[1])],
               arrow="open", end_fill=0)
    d.box(10, 430, 680, 30, "Ví dụ: Addition and Subtraction Fractions → <b>Addition-and-Subtraction-Fractions</b> ← "
                            "adding_fractions, adding_and_subtracting_fractions (manual_review, high)", pal=NOTE,
          fs=10, dashed=True)
    d.save(OUT / "h3_12_tu_dien_ky_nang.drawio")


# ---------------------------------------------------------------- Hình 3.13: quy trình RAG hai giai đoạn (thiết kế)
def h3_13():
    d = Diagram("h3_13_rag_hai_giai_doan", font_size=11)
    X, W = 30, 330
    inp = d.box(X, 10, W, 46, H("Đầu vào", "kỹ năng k, mức ℓ (hoặc mastery M), bài gốc cần loại"), pal="gray", fs=11)
    q1 = d.box(X, 76, W, 58, H("query()", "“A student with mastery {M} on {skill} needs a worked example at "
                                         "difficulty level {ℓ} of 5.”"), fs=11)
    q2 = d.box(X, 154, W, 40, "<b>QueryRewriter.rewrite()</b>: chuẩn hóa câu chữ, giữ số và LaTeX", fs=11)
    q3 = d.box(X, 214, W, 40, "<b>BGE encode_queries</b>: tiền tố truy vấn → q ∈ ℝ<sup>384</sup>", fs=11)
    g1 = d.box(X, 286, W, 58, H("Giai đoạn 1: truy hồi dày", "candidates(k) → sim = V[idx] · q → 50 đoạn cao nhất "
                                                          "(hòa: chunk_id)"), pal="l3", fs=11)
    g2 = d.box(X, 364, W, 58, H("Giai đoạn 2: xếp lại", "cross-encoder ms-marco-MiniLM-L-6-v2: ce(câu truy vấn, "
                                                     "đoạn) cho 50 đoạn"), pal="l3", fs=11)
    sc = d.box(X, 442, W, 72, H("Điểm thích ứng (Adaptive-Linear)", "sem = minmax(ce); prof = clip((cos(v, centroid<sub>k"
                                                               "</sub>) + 1)/2)<br>score = 0,35·sem + 0,65·prof·"
                                                               "ZPD(d − M), d lấy từ kho"), pal="l3", fs=11)
    out = d.box(X, 534, W, 46, H("Đầu ra D′", "sắp theo score, bỏ tài liệu của bài gốc → 5 đoạn đầu"), pal="l5",
                fs=11)
    for a, b_ in ((inp, q1), (q1, q2), (q2, q3), (q3, g1), (g1, g2), (g2, sc), (sc, out)):
        d.edge(a, b_, "", exit=(0.5, 1), entry=(0.5, 0))
    npz = d.cylinder(420, 270, 240, 70, H("Ma trận vector", "4 702 vector bài giải mẫu"), pal=("#D0F0EF",
                                                                                                 "#3A8F8B"), fs=10)
    cor = d.cylinder(420, 360, 240, 64, H("Kho đoạn tri thức", "văn bản, độ khó d, kỹ năng"), pal="l2", fs=10)
    d.edge(npz, g1, "", exit=(0, 0.5), entry=(1, 0.5), dashed=True, arrow="open", end_fill=0)
    d.edge(cor, g2, "", exit=(0, 0.5), entry=(1, 0.5), dashed=True, arrow="open", end_fill=0)
    zp = ("<b>ZPD(δ), δ = d − M</b><br>1,0 khi 0,05 ≤ δ ≤ 0,30<br>0,7 khi −0,10 ≤ δ &lt; 0,05<br>"
          "0,5 khi 0,30 &lt; δ ≤ 0,50<br>0,3 khi δ &lt; −0,10<br>0,2 khi δ &gt; 0,50")
    d.box(420, 446, 240, 110, zp, pal=NOTE, fs=10, align="left", valign="top", dashed=True, spacing=6)
    d.box(420, 76, 240, 100, "<b>M theo nơi gọi</b><br>vòng sinh: M = clip((ℓ − 1)/5; 0,02; 0,98), ℓ là mức "
                             "khớp với d* của nhóm<br>/generate không kèm độ khó: M của học sinh<br><br>"
                             "<b>Độ trễ CPU</b>: trung vị 1,6 s; p95 3,1 s", pal=NOTE, fs=10, align="left",
          valign="top", dashed=True, spacing=6)
    d.save(OUT / "h3_13_rag_hai_giai_doan.drawio")


# ---------------------------------------------------------------- Hình 3.14: pipeline gợi ý và cơ chế giải thích
def h3_14():
    d = Diagram("h3_14_goi_y_giai_thich", font_size=11)
    i1 = d.box(10, 10, 215, 66, H("Kho của lớp", "assignments active, tasks approved:<br>bài ngân hàng + bài sinh "
                                               "đã duyệt"), pal="l2", fs=10)
    i2 = d.box(242, 10, 215, 66, H("Hồ sơ người học", "M, n theo kỹ năng (mastery_state);<br>chưa luyện: prior "
                                                    "Junyi"), pal="l1", fs=10)
    i3 = d.box(474, 10, 215, 66, H("Độ khó hiện tại", "ngân hàng: d cố định, p_correct_hist<br>bài sinh: d̂ theo "
                                                    "Elo (task_difficulty)"), pal="l6", fs=10)
    f = d.box(110, 104, 480, 40, "<b>Lọc</b>: bỏ bài đã nộp, bài trùng mẫu đã gặp (seen), bài ẩn; nhóm theo kỹ năng",
              fs=10)
    e = d.box(110, 168, 480, 58, H("Xác suất làm đúng", "e = p_correct_hist (ngân hàng) | 1 − d̂ (bài sinh), kẹp "
                                                       "[0,02; 0,98]<br>p̂ = σ(c₀ + c_M·logit M + c_e·logit e + "
                                                       "c_n·ln(1 + n) + c_se·se)"), pal="l4", fs=10)
    r = d.box(110, 250, 480, 40, "<b>Xếp hạng</b>: fit = 1 − |p̂ − 0,7| / 0,7; sắp giảm dần (hòa: task_id); lấy k bài",
              pal="l4", fs=10)
    rs = d.box(110, 314, 480, 58, H("Lý do (reason) trả về và ghi decision_log",
                                    "source, mastery, mastery_source, delta = d − M, p̂, zpd_band, cold_start"),
               pal="gray", fs=10)
    for a in (i1, i2, i3):
        d.edge(a, f, "", exit=(0.5, 1), entry=((d.P(a, 0.5, 1)[0] - 110) / 480, 0) if 110 <= d.P(a, 0.5, 1)[0] <= 590
               else (0.5, 0), pts=None if 110 <= d.P(a, 0.5, 1)[0] <= 590 else
               [(d.P(a, 0.5, 1)[0], 90), (350, 90)])
    for a, b_ in ((f, e), (e, r), (r, rs)):
        d.edge(a, b_, "", exit=(0.5, 1), entry=(0.5, 0))
    t = d.box(10, 400, 330, 70, H("Giáo viên (tổng quan, bài tập)", "chip dải + “thành thạo {kỹ năng} 0,62, độ khó bài "
                                                                  "0,70 (Δ = +0,08), khả năng làm đúng dự đoán 71%.”"),
              pal="white", fs=10)
    l_ = d.box(360, 400, 330, 70, H("Học sinh (Luyện tập)", "chip dải + “Khả năng bạn làm đúng: khoảng 71%” + "
                                                          "thành thạo, độ khó; nguồn trích dẫn của bài"),
               pal="white", fs=10)
    d.edge(rs, t, "", exit=(0.25, 1), entry=(0.5, 0), pts=[(230, 386), (175, 386)])
    d.edge(rs, l_, "", exit=(0.75, 1), entry=(0.5, 0), pts=[(470, 386), (525, 386)])
    bands = [("l6", "Còn khó<br>p̂ &lt; 0,35"), ("l3", "Thử thách<br>[0,35; 0,5)"), ("l2", "<b>Vừa sức</b><br>[0,5; 0,8]"),
             ("l1", "Sát trình độ<br>(0,8; 0,9]"), ("gray", "Ôn lại<br>p̂ &gt; 0,9")]
    bw = 680 / 5
    for i, (pal, txt) in enumerate(bands):
        d.box(10 + i * bw, 490, bw, 42, txt, pal=pal, fs=10, rounded=False)
    d.text(10, 534, 680, 18, "zpd_band → nhãn hiển thị: hard, stretch, in, near, easy (đọc từ trái sang phải)", fs=10,
           italic=True)
    d.save(OUT / "h3_14_goi_y_giai_thich.drawio")


# ---------------------------------------------------------------- Hình 3.15: máy trạng thái hội thoại Socratic
def h3_15():
    d = Diagram("h3_15_trang_thai_socratic", font_size=11)
    d.circle(300, 10, 20)
    s = d.box(220, 70, 180, 64, "<b>Đang hỏi bước i</b><br>lượt sai &lt; 4, n &lt; 12", pal="l5", fs=11, arc=14)
    ok = d.box(40, 250, 190, 56, "<b>Hoàn thành</b><br>status = correct", pal="l2", fs=11, arc=14)
    lim = d.box(390, 250, 190, 56, "<b>Dừng</b><br>status = limit_reached", pal="gray", fs=11, arc=14)
    d.free_edge(310, 30, 310, 70, "start(generation)", "endArrow=block;endFill=1;strokeColor=#333333;strokeWidth=1.2;"
                                                       "labelBackgroundColor=#FFFFFF;align=left;spacingLeft=6;",
                fs=10)
    d.edge(s, s, "[bước đúng, n &lt; 12]<br>/ next_step, i + 1", exit=(1, 0.3), entry=(1, 0.75), fs=10,
           pts=[(450, d.P(s, 1, 0.3)[1]), (450, d.P(s, 1, 0.75)[1])], lpos=0.0, loff=(62, 0))
    d.edge(s, s, "[bước sai, còn lượt]<br>/ hint, lượt sai + 1", exit=(0, 0.3), entry=(0, 0.75), fs=10,
           pts=[(170, d.P(s, 0, 0.3)[1]), (170, d.P(s, 0, 0.75)[1])], lpos=0.0, loff=(-62, 0))
    d.edge(s, ok, "[khớp đáp án cuối]", exit=(0.3, 1), entry=(0.5, 0), fs=10,
           pts=[(274, 200), (135, 200)], lpos=0.3)
    d.edge(s, lim, "[đủ 4 lượt sai hoặc n = 12]", exit=(0.7, 1), entry=(0.5, 0), fs=10,
           pts=[(346, 200), (485, 200)], lpos=0.3)
    e1 = d.end_state(122, 340)
    e2 = d.end_state(472, 340)
    d.edge(ok, e1, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(lim, e2, "", exit=(0.5, 1), entry=(0.5, 0))
    d.box(20, 390, 580, 46, "Mỗi tin nhắn: chấm theo đáp án cuối → kiểm tra bước bằng cách thay đáp án → LLM viết lời "
                            "đáp (tối đa 3 lần). Tin nhắn tới phiên đã kết thúc bị từ chối (409).", pal=NOTE, fs=10,
          dashed=True)
    d.save(OUT / "h3_15_trang_thai_socratic.drawio")


# ---------------------------------------------------------------- Hình 3.16: máy trạng thái nhiệm vụ
def h3_16():
    d = Diagram("h3_16_trang_thai_nhiem_vu", font_size=11)
    d.circle(320, 10, 20)
    nr = d.box(10, 110, 170, 56, "<b>needs_review</b><br>đề trống, chờ sửa", pal="l6", fs=11, arc=14)
    dr = d.box(245, 110, 170, 56, "<b>draft</b><br>chờ giáo viên duyệt", pal="l5", fs=11, arc=14)
    ap = d.box(480, 110, 170, 56, "<b>approved</b><br>giao bài active", pal="l2", fs=11, arc=14)
    rj = d.box(245, 270, 170, 50, "<b>rejected</b>", pal="gray", fs=11, arc=14)
    hd = d.box(480, 270, 170, 50, "<b>hidden</b><br>chỉ bài ngân hàng", pal="l1", fs=11, arc=14)
    d.free_edge(330, 30, 330, 110, "[đạt mọi kiểm tra]", "endArrow=block;endFill=1;strokeColor=#333333;"
                                                         "strokeWidth=1.2;labelBackgroundColor=#FFFFFF;", fs=10,
                lpos=-0.2)
    d.free_edge(320, 20, 95, 110, "[sinh thất bại sau 3 lần]", "endArrow=block;endFill=1;strokeColor=#333333;"
                                                                "strokeWidth=1.2;labelBackgroundColor=#FFFFFF;"
                                                                "rounded=0;", pts=[(95, 20)], fs=10, lpos=0.0)
    d.free_edge(340, 20, 565, 110, "[bài ngân hàng vào kho]", "endArrow=block;endFill=1;strokeColor=#333333;"
                                                               "strokeWidth=1.2;labelBackgroundColor=#FFFFFF;"
                                                               "rounded=0;", pts=[(565, 20)], fs=10, lpos=0.0)
    d.edge(nr, dr, "edit", fs=10, exit=(1, 0.5), entry=(0, 0.5))
    d.edge(dr, ap, "approve<br>[có đáp án]", fs=10, exit=(1, 0.5), entry=(0, 0.5))
    d.edge(dr, dr, "edit", exit=(0.2, 1), entry=(0.4, 1), fs=10, pts=[(279, 196), (313, 196)], lpos=0.0,
           loff=(0, 10))
    d.edge(dr, rj, "reject", exit=(0.7, 1), entry=(0.7, 0), fs=10)
    d.edge(nr, rj, "reject", exit=(0.5, 1), entry=(0, 0.5), fs=10, pts=[(95, 295)], lpos=0.2)
    d.edge(ap, hd, "hide", exit=(0.3, 1), entry=(0.3, 0), fs=10)
    d.edge(hd, ap, "show", exit=(0.7, 0), entry=(0.7, 1), fs=10)
    ed = d.end_state(317, 370)
    d.edge(rj, ed, "DELETE", exit=(0.5, 1), entry=(0.5, 0), fs=10)
    d.box(10, 420, 640, 46, "approve, edit, reject chỉ áp dụng cho draft và needs_review; approve cần đề và đáp án. "
                            "DELETE /tasks/{id} xóa bài sinh ở bất kỳ trạng thái nào nếu chưa có bài làm hay lượt "
                            "Socratic (kèm trích dẫn, giao bài, độ khó); bài ngân hàng chỉ ẩn, không xóa.", pal=NOTE,
          fs=10, dashed=True)
    d.save(OUT / "h3_16_trang_thai_nhiem_vu.drawio")


# ---------------------------------------------------------------- Hình 3.17: tích hợp mô hình và luồng suy luận trực tuyến
def h3_17():
    d = Diagram("h3_17_tich_hop_suy_luan", font_size=11)
    d.text(10, 4, 205, 20, "<b>Ngoại tuyến (Chương 2)</b>", fs=11)
    d.text(240, 4, 190, 20, "<b>Khởi động dịch vụ</b>", fs=11)
    d.text(455, 4, 235, 20, "<b>Trực tuyến (mỗi yêu cầu)</b>", fs=11)
    off = [("l1", H("Tầng 1", "3 bộ nhật ký → α = 0,1; 5 hệ số p̂; ZPD [0,5; 0,8]; prior kỹ năng")),
           ("l2", H("Tầng 2", "kho tri thức, ngân hàng bài, độ khó; vector BGE")),
           ("l3", H("Tầng 3", "chọn Adaptive-Linear: β = 0,65, 50 ứng viên, không CF")),
           ("l5", H("Tầng 5", "đo đường cong độ khó của qwen3-32b"))]
    files = ["Tệp tham số", "Kho đoạn<br>Ngân hàng bài<br>Ma trận vector",
             "Tệp tham số (phần truy xuất)", "Đường cong bộ sinh"]
    ys = [30, 136, 266, 372]
    ob = []
    for (pal, t), fn, y in zip(off, files, ys):
        b_ = d.box(10, y, 205, 56, t, pal=pal, fs=10)
        fl = d.doc(30, y + 62, 165, 28 if "<br>" not in fn else 40, fn, pal=("#FFFFFF", "#888888"), fs=9)
        d.edge(b_, fl, "", exit=(0.5, 1), entry=(0.5, 0))
        ob.append(fl)
    st = d.box(240, 120, 190, 210, "<b>ServiceEngine khởi tạo V2Pipeline</b><br><br>"
                                   "• đọc tham số, kho, ngân hàng (bỏ 546 cặp bài–kỹ năng lệch)<br>• kiểm tra mã đoạn khớp "
                                   "bài giải mẫu<br>• nạp BGE, cross-encoder<br>• tạo bảng, chép chunks<br>"
                                   "• chọn đường cong của mô hình sinh", pal=("#F2F2F2", "#666666"), fs=10,
               align="left", valign="top", spacing=6)
    for fl in ob:
        d.edge(fl, st, "", exit=(1, 0.5), entry=(0, (min(max(d.P(fl, 1, 0.5)[1], 130), 320) - 120) / 210),
               dashed=True, arrow="open", end_fill=0,
               pts=None if 130 <= d.P(fl, 1, 0.5)[1] <= 320 else [(222, d.P(fl, 1, 0.5)[1]),
                                                                  (222, min(max(d.P(fl, 1, 0.5)[1], 130), 320))])
    eps = [("l4", "/tasks/rank, /recommend", "V2Recommender: p̂, fit, lý do"),
           ("l4", "/rounds/plan, /rounds", "luồng vòng sinh: d*, nhóm, đường cong → Tầng 3 → Tầng 5 (sinh, kiểm tra)"),
           ("l5", "/tutor", "SocraticTutor, bộ kiểm tra bước, LLM viết lời đáp"),
           ("l6", "/submit, /sync", "chấm, EMA (α = 0,1), Elo phía bài sinh"),
           ("l1", "/profile, /profiles", "M theo kỹ năng, nhãn mức thành thạo")]
    yy = 30
    eb = []
    for pal, ep, body in eps:
        b_ = d.box(455, yy, 235, 58, H(ep, body), pal=pal, fs=10)
        eb.append(b_)
        yy += 70
    for b_ in eb:
        d.edge(st, b_, "", exit=(1, (min(max(d.P(b_, 0, 0.5)[1], 130), 320) - 120) / 210), entry=(0, 0.5),
               pts=None if 130 <= d.P(b_, 0, 0.5)[1] <= 320 else [(442, min(max(d.P(b_, 0, 0.5)[1], 130), 320)),
                                                                  (442, d.P(b_, 0, 0.5)[1])])
    d.box(455, yy + 4, 235, 40, "Mọi yêu cầu ghi <b>decision_log</b>: tài liệu, điểm, lý do, độ trễ từng tầng",
          pal=NOTE, fs=10, dashed=True)
    d.save(OUT / "h3_17_tich_hop_suy_luan.drawio")


if __name__ == "__main__":
    only = set(sys.argv[2:])
    funcs = [v for k, v in sorted(globals().items()) if k.startswith("h3_") and callable(v)]
    for f in funcs:
        if not only or f.__name__ in only:
            f()
    print("ok")
