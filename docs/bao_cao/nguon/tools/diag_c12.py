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


# ---------------------------------------------------------------- Hình 2.1: kiến trúc
def h2_1():
    d = Diagram("h2_1_kien_truc", font_size=12)
    d.group(10, 10, 700, 140, "MOODLE (plugin local_aitutor)", pal=("#F7F7F7", "#888888"), fs=12)
    gv = d.box(30, 48, 300, 84, H("Giáo viên: trang Bài tập", "chọn chủ đề, chế độ, số bài mỗi nhóm; duyệt, sửa, loại "
                                                            "bài; tổng quan lớp"), pal="white", fs=12, spacing=6)
    hs = d.box(390, 48, 300, 84, H("Học sinh: trang Luyện tập", "bài gợi ý kèm lý do và nguồn; nộp bài; hội thoại "
                                                              "Socratic; hồ sơ"), pal="white", fs=12, spacing=6)
    svc = d.group(10, 180, 700, 510, "", pal=("#FFFFFF", "#555555"))
    d.text(20, 664, 360, 22, "<b>DỊCH VỤ TRỢ GIẢNG TRỰC TUYẾN</b> (FastAPI)", fs=12, align="left")
    t4 = d.box(150, 220, 430, 80, H("Tầng 4. Gợi ý và lập kế hoạch theo ZPD",
                                    "p̂ hiệu chỉnh, dải [0,5; 0,8], d*; chia nhóm, khớp đường cong; xếp kho của lớp"),
               pal="l4", fs=12, spacing=6)
    t3 = d.box(30, 360, 280, 80, H("Tầng 3. Truy xuất thích ứng",
                                   "BGE top-50 → cross-encoder → ngữ nghĩa + hồ sơ × ZPD → top-5"), pal="l3", fs=12,
               spacing=6)
    t5 = d.box(30, 500, 280, 100, H("Tầng 5. Sinh nhiệm vụ và trợ giảng Socratic",
                                    "qwen3-32b, JSON schema, bộ kiểm tra, sửa tối đa 3 lần; máy trạng thái Socratic"),
               pal="l5", fs=12, spacing=6)
    t6 = d.box(420, 360, 280, 100, H("Tầng 6. Chấm điểm và cập nhật thích ứng",
                                     "chấm theo đáp án, tương đương giá trị, chống nộp trùng; EMA α = 0,1; Elo phía bài"),
               pal="l6", fs=12, spacing=6)
    db = d.cylinder(420, 520, 280, 90, H("PostgreSQL", "hồ sơ, kho của lớp, bài làm, hội thoại, nhật ký quyết định"),
                    pal="gray", fs=12)
    # generation loop
    d.edge(gv, t4, "① yêu cầu vòng sinh · ⑤ duyệt", color=BLUE, exit=((200 - 30) / 300, 1),
           entry=((200 - 150) / 430, 0), start_arrow="block", fs=11)
    d.edge(t4, t3, "② kỹ năng, d*, bài gốc", color=BLUE, exit=((170 - 150) / 430, 1), entry=(0.5, 0), fs=11)
    d.edge(t3, t5, "③ D′ (top-5)", color=BLUE, exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(t5, db, "④ lưu nháp", color=BLUE, exit=(1, 0.7), entry=(0, (570 - 520) / 90), fs=11)
    # learning loop
    d.edge(hs, t4, "ⓐ xếp kho của lớp", color=RED, exit=((450 - 390) / 300, 1), entry=((450 - 150) / 430, 0),
           start_arrow="block", fs=11)
    d.edge(hs, t6, "ⓑ nộp bài", color=RED, exit=((650 - 390) / 300, 1), entry=((650 - 420) / 280, 0), fs=11)
    d.edge(t6, db, "ⓒ cập nhật M, d̂", color=RED, exit=(0.5, 1), entry=(0.5, 0), fs=11)
    link(d, hs, t5, "ⓓ hội thoại Socratic (/tutor)", exit=(1, 0.5), entry=(0.5, 1), color=RED, fs=11,
         pts=[(722, 90), (722, 645), (170, 645)], lpos=0.3)
    link(d, db, t4, "hồ sơ, kho", exit=(0, 0.3), entry=((365 - 150) / 430, 1), color="#666666", dashed=True, fs=11,
         pts=[(365, d.P(db, 0, 0.3)[1])])
    # offline band
    d.group(10, 720, 700, 220, "XÂY DỰNG NGOẠI TUYẾN <span style='font-weight:normal'>(chạy lại khi dữ liệu đổi)</span>",
            pal=("#F7F7F7", "#888888"), dashed=True, fs=12)
    art = d.doc(30, 752, 660, 52, "<b>Tệp mô hình (chỉ đọc):</b> tham số · kho đoạn (14.931) · "
                                 "ngân hàng (3.956 bài) · ma trận vector (4.702 × 384) · "
                                 "đường cong bộ sinh", pal=("#FFFFFF", "#666666"), fs=11, )
    t1 = d.box(30, 830, 210, 96, H("Tầng 1. Dữ liệu và hồ sơ", "3 bộ nhật ký → một lược đồ; chia 70/15/15; α, hệ số p̂, "
                                                             "prior kỹ năng"), pal="l1", fs=11, spacing=5)
    t2 = d.box(255, 830, 210, 96, H("Tầng 2. Kho tri thức", "Khan, GSM8K, MATH → đoạn; kỹ năng; độ khó, mức 1–5; "
                                                          "vector BGE"), pal="l2", fs=11, spacing=5)
    cv = d.box(480, 830, 210, 96, H("Đường cong bộ sinh", "mức yêu cầu 1–5 → mức thực tế trên thang của kho"),
               pal="l5", fs=11, spacing=5)
    for b in (t1, t2, cv):
        d.edge(b, art, "", color="#666666", exit=(0.5, 0), entry=((d.P(b, 0.5, 0)[0] - 30) / 660, 1))
    d.edge(art, svc, "nạp khi khởi động, kiểm tra băm", color="#666666", dashed=True,
           exit=((560 - 30) / 660, 0), entry=((560 - 10) / 700, 1), fs=11)
    # legend
    d.text(420, 665, 280, 20, "①–⑤: vòng sinh · ⓐ–ⓓ: vòng học", fs=11, align="left")
    d.save(OUT / "h2_1_kien_truc.drawio")


# ---------------------------------------------------------------- Hình 2.2: luồng ngoại tuyến
def h2_2():
    d = Diagram("h2_2_ngoai_tuyen", font_size=12)
    cols = [(10, "l1", "Tầng 1: dữ liệu người học"), (250, "l2", "Tầng 2: kho tri thức"),
            (490, "l5", "Tầng 5: hiệu chuẩn bộ sinh")]
    W, Hh, G = 220, 74, 22
    steps = {
        0: [H("Nhật ký gốc", "ASSISTments 2009, 2012, Junyi 2015"),
            H("Làm sạch, gộp lược đồ", "⟨u, k, i, S, t⟩; gắn kỹ năng chuẩn"),
            H("Chia theo thời gian", "70/15/15 sự kiện của từng người học"),
            H("Ước lượng trên lịch sử", "α của EMA; hệ số p̂; prior kỹ năng"),
            H("Chọn trên validation", "dải ZPD [0,5; 0,8]; báo cáo trên test")],
        1: [H("Nguồn bài giải", "Khan (bài giải mẫu, bước gợi ý), GSM8K, MATH"),
            H("Làm sạch, chia đoạn", "≤ 512 token BGE, chia đệ quy, chồng 50 từ"),
            H("Gắn kỹ năng", "SkillMapper theo từ điển; loại bài không gắn được"),
            H("Hiệu chỉnh độ khó", "tỷ lệ đúng co rút, đẳng biến, số phép tính, Level → hạng, mức 1–5"),
            H("Mã hóa", "BGE, chuẩn hóa L2; vector hồ sơ của kỹ năng")],
        2: [H("Sinh thử", "qwen3-32b sinh bài ở mức 1–5 (điều kiện C3)"),
            H("Chấm độ khó", "phiếu 1–5 do judge chấm, đối chiếu người chấm"),
            H("Đổi thang", "mức kho = (điểm − 1,182) / 0,384"),
            H("Đường cong", "độ khó kỳ vọng của bài sinh ở từng mức")],
    }
    arts = ["Tệp tham số", "Kho đoạn<br>Ngân hàng bài<br>Ma trận vector",
            "Đường cong bộ sinh"]
    art_ids = []
    for ci, (x, pal, title) in enumerate(cols):
        d.box(x, 10, W, 36, title, pal=pal, bold=True, fs=12, rounded=False)
        prev = None
        y = 64
        for t in steps[ci]:
            b = d.box(x, y, W, Hh, t, pal=pal, fs=12, spacing=5)
            if prev:
                d.edge(prev, b, "", exit=(0.5, 1), entry=(0.5, 0))
            prev = b
            y += Hh + G
        a = d.doc(x + 20, 556, W - 40, 64, arts[ci], pal=("#FFFFFF", "#666666"), fs=11)
        d.edge(prev, a, "", exit=(0.5, 1), entry=(0.5, 0))
        art_ids.append(a)
    chk = d.box(10, 660, 700, 44, "<b>Kiểm tra băm:</b> dịch vụ chỉ khởi động khi băm của các tệp đầu vào khớp với tệp "
                                  "mô hình đã dựng", pal="gray", fs=12)
    for a in art_ids:
        d.edge(a, chk, "", exit=(0.5, 1), entry=((d.P(a, 0.5, 1)[0] - 10) / 700, 0), color="#666666")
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


# ---------------------------------------------------------------- Hình 2.4: vòng học
def h2_4():
    d = Diagram("h2_4_vong_hoc", font_size=12)
    W, Hh = 210, 96
    pos = [(245, 10), (480, 130), (480, 300), (245, 420), (10, 300), (10, 130)]
    items = [
        ("gray", H("① Học sinh mở trang luyện tập", "Moodle gửi các bài chưa làm của kho lớp")),
        ("l4", H("② Tầng 4 xếp hạng", "theo |p̂ − 0,7|; nhãn vùng ZPD và lý do; bỏ bài đã làm ở khóa khác")),
        ("l5", H("③ Học sinh làm bài", "nhập đáp án, hoặc hội thoại Socratic từng bước (/tutor)")),
        ("l6", H("④ Tầng 6 chấm", "dung sai số, khớp chuẩn hóa, tương đương giá trị; nộp trùng trả lại kết quả cũ")),
        ("l1", H("⑤ Cập nhật hồ sơ", "M ← αS + (1 − α)M, α = 0,1; làm mới Ā, σ, W, ST, pace")),
        ("l6", H("⑥ Độ khó bài sinh", "Elo phía bài: logit e += K<sub>n</sub>(y − p̂)/c<sub>e</sub>")),
    ]
    ids = [d.box(x, y, W, Hh, t, pal=pal, fs=12, spacing=6) for (x, y), (pal, t) in zip(pos, items)]
    link(d, ids[0], ids[1], "", exit=(1, 0.5), entry=(0.5, 0), color=RED)
    d.edge(ids[1], ids[2], "", exit=(0.5, 1), entry=(0.5, 0), color=RED)
    link(d, ids[2], ids[3], "", exit=(0.5, 1), entry=(1, 0.5), color=RED)
    link(d, ids[3], ids[4], "", exit=(0, 0.5), entry=(0.5, 1), color=RED)
    d.edge(ids[4], ids[5], "", exit=(0.5, 0), entry=(0.5, 1), color=RED)
    link(d, ids[5], ids[0], "", exit=(0.5, 0), entry=(0, 0.5), color=RED)
    d.ellipse(255, 172, 190, 170, "<b>Vòng học</b><br>mỗi lượt, từng học sinh<br><i>chấm không cần LLM</i>",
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
    en = d.box(X[1], Y[0], W, Hh, H("Viết lại và mã hóa", "QueryRewriter; BGE bge-small-en-v1.5, 384 chiều, chuẩn hóa "
                                                          "L2"), pal="l2", fs=12, spacing=5)
    fl = d.box(X[2], Y[0], W, Hh, H("Lọc ứng viên", "chỉ bài giải mẫu gắn kỹ năng k"), pal="l2", fs=12, spacing=5)
    s1 = d.box(X[2], Y[1], W, Hh, H("Giai đoạn 1", "cosine giữa truy vấn và đoạn, giữ top-50"), pal="l3", fs=12,
               spacing=5)
    s2 = d.box(X[1], Y[1], W, Hh, H("Giai đoạn 2", "cross-encoder ms-marco-MiniLM-L-6-v2 chấm lại 50 cặp"), pal="l3",
               fs=12, spacing=5)
    sg = d.box(X[0], Y[1], W, Hh, H("Ba tín hiệu", "sem = minmax(CE)<br>prof = clip((cos(v, c<sub>k</sub>) + 1)/2)"
                                                   "<br>ZPD(d − M)"), pal="l4", fs=12, spacing=5)
    sc = d.box(X[0], Y[2], W, Hh, H("Điểm cuối", "score = (1 − β)·sem + β·prof·ZPD,<br>β = 0,65"), pal="l4", fs=12,
               spacing=5)
    out = d.box(X[1], Y[2], W, Hh, H("Đầu ra D′", "bỏ tài liệu của bài gốc, giữ top-5 làm ngữ cảnh cho Tầng 5"),
                pal="l5", fs=12, spacing=5)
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
    d.text(x0, y + 110, w, 52, "Độ phù hợp: fit = 1 − |p̂ − 0,7| / 0,7. Học sinh thiếu bài khi có ít hơn 5 bài chưa làm "
                              "với p̂ trong dải vừa sức; d* là độ khó làm cho p̂ = 0,7.", fs=12, align="left")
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


# ---------------------------------------------------------------- Hình 2.9: xử lý tin nhắn Socratic
def h2_9():
    d = Diagram("h2_9_socratic", font_size=12)
    cx, W = 240, 230
    x0 = cx - W / 2
    m0 = d.box(x0, 30, W, 46, "Tin nhắn thứ n của học sinh", pal="gray", fs=12)
    q1 = d.rhombus(x0, 100, W, 96, "Khớp đáp án cuối?<br>(tương đương giá trị)", fs=11)
    ok = d.box(440, 123, 230, 50, H("correct", "kết thúc, ghi nhận đúng"), pal="l2", fs=12)
    sc = d.box(x0, 226, W, 64, H("Kiểm tra bước", "thay đáp án vào phương trình của học sinh"), pal="l6", fs=12)
    lm = d.box(x0, 320, W, 80, H("LLM soạn câu trả lời", "TUTOR_REPLY_SCHEMA, chặn lộ đáp án; tự đánh giá bước "
                                                       "khi kiểm tra bước không kết luận được"), pal="l5", fs=11)
    q2 = d.rhombus(x0, 428, W, 96, "Bước đúng<br>và n &lt; 12?", fs=12)
    nx = d.box(440, 451, 230, 50, H("next_step", "hỏi bước kế; không tính lượt sai"), pal="l2", fs=12)
    ms = d.box(x0, 556, W, 40, "Lượt sai + 1", pal="l3", fs=12)
    q3 = d.rhombus(x0, 626, W, 96, "Đủ 4 lượt sai<br>hoặc n = 12?", fs=12)
    lim = d.box(440, 649, 230, 50, H("limit_reached", "kết thúc, mời nộp đáp án cuối"), pal="gray", fs=12)
    hn = d.box(x0, 752, W, 56, H("hint", "gợi ý theo bậc (lời LLM; gợi ý soạn sẵn khi LLM lỗi)"), pal="l3", fs=11)
    d.edge(m0, q1, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(q1, ok, "có", fs=11)
    d.edge(q1, sc, "không", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(sc, lm, "đúng / sai / không kết luận", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(lm, q2, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(q2, nx, "có", fs=11)
    d.edge(q2, ms, "không", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    d.edge(ms, q3, "", exit=(0.5, 1), entry=(0.5, 0))
    d.edge(q3, lim, "có", fs=11)
    d.edge(q3, hn, "không", exit=(0.5, 1), entry=(0.5, 0), fs=11)
    link(d, hn, m0, "", exit=(0, 0.5), entry=(0, 0.5), via=40, dashed=True,
         pts=[(40, d.P(hn, 0, 0.5)[1]), (40, d.P(m0, 0, 0.5)[1])])
    link(d, nx, m0, "chờ tin nhắn mới", exit=(1, 0.5), entry=(0.5, 0), fs=11, dashed=True,
         pts=[(700, d.P(nx, 1, 0.5)[1]), (700, 10), (cx, 10)], lpos=0.2)
    d.text(44, 420, 70, 40, "chờ tin<br>nhắn mới", fs=11, align="left")
    d.save(OUT / "h2_9_socratic.drawio")


if __name__ == "__main__":
    only = set(sys.argv[2:])
    for f in (h1_1, h2_1, h2_2, h2_3, h2_4, h2_5, h2_6, h2_7, h2_8, h2_9):
        if not only or f.__name__ in only:
            f()
    print("ok")
