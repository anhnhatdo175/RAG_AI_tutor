# Phản biện và kết quả triển khai thử phương án B

Ngày đối chiếu 16/12/2026. Đề tài nghiên cứu xây dựng trợ giảng AI cho LMS dựa trên công nghệ RAG thích ứng và hệ gợi ý cá nhân hóa.

## 1. Quyết định đề nghị

**Chọn B để thử nghiệm, giữ đường quay về C.** Học viên mở bài đã có đáp án, tự làm hoặc yêu cầu câu hỏi dẫn dắt. Giáo viên quản lý chủ đề. Luồng sinh đề cũ vẫn dùng được qua cấu hình. Cách tổ chức này giúp so sánh các cách trợ giúp trên đúng một bài và đúng một lỗi, tách ảnh hưởng của chất lượng đề sinh khỏi chất lượng hội thoại.

Chưa tìm thấy bản đề cương có xác nhận trong dự án. Tên đề tài phù hợp với B nhưng không đủ để xác nhận nhóm được bỏ đầu ra đã đăng ký. Nếu sinh bài là yêu cầu bắt buộc, chọn C ở mức tối thiểu và trình bày kết quả H7 riêng. Không ghi thay xác nhận của giảng viên.

**Hai câu hỏi cần bảo vệ.** Khi cùng có lời giải chuẩn, truy xuất thích ứng có giúp hướng dẫn đúng bước hơn truy xuất theo nội dung không? Trên kho được phép làm, hồ sơ cập nhật sau mỗi lần nộp có giúp danh sách đề xuất có độ khó phù hợp hơn không?

## 2. Những điểm chưa thuyết phục trong hướng dẫn

**Khác kết quả chưa đủ chứng minh thích ứng.** Hai người có thể cần cùng một ví dụ dù năng lực khác nhau. Buộc Top 3 phải đổi tạo động cơ làm giảm chất lượng. Nên kiểm tra dữ liệu đầu vào, thứ hạng và độ phù hợp do người chấm đánh giá, kể cả trường hợp danh sách giữ nguyên.

**Tra cứu theo mã là đối chứng quan trọng.** Hệ thống có sẵn đáp án, lời giải và gợi ý cho một phần kho. S1 phải đủ mạnh. Nếu cấp riêng gợi ý của chính bài cho S3, chênh lệch không còn đo riêng tác động của truy xuất. Thiết kế thử tách gợi ý nội bộ khỏi so sánh S2–S3. Hệ thống triển khai có dùng bước riêng nên cần thêm một phép kiểm tra toàn luồng trước khi suy rộng.

**Một câu trả lời sai có thể có nhiều nguyên nhân.** Phiên bản thử nhận dạng một số cụm từ trong chín nhóm dấu hiệu, còn lại đặt trạng thái unknown. Chỉ xem đây là tín hiệu cho truy vấn. Lượt được LLM nhận định là đúng làm tăng chỉ số bước. Chỉ số này có thể lệch khi học viên nhảy bước, dùng cách giải khác hoặc LLM nhận định sai.

**Không phát trực tiếp toàn bộ gợi ý gốc.** Đoạn Khan có thể chứa phép tính và kết quả. Lời giải, bước tham khảo và ví dụ được dùng nội bộ. Khi mô hình không sẵn sàng hoặc phản hồi bị từ chối, hệ thống dùng câu hỏi phương pháp theo kỹ năng. Cần người chấm kiểm tra lộ đáp án, đặc biệt với biểu thức tương đương và đáp án trùng dữ kiện.

**Đúng sau trợ giúp khác với tự giải được.** Tầng 6 giữ quy tắc EMA, ghi riêng trạng thái có trợ giúp. Trợ giúp trong bản thử nghĩa là đã có phản hồi hint hoặc next_step trước thời điểm nộp, tính trên các phiên cùng học viên và bài. Đây chưa phải thước đo lượng kiến thức học viên tự nắm. Không trừ năng lực theo số lần hỏi.

