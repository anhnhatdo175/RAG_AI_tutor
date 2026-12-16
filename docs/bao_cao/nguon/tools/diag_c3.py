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


# ---------------------------------------------------------------- Hình 3.1: use case tổng quát (chỉ tác nhân người dùng, không UC ẩn)
def h3_1():
    d = Diagram("h3_1_use_case", font_size=11)
    d.group(112, 10, 536, 396, "Hệ thống Trợ giảng AI tích hợp Moodle", pal=SYS, fs=11)
    W, Hh = 232, 44
    ax, ex, ew = 134, 444, 186
    gv = d.actor(18, 72, "Giáo viên")
    hs = d.actor(18, 210, "Học sinh")
    qt = d.actor(18, 326, "Quản trị viên")
    g1 = uc(d, ax, 44, W, Hh, "Quản lý chủ đề và kho bài lớp học")
    g2 = uc(d, ax, 104, W, Hh, "Xem tổng quan năng lực lớp")
    s1 = uc(d, ax, 182, W, Hh, "Xem gợi ý và luyện tập cá nhân hóa")
    s3 = uc(d, ax, 242, W, Hh, "Xem hồ sơ năng lực cá nhân")
    a1 = uc(d, ax, 324, W, Hh, "Quản trị cấu hình và phân quyền")
    s2 = uc(d, ex, 182, ew, Hh, "Xin trợ giúp hội thoại Socratic")
    for actor, targets in ((gv, (g1, g2)), (hs, (s1, s3)), (qt, (a1,))):
        for tgt in targets:
            assoc(d, actor, tgt, exit=(1, 0.35), entry=(0, 0.5))
    include(d, s2, s1, exit=(0, 0.5), entry=(1, 0.5), label="«extend»", loff=(0, -10))
    d.save(OUT / "h3_1_use_case.drawio")


# ---------------------------------------------------------------- Hình 3.2: phân rã UC nhóm Giáo viên
def h3_1a():
    d = Diagram("h3_1a_uc_giaovien", font_size=11)
    d.group(108, 10, 580, 396, "Phân rã ca sử dụng – Nhóm chức năng của Giáo viên", pal=SYS, fs=11)
    gv = d.actor(18, 178, "Giáo viên")
    W1, H1 = 208, 44
    W2, H2 = 224, 40
    x1, x2 = 128, 446
    u1 = uc(d, x1, 86, W1, H1, "UC01. Mở / đóng chủ đề kho bài")
    u2 = uc(d, x1, 212, W1, H1, "UC02. Ẩn / hiện bài ngân hàng")
    u3 = uc(d, x1, 314, W1, 48, "UC03. Xem tổng quan năng lực lớp")
    for tgt in (u1, u2, u3):
        assoc(d, gv, tgt, exit=(1, 0.35), entry=(0, 0.5))
    s1 = uc(d, x2, 34, W2, H2, "Chọn chủ đề trong danh mục chuẩn")
    s2 = uc(d, x2, 88, W2, H2, "Mở chủ đề mới cho lớp")
    s3 = uc(d, x2, 142, W2, H2, "Đóng chủ đề đang mở")
    s4 = uc(d, x2, 214, W2, H2, "Tìm kiếm và lọc bài trong kho lớp")
    s5 = uc(d, x2, 286, W2, H2, "Xem bảng nhiệt và trung bình lớp")
    s6 = uc(d, x2, 346, W2, H2, "Xem chi tiết hồ sơ một học sinh")
    include(d, u1, s1, exit=(1, 0.25), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, s2, u1, exit=(0, 0.5), entry=(1, 0.5), label="«extend»", loff=(0, -10))
    include(d, s3, u1, exit=(0, 0.5), entry=(1, 0.78), label="«extend»", loff=(0, 10))
    include(d, s4, u2, exit=(0, 0.5), entry=(1, 0.5), label="«extend»", loff=(0, -10))
    include(d, u3, s5, exit=(1, 0.3), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, s6, u3, exit=(0, 0.5), entry=(1, 0.72), label="«extend»", loff=(0, 10))
    d.save(OUT / "h3_1a_uc_giaovien.drawio")


# ---------------------------------------------------------------- Hình 3.3: phân rã UC nhóm luyện tập và hồ sơ Học sinh
def h3_1b():
    d = Diagram("h3_1b_uc_hocsinh", font_size=11)
    d.group(108, 10, 584, 492, "Phân rã ca sử dụng – Nhóm luyện tập và hồ sơ của Học sinh", pal=SYS, fs=11)
    hs = d.actor(18, 224, "Học sinh")
    W1, H1 = 208, 44
    W2, H2 = 228, 40
    x1, x2 = 128, 446
    u4 = uc(d, x1, 86, W1, H1, "UC04. Xem danh sách bài gợi ý")
    u5 = uc(d, x1, 232, W1, H1, "UC05. Làm bài và nộp đáp án cuối")
    u7 = uc(d, x1, 386, W1, H1, "UC07. Xem hồ sơ năng lực")
    for tgt in (u4, u5, u7):
        assoc(d, hs, tgt, exit=(1, 0.35), entry=(0, 0.5))
    s1 = uc(d, x2, 34, W2, H2, "Xem Top-3 bài vừa sức kèm lý do")
    s2 = uc(d, x2, 88, W2, H2, "Xem tiến độ luyện tập trong khóa")
    s3 = uc(d, x2, 142, W2, H2, "Tìm kiếm và lọc bài chưa làm")
    s4 = uc(d, x2, 204, W2, H2, "Xem kết quả chấm và bài kế tiếp")
    s5 = uc(d, x2, 262, W2, H2, "UC06. Xin trợ giúp hội thoại Socratic")
    s6 = uc(d, x2, 332, W2, H2, "Xem tiến độ theo từng kỹ năng")
    s7 = uc(d, x2, 388, W2, H2, "Xem danh sách bài nên làm tiếp")
    s8 = uc(d, x2, 444, W2, H2, "Xem lịch sử câu trả lời gần nhất")
    include(d, u4, s1, exit=(1, 0.25), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, u4, s2, exit=(1, 0.5), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, s3, u4, exit=(0, 0.5), entry=(1, 0.78), label="«extend»", loff=(0, 10))
    include(d, u5, s4, exit=(1, 0.3), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, s5, u5, exit=(0, 0.5), entry=(1, 0.72), label="«extend»", loff=(0, 10))
    include(d, u7, s6, exit=(1, 0.25), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, u7, s7, exit=(1, 0.5), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, u7, s8, exit=(1, 0.78), entry=(0, 0.5), label="«include»", loff=(0, 10))
    d.save(OUT / "h3_1b_uc_hocsinh.drawio")


# ---------------------------------------------------------------- Hình 3.4: phân rã UC06 Xin trợ giúp hội thoại Socratic
def h3_1c():
    d = Diagram("h3_1c_uc_socratic", font_size=11)
    d.group(108, 10, 580, 334, "Phân rã ca sử dụng – UC06. Xin trợ giúp hội thoại Socratic", pal=SYS, fs=11)
    hs = d.actor(18, 146, "Học sinh")
    W1, H1 = 208, 50
    W2, H2 = 224, 42
    x1, x2 = 128, 446
    u6 = uc(d, x1, 152, W1, H1, "UC06. Xin trợ giúp hội thoại Socratic")
    assoc(d, hs, u6, exit=(1, 0.35), entry=(0, 0.5))
    s1 = uc(d, x2, 38, W2, H2, "Gửi bước làm hoặc chỗ đang vướng")
    s2 = uc(d, x2, 96, W2, H2, "Nhận phản hồi gợi mở Socratic")
    s3 = uc(d, x2, 156, W2, H2, "Xem thẻ ví dụ tham khảo (Ví dụ 1)")
    s4 = uc(d, x2, 216, W2, H2, "Xem lại lịch sử các lượt trao đổi")
    s5 = uc(d, x2, 276, W2, H2, "Bắt đầu phiên hội thoại mới")
    include(d, u6, s1, exit=(1, 0.16), entry=(0, 0.5), label="«include»", loff=(-6, -10))
    include(d, u6, s2, exit=(1, 0.34), entry=(0, 0.5), label="«include»", loff=(6, -10))
    include(d, s3, u6, exit=(0, 0.5), entry=(1, 0.5), label="«extend»", loff=(0, -10))
    include(d, s4, u6, exit=(0, 0.5), entry=(1, 0.68), label="«extend»", loff=(6, 10))
    include(d, s5, u6, exit=(0, 0.5), entry=(1, 0.86), label="«extend»", loff=(-6, 10))
    d.save(OUT / "h3_1c_uc_socratic.drawio")


