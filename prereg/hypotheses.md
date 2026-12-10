# Giả thuyết và tiêu chí kết luận

## Gold set

- Gold set đóng băng: `lmsrag/data/gold/gold_v1.csv`, SHA-256 `78c60f1d4119b6c7031572579b7d491b7cb6b876698b00f65e76b1c0577050a6` (tag `gold-v1`).

## H1–H6 — Truy xuất, dự đoán, xếp hạng, mô phỏng

**Thời điểm ghi (đọc trước khi dùng mục này).** Bảng giả thuyết dưới đây chép nguyên văn từ thẻ P2-10 của tài liệu
"Kế hoạch v2 – Trợ giảng AI cho LMS" của nhóm, lập ngày 16–17/11/2026. Bảng chỉ được đưa vào repo ngày 03/12/2026,
khi các bảng kết quả test đã có: `b3_gold_bootstrap.csv` (H1, H2), `c4_prediction_bootstrap_*.csv` (H3) và
`b4_task_ranking_junyi2015.csv` (trung bình của H4, H5) từ 27/11; `c5_closed_loop_vs_fixed.csv` (H6) từ lần chạy
world final ngày 02/12. Vì vậy mục này không có tag `prereg`, và không được coi là ghi trước trong repo. Bằng chứng
ghi trước duy nhất là tài liệu kế hoạch; cần đối chiếu lịch sử phiên bản của tài liệu đó để xác nhận bảng không đổi
sau ngày lập.

| Mã | Giả thuyết | Dữ liệu, chỉ số | Tiêu chí kết luận | Họ Holm |
| --- | --- | --- | --- | --- |
| H1 | Adaptive RAG mới hơn Traditional RAG | Gold set, NDCG@5 | CI 95% của chênh lệch (bootstrap theo truy vấn) không chứa 0 sau hiệu chỉnh | truy xuất |
| H2 | Adaptive RAG mới hơn Adaptive RAG cũ | Gold set, NDCG@5 | như trên | truy xuất |
| H3a–c | EMA v2 hơn baseline tốt nhất trong BKT, PFA, AFM | Từng bộ log, AUC | CI theo người học không chứa 0 | dự đoán |
| H4 | Hybrid mới hơn CF tốt nhất | Junyi test, NDCG@5 | CI theo người học không chứa 0 | xếp hạng |
| H5 | Hybrid mới hơn CF tốt nhất với người học mới | Junyi test, k ≤ 2, NDCG@5 | như trên | xếp hạng |
| H6 | Chính sách đề xuất trúng ZPD nhiều hơn chính sách độ khó cố định | Mô phỏng, từng quy tắc học | CI theo học sinh không chứa 0 | mô phỏng |

Ghi thêm theo kế hoạch: mã SHA-256 của gold set ở mục trên; các YAML ở tag `final-config` (commit `7a81300`):

| Tệp | SHA-256 |
| --- | --- |
| `configs/data.yaml` | `8139fca08d8c288faebf0918665106c98a1e0836491b44b8a749e23b06f39c6c` |
| `configs/llm_eval.yaml` | `fee63bd8d07ea1e2f8068733b65eca74470d30457bb7be13b7a51f7e2b4575fb` |
| `configs/sim.yaml` | `2c8557e03107e627a2efedb1448ed0ffff0196279ddcde0364fd9e6fa20d8540` |

Mọi so sánh khác trong các bảng chỉ là mô tả, không dùng để kết luận.

### Cách đọc từng giả thuyết trên bảng kết quả

