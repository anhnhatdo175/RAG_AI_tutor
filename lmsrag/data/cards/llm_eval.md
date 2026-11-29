# Đánh giá thành phần LLM: ba điều kiện (P3-03)

Bản ngày 29/11/2026. Mã ở `lmsrag/llm_eval/` (`contexts.py`, `retrieval_runs.py`, `run.py`, `scoring.py`, `kaggle.py`), tham số ở mục `run` của `configs/llm_eval.yaml`, notebook ở `notebooks/kaggle/llm_eval.ipynb`.

## 1. Ba điều kiện

| Điều kiện | Tài liệu trong prompt | Hồ sơ người học | Mức khó mục tiêu và bài tham chiếu |
| --- | --- | --- | --- |
| C1 · LLM thuần | Không có (`reference_material: none`, prompt ghi "No reference material") | Rỗng | Quy tắc theo mức, không có bài tham chiếu |
| C2 · RAG truyền thống + LLM | Top-5 của `bge_ce` (P2-02) | Rỗng | Quy tắc theo mức, không có bài tham chiếu |
| C3 · Hệ đề xuất | Top-5 của `adaptive_ltr` (P2-06) | Hồ sơ của yêu cầu | Chọn bài theo ZPD (P2-07) |

Giữ cố định cho cả ba: cùng yêu cầu, cùng kỹ năng mục tiêu, cùng khung prompt sinh bài mới của `LLMGenerator`, `qwen3:8b` qua Ollama với `think: false`, temperature 0,7, top_p 0,9, `num_ctx` 4.096, `num_predict` 512, seed {0; 1; 2; 3; 4} đặt trong `options` của Ollama.

## 2. Quyết định thiết kế

1. **Cả hai chế độ đều sinh bài mới** (`allow_new_task_generation`), giống `/generate` của dịch vụ. Chỉ khi có bài sinh ra kèm `answer_key` thì mới đo được đáp án đúng, sao chép, trùng lặp và lộ đáp án. Với Socratic, mô hình sinh bài cùng câu hỏi đầu tiên, rồi trả lời từng lượt trong 3 lượt kịch bản của học sinh qua `socratic.build_reply_prompt`. Prompt trả lời được biết đáp án nhưng bị cấm nói ra.
2. **Quy tắc theo mức (C1, C2):** mức khó mục tiêu là trung vị `difficulty` của các worked example thuộc kỹ năng ở `target_level` của yêu cầu, lấy mức gần nhất nếu mức đó trống. Quy tắc này không dùng mô hình người học.
3. **Chọn bài theo ZPD (C3):** chọn bài trong ngân hàng của kỹ năng có p̂ gần 0,7 nhất, với p̂ = sigmoid(logit M − logit(1 − e)) như `retrieval/ltr.py`, trong đó e là `p_correct_hist`, hoặc 1 − `difficulty` nếu thiếu. Học sinh mô phỏng của P3-02 không có lịch sử, nên phần CF của P2-07 không có gì để dùng; mastery của yêu cầu chính là toàn bộ hồ sơ. Chunk của chính bài được chọn bị loại khỏi tài liệu, để mô hình không chép lại.
4. **Truy xuất:** 360 yêu cầu được đổi thành bảng truy vấn dạng gold (cùng câu `TEMPLATE`), để `bge_ce` và `adaptive_ltr` chạy đúng như trong đánh giá truy xuất. Run `adaptive_ltr` dùng `ltr.top_run`, tức cùng quy tắc phá hòa điểm mà P2-06 chọn trên validation (`ltr.template_order`: mỗi template Khan một chunk, rồi mới đến chunk thứ hai của một template). Sau Mốc B chỉ cần thay `models/b3_ltr.txt` bằng mô hình chốt của P2-06.
5. **Sửa generator cho C1 và C2:** khi hồ sơ rỗng, `personalization_basis` phải là `[]`. Khi `reference_material: none`, `supporting_doc_ids` phải là `[]` và `grounded` phải là false. Dịch vụ không đặt `reference_material`, nên vẫn bắt buộc có trích dẫn và có hồ sơ như cũ.
6. **Bộ giải độc lập và judge:** `llama3.1:8b`, khác họ với Qwen và vừa GPU T4. Bộ giải chạy 5 lần (seed 0–4, temperature 0,7, `num_predict` 768) và lấy đa số tuyệt đối. Bộ giải viết lời giải tự do và kết thúc bằng dòng `FINAL ANSWER: …`, không dùng JSON có ràng buộc (lý do ở mục 4, lần chạy thử 1). Judge chạy với temperature 0. Lần chạy thử 20 yêu cầu sẽ quyết định có đổi sang mô hình lớn hơn hay không (xem mục 4).
7. **Đáp án đúng cho H7 (`task_correct`):** bằng 1 khi có bài và `answer_key` khớp SymPy hoặc khớp đa số của bộ giải. Bằng 0 khi sinh lỗi, khi `insufficient_context`, hoặc khi không có đa số. Nhờ vậy một điều kiện không thể được lợi nhờ bỏ qua yêu cầu khó. Tỷ lệ có điều kiện (`answer_correct`, chỉ tính trên bài đã sinh) và tỷ lệ không có đa số (`no_majority`) được báo cáo riêng.
8. **Bám nguồn:** các câu của đề và hints được đo bằng NLI (`cross-encoder/nli-deberta-v3-base`, entailment lớn nhất trên các chunk ≥ 0,5) và bằng LLM-judge. Chỉ số chính (`grounding_primary`) là cách khớp hơn với 100 nhãn người của P3-04, và phải chốt trước khi chạy tập `eval`. C1 ghi "không áp dụng".

