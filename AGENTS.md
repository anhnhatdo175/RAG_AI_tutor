# Hướng dẫn cho trợ lý AI làm việc trên repo này

Repo của một đồ án tốt nghiệp (nhóm 3 người). Repo gồm pipeline trợ giảng AI sáu tầng: mô hình người học, kho tri thức, truy xuất thích ứng, gợi ý theo vùng phát triển gần (ZPD), LLM sinh bài và hỏi gợi mở Socratic, cập nhật sau khi chấm. Hệ thống chạy trên Moodle gồm dịch vụ REST (`lmsrag/service`) và plugin `moodle/local_aitutor`. Mã và thực nghiệm mô tả ở `README.md`. Tệp này chủ yếu dành cho việc **sửa báo cáo đồ án**.

## Báo cáo ở đâu

- Bản hiện tại (Chương 1–3, phụ lục): `output/Chuong1_2_3_hoan_thien_13-12_v2.docx`. Bản này dựng từ nguồn, mục lục đã cập nhật.
- Nguồn: `docs/bao_cao/nguon/tools/content_*.py` (mỗi chương là một danh sách khối nội dung). Cấu trúc khối, cách dựng lại và quy ước viết ở `docs/bao_cao/nguon/README.md`. Đọc tệp đó trước khi sửa.
- Sơ đồ do `tools/diag_c12.py` (Chương 1–2) và `tools/diag_c3.py` (Chương 3) sinh ra thành `docs/bao_cao/so_do/*.drawio`, rồi `tools/render.py` xuất thành `so_do/png/`. Muốn sửa sơ đồ thì sửa hai script đó. Sửa tay `.drawio` hay PNG sẽ bị ghi đè ở lần sinh sau.
- `docs/bao_cao/hinh/`: biểu đồ (`tools/hinh_do_tin_cay.py`) và ảnh giao diện đã cắt khung Moodle (`tools/cat_anh_giao_dien.py`, từ ảnh gốc `docs/chuong3/img/p3-06/`).
- Báo cáo **không** dùng `docs/chuong3/*.puml`, `docs/chuong3/img/so_do/` và `docs/chuong2/hinh_2_1_kien_truc.py`. Đó là tư liệu cũ; sửa chúng không làm báo cáo thay đổi.
- Tư liệu báo cáo có dùng: `docs/chuong3/test_cases.md` (mã TCxx, Mxx ở mục 3.4.4), `docs/chuong3/khao_sat/phieu_khao_sat.md` (Phụ lục G).

## Cách sửa

1. Sửa trong `content_*.py` (hoặc script sơ đồ), rồi dựng lại theo README của nguồn. Kết quả dựng phải in `problems none`.
2. Mục lục, danh mục hình/bảng và số trang chỉ cập nhật được bằng Microsoft Word (`tools/word_fields.ps1`, chỉ chạy trên Windows có Word; đóng WPS trước). Không có Word thì báo người dùng mở tệp trong Word, chọn tất cả rồi bấm F9.
3. Người dùng tự xuất PDF; chỉ cần giao tệp `.docx`.
4. Không ghi đè tệp `.docx` đang mở (có tệp khóa `~$…` cạnh nó); dựng ra tên mới, ví dụ thêm `_v3`.
5. Nếu người trong nhóm đã sửa thẳng trên Word, lần dựng sau sẽ xóa các sửa đổi đó. Trước khi dựng, so văn bản của bản Word với nguồn và chép các sửa đổi vào `content_*.py`.
6. Sau khi sửa:
   - tìm tên tệp lọt vào văn bản (`.py`, `.jsonl`, `.json`, `.npz`, `.csv`, `.php`, `.md`, `.sh`, `.env`);
   - kiểm tra mọi tham chiếu `{f:}`, `{t:}`, `{e:}`, `{c:}` vẫn trỏ đúng;
   - kiểm tra sơ đồ mới không có màu.

## Quy ước viết (nhóm đã thống nhất, không đổi lại)