| Mã | Bảng | So sánh dùng để kết luận | Khác với kế hoạch |
| --- | --- | --- | --- |
| H1 | `b3_gold_bootstrap.csv`, `view = runs` | `adaptive_ltr` − `bge_ce`, NDCG@5 (`bge_ce` là Traditional RAG theo `lmsrag/retrieval/pool_runs.py`) | Holm của bảng gộp 10 so sánh (2 chỉ số × 5 cặp) thay vì chỉ H1, H2, nên chặt hơn |
| H2 | như H1 | `adaptive_ltr` − `adaptive_old`, NDCG@5 | như H1 |
| H3a–c | `c4_prediction_bootstrap_<bộ log>.csv` (ASSISTments 2009, 2012, Junyi) | `ema_skill+item` − từng mô hình `bkt`, `pfa`, `afm`, AUC | "Hơn baseline tốt nhất" đọc là hơn cả ba, nên không phải chọn baseline. Holm gộp mọi so sánh trong bảng của từng bộ log |
| H4 | `b4_h4h5_bootstrap_junyi2015.csv`, dòng `H4` | `hybrid_ltr` − CF tốt nhất, NDCG@5, mọi học sinh test | Cách kiểm định chốt ngày 03/12, xem mục dưới |
| H5 | như H4, dòng `H5` | như H4, học sinh cold-start, k ∈ {0, 1, 2} | như H4 |
| H6 | `c5_closed_loop_vs_fixed.csv` | `proposed` − `fixed`, `zpd_hit_rate`, từng quy tắc học `flat`, `info`, `zpd` | Bảng chỉ có p bootstrap; Holm qua ba quy tắc tính khi báo cáo |

### H4, H5: cách kiểm định, chốt ngày 03/12/2026 trước khi chạy lại test

Lần chạy P2-06 (`python -m lmsrag.ranking.tasks --dataset junyi2015 --cold --sample-users 4000`) chỉ ghi trung bình
trên test, chưa có khoảng tin cậy theo người học mà H4, H5 yêu cầu. Người viết mục này đã xem các trung bình đó.
Các quy tắc dưới đây không dùng thêm số nào trên test, và mã ở `lmsrag/ranking/task_bootstrap.py`.

1. **CF tốt nhất** chọn trên validation, bằng NDCG@10 (chỉ số mọi lựa chọn trên validation của P2-06 đã dùng).
   Bước `select` chấm ItemKNN, ALS, BPR trên pha validation của `tasks.py` (huấn luyện trên `history`, ALS và BPR
   với `data_seed`); LightGCN lấy NDCG@10 validation tốt nhất trong lượt chọn số epoch của chính nó
   (`b4_lightgcn_choices_junyi2015.json`). Kết quả (`b4_h4h5_cf_choice_junyi2015.json`): ALS 0,23624, ItemKNN 0,23407,
   LightGCN 0,19751, BPR 0,17058. CF tốt nhất là **ALS**.
2. **Hybrid** là `hybrid_ltr`. Trên Junyi, λ đa dạng hóa chọn trên validation bằng 0, nên `hybrid_ltr_div` trùng nó.
3. **Chạy lại test một lần** với đúng cấu hình P2-06 (cùng mẫu 4.000 người học, cùng LTR, λ và 5 seed) để giữ NDCG
   của từng học sinh. Trung bình NDCG@10 theo mô hình phải khớp `b4_task_ranking_junyi2015.csv`; nếu không khớp thì
   báo lại, không dùng kết quả.
4. **H4:** với mỗi học sinh test, lấy trung bình 5 seed của NDCG@5 cho từng mô hình, rồi lấy hiệu `hybrid_ltr` − ALS.
5. **H5:** học sinh cold-start là 20% học sinh test mà `tasks.py` rút bằng `data_seed`, chỉ giữ k sự kiện history
   đầu. Với mỗi học sinh, lấy trung bình hiệu NDCG@5 (đã lấy trung bình seed) qua các k ∈ {0, 1, 2} mà học sinh có
   bài mục tiêu.
6. **Kiểm định:** 1.000 lần lấy mẫu lại học sinh có hoàn lại (`data_seed`), p hai phía
   `min(1, 2 min(P(d ≤ 0), P(d ≥ 0)))`, Holm qua H4 và H5. Đạt khi hiệu dương và p Holm dưới 0,05, tức CI không chứa
   0 sau hiệu chỉnh. Từng k riêng và
   NDCG@10 ghi thêm trong cùng bảng như mô tả, không vào Holm.

## H7 — Đánh giá thành phần LLM

Phương án Người 3 chọn ngày 29/11/2026, trước lần chạy `eval`. Kiểm định cả ba giả thuyết theo thiết kế P3-03 và dùng LLM-judge cho H7c, theo kết quả đối chiếu grounding trên `dev`.

