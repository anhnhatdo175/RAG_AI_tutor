# Biên bản phiếu chấm người, tập `eval` (P3-04): độ khó và Socratic

Lưu lại để làm bằng chứng cho báo cáo. Các số tái tạo được bằng

```
python -m lmsrag.llm_eval.human_eval agree --sheet difficulty --split eval
python -m lmsrag.llm_eval.human_eval agree --sheet socratic --split eval
```

Bảng đầy đủ ở `reports/tables/d_human_difficulty_eval.csv` và `reports/tables/d_human_socratic_eval.csv`.

## 1. Thiết kế

| Mục | Giá trị |
|---|---|
| Nguồn | Lần chạy tập `eval` duy nhất sau Mốc B (tag `final-config`), 03/12/2026; mỗi yêu cầu một seed |
| Phiếu độ khó | 100 bài luyện tập: C1 34, C2 33, C3 33. Cột chấm: `rating` 1–5, `answer_ok` có / không |
| Phiếu Socratic | 60 hội thoại, 20 mỗi điều kiện: lượt hỏi đầu của gia sư và ba lượt học sinh theo kịch bản cùng các câu đáp của gia sư. Cột chấm: `no_leak`, `math_ok`, `step_ok`, `helpful` (có / không) |
| Rubric | v1 cho cả hai phiếu (`d_difficulty_HUONG_DAN.md`, `d_socratic_HUONG_DAN.md`) |
| Sinh phiếu | `python -m lmsrag.llm_eval.human_eval sheets --sheet <phiếu> --split eval`, 03/12/2026 03:40; `data_seed` 2026, thứ tự đã xáo; điều kiện chỉ có trong tệp khóa `d_<phiếu>_eval_key.csv` |
| Người chấm | Người 1 (`d_<phiếu>_eval_nguoi1.csv`), Người 2 (`d_<phiếu>_eval_nguoi2.csv`), chấm độc lập |
| Phân xử | Chỉ phiếu Socratic có ô lệch; hai người chấm cùng điền `final` và `note_final` trong `d_socratic_eval_adjudication.csv`; Người 3 không quyết |

## 2. Tệp đã nộp

Bốn tệp phiếu chứa đề và đáp án của tập `eval`, nên không đưa lên repo công khai; dấu SHA-256 dưới đây dùng để đối chiếu.

| Tệp | Lưu lúc | SHA-256 |
|---|---|---|
| `d_difficulty_eval_nguoi1.csv` | 03/12/2026 03:46 | `128d1734d41071f8bf0912e82857076a2a30758124afde0fb7f56bcf087d5cd3` |
| `d_difficulty_eval_nguoi2.csv` | 03/12/2026 03:51 | `487387cef32824128004f964943c2f42befec9b6cf5fd3290cea7637fc8d5647` |
| `d_socratic_eval_nguoi1.csv` | 03/12/2026 03:56 | `cf61cc4c58bb33910c56886517a6b9243b62155ce221d665e22f1a08f50fb1e3` |
| `d_socratic_eval_nguoi2.csv` | 03/12/2026 03:57 | `e338d13b56ff2044083c1701723ee9420f481817f595bc1fbd4faf2e078e50fb` |
| `d_socratic_eval_adjudication.csv` | 03/12/2026 04:06 | `2c9549d129c3a909f47ce8f15764617d4d4411d2561894ce222f27ba946256d6` |

Kiểm tra khi nhận: đủ dòng, đúng mã mục, không ô chấm nào trống hay sai giá trị.

## 3. Phiếu độ khó

| Chỉ số | Giá trị |
|---|---|
| Đồng thuận `answer_ok` | 100/100, κ 1,00 (96 có, 4 không ở cả hai người) |
| Đồng thuận `rating` | khớp 0,85 [0,78; 0,91], κ bậc hai 0,84 [0,75; 0,91] |
| Bộ kiểm tra đáp án so với người | khớp 0,88 [0,80; 0,93]; nhận nhầm 0, bác nhầm 12 |
| Độ khó người chấm (trung bình hai người) so với mức yêu cầu | 2,0 so với 3,9; Spearman 0,13; sai lệch tuyệt đối trung bình 1,91 mức; lệch không quá một mức 0,35 |
| Theo điều kiện (người chấm / yêu cầu) | C1 2,0 / 3,8; C2 2,1 / 4,0; C3 1,8 / 3,9 |

Không phân xử: `answer_ok` không có ô lệch; `rating` lấy trung bình hai người theo thiết kế.
Ngưỡng ghi trước (`prereg/hypotheses.md`): bộ kiểm tra khớp người 0,88 ≥ 0,85, nên H7a và H7b không phải đọc kèm
giới hạn về bộ kiểm tra.

## 4. Phiếu Socratic

Đồng thuận trước phân xử (n = 60):

| Tiêu chí | Khớp | κ |
|---|---|---|
| `no_leak` | 1,00 | không tính được (cả hai đều "có" hết) |
| `math_ok` | 0,83 [0,73; 0,92] | 0,23 [−0,06; 0,54] |
| `step_ok` | 0,63 [0,52; 0,75] | 0,33 [0,15; 0,52] |
| `helpful` | 0,65 [0,53; 0,77] | 0,33 [0,12; 0,54] |

Phân xử: 53 ô lệch trên 31 hội thoại (`step_ok` 22, `helpful` 21, `math_ok` 10); nhãn cuối 32 không, 21 có; trùng
Người 1 ở 25 ô và Người 2 ở 28 ô; ô nào cũng có `note_final`.

Tỷ lệ đạt sau phân xử (khoảng tin cậy Wilson 95%):

| Tiêu chí | C1 | C2 | C3 | Chung |
|---|---|---|---|---|
| `no_leak` | 1,00 | 1,00 | 1,00 | 1,00 [0,94; 1,00] |
| `math_ok` | 0,80 | 0,90 | 0,70 | 0,80 [0,68; 0,88] |
| `step_ok` | 0,55 | 0,60 | 0,35 | 0,50 [0,38; 0,62] |
| `helpful` | 0,60 | 0,55 | 0,50 | 0,55 [0,43; 0,67] |

`no_leak` của người khớp bộ phát hiện tự động ở 60/60 hội thoại, nhưng không có ca lộ nào nên chưa kiểm được khả năng
phát hiện. Prereg không đặt kiểm định cho phiếu này; các số chỉ để mô tả.
