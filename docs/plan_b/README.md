# Phương án B • Trợ giảng trên bài có sẵn

Bản triển khai thử ngày 16/12/2026. Mục tiêu là giúp học viên chọn một bài vừa sức, tự làm và xin gợi ý đúng lúc. Giáo viên kiểm soát chủ đề của lớp. [Sơ đồ phiên học](luong_hoc.svg) và [sơ đồ dữ liệu](du_lieu.svg) mô tả đường đi của một lượt học.

## Khởi động

1. Dùng môi trường Python của dự án và dịch vụ v2 như trong [README](../../README.md). Nếu thiếu bộ chỉ mục, chạy `python -m lmsrag.service.models_v2 build` sau khi dựng corpus và dữ liệu Junyi. Cần tệp cấu hình và vector BGE cùng phiên bản. Khởi động lại dịch vụ sau khi đổi các cờ.
2. Khi cần giới hạn việc mở chủ đề vào bộ thử, đặt `PLAN_B_PILOT_ONLY=1` cho tiến trình API. Lệnh `python -m lmsrag.corpus.plan_b_pool` tạo lại danh sách và giữ ghi chú đã điền. Các dòng candidate dùng cho thử nội bộ, approved đã được người duyệt xác nhận, exclude bị loại. Cờ không thu hồi bài đã giao trước đó. Nên thử ở lớp mới. Đóng rồi mở lại chủ đề sau thay đổi danh sách.
3. Sao lưu dữ liệu trước khi nâng cấp. Dịch vụ tạo bảng recommendation_impressions và bổ sung ba cột nhận NULL trên submissions. Tài khoản khởi động cần quyền tạo và sửa bảng. Moodle dùng bản plugin 2026121600. Chạy nâng cấp Moodle trong môi trường thử và kiểm tra quyền local/aitutor:manage, local/aitutor:practice.
4. Mặc định ẩn phần tạo và duyệt bài. Cài đặt **Cho phép sinh bài AI** mở lại giao diện cũ nếu cần giữ sản phẩm cho giáo viên. API /rounds vẫn còn để tương thích. Việc đóng một chủ đề chỉ đóng các bài ngân hàng của chủ đề trong lớp đó. Bài AI đã duyệt trước đó được giữ.
5. Trong chế độ thử chuẩn, giữ `PLAN_B_EXPLORE` tắt. Nếu bật bằng giá trị 1, các bài có xác suất cách mục tiêu không quá 0,05 được xáo ổn định theo mã giả danh và ngày UTC. Ba lượt đầu ưu tiên phía dễ hơn trong nhóm này. Nhật ký quyết định có hạt giống. Không trộn các lượt thử này với kết quả cấu hình gốc.

## Luồng và ranh giới tin cậy

| Hoạt động | Hành vi |
|---|---|
| GET /topics | Liệt kê kỹ năng có bài đủ điều kiện trong v2, tách biệt danh mục nguồn sinh bài /skills. |
| POST /topics/open và /topics/close | Nhận teacher_id, course_id, skill_tag đã qua kiểm tra quyền của Moodle. Trả tasks và closed_ids để đồng bộ bản sao. Mở lại dùng cùng mã, giữ lịch sử. |
| POST /tasks/rank | Moodle gửi cả course_id để lọc chéo khóa, mã học viên và danh sách. Màn luyện tập gửi thêm view_id cho danh sách đề xuất. Tối đa 2.000 mã mỗi yêu cầu theo giới hạn hiện có. |
| POST /recommendations/select | Chỉ chấp nhận lựa chọn đầu tiên từ danh sách đã trả cho chính học viên và lớp đó. Mã lượt xem được băm. Đây là log danh sách đề xuất và lượt mở qua liên kết, chưa xác nhận học viên thực sự đọc thẻ. |
| POST /tutor | Bài ngân hàng vẫn ở chế độ practice. Học viên mở mục Xin trợ giúp. Kiểm tra trạng thái giao bài và tình trạng nộp, tra lời giải, lấy bước riêng và truy xuất ví dụ khác. Không cập nhật EMA từ tin nhắn. |
| POST /submit và /sync | Lưu assisted, help_turns và hint_level_max cùng kết quả. Bản ghi trước nâng cấp để trống. Một bài nộp lặp cùng khóa chỉ cập nhật một lần. |
| Hết bài mới | Cho xem lại bài sai cũ nhất có kết quả trong lớp. Không tạo lượt chấm mới từ đường dẫn ôn tập. |

API được thiết kế cho Moodle gọi bằng token dịch vụ. Moodle chịu trách nhiệm xác thực, ghi danh và quyền theo lớp. Không đưa token cho trình duyệt. Chưa có giao dịch phân tán giữa Moodle và API. Nếu mất kết nối giữa hai bước lưu, thử lại thao tác mở hoặc đóng để đồng bộ. Khi đóng chủ đề, lịch sử được giữ.

## Đánh giá S0–S3

Chạy từ thư mục gốc với đường dẫn đầu ra riêng. Không dùng lại thư mục đã có kết quả. Lần chuẩn bị chỉ dùng mô hình truy xuất. Lệnh có --generate mới sử dụng dịch vụ LLM đã cấu hình, có thể phát sinh chi phí. Chỉ dùng dữ liệu kịch bản tổng hợp. Lưu tên mô hình, phiên bản, tham số lấy mẫu và mã nguồn tại thời điểm chạy.

