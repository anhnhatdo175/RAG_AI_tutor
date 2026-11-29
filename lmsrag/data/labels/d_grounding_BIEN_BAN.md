# Biên bản phiếu bám nguồn, tập `dev` (P3-04)

Lưu lại để làm bằng chứng cho báo cáo. Các số trong tệp này tái tạo được bằng
`python -m lmsrag.llm_eval.human_eval agree --sheet grounding --split dev`; bảng đầy đủ ở
`reports/tables/d_human_grounding_dev.csv`.

## 1. Thiết kế

| Mục | Giá trị |
|---|---|
| Mục đích | Chọn `grounding_primary` (NLI hay LLM-judge) trước khi chạy tập `eval`; báo mức khớp của từng chỉ số tự động với người |
| Mẫu | 100 câu của đề và gợi ý: 50 của C2, 50 của C3, từ 68 bản ghi của lần chạy thử 6 (seed 0–1), mỗi bản ghi tối đa 2 câu, kèm tối đa 5 chunk truy xuất. Chỉ cân bằng theo điều kiện, không theo nhãn máy |
| Seed | `data_seed` = 2026; thứ tự đã xáo trộn |
| Sinh phiếu | `python -m lmsrag.llm_eval.human_eval sheets --sheet grounding --split dev`, ngày 29/11/2026; khóa ở `d_grounding_dev_key.csv` (điều kiện, NLI, LLM-judge; không gửi cho người chấm). Dấu sha256 của các tệp kết quả trong `d_grounding_dev_manifest.json` |
| Câu hỏi | `supported`: `có` / `không` / `–` (không có nội dung toán để kiểm). Rubric v1 lúc chấm và lúc phân xử; v1.2 ghi lại cách đã thống nhất khi phân xử (mục 4–5) |
| Người chấm | Người 1: Nhật Anh (`d_grounding_dev_nguoi1.csv`); Người 2: Dương (`d_grounding_dev_nguoi2.csv`); chấm độc lập |
| Phân xử | Hai người chấm cùng điền `final` cho các câu khác nhau; Người 3 không quyết (mục 5) |

## 2. Tệp đã nộp

Bản gốc giữ nguyên byte trong `d_submissions/`; hai tệp dùng để tính là bản sao y (cùng SHA-256 lúc nhận).

| Tệp gốc | Lưu lúc | SHA-256 | Dùng làm |
|---|---|---|---|
| `d_grounding_dev_nhatanh.csv` | 29/11/2026 22:10 | `258176159f4054e4c8d27959ef5816c11081fbb005dd76fc5d0e2d0552b435ef` | `d_grounding_dev_nguoi1.csv` |
| `d_grounding_dev_duong.csv` | 29/11/2026 22:10 | `ee3c4f31431d969becb82651d58feb5987c53fd924103142a2f228dbf2bf4a52` | `d_grounding_dev_nguoi2.csv` |

Kiểm tra khi nhận: đủ 100 dòng theo đúng thứ tự, không ô `supported` nào trống hay sai giá trị, mọi cột khác trùng với
phiếu gốc.

## 3. Độ khớp giữa hai người chấm (rubric v1)

| | `có` | `không` | `–` | Ghi chú |
|---|---:|---:|---:|---:|
| Người 1 | 76 | 0 | 24 | 39 |
| Người 2 | 97 | 1 | 2 | 3 |

Tỷ lệ khớp 0,78 [0,70; 0,86], κ 0,15 [0,00; 0,30], n = 100. Cả 22 câu khác nhau đều là Người 1 chấm `–`:

- 21 câu là chỉ dẫn cách trình bày đáp án ("Express your answer as an ordered pair, (x, y).", "Round to 4 decimal
  places if necessary.", "Write your answer in the form (a ± √(b))/(c)…"). Người 2 chấm `có` ở 20 câu và `không` ở
  g089 (tài liệu yêu cầu làm tròn 4 chữ số, câu yêu cầu 2).
- 1 câu (g027, "Point A is at (-9, -5) and") bị cắt dở khi tách câu; Người 2 chấm `có`.

Rubric v1 không nói tới loại câu đầu, nên phần lệch là do rubric thiếu, không phải do hai người hiểu khác nhau về bám
nguồn: ở 78 câu còn lại hai người khớp hoàn toàn (76 `có`, 2 `–`).

## 4. Vấn đề và quyết định (29/11/2026, trước khi phân xử)

**Nhãn người gần như chỉ có một giá trị.** Không câu nào cả hai người cùng chấm `không`; trong 200 lượt chấm chỉ có một
`không` (g089). So với một nhãn gần như hằng số, κ của NLI và của LLM-judge đều xấp xỉ 0,
nên quy tắc ghi trước ("κ cao hơn thắng") không phân biệt được hai chỉ số; kết quả sẽ do một câu quyết định.

**Không làm phiếu bổ sung.** Đã tính lấy thêm khoảng 60 câu `dev`, cân bằng theo bốn ô NLI có/không × judge có/không,
để có đủ câu `không`. Không làm được: tập `dev` (C2, C3, seed 0–1) chỉ còn 34 câu chưa chấm (NLI có và judge có 17;
NLI không, judge có 11; NLI có, judge không 3; cả hai không 3). Hơn nữa, trong chính 100 câu đã chấm, máy đã chấm
`không` nhiều câu (mục dưới) mà người vẫn chấm `có`, nên lấy thêm câu theo nhãn máy nhiều khả năng lại cho toàn `có`.
Câu thật sự không có căn cứ hiếm vì bài sinh ra bám sát dạng bài của chunk.

**Quyết định của Người 3:**
1. Rubric v1.1 (push lúc 22:27): câu chỉ dẫn cách trình bày đáp án là `–`. **Không áp dụng:** buổi phân xử xong lúc
   22:30 và làm từ bản v1 (commit 1741612), nên đã tự thống nhất một cách khác (mục 5). Rubric v1.2 thay dòng này bằng
   cách đã thống nhất; nhãn đã chấm theo v1 giữ nguyên.
2. Quy tắc dự phòng (v1.1, giữ ở v1.2), thêm vào quy tắc ghi trước: nếu nhãn cuối có ít hơn 10 câu `không` thì so **tỷ lệ khớp** với người
   thay cho κ; chênh không quá 0,02 thì vẫn giữ NLI (`GROUNDING_MIN_UNSUPPORTED` trong `human_eval.py`). Bảng kết quả
   báo thêm tỷ lệ máy báo nhầm (`false_alarm`: máy `không`, người `có`) và bỏ sót (`miss`: máy `có`, người `không`).
3. Ghi thành kết quả: trong 100 câu ngẫu nhiên của C2 và C3, người chấm gần như không thấy câu nào thiếu căn cứ. Độ nhạy
   của hai chỉ số (bắt được câu bịa hay không) không đo được trên dữ liệu thật.

**Công khai:** khi đặt quy tắc dự phòng, Người 3 đã biết tỷ lệ máy chấm `có` trên 100 câu này (NLI 61%, LLM-judge 74%;
ghi ở `reports/RESULTS.md` ngày 29/11, lúc sinh phiếu), và đã biết nhãn người gần như toàn `có`. Khi người gần như chỉ
chấm `có`, tỷ lệ khớp gần bằng tỷ lệ máy chấm `có`, nên có thể đoán trước LLM-judge sẽ được chọn. Lý do đổi quy tắc là κ
không có ý nghĩa khi nhãn người chỉ có một giá trị, không phải để chọn một chỉ số cụ thể. Bảng so từng câu giữa người
và máy chưa được tính (lệnh `agree` chưa tới bước so với máy) trước khi ghi quy tắc này và trước khi chốt v1.2.

**Hệ quả cho H7c (C3 bám nguồn hơn C2):** nếu người thấy cả C2 lẫn C3 gần như luôn bám nguồn, phần chênh C3 − C2 theo chỉ
số tự động có thể chủ yếu đến từ việc máy báo nhầm khác nhau giữa hai điều kiện. Kết quả H7c phải được viết kèm tỷ lệ
`có` của người theo điều kiện (`human_supported_share`, nhóm C2 và C3) và tỷ lệ báo nhầm của chỉ số chính.

## 5. Phân xử

Người 1 và Người 2 phân xử ngày 29/11/2026, trên tệp `d_grounding_dev_adjudication.csv` của commit 1741612
(rubric v1). Người 3 không quyết nhãn nào, đúng như dự kiến. Tệp trả về lưu lúc 22:30, SHA-256
`5d7ecf9e68ac067033c3702bbeffe348c38d7c0ebbec7b2c0c4cca068b8f3630`, bản gốc giữ nguyên byte ở
`d_submissions/d_grounding_dev_adjudication.csv`; chỉ cột `final` và `note_final` thay đổi, đủ 22 dòng. (Lần chạy
`agree` đầu tiên sau khi nhận đã xoá `note_final`, do lỗi chỉ giữ lại `final`. Lỗi đã sửa, có test, và tệp được khôi
phục từ bản gốc trước khi tính kết quả ở mục 6.)

**Đính chính (29/11/2026):** bản trước của biên bản này và hai commit 4b3c07f, 2e224fe ghi là buổi phân xử có cả ba
người quyết. Ghi như vậy là nhầm: Người 3 đã đính chính rằng mình không quyết nhãn nào. Nhãn cuối của 22 câu do Người
1 và Người 2 quyết.

**Cách đã thống nhất (thành rubric v1.2):** câu chỉ dẫn cách trình bày đáp án có nội dung để kiểm; `có` nếu tài liệu
nêu đúng chỉ dẫn đó hoặc có đáp án đúng dạng đó, `không` nếu không. Câu cắt dở chấm phần có trong câu.

| Lý do (theo `note_final`) | Câu | `final` |
|---|---|---|
| Chỉ dẫn trùng nguyên văn hoặc đúng dạng đáp án trong tài liệu | g001, g006, g008, g012, g014, g037, g045, g047, g049, g081, g095, g098 | `có` |
| Dạng (a ± √b)/c có trong đáp án bài giải phương trình bậc hai | g003, g018, g020, g071 | `có` |
| Đáp án trong tài liệu là phân số hoặc dạng rút gọn | g029, g052, g075 | `có` |
| Câu cắt dở, là dữ kiện đề; có bài cùng dạng (trung điểm) | g027 | `có` |
| Dạng ± √(giá trị)/mẫu (không có số hạng a) không có trong tài liệu | g036 | `không` |
| Tài liệu chỉ làm tròn 4 chữ số, câu đòi 2 | g089 | `không` |

Nhãn cuối của 100 câu: 96 `có`, 2 `không`, 2 `–`.

## 6. Kết quả so với máy (rubric v1.2)

Chạy `agree` sau commit 4b3c07f (v1.2). Tính trên 98 câu (bỏ 2 câu `–`): người chấm 96 `có`, 2 `không`.

| Chỉ số | κ | Tỷ lệ khớp | Báo nhầm (máy `không`, người `có`; n = 96) | Bỏ sót (máy `có`, người `không`; n = 2) |
|---|---:|---:|---:|---:|
| NLI | 0,01 | 0,60 | 0,40 | 1/2 (bắt được g036) |
| LLM-judge | −0,04 | 0,71 | 0,27 | 2/2 |

**Chọn:** chỉ có 2 câu `không` (dưới 10), nên so tỷ lệ khớp: judge 0,714 > NLI 0,602 + 0,02, vậy
**`grounding_primary` = judge** (`reports/tables/d_grounding_primary.json`). Đã sửa `configs/llm_eval.yaml` cùng ngày.

**Theo điều kiện.** Khoảng 95% bootstrap 2.000 lần theo bản ghi trong từng điều kiện (34 bản ghi mỗi điều kiện, mỗi
bản ghi tối đa 2 câu), `data_seed`.

| | Người `có` | NLI `có` | judge `có` | NLI báo nhầm | judge báo nhầm |
|---|---:|---:|---:|---:|---:|
| C2 (n = 50) | 0,98 | 0,44 | 0,80 | 0,55 | 0,20 |
| C3 (n = 48) | 0,98 | 0,77 | 0,67 | 0,23 | 0,34 |
| C3 − C2 | 0,00 | +0,33 [+0,15; +0,50] | −0,13 [−0,30; +0,04] | −0,32 [−0,49; −0,14] | +0,14 [−0,05; +0,31] |

**Nhận xét:**
1. Cả hai chỉ số đều xa người: κ xấp xỉ 0, và máy chấm `không` ở 27–40% số câu người thấy có căn cứ. Độ nhạy (bắt
   được câu không có căn cứ) không đo được, vì chỉ có 2 câu như vậy.
2. Tỷ lệ báo nhầm phụ thuộc điều kiện, và hai chỉ số lệch theo hai hướng ngược nhau. Người thấy C2 và C3 bám nguồn như
   nhau (0,98 và 0,98). NLI cho C3 cao hơn C2 0,33, khoảng không chứa 0. Judge cho C3 thấp hơn C2 0,13, khoảng có chứa
   0. Giả thuyết, chưa kiểm: C3 dùng lại câu chữ của template nhiều hơn (P3-03, `copied_exercise`), nên NLI dễ thấy
   entailment hơn.
3. Hệ quả cho H7c (C3 bám nguồn hơn C2): trên `dev`, riêng sai lệch của judge đã có thể làm C3 − C2 thấp đi khoảng
   0,13, ngược hướng H7c; với NLI thì cao lên khoảng 0,33, thuận hướng H7c. Không chỉ số tự động nào đo H7c đáng tin
   trên dữ liệu này. Cách xử lý H7c phải chốt trước khi chạy `eval` (28/12); xem `lmsrag/data/cards/human_eval.md`,
   mục 5.
4. Đã chốt (29/11, trước lần chạy `eval`): Người 3 chọn kiểm định H7c bằng `grounding_judge`, cùng họ Holm với H7a và
   H7b. Khi báo cáo, kết quả đặt cạnh nhãn người và tỷ lệ judge báo nhầm theo điều kiện ở bảng trên. Phương án đầy đủ ở
   `prereg/hypotheses.md`, mục H7.