| Mã | So sánh | Chỉ số | Cách diễn giải |
| --- | --- | --- | --- |
| H7a | C3 − C2 | `task_correct` | Kiểm định xác nhận |
| H7b | C3 − C1 | `task_correct` | Kiểm định xác nhận |
| H7c | C3 − C2 | `grounding_judge` | Kiểm định độ bám nguồn theo LLM-judge |

Lấy trung bình qua seed cho mỗi yêu cầu rồi bootstrap ghép cặp theo yêu cầu 2.000 lần (seed 2026). Hiệu chỉnh Holm cho ba giá trị p hai phía của H7a, H7b và H7c. Bảng `reports/tables/d_llm_h7.csv` ghi cỡ mẫu, chênh lệch, khoảng 95% và p hiệu chỉnh. Mỗi giả thuyết đạt tiêu chí khi chênh lệch dương và p hiệu chỉnh dưới 0,05. Nếu bộ kiểm tra đáp án khớp nhãn người dưới 0,85 trên phiếu `difficulty`, báo kèm giới hạn đó khi diễn giải H7a và H7b.

Diễn giải H7c theo chỉ số LLM-judge. Trong phiếu `grounding` trên `dev`, cả hai điều kiện có khoảng 0,98 câu được người chấm xác nhận có căn cứ (C2: 49/50, C3: 47/48). Judge báo nhầm 0,20 ở C2 và 0,34 ở C3. Chênh lệch C3 − C2 theo judge là −0,13 [−0,30; +0,04], còn theo NLI là +0,33 [+0,15; +0,50]. Khi báo cáo H7c, đặt kết quả tự động trên `eval` cạnh các số đối chiếu `dev` này, ghi rõ tập của từng nguồn và giới hạn khả năng kết luận về độ bám nguồn thực tế. [Biên bản đối chiếu grounding](../lmsrag/data/labels/d_grounding_BIEN_BAN.md)

## H7 v2 — Đánh giá lại thành phần LLM với mô hình chạy qua OpenRouter (thăm dò)

Người 1 viết ngày 10/12/2026, sau khi đã có kết quả H7, trước bước kiểm tra công cụ đo và trước lượt `eval` của v2.
Đây là lần đánh giá thứ hai, mang tính thăm dò. Kết quả H7 ở mục trên giữ nguyên và vẫn là kết quả báo cáo của
H7a–c. Người viết đã xem kết quả H7 trên `eval`, lượt chạy lại C3 với `adaptive_old` và một lượt thử chính cấu hình
v2 trên `dev` (20 yêu cầu, seed 0). Người viết chưa xem số nào của v2 trên `eval`. Người 3, người chọn phương án H7,
xem lại mục này trước khi kết quả v2 được đưa vào báo cáo.

### Thay đổi so với H7

Cấu hình nằm ở `configs/llm_eval_v2.yaml`. Bản ghi lưu ở `lmsrag/artifacts/v2/llm_runs_v2/`, bảng lưu ở
`reports/tables/llm_v2/`, nên không ghi đè gì của H7.

| Phần | H7 | v2 |
| --- | --- | --- |
| Generator | `qwen3:8b` qua Ollama | `qwen/qwen3-32b` (DeepInfra fp8 qua OpenRouter), cùng tham số lấy mẫu. Schema JSON ghi trong prompt chứ không ép bằng grammar, vì trên `dev` grammar của nhà cung cấp làm mô hình lặp đến hết giới hạn token. Lần sửa thứ k dùng seed + 1.000k |
| Solver và judge | `llama3.1:8b` | `deepseek/deepseek-v4-flash-0731`, khác họ với generator |
| Kiểm tra đáp án | Đa số của 5 lần giải | Giải một lần, không suy luận, nhiệt độ 0. Nếu đáp án khác đáp án lưu, một lần giải có suy luận quyết định |
| Judge độ bám nguồn | Một lời gọi cho mỗi câu | Một lời gọi cho mọi câu của một bài |
| Truy xuất của C3 | `adaptive_ltr` | `adaptive_old`, phương pháp dịch vụ dùng từ 07/12/2026 |
| Seed | 0–4 | 0 và 1. Hội thoại Socratic chỉ chạy ở seed 0 |

