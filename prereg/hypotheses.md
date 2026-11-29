# Giả thuyết và tiêu chí kết luận

## Gold set

- Gold set đóng băng: `lmsrag/data/gold/gold_v1.csv`, SHA-256 `78c60f1d4119b6c7031572579b7d491b7cb6b876698b00f65e76b1c0577050a6` (tag `gold-v1`).

## H7 — Đánh giá thành phần LLM

Phương án Người 3 chọn ngày 29/11/2026, trước lần chạy `eval`. Kiểm định cả ba giả thuyết theo thiết kế P3-03 và dùng LLM-judge cho H7c, theo kết quả đối chiếu grounding trên `dev`.

| Mã | So sánh | Chỉ số | Cách diễn giải |
| --- | --- | --- | --- |
| H7a | C3 − C2 | `task_correct` | Kiểm định xác nhận |
| H7b | C3 − C1 | `task_correct` | Kiểm định xác nhận |
| H7c | C3 − C2 | `grounding_judge` | Kiểm định độ bám nguồn theo LLM-judge |

Lấy trung bình qua seed cho mỗi yêu cầu rồi bootstrap ghép cặp theo yêu cầu 2.000 lần (seed 2026). Hiệu chỉnh Holm cho ba giá trị p hai phía của H7a, H7b và H7c. Bảng `reports/tables/d_llm_h7.csv` ghi cỡ mẫu, chênh lệch, khoảng 95% và p hiệu chỉnh. Mỗi giả thuyết đạt tiêu chí khi chênh lệch dương và p hiệu chỉnh dưới 0,05. Nếu bộ kiểm tra đáp án khớp nhãn người dưới 0,85 trên phiếu `difficulty`, báo kèm giới hạn đó khi diễn giải H7a và H7b.

Diễn giải H7c theo chỉ số LLM-judge. Trong phiếu `grounding` trên `dev`, cả hai điều kiện có khoảng 0,98 câu được người chấm xác nhận có căn cứ (C2: 49/50, C3: 47/48). Judge báo nhầm 0,20 ở C2 và 0,34 ở C3. Chênh lệch C3 − C2 theo judge là −0,13 [−0,30; +0,04], còn theo NLI là +0,33 [+0,15; +0,50]. Khi báo cáo H7c, đặt kết quả tự động trên `eval` cạnh các số đối chiếu `dev` này, ghi rõ tập của từng nguồn và giới hạn khả năng kết luận về độ bám nguồn thực tế. [Biên bản đối chiếu grounding](../lmsrag/data/labels/d_grounding_BIEN_BAN.md)