- Sơ đồ chỉ đen trắng. Ảnh chụp màn hình được giữ màu.
- Không viết đoạn giới thiệu hay lộ trình ở đầu chương, đầu mục ("Chương này trình bày…", "Mục 2.1 trình bày…").
- Không ghi tên tệp, đường dẫn mô-đun hay câu lệnh trong văn bản và sơ đồ; gọi theo vai trò (tệp tham số, kho đoạn, ngân hàng bài, ma trận vector, đường cong bộ sinh, trang giáo viên, trang luyện tập, lớp client, luồng vòng sinh…). Tên lớp, bảng CSDL, endpoint, biến môi trường và thông điệp phương thức trong sơ đồ UML được giữ vì là nội dung thiết kế.
- Không phần nào biết trước kết quả của phần sau:
  - Chương 1 không nêu kết quả của Chương 2–3.
  - Mục 2.1–2.7 chỉ trỏ tới mục 2.9.x, không nêu kết quả.
  - Mục 3.1–3.3 (yêu cầu, phân tích, thiết kế) không chứa số đo, ảnh chụp hay mã test; những thứ đó nằm ở 3.4–3.6.
  - Chương 3 được nhắc lại kết quả của Chương 2.
- Mô tả dữ liệu trung tính. Không biện minh kiểu "đây là bộ duy nhất…, vì vậy…"; lý do chọn đặt ở chỗ dùng.
- Thuật ngữ:
  - "phần test", "phần validation";
  - "môi trường đánh giá" (seed 2026) và "môi trường chỉnh tham số" (seed 2027), không dùng "thế giới";
  - "pool", "seed" và "prompt" đã được giải thích ở lần dùng đầu.
- Tránh văn nói ("sinh hỏng", "chê sai", "bác nhầm", "tưởng khó"). Nói "không sinh được bài hợp lệ".
- Số viết theo kiểu Việt Nam: dấu phẩy thập phân (0,880), dấu chấm phân nghìn (14.931), khoảng tin cậy `[0,693; 0,749]`, số âm dùng dấu "−".
- Đánh số giả thuyết khác nhau giữa báo cáo và mã:
  - báo cáo dùng GT1–GT4, xếp theo câu hỏi nghiên cứu CH1–CH4 (mục 1.5.3);
  - mã và `reports/` dùng H1–H7;
  - bảng đối chiếu ở Phụ lục A: GT1a–c = H3a–c, GT2a/b = H4/H5, GT3a–c = H6, GT4a–c = H7a–c. H1, H2 chỉ ở Phụ lục D; H7 v2 là phân tích thăm dò.

## Quyết định nội dung đã chốt (không tự ý đổi)

- **Truy xuất tầng 3:** phương pháp là Adaptive-Linear (mã `adaptive_old`) không có lọc cộng tác (CF). Adaptive-LTR cùng H1, H2 chỉ nằm ở Phụ lục D, như một phương án đã thử. Không nhắc lần đánh giá LLM dùng tài liệu từ LTR. "Hybrid LTR" ở tầng 4 (xếp nhiệm vụ) là thành phần khác, vẫn giữ.
- **Task Fit đã bỏ** khỏi phát biểu bài toán ở Chương 1. Mục 1.2.3 dùng các điều kiện hợp lệ mà mã thật sự kiểm tra; không thêm lại hàm fit.
- **Kết quả H1–H7 (GT1–GT4) là cuối cùng.** Tag `final-config` (commit 7a81300) và các tag `data-v1`, `gold-v1`, `prompt-v1` không được sửa hay gắn lại. Lần đánh giá lại với qwen3-32b (H7 v2) là thăm dò, không được trình bày như giả thuyết ghi trước.
- **Cách đọc chỉ số tầng 5:**
  - Mức bám nguồn (`grounding_judge`) là tỷ lệ câu có căn cứ, tính trung bình theo bài. Không viết "x % bài bám nguồn".
  - Độ khớp độ khó (`difficulty_fit`) là trung bình trên thang 0–1. Viết "0,880", không viết "88 %".