Những phần sau giữ như H7: tập yêu cầu `requests_v1`, ba điều kiện, truy xuất `bge_ce` của C2, quy tắc chọn bài
tham chiếu của C3 và cách tính các chỉ số còn lại.

### Giả thuyết và cách kiểm định

| Mã | So sánh | Chỉ số | Họ hiệu chỉnh Holm |
| --- | --- | --- | --- |
| H7a | C3 − C2 | `task_correct` | H7a–c |
| H7b | C3 − C1 | `task_correct` | H7a–c |
| H7c | C3 − C2 | Độ bám nguồn theo công cụ chính (chọn ở mục dưới) | H7a–c |
| H7d | C3 − C2 | `difficulty_fit` | H7d |
| H7d | C3 − C1 | `difficulty_fit` | H7d |

`difficulty_fit` của một bản ghi tính như sau:

1. Judge chấm độ khó của bài sinh ra theo thang 1–5 của phiếu `difficulty`: cùng câu hỏi, cùng mô tả từng mức như
   hướng dẫn người chấm, viết bằng tiếng Anh.
2. Cùng judge chấm một bài thước đo trong ngân hàng của kỹ năng, đại diện cho độ khó được yêu cầu.
   - C3: bài tham chiếu chọn theo ZPD, cũng là bài có trong prompt.
   - C1 và C2: bài có `difficulty` gần nhất với độ khó mục tiêu mà prompt đưa ra. Prompt không chứa bài này.
3. `difficulty_fit` = 1 − |mức của bài sinh ra − mức của bài thước đo| / 4.
4. Bài sinh lỗi được 0. Nếu judge không trả mức hợp lệ, để trống.

Kiểm định như H7:

- Lấy trung bình qua seed cho mỗi yêu cầu, rồi bootstrap ghép cặp theo yêu cầu 2.000 lần (seed 2026), p hai phía.
- Hiệu chỉnh Holm cho ba giá trị p của H7a–c như H7, và riêng cho hai giá trị p của H7d.
- Đạt khi chênh lệch dương và p hiệu chỉnh dưới 0,05.
- Kết quả ghi ở `reports/tables/llm_v2/d_llm_h7.csv` và `d_llm_h7d.csv`.

Giới hạn khi đọc H7d:

- Bài thước đo của C3 chính là bài tham chiếu trong prompt, nên C3 có thể khớp mức bằng cách bám theo bài đó. Vì
  vậy báo `copied_exercise` cạnh H7d.
- Độ khó yêu cầu của C1 và C2 lấy theo mức mục tiêu, còn của C3 lấy theo quy tắc ZPD. H7d đo độ khớp với độ khó
  mà từng hệ được yêu cầu, không so độ khó tuyệt đối.

Nếu chạm trần chi phí OpenRouter giữa chừng, lượt chạy tiếp từ các bản ghi đã có khi có thêm ngân sách. Mỗi phép so
sánh chỉ dùng các yêu cầu có bản ghi ở cả hai điều kiện, và bảng ghi số yêu cầu đó.

### Kiểm tra công cụ đo trước lượt `eval`

Bước này chạy bằng `python -m lmsrag.llm_eval.instruments` trên các nhãn người đã có. Mô hình và tham số giống lượt
`eval`. Bài và câu dùng ở đây do `qwen3:8b` sinh ra trong H7, không phải do generator v2. Kết quả chỉ dùng cho ba
quyết định dưới đây: không sửa prompt hay tham số theo kết quả này. Kết quả ghi ở
`reports/tables/llm_v2/d_v2_instruments.csv` và `d_v2_instruments.json`.

1. **Kiểm tra đáp án (cho H7a, H7b).**
   - Chạy trên 133 bài có nhãn `answer_ok`: 100 bài của phiếu `d_difficulty_eval` và 33 bài của
     `d_difficulty_eval_c3linear`.
   - Đạt khi độ chính xác so với nhãn cuối của người từ 0,85 trở lên. Nếu dưới 0,85, khi diễn giải H7a và H7b
     báo kèm giới hạn đó, như ở H7.
   - Báo thêm số lần nhận nhầm đáp án sai và số lần bác nhầm đáp án đúng.
