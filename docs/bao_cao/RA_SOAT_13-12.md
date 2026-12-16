# Rà soát báo cáo Chương 1–3 (13/12/2026)

Bản được rà là `output/Chuong1_2_3_hoan_thien_13-12_v2.docx`, dựng từ nguồn hiện tại. Rà trên nguồn `docs/bao_cao/nguon/tools/` (văn bản trong `content_*.py`, sơ đồ trong `diag_c12.py` và `diag_c3.py`), theo các quy ước trong `AGENTS.md`.

Danh sách chia theo mức:

- **A** là sai sự thật, tham chiếu sai hoặc trái quy ước đã chốt. Nên sửa trước.
- **B** là chỗ Chương 3 lặp Chương 2. Nhận xét của giáo viên đã nêu: "Một số chi tiết kỹ thuật lặp lại Chương 2".
- **C** là chỗ Chương 1–2 chứa nội dung hệ thống, vốn thuộc Chương 3.
- **D** là các lỗi nhỏ.

Cuối tệp có danh sách những chỗ đã cân nhắc và giữ nguyên, để không sửa nhầm.

## Nguyên tắc chia nội dung

- Mỗi điều chỉ trình bày đầy đủ ở một chỗ.
- Chương 2 nói cái gì và vì sao: thuật toán, công thức, tham số, kết quả đo.
- Chương 3 nói hệ thống làm việc đó bằng gì: lớp, bảng dữ liệu, ai gọi ai, xử lý lỗi, triển khai, test, kết quả chạy trên Moodle. Khi cần thuật toán, Chương 3 dẫn về số mục, công thức `{e:…}` hoặc hình `{f:…}` của Chương 2, không chép lại.
- **Không đổi tiêu đề mục của Chương 3.** Khung 3.1–3.7, kể cả 3.3.6 "Quy trình RAG hai giai đoạn", 3.3.7 và mục 3.5 "Tích hợp mô hình ở Chương 2", do giáo viên quy định (ý E4 trong bản nhận xét v2). Chỉ thay nội dung bên dưới các tiêu đề này.

## A. Sửa trước

- [ ] **A1. Số kỹ năng không khớp nhau.**
  - 2.5.4 (`content_c2.py`) và 3.6.5 (`content_c3b.py`) ghi "32 trong 79 kỹ năng có trong ngân hàng không có bài nào có đáp án là số".
  - 3.3.5 và Hình 3.12 ghi ngân hàng còn bài ở 138 kỹ năng; 3.6.5 và Kết luận ghi "60 trong 138 chủ đề".
  - `reports/RESULTS.md` (dòng ngày 12/12/2026) chia 138 kỹ năng thành: 60 có cả bài ngân hàng tự chấm và mức AI sinh được, 70 chỉ AI sinh, 4 chỉ có ngân hàng, 4 không làm được gì. Như vậy 74 trong 138 kỹ năng không có bài đáp án số.
  - Đếm lại trên tệp ngân hàng v2, trước bước rà soát cặp bài–kỹ năng, ra 139 nhãn, trong đó 74 nhãn không có bài đáp án số. Con số 32/79 lấy từ thẻ mô phỏng (ngày 10/12), có thể đếm trên một phạm vi khác.
  - Sửa: đối chiếu với danh mục mà `GET /skills` trả về, rồi dùng một cặp số thống nhất (nhiều khả năng là 74/138) ở cả 2.5.4 và 3.6.5. Nếu giữ 79 thì phải nói rõ 79 là tập kỹ năng nào.