# ---------------------------------------------------------------- Hình 3.5: phân rã UC nhóm Quản trị viên
def h3_1d():
    d = Diagram("h3_1d_uc_quantri", font_size=11)
    d.group(108, 10, 580, 298, "Phân rã ca sử dụng – Nhóm chức năng của Quản trị viên", pal=SYS, fs=11)
    qt = d.actor(18, 126, "Quản trị viên")
    W1, H1 = 212, 48
    W2, H2 = 232, 46
    x1, x2 = 126, 442
    u8 = uc(d, x1, 70, W1, H1, "UC08. Cấu hình kết nối dịch vụ")
    u9 = uc(d, x1, 198, W1, H1, "UC09. Phân quyền giáo viên / học sinh")
    for tgt in (u8, u9):
        assoc(d, qt, tgt, exit=(1, 0.35), entry=(0, 0.5))
    s1 = uc(d, x2, 38, W2, H2, "Thiết lập địa chỉ kết nối và thời gian chờ")
    s2 = uc(d, x2, 102, W2, H2, "Thiết lập khóa xác thực và khóa giả danh")
    s3 = uc(d, x2, 168, W2, H2, "Gán quyền quản lý khóa học cho giáo viên")
    s4 = uc(d, x2, 232, W2, H2, "Gán quyền luyện tập cho học sinh")
    include(d, u8, s1, exit=(1, 0.3), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, u8, s2, exit=(1, 0.72), entry=(0, 0.5), label="«include»", loff=(0, 10))
    include(d, u9, s3, exit=(1, 0.3), entry=(0, 0.5), label="«include»", loff=(0, -10))
    include(d, u9, s4, exit=(1, 0.72), entry=(0, 0.5), label="«include»", loff=(0, 10))
    d.save(OUT / "h3_1d_uc_quantri.drawio")


# ---------------------------------------------------------------- Hình 3.2: lớp thực thể pha phân tích
def h3_2():
    d = Diagram("h3_2_lop_phan_tich", font_size=11)
    c1, c2, c3, w = 22, 256, 490, 176

    def hname(a, b, text, exit, entry, y, x1, x2, m1, m2):
        """Horizontal association: name above the line, multiplicities below it at both ends."""
        d.edge(a, b, text, exit=exit, entry=entry, arrow="none", fs=10, loff=(0, -9), label_bg=False)
        mult(d, x1 + 2, y + 1, m1, w=28, align="left")
        mult(d, x2 - 30, y + 1, m2, w=28, align="right")

    hs, hhs = d.uml(c1, 10, w, "Hồ sơ năng lực", ["mức thành thạo M theo kỹ năng", "số lượt n theo kỹ năng",
                                                  "Ā, σ, W, ST, nhịp làm bài", "phiên bản hồ sơ"], fs=11)
    kn, hkn = d.uml(c2, 10, w, "Kỹ năng", ["mã kỹ năng chuẩn", "tên chủ đề hiển thị", "mức khởi đầu (prior)"], fs=11)
    tl, htl = d.uml(c3, 10, w, "Đoạn tri thức", ["mã đoạn, mã tài liệu gốc", "nguồn học liệu",
                                                 "loại: giải mẫu / bước gợi ý", "họ mẫu bài, đặc trưng ngữ nghĩa",
                                                 "độ khó d, mức 1–5"], fs=11)
    r2 = 186
    bn, hbn = d.uml(c1, r2, w, "Bài ngân hàng", ["mã bài, đề bài, đáp án", "kiểu đáp án, thuộc danh mục chuẩn",
                                                 "độ khó d, mức 1–5", "tỷ lệ đúng lịch sử"], fs=11)
    nv, hnv = d.uml(c2, r2, w, "Nhiệm vụ", ["đề bài, gợi ý, nguồn trích dẫn", "đáp án nội bộ",
                                            "chế độ: luyện tập, Socratic", "trạng thái, độ khó",
                                            "lý do cá nhân hóa"], fs=11)
    dk, hdk = d.uml(c3, r2, w, "Độ khó nhiệm vụ", ["bậc tin cậy theo nguồn", "độ khó ban đầu",
                                                   "độ khó ước lượng d̂", "số câu trả lời n"], fs=11)
    gb, hgb = d.uml(c3, r2 + hdk + 24, w, "Giao bài cho khóa", ["khóa học, giáo viên (giả danh)",
                                                              "trạng thái: đang mở, ẩn, đã đóng"], fs=11)
    r3 = 438
    nh, hnh = d.uml(c1, r3, w, "Người học", ["mã định danh giả danh", "thời điểm tạo"], fs=11)
    ln, hln = d.uml(c2, r3, w, "Lượt nộp", ["mã chống nộp trùng, đáp án", "điểm số, phản hồi",
                                            "cờ có trợ giúp, số lượt hỏi", "mức thành thạo trước / sau"], fs=11)
    lh, hlh = d.uml(c3, r3, w, "Lượt hội thoại", ["mã phiên, thứ tự, vai", "nội dung, trạng thái lượt",
                                                  "danh sách ví dụ tham khảo"], fs=11)
    nk, hnk = d.uml(c1, 594, w, "Nhật ký quyết định", ["loại yêu cầu, nội dung truy vấn", "tài liệu, điểm, lý do",
                                                       "mô hình, thời gian xử lý"], fs=11)
    y_kn = 10 + hkn / 2
    hname(hs, kn, "theo", (1, (y_kn - 10) / hhs), (0, 0.5), y_kn, c1 + w, c2, "0..*", "1..*")
    hname(tl, kn, "gắn", (0, (y_kn - 10) / htl), (1, 0.5), y_kn, c2 + w, c3, "1..*", "0..*")
    d.edge(kn, nv, "", exit=(0.5, 1), entry=(0.5, 0), arrow="none")
    mult(d, c2 + w / 2 + 4, 10 + hkn + 1, "1", w=14, align="left")
    mult(d, c2 + w / 2 + 4, r2 - 17, "0..*", w=24, align="left")
    yg = 160
    d.edge(bn, kn, "", exit=(0.85, 0), entry=(0.15, 1), arrow="none",
           pts=[(c1 + 0.85 * w, yg), (c2 + 0.15 * w, yg)])
    mult(d, c1 + 0.85 * w + 3, r2 - 17, "0..*", w=24, align="left")
    mult(d, c2 + 0.15 * w + 3, 10 + hkn + 1, "1..*", w=30, align="left")
    d.edge(tl, nv, "trích dẫn", exit=(0.15, 1), entry=(0.85, 0), arrow="none", fs=10, lpos=0.0,
           pts=[(c3 + 0.15 * w, yg), (c2 + 0.85 * w, yg)])
    mult(d, c3 + 0.15 * w + 3, 10 + htl + 1, "0..5", w=30, align="left")
    mult(d, c2 + 0.85 * w + 3, r2 - 17, "0..*", w=24, align="left")
    y_b = r2 + hbn / 2
    hname(bn, nv, "bài gốc", (1, 0.5), (0, (y_b - r2) / hnv), y_b, c1 + w, c2, "0..1", "0..*")
    y_d = r2 + 0.3 * hnv
    hname(nv, dk, "", (1, 0.3), (0, (y_d - r2) / hdk), y_d, c2 + w, c3, "1", "1")
    y_g = r2 + hdk + 24 + hgb / 2
    xg = c2 + w + 17
    d.edge(nv, gb, "", exit=(1, 0.9), entry=(0, 0.5), arrow="none", pts=[(xg, r2 + 0.9 * hnv), (xg, y_g)])
    mult(d, c2 + w + 2, r2 + 0.9 * hnv + 1, "1", w=14, align="left")
    mult(d, c3 - 26, y_g + 1, "0..*", w=24, align="right")
    d.edge(nv, ln, "", exit=(0.3, 1), entry=(0.3, 0), arrow="none")
    mult(d, c2 + 0.3 * w + 4, r2 + hnv + 1, "1", w=14, align="left")
    mult(d, c2 + 0.3 * w + 4, r3 - 17, "0..*", w=24, align="left")
    yh = 418
    d.edge(nv, lh, "", exit=(0.8, 1), entry=(0.5, 0), arrow="none", pts=[(c2 + 0.8 * w, yh), (c3 + 0.5 * w, yh)])
    mult(d, c2 + 0.8 * w + 4, r2 + hnv + 1, "1", w=14, align="left")
    mult(d, c3 + 0.5 * w + 4, r3 - 17, "0..*", w=24, align="left")
    y_n = r3 + hnh / 2
    hname(nh, ln, "nộp", (1, 0.5), (0, (y_n - r3) / hln), y_n, c1 + w, c2, "1", "0..*")
    yb = 568
    d.edge(nh, lh, "hỏi đáp", exit=(1, 0.85), entry=(0.5, 1), arrow="none", fs=10, lpos=0.1,
           pts=[(c1 + w + 17, r3 + 0.85 * hnh), (c1 + w + 17, yb), (c3 + 0.5 * w, yb)])
    mult(d, c1 + w + 2, r3 + 0.85 * hnh + 1, "1", w=14, align="left")
    mult(d, c3 + 0.5 * w + 4, r3 + hlh + 1, "0..*", w=24, align="left")
    d.edge(hs, nh, "có", exit=(0, 0.5), entry=(0, 0.5), arrow="none", fs=10,
           pts=[(10, 10 + hhs / 2), (10, y_n)])
    mult(d, 11, 10 + hhs / 2 + 1, "1", w=14, align="left")
    mult(d, 11, y_n - 17, "1", w=14, align="left")
    d.edge(nk, nh, "ghi cho", exit=(0.5, 0), entry=(0.5, 1), arrow="none", fs=10)
    mult(d, c1 + w / 2 + 4, 594 - 17, "0..*", w=24, align="left")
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


