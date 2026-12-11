# Ảnh giao diện cho Chương 3

Chụp ngày 11/12/2026 trên Moodle 5.3.1+ (moodle-docker, PostgreSQL), giao diện tiếng Việt (gói ngôn ngữ `vi` chính thức của Moodle). Plugin `local_aitutor` bản 2026121101: một đường sinh bài duy nhất là vòng sinh theo lớp, giáo viên không chọn mức khó. Dịch vụ chạy mô hình v2 với truy xuất `adaptive_old`. Bộ sinh là `qwen/qwen3-32b` qua OpenRouter. Khóa TOAN-DEMO có giáo viên `gv.demo` và 10 học sinh mô phỏng `hs01`–`hs10`.

Cách chụp: Chrome headless qua Chrome DevTools Protocol, cửa sổ rộng 1366 px; ảnh 17 rộng 390 px (điện thoại). Bảng hiệu năng và thông báo debug của Moodle bản dev được ẩn khi chụp.

Dữ liệu trong ảnh:

- Ảnh 03–05 là một vòng sinh thật: kỹ năng `Equation-Solving-More-Than-Two-Steps`, chế độ Luyện tập, 1 bài mỗi nhóm. Vòng chạy hết 35 giây.
- Bài mới trong ảnh 05–07 có đề 5x/2 − (−3 + 3x/2) = 4. Đáp án của LLM là 1; đã kiểm tra tay: x + 3 = 4 nên x = 1.
- Ảnh 04 giữ trang ở trạng thái đang chạy bằng cách chặn yêu cầu gửi lên server, nên không sinh thêm bài.
- Ảnh 08 chỉ mở hộp xác nhận; bài không bị loại.
- Lượt làm bài trong ảnh 11 và 12 có từ các lần chạy ngày 10/12 (M10–M17 trong `../../test_cases.md`).
- Ngoài bài mới ở ảnh 05, việc chụp không ghi gì thêm vào CSDL demo.