- [ ] **A2. 1.4.2 trỏ sai mục.** Câu "co về trung bình của nhóm bài cùng loại để giảm nhiễu (mục 2.3.2)": phép co này nằm ở 2.3.3 (công thức `{e:shrink}`), không ở 2.3.2. Sửa thành 2.3.3.
- [ ] **A3. 1.4.6 trỏ sai mục.** Câu "dịch vụ băm thêm một lần nữa trước khi lưu (mục 3.3.3)": băm hai lớp được trình bày ở 3.5.2 (hai công thức giả danh). Sửa thành 3.5.2. Xem thêm C7.
- [ ] **A4. Chương 1 nêu trước kết quả của Chương 2.** Cuối 1.3.1 có câu "Chương 2 so sánh hai cách lượng hóa trên nhật ký làm bài thật và chọn cách thứ hai." Bỏ vế "và chọn cách thứ hai".
- [ ] **A5. Phần phương pháp nêu kết quả đo.** Cuối 2.2.1 có đoạn "Việc loại kỹ năng chưa ánh xạ làm ASSISTments 2009 khó hơn khoảng 4 điểm phần trăm… −0,039 [−0,048; −0,029]… +0,001 [−0,004; +0,006]". Đây là kết quả kiểm định dữ liệu: chuyển sang 2.9.1. Ở 2.2.1 chỉ giữ một câu trỏ tới 2.9.1. Mục 2.9.6 đã có câu tóm tắt nên không cần sửa.
- [ ] **A6. Phần thiết kế chứa số đo.** Hình 3.13 (`diag_c3.py`, hàm `h3_13`) có ô "Độ trễ CPU: trung vị 1,6 s; p95 3,1 s". Số đo chỉ đặt ở 3.4.5. Nếu làm B4 (bỏ hình này) thì lỗi này cũng hết.
- [ ] **A7. Phần thiết kế dẫn ảnh chụp.** Cuối 3.3.9 có câu "Tài liệu OpenAPI được sinh tự động tại /docs ({f:s02})". Bỏ "({f:s02})". Ảnh vẫn được dẫn ở Phụ lục H.

## B. Chương 3 lặp Chương 2

Sau khi xóa một hình hay một bảng, phải xóa luôn chỗ dẫn tới nó. Mỗi khóa dưới đây chỉ được dẫn một lần: `{f:h3_13}` ở 3.3.6, `{f:h3_14}` ở 3.3.7, `{t:online}` ở 3.5.5. Số hình và số bảng tự đánh lại khi dựng.

- [ ] **B1. 3.2.4 Phân tích động** (`content_c3.py`).
  - Lặp: lời dẫn của ba sơ đồ tuần tự kể lại cách lập kế hoạch vòng sinh (2.1.4, 2.5.4) và công thức EMA "M ← 0,1·S + 0,9·M" (2.7.2). Luật dừng phiên Socratic (4 lượt sai, tin nhắn thứ 12, next_step, hint, limit_reached) có ở 2.6.3 và lặp lại ở cả 3.2.4 lẫn 3.3.8.
  - Sửa: giữ ba sơ đồ. Lời dẫn chỉ nói ai gọi ai, dữ liệu nào được đọc ghi, giao dịch, mã 409 và trạng thái chờ. Thuật toán thì dẫn về 2.5.4 và `{e:ema1}`. Luật dừng phiên chỉ để ở 3.3.8.
- [ ] **B2. 3.3.4 Kho vector và Hình 3.11** (`diag_c3.py`, hàm `h3_11`).
  - Lặp: bge-small-en-v1.5, chuẩn hóa L2, tích vô hướng là cosine, 4.702 × 384, danh sách metadata (2.3.1, 2.3.4). Ô "Tra cứu khi truy xuất" trong Hình 3.11 kể lại bốn bước truy xuất của 2.4.
  - Sửa: giữ lý do không dùng CSDL vector, bố cục ba kho với các trường dữ liệu, bước kiểm tra mã đoạn khi khởi động và bảng chunks. Thông tin về mô hình mã hóa thì dẫn về 2.3.4. Bỏ ô "Tra cứu khi truy xuất" khỏi Hình 3.11.
- [ ] **B3. 3.3.5 Từ điển ánh xạ kỹ năng.**
  - Lặp: bản 1.1, 403 dòng, 199 tên kỹ năng ánh xạ sang 134 mã chuẩn, luật biểu thức chính quy, 546/4.105 cặp bị loại (2.3.2).
  - Sửa: giữ cấu trúc một dòng của từ điển (cách ánh xạ, độ tin cậy), nhãn khan:/junyi:, 144 nhãn trong kho, số kỹ năng còn bài, cách chọn 60 chủ đề, và cách dịch vụ và plugin dùng từ điển. Các con số của 2.3.2 thì dẫn về đó.