# ---------------------------------------------------------------- Hình 3.3: tuần tự mở và đóng chủ đề kho bài (pha phân tích)
def h3_3():
    d = Diagram("h3_3_tuan_tu_vong_sinh", font_size=11)
    q = Seq2(d, gap=28)
    q.part("gv", 28, "Giáo viên", "actor")
    q.part("pl", 142, "Giao diện<br>quản lý chủ đề", w=108)
    q.part("en", 284, "Bộ điều phối<br>khóa học", w=104)
    q.part("ct", 428, "Kho bài chuẩn", w=106)
    q.part("db", 574, "Kho lưu trữ", "db", w=96)
    q.msg("gv", "pl", "chọn chủ đề và bấm Mở chủ đề")
    q.msg("pl", "en", "yêu cầu mở chủ đề cho khóa học")
    q.msg("en", "ct", "lấy danh sách bài sạch của chủ đề")
    q.msg("ct", "en", "trả danh sách bài sạch", ret=True)
    f1 = q.frame("alt", "[chủ đề không có trong kho chuẩn]", 10, 622)
    q.msg("en", "pl", "báo chủ đề không hợp lệ", ret=True)
    q.els(f1, "[chủ đề hợp lệ]")
    q.msg("en", "db", "lưu nhiệm vụ, độ khó và mở giao bài<br>cho khóa học", lines=2)
    q.msg("en", "db", "ghi nhật ký quyết định")
    q.msg("en", "pl", "trả danh sách bài công khai (không đáp án)", ret=True)
    q.self_("pl", "cập nhật danh sách hiển thị", w=150)
    q.msg("pl", "gv", "hiện thẻ chủ đề đang mở + số bài", ret=True)
    q.end(f1)
    q.divider("Đóng chủ đề", 10, 626)
    q.msg("gv", "pl", "chọn chủ đề đang mở, bấm Đóng chủ đề")
    q.msg("pl", "en", "yêu cầu đóng chủ đề của khóa học")
    q.msg("en", "db", "chuyển giao bài sang đã đóng (giữ bài đã nộp)")
    q.msg("en", "db", "ghi nhật ký quyết định")
    q.msg("en", "pl", "xác nhận số bài đã đóng", ret=True)
    q.self_("pl", "cập nhật trạng thái hiển thị", w=150)
    q.msg("pl", "gv", "gỡ chủ đề khỏi danh sách đang mở", ret=True)
    q.finish()
    d.save(OUT / "h3_3_tuan_tu_vong_sinh.drawio")


# ---------------------------------------------------------------- Hình 3.4: tuần tự xếp bài, nộp bài, cập nhật EMA (pha phân tích)
def h3_4():
    d = Diagram("h3_4_tuan_tu_nop_bai", font_size=11)
    q = Seq2(d, gap=28)
    q.part("hs", 28, "Học sinh", "actor")
    q.part("pl", 140, "Giao diện<br>luyện tập", w=100)
    q.part("en", 280, "Bộ điều phối<br>học tập", w=104)
    q.part("fb", 420, "Bộ chấm &amp;<br>cập nhật hồ sơ", w=106)
    q.part("db", 560, "Kho lưu trữ", "db", w=92)
    q.msg("hs", "pl", "mở trang Luyện tập")
    q.msg("pl", "en", "yêu cầu danh sách bài gợi ý")
    q.msg("en", "db", "lấy hồ sơ M, n và bài đang mở")
    q.self_("en", "tính p̂, xếp theo |p̂ − 0,7|, đa dạng hóa<br>Top-k và tạo lý do gợi ý", w=215, lines=2)
    q.msg("en", "pl", "trả danh sách bài xếp hạng + lý do", ret=True)
    q.msg("pl", "hs", "hiển thị Top-k bài gợi ý", ret=True)
    q.divider("Nộp đáp án cuối", 10, 610)
    q.msg("hs", "pl", "nhập đáp án cuối và bấm Nộp")
    q.self_("pl", "lưu tạm lượt nộp kèm<br>mã chống nộp trùng", w=132, lines=2)
    q.msg("pl", "en", "gửi bài nộp để chấm")
    f1 = q.frame("alt", "[dịch vụ tạm ngưng]", 8, 612)
    q.msg("pl", "hs", "thông báo đã lưu tạm,<br>chờ đồng bộ định kỳ", ret=True, lines=2)
    q.els(f1, "[kết nối bình thường]")
    q.msg("en", "db", "kiểm tra mã chống nộp trùng của người học")
    f2 = q.frame("alt", "[trùng mã, cùng đáp án]", 100, 600)
    q.msg("en", "pl", "trả lại kết quả đã chấm trước đó", ret=True)
    q.els(f2, "[trùng mã, khác đáp án]")
    q.msg("en", "pl", "từ chối do xung đột dữ liệu", ret=True)
    q.els(f2, "[lượt nộp mới]")
    q.msg("en", "fb", "chấm theo tương đương giá trị đáp án gốc")
    q.msg("fb", "en", "điểm (đúng / sai) và nhận xét", ret=True)
    f3 = q.frame("opt", "[chấm được và bài chưa từng tính cho người học]", 216, 596)
    q.msg("en", "fb", "cập nhật mức thành thạo")
    q.self_("fb", "cập nhật EMA<br>(mục 2.2.4)", w=106, lines=2)
    q.msg("fb", "db", "lưu hồ sơ mới và<br>dấu đã áp dụng", lines=2)
    q.msg("en", "db", "đếm lượt hỏi → ghi cờ có trợ giúp")
    q.end(f3)
    q.msg("en", "db", "lưu lượt nộp và nhật ký quyết định")
    q.msg("en", "pl", "điểm, phản hồi, M trước → sau", ret=True)
    q.end(f2)
    q.self_("pl", "cập nhật trạng thái bài nộp", w=142)
    q.msg("pl", "hs", "đúng/sai, phản hồi,<br>M mới và bài kế tiếp", ret=True, lines=2)
    q.end(f1)
    q.finish()
    d.save(OUT / "h3_4_tuan_tu_nop_bai.drawio")