## 3. Bản nháp H7 (gửi Người 2 trước 22/12)

| Mã | Giả thuyết | Dữ liệu, chỉ số | Tiêu chí kết luận | Họ Holm |
| --- | --- | --- | --- | --- |
| H7a | Hệ đề xuất (C3) sinh bài có đáp án đúng nhiều hơn RAG truyền thống + LLM (C2) | 300 yêu cầu `eval` của P3-02; `task_correct`, mỗi yêu cầu lấy trung bình 5 seed | Bootstrap ghép cặp theo yêu cầu (2.000 lần, seed 2026): chênh lệch C3 − C2 > 0 và p hai phía sau hiệu chỉnh Holm < 0,05 | LLM |
| H7b | C3 sinh bài có đáp án đúng nhiều hơn LLM thuần (C1) | như H7a, C3 − C1 | như H7a | LLM |
| H7c | C3 bám nguồn hơn C2 | 300 yêu cầu `eval`; tỷ lệ câu được chunk hỗ trợ theo chỉ số bám nguồn chính (chốt sau P3-04, trước khi chạy `eval`) | như H7a, C3 − C2 | LLM |

Họ LLM gồm đúng ba so sánh trên. Mọi chỉ số khác (JSON hợp lệ, sao chép, trùng lặp, độ phủ kỹ năng, lộ đáp án, độ trễ, token) chỉ dùng để mô tả. Ngân sách đo ở lần chạy thử 4 (một server Ollama mỗi GPU, hàng chờ chung): khoảng 15,7 giây GPU mỗi bản ghi, nên 5 seed × 300 yêu cầu × 3 điều kiện cần khoảng 20 giờ, trong hạn mức 30 giờ/tuần. Kế hoạch là chạy đủ, chia 3 phiên (seed {0, 1}, {2, 3}, {4}). Phương án dự phòng ghi trước, chỉ dùng nếu lỗi phiên làm thiếu giờ GPU: 5 seed trên 100 yêu cầu (chọn theo `data_seed`), 1 seed trên 200 yêu cầu còn lại. Khi đó giá trị của mỗi yêu cầu là trung bình các seed hiện có. Báo cáo kèm, như phân tích mô tả ngoài họ Holm: kết quả trên 228 yêu cầu `eval` mà kỹ năng có nhiều hơn một template (xem mục 4).