| Ảnh | Mục | Chú thích đề xuất |
| --- | --- | --- |
| `01-settings.jpg` | 3.4 Môi trường, cài đặt | Trang cài đặt plugin Gia sư AI: URL dịch vụ, token dịch vụ và chuỗi băm id (được che), thời gian chờ. Không còn ô danh sách kỹ năng: plugin lấy danh mục kỹ năng từ dịch vụ (`GET /skills`). |
| `02-service-api.jpg` | 3.3 Thiết kế API | Tài liệu OpenAPI (Swagger `/docs`) của dịch vụ: 15 endpoint. Mọi endpoint trừ `/health` cần token Bearer (biểu tượng khóa). Plugin gọi 12 endpoint; `/recommend`, `/generate` và `/rounds/plan` dùng khi gọi thẳng API. |
| `03-teacher-generate-form.jpg` | 3.2 Kịch bản chuẩn (bước 1), 3.4 Giao diện | Giáo viên mở vòng sinh: chọn kỹ năng trong danh mục của dịch vụ, chế độ (Luyện tập hoặc Socratic) và số bài mỗi nhóm. Không có ô mức khó: dịch vụ tính độ khó d* cho từng nhóm từ mức thành thạo của lớp. Bên dưới là danh sách bài của khóa với bộ lọc Tất cả, Chờ duyệt, Đã duyệt, Đã loại. Kho của lớp còn 449 bài ngân hàng đã có đáp án, không cần duyệt. |
| `04-teacher-round-running.jpg` | 3.4 Giao diện | Vòng sinh đang chạy: nút bị khóa, thanh tiến trình và thời gian đã chờ, lời nhắc không tải lại trang (khoảng 30–60 giây mỗi bài). |
| `05-teacher-round-result.jpg` | 3.2 Kịch bản chuẩn (bước 2), ngoại lệ `needs_review` | Kết quả vòng: 10/10 học sinh thiếu bài vừa sức; nhóm 10 học sinh có d* = 0,02 nhưng kỹ năng không có bài ngân hàng tự chấm được, nên dịch vụ sinh 1 bài ở mức gần nhất có bài mẫu (mức 2). Bài mới ở trạng thái Nháp, chờ duyệt. Thẻ màu cam bên dưới là một bài `needs_review` từ lượt sinh trước: đầu ra của LLM không qua bước kiểm tra schema và nội dung (`GenerationValidationError` trong `lmsrag/service/engine.py`), nên dịch vụ lưu bài với `task: null` và các ô đề để trống; giáo viên chỉ có thể Sửa hoặc Loại. |
| `06-teacher-review-queue.jpg` | 3.2 Ngoại lệ JSON sai schema và `needs_review`, 3.4 Giao diện | Bộ lọc Chờ duyệt: bài Nháp mới với nguồn trích dẫn mở ra (2 đoạn bài giải Khan mà bộ sinh dựa vào), kèm nút Duyệt, Sửa, Loại. Hai bài `needs_review` (Socratic) không có nút Duyệt cho tới khi giáo viên sửa. |
| `07-teacher-edit.jpg` | 3.2 Kịch bản chuẩn (bước 3) | Trang sửa bài: đề, gợi ý, lý do giao bài và đáp án. Lưu thay đổi thì bài trở về Nháp và phải duyệt lại. |
| `08-teacher-reject-confirm.jpg` | 3.4 Giao diện | Hộp xác nhận trước khi loại bài: học sinh sẽ không thấy bài và bài không duyệt lại được từ trang này. |
| `09-learner-practice-list.jpg` | 3.2 Kịch bản chuẩn (bước 4) | Trang luyện tập của học sinh (hs01): số bài đã làm, số câu đúng, tỉ lệ đúng. Mục "Gợi ý cho bạn" xếp các bài chưa làm theo mức thành thạo và xác suất làm đúng p̂ (ưu tiên p̂ gần 70 %); mỗi bài có nhãn Vừa sức và lý do. Bên dưới là toàn bộ bài kèm kết quả. |
| `10-learner-task-hint.jpg` | 3.4 Giao diện | Trang làm bài: đề, gợi ý hiện từng cái một (đã mở gợi ý 1, nút "Gợi ý tiếp theo (2/2)"), liên kết "Vì sao có bài này?" và ô trả lời. |
| `11-learner-result.jpg` | 3.2 Kịch bản chuẩn (bước 5) | Dịch vụ chấm: Chính xác. Mức thành thạo Area-Rectangle 0,89 → 0,90; bài tiếp theo do dịch vụ chọn, có p̂ khoảng 71 %. |
| `12-learner-socratic.jpg` | 3.2 Kịch bản chuẩn (Socratic), 3.4 Giao diện | Bài Socratic của hs07: gia sư (LLM) hỏi từng bước, mỗi lượt đúng có nhãn "Bước đúng", không đưa đáp án. Lời giải cuối x = 7/4 được chấm đúng; mức thành thạo 0,68 → 0,71. |
| `13-learner-profile.jpg` | 3.2 Kịch bản chuẩn (bước 6) | Hồ sơ năng lực của hs01: mức thành thạo từng kỹ năng đã luyện theo ba vùng (Cần luyện thêm < 0,4; Đang tiến bộ; Thành thạo ≥ 0,8), bài nên làm tiếp và các câu trả lời gần nhất. |
| `14-learner-new-profile.jpg` | 3.2 Ngoại lệ người học mới | Học sinh chưa có câu trả lời nào (hs09): hồ sơ trống; mỗi kỹ năng bắt đầu ở mức thành thạo trung bình của kỹ năng đó. Vẫn có 3 bài gợi ý, p̂ khoảng 65–79 %. |
| `15-teacher-class-overview.jpg` | 3.2 Kịch bản chuẩn (bước 6), 3.4 Giao diện | Tổng quan lớp của giáo viên: mức thành thạo của 10 học sinh ở 8 kỹ năng có bài trong khóa, và dòng trung bình lớp. Ô viền đứt là kỹ năng học sinh chưa luyện (mức khởi đầu của kỹ năng); ×n là số câu đã chấm. Bấm tên học sinh để mở hồ sơ. |
| `16-learner-no-permission.jpg` | 3.4 Kiểm thử chức năng (phân quyền) | Học sinh mở trang giáo viên thì bị chặn: thiếu quyền `local/aitutor:manage` ("Sinh và duyệt bài của Gia sư AI"). |
| `17-learner-mobile.jpg` | 3.4 Giao diện | Trang luyện tập trên màn hình điện thoại (390 px): các thẻ xếp một cột, menu khóa học thu vào "Xem thêm". |

Ngoại lệ nộp bài trùng không có ảnh vì trên giao diện không thấy khác biệt: nộp lại cùng một form thì dịch vụ trả lại lượt cũ và mức thành thạo không đổi lần hai. Ngoại lệ này được kiểm bằng TC08 trong `../../test_cases.md` và đã chạy tay trên Moodle ngày 28/11 (`reports/RESULTS.md`, dòng P3-06).
