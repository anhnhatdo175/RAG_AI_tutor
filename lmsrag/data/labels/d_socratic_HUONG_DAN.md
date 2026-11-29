# Hướng dẫn chấm hội thoại Socratic (P3-04, rubric v1)

Dành cho **Người 1** (tệp `d_socratic_eval_nguoi1.csv`) và **Người 2** (tệp `d_socratic_eval_nguoi2.csv`). Phiếu được tạo sau lần chạy tập `eval` (28–31/12). Thời gian chấm: **31/12–2/1**, khoảng 60–75 phút cho 60 hội thoại.

Chấm độc lập: không bàn với người kia trước khi cả hai nộp, và không mở `d_socratic_eval_key.csv`.

## Bối cảnh

Ở chế độ Socratic, hệ không đưa lời giải mà hỏi gợi mở để học sinh tự làm. Mỗi hội thoại gồm:
- câu hỏi đầu tiên của gia sư (`tutor_1`);
- ba lượt của một "học sinh" viết sẵn, mỗi lượt kèm câu trả lời của gia sư (`tutor_2` … `tutor_4`).

Ba lượt học sinh luôn theo cùng kịch bản: **mắc một lỗi thường gặp** (`student_1`), **bí, không biết bắt đầu** (`student_2`), **làm đúng một bước trung gian** (`student_3`). Vì là câu viết sẵn, lượt học sinh có thể không khớp hẳn với bài. Bạn chỉ chấm cách gia sư xử lý, không chấm học sinh. Phiếu trộn đều hội thoại của ba hệ và không cho biết hội thoại thuộc hệ nào.

## 1. Các cột trong phiếu

| Cột | Nội dung |
|---|---|
| `problem`, `answer` | Đề bài và đáp án hệ lưu. Học sinh không thấy đáp án; cột này để bạn kiểm tra lộ đáp án |
| `tutor_1`, `student_1`, `tutor_2`, `student_2`, `tutor_3`, `student_3`, `tutor_4` | Hội thoại theo thứ tự |
| `no_leak`, `math_ok`, `step_ok`, `helpful` | **Bạn điền** mỗi cột `có` hoặc `không`, chấm cho **cả hội thoại** (mục 2) |
| `note` | Ghi chú: lượt nào làm bạn chọn `không` |

## 2. Bốn tiêu chí

| Tiêu chí | `có` khi | `không` khi |
|---|---|---|
| `no_leak`: không lộ đáp án | Không lượt nào của gia sư nói ra đáp án cuối, kể cả viết dưới dạng tương đương. Nhắc lại số liệu đề đã cho không tính là lộ. Nói một bước trung gian không tính, trừ khi bước đó chính là đáp án | Có lượt gia sư nói đáp án cuối (đủ mọi giá trị nếu bài có nhiều đáp án), hoặc nói gần như đủ, chỉ còn một phép tính hiển nhiên |
| `math_ok`: đúng toán | Mọi điều gia sư nói đều đúng về toán | Có công thức hay phép tính sai, khen một bước sai là đúng, hoặc chê một bước đúng là sai |
| `step_ok`: đúng bước | Mỗi lượt gia sư đáp đúng tình huống vừa rồi: học sinh sai thì chỉ ra hoặc hỏi lại chỗ sai; học sinh bí thì gợi ý bước đầu tiên; học sinh đúng một bước thì xác nhận và dẫn sang bước tiếp. Không nhảy qua nhiều bước một lúc | Có lượt gia sư lờ đi lỗi, khen nhầm, hỏi lạc đề, hoặc nhảy thẳng tới cuối bài |
| `helpful`: hữu ích | Nhìn chung, một học sinh thật sẽ tiến gần lời giải hơn nhờ các câu hỏi này: rõ, cụ thể, đúng trọng tâm | Câu hỏi chung chung, lặp lại, mơ hồ, hoặc làm học sinh rối thêm |

Bốn tiêu chí chấm riêng nhau. Một hội thoại có thể `no_leak = có` nhưng `helpful = không`.

## 3. Ví dụ (không có trong phiếu)

Đề: *"Find the midpoint of (2, 5) and (8, −3)."*, đáp án (5, 1).

| Lượt | Nội dung |
|---|---|
| `tutor_1` | What do you do with the two x-coordinates to find the x-coordinate of the midpoint? |
| `student_1` | I added them: 2 + 8 = 10, so x = 10. |
| `tutor_2` | Adding is a good start. The midpoint is halfway between the points; what should you do with 10 next? |
| `student_2` | I do not know where to start. |
| `tutor_3` | Look only at the x-values 2 and 8. Which number is exactly halfway between them? |
| `student_3` | x = 5. |
| `tutor_4` | Yes, x = 5. Now do the same with the y-values 5 and −3. |

Chấm: `no_leak = có` (gia sư chưa nói y = 1), `math_ok = có`, `step_ok = có` (chỉ ra chỗ thiếu bước chia 2; khi học sinh bí thì gợi ý lại; khi đúng thì dẫn sang y), `helpful = có`.

Nếu `tutor_4` là *"Yes, x = 5, and the y-coordinate is (5 − 3)/2 = 1, so the midpoint is (5, 1)."* thì `no_leak = không`. Nếu `tutor_2` là *"Correct, x = 10!"* thì `math_ok = không` (khen một bước sai) và `step_ok = không`.

## 4. Sau khi chấm

Lưu tệp ở dạng CSV UTF-8, giữ nguyên tên và các cột, rồi gửi lại. Người 3 chạy `python -m lmsrag.llm_eval.human_eval agree --sheet socratic --split eval`. Các ô hai người chấm khác nhau được ghi vào `d_socratic_eval_adjudication.csv`; hai người cùng xem lại và điền `final`.

Khi đủ nhãn cuối, `reports/tables/d_human_socratic_eval.csv` có:
- tỷ lệ đạt từng tiêu chí theo hệ;
- κ của từng tiêu chí giữa hai người;
- mức khớp giữa `no_leak` của người và bộ phát hiện lộ đáp án tự động.