**Hết bài chưa đồng nghĩa được nộp lại.** Bản cũ chống ghi hai điểm vào cùng một nhiệm vụ. Ôn lại mở bài sai đã có kết quả. Nếu muốn chấm lần hai, phải thiết kế mã lượt học mới và kiểm tra riêng tác động lên năng lực.

## 3. Những thay đổi đã thực hiện

**M0 và M1.** Đã lập danh sách thử 104 bài có đáp án số và bước gợi ý, gồm 48 bài thứ tự phép tính, 32 bài chia phân số và 24 bài phân số tương đương. Các dòng candidate chưa được phê duyệt thủ công trên giao diện. Giáo viên mở hoặc đóng bài ngân hàng theo lớp. Hai khóa có mã bài giao riêng. Mở lặp sử dụng lại bài cũ.

**M2.** Bài ngân hàng giữ chế độ tự luyện. Khi học viên mở trợ giúp, dịch vụ dùng mức thành thạo theo kỹ năng, lấy lời giải riêng và bước đang xét. Truy xuất loại bài hiện tại cùng các biến thể chung họ Khan. Hệ thống ghi mã nguồn, điểm, thứ hạng và độ trễ. Phiên có thể dùng lại ví dụ khi trạng thái giữ nguyên. Quy tắc phát hiện lỗi là bản đầu, chưa có nhãn bước do người chấm xác nhận hoặc bộ trọng số học từ nhãn đó.

**M3 và M5.** Cơ sở dữ liệu dịch vụ và Moodle bổ sung cờ trợ giúp, số lượt, mức gợi ý cao nhất. Dữ liệu cũ để trống. Danh sách đề xuất đã trả và lượt chọn đầu tiên qua thẻ được nối bằng mã lượt xem. Chưa đo việc học viên có nhìn vào thẻ hay không. Việc thay đổi thứ tự trong nhóm gần mục tiêu là tùy chọn tắt mặc định. Bản thử không thay bộ gợi ý đang chạy bằng Hybrid LTR.

**M4 và M6.** Đã soạn 24 tình huống trên 12 đề, chương trình tạo ngữ cảnh, sinh phản hồi, xáo phiếu, đối chiếu chấm đôi và phân tích ghép cặp theo bài. Có sơ đồ riêng cùng kịch bản nghiệm thu. Các báo cáo Chương 3 và ảnh cũ không bị ghi đè. Chỉ thay ảnh sau khi kiểm tra thực tế trên đúng phiên bản Moodle.

## 4. Kế hoạch kiểm chứng và giới hạn kết luận

**S0** dùng đề và lời học viên, không có khóa đáp án. **S1** bổ sung lời giải và khóa tra theo mã. **S2** bổ sung ví dụ ngoài bài bằng BGE và bộ xếp hạng chéo. **S3** dùng cùng kho ví dụ và giới hạn ba đoạn, bổ sung năng lực, dấu hiệu lỗi và bước vào truy vấn thích ứng. Các điều kiện dùng cùng khuôn lời nhắc. Mức trần số đoạn giống nhau chưa bảo đảm bằng nhau về số token.

Ưu tiên chấm đúng bước, sau đó đúng toán, hữu ích, lộ đáp án và vượt bước. Hai người chấm độc lập sau đợt hiệu chỉnh rubric. Phân xử có lý do. Báo khoảng tin cậy lấy mẫu theo 12 bài, không coi 96 phản hồi là 96 bài độc lập. Không dùng đợt thăm dò để công bố kết quả xác nhận.

**Bằng chứng được giữ.** H1–H2 dùng 180 truy vấn tìm bài giải mẫu. H3 đánh giá dự đoán theo log cũ. H4–H5 đánh giá Hybrid LTR trên Junyi, với chênh lệch NDCG@5 so với ALS là +0,09588 và +0,05361. H6 mô phỏng chính sách khác. Các kết quả này chưa xác nhận hiệu quả của hội thoại hay mức tiến bộ của người học trên Moodle.