2. **Judge độ khó (cho H7d).**
   - Chấm 133 bài trên và 100 bài ngân hàng của phiếu `a3_difficulty`. Như ở lượt `eval`, judge chỉ thấy đề bài.
   - Tính κ có trọng số bậc hai giữa judge và từng người chấm, rồi lấy trung bình hai người. Tính riêng cho bài
     sinh ra và cho bài ngân hàng. Để so sánh: κ giữa hai người là 0,84, 1,00 và 0,89 trên ba phiếu.
   - Nếu cả hai giá trị từ 0,60 trở lên, kiểm định H7d như trên. Nếu không, H7d chỉ báo mô tả, không kết luận đạt
     hay không đạt.
   - Báo thêm Spearman với trung bình hai người, độ lệch trung bình (judge − người) của từng loại bài và số bài
     judge không trả mức hợp lệ.
3. **Công cụ chính cho độ bám nguồn (cho H7c).**
   - Dùng 100 câu của phiếu `d_grounding_dev`, thuộc 68 bài. Bản ghi `dev` của H7 không còn trên máy (chỉ có trên
     Kaggle), nên không có đủ mọi câu của từng bài. Vì vậy mỗi lời gọi gửi các câu có nhãn của cùng một bài (1 hoặc
     2 câu) cùng 5 đoạn nguồn người chấm đã thấy. Các đoạn nguồn được dựng lại từ lượt truy xuất của H7, và khớp
     với phiếu ở cả 100 câu (kiểm ngày 10/12/2026, trước mọi lời gọi). Ở lượt `eval`, mỗi lời gọi chứa mọi câu của
     một bài, khoảng 5 câu (theo lượt thử trên `dev`), nên kết quả này chỉ gần đúng với cách dùng ở `eval`.
   - Thử hai cách hỏi judge: `entailment` (lời hỏi của H7) và `human_v1.2` (hướng dẫn người chấm v1.2). NLI giữ
     kết quả đã có ở H7, vì cùng mô hình và ngưỡng.
   - Như H7, người chấm chỉ có 2 câu "không", nên so bằng độ chính xác trên những câu người chấm "có" hoặc
     "không". Câu judge trả `no_math` hoặc không trả được kết quả tính là không khớp.
   - Chọn công cụ có độ chính xác cao nhất. Nếu nhiều công cụ cách mức cao nhất không quá 0,02, ưu tiên theo thứ
     tự: NLI, judge `entailment`, judge `human_v1.2`.
   - Lượt `eval` dùng cách hỏi judge có độ chính xác cao hơn trong hai cách. Nếu hai cách cách nhau không quá 0,02,
     giữ `entailment`.
   - Ghi hai lựa chọn này vào `configs/llm_eval_v2.yaml` trước khi chạy `eval`.

Kết quả kiểm tra, chạy ngày 10/12/2026 trước lượt `eval` (`d_v2_instruments.json`, chi phí 0,015 USD):

- Kiểm tra đáp án đạt 0,932 trên 133 bài, không nhận nhầm lần nào, bác nhầm 9 lần. Tiêu chí 0,85 đạt. Bộ kiểm tra
  của H7 đạt 0,887 trên cùng các bài.
- Judge độ khó có κ 0,651 trên bài sinh ra và 0,722 trên bài ngân hàng. Cả hai từ 0,60 trở lên, nên H7d được kiểm
  định. Judge chấm thấp hơn trung bình hai người 0,35 mức ở bài sinh ra và 0,39 mức ở bài ngân hàng.
- Độ chính xác về độ bám nguồn trên 98 câu: judge `human_v1.2` 0,796, NLI 0,602, judge `entailment` 0,102 (cách hỏi
  này báo "không có căn cứ" ở 92% số câu người chấm xác nhận có căn cứ). Công cụ chính là judge với cách hỏi
  `human_v1.2`.
