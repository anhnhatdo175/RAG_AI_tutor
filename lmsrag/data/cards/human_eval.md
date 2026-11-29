# Đánh giá của người cho thành phần LLM (P3-04)

Bản ngày 29/11/2026: rubric v1 cho ba phiếu; phiếu `grounding` lên v1.1 rồi v1.2 cùng ngày, sau khi nhận nhãn (mục 3). Mã ở `lmsrag/llm_eval/human_eval.py`. Hướng dẫn cho người chấm ở `lmsrag/data/labels/d_<phiếu>_HUONG_DAN.md`. Người chấm là **Người 1** và **Người 2**, chấm độc lập. Người 3 không chấm vì là người viết prompt; hai người chấm tự phân xử với nhau.

## 1. Ba phiếu

| Phiếu | Tập | Mẫu | Người chấm điền | Dùng để |
| --- | --- | --- | --- | --- |
| `grounding` | `dev` (lần chạy thử 6, seed 0–1) | 100 câu: 50 của C2, 50 của C3, mỗi bản ghi tối đa 2 câu, kèm 5 chunk truy xuất | `supported`: có / không / – | Chọn `grounding_primary` (NLI hay LLM-judge) **trước** khi chạy tập `eval`; báo mức khớp của từng chỉ số tự động với người |
| `difficulty` | `eval` | 100 bài practice, mỗi điều kiện một phần ba | `rating` 1–5, `answer_ok` | Spearman, MAE, tỷ lệ lệch ≤ 1 mức so với `target_level`; độ chính xác của bộ kiểm tra đáp án |
| `socratic` | `eval` | 60 hội thoại (câu hỏi đầu và 3 lượt trả lời), 20 mỗi điều kiện | `no_leak`, `math_ok`, `step_ok`, `helpful` | Tỷ lệ đạt từng tiêu chí theo điều kiện; `no_leak` so với `leaked` tự động |

**Vì sao phiếu `grounding` lấy từ `dev`:** P3-03 ghi trước rằng chỉ số bám nguồn chính phải chốt trước khi chạy tập `eval`, để không ai chọn chỉ số sau khi đã thấy kết quả H7c. Lần chạy thử 6 dùng gần đúng `prompt-v1`; chỉ khác một chỗ là chưa có `require_task`, mà chỗ này không ảnh hưởng tới câu chữ của bài sinh ra. Hai phiếu còn lại đo hệ cuối cùng, nên lấy từ `eval`.

**Ẩn điều kiện:**
- Mẫu cân bằng giữa các điều kiện, lấy theo `data_seed` (2026), rồi xáo thứ tự.
- Phiếu không có cột nào cho biết điều kiện hay nhãn tự động; các thông tin này nằm trong `d_<phiếu>_<tập>_key.csv`, người chấm không mở.
- `d_<phiếu>_<tập>_manifest.json` ghi phiên bản rubric, số mẫu mỗi điều kiện, và dấu sha256 của các tệp kết quả đã dùng.
- Lệnh `sheets` không ghi đè phiếu đã có nhãn.

## 2. Quy trình

1. `python -m lmsrag.llm_eval.human_eval sheets --sheet <phiếu> --split <tập>` tạo `d_<phiếu>_<tập>_nguoi1.csv`, `_nguoi2.csv` (hai phiếu giống nhau), `_key.csv` và `_manifest.json` trong `lmsrag/data/labels/`.
2. Hai người chấm độc lập, gửi lại tệp đã điền.
3. `python -m lmsrag.llm_eval.human_eval agree --sheet <phiếu> --split <tập>`:
   - báo các giá trị không hợp lệ;
   - tính mức đồng thuận, κ Cohen (κ trọng số bậc hai cho `rating`) và PABAK, kèm khoảng bootstrap 95% (`data_seed`);
   - ghi các ô hai người khác nhau vào `d_<phiếu>_<tập>_adjudication.csv`.
4. Hai người cùng điền `final` cho các ô đó, rồi chạy lại `agree`.
   - Đọc `missing_ratings` để biết số ô hai người còn bỏ trống. Khi `missing_ratings`, `open` và `errors` đều bằng 0, lệnh thêm các chỉ số so với máy vào `reports/tables/d_human_<phiếu>_<tập>.csv`.
   - Với `rating` thì không cần phân xử: nhãn cuối là trung bình hai người.

## 3. Quy tắc ghi trước

- **`grounding_primary`:**
  - So từng chỉ số tự động với nhãn cuối của người bằng κ Cohen, chỉ trên các câu người chấm `có` hoặc `không`.
  - Chỉ số tự động là NLI (`max_entailment ≥ nli_threshold`, tức 0,5) và LLM-judge.
  - Chỉ số có κ cao hơn thắng; nếu chênh không quá 0,02 thì giữ NLI, vì NLI tất định và không tốn lời gọi LLM.
  - *Thêm ở v1.1 (29/11, trước khi phân xử và trước khi so từng câu với máy):* nếu nhãn cuối có ít hơn 10 câu `không`, so **tỷ lệ khớp** thay cho κ, cùng quy tắc chênh 0,02. Lý do: hai phiếu `dev` gần như toàn `có` (Người 1: 0 `không`, Người 2: 1), mà κ so với một nhãn gần như hằng số thì xấp xỉ 0 với mọi chỉ số. Lúc đặt quy tắc này đã biết tỷ lệ máy chấm `có` (NLI 61%, judge 74%), nên kết quả có thể đoán trước; điều này được ghi công khai trong `lmsrag/data/labels/d_grounding_BIEN_BAN.md`. Bảng báo thêm `false_alarm` (máy `không`, người `có`) và `miss` (máy `có`, người `không`) của từng chỉ số.
  - *v1.2:* câu chỉ dẫn cách trình bày đáp án (21 trong 22 câu hai người lệch ở bản v1) được chấm như nội dung toán: `có` nếu tài liệu có đúng dạng đó, `không` nếu không; câu cắt dở chấm phần có trong câu. Đây là cách đã thống nhất trong buổi phân xử; dòng "→ `–`" của v1.1 không được áp dụng vì buổi phân xử làm từ bản v1. Không lấy thêm phiếu bổ sung theo nhãn máy: tập `dev` chỉ còn 34 câu chưa chấm, và câu máy chấm `không` thì người vẫn chấm `có`.
  - Kết quả ghi vào `reports/tables/d_grounding_primary.json`. Sau đó sửa tay `grounding_primary` trong `configs/llm_eval.yaml`, trước khi chạy `scoring --split eval`.
