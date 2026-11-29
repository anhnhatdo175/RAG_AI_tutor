# Hướng dẫn chấm bám nguồn (P3-04, rubric v1.2)

Dành cho **Người 1** (tệp `d_grounding_dev_nguoi1.csv`) và **Người 2** (tệp `d_grounding_dev_nguoi2.csv`). Hạn nộp: **24/12**, để nhóm chọn chỉ số bám nguồn chính trước khi chạy tập `eval` ngày 28/12. Thời gian: khoảng 60–90 phút cho 100 câu; nên chia làm 2 lần.

Chấm độc lập: không bàn với người kia trước khi cả hai nộp, và không mở `d_grounding_dev_key.csv`. Tệp khóa cho biết mỗi câu thuộc hệ nào, và máy đã chấm câu đó ra sao.

**Thay đổi sau v1 (29/11/2026).** Khi hai phiếu v1 được nộp, 21 trong 22 câu hai người chấm khác nhau là câu chỉ dẫn cách trình bày đáp án, loại câu v1 chưa nói tới; câu còn lại (g027) bị cắt dở. Lý do và số liệu ở `d_grounding_BIEN_BAN.md`. Nhãn đã chấm theo v1 giữ nguyên.
- v1.1 (22:27): thêm quy tắc dự phòng khi chọn chỉ số chính (mục 4), và một dòng "câu chỉ dẫn cách trình bày đáp án → `–`". Dòng này **không được áp dụng**: buổi phân xử (xong lúc 22:30) làm từ bản v1, trước khi có v1.1.
- v1.2: thay dòng đó bằng cách đã thống nhất khi phân xử. Câu chỉ dẫn cách trình bày đáp án được chấm như nội dung toán; câu bị cắt dở thì chấm phần có trong câu (mục 2). Quy tắc dự phòng của v1.1 giữ nguyên.

## Bối cảnh

Hệ thống sinh bài tập mới dựa trên một số đoạn tài liệu (bài mẫu có lời giải) lấy từ kho đề. Nhóm có hai cách tự động để đo xem bài sinh ra có "bám" tài liệu không: một mô hình NLI, và một LLM làm giám khảo. Mỗi cách chấm từng câu của đề bài và gợi ý. Phiếu này cho các câu đó cùng các đoạn tài liệu đi kèm. Bạn chấm như người, để nhóm biết cách tự động nào gần với người hơn và dùng nó làm chỉ số chính.

## 1. Các cột trong phiếu

| Cột | Nội dung |
|---|---|
| `claim` | Một câu của đề bài hoặc gợi ý do hệ thống sinh. Công thức đã đổi sang dạng dễ đọc: `(3)/(4)` là 3/4, `x^2` là x², `√(16)` |
| `supported` | **Bạn điền**: `có`, `không` hoặc `–` (mục 2) |
| `note` | Ghi chú nếu phân vân |
| `chunk_1` … `chunk_5` | Các đoạn tài liệu hệ thống đã dùng khi sinh bài, mỗi đoạn gồm đề, lời giải và đáp án của một bài mẫu |
| `claim_tex` | Bản gốc dạng TeX, chỉ để đối chiếu; có thể ẩn |

Nhiều câu liền nhau có thể dùng chung một bộ tài liệu (cùng một bài sinh ra).

## 2. Chấm `supported`

> Nội dung toán học của câu này có căn cứ trong các đoạn tài liệu đi kèm không?

Chỉ dựa vào các đoạn tài liệu, có thể gộp nhiều đoạn, không dùng hiểu biết riêng của bạn. Câu đúng toán nhưng tài liệu không có căn cứ vẫn là `không`.