# ---------------------------------------------------------------- Hình 3.5: tuần tự hội thoại Socratic (pha phân tích)
def h3_5():
    d = Diagram("h3_5_tuan_tu_socratic", font_size=11)
    q = Seq2(d, gap=28)
    q.part("hs", 28, "Học sinh", "actor")
    q.part("pl", 132, "Giao diện<br>hội thoại", w=98)
    q.part("en", 258, "Bộ điều phối<br>trợ giảng", w=104)
    q.part("ck", 386, "Kiểm tra bước &amp;<br>Truy xuất ví dụ", w=110)
    q.part("lm", 506, "Mô hình<br>ngôn ngữ", w=92)
    q.part("db", 614, "Kho lưu trữ", "db", w=92)
    q.msg("hs", "pl", "gửi bước làm")
    q.msg("pl", "en", "gửi tin nhắn của phiên hội thoại")
    q.msg("en", "db", "tải bài tập, hồ sơ M và các lượt cũ")
    q.self_("en", "xác định số lượt sai và tổng số lượt n", w=205)
    f1 = q.frame("alt", "[phiên đã kết thúc]", 8, 660)
    q.msg("en", "pl", "từ chối, yêu cầu mở phiên mới", ret=True)
    q.els(f1, "[còn lượt]")
    q.msg("en", "ck", "kiểm tra khớp đáp án cuối")
    q.msg("ck", "en", "khớp / chưa khớp", ret=True)
    f2 = q.frame("alt", "[khớp đáp án cuối]", 172, 652)
    q.self_("en", "chuyển trạng thái hoàn thành", w=165)
    q.els(f2, "[chưa khớp]")
    q.msg("en", "ck", "kiểm tra bước làm + truy xuất ví dụ cầu nối")
    q.msg("ck", "en", "kết quả bước + 1–3 ví dụ khác họ bài", ret=True)
    f3 = q.frame("loop", "[tối đa 3 lần]", 182, 558)
    q.msg("en", "lm", "ngữ cảnh, ví dụ cầu nối và kết quả bước")
    q.msg("lm", "en", "đánh giá bước và câu hỏi gợi mở", ret=True)
    q.self_("en", "hậu kiểm quy tắc Socratic (chặn lộ đáp án)", w=225)
    q.end(f3)
    f4 = q.frame("alt", "[bước đúng và n &lt; 12]", 182, 646)
    q.self_("en", "xác nhận bước đúng (không kèm ví dụ)", w=210)
    q.els(f4, "[bước sai hoặc hết lượt]")
    q.self_("en", "lượt sai + 1 → trả gợi ý kèm Ví dụ 1..3;<br>dừng phiên khi đủ 4 lượt sai hoặc n = 12", w=230, lines=2)
    q.end(f4)
    q.end(f2)
    q.msg("en", "db", "lưu lượt hội thoại (kèm ví dụ) và nhật ký")
    q.msg("en", "pl", "trạng thái, câu hỏi, ví dụ (khi gợi ý)", ret=True)
    q.self_("pl", "lưu lịch sử hiển thị cục bộ", w=150)
    q.msg("pl", "hs", "hiển thị phản hồi và thẻ Ví dụ 1", ret=True)
    q.end(f1)
    q.finish()
    d.save(OUT / "h3_5_tuan_tu_socratic.drawio")