- **Nhãn:** nhãn do LLM (kể cả Claude) gán là nhãn AI, không gọi là nhãn vàng hay nhãn người. Tập truy vấn vàng do hai người gán.
- **Luồng hệ thống:** chỉ có một đường sinh bài, là vòng sinh theo lớp. Giáo viên chọn chủ đề và duyệt bài, không chọn mức độ khó. Danh sách chủ đề chỉ gồm chủ đề có bài trong ngân hàng và có mức sinh đo được.
- **Khảo sát người dùng mới được thiết kế, chưa thực hiện.**
  - Mục 3.6.4 chỉ trình bày thiết kế.
  - Bảng kết quả khảo sát nằm dạng chú thích trong `content_c3b.py`, để khôi phục khi có số liệu.
  - Không bịa số liệu khảo sát.
- **Ảnh giao diện** được chụp trước khi nạp lịch sử 306 câu trả lời của lớp demo. Vì vậy mục 3.4.3 mô tả theo Bảng 3.5, không theo kịch bản ở 3.6.2.
- **Hình 1.1 cũ đã bỏ có chủ đích.** Hình đó lặp Bảng 1.1, các công thức và các Hình 2.x, và ghi sai "trong vùng ZPD" thành điều kiện hợp lệ.
- **Mở đầu trùng một phần với Chương 1** là do mẫu đồ án yêu cầu.
- **Mỗi tầng ở Chương 2 không ép theo một khuôn cứng** (bài toán, vì sao, cách làm, ví dụ, đầu ra). Lý do đặt ở chỗ ra quyết định; đầu ra tóm ở bảng tầng.

## Nguồn số liệu

Mọi con số trong báo cáo phải truy được về một trong các nguồn sau:

- `reports/RESULTS.md`, `reports/tables/*.csv`, `reports/FINAL_CONFIG.md`;
- thẻ dữ liệu `lmsrag/data/cards/*.md` (assist2009, assist2012, junyi2015, corpus_v2, human_eval, llm_eval, simulation);
- `prereg/hypotheses.md` (giả thuyết và tiêu chí đạt);
- `configs/*.yaml` (tham số);
- `docs/chuong3/test_cases.md` (test case).

Không tự tạo số, không làm tròn lại khác bản gốc. Không tìm được nguồn thì hỏi người dùng. Khi sửa một con số, tìm mọi chỗ khác lặp lại nó (Mở đầu, tóm tắt cuối chương, Kết luận, bảng tổng hợp, phụ lục) và sửa cùng lúc.

## Việc còn mở (nhóm quyết, AI không tự làm)

- Các chỗ `[Cần điền]`: bìa, giảng viên hướng dẫn, thành viên, bảng phân công, lời cảm ơn, trang phê duyệt (`content_front.py`).
- Khảo sát người dùng (xem trên).
- Chụp lại ảnh giao diện trên lớp demo nhiều trình độ, ở cửa sổ hẹp hơn, vì chữ trong ảnh nhỏ khi in A4.
- Danh sách lỗi cần sửa (Chương 3 lặp Chương 2, nội dung hệ thống trong Chương 1–2, tham chiếu sai, số liệu không khớp): `docs/bao_cao/RA_SOAT_13-12.md`. Làm theo danh sách đó; mục C6 (Hình 2.1) cần nhóm quyết.
- Còn vài trang trống gần nửa trước các hình cao, vì Word không chia một hình qua hai trang.

## Bảo mật và git

- Repo có thể công khai. Không commit `.env`, khóa API hay thông tin cá nhân.
- Không commit các tệp chứa đáp án hoặc đề đánh giá:
  - `lmsrag/artifacts/` (gồm các lượt chạy LLM);
  - phiếu chấm `lmsrag/data/labels/d_*_eval_nguoi*.csv`.
  
  `.gitignore` đã chặn các tệp này; không xóa các dòng đó.
- Commit chỉ đứng tên người trong nhóm. Không thêm dòng `Co-Authored-By` của AI và không thêm chân "Generated with …" vào PR.
- Chỉ commit hay push khi người dùng yêu cầu. Báo cáo đang ở nhánh `docs/bao-cao-chuong-1-3`.