## 4. Việc còn mở

- [x] Corpus v2 và `interactions_junyi2015.parquet` đã có trong `lmsrag/artifacts/v2/` (29/11). `models/b3_ltr.txt` được train lại bằng `python -m lmsrag.retrieval.ltr` trong container Linux, vì Windows Application Control chặn DLL parquet của pyarrow. Kết quả trùng từng số với `reports/tables/b3_ltr_validation.csv` đã commit (`ltr_all` NDCG@5 0,6120).
- [x] Truy xuất cho 360 yêu cầu (29/11, corpus sha256 `6892bfd8034399fc`). `adaptive_ltr` chạy trong 27 giây. `bge_ce` chạy trên CPU trong container hết 674 giây. Giá trị `seconds_per_query` trong manifest là thời gian của cả lô chia cho số truy vấn, gồm cả lần mã hóa toàn kho, nên không phải độ trễ trực tuyến của một truy vấn; độ trễ trực tuyến lấy từ benchmark của P3-05.
- [x] Hòa điểm của `adaptive_ltr` (29/11). Run đầu tiên xếp hòa điểm theo `chunk_id`: 124/360 yêu cầu có cả 5 chunk đầu cùng một điểm, và top 5 trung bình chỉ có 1,57 template, nghĩa là C3 nhận các biến thể gần như giống nhau của một bài. Người 2 đo trên validation (PR #27, `reports/tables/b3_ltr_ties.csv`) và chọn quy tắc mỗi template một chunk trước (`ltr.template_order`), giữ nguyên mô hình. Đã chạy lại run C3 theo quy tắc này. Top 5 giờ trung bình có 3,30 template (C2 `bge_ce`: 2,39) và đạt số template tối đa mà kho có ở cả 360/360 yêu cầu. 84/360 yêu cầu giữ nguyên top 5; trung bình 3,02 trên 5 chunk trùng với run cũ.
- Hạn chế ghi vào H7: 78/360 yêu cầu (13 kỹ năng; 72 trong `eval`, 6 trong `dev`) chỉ có một template worked example trong kho, nên C3 ở đó vẫn nhận 5 biến thể của cùng một bài. Khi viết kết quả H7 cần báo thêm kết quả trên 228 yêu cầu `eval` còn lại, như một phân tích mô tả, không tính vào họ Holm.
- [x] Chạy thử phần nối trên máy (29/11), không lấy số liệu: `qwen3:4b` trên RTX 3050 Ti, 2 yêu cầu `dev` (phương trình bậc hai, practice và socratic) × C1–C3 × seed 0. Chạy đủ `generate` → `solve` → `judge` → `models` (NLI và BGE trên CPU trong container) → `scoring`. Những gì lộ ra và đã sửa:
    - Bài có nhiều đáp án (hai nghiệm) được viết thành `x = 1, x = 3/2`, `1/2, 1` hoặc `a \pm b`. Trước đây bộ so sánh chỉ khớp khi hai chuỗi giống hệt nhau. Giờ `answer_check.answer_values` tách các giá trị và so như tập hợp; phát hiện lộ đáp án chỉ tính khi tutor nói đủ mọi giá trị. Prompt cũng dặn dùng `exact` và liệt kê các giá trị, cách nhau bằng dấu phẩy.
    - C3 socratic hỏng cả 3 lần do JSON bị cắt đúng ở 512 token (`num_predict`). Mỗi bản ghi giờ ghi `done_reason` của Ollama, và bước chấm có chỉ số `truncated`. Lần chạy thử trên Kaggle với `qwen3:8b` sẽ cho biết có cần nâng `num_predict` trước khi chốt `prompt-v1` không.
    - Bộ giải độc lập bắt được một đáp án sai: bài C3 có `answer_key` = (3 ± √5)/4, trong khi nghiệm đúng là {1/2, 1}, và cả 5 lần giải đều ra {1/2, 1}.
    - Luật `SkillMapper` không nhận ra kỹ năng phương trình bậc hai trong khi judge nói có, nên `skill_covered` để trống.
    - Mỗi yêu cầu mất 40–120 giây, chạy tuần tự. Đã thêm `--workers` (gọi Ollama song song, notebook đặt `OLLAMA_NUM_PARALLEL=4`).
- [x] Lần chạy thử 1 trên Kaggle (29/11): 20 yêu cầu `dev` × C1–C3 × seed 0, GPU T4 x2, `--workers 4`. Notebook chạy hết 1.777 giây: cài đặt khoảng 150 giây, `generate` 747 giây (60 bản ghi, kể cả các lượt Socratic), `solve` 722 giây, `judge` 83 giây, `models` 59 giây. Trung bình khoảng 27 giây GPU cho mỗi bản ghi (yêu cầu × điều kiện × seed), tức khoảng 34 giờ cho 4.500 bản ghi của tập `eval`. Hàng đợi GPU T4 x2 mất gần một giờ trước khi chạy. Không lần sinh nào bị cắt ở 512 token. Chấm điểm cho thấy cách đo đáp án đúng chưa dùng được, vì ba lỗi:
    - Bộ giải dùng JSON có ràng buộc. `llama3.1:8b` làm mất ký tự đầu của `final_answer` (`/2` thay cho `1/2`, `}85`), và `\frac` trong JSON bị đọc thành ký tự form feed. Kết quả là 55–64% bài không có đa số. Ngoài ra 29/255 lần giải bị cắt ở 384 token. Đã sửa: bộ giải viết văn bản tự do có dòng `FINAL ANSWER:`, `num_predict` 768.
    - Bộ so sánh chưa nhận `\frac{…\sqrt{…}}{…}`, `87.5%` ≡ `87.5` ≡ `0.875`, `(2, -1)` ≡ `2, -1`, tập `{…}`, hay chuỗi biến đổi kết thúc bằng kết quả. Đã sửa và thêm test.
    - Generator: C1 trả `insufficient_context` ở 6/20 yêu cầu vì schema vẫn cho phép. `answer_key` có lúc chứa cả lời giải, công thức chưa rút gọn hoặc chữ ("One rational solution"), và `qwen3:8b` vẫn sai khóa, ví dụ (−8 ± √32)/4 cho 2x² + 8x + 6 = 0. Đã sửa: khi `reference_material: none`, chỉ cho `status: ok`; prompt yêu cầu tự giải và thế lại để kiểm tra, `answer_key` chỉ chứa kết quả rút gọn, và bài phải hỏi một giá trị chấm tự động được.

    Chấm lại dữ liệu lần 1 bằng bộ so sánh mới (đầu ra bộ giải vẫn hỏng): `task_correct` C1 0,05, C2 0,30, C3 0,35. Đây chưa phải số liệu.
- [x] Lần chạy thử 2 trên Kaggle (29/11), cùng 20 yêu cầu và các chỗ sửa trên. Notebook chạy hết 1.811 giây: `generate` 833 giây, `solve` 663 giây (bộ giải viết tự do nhanh hơn JSON), `judge` 78 giây, `models` 70 giây. Trung bình vẫn khoảng 27 giây GPU mỗi bản ghi. Hàng đợi GPU mất khoảng 1,5 giờ. Kết quả trên `dev` (chưa phải số liệu, 20 yêu cầu × 1 seed):

    | Chỉ số | C1 | C2 | C3 |
    | --- | --- | --- | --- |
    | `task_correct` | 0,55 | 0,70 | 0,60 |
    | `answer_correct` (trên bài đã sinh) | 0,58 | 0,78 | 0,63 |
    | `no_majority` | 0,11 | 0,00 | 0,05 |
    | `has_task` | 0,95 | 0,90 | 0,95 |
    | `insufficient_context` | 0,00 | 0,00 | 0,00 |
    | `copied` | – | 0,33 | 0,63 |
    | `leaked` (Socratic) | 0,11 | 0,13 | 0,00 |
    | `truncated` | 0,00 | 0,00 | 0,05 |

    `no_majority` giảm từ 0,55–0,64 xuống 0–0,11, nên giờ `task_correct` đo được. Đọc từng bài sai: phần lớn là khóa sai thật của `qwen3:8b` trong khi cả 5 lần giải đều thống nhất. Ví dụ: trung điểm của (2, 5) và (8, −3) có khóa (5, 4), đúng là (5, 1); 3/4 − 1/6 + 1/2 có khóa 1,333, đúng là 13/12. Sau lần 2 đã sửa thêm hai chỗ:
    - Bộ so sánh đọc hỗn số (`6\dfrac{1}{4}` và `6 1/4` bằng 25/4; trước đây `6\dfrac{1}{4}` bị đọc thành 6 × 1/4).
    - C1 phải thử lại nhiều (`retry_count` 0,70), phần lớn do "numeric task answer_key must be numeric": khóa phân số như `7/12` bị loại vì bộ chấm `numeric` của dịch vụ dùng `float()`, và khi sửa thì mô hình đổi sang số thập phân làm tròn rồi tính sai. Prompt giờ dặn dùng `numeric` chỉ cho số nguyên hoặc số thập phân hữu hạn, dùng `exact` với `a/b` tối giản cho phân số, và chỉ hỏi một kết quả (bài "đổi 3/8 ra số thập phân rồi ra phần trăm" có hai đáp án).
- Còn mở, chỉnh trên `dev` trước `prompt-v1`:
    - [x] C3 sao chép nhiều (`copied` 0,63, C2 0,33). Đã xem (29/11): `copied` chỉ so với các chunk truy xuất. Mọi bài C2/C3 bị tính `copied` ở lần 2 và lần 3 đều chỉ trùng phần câu chữ của template Khan, còn số đã đổi: "express your answer as an ordered pair, $(x, y)$", công thức nghiệm `\dfrac{-b \pm \sqrt{b^2-4ac}}{2a}` (bộ tách token cắt thành khoảng 21 token), các macro màu `\blue{}`. ROUGE-L chỉ 0,16–0,51, và không đoạn trùng nào chứa quá một số. Vì vậy thêm chỉ số mô tả `copied_exercise`: đoạn trùng từ 12 token trở lên **và có ít nhất 2 số** (số liệu của bài nguồn), hoặc ROUGE-L ≥ 0,8. Ở cả lần 2 và lần 3, `copied_exercise` = 0 cho cả C2 và C3. `copied` giữ đúng như định nghĩa ghi trước ở P3-02, vì cả hai chỉ dùng để mô tả, không thuộc họ Holm. Khi viết kết quả cần báo cả hai và giải thích chỗ khác nhau. C3 có `copied` cao hơn vì chunk của nó cùng template với bài tham chiếu ZPD.
    - [x] Lượt trả lời Socratic còn lộ đáp án ở C1 và C2. Đã xem (29/11): cả 6 lần "lộ" ở lần 2–4 đều là báo nhầm. Gia sư chỉ nhắc lại số đã cho trong đề, như "đổi phân số 3/8 sang số thập phân", trong khi 3/8 bằng đúng khóa `0.375, 37.5%`; với bài "đổi 0,625 ra phần trăm" thì 0,625 bằng 62,5%. Bài đổi đơn vị luôn có đáp án bằng giá trị cho trong đề. `socratic_answer_leakage` giờ nhận thêm đề bài (`given`), và giá trị đã viết trong đề không còn bị tính là lộ. Chấm lại lần 4: `leaked` = 0 ở cả C1, C2, C3. Bộ phát hiện vẫn bắt được trường hợp gia sư nói thẳng "0.375, tức 37.5%" (có test).
    - 1–2 lần sinh hỏng mỗi điều kiện sau 3 lần thử (`supporting_doc_ids` trỏ sai tài liệu, JSON bị cắt ở 512 token). Đã xem (29/11): mọi lần C2/C3 hỏng hoặc từ chối ở lần 2 và lần 3 đều thuộc chế độ Socratic. Cả 8 lời gọi trích sai tài liệu đều ghi ID tài liệu gốc thiếu hậu tố chunk (`khan:…:0:111` thay cho `khan:…:0:111#0`). Một lần khác hỏng vì có nhiều câu hỏi gợi mở hơn `max_steps`. Đã sửa ngay trong schema (Ollama ép theo grammar): `supporting_doc_ids` chỉ được lấy từ các ID chunk đã cung cấp, `follow_up_questions` có tối đa `max_steps − 1` phần tử. Dịch vụ dùng chung generator nên cũng được hai ràng buộc này; `test_service.py` vẫn 49 passed trong image dịch vụ. Còn 3/20 lần C2 Socratic từ chối (`insufficient_context`) ở lần 3: tài liệu của chúng là bài "Describe the solutions" (chọn đáp án, không chấm tự động được) hoặc bài MATH, và mô hình chọn từ chối thay vì sinh bài mới. Chưa sửa, cần xem lại sau lần chạy kế tiếp.
    - Hai chỗ sửa prompt sau lần 2 (phân số, một kết quả) chưa chạy lại trên Kaggle.
- Ngân sách GPU cho `eval`: khoảng 27 giây mỗi bản ghi, nên 4.500 bản ghi (300 × 3 × 5) cần khoảng 34 giờ, nhiều hơn hạn mức 30 giờ/tuần của một tài khoản. Tuần 28–31/12 nằm trong một tuần hạn mức. Có hai hướng: (1) phương án dự phòng đã ghi ở mục 3 (2.100 bản ghi, khoảng 16 giờ); (2) dùng cả hai GPU T4, mỗi GPU một tiến trình Ollama.
- [x] Đo hướng (2) trên `dev` (29/11, lần chạy thử 3, cùng 20 yêu cầu × C1–C3 × seed 0). Notebook đặt `OLLAMA_PER_GPU = True`: mỗi GPU một `ollama serve` (`CUDA_VISIBLE_DEVICES`, cổng 11434 và 11435), 4 lời gọi song song mỗi server. `run.py --ollama` nhận hai URL, và `OllamaPool` gửi mỗi lời gọi tới server đang ít việc nhất. Lời gọi chia khá đều: `generate` 68/74, `solve` 122/148, `judge` 56/65.

    | Bước | Lần 2: 1 server, 4 luồng | Lần 3: 2 server, 8 luồng | Nhanh hơn |
    | --- | --- | --- | --- |
    | `generate` | 833 s; 273 token prompt/s, 37,9 token ra/s | 492 s; 409 token prompt/s, 52,8 token ra/s | 1,69× theo thời gian, 1,50× theo token prompt |
    | `solve` | 663 s; 66,9 token ra/s | 441 s; 99,2 token ra/s | 1,50× theo thời gian, 1,48× theo token |
    | `judge` | 78 s | 47 s | 1,66× |
    | `models` (torch) | 70 s | 61 s | – |

    Số lời gọi của hai lần khác nhau (`generate` 164 và 142), vì lần 3 có thêm hai chỗ sửa prompt làm giảm số lần thử lại, nên so theo token công bằng hơn so theo giây. `gpu_util.csv` (lấy mẫu 15 giây) cho thấy cả hai GPU đều chạy. Ở `solve` mỗi GPU bận trung bình 82–91%, nhưng ở `generate` chỉ khoảng 57% và mỗi GPU dùng 7,3 GB trên 15 GB. Vậy vẫn còn chỗ: tăng `WORKERS` của mỗi server lên 6–8, và cho cả ba điều kiện vào chung một hàng chờ, vì hiện mỗi điều kiện chạy lô 20 yêu cầu riêng nên cuối mỗi lô có luồng ngồi không. Tính theo lần 3, mỗi bản ghi cần khoảng 17 giây GPU, nên 4.500 bản ghi của `eval` cần khoảng 22 giờ, vừa hạn mức 30 giờ/tuần. Phiên Kaggle dài tối đa 12 giờ, nên phải chạy ít nhất hai phiên; `run.py` bỏ qua yêu cầu đã có kết quả nên phiên sau chạy tiếp được.
- [x] Lần chạy thử 4 (29/11): vẫn hai server, nhưng có hàng chờ chung cho mọi điều kiện × seed, mỗi server 6 lời gọi song song (12 tất cả), và hai ràng buộc schema mới. Kết quả: `generate` 436 s (lần 3: 492 s), `solve` 387 s (441 s), `judge` 54 s, `models` 67 s. Token đầu ra mỗi giây: `generate` 57,6 (lần 3: 52,8), `solve` 119,9 (99,2). Trung bình 11,6 trên 12 lời gọi chạy cùng lúc (lần 3: 6,8 trên 8), nên hàng chờ chung đã giữ các luồng luôn có việc. Mỗi GPU dùng tối đa 8,5 GB. Ở `solve`, GPU bận trung bình 86–87%, nhưng ở `generate` chỉ 49–56%, dù đã tăng số lời gọi. Khác biệt chính là `generate` dùng JSON có ràng buộc, mà Ollama tính phần ràng buộc grammar trên CPU (máy Kaggle có 4 CPU), còn `solve` viết tự do. Đây là giả thuyết, chưa đo trực tiếp. Mỗi bản ghi giờ cần khoảng 15,7 giây GPU, nên 4.500 bản ghi của `eval` cần khoảng 20 giờ. Notebook giữ `WORKERS = 6`. Chất lượng (chưa phải số liệu): không còn lỗi trích sai ID hay vượt `max_steps`, `json_valid` C2 và C3 đạt 1,00. C2 vẫn có 3/20 lần từ chối, đều ở chế độ Socratic. `task_correct` C1/C2/C3 = 0,70/0,60/0,50.
- Hàng đợi GPU: chế độ chạy nền (Save & Run All) phải chờ 1–1,5 giờ mỗi lần. Phiên tương tác (Draft session trong editor) được cấp GPU sau khoảng 1 phút, nhưng phải để tab mở suốt lúc chạy và tắt phiên khi xong. Chạy thử trên `dev` thì dùng phiên tương tác; lần chạy dài cho `eval` thì dùng chạy nền, vì thời gian chờ chỉ là phần nhỏ so với 10 giờ chạy.
- Chất lượng ở lần 3 (vẫn 20 yêu cầu × 1 seed, chưa phải số liệu): `retry_count` của C1 giảm từ 0,70 xuống 0,10 sau chỗ sửa khóa phân số. `task_correct` C1/C2/C3 = 0,70/0,55/0,50, `no_majority` 0/0/0,05. C2 trả `insufficient_context` 3/20 lần (ở lần 2 là 0), cần xem có phải do câu "chỉ hỏi một kết quả" không.
- [ ] Chỉnh prompt chỉ trên tập `dev`; commit rồi gắn tag `prompt-v1` ngày 20/12.
- [ ] Đo độ chính xác của bộ kiểm tra đáp án và chọn `grounding_primary` bằng nhãn của P3-04.
- [ ] Sau Mốc B: chạy tập `eval` một lần với `final-config`.

Đã thấy khi chạy thử Moodle ngày 28/11 (P3-06): `qwen3:8b` sinh đáp án sai ở 3/3 bài kiểm tra tay. Đáp án đúng vì vậy là chỉ số có rủi ro lớn nhất của H7.