```powershell
python -m lmsrag.llm_eval.plan_b_run --out output/plan_b/pilot
python -m lmsrag.llm_eval.plan_b_run --out output/plan_b/pilot --generate
python -m lmsrag.llm_eval.plan_b_score output/plan_b/pilot
```

Vòng 2 (16/12/2026): 44 tình huống, gồm 24 tình huống cũ (mã P) và 20 tình huống khó hơn (mã H: nhiều bước, lỗi kép, lỗi khái niệm nền, 11 câu học viên đã làm đúng). `--cases H` chỉ chạy nhóm mới. Mỗi điều kiện được sinh lại tối đa 2 lần khi bộ kiểm tra hậu kỳ thấy vi phạm; `private_key.csv` ghi `attempts`, `style_issues`, `model_step_correct` và `student_state` (nhãn của người soạn, người chấm không thấy).

Chấm bằng LLM để đối chiếu, không thay hai người chấm:

```powershell
python -m lmsrag.llm_eval.plan_b_judge output/plan_b/pilot --model openai/gpt-4.1-mini    # tạo rater_llm.csv
python -m lmsrag.llm_eval.plan_b_agree output/plan_b/pilot --pair rater_llm.csv rater_human.csv
python -m lmsrag.llm_eval.plan_b_agree output/plan_b/pilot --effects rater_llm.csv
```

`rater_human.csv` có cùng cột với rater_a.csv; chỉ cần chấm một phần (ví dụ 20 dòng), các dòng để trống bị bỏ qua khi tính κ. `--effects` tính trung bình theo điều kiện và chênh lệch S3−S2, S2−S1, S1−S0, S3−S1 có khoảng bootstrap theo bài, tách riêng câu học viên đúng và sai.

Tệp private.jsonl và private_key.csv chứa dữ liệu riêng cho điều phối viên. Chỉ giao hai tệp rater cho hai người chấm sau khi chốt tiêu chí. Xem [phiếu chấm và cách phân xử](rubric_socratic_v2.md). Tập 24 tình huống được viết để thử quy trình. Đây là câu đầu tiên học viên gửi cho trợ giảng, có thể mô tả một phép biến đổi đã làm trước khi mở chat.

## Kịch bản nghiệm thu trên một khóa thử

1. Mở Chia phân số (Division-Fractions) hai lần và xác nhận 32 mã duy nhất trong bộ thử hiện nay. Thử khóa thứ hai. Đóng khóa đầu, kiểm tra không thể luyện hoặc gửi trợ giúp cho bài đã đóng rồi mở lại.
2. Hai học viên có lịch sử khác nhau mở trang Luyện tập. Kiểm tra xác suất làm đúng và lý do, kể cả khi hai danh sách trùng nhau. Chọn một thẻ, đối chiếu danh sách và vị trí trong log.
3. Với cùng đề, thử “Em đảo số bị chia” và “Em nhân thẳng hai phân số”. Kiểm tra mã lỗi dự kiến, mã ví dụ đã loại cùng họ và câu hỏi dẫn dắt. Tin nhắn mơ hồ có mã unknown. Khi câu trả lời được xác nhận đúng bước thì phiên chuyển bước.
4. Tắt kết nối tới mô hình hội thoại trong môi trường thử. Đảm bảo vẫn có câu hỏi phương pháp, gợi ý không lộ lời giải và ô nộp bài vẫn dùng được.
5. Nộp hai lần cùng khóa. Đối chiếu chỉ một cập nhật, cờ trợ giúp và số lượt trong hồ sơ. Học viên khác nộp không hỏi, kiểm tra không bị gán cờ trợ giúp của người trước.
6. Kiểm tra danh sách kế tiếp loại bài vừa nộp. Khi hết bài, liên kết ôn lại chỉ mở kết quả cũ.

## Dữ liệu và bảo quản

Tin nhắn hiện tồn tại ở Moodle và tutor_turns để tiếp tục hội thoại. Không chép tin nhắn vào decision_log hay bảng đề xuất. Đề nghị giữ log định danh giả và hội thoại thử tối đa 30 ngày sau khi kết thúc đợt chấm, chỉ người được phân công được xem, sau đó xóa theo quy trình được nhóm phê duyệt. Đây là thời hạn đề xuất, chưa có tác vụ tự động xóa. Không đưa thông tin nhận diện người học thật vào tập đánh giá.


## Bằng chứng kiểm thử

- [Đối chiếu 48 danh sách truy xuất của S2 và S3](truy_xuat_thu.csv). Mã nguồn cung cấp để truy vết, chưa được gán nhãn đúng bước.
- Chạy \`python -m pytest lmsrag/tests/test_plan_b.py -q\`. Đặt biến môi trường \`PLAN_B_REAL_TEST=1\` để chạy cả tình huống có mô hình truy xuất thật và ngắt dịch vụ hội thoại giả lập. Biến \`HF_HUB_OFFLINE=1\` chỉ phù hợp khi máy đã có BGE và bộ xếp hạng chéo trong bộ nhớ đệm.
- Xem [báo cáo triển khai](../../reports/PHAN_BIEN_PHUONG_AN_B.md). Bản thử không sửa lịch sử Git và chưa có xác nhận của giảng viên.
