# Ảnh P3-06 cho mục 3.4

Chụp lại ngày 03/12/2026 trên Moodle 5.3.1+ (moodle-docker, PostgreSQL), plugin `local_aitutor` bản sửa giao diện ngày 03/12, dịch vụ chạy **mô hình v2** (`/health` trả `{"status":"ok","models":"v2"}`). Thay cho bộ ảnh ngày 29/11 (dịch vụ v1, giao diện cũ). Chụp bằng Edge headless qua Chrome DevTools Protocol, cửa sổ rộng 1366 px. Bảng hiệu năng và thông tin debug của Moodle dev được ẩn khi chụp. Giờ trên trang là UTC (múi giờ của container).

Các bài trong ảnh do `qwen3:8b` sinh trên Kaggle T4 trong các lần chạy ngày 28/11–03/12. Lúc chụp không có đường hầm tới LLM, nên ảnh 02 chỉ cho thấy form sinh bài, không có lượt sinh mới. Bài trong ảnh 03–08 là bài "water tank" (Unit-Rate, mức 2). Đáp án của LLM là 95; đã kiểm tra tay: 5 × 10 + 3 × 15 = 95. Lý do giao bài và mức mastery trong ảnh 06–10 do dịch vụ v2 tính.

| Ảnh | Bước trong luồng | Chú thích đề xuất |
| --- | --- | --- |
| `01-settings.jpg` | Cài đặt | Trang cài đặt plugin: URL dịch vụ, token và chuỗi băm id (được che), thời gian chờ, danh sách kỹ năng gợi ý |
| `02-teacher-generate-and-list.jpg` | 1–2 | Giáo viên chọn kỹ năng, mức khó, chế độ, số bài; bên dưới là danh sách bài của khóa và trạng thái. Không có ô Grade vì dịch vụ v2 không dùng khối lớp |
| `03-teacher-edit.jpg` | 3 | Giáo viên sửa bài Draft: thêm gợi ý. Ô đáp án mới để trống thì dịch vụ giữ đáp án cũ; Moodle không bao giờ nhận đáp án |
| `04-teacher-after-edit-draft.jpg` | 3 | Sau khi sửa, bài vẫn ở Draft trong mục "To review" và phải duyệt lại |
| `05-teacher-approved.jpg` | 3 | Duyệt xong: thông báo "Task approved", bài chuyển sang Approved |
| `06-learner-practice-list.jpg` | 4 | Học sinh (Giang Mô phỏng) chưa làm bài nào: mục "Recommended for you" xếp bài theo tầng 4 của v2, mỗi bài có nhãn vùng ZPD, xác suất làm đúng p̂ và mastery |
| `07-learner-task.jpg` | 5 | Đề bài, gợi ý ẩn, lý do giao bài và nguồn trích dẫn |
| `08-learner-result.jpg` | 5 | Dịch vụ chấm: đúng; mastery Unit-Rate 0,50 → 0,55 (EMA α = 0,1); bài kế tiếp do dịch vụ chọn, kèm p̂ mới khoảng 44% |
| `09-learner-profile.jpg` | 6 | Hồ sơ năng lực của học sinh: mastery theo kỹ năng, bài gợi ý tiếp, lịch sử trả lời |
| `10-teacher-profiles.jpg` | 6 | Tổng quan lớp: mastery của 10 học sinh mô phỏng theo kỹ năng của khóa; giá trị nhạt là mức trung bình của kỹ năng khi học sinh chưa làm |
| `11-learner-no-permission.jpg` | Phân quyền | Học sinh mở trang giáo viên thì bị chặn (`local/aitutor:manage`) |

Ảnh 06 cho thấy một hạn chế đã ghi ở `reports/RESULTS.md` (dòng P3-06 ngày 03/12): với học sinh chưa làm bài nào, p̂ của bài Unit-Rate độ khó 0,30 chỉ khoảng 28% (nhãn "Hard for now"), vì lúc chưa có lượt nào độ bất định của mastery lớn và hệ số hiệu chỉnh của nó âm. Sau một bài đúng, p̂ lên khoảng 44% (nhãn "A stretch", ảnh 08–09).