- [ ] **B4. 3.3.6 Quy trình RAG hai giai đoạn và Hình 3.13.**
  - Lặp: gần như chép 2.4 và Hình 2.6, gồm truy vấn mẫu, top-50, cross-encoder, công thức điểm và bảng ZPD theo Δ.
  - Sửa: bỏ khối `fig` của Hình 3.13. Viết lại thành một đoạn về thành phần truy xuất:
    - các lớp tham gia (AdaptiveOldRetriever, QueryRewriter, bộ mã hóa, cross-encoder) và dữ liệu chúng đọc;
    - đầu vào và đầu ra;
    - ai gọi bộ truy xuất và M được đặt thế nào (vòng sinh và /generate);
    - bộ đệm tập ứng viên và tâm kỹ năng (chuyển từ 3.5.3);
    - các điểm thành phần được ghi vào decision_log.

    Thuật toán dẫn về `{e:score}` và `{f:h2_6}`.
- [ ] **B5. 3.3.7 và Hình 3.14** (`diag_c3.py`, hàm `h3_14`).
  - Lặp:
    - đoạn đầu kể lại các bước lọc, tính p̂ và xếp theo fit (2.5.1–2.5.3);
    - danh sách trường lý do chép nguyên 2.5.3;
    - hàng nhãn dải ở cuối hình lặp Hình 2.7;
    - đoạn cuối "Prompt và bộ kiểm tra… giữ nguyên như mục 2.6" nhắc lại response_format.
  - Sửa: giữ ba ý:
    - bộ gợi ý lấy bài từ bảng nào (assignments, tasks, mastery_state, task_difficulty);
    - đối tượng lý do được lưu vào decision_log;
    - plugin hiển thị lý do khác nhau cho học sinh và cho giáo viên.

    Vẽ lại Hình 3.14: gộp ba ô Lọc, Xác suất, Xếp hạng thành một ô dẫn tới `{e:phat}` và `{e:fit}`, bỏ hàng nhãn dải. Đoạn cuối về prompt rút còn phần ghi nhật ký các lần sinh.
- [ ] **B6. 3.5.1** (`content_c3b.py`).
  - Lặp: bốn gạch đầu dòng liệt kê các tệp, trùng danh sách năm tệp ở 2.1.3. Việc kiểm tra mã băm khi khởi động được nhắc ở 2.1.2, 2.1.3, Hình 2.2, bảng yêu cầu phi chức năng, Hình 3.6 và 3.5.1.
  - Sửa: giữ các bước dựng và nạp tệp, phần kiểm tra mã băm (chi tiết chỉ ở đây; bảng yêu cầu chỉ nêu yêu cầu), và đoạn lịch sử demo 306 câu trả lời (chỉ có ở đây). Danh sách tệp thì dẫn về 2.1.3.
- [ ] **B7. 3.5.2.** Đoạn cuối nêu thứ tự lấy mức thành thạo (EMA, rồi mức khởi đầu từ Junyi, rồi 0,5), gần nguyên văn 2.2.3. Giữ phần băm HMAC hai lớp và cách lưu hồ sơ (JSON, số phiên bản, trường mastery_source). Thứ tự lấy mức thành thạo thì dẫn về 2.2.3.
- [ ] **B8. 3.5.3 và 3.5.4.**
  - Lặp: kết quả TC30 (180 truy vấn) và TC46 lặp lại ở 3.6.2. Lý do dịch vụ không dùng Hybrid LTR lặp đoạn 2 của 2.5.3.
  - Sửa: 3.5.3 giữ cách nạp mô hình và bộ đệm. 3.5.4 vẫn phải nhắc Hybrid Ranking, vì khung E4 yêu cầu, nhưng chỉ một câu: "không đưa vào dịch vụ, lý do ở mục 2.5.3". Kết quả TC30, TC46 chỉ để ở 3.6.2.
- [ ] **B9. 3.5.5, Bảng "Luồng suy luận trực tuyến theo endpoint" và Hình 3.17** (`diag_c3.py`, hàm `h3_17`).
  - Lặp:
    - nhiệt độ 0, tắt suy luận, lược đồ JSON và ngưỡng ngân sách đã có ở đầu 2.6;
    - bảng `{t:online}` trùng cột phải của Hình 3.17;
    - cột trái "Ngoại tuyến (Chương 2)" của Hình 3.17 lặp Hình 2.2.
  - Sửa:
    - để cấu hình nhà cung cấp LLM ở đây và bỏ khỏi Chương 2 (xem C3);
    - bỏ bảng `{t:online}`, vì hình đã có đủ;
    - trong Hình 3.17, cột trái chỉ còn các tệp đầu ra, bỏ phần mô tả lại từng tầng.