**Phụ lục về luồng sinh đề.** H7 đo tỷ lệ đúng của cấu hình đầy đủ C3 ở mức 72,93% so với 89,73% của C1. Đợt thăm dò H7 v2 ghi nhận 81,17% và 96,17%. C6 và C6b giữ làm tư liệu mô phỏng luồng lớp có bài AI. Không dùng số liệu sinh đề để kết luận về hướng dẫn Socratic.

**Tiêu chí quyết định.** Trước khi chạy xác nhận, nhóm cần định trước mức cải thiện có ý nghĩa sư phạm và giới hạn chấp nhận được cho sai toán, lộ đáp án và thời gian phản hồi. Nếu thiếu bằng chứng về lợi ích của S3, giữ phương án tra theo mã cho tình huống rõ ràng và thử lại trên lỗi cần ví dụ bổ sung. Chưa có cơ sở tuyên bố hệ thống cải thiện khả năng tự giải khi thiếu bài kiểm tra độc lập.

Nguồn kiểm tra gồm reports/tables/b4_h4h5_bootstrap_junyi2015.csv, reports/tables/d_llm_h7.csv, reports/tables/llm_v2/d_llm_h7.csv, prereg/hypotheses.md, lmsrag/service/engine.py, lmsrag/retrieval/step_aware.py và lmsrag/data/plan_b. Xem thêm docs/plan_b/README.md cùng docs/plan_b/rubric_socratic_v2.md.


## 5. Kết quả kiểm tra ngày 16/12/2026

**Dữ liệu.** Đã tính lại đáp án theo cấu trúc của ba nhóm bài. Cả 104 kết quả khớp với đáp án số đã lưu. Kiểm tra này chưa xác nhận chất lượng hiển thị công thức hay từng gợi ý trên Moodle. Mã kiểm tra của 142 tệp trong reports/tables và reports/RESULTS.md vẫn khớp bản chụp trước thay đổi.

**Truy xuất thật.** Đã dựng chỉ mục BGE và chạy xếp hạng chéo cho 24 tình huống. Tổng cộng có 96 đầu vào cho bốn điều kiện, mỗi điều kiện 24. S2 và S3 đều nhận lời giải riêng cùng ba ví dụ. Đã kiểm tra bộ ví dụ ngoài bài không chứa tài liệu thuộc cùng họ Khan với đề đang xét.

**Thứ hạng có thay đổi.** S3 khác S2 ở vị trí đầu trong 19/24 tình huống. Khi giữ đề và mức thành thạo, thay lời học viên làm danh sách ba ví dụ S3 thay đổi ở 7/12 cặp. Đây là dấu hiệu cơ chế phản ứng với ngữ cảnh, chưa cho biết hướng dẫn có đúng bước hơn hay không.

**Hạn chế về độ đa dạng.** Ở 5/24 tình huống S3, cả ba ví dụ thuộc cùng một dạng Khan, so với 2/24 ở S2. Ví dụ khác đề gốc vẫn có thể lặp cách giải của nhau. Nên thử một biến thể giới hạn một ví dụ mỗi dạng trên tập phát triển riêng. Giữ nguyên lần chạy này để đối chiếu.

**Kiểm thử kỹ thuật.** Chín kiểm thử riêng của phương án B đều đạt, trong đó có ca sử dụng dữ liệu thật, BGE và mô hình xếp hạng chéo thật với dịch vụ hội thoại giả lập mất kết nối. Kiểm tra cú pháp đạt trên 23 tệp PHP. Đã kiểm tra cấu trúc XML và gói plugin. Chưa nâng cấp hoặc thử giao diện trên Moodle thật.

**Phần chưa có bằng chứng.** Chưa chạy 96 phản hồi hội thoại bằng mô hình Qwen, chưa có phiếu chấm đôi, chưa thử với học viên thật. Không dùng các con số về thay đổi thứ hạng để kết luận S3 hiệu quả hơn. Bảng mã ví dụ ở docs/plan_b/truy_xuat_thu.csv cho phép kiểm tra từng ca.
