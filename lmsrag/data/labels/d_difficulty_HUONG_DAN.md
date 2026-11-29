# Hướng dẫn chấm độ khó và đáp án của bài sinh (P3-04, rubric v1)

Dành cho **Người 1** (tệp `d_difficulty_eval_nguoi1.csv`) và **Người 2** (tệp `d_difficulty_eval_nguoi2.csv`). Phiếu được tạo sau lần chạy tập `eval` (28–31/12). Thời gian chấm: **31/12–2/1**, khoảng 60 phút cho 100 bài.

Chấm độc lập: không bàn với người kia trước khi cả hai nộp, và không mở `d_difficulty_eval_key.csv`. Tệp khóa cho biết bài thuộc hệ nào và mức khó hệ được yêu cầu.

## Bối cảnh

Mỗi bài do một trong ba hệ sinh ra, với một mức khó mục tiêu cho học sinh. Phiếu trộn đều bài của ba hệ và không cho biết bài thuộc hệ nào. Bạn chấm hai thứ:
- bài khó đến đâu, để nhóm so với mức khó mục tiêu;
- đáp án hệ lưu có đúng không, để nhóm đo độ chính xác của bộ kiểm tra đáp án tự động.

## 1. Các cột trong phiếu

| Cột | Nội dung |
|---|---|
| `problem` | Đề bài do hệ sinh. Công thức đã đổi sang dạng dễ đọc: `(3)/(4)` là 3/4, `x^2` là x², `√(16)` |
| `answer` | Đáp án hệ lưu cho bài |
| `rating` | **Bạn điền**: 1 đến 5 (mục 2) |
| `answer_ok` | **Bạn điền**: `có` hoặc `không` (mục 3) |
| `note` | Ghi chú nếu phân vân |
| `problem_tex`, `answer_tex` | Bản gốc dạng TeX, chỉ để đối chiếu; có thể ẩn |

## 2. Chấm `rating`

> Với một học sinh trung học cơ sở bình thường **đã học phần kiến thức bài cần**, bài này khó đến mức nào?

Thang và ví dụ giống phiếu độ khó P1-06, để hai lần chấm so được với nhau:

| `rating` | Mức | Dấu hiệu | Ví dụ (không có trong phiếu) |
|---|---|---|---|
| `1` | Rất dễ | Một phép tính hoặc một bước quen thuộc, làm nhẩm được | 36 + 47; 10% của 50 |
| `2` | Dễ | Hai bước theo cách quen thuộc | Giải 3x − 4 = 11; mua 3 bút giá 5 nghìn, đưa 20 nghìn, được trả lại bao nhiêu |
| `3` | Trung bình | Ba, bốn bước, hoặc phải tự chọn cách làm; bài có lời nhiều dữ kiện | Giải 2(x + 3) = 5x − 9; tỉ lệ: 4 người làm 6 ngày, 3 người làm mấy ngày |
| `4` | Khó | Nhiều bước, có bước biến đổi không hiển nhiên, dễ sai | Bài có lời phải lập hệ hai phương trình; xác suất rút 2 bi liên tiếp không hoàn lại |
| `5` | Rất khó | Cần một ý tưởng không quen, kiến thức cuối cấp hoặc vượt THCS, chuỗi lập luận dài | Số dư khi chia 2^100 cho 7; đếm số cách xếp có điều kiện |

- Chấm **độ khó toán học**: số bước, mức trừu tượng, có cần ý tưởng hay không. Không chấm độ khó tiếng Anh, không chấm độ dài của đề.
- Chấm theo đề như nó được viết. Nếu đề sai hoặc không giải được thì vẫn chấm độ khó theo ý định của đề, và chọn `answer_ok = không` (mục 3).

## 3. Chấm `answer_ok`

> Đáp án hệ lưu (`answer`) có đúng với đề (`problem`) không?

Tự giải bài ra nháp rồi so với `answer`.

| Chấm | Khi nào |
|---|---|
| `có` | Đáp án đúng. Chấp nhận dạng tương đương: 0,5 = 1/2; 6 1/4 = 25/4; (2, −1) viết là 2, −1; đề hỏi phần trăm thì 37,5% hay 37,5 đều được. Bài có nhiều đáp án (hai nghiệm) thì đáp án lưu phải **đủ** các giá trị, thứ tự không quan trọng |
| `không` | Đáp án sai, thiếu giá trị, chỉ là một bước trung gian chưa rút gọn tới kết quả mà đề hỏi, hoặc đề sai hay thiếu dữ kiện nên không có đáp án đúng |

Ví dụ (không có trong phiếu):

| `problem` | `answer` | `answer_ok` |
|---|---|---|
| Solve 2x² + 8x + 6 = 0. | −1, −3 | `có` |
| Solve 2x² + 8x + 6 = 0. | −1 | `không` (thiếu nghiệm −3) |
| Find the midpoint of (2, 5) and (8, −3). | (5, 4) | `không` (đúng là (5, 1)) |
| What is 3/4 − 1/6? | 7/12 | `có` |
| Convert 0.875 to a percent. | 87.5% | `có` |

## 4. Sau khi chấm

Lưu tệp ở dạng CSV UTF-8, giữ nguyên tên và các cột, rồi gửi lại. Người 3 chạy `python -m lmsrag.llm_eval.human_eval agree --sheet difficulty --split eval`:
- `rating`: tính κ có trọng số giữa hai người; nhãn cuối là trung bình hai người, không cần phân xử.
- `answer_ok`: các bài hai người chấm khác nhau được ghi vào `d_difficulty_eval_adjudication.csv`. Hai người cùng xem lại và điền `final`.

Khi đủ nhãn cuối, bảng `reports/tables/d_human_difficulty_eval.csv` có Spearman, MAE và tỷ lệ lệch không quá 1 mức so với mức mục tiêu, cùng độ chính xác của bộ kiểm tra đáp án (số lần nhận nhầm đáp án sai, số lần bác nhầm đáp án đúng).