- **Độ chính xác của bộ kiểm tra đáp án:**
  - So `answer_correct` tự động với `answer_ok` cuối của người trên 100 bài của phiếu `difficulty`.
  - Báo tỷ lệ khớp (khoảng Wilson) cùng số lần nhận nhầm và bác nhầm, tổng và theo điều kiện.
  - Nếu độ chính xác dưới 0,85, kết quả H7a/H7b phải được viết kèm cảnh báo này. Ngưỡng ghi trước, không đổi sau khi thấy số.
- **Báo cáo:** mọi bảng ghi phiên bản rubric. Nếu cần sửa rubric sau khi đã phát phiếu, tăng phiên bản (v1.1) và ghi lý do vào biên bản; các nhãn đã chấm giữ nguyên.

## 4. Lịch

| Việc | Hạn |
| --- | --- |
| Rubric v1, công cụ, phiếu `grounding` (`dev`) | 29/11 (xong) |
| Nộp phiếu `grounding`, phân xử, chọn `grounding_primary` | 24/12 |
| Chạy tập `eval` (P3-03) | 28–31/12 |
| Tạo phiếu `difficulty` và `socratic` từ `eval` | ngay sau lần chạy `eval` |
| Chấm và phân xử hai phiếu này | 31/12–2/1 |

## 5. Việc còn mở

- [x] Rubric v1 cho ba phiếu, có ví dụ đạt và không đạt (29/11).
- [x] Công cụ lấy mẫu, ẩn điều kiện, tính đồng thuận và các chỉ số; 12 test (`lmsrag/tests/test_human_eval.py`), gồm các chốt chặn: phiếu thiếu câu hoặc lệch điều kiện, phiếu `difficulty` khi chưa chạy `solve`, phiếu đã điền mà mã câu không khớp khóa.
- [x] Phiếu `grounding` của tập `dev` (100 câu: 50 C2, 50 C3, từ 68 bản ghi).
- [x] Người 1 và Người 2 nộp phiếu `grounding` (29/11): tỷ lệ khớp 0,78, κ 0,15; 22 câu lệch, đều do rubric v1 thiếu. Quy tắc dự phòng (v1.1) và cách chấm câu chỉ dẫn (v1.2) ở mục 3; biên bản ở `d_grounding_BIEN_BAN.md`.
- [x] Người 1 và Người 2 phân xử 22 câu (29/11; Người 3 không quyết): 20 `có`, 2 `không`. Biên bản mục 5.
- [x] Chạy lại `agree` (29/11): 2 câu `không` nên so tỷ lệ khớp; judge 0,71, NLI 0,60, vậy `grounding_primary` = **judge**, đã sửa `configs/llm_eval.yaml`. κ của cả hai xấp xỉ 0; báo nhầm NLI 0,40, judge 0,27. Chi tiết ở biên bản mục 6.
- [x] **Chọn phương án H7c trước lần chạy eval.** Người 3 chọn kiểm định C3 − C2 bằng LLM-judge và hiệu chỉnh Holm cùng H7a, H7b. Báo kèm nhãn người và tỷ lệ judge báo nhầm của từng điều kiện trên `dev`. [Phương án H7 trước lần chạy eval](../../../prereg/hypotheses.md#h7--đánh-giá-thành-phần-llm)
- [ ] Sau lần chạy `eval`: `sheets --sheet difficulty --split eval` và `sheets --sheet socratic --split eval`; chấm, phân xử (31/12–2/1).
- [ ] Ghi kết quả vào `reports/RESULTS.md` và Chương 3, mục 3.6.

Sau khi nhập kết quả `eval` của cả ba điều kiện, kiểm tra đã chạy xong bước `solve` rồi tạo phiếu. Lệnh kiểm tra đủ 100 bài practice (34/33/33) và 60 hội thoại đủ lượt (20/20/20). Gửi mỗi người hai tệp CSV mang tên người đó. Giữ riêng các tệp `_key.csv`.

```powershell
python -m lmsrag.llm_eval.human_eval sheets --sheet difficulty --split eval
python -m lmsrag.llm_eval.human_eval sheets --sheet socratic --split eval
# Sau khi nhận phiếu đã điền, chạy lại các lệnh agree sau khi hai người xử lý bất đồng.
python -m lmsrag.llm_eval.human_eval agree --sheet difficulty --split eval
python -m lmsrag.llm_eval.human_eval agree --sheet socratic --split eval
```