- [ ] **B10. 3.6.2.**
  - Lặp: 0,038 / 0,058 / 0,055 và 34 bài (2.9.4); NDCG@5 = 0,761 (2.9.2). Câu "Độ trễ của vòng học… đáp ứng yêu cầu ở {t:nfr}" lặp 3.4.5.
  - Sửa: giữ TC30, TC46, lớp demo M23 và các ca M08, M10, M11. Các số của Chương 2 thay bằng dẫn mục và `{t:c6b}`. Bỏ câu về độ trễ.
- [ ] **B11. 3.6.3.**
  - Lặp, đều đã có ở 2.9.5:
    - 81,2 %, 87,4 %, 0,880, 2,8 % và 0 bài lộ đáp án (chính là bảng `{t:h7v2}`);
    - câu "26 trên 36… C3 − C2 còn −0,019 [−0,051; +0,015]";
    - đoạn Socratic với 78 %, 48 %, 3.313 bài, 90 bài, 214 bước, 92,5 %, 22 %, 24 %.
  - Sửa: một câu dẫn về 2.9.5 và `{t:h7v2}`. Giữ các hệ quả ở mức hệ thống:
    - giáo viên bắt buộc phải duyệt bài;
    - lược đồ ép supporting_doc_ids chặn lỗi trích mã bài gốc (chỉ cần nói đây là nguyên nhân chính các lần C3 thất bại ở 2.9.5);
    - needs_review hoạt động trên Moodle (M09);
    - các quan sát M19, M20, độ trễ mỗi lượt và chi phí 0,92 USD.

Ước lượng B1–B11 bớt khoảng 3–4 trang trong 42 trang của Chương 3.

## C. Nội dung hệ thống nằm ở Chương 1–2

Trước đây đã thống nhất: phần phương pháp chỉ nói phương pháp; Moodle, plugin, REST và CSDL thuộc Chương 3.

- [ ] **C1. 2.7.4 Đồng bộ với Moodle** (`content_c2.py`).
  - Lặp: cả mục là phần tích hợp plugin, mà Chương 3 đã có ở UC11, bảng mô-đun ("Tác vụ đồng bộ"), yêu cầu "Tin cậy" và endpoint /sync.
  - Sửa: bỏ mục. Thêm một câu vào 2.7.1: câu trả lời từ đề kiểm tra của LMS cũng đi qua cùng bộ chấm và cùng bước cập nhật. Nếu chi tiết nào (mã "aitutor:<mã bài>", lô 100, 15 phút) chưa có ở Chương 3 thì chuyển sang 3.4.2.
- [ ] **C2. Đoạn 2 của 2.7.1 và câu "Cùng giao dịch đó" ở 2.7.2.** Khóa idempotency, ràng buộc duy nhất và giao dịch là cơ chế hệ thống, đã có ở 3.3.3 và bảng yêu cầu phi chức năng. Chương 2 chỉ giữ quy tắc: mỗi bài tính một lần cho một học sinh; nộp lặp lại không cập nhật lần hai.
- [ ] **C3. Đầu 2.6 và Hình 2.8** (`diag_c12.py`, hàm `h2_8`).
  - Lặp: "gọi qua OpenRouter", "response_format nghiêm ngặt", "ngưỡng ngân sách"; ô LLM trong Hình 2.8 ghi "qwen/qwen3-32b qua OpenRouter".
  - Sửa: Chương 2 chỉ giữ tên mô hình, nhiệt độ 0, giới hạn token và đầu ra theo lược đồ JSON. Nhà cung cấp và ngân sách chuyển sang 3.5.5. Trong hình chỉ ghi "LLM (qwen3-32b)".
- [ ] **C4. Kiểm tra mã băm ở Chương 2.** Câu "dịch vụ … kiểm tra mã băm" ở 2.1.2, câu "Tệp tham số ghi mã băm…; dịch vụ so mã băm khi khởi động…" ở 2.1.3, và ô "Kiểm tra băm" trong Hình 2.2 (hàm `h2_2`). Chuyển sang 3.5.1.
- [ ] **C5. Vòng học ở 2.1.4 và Hình 2.4** (hàm `h2_4`).
  - Lặp: "Moodle gửi các bài chưa làm của kho của lớp" và "(/tutor)"; câu "được plugin hiển thị thành câu giải thích" ở 2.5.3.
  - Sửa: viết theo pipeline, ví dụ "các bài chưa làm của kho của lớp được đưa vào tầng 4" và "lý do được hiển thị thành câu giải thích". Bỏ tên endpoint.
