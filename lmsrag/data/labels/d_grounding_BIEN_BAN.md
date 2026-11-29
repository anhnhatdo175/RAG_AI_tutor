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
| Câu hỏi | `supported`: `có` / `không` / `–` (không có nội dung toán để kiểm). Rubric v1 lúc chấm, v1.1 khi phân xử (mục 4) |
| Người chấm | Người 1: Nhật Anh (`d_grounding_dev_nguoi1.csv`); Người 2: Dương (`d_grounding_dev_nguoi2.csv`); chấm độc lập |
| Phân xử | Hai người chấm cùng điền `final` cho các câu khác nhau; Người 3 không quyết |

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
`không` (g089), và theo v1.1 câu đó là `–`. So với một nhãn gần như hằng số, κ của NLI và của LLM-judge đều xấp xỉ 0,
nên quy tắc ghi trước ("κ cao hơn thắng") không phân biệt được hai chỉ số; kết quả sẽ do một câu quyết định.

**Không làm phiếu bổ sung.** Đã tính lấy thêm khoảng 60 câu `dev`, cân bằng theo bốn ô NLI có/không × judge có/không,
để có đủ câu `không`. Không làm được: tập `dev` (C2, C3, seed 0–1) chỉ còn 34 câu chưa chấm (NLI có và judge có 17;
NLI không, judge có 11; NLI có, judge không 3; cả hai không 3). Hơn nữa, trong chính 100 câu đã chấm, máy đã chấm
`không` nhiều câu (mục dưới) mà người vẫn chấm `có`, nên lấy thêm câu theo nhãn máy nhiều khả năng lại cho toàn `có`.
Câu thật sự không có căn cứ hiếm vì bài sinh ra bám sát dạng bài của chunk.

**Quyết định của Người 3:**
1. Rubric v1.1: câu chỉ dẫn cách trình bày đáp án là `–` (`d_grounding_HUONG_DAN.md`, mục 2). Nhãn đã chấm giữ
   nguyên; hai người phân xử 22 câu theo v1.1.
2. Quy tắc dự phòng, thêm vào quy tắc ghi trước: nếu nhãn cuối có ít hơn 10 câu `không` thì so **tỷ lệ khớp** với người
   thay cho κ; chênh không quá 0,02 thì vẫn giữ NLI (`GROUNDING_MIN_UNSUPPORTED` trong `human_eval.py`). Bảng kết quả
   báo thêm tỷ lệ máy báo nhầm (`false_alarm`: máy `không`, người `có`) và bỏ sót (`miss`: máy `có`, người `không`).
3. Ghi thành kết quả: trong 100 câu ngẫu nhiên của C2 và C3, người chấm gần như không thấy câu nào thiếu căn cứ. Độ nhạy
   của hai chỉ số (bắt được câu bịa hay không) không đo được trên dữ liệu thật.

**Công khai:** khi đặt quy tắc dự phòng, Người 3 đã biết tỷ lệ máy chấm `có` trên 100 câu này (NLI 61%, LLM-judge 74%;
ghi ở `reports/RESULTS.md` ngày 29/11, lúc sinh phiếu), và đã biết nhãn người gần như toàn `có`. Khi người gần như chỉ
chấm `có`, tỷ lệ khớp gần bằng tỷ lệ máy chấm `có`, nên có thể đoán trước LLM-judge sẽ được chọn. Lý do đổi quy tắc là κ
không có ý nghĩa khi nhãn người chỉ có một giá trị, không phải để chọn một chỉ số cụ thể. Chưa ai mở bảng so từng câu
giữa người và máy (tệp khóa chưa mở) trước khi ghi quy tắc này.

**Hệ quả cho H7c (C3 bám nguồn hơn C2):** nếu người thấy cả C2 lẫn C3 gần như luôn bám nguồn, phần chênh C3 − C2 theo chỉ
số tự động có thể chủ yếu đến từ việc máy báo nhầm khác nhau giữa hai điều kiện. Kết quả H7c phải được viết kèm tỷ lệ
`có` của người theo điều kiện (`human_supported_share`, nhóm C2 và C3) và tỷ lệ báo nhầm của chỉ số chính.

## 5. Phân xử

Chưa làm. Tệp `d_grounding_dev_adjudication.csv` có 22 dòng, cột `final` trống.

## 6. Kết quả so với máy

Chưa có; tính khi phân xử xong.
