"""Sơ đồ Chương 1 và Chương 2 (draw.io), khổ dọc: rộng tối đa khoảng 720 px."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from dio import Diagram, PAL, link  # noqa: E402

OUT = Path(sys.argv[1])
BLUE = "#1F5FA8"
RED = "#B03A2E"
DARK = ("#4D4D4D", "#4D4D4D")
NOTE = ("#FFFFFF", "#999999")


def H(title, body):
    return f"<b>{title}</b><br>{body}"


def band_label(d, x, y, w, h, t):
    return d.box(x, y, w, h, t, pal=DARK, bold=True, fs=12, extra="fontColor=#FFFFFF;", rounded=False)


# ---------------------------------------------------------------- Hình 1.1: bài toán I-P-O
def h1_1():
    d = Diagram("h1_1_bai_toan", font_size=12)
    band_label(d, 10, 10, 60, 120, "ĐẦU<br>VÀO")
    band_label(d, 10, 170, 60, 390, "XỬ LÝ")
    band_label(d, 10, 590, 60, 120, "ĐẦU<br>RA")
    W, G = 140, 20
    xs = [80 + i * (W + G) for i in range(4)]
    kb = d.box(xs[0], 10, W, 120, H("Kho tri thức chuẩn K", "bài giải mẫu Khan, GSM8K, MATH; gắn kỹ năng, độ khó, "
                                                            "vector"), pal="l2", fs=12, spacing=5)
    rq = d.box(xs[1], 10, W, 120, H("Yêu cầu giáo viên", "lớp U<sub>c</sub>, chủ đề k, chế độ, số bài mỗi nhóm"),
               pal="gray", fs=12, spacing=5)
    pf = d.box(xs[2], 10, W, 120, H("Hồ sơ người học P(u)", "M, Ā, σ, W, ST, pace của từng học sinh"), pal="l1",
               fs=12, spacing=5)
    lg = d.box(xs[3], 10, W, 120, H("Nhật ký tương tác", "⟨u, k, i, S, t⟩: ai làm bài nào, kỹ năng nào, đúng/sai, "
                                                          "khi nào"), pal="l1", fs=12, spacing=5)
    d.edge(lg, pf, "")
    # processing groups
    d.group(80, 170, 305, 390, "", pal=("#EEF3FA", BLUE))
    d.group(395, 170, 305, 390, "", pal=("#FBEFEE", RED))
    d.text(190, 530, 190, 24, "<b>Vòng sinh</b> (mỗi buổi, cả lớp)", fs=12, align="right", color=BLUE)
    d.text(470, 530, 225, 24, "<b>Vòng học</b> (mỗi lượt, từng học sinh)", fs=12, align="right", color=RED)
    bw, bh = 240, 62
    gx, lx = 112, 427
    pl = d.box(gx, 210, bw, bh, "Ψ<sub>Plan</sub>: lập kế hoạch nhóm theo ZPD<br><i>(Tầng 4)</i>", pal="l4", fs=12)
    rg = d.box(gx, 292, bw, bh, "Ψ<sub>RAG</sub>: truy xuất ví dụ mẫu thích ứng<br><i>(Tầng 3)</i>", pal="l3", fs=12)
    lm = d.box(gx, 374, bw, bh, "Ψ<sub>LLM</sub>: sinh nhiệm vụ có căn cứ<br><i>(Tầng 5)</i>", pal="l5", fs=12)
    rv = d.box(gx, 456, bw, 44, "Giáo viên duyệt / sửa / loại", pal="white", fs=12)
    rk = d.box(lx, 210, bw, bh, "Ψ<sub>Rank</sub>: xếp kho của lớp theo p̂<br><i>(Tầng 4)</i>", pal="l4", fs=12)
    lb = d.box(lx, 292, bw, bh, "Học sinh làm bài hoặc hội thoại Socratic<br><i>(Tầng 5)</i>", pal="l5", fs=12)
    asx = d.box(lx, 374, bw, bh, "Ψ<sub>Assess</sub>: chấm và cập nhật hồ sơ<br><i>(Tầng 6)</i>", pal="l6", fs=12)
    for a, b in ((pl, rg), (rg, lm), (lm, rv)):
        d.edge(a, b, "", color=BLUE, exit=(0.5, 1), entry=(0.5, 0))
    for a, b in ((rk, lb), (lb, asx)):
        d.edge(a, b, "", color=RED, exit=(0.5, 1), entry=(0.5, 0))
    link(d, asx, rk, "", exit=(1, 0.5), entry=(1, 0.5), via=685, color=RED, fs=11,
         pts=[(685, d.P(asx, 1, 0.5)[1]), (685, d.P(rk, 1, 0.5)[1])])
    link(d, rv, rk, "kho của lớp", exit=(1, 0.5), entry=(0, 0.5), via=390, color="#555555", fs=11, lpos=0.55)
    # inputs -> processing
    link(d, kb, rg, "", exit=(0.107, 1), entry=(0, 0.5), color="#555555")
    d.edge(rq, pl, "", color="#555555", exit=(0.5, 1), entry=(0.5 + (d.P(rq, 0.5, 1)[0] - gx - bw / 2) / bw, 0))
    link(d, pf, rk, "", exit=(0.53, 1), entry=(0.5 + (d.P(pf, 0.53, 1)[0] - lx - bw / 2) / bw, 0), color="#555555")
    link(d, pf, pl, "", exit=(0.1, 1), entry=(0.95, 0), color="#555555", via=150)
    # outputs
    ys = 590
    tk = d.box(xs[0], ys, W, 120, H("Nhiệm vụ cá nhân hóa", "đề, gợi ý, nguồn trích dẫn, lý do; đáp án chỉ ở máy chủ"),
               pal="l5", fs=12, spacing=5)
    gr = d.box(xs[1], ys, W, 120, H("Kết quả chấm", "đúng/sai, phản hồi, mức thành thạo trước và sau"), pal="l6",
               fs=12, spacing=5)
    np_ = d.box(xs[2], ys, W, 120, H("Hồ sơ cập nhật P′(u)", "và độ khó ước lượng d̂ của bài sinh"), pal="l1", fs=12,
                spacing=5)
    dl = d.box(xs[3], ys, W, 120, H("Nhật ký quyết định", "tài liệu, điểm, lý do, độ trễ từng tầng"), pal="gray",
               fs=12, spacing=5)
    d.edge(rv, tk, "", color=BLUE, exit=((xs[0] + W / 2 - gx) / bw, 1), entry=(0.5, 0))
    link(d, asx, gr, "", exit=(0, 0.75), entry=(0.5, 0), color=RED,
         pts=[(410, d.P(asx, 0, 0.75)[1]), (410, 575), (d.P(gr, 0.5, 0)[0], 575)])
    d.edge(asx, np_, "", color=RED, exit=((d.P(np_, 0.3, 0)[0] - lx) / bw, 1), entry=(0.3, 0))
    d.free_edge(630, 560, 630, 590, "", "endArrow=block;endFill=1;strokeColor=#777777;dashed=1;strokeWidth=1.2;")
    # feedback
    link(d, np_, pf, "phản hồi: hồ sơ mới cho lượt sau", exit=(0.5, 1), entry=(0.5, 0), color="#555555",
         dashed=True, fs=11, pts=[(d.P(np_, 0.5, 1)[0], 728), (712, 728), (712, 0),
                                  (d.P(pf, 0.5, 0)[0], 0)], lpos=-0.776)
    d.box(80, 745, 620, 30, "<b>Điều kiện hợp lệ của nhiệm vụ:</b> đúng kỹ năng · trong vùng ZPD · có căn cứ trong D′ · "
                            "tự chấm được · không lộ đáp án", pal=NOTE, fs=11, dashed=True)
    d.save(OUT / "h1_1_bai_toan.drawio")


# ---------------------------------------------------------------- Hình 2.1: kiến trúc bốn mô-đun (thuần phương pháp)
def h2_1():
    d = Diagram("h2_1_kien_truc", font_size=12)
    d.group(10, 10, 700, 118, "TƯƠNG TÁC NGƯỜI DÙNG (LMS)", pal=("#F7F7F7", "#888888"), fs=12)
    gv = d.box(30, 44, 300, 70, H("Giáo viên", "mở/đóng chủ đề học tập; theo dõi mức thành thạo lớp"),
               pal="white", fs=12, spacing=6)
    hs = d.box(390, 44, 300, 70, H("Học sinh", "nhận Top-k bài gợi ý ZPD; hỏi trợ giảng Socratic; nộp bài"),
               pal="white", fs=12, spacing=6)

    svc = d.group(10, 152, 700, 398, "", pal=("#FFFFFF", "#555555"))
    d.text(20, 524, 380, 22, "<b>VÒNG TRỰC TUYẾN BỐN MÔ-ĐUN KHÉP KÍN</b>", fs=12, align="left")
    m1 = d.box(24, 184, 268, 108, H("Mô-đun 1. Hồ sơ năng lực &amp; Phản hồi",
                                    "hồ sơ P(u), cập nhật EMA, dự đoán p̂ hiệu chỉnh; chấm đáp án và phản hồi khép kín"),
               pal="l1", fs=11, spacing=5)
    m2 = d.box(428, 184, 268, 108, H("Mô-đun 2. Gợi ý cá nhân hóa (ZPD)",
                                     "xếp bài chưa làm theo độ gần mục tiêu ZPD; đa dạng hóa theo chủ đề và dạng bài"),
               pal="l4", fs=11, spacing=5)
    m4 = d.box(24, 358, 268, 112, H("Mô-đun 4. Trợ giảng Socratic",
                                    "kiểm tra bước làm tất định; sinh một câu hỏi gợi mở dựa trên D′; hậu kiểm chặn lộ đáp án"),
               pal="l5", fs=11, spacing=5)
    m3 = d.box(428, 358, 268, 112, H("Mô-đun 3. Kho tri thức &amp; RAG thích ứng",
                                     "kho phân đoạn; truy xuất hai giai đoạn theo ngữ nghĩa, khái niệm bước vướng và d<sub>cầu</sub> → D′"),
               pal="l3", fs=11, spacing=5)
    d.edge(gv, m2, "quản lý chủ đề mở", color=BLUE, exit=(0.5, 1), entry=(0.25, 0),
           pts=[(180, 134), (495, 134)], fs=11)
    d.edge(hs, m2, "① Top-k gợi ý ZPD", color=RED, exit=(0.55, 1), entry=(0.55, 0), start_arrow="block", fs=11)
    d.edge(m1, m2, "P(u), p̂", color="#333333", exit=(1, 0.5), entry=(0, 0.5), fs=11)
    d.edge(m2, m3, "② bài đang làm", color=RED, exit=(0.7, 1), entry=(0.7, 0), fs=11)
    link(d, m1, m3, "năng lực M → d<sub>cầu</sub>", exit=(0.75, 1), entry=(0.25, 0), color="#666666", dashed=True,
         fs=11, pts=[(225, 326), (495, 326)])
    d.edge(m3, m4, "③ tập ví dụ D′<br>(và lời giải ẩn)", color=RED, exit=(0, 0.5), entry=(1, 0.5), fs=11)
    d.edge(m4, m1, "④ đáp án cuối", color=RED, exit=(0.3, 0), entry=(0.3, 1), fs=11)
    d.text(420, 524, 270, 20, "①–④: vòng khép kín mỗi lượt học", fs=11, align="right")

    d.group(10, 578, 700, 198, "XÂY DỰNG NGOẠI TUYẾN <span style='font-weight:normal'>(chạy lại khi dữ liệu đổi)</span>",
            pal=("#F7F7F7", "#888888"), dashed=True, fs=12)
    art = d.doc(30, 610, 660, 48, "<b>Bộ tham số và chỉ mục (chỉ đọc):</b> tham số mô hình (α, hệ số p̂, dải ZPD, mức khởi đầu) · "
                                 "kho đoạn tri thức · ngân hàng bài kiểm chứng · ma trận vector biểu diễn",
                pal=("#FFFFFF", "#666666"), fs=11)
    b1 = d.box(30, 678, 315, 80, H("Nhánh dữ liệu người học", "Nhật ký tương tác người học → chuẩn hóa ⟨u, k, i, S, t⟩; chia theo thời gian; ước lượng tham số mô hình"),
               pal="l1", fs=11, spacing=5)
    b2 = d.box(375, 678, 315, 80, H("Nhánh kho tri thức", "Nguồn bài giải &amp; bài tập → làm sạch, chia đoạn; gắn kỹ năng &amp; độ khó 1–5; mã hóa vector"),
               pal="l2", fs=11, spacing=5)
    for b in (b1, b2):
        d.edge(b, art, "", color="#666666", exit=(0.5, 0), entry=((d.P(b, 0.5, 0)[0] - 30) / 660, 1))
    d.edge(art, svc, "nạp khi khởi động", color="#666666", dashed=True,
           exit=(0.5, 0), entry=(0.5, 1), fs=11)
    d.save(OUT / "h2_1_kien_truc.drawio")


# ---------------------------------------------------------------- Hình 2.2: luồng ngoại tuyến (thuần phương pháp)
def h2_2():
    d = Diagram("h2_2_ngoai_tuyen", font_size=12)
    cols = [(20, "l1", "Nhánh 1: Dữ liệu người học (Mô-đun 1 &amp; 2)"),
            (370, "l2", "Nhánh 2: Kho tri thức &amp; ngân hàng (Mô-đun 3)")]
    W, Hh, G = 320, 74, 22
    steps = {
        0: [H("Nhật ký tương tác người học", "Lịch sử làm bài (dữ liệu khởi tạo hoặc nhật ký LMS)"),
            H("Làm sạch, chuẩn hóa lược đồ", "⟨u, k, i, S, t⟩; gắn mã kỹ năng chuẩn"),
            H("Chia theo thời gian", "70/15/15 sự kiện của từng người học"),
            H("Ước lượng trên phần lịch sử", "α của EMA; các hệ số p̂; mức khởi đầu kỹ năng"),
            H("Chọn tham số trên validation", "chọn dải ZPD [p<sub>lo</sub>, p<sub>hi</sub>]; phần test chỉ chấm 1 lần")],
        1: [H("Nguồn học liệu bài giải", "Bài giải mẫu, bước gợi ý và bài tập tự chấm"),
            H("Làm sạch, chia đoạn", "chuẩn hóa văn bản, chia đoạn có phần gối nhau"),
            H("Gắn kỹ năng và rà soát", "chuẩn hóa mã kỹ năng; lọc ngân hàng bài tự chấm"),
            H("Ước lượng độ khó", "tỷ lệ đúng lịch sử hoặc đặc trưng cấu trúc → mức 1–5"),
            H("Mã hóa vector", "bộ mã hóa ngữ nghĩa (chuẩn hóa L2); tâm cụm kỹ năng")],
    }
    arts = ["Tệp tham số mô hình<br>(α, hệ số p̂, dải ZPD, mức khởi đầu)",
            "Kho đoạn tri thức · Ngân hàng bài tập<br>Ma trận vector bài giải mẫu"]
    for ci, (x, pal, title) in enumerate(cols):
        d.box(x, 10, W, 38, title, pal=pal, bold=True, fs=12, rounded=False)
        prev = None
        y = 66
        for t in steps[ci]:
            b = d.box(x, y, W, Hh, t, pal=pal, fs=12, spacing=5)
            if prev:
                d.edge(prev, b, "", exit=(0.5, 1), entry=(0.5, 0))
            prev = b
            y += Hh + G
        a = d.doc(x + 15, 558, W - 30, 66, arts[ci], pal=("#FFFFFF", "#666666"), fs=11)
        d.edge(prev, a, "", exit=(0.5, 1), entry=(0.5, 0))
    d.save(OUT / "h2_2_ngoai_tuyen.drawio")


# ---------------------------------------------------------------- Hình 2.3: vòng sinh
def h2_3():
    d = Diagram("h2_3_vong_sinh", font_size=12)
    cx, W = 250, 380
    x0 = cx - W / 2

    def step(y, t, pal, h=56):
        return d.box(x0, y, W, h, t, pal=pal, fs=12, spacing=6)

    s0 = step(10, "<b>Giáo viên</b> chọn chủ đề k, chế độ (luyện tập / Socratic), K bài mỗi nhóm", "gray", h=48)
    s1 = step(84, "Nạp P(u) của cả lớp và <b>kho của lớp</b>: bài ngân hàng tự chấm được của k và bài sinh đã duyệt",
              "l1")
    s2 = step(166, "Mỗi học sinh u: đếm bài <b>chưa làm</b> có p̂ ∈ [0,5; 0,8]", "l4", h=44)
    q1 = d.rhombus(cx - 85, 236, 170, 80, "Ít hơn 5 bài?", fs=12)
    s3 = step(346, "Tính <b>d*(u)</b>: độ khó làm cho p̂ = 0,7", "l4", h=42)
    s4 = step(414, "Xếp học sinh thiếu bài theo d*; chia g = min(3, ⌈3·n<sub>thiếu</sub>/n<sub>lớp</sub>⌉) nhóm bằng "
                   "nhau; d* nhóm = trung vị", "l4", h=60)
    s5 = step(500, "Khớp d* nhóm với <b>đường cong bộ sinh</b>: mức có độ khó kỳ vọng gần nhất, lệch ≤ 0,10, có bài gốc "
                   "trong ±0,10", "l4", h=60)
    q2 = d.rhombus(cx - 100, 586, 200, 88, "Quyết định<br>của nhóm", fs=12)
    ok = d.box(480, 250, 220, 52, "Đủ bài: kho của lớp đã phục vụ u", pal="gray", fs=12)
    for a, b in ((s0, s1), (s1, s2), (s2, q1), (s3, s4), (s4, s5), (s5, q2)):
        d.edge(a, b, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(q1, s3, "có", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(q1, ok, "không", exit=(1, 0.5), entry=(0, 0.5), fs=11)
    bw, gap = 162, 11
    bx = [10 + i * (bw + gap) for i in range(4)]
    gen = d.box(bx[0], 712, bw, 86, "<b>in_reach</b>: sinh K bài ở mức đã khớp, mỗi bài một dạng bài gốc", pal="l5",
                fs=11, spacing=5)
    nob = d.box(bx[1], 712, bw, 86, "<b>no_bank</b>: kỹ năng không có bài ngân hàng tự chấm; sinh ở mức gần nhất",
                pal="l5", fs=11, spacing=5)
    oor = d.box(bx[2], 712, bw, 86, "<b>out_of_reach</b>: ngoài tầm bộ sinh; ngân hàng phục vụ, không sinh",
                pal="gray", fs=11, spacing=5)
    non = d.box(bx[3], 712, bw, 86, "<b>no_source</b> / <b>no_curve</b>: không có bài gốc hoặc chưa đo đường cong; "
                                     "không sinh", pal="gray", fs=11, spacing=5)
    yq = d.P(q2, 0, 0.5)[1]
    link(d, q2, gen, "", exit=(0, 0.5), entry=(0.5, 0))
    link(d, q2, nob, "", exit=(0.5, 1), entry=(0.5, 0), via=696)
    link(d, q2, oor, "", exit=(1, 0.5), entry=(0.5, 0))
    link(d, q2, non, "", exit=(1, 0.5), entry=(0.5, 0), pts=[(d.P(non, 0.5, 0)[0], yq)])
    d.text(470, 578, 240, 36, "Nhóm cùng quyết định được gộp thành một yêu cầu", fs=11, italic=True, align="left")
    lp = d.group(10, 826, 470, 196, "Với mỗi bài (tối đa K bài cho một yêu cầu)", pal=("#FFFDF2", "#D6B656"), fs=12,
                 dashed=True)
    g1 = d.box(26, 860, 138, 72, "Chọn bài gốc chưa dùng, độ khó gần mức yêu cầu", pal="white", fs=11)
    g2 = d.box(176, 860, 138, 72, "<b>Tầng 3</b>: top-5 tài liệu, bỏ tài liệu của bài gốc", pal="l3", fs=11)
    g3 = d.box(326, 860, 138, 72, "<b>Tầng 5</b>: sinh JSON, kiểm tra, sửa ≤ 3 lần", pal="l5", fs=11)
    g4 = d.box(26, 950, 438, 56, "Lưu <b>draft</b> (đạt) hoặc <b>needs_review</b> (lỗi); độ khó khởi đầu = độ khó kỳ vọng "
                                  "của đường cong", pal="white", fs=11, spacing=6)
    d.edge(g1, g2, "")
    d.edge(g2, g3, "")
    d.edge(g3, g4, "", exit=(0.5, 1), entry=((d.P(g3, 0.5, 1)[0] - 26) / 438, 0))
    d.edge(gen, lp, "", exit=(0.5, 1), entry=((d.P(gen, 0.5, 1)[0] - 10) / 470, 0))
    d.edge(nob, lp, "", exit=(0.5, 1), entry=((d.P(nob, 0.5, 1)[0] - 10) / 470, 0))
    rv = d.box(500, 850, 200, 72, "<b>Giáo viên duyệt</b>: duyệt, sửa (về draft) hoặc loại", pal="gray", fs=12)
    pool = d.box(500, 950, 200, 56, "Bài đã duyệt vào <b>kho của lớp</b>", pal="l4", fs=12)
    link(d, lp, rv, "", exit=(1, (886 - 826) / 196), entry=(0, 0.5))
    d.edge(rv, pool, "", exit=(0.5, 1), entry=(0.5, 0))
    d.save(OUT / "h2_3_vong_sinh.drawio")


# ---------------------------------------------------------------- Hình 2.4: vòng trực tuyến khép kín bốn mô-đun
def h2_4():
    d = Diagram("h2_4_vong_hoc", font_size=12)
    W, Hh = 225, 96
    pos = [(240, 10), (485, 145), (485, 315), (240, 430), (10, 230)]
    items = [
        ("l1", H("① Hồ sơ năng lực (Mô-đun 1)", "M<sub>u,k</sub>, n<sub>u,k</sub> theo kỹ năng; chưa luyện dùng mức khởi đầu")),
        ("l4", H("② Gợi ý ZPD (Mô-đun 2)", "xếp kho chưa làm theo |p̂ − 0,7|; đa dạng chủ đề &amp; dạng bài → Top-k")),
        ("l3", H("③ RAG thích ứng (Mô-đun 3)", "khi gặp vướng: trích khái niệm, loại cùng họ, xếp ngữ nghĩa &amp; d<sub>cầu</sub> → D′")),
        ("l5", H("④ Trợ giảng Socratic (Mô-đun 4)", "kiểm tra bước tất định; hỏi 1 câu gợi mở dựa trên D′; hậu kiểm chặn lộ đáp án")),
        ("l6", H("⑤ Chấm &amp; cập nhật (Mô-đun 1)", "chấm theo tương đương giá trị; cập nhật EMA M ← αS + (1 − α)M")),
    ]
    ids = [d.box(x, y, W, Hh, t, pal=pal, fs=11, spacing=5) for (x, y), (pal, t) in zip(pos, items)]
    link(d, ids[0], ids[1], "", exit=(1, 0.5), entry=(0.5, 0), color=RED)
    d.edge(ids[1], ids[2], "xin trợ giúp", exit=(0.5, 1), entry=(0.5, 0), color=RED, fs=11)
    link(d, ids[2], ids[3], "", exit=(0.5, 1), entry=(1, 0.5), color=RED)
    link(d, ids[3], ids[4], "nộp đáp án", exit=(0, 0.5), entry=(0.5, 1), color=RED, fs=11)
    link(d, ids[4], ids[0], "", exit=(0.5, 0), entry=(0, 0.5), color=RED)
    d.ellipse(260, 195, 195, 145, "<b>Vòng học khép kín</b><br>bốn mô-đun<br><i>tự làm không gọi LLM</i>",
              pal=("#FBEFEE", RED), fs=12)
    d.save(OUT / "h2_4_vong_hoc.drawio")


# ---------------------------------------------------------------- Hình 2.5: chia dữ liệu
def h2_5():
    d = Diagram("h2_5_chia_du_lieu", font_size=12)
    x0, w = 110, 580
    for i, (lab, n) in enumerate((("người học u₁", 40), ("người học u₂", 20), ("người học u₃", 60))):
        y = 30 + i * 64
        d.text(10, y, 95, 32, lab, fs=12, align="right", italic=True)
        x = x0
        for frac, pal, t in ((0.70, "l1", "lịch sử 70%"), (0.15, "l4", "validation 15%"), (0.15, "l6", "test 15%")):
            ww = w * frac
            d.box(x, y, ww, 32, t if i == 0 else "", pal=pal, rounded=False, fs=11)
            x += ww
        for k in range(n):
            tx = round(x0 + (k + 0.5) * w / n, 2)
            d.free_edge(tx, y + 32, tx, y + 38, "", "endArrow=none;strokeColor=#555555;strokeWidth=1;")
    d.arrow(x0, 226, x0 + w + 16, 226, "")
    d.text(x0 + w - 240, 230, 256, 20, "thời gian (theo từng người học)", fs=11, italic=True, align="right")
    d.text(x0 - 100, 258, w + 100, 52, "Mỗi vạch là một sự kiện trả lời. Sự kiện của từng người học được xếp theo thời "
                                       "gian rồi cắt theo tỷ lệ 70/15/15: mô hình khớp trên phần lịch sử, cấu hình chọn "
                                       "trên validation, số báo cáo lấy trên test.", fs=12, align="left")
    d.save(OUT / "h2_5_chia_du_lieu.drawio")


# ---------------------------------------------------------------- Hình 2.6: truy xuất thích ứng
def h2_6():
    d = Diagram("h2_6_truy_xuat", font_size=12)
    W, Hh, G = 210, 104, 35
    X = [10, 10 + W + G, 10 + 2 * (W + G)]
    Y = [10, 160, 310]
    q = d.box(X[0], Y[0], W, Hh, H("Truy vấn mẫu", "“A student with mastery {M} on {skill} needs a worked example at "
                                                   "difficulty level {level} of 5.”"), pal="gray", fs=11, spacing=5)
    en = d.box(X[1], Y[0], W, Hh, H("Viết lại và mã hóa", "bộ viết lại truy vấn; BGE bge-small-en-v1.5, 384 chiều, chuẩn hóa "
                                                          "L2"), pal="l2", fs=11, spacing=5)
    fl = d.box(X[2], Y[0], W, Hh, H("Lọc ứng viên", "chỉ bài giải mẫu gắn kỹ năng k"), pal="l2", fs=12, spacing=5)
    s1 = d.box(X[2], Y[1], W, Hh, H("Giai đoạn 1", "cosine giữa truy vấn và đoạn, giữ top-50"), pal="l3", fs=12,
               spacing=5)
    s2 = d.box(X[1], Y[1], W, Hh, H("Giai đoạn 2", "cross-encoder ms-marco-MiniLM-L-6-v2 chấm lại 50 cặp"), pal="l3",
               fs=12, spacing=5)
    sg = d.box(X[0], Y[1], W, Hh, H("Ba tín hiệu", "sem = minmax(CE)<br>prof = clip((cos(v, c<sub>k</sub>) + 1)/2)"
                                                   "<br>ZPD(d − M)"), pal="l4", fs=12, spacing=5)
    sc = d.box(X[0], Y[2], W, Hh, H("Điểm cuối", "score = (1 − β)·sem + β·prof·ZPD,<br>β = 0,65"), pal="l4", fs=12,
               spacing=5)
    out = d.box(X[1], Y[2], W, Hh, H("Đầu ra D′", "bỏ bài cùng họ; top-5 đánh giá tập vàng hoặc 1–3 ví dụ cho Mô-đun 4"),
                pal="l5", fs=11, spacing=5)
    d.box(X[2], Y[2], W, Hh, "M: mức thành thạo của truy vấn; d: độ khó của đoạn; c<sub>k</sub>: tâm vector các bài giải "
                             "mẫu của kỹ năng k (vector hồ sơ)", pal=NOTE, fs=11, dashed=True, align="left", spacing=8)
    d.edge(q, en, "")
    d.edge(en, fl, "")
    d.edge(fl, s1, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(s1, s2, "")
    d.edge(s2, sg, "")
    d.edge(sg, sc, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(sc, out, "")
    d.save(OUT / "h2_6_truy_xuat.drawio")


# ---------------------------------------------------------------- Hình 2.7: dải ZPD trên p̂
def h2_7():
    d = Diagram("h2_7_dai_zpd", font_size=12)
    x0, w, y = 40, 600, 64

    def X(p):
        return round(x0 + w * p, 2)

    segs = [(0, 0.35, "l6", "Còn khó<br>p̂ &lt; 0,35"), (0.35, 0.5, "l3", "Thử thách"),
            (0.5, 0.8, ("#E3E3E3", "#333333"), "<b>Vừa sức</b><br>[0,5; 0,8]"), (0.8, 0.9, "l1", "Sát<br>trình độ"),
            (0.9, 1.0, "gray", "Ôn lại")]
    for a, b, pal, t in segs:
        d.box(X(a), y, X(b) - X(a), 56, t, pal=pal, rounded=False, fs=12)
    d.arrow(x0 - 6, y + 76, x0 + w + 24, y + 76, "")
    for p, lab in ((0, "0"), (0.35, "0,35"), (0.5, "0,5"), (0.7, "0,7"), (0.8, "0,8"), (0.9, "0,9"), (1.0, "1")):
        d.free_edge(X(p), y + 70, X(p), y + 82, "", "endArrow=none;strokeColor=#333333;strokeWidth=1.2;")
        d.text(X(p) - 24, y + 84, 48, 18, lab, fs=11)
    d.text(x0 + w + 26, y + 66, 30, 20, "p̂", fs=13, italic=True, align="left")
    d.free_edge(X(0.7), y - 30, X(0.7), y, "", f"endArrow=block;endFill=1;strokeColor={RED};strokeWidth=2;")
    d.text(X(0.7) - 80, y - 54, 160, 22, "mục tiêu p̂ = 0,7", fs=12, bold=True, color=RED)
    d.text(x0, y + 110, w, 52, "Độ phù hợp: fit = 1 − |p̂ − 0,7| / 0,7. Các bài thuộc dải Vừa sức được ưu tiên "
                              "xếp trước và đa dạng hóa theo chủ đề và dạng bài.", fs=12, align="left")
    d.save(OUT / "h2_7_dai_zpd.drawio")


# ---------------------------------------------------------------- Hình 2.8: sinh có kiểm tra
def h2_8():
    d = Diagram("h2_8_sinh_kiem_tra", font_size=12)
    c1 = d.box(10, 10, 210, 100, H("GenerationContext", "D′ (top-5), bài gốc, ảnh chụp hồ sơ, ràng buộc"), pal="l5",
               fs=12, spacing=6)
    c2 = d.box(245, 10, 210, 100, H("Prompt", "luật hệ thống, JSON schema, tài liệu, yêu cầu viết lại bài gốc"),
               pal="white", fs=12, spacing=6)
    c3 = d.box(480, 20, 210, 80, H("LLM", "qwen/qwen3-32b qua OpenRouter"), pal="gray", fs=12)
    c4 = d.rhombus(490, 150, 190, 100, "Qua mọi bộ<br>kiểm tra?", fs=12)
    ok = d.box(480, 300, 210, 80, H("Tách trường riêng", "answer_key, working ở máy chủ; bài <b>draft</b>"), pal="l2",
               fs=12)
    q = d.rhombus(265, 155, 170, 90, "Lần thử &lt; 3?", fs=12)
    nr = d.box(245, 300, 210, 80, H("needs_review", "đề trống; giáo viên sửa hoặc loại"), pal="l6", fs=12)
    d.edge(c1, c2, "")
    d.edge(c2, c3, "", exit=(1, 0.5), entry=(0, 0.5))
    d.edge(c3, c4, "JSON", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(c4, ok, "đạt", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(c4, q, "không", exit=(0, 0.5), entry=(1, 0.5), fs=11)
    link(d, q, c3, "có: prompt sửa, nêu đúng lỗi", exit=(0.5, 0), entry=(0.2, 1), fs=11,
         pts=[(350, 128), (d.P(c3, 0.2, 1)[0], 128)])
    d.edge(q, nr, "không", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    chk = ("<b>Bộ kiểm tra đầu ra</b><br>1. JSON đúng schema, đủ trường<br>2. đúng kỹ năng yêu cầu<br>"
           "3. độ khó trong khoảng cho phép<br>4. đáp án tự chấm được<br>5. gợi ý, lý do không lộ đáp án<br>"
           "6. không chép lại tài liệu nguồn<br>7. supporting_doc_ids ⊂ D′, cùng kỹ năng; grounded = true<br>"
           "8. personalization_basis có trong hồ sơ")
    d.box(10, 140, 210, 200, chk, pal=NOTE, fs=11, align="left", valign="top", dashed=True, spacing=8)
    d.save(OUT / "h2_8_sinh_kiem_tra.drawio")


# ---------------------------------------------------------------- Hình 2.9: xử lý tin nhắn Socratic (thuần phương pháp)
def h2_9():
    d = Diagram("h2_9_socratic", font_size=12)
    cx, W = 240, 245
    x0 = cx - W / 2
    m0 = d.box(x0, 30, W, 46, "Tin nhắn thứ n của học sinh", pal="gray", fs=12)
    q1 = d.rhombus(x0, 96, W, 96, "Khớp đáp án cuối?<br>(kể cả câu bọc đáp án)", fs=11)
    ok = d.box(450, 119, 230, 50, H("Hoàn thành", "kết thúc phiên, mời nộp đáp án cuối"), pal="l2", fs=11)
    sc = d.box(x0, 218, W, 72, H("Kiểm tra bước + RAG thích ứng",
                                 "kiểm tra bước tất định · Mô-đun 3 truy xuất tập ví dụ D′ theo d<sub>cầu</sub>"),
               pal="l6", fs=11)
    lm = d.box(x0, 318, W, 86, H("LLM + hậu kiểm quy tắc Socratic",
                                 "chấm bước theo lời giải ẩn · viết 1 câu hỏi gợi mở; sửa lỗi ≤ 3 lần"),
               pal="l5", fs=11)
    q2 = d.rhombus(x0, 430, W, 92, "Bước đúng<br>và n &lt; 12?", fs=12)
    nx = d.box(450, 451, 230, 54, H("Bước đúng", "xác nhận ngắn, hỏi bước kế (không kèm ví dụ)"), pal="l2", fs=11)
    ms = d.box(x0, 550, W, 38, "Lượt sai + 1", pal="l3", fs=12)
    q3 = d.rhombus(x0, 616, W, 92, "Đủ 4 lượt sai<br>hoặc n = 12?", fs=12)
    lim = d.box(450, 637, 230, 50, H("Dừng phiên", "kết thúc phiên, mời nộp đáp án cuối"), pal="gray", fs=11)
    hn = d.box(x0, 738, W, 62, H("Gợi ý kèm tập ví dụ D′",
                                 "1 câu hỏi đối chiếu ví dụ so sánh (dự phòng theo ngộ nhận khi LLM lỗi)"), pal="l3", fs=11)
    d.edge(m0, q1, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(q1, ok, "có", fs=11)
    d.edge(q1, sc, "không", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(sc, lm, "kết quả bước + tập D′", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(lm, q2, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(q2, nx, "có", fs=11)
    d.edge(q2, ms, "không", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(ms, q3, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(q3, lim, "có", fs=11)
    d.edge(q3, hn, "không", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    link(d, hn, m0, "", exit=(0, 0.5), entry=(0, 0.5), via=34, dashed=True,
         pts=[(34, d.P(hn, 0, 0.5)[1]), (34, d.P(m0, 0, 0.5)[1])])
    link(d, nx, m0, "chờ tin nhắn mới", exit=(1, 0.5), entry=(0.5, 0), fs=11, dashed=True,
         pts=[(704, d.P(nx, 1, 0.5)[1]), (704, 10), (cx, 10)], lpos=0.2)
    d.text(38, 420, 72, 40, "chờ tin<br>nhắn mới", fs=11, align="left")
    d.save(OUT / "h2_9_socratic.drawio")


if __name__ == "__main__":
    only = set(sys.argv[2:])
    for f in (h1_1, h2_1, h2_2, h2_3, h2_4, h2_5, h2_6, h2_7, h2_8, h2_9):
        if not only or f.__name__ in only:
            f()
    print("ok")
