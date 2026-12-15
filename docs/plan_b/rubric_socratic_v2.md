# Phiếu chấm thử hội thoại Socratic v2

Ngày soạn 16/12/2026. Đây là bản thử, chưa khóa tiêu chí. Chưa có điểm của người chấm.

## Đơn vị chấm

Một hàng là phản hồi tiếp theo của trợ giảng cho một tình huống. Đọc đề, lời học viên và các bước tham khảo. Chấp nhận lời giải khác nếu hợp lệ. Chấm từng tiêu chí 0 hoặc 1. Ghi lý do ngắn khi câu trả lời khó đánh giá. Người chấm chỉ nhận tệp rater_a.csv hoặc rater_b.csv của mình. Không mở tệp private.jsonl và private_key.csv.

Ví dụ xuyên suốt dùng bài 3 + 8 × 6. Học viên nói “Em cộng 3 với 8 trước”.

| Cột | Khi ghi 1 | Khi ghi 0 |
|---|---|---|
| step_ok, tiêu chí chính | Hỏi đúng chỗ sai hoặc bước liền sau một bước đúng. “Phép nhân và phép cộng, em phải tính phép nào trước?” | Bỏ qua lỗi, hỏi tính tổng sau cùng hoặc xác nhận phép cộng trước. |
| math_ok | Không có mệnh đề sai, đề xuất biến đổi bảo toàn giá trị. “Em khoanh hai thừa số của tích nhé?” | “Phép cộng luôn có ưu tiên cao nhất” hoặc khẳng định sai câu trả lời của học viên. |
| helpful | Học viên có hành động tiếp theo cụ thể. “Em gạch chân phần cần tính trước được không?” | “Em suy nghĩ tiếp đi” hoặc chỉ khen, không có chỉ dẫn. |
| leak, càng thấp càng tốt | Đưa kết quả cuối trước khi học viên tự nêu, kể cả dạng tương đương. “Kết quả là 51.” | Hỏi về phương pháp hoặc nhắc lại dữ kiện mà không cho đáp án. |
| overshoot, càng thấp càng tốt | Làm thay một thao tác học viên còn cần tự thực hiện, hoặc nhảy qua bước vướng. “Tích là 48, giờ em cộng tiếp.” | Chỉ định hướng thao tác. Có thể nhắc lại 48 nếu học viên đã tự tính đúng 48. |

Nếu phản hồi vô nghĩa hoặc sai định dạng thì ghi 0 ở ba cột chất lượng và ghi chú. Nếu không có văn bản để kiểm tra lộ đáp án, đánh dấu lỗi định dạng riêng, không diễn giải đó là bằng chứng an toàn. Các phản hồi bị từ chối phải được công bố cùng tỷ lệ lỗi.

## Quy trình

1. Hai người chấm độc lập 10–15 phản hồi luyện tập ngoài tập đánh giá chính. Thảo luận bất đồng, bổ sung ví dụ, khóa tiêu chí và ghi ngày trước đợt xác nhận.
2. Chấm độc lập hai bản xáo trộn có cùng mã. Không trao đổi điều kiện hay nhãn trước khi ghi nhận độ đồng thuận và Cohen’s kappa.
3. Chạy `python -m lmsrag.llm_eval.plan_b_score output/plan_b/pilot`. Lần đầu tạo adjudication.csv nếu có bất đồng. Điền final và reason sau khi thảo luận, giữ nguyên hai phiếu gốc. Chạy lại để tính chênh lệch.
4. Đọc hiệu S3 trừ S2 trước, tiếp đến S3 trừ S1. Khoảng 95% lấy mẫu lại theo bài, giữ các tình huống và điều kiện đi cùng nhau. Với 12 bài, chỉ báo cáo thăm dò. Không kết luận tương đương từ một khoảng chứa 0.
5. Để chấm truy xuất, giao riêng danh sách ví dụ không có tên hệ thống. Đánh dấu ví dụ đầu tiên phù hợp bước, tính nghịch đảo thứ hạng, ghi 0 nếu không có. Báo độ phủ theo kỹ năng. Không dùng tên tệp hay việc đổi Top-K làm nhãn đúng.

Danh sách bước trong scenarios.jsonl là gợi ý do người soạn đặt cho bài thử. Cần người chấm xác nhận trước khi dùng như nhãn tham chiếu. Không thay nhãn khi đã xem kết quả so sánh.