- [ ] **C6. Hình 2.1** (hàm `h2_1`) có khung "MOODLE (plugin local_aitutor)", "DỊCH VỤ … (FastAPI)" và nhãn "(/tutor)". **Nhóm cần quyết.** Hình này là kiến trúc tổng thể, sửa thì phải vẽ lại nhiều. Nếu giữ thì không sửa C5 phần hình, cho thống nhất.
- [ ] **C7. 1.4.6** (`content_c1.py`), đoạn 2.
  - Lặp: đoạn này mô tả cách hệ thống của đề tài dùng các công nghệ: ràng buộc duy nhất để tính mỗi lần nộp một lần, băm hai lớp, OpenRouter. Điều đó đã có ở Chương 3.
  - Sửa: Chương 1 chỉ giới thiệu công nghệ (REST/JSON, token Bearer, FastAPI, PostgreSQL, Docker Compose, HMAC). Cách hệ thống dùng chúng để ở Chương 3. Sửa tham chiếu theo A3.

## D. Lỗi nhỏ

- [ ] **D1. Cách viết số trong sơ đồ.** Hình 3.11 và Hình 3.13 viết "4 702", "14 931", "3 956", "2 349", "1 892", "4 105" (dấu cách), trong khi văn bản và Hình 2.1 viết "4.702", "14.931". Thống nhất dùng dấu chấm.
- [ ] **D2. Tên quyết định nhóm.** Hình 2.3 (hàm `h2_3`) ghi "no_source / no_curve", còn bảng bốn quyết định ở 2.5.4 không có no_curve (gộp vào no_source, "hoặc chưa đo đường cong"). Sửa hình cho khớp bảng.
- [ ] **D3. Công thức trong sơ đồ tuần tự.** Hình 3.4 (hàm `h3_4`) ghi "EMA: M ← 0,1·S + 0,9·M". Có thể đổi thành "cập nhật EMA" cho đỡ lặp công thức. Không bắt buộc.
- [ ] **D4. Thuật ngữ.** 2.3.1 viết "tập test của MATH". Quy ước là "phần test", nhưng ở đây là tên phần chia của bộ MATH; có thể viết "phần test của bộ MATH".

## Đã cân nhắc, giữ nguyên

- **Tên mục Chương 3:** giữ theo khung E4 (xem phần đầu).
- **Mở đầu trùng một phần Chương 1:** mẫu đồ án yêu cầu.
- **Bảng thuật ngữ 3.1.4:** giải thích ngắn p̂, d* và ZPD là đúng việc của bảng thuật ngữ.
- **3.1.5, 3.2.1, 3.4.3:** cùng một luồng nhưng nhìn từ ba góc (nghiệp vụ, kịch bản, giao diện), và khung yêu cầu đủ cả ba. Ba sơ đồ tuần tự và hai máy trạng thái là thiết kế riêng của Chương 3.
- **Các chỗ Chương 1 ghi "(mục 2.x)":** những chỗ này chỉ nói chi tiết nằm ở đâu, không nêu kết quả, nên giữ. Ngoại lệ là A2, A3 và A4.
- **Các phần kết luận nhắc lại kết quả** (2.9.6, 2.10, 3.6.5, 3.7, Kết luận) là đúng chức năng. Số trong các phần này đều có trong thân bài, và các số đã đối chiếu đều khớp, ví dụ AUC của GT1a–c.
- **Giá trị tham số trong phần phương pháp** (α, β, dải ZPD, hệ số p̂, đường cong bộ sinh) là cấu hình, không phải kết quả.
- **Ví dụ chạy thử 5/5 ở 2.6.3:** đã cân nhắc và giữ.
- **Không có lỗi** về tên tệp trong văn bản, đoạn giới thiệu đầu chương hay câu biện minh "duy nhất… vì vậy".

## Sau khi sửa

1. Dựng lại theo `docs/bao_cao/nguon/README.md`. Kết quả dựng phải in `problems none`, nghĩa là không còn tham chiếu `{f:}`, `{t:}`, `{e:}` nào trỏ vào hình hay bảng đã xóa.
2. Cập nhật mục lục và số trang bằng Word (F9 hoặc `word_fields.ps1`).
3. Khi sửa một con số, tìm và sửa mọi chỗ khác lặp lại nó: Mở đầu, tóm tắt cuối chương, Kết luận, bảng và phụ lục.