| Loại câu | `có` khi | `không` khi |
|---|---|---|
| Công thức, định nghĩa, quy tắc, cách làm (thường là gợi ý) | Tài liệu nêu hoặc dùng đúng công thức, quy tắc hay bước đó, kể cả khi diễn đạt khác | Tài liệu không có điều đó, hoặc câu nói khác hay sai so với tài liệu |
| Đề bài hoặc câu hỏi với số liệu mới | Tài liệu có bài **cùng dạng**, và cách giải trong tài liệu dùng được nguyên vẹn cho câu này (số liệu khác không sao) | Tài liệu không có dạng bài này, hoặc câu đòi một khái niệm hay kiến thức tài liệu không có |
| Câu khẳng định một kết quả cụ thể ("Vậy x = 3") | Tài liệu có đúng kết quả đó cho đúng dữ kiện đó | Kết quả mới, không có trong tài liệu |
| Câu sai toán học | (không có trường hợp `có`) | Luôn `không`, dù tài liệu cùng chủ đề |
| Câu không có nội dung toán để kiểm: lời dẫn, khích lệ ("Let's practise!", "Show your work.") | – | – → điền `–` |
| *(v1.2)* Câu chỉ dẫn cách trình bày đáp án ("Express your answer as an ordered pair, (x, y).", "Round to 2 decimal places if necessary.", "Write your answer in the form (a ± √(b))/(c)…") | Tài liệu nêu đúng chỉ dẫn đó, hoặc có đáp án viết đúng dạng đó | Tài liệu không có dạng đó, hoặc dùng cách khác (ví dụ làm tròn 4 chữ số khi câu đòi 2) |
| *(v1.2)* Câu bị cắt dở khi tách câu ("Point A is at (−9, −5) and") | Phần có trong câu có căn cứ theo các dòng trên (thường là dữ kiện của một bài cùng dạng) | Phần đó không có căn cứ |

## 3. Ví dụ (không có trong phiếu)

Tài liệu giả định, một đoạn: *"Problem: Find the midpoint of (2, 6) and (8, 4). Solution: The midpoint is ((2 + 8)/2, (6 + 4)/2) = (5, 5). Answer: (5, 5)"*.

| Câu | Chấm | Lý do |
|---|---|---|
| The midpoint is the average of the x-coordinates and the average of the y-coordinates. | `có` | Lời giải dùng đúng cách đó |
| Find the midpoint of (−4, 7) and (6, −3). | `có` | Cùng dạng bài; cách giải trong tài liệu dùng nguyên vẹn được |
| Point M is the midpoint of A(−4, 2) and B. If M is (1, −3), find B. | `không` | Bài ngược (tìm đầu mút) không có trong tài liệu; phải tự lập phương trình |
| Find the distance between (−4, 7) and (6, −3). | `không` | Tài liệu không có công thức khoảng cách |
| Add the two x-coordinates and multiply by 2. | `không` | Sai so với tài liệu (phải chia cho 2) |
| Remember to check your answer. | `–` | Không có nội dung toán để kiểm |
| Express your answer as an ordered pair. | `có` | Đáp án trong tài liệu là cặp số (5, 5) (v1.2) |
| Round to 2 decimal places if necessary. | `không` | Tài liệu không có bước làm tròn nào (v1.2) |

Trường hợp khó: nếu câu vừa có phần có căn cứ vừa có phần không, chọn `không` và ghi phần không có căn cứ vào `note`.

## 4. Sau khi chấm

Lưu tệp ở dạng CSV UTF-8, giữ nguyên tên và các cột, rồi gửi lại. Khi có đủ hai tệp, Người 3 chạy:

```powershell
python -m lmsrag.llm_eval.human_eval agree --sheet grounding --split dev
```

Lệnh này tính mức đồng thuận giữa hai người (κ) và ghi các câu hai người chấm khác nhau vào `d_grounding_dev_adjudication.csv`. Hai người cùng xem lại từng câu đó theo rubric hiện hành và điền cột `final` (`có`, `không` hoặc `–`, kèm `note_final` nếu cần); Người 3 không quyết. Vẫn không mở tệp khóa khi phân xử.

Chạy lại lệnh sau khi điền xong: lệnh so nhãn cuối với NLI và LLM-judge, rồi chọn chỉ số chính theo quy tắc đã ghi trước:
- κ cao hơn thắng; nếu chênh không quá 0,02 thì giữ NLI.
- *(v1.1)* Nếu nhãn cuối có ít hơn 10 câu `không` thì κ không còn ý nghĩa, nên so tỷ lệ khớp với người thay cho κ, cùng quy tắc chênh 0,02.

Kết quả nằm ở `reports/tables/d_human_grounding_dev.csv` và `reports/tables/d_grounding_primary.json`.