# ---------------------------------------------------------------- Hình 3.6: kiến trúc bốn mô-đun
def h3_6():
    d = Diagram("h3_6_kien_truc_mo_dun", font_size=11)
    d.group(10, 10, 670, 132, "Moodle 5.3: plugin local_aitutor", pal=("#F7F7F7", "#888888"), fs=11)
    pages = [("Trang giáo viên", "mở/đóng chủ đề, kho"), ("Trang luyện tập", "Top-3 ZPD, Socratic + Ví dụ"),
             ("Trang hồ sơ", "hồ sơ, tổng quan lớp"), ("Tác vụ đồng bộ", "cron 15 phút đồng bộ bài")]
    pw, xs = 151, [25, 188, 351, 514]
    pg = [d.box(x, 38, pw, 40, H(t, b_), pal="white", fs=11) for (t, b_), x in zip(pages, xs)]
    cl = d.box(25, 96, 640, 32, "<b>Lớp client</b>: gọi REST/JSON kèm Bearer token; mã người dùng Moodle → HMAC",
               pal=("#EEF3FA", BLUE), fs=11)
    for b_ in pg:
        d.edge(b_, cl, "", exit=(0.5, 1), entry=((d.P(b_, 0.5, 1)[0] - 25) / 640, 0))
    d.group(10, 166, 670, 372, "Dịch vụ trợ giảng (FastAPI + uvicorn)", pal=("#FFFFFF", "#555555"),
            fs=11, align="right")
    app = d.box(25, 194, 200, 48, H("Lớp API", "REST/JSON, Bearer, lược đồ Pydantic"), fs=11)
    eng = d.box(245, 194, 230, 48, H("ServiceEngine", "giả danh, idempotency, đa dạng Top-k, nhật ký"), fs=11)
    dbm = d.box(495, 194, 170, 48, H("Lớp CSDL", "ServiceDatabase, StateStore"), fs=11)
    pipe = d.box(25, 260, 640, 30, "<b>V2Pipeline</b>: nạp tệp mô hình, kiểm tra mã băm SHA-256, ghép bốn mô-đun", pal=("#F2F2F2", "#666666"), fs=11)
    d.edge(cl, app, "HTTPS, JSON", exit=((125 - 25) / 640, 1), entry=(0.5, 0), fs=10, color=BLUE)
    d.edge(app, eng, "")
    d.edge(eng, dbm, "")
    d.edge(eng, pipe, "", exit=(0.5, 1), entry=((360 - 25) / 640, 0))
    cont = d.group(20, 304, 650, 222, "", pal=("#FAFAFA", "#BBBBBB"), dashed=True)
    d.edge(pipe, cont, "ghép", exit=(0.5, 1), entry=(0.5, 0), fs=10, label_bg=True)
    lw, lxs, ly = 310, [30, 352], [318, 422]
    texts = [
        ("l1", H("Mô-đun 1. Hồ sơ năng lực và phản hồi",
                 "LearnerState, ServingParams (α, p̂, prior)<br>answer_match (chấm theo giá trị)<br>"
                 "PriorFeedbackLoop (EMA), cờ có trợ giúp")),
        ("l4", H("Mô-đun 2. Gợi ý cá nhân hóa (ZPD)",
                 "V2Recommender: p̂ hiệu chỉnh, dải ZPD [0,5; 0,8]<br>"
                 "_diversify_ranked: rải đều chủ đề &amp; không lặp mẫu<br>"
                 "Lý do minh bạch &amp; ghi nhận lựa chọn")),
        ("l3", H("Mô-đun 3. Kho tri thức &amp; RAG thích ứng",
                 "V2Content (9 chủ đề chuẩn, 859 bài), BankReview<br>"
                 "AdaptiveOldRetriever (BGE, cross-encoder)<br>"
                 "step_aware: độ khó cầu nối, 23 luật ngộ nhận")),
        ("l5", H("Mô-đun 4. Trợ giảng Socratic",
                 "step_check (SymPy, %, ×), SocraticTutor<br>"
                 "Prompt tách STEP 1/2, hậu kiểm 7 quy tắc<br>"
                 "Kết nối LLM (OpenRouter, Ollama) &amp; Ví dụ 1..3")),
    ]
    L = {}
    for i, (pal, t) in enumerate(texts):
        L[pal] = d.box(lxs[i % 2], ly[i // 2], lw, 92, t, pal=pal, fs=11, spacing=4)
    art = d.doc(25, 566, 270, 72, "<b>Tệp mô hình (chỉ đọc)</b><br>tham số · kho đoạn · ngân hàng chuẩn<br>"
                                  "ma trận vector · bảng 23 luật ngộ nhận",
                pal=("#FFFFFF", "#666666"), fs=10)
    llm = d.cloud(305, 562, 170, 80, "LLM qwen/qwen3-32b<br>(OpenRouter)", fs=11)
    pg_ = d.cylinder(495, 566, 170, 72, H("PostgreSQL 16", "CSDL dịch vụ"), fs=11)
    d.edge(L["l5"], llm, "HTTPS", exit=((390 - 352) / lw, 1), entry=(0.5, 0.06), fs=10)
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
    d.cube(10, 76, 670, 426, "Máy chủ demo: Docker Desktop", pal=("#F7F7F7", "#888888"), fs=11, align="left")
    d.cube(25, 110, 310, 378, "moodle-docker", pal=("#FFFFFF", "#777777"), fs=11, align="left")
    d.cube(355, 110, 310, 378, "deploy (docker compose)", pal=("#FFFFFF", "#777777"), fs=11, align="left")
    web = d.box(40, 146, 280, 190, "<b>webserver</b>: php-apache 8.3, Moodle 5.3.1+", pal=("#F5F5F5", "#666666"),
                fs=11, valign="top", spacing=6)
    d.doc(55, 180, 250, 50, "<b>cron Moodle</b>: tác vụ đồng bộ<br>của plugin (15 phút/lần)",
          pal="white", fs=10)
    plg = d.doc(55, 244, 250, 78, "<b>plugin local_aitutor</b><br>trang giáo viên, luyện tập, hồ sơ<br>"
                                  "lớp client → host.docker.internal:8800", pal=("#EEF3FA", BLUE),
                fs=10)
    mdb = d.cylinder(40, 366, 280, 96, H("db: PostgreSQL", "CSDL Moodle + bảng cục bộ plugin"), fs=11)
    sdb = d.cylinder(370, 146, 280, 80, H("db: postgres:16-alpine", "CSDL dịch vụ (rag_ai_tutor)"), fs=11)
    svc = d.box(370, 256, 280, 212, "<b>service</b>: FastAPI + uvicorn, Python 3.11<br>cổng 8800 → 8000 · danh mục 9 chủ đề chuẩn",
                pal=("#F5F5F5", "#666666"), fs=10, valign="top", spacing=6)
    d.doc(385, 308, 250, 42, "mã dịch vụ: lớp API, ServiceEngine, V2Pipeline", pal="white", fs=10)
    d.doc(385, 358, 250, 42, "tệp mô hình, 9 chủ đề chuẩn &amp; ngộ nhận<br>(gắn chỉ đọc)", pal="white", fs=10)
    d.doc(385, 408, 250, 42, "volume service-data: bộ đệm mô hình<br>BGE và cross-encoder", pal="white", fs=10)
    orr = d.cloud(355, 526, 170, 84, "<b>OpenRouter</b><br>qwen/qwen3-32b", fs=11)
    oll = d.cloud(530, 526, 160, 84, "<b>Ollama</b> qwen3:8b<br>(tùy chọn cục bộ /<br>cloudflared)", fs=10)
    d.edge(br, web, "HTTPS", exit=((300 - 250) / 190, 1), entry=((300 - 40) / 280, 0), fs=10)
    d.edge(web, mdb, "SQL", exit=(0.5, 1), entry=(0.5, 0), fs=10)
    d.edge(plg, svc, "REST/JSON<br>+ Bearer", exit=(1, 0.5), entry=(0, (280 - 256) / 212), fs=10, color=BLUE,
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
    A, B = 10, 248
    sdb, h_sdb = d.uml(c[0], A, w, "ServiceDatabase", ["engine: SQLAlchemy"],
                       ["create_schema()", "health()", "ensure_learner()", "add_decision()"], fs=11)
    eng, h_eng = d.uml(c[1], A, 330, "ServiceEngine", ["database, pipeline", "socratic_tutor, id_salt"],
                       ["open_topic(), close_topic()", "rank_tasks(), _diversify_ranked()",
                        "select_recommendation()", "submit(), sync(), tutor()",
                        "profile(), profiles(), review()"], fs=11)
    stck, h_stck = d.uml(c[3], A, w, "StepChecker &amp; Grader", ["answer_match", "step_check"],
                         ["grade(task, ans)", "check_step(msg)", "extract_final(msg)"], fs=11)
    dss, h_dss = d.uml(c[0], B, w, "DatabaseStateStore", [], ["get(user_id)", "apply_canonical_event()",
                                                             "register_identity()"], fs=11)
    pip, h_pip = d.uml(c[1], B, 330, "V2Pipeline", ["content, params", "retriever, recommender",
                                                     "feedback"],
                       ["from_artifacts()", "skill_prior()"], fs=11)
    soc, h_soc = d.uml(c[3], B, w, "SocraticTutor", ["client, model", "misconceptions[23]"],
                       ["start(task)", "reply(session, ctx)"], fs=11)
    C = B + h_pip + 40
    v2c, h_v2c = d.uml(c[0], C, w, "V2Content", ["frame, worked", "standard_topics[9]"],
                       ["load(corpus, bank)", "bank_for_skill()"], fs=11)
    spm, h_spm = d.uml(c[1], C, w, "ServingParams", ["alpha = 0,1", "lo, hi, target", "coef[5], priors"],
                       ["load()", "prior(skill)"], fs=11)
    ret, h_ret = d.uml(c[2], C, w, "AdaptiveOldRetriever", ["vectors, encoder", "reranker, rewriter"],
                       ["candidates()", "retrieve(k)", "step_aware_ctx()"], fs=11)
    ses, h_ses = d.uml(c[3], C, w, "SocraticSession", ["turns, wrong_turns", "examples[1..3]",
                                                       "status, complete"], fs=11)
    Dy = C + max(h_v2c, h_spm, h_ret, h_ses) + 40
    pfl, h_pfl = d.uml(c[0], Dy, w, "PriorFeedbackLoop", [], ["submit(prior, ...)"], fs=11)
    rec, h_rec = d.uml(c[1], Dy, w, "V2Recommender", ["exercise_bank"], ["mastery()", "recommend()",
                                                                        "score_items()"], fs=11)
    ctx, h_ctx = d.uml(c[2], Dy, w, "StepAwareContext", ["concepts, misc_rule", "scaff_target, examples"],
                       ["build(task, msg, M)"], fs=11)
    Ey = Dy + max(h_pfl, h_rec, h_ctx) + 36
    fbl, h_fbl = d.uml(c[0], Ey, w, "FeedbackLoop", [], ["grader(task, answer)", "submit(...)"], fs=11)
    comp = dict(arrow="none", start_arrow="diamond", color="#333333", sw=1.2)
    # ServiceEngine
    d.edge(eng, pip, "", exit=(0.5, 1), entry=(0.5, 0), **comp)
    y_soc = A + h_eng - 30
    d.edge(eng, soc, "", exit=(1, (y_soc - A) / h_eng), entry=(0.5, 0), pts=[(c[3] + w / 2, y_soc)], **comp)
    d.edge(eng, sdb, "", exit=(0, 0.25), entry=(1, (A + 0.25 * h_eng - A) / h_sdb), arrow="open", end_fill=0)
    d.edge(eng, stck, "", exit=(1, 0.25), entry=(0, (A + 0.25 * h_eng - A) / h_stck), arrow="open",
           end_fill=0, dashed=True)
    d.edge(dss, sdb, "", exit=(0.5, 0), entry=(0.5, 1), arrow="open", end_fill=0)
    y_p = B + h_dss / 2
    d.edge(pip, dss, "", exit=(0, (y_p - B) / h_pip), entry=(1, 0.5), arrow="open", end_fill=0)
    d.edge(soc, ses, "«tạo»", exit=(0.5, 1), entry=(0.5, 0), arrow="open", end_fill=0, dashed=True, fs=10)
    # V2Pipeline ◆ các thành phần
    x0, yb1, yb2 = c[1] + 165, B + h_pip + 20, Dy - 20
    for tgt, cx in ((v2c, c[0]), (spm, c[1]), (ret, c[2])):
        d.edge(pip, tgt, "", exit=(0.5, 1), entry=(0.5, 0), pts=[(x0, yb1), (cx + w / 2, yb1)], **comp)
    gx = c[1] - 5
    for tgt, cx in ((pfl, c[0]), (rec, c[1])):
        d.edge(pip, tgt, "", exit=(0.5, 1), entry=(0.5, 0),
               pts=[(x0, yb1), (gx, yb1), (gx, yb2), (cx + w / 2, yb2)], **comp)
    d.edge(ret, ctx, "«tạo»", exit=(0.5, 1), entry=(0.5, 0), arrow="open", end_fill=0, dashed=True, fs=10)
    d.edge(pfl, fbl, "", exit=(0.5, 1), entry=(0.5, 0), arrow="block", end_fill=0)
    d.edge(pfl, dss, "", exit=(0, 0.5), entry=(0, 0.5), arrow="open", end_fill=0,
           pts=[(3, d.P(pfl, 0, 0.5)[1]), (3, d.P(dss, 0, 0.5)[1])])
    d.save(OUT / "h3_8_lop_thiet_ke.drawio")


def er_table(d, x, y, w, name, cols, fs=11, pal=("#DAE8FC", "#6C8EBF")):
    return d.uml(x, y, w, name, cols, fs=fs, row_h=17, head_h=24, pal=pal)


# ---------------------------------------------------------------- Hình 3.9: lược đồ CSDL của dịch vụ (12 bảng)
def h3_9():
    d = Diagram("h3_9_csdl_dich_vu", font_size=11)
    w = 190
    x1, x2, x3 = 10, 240, 470
    PK = "<u>{}</u>"
    LP, TP, OP = ("#DAE8FC", "#6C8EBF"), ("#FFF2CC", "#D6B656"), ("#F5F5F5", "#666666")
    ms, h_ms = er_table(d, x1, 10, w, "mastery_state", [PK.format("learner_hash") + " PK, FK", "state_json: JSON",
                                                         "version: int", "updated_at"], pal=LP)
    ln_, h_ln = er_table(d, x1, 10 + h_ms + 32, w, "learners", [PK.format("learner_hash") + ": varchar(64)",
                                                                 "created_at"], pal=LP)
    y_af = 10 + h_ms + 32 + h_ln + 32
    af, h_af = er_table(d, x1, y_af, w, "applied_feedback_events",
                        [PK.format("learner_hash, event_id"), "event_fingerprint", "task_id",
                         "applied_at", "UNIQUE (learner_hash, task_id)"], pal=LP)
    y_ri = y_af + h_af + 32
    ri, h_ri = er_table(d, x1, y_ri, w, "recommendation_impressions",
                        [PK.format("view_id") + ": varchar(64)", "learner_hash FK", "course_hash",
                         "ranker, positions: JSON", "chosen_task, chosen_at", "created_at"], pal=OP)
    y_dl = y_ri + h_ri + 32
    dl, h_dl = er_table(d, x1, y_dl, w, "decision_log",
                        [PK.format("decision_id"), "learner_hash FK (có thể rỗng)", "endpoint, query",
                         "retrieved_chunks, scores: JSON", "reasons: JSON", "model",
                         "stage_latency_ms: JSON", "latency_ms, created_at"], pal=OP)
    sb, h_sb = er_table(d, x2, 10, w, "submissions",
                        [PK.format("id") + ": bigserial", "task_id FK", "learner_hash FK", "idempotency_key",
                         "request_hash", "answer: JSON", "status, score", "feedback",
                         "assisted, help_turns", "hint_level_max", "mastery_before, mastery_after",
                         "created_at, updated_at", "UNIQUE (learner_hash,", "\u00a0\u00a0\u00a0\u00a0idempotency_key)"], pal=LP)
    y_tt = 10 + h_sb + 36
    tt, h_tt = er_table(d, x2, y_tt, w, "tutor_turns",
                        [PK.format("id") + ": bigserial", "session_id", "learner_hash FK", "task_id FK",
                         "turn_index, role", "content", "score, response: JSON", "created_at"], pal=LP)
    y_ch = y_tt + h_tt + 36
    ch, h_ch = er_table(d, x2, y_ch, w, "chunks", [PK.format("chunk_id"), "doc_id, source", "skill_tag", "text",
                                                    "metadata: JSON"], pal=("#D5E8D4", "#82B366"))
    tk, h_tk = er_table(d, x3, 10, w, "tasks",
                        [PK.format("task_id") + ": varchar(64)", "item_id, skill_tag", "difficulty", "prompt",
                         "response_type", "answer_key (không trả công khai)", "hints, generation: JSON",
                         "mode: practice | socratic", "status", "created_by_hash", "created_at, updated_at"], pal=TP)
    y_td = 10 + h_tk + 32
    td, h_td = er_table(d, x3, y_td, w, "task_difficulty",
                        [PK.format("task_id") + " PK, FK", "source", "requested, initial",
                         "estimate", "answers", "updated_at"], pal=TP)
    y_tc = y_td + h_td + 32
    tc, h_tc = er_table(d, x3, y_tc, w, "task_citations",
                        [PK.format("id") + ": bigserial", "task_id FK", "chunk_id, source, doc_id",
                         "UNIQUE (task_id, chunk_id)"], pal=TP)
    y_as = y_tc + h_tc + 32
    as_, h_as = er_table(d, x3, y_as, w, "assignments",
                         [PK.format("id") + ": bigserial", "task_id FK", "teacher_hash, course_hash",
                          "status: active | hidden | closed", "created_at", "UNIQUE (task_id, course_hash)"], pal=TP)
    one, many = "ERmandOne", "ERzeroToMany"
    er = dict(arrow=one, end_fill=0, color="#555555", sw=1.2)
    # learners side
    d.edge(ms, ln_, "", exit=(0.5, 1), entry=(0.5, 0), arrow=one, start_arrow="ERzeroToOne", end_fill=0,
           color="#555555", sw=1.2)
    d.edge(af, ln_, "", exit=(0.5, 0), entry=(0.5, 1), start_arrow=many, **er)
    y_l = 10 + h_ms + 32 + 24 + 17 * 0.5
    d.edge(ri, ln_, "", exit=(0, 0.5), entry=(0, (y_l - (10 + h_ms + 32)) / h_ln), start_arrow=many,
           pts=[(2, d.P(ri, 0, 0.5)[1]), (2, y_l)], **er)
    d.edge(dl, ln_, "", exit=(0, 0.5), entry=(0, (y_l + 8 - (10 + h_ms + 32)) / h_ln), start_arrow=many,
           pts=[(-4, d.P(dl, 0, 0.5)[1]), (-4, y_l + 8)], **er)
    d.edge(sb, ln_, "", exit=(0, (y_l - 10) / h_sb), entry=(1, (y_l - (10 + h_ms + 32)) / h_ln),
           start_arrow=many, **er)
    y_l2 = 10 + h_ms + 32 + h_ln - 10
    d.edge(tt, ln_, "", exit=(0, 0.3), entry=(1, (y_l2 - (10 + h_ms + 32)) / h_ln), start_arrow=many,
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
                         "status: pending | graded | …", "correct, score, feedback",
                         "assisted, helpturns, hintlevelmax", "masterybefore, masteryafter",
                         "error, timecreated, timemodified"], pal=MP)
    tu, h_tu = er_table(d, xs[2], Y, w, "local_aitutor_turn",
                        [PK, "courseid FK, userid FK", "taskid, sessionid", "clientkey", "role, content",
                         "examples (JSON thẻ Ví dụ 1..3)", "status, complete", "timecreated"], pal=MP)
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
    npz, h_npz = er_table(d, 10, 10, 195, "Ma trận vector", [
        "<u>chunk_ids</u>: str[4.702]", "vectors: float32[4.702 × 384]", "chuẩn hóa L2 (mục 2.4.3)",
        "khớp thứ tự bài giải mẫu:", "Khan 2.349, GSM8K 1.892,", "MATH 461"], pal=TL)
    cor, h_cor = er_table(d, 250, 10, 205, "Kho đoạn tri thức", [
        "14.931 đoạn", "<u>chunk_id</u>: khan:…#0, …#h1", "doc_id (bài gốc)", "source: khan | gsm8k | math",
        "content_type: worked_example |", "\u00a0\u00a0hint_step", "skill_tag, skill_tags[]",
        "khan_slug, problem_type", "difficulty ∈ (0; 1), level 1–5", "difficulty_source, _n, _reliable",
        "p_correct_hist (lịch sử)", "answer, answer_type", "text, token_count ≤ 512", "licence"], pal=GR)
    bank, h_bank = er_table(d, 505, 10, 185, "Ngân hàng bài tập", [
        "3.956 bài (9 chủ đề chuẩn:", "\u00a0\u00a0859 bài sạch tự chấm)", "<u>chunk_id</u>: …#q", "doc_id (bài gốc)", "source: khan | gsm8k", "content_type = exercise",
        "skill_tag, skill_tags[]", "difficulty, difficulty_level", "p_correct_hist", "text (đề bài)",
        "answer, answer_type", "licence"], pal=GR)
    rv = d.box(505, 10 + h_bank + 24, 185, 56, H("Rà soát bài–kỹ năng", "bỏ 546 / 4.105 cặp bài–kỹ năng lệch khi chọn bài"),
               pal=("#F8CECC", "#B85450"), fs=11)
    d.edge(rv, bank, "", exit=(0.5, 0), entry=(0.5, 1), arrow="open", end_fill=0, dashed=True)
    y1 = 10 + 24 + 17 * 0.5
    d.edge(npz, cor, "", exit=(1, (y1 - 10) / h_npz), entry=(0, (y1 + 17 - 10) / h_cor), arrow="none",
           pts=[(225, y1), (225, y1 + 17)])
    d.text(203, y1 - 15, 24, 12, "1–1", fs=9)
    y2 = 10 + 24 + 17 * 2.5
    d.edge(bank, cor, "doc_id", exit=(0, (y2 - 10) / h_bank), entry=(1, (y2 - 10) / h_cor), arrow="none",
           fs=10, loff=(0, -9), label_bg=False)
    yb = max(10 + h_cor, 10 + h_bank + 24 + 56) + 16
    d.box(10, yb, 680, 40, "Bảng <b>chunks</b> (PostgreSQL): dịch vụ đối chiếu thứ tự mã đoạn với ma trận vector khi khởi động "
                           "và chép metadata vào CSDL để tra nguồn trích dẫn", pal=("#F5F5F5", "#666666"), fs=10)
    d.save(OUT / "h3_11_vector_metadata.drawio")


# ---------------------------------------------------------------- Hình 3.12: danh mục kỹ năng chuẩn và chuẩn hóa nguồn ngoài
def h3_12():
    d = Diagram("h3_12_tu_dien_ky_nang", font_size=11)
    d.group(6, 6, 444, 344, "Chuẩn hóa ngoại tuyến khi nhập nguồn học liệu bên ngoài (tùy chọn cho bản minh họa)",
            pal=("#FAFAFA", "#999999"), dashed=True, fs=10)
    s1 = d.box(16, 42, 166, 66, H("Nhật ký khởi tạo ngoài", "tên kỹ năng nguồn<br><i>Addition and Subtraction Fractions</i>"), fs=10)
    s2 = d.box(16, 138, 166, 66, H("Mẫu bài nguồn (Khan)", "slug của mẫu bài<br><i>adding_fractions</i>"), fs=10)
    s3 = d.box(16, 268, 166, 62, H("Bài toán lời văn", "nội dung đề bài (GSM8K, MATH)"), fs=10)
    dic, h_dic = er_table(d, 224, 34, 214, "Bộ ánh xạ ngoại tuyến (v1.1)", [
        "source_dataset, source_skill", "canonical_tag (mã chuẩn)", "khan_slug, khan_types",
        "method: manual_review, rule…", "confidence: high | medium | low",
        "template_status, review"],
        pal=("#E1D5E7", "#9673A6"))
    fb = d.box(224, 34 + h_dic + 20, 214, 46, "Mẫu ngoài từ điển: <b>khan:&lt;slug&gt;</b> hoặc <b>junyi:&lt;chủ đề&gt;</b>",
               pal=("#F5F5F5", "#666666"), fs=10)
    rl = d.box(224, 272, 214, 62, H("SkillMapper.tag_text", "luật regex include / exclude theo môn và mức"), fs=10,
               pal=("#F5F5F5", "#666666"))
    tg = d.box(492, 60, 200, 124, "<b>Danh mục kỹ năng chuẩn LMS</b><br>mã chuẩn (skill_tag) + tên tiếng Việt<br>"
                                    "144 mã trong kho · 138 mã có bài<br>9 chủ đề chuẩn trên khóa demo",
               pal=("#FFF2CC", "#D6B656"), fs=11)
    uses = ["Nhật ký LMS (gắn sẵn mã chuẩn)", "Hồ sơ: M theo kỹ năng, mức khởi đầu",
            "Kho bài &amp; đoạn tri thức (skill_tags)", "Giao diện Moodle (tiếng Việt, 10 nhóm mảng)"]
    ys = [210, 252, 294, 336]
    ub = [d.box(492, y, 200, 34, t, fs=10, pal="white") for t, y in zip(uses, ys)]
    d.edge(s1, dic, "", exit=(1, 0.5), entry=(0, 0.25))
    d.edge(s2, dic, "", exit=(1, 0.4), entry=(0, 0.82))
    d.edge(s2, fb, "", exit=(0.5, 1), entry=(0, 0.5), pts=[(99, d.P(fb, 0, 0.5)[1])])
    d.edge(s3, rl, "", exit=(1, 0.5), entry=(0, 0.5))
    d.edge(dic, tg, "", exit=(1, 0.5), entry=(0, 0.35), dashed=True)
    yt = d.P(tg, 0, 0.8)[1]
    d.edge(fb, tg, "", exit=(1, 0.5), entry=(0, 0.8), pts=[(468, d.P(fb, 1, 0.5)[1]), (468, yt)], dashed=True)
    d.edge(rl, tg, "", exit=(1, 0.5), entry=(0, 0.8), pts=[(468, d.P(rl, 1, 0.5)[1]), (468, yt)], dashed=True)
    for b_ in ub:
        d.edge(tg, b_, "", exit=(1, 0.85), entry=(1, 0.5), pts=[(704, d.P(tg, 1, 0.85)[1]), (704, d.P(b_, 1, 0.5)[1])],
               arrow="open", end_fill=0)
    d.box(6, 386, 688, 38, "Vận hành trực tuyến trên LMS: bài tập và lượt làm bài gắn trực tiếp mã chuẩn của Danh mục kỹ năng "
                           "(không cần qua bộ ánh xạ). Khung nét đứt chỉ chạy ngoại tuyến khi nhập học liệu từ nguồn bên ngoài.",
          pal=NOTE, fs=10, dashed=True)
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


# ---------------------------------------------------------------- Hình 3.14: luồng dữ liệu bộ gợi ý và cơ chế giải thích
def h3_14():
    d = Diagram("h3_14_goi_y_giai_thich", font_size=11)
    i1 = d.box(10, 10, 215, 66, H("Kho của lớp", "assignments active<br>(chủ đề chuẩn giáo viên mở)"), pal="l2", fs=10)
    i2 = d.box(242, 10, 215, 66, H("Hồ sơ người học", "M, n theo kỹ năng (mastery_state);<br>chưa luyện dùng mức khởi đầu"), pal="l1", fs=10)
    i3 = d.box(474, 10, 215, 66, H("Độ khó bài tập", "tỷ lệ đúng lịch sử p_correct_hist<br>hoặc độ khó (task_difficulty)"), pal="l6", fs=10)
    rk = d.box(85, 106, 530, 74, H("V2Recommender + đa dạng hóa Top-k",
                                   "bỏ bài đã nộp/ẩn/trùng seen → tính p̂ và fit (mục 2.2.3, 2.3.1)<br>"
                                   "→ giữ #1 ZPD, rải đều chủ đề và không lặp mẫu khan_slug (mục 2.3.2)"),
               pal="l4", fs=10)
    rs = d.box(85, 206, 530, 58, H("Đối tượng lý do (reason) &amp; ghi nhật ký",
                                   "source, mastery, mastery_source, delta, p̂, zpd_band, cold_start → decision_log &amp; recommendation_impressions"),
               pal="gray", fs=10)
    for a in (i1, i2, i3):
        d.edge(a, rk, "", exit=(0.5, 1), entry=((d.P(a, 0.5, 1)[0] - 85) / 530, 0) if 85 <= d.P(a, 0.5, 1)[0] <= 615
               else (0.5, 0), pts=None if 85 <= d.P(a, 0.5, 1)[0] <= 615 else
               [(d.P(a, 0.5, 1)[0], 92), (350, 92)])
    d.edge(rk, rs, "", exit=(0.5, 1), entry=(0.5, 0))
    t = d.box(10, 294, 330, 70, H("Hiển thị cho giáo viên", "chip vùng ZPD + “thành thạo 0,62, độ khó bài 0,70 "
                                                            "(Δ = +0,08), khả năng làm đúng dự đoán 71%”"),
              pal="white", fs=10)
    l_ = d.box(360, 294, 330, 70, H("Hiển thị cho học sinh", "chip Vừa sức + “Khả năng bạn làm đúng: khoảng 71%” "
                                                           "+ thẻ Top-3 đa dạng chủ đề"),
               pal="white", fs=10)
    d.edge(rs, t, "", exit=(0.25, 1), entry=(0.5, 0), pts=[(217, 278), (175, 278)])
    d.edge(rs, l_, "", exit=(0.75, 1), entry=(0.5, 0), pts=[(482, 278), (525, 278)])
    d.save(OUT / "h3_14_goi_y_giai_thich.drawio")


# ---------------------------------------------------------------- Hình 3.15: máy trạng thái hội thoại Socratic
def h3_15():
    d = Diagram("h3_15_trang_thai_socratic", font_size=11)
    d.circle(300, 10, 20)
    s = d.box(215, 70, 190, 64, "<b>Đang hỏi bước i</b><br>lượt sai &lt; 4, n &lt; 12", pal="l5", fs=11, arc=14)
    ok = d.box(40, 252, 190, 56, "<b>Hoàn thành</b><br>status = correct", pal="l2", fs=11, arc=14)
    lim = d.box(390, 252, 190, 56, "<b>Dừng</b><br>status = limit_reached", pal="gray", fs=11, arc=14)
    d.free_edge(310, 30, 310, 70, "start(task)", "endArrow=block;endFill=1;strokeColor=#333333;strokeWidth=1.2;"
                                                 "labelBackgroundColor=#FFFFFF;align=left;spacingLeft=6;",
                fs=10)
    d.edge(s, s, "[bước đúng, n &lt; 12]<br>/ next_step (không gắn ví dụ)", exit=(1, 0.3), entry=(1, 0.75), fs=10,
           pts=[(452, d.P(s, 1, 0.3)[1]), (452, d.P(s, 1, 0.75)[1])], lpos=0.0, loff=(76, 0))
    d.edge(s, s, "[bước sai, còn lượt]<br>/ hint, sai + 1 (gắn Ví dụ 1..3)", exit=(0, 0.3), entry=(0, 0.75), fs=10,
           pts=[(168, d.P(s, 0, 0.3)[1]), (168, d.P(s, 0, 0.75)[1])], lpos=0.0, loff=(-78, 0))
    d.edge(s, ok, "[khớp đáp án cuối<br>(kể cả câu bọc)]", exit=(0.3, 1), entry=(0.5, 0), fs=10,
           pts=[(272, 200), (135, 200)], lpos=0.35)
    d.edge(s, lim, "[đủ 4 lượt sai hoặc n = 12]", exit=(0.7, 1), entry=(0.5, 0), fs=10,
           pts=[(348, 200), (485, 200)], lpos=0.35)
    e1 = d.end_state(122, 342)
    e2 = d.end_state(472, 342)
    d.edge(ok, e1, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(lim, e2, "", exit=(0.5, 1), entry=(0.5, 0))
    d.box(10, 392, 600, 52, "Mỗi tin nhắn: chấm đáp án cuối → kiểm tra bước tất định (thế ẩn, %, ×) + RAG cầu nối S3 "
                            "→ LLM viết 1 câu hỏi (tối đa 3 lần, fallback theo 23 luật ngộ nhận). Phiên đã kết thúc bị từ chối.",
          pal=NOTE, fs=10, dashed=True)
    d.save(OUT / "h3_15_trang_thai_socratic.drawio")


# ---------------------------------------------------------------- Hình 3.16: máy trạng thái nhiệm vụ trong khóa
def h3_16():
    d = Diagram("h3_16_trang_thai_nhiem_vu", font_size=11)
    d.circle(290, 10, 20)
    ap = d.box(195, 76, 210, 58, "<b>approved</b><br>giao bài active (đang mở cho lớp)", pal="l2", fs=11, arc=14)
    hd = d.box(30, 240, 185, 56, "<b>hidden</b><br>ẩn từng bài lẻ khỏi lớp", pal="l1", fs=11, arc=14)
    cl = d.box(385, 240, 185, 56, "<b>closed</b><br>đóng toàn bộ chủ đề", pal="gray", fs=11, arc=14)
    d.free_edge(300, 30, 300, 76, "open_topic [mở chủ đề kho chuẩn]",
                "endArrow=block;endFill=1;strokeColor=#333333;strokeWidth=1.2;"
                "labelBackgroundColor=#FFFFFF;align=left;spacingLeft=6;", fs=10)
    d.edge(ap, hd, "ẩn lẻ (hide)", exit=(0.15, 1), entry=(0.35, 0), fs=10, lpos=-0.35, loff=(-18, 0))
    d.edge(hd, ap, "hiện lại (show)", exit=(0.75, 0), entry=(0.4, 1), fs=10, lpos=-0.35, loff=(22, 0))
    d.edge(ap, cl, "đóng (close_topic)", exit=(0.6, 1), entry=(0.25, 0), fs=10, lpos=-0.35, loff=(-20, 0))
    d.edge(cl, ap, "mở lại (open_topic)", exit=(0.7, 0), entry=(0.85, 1), fs=10, lpos=-0.35, loff=(26, 0))
    d.box(20, 330, 560, 46, "Bài ngân hàng không bị xóa khỏi CSDL: giáo viên ẩn từng bài hoặc đóng cả chủ đề; "
                            "toàn bộ lượt nộp và lịch sử hội thoại cũ của học sinh được giữ nguyên.",
          pal=NOTE, fs=10, dashed=True)
    d.save(OUT / "h3_16_trang_thai_nhiem_vu.drawio")


# ---------------------------------------------------------------- Hình 3.17: tích hợp mô hình và luồng suy luận trực tuyến
def h3_17():
    d = Diagram("h3_17_tich_hop_suy_luan", font_size=11)
    d.text(10, 4, 195, 20, "<b>Tệp ngoại tuyến (mục 2.1.3)</b>", fs=11)
    d.text(230, 4, 200, 20, "<b>Khởi động dịch vụ</b>", fs=11)
    d.text(455, 4, 240, 20, "<b>Suy luận trực tuyến (4 mô-đun)</b>", fs=11)
    files = ["Tệp tham số mô hình<br>(α, hệ số p̂, ZPD, prior, mã băm)",
             "Kho đoạn tri thức (14.931)<br>và bảng 23 luật ngộ nhận",
             "Ngân hàng bài tập (3.956)<br>và danh mục 9 chủ đề chuẩn (859)",
             "Ma trận vector BGE<br>(4.702 × 384, chuẩn hóa L2)"]
    ys = [44, 134, 224, 314]
    ob = []
    for fn, y in zip(files, ys):
        fl = d.doc(15, y, 185, 62, fn, pal=("#FFFFFF", "#888888"), fs=10)
        ob.append(fl)
    st = d.box(230, 96, 200, 240, "<b>ServiceEngine khởi tạo V2Pipeline</b><br><br>"
                                   "• kiểm tra mã băm SHA-256 tệp đầu vào<br>"
                                   "• nạp kho đoạn, ngân hàng chuẩn (bỏ 546 cặp lệch)<br>"
                                   "• đối chiếu mã đoạn với ma trận vector<br>"
                                   "• nạp BGE &amp; cross-encoder từ volume đệm<br>"
                                   "• khởi tạo 12 bảng PostgreSQL &amp; chunks", pal=("#F2F2F2", "#666666"), fs=10,
               align="left", valign="top", spacing=6)
    for fl in ob:
        fy = d.P(fl, 1, 0.5)[1]
        ty = min(max(fy, 110), 320)
        d.edge(fl, st, "", exit=(1, 0.5), entry=(0, (ty - 96) / 240),
               dashed=True, arrow="open", end_fill=0,
               pts=None if abs(fy - ty) < 2 else [(214, fy), (214, ty)])
    eps = [("l2", "/topics/open, /topics/close", "Mở/đóng 9 chủ đề chuẩn vào kho lớp"),
           ("l4", "/tasks/rank", "Mô-đun 1 + 2: p̂, fit, đa dạng hóa Top-k"),
           ("l5", "/tutor", "Mô-đun 3 + 4: step_check, RAG theo bước, qwen3-32b → Ví dụ 1..3"),
           ("l6", "/submit, /sync", "Mô-đun 1: chấm theo giá trị, cờ assisted, cập nhật EMA"),
           ("l1", "/profile, /profiles", "Mô-đun 1: hồ sơ học sinh và tổng quan lớp")]
    yy = 30
    eb = []
    for pal, ep, body in eps:
        b_ = d.box(455, yy, 240, 58, H(ep, body), pal=pal, fs=10)
        eb.append(b_)
        yy += 70
    for b_ in eb:
        by = d.P(b_, 0, 0.5)[1]
        sy = min(max(by, 110), 320)
        d.edge(st, b_, "", exit=(1, (sy - 96) / 240), entry=(0, 0.5),
               pts=None if abs(by - sy) < 2 else [(442, sy), (442, by)])
    d.box(455, yy + 4, 240, 40, "Mọi yêu cầu ghi <b>decision_log</b>: tài liệu, điểm, lý do, độ trễ từng mô-đun",
          pal=NOTE, fs=10, dashed=True)
    d.save(OUT / "h3_17_tich_hop_suy_luan.drawio")


if __name__ == "__main__":
    only = set(sys.argv[2:])
    funcs = [v for k, v in sorted(globals().items()) if k.startswith("h3_") and callable(v)]
    for f in funcs:
        if not only or f.__name__ in only:
            f()
    print("ok")
