# Đánh giá thành phần LLM: ba điều kiện (P3-03)

Bản ngày 29/11/2026. Mã ở `lmsrag/llm_eval/` (`contexts.py`, `retrieval_runs.py`, `run.py`, `scoring.py`, `kaggle.py`), tham số ở mục `run` của `configs/llm_eval.yaml`, notebook ở `notebooks/kaggle/llm_eval.ipynb`.

## 1. Ba điều kiện

| Điều kiện | Tài liệu trong prompt | Hồ sơ người học | Mức khó mục tiêu và bài tham chiếu |
| --- | --- | --- | --- |
| C1 · LLM thuần | Không có (`reference_material: none`, prompt ghi "No reference material") | Rỗng | Quy tắc theo mức, không có bài tham chiếu |
| C2 · RAG truyền thống + LLM | Top-5 của `bge_ce` (P2-02) | Rỗng | Quy tắc theo mức, không có bài tham chiếu |
| C3 · Hệ đề xuất | Top-5 của `adaptive_ltr` (P2-06) | Hồ sơ của yêu cầu | Chọn bài theo ZPD (P2-07) |

Giữ cố định cho cả ba: cùng yêu cầu, cùng kỹ năng mục tiêu, cùng khung prompt sinh bài mới của `LLMGenerator`, `qwen3:8b` qua Ollama với `think: false`, temperature 0,7, top_p 0,9, `num_ctx` 4.096, `num_predict` 768, seed {0; 1; 2; 3; 4} đặt trong `options` của Ollama. Bài mới có trường `working` (lời giải từng bước) đứng ngay trước `answer_key` trong schema, để mô hình giải xong rồi mới ghi khóa; `working` là dữ liệu riêng, generator chuyển nó ra `private_working`, và dịch vụ không gửi nó cho học sinh.

## 2. Quyết định thiết kế

1. **Cả hai chế độ đều sinh bài mới** (`allow_new_task_generation`), giống `/generate` của dịch vụ. Chỉ khi có bài sinh ra kèm `answer_key` thì mới đo được đáp án đúng, sao chép, trùng lặp và lộ đáp án. Với Socratic, mô hình sinh bài cùng câu hỏi đầu tiên, rồi trả lời từng lượt trong 3 lượt kịch bản của học sinh qua `socratic.build_reply_prompt`. Prompt trả lời được biết đáp án nhưng bị cấm nói ra. Từ 10/12/2026, `/tutor` của dịch vụ dùng một biến thể chưa đánh giá trong H7: mô hình đánh giá bước của học sinh trước (`step_correct`, `judge_step=True`) rồi mới trả lời. Từ 12/12/2026, biến thể này chấm bước theo bài toán chứ không theo câu vừa hỏi, và khi tin nhắn có phương trình kiểm tra được thì kết quả thay đáp án vào phương trình (`layer6_feedback/step_check.py`, trường `checked_step`) quyết định đúng/sai thay cho mô hình. Prompt và schema của lần đánh giá giữ nguyên. Lượt "làm đúng một bước trung gian" của H7 là câu viết sẵn không có phép tính, nên H7 không đo được việc chấm bước làm tắt.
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
| H7c | C3 bám nguồn hơn C2 | 300 yêu cầu `eval`; tỷ lệ câu được chunk hỗ trợ theo chỉ số bám nguồn chính: `grounding_judge` (chốt ở P3-04 ngày 29/11, trước khi chạy `eval`; [phương án H7](../../../prereg/hypotheses.md)) | như H7a, C3 − C2 | LLM |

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
- [x] Lần chạy thử 5 (29/11): 20 yêu cầu `dev` × C1–C3 × **2 seed** (120 bản ghi), có thêm chỗ sửa prompt C2 và bộ phát hiện lộ đáp án mới. Thời gian: `generate` 681 s (5,7 s mỗi bản ghi), `solve` 786 s, `judge` 80 s, `models` 75 s. Kết quả (chưa phải số liệu): `has_task` và `json_valid` đều 1,00, `insufficient_context` 0 (C2 hết từ chối), `leaked` 0, `no_majority` nhiều nhất 0,05. `task_correct` C1/C2/C3 = 0,75/0,725/0,475. C3 thấp nhất vì lỗi dồn vào kỹ năng Midpoint (sai 8/12, C1 sai 1/12, C2 sai 0/12): bài tham chiếu ZPD của C3 là dạng "biết A và trung điểm M, tìm B", và `qwen3:8b` tính sai khóa ở gần như mọi biến thể, ví dụ (9, 10) thay cho (10, 10), trong khi bộ giải đồng thuận đúng. Prompt bảo mô hình giải trước rồi mới ghi khóa, nhưng schema không có chỗ để giải. Vì vậy đã thêm trường riêng `working` đứng trước `answer_key` (commit e9d0100); trường này dùng chung cho cả ba điều kiện và được đo ở lần 6.
- [x] Lần chạy thử 6 (29/11): như lần 5 (20 yêu cầu × C1–C3 × 2 seed), thêm trường riêng `working` trước `answer_key` và `num_predict` 768. `generate` 842 s (lần 5: 681 s, vì đầu ra dài hơn), `solve` 791 s, `judge` 78 s, `models` 64 s. `task_correct` C1/C2/C3 = **1,00/0,85/0,85** (lần 5: 0,75/0,725/0,475), `truncated` 0, `leaked` 0, `json_valid` 1,00. Bài sai theo kỹ năng: C3 Midpoint giảm từ 8/12 xuống 2/12; còn lại chủ yếu là C2 Quadratic (5/12) và C3 Conversion (4/12). C2 Socratic vẫn từ chối 4/20 yêu cầu ở seed 0. Vì truy xuất chỉ lấy chunk của đúng kỹ năng, trong bài đánh giá này không có trường hợp "không có tài liệu hỗ trợ". Nên từ commit 7cd3014, cả ba điều kiện đều có `constraints.require_task` (chỉ cho `status: ok`), còn dịch vụ thì vẫn được từ chối. Kiểm tra ở lần 7 (chỉ C2, seed 0).
- Hàng đợi GPU: chế độ chạy nền (Save & Run All) phải chờ 1–1,5 giờ mỗi lần. Phiên tương tác (Draft session trong editor) được cấp GPU sau khoảng 1 phút, nhưng phải để tab mở suốt lúc chạy và tắt phiên khi xong. Chạy thử trên `dev` thì dùng phiên tương tác; lần chạy dài cho `eval` thì dùng chạy nền, vì thời gian chờ chỉ là phần nhỏ so với 10 giờ chạy.
- Chất lượng ở lần 3 (vẫn 20 yêu cầu × 1 seed, chưa phải số liệu): `retry_count` của C1 giảm từ 0,70 xuống 0,10 sau chỗ sửa khóa phân số. `task_correct` C1/C2/C3 = 0,70/0,55/0,50, `no_majority` 0/0/0,05. C2 trả `insufficient_context` 3/20 lần (ở lần 2 là 0), cần xem có phải do câu "chỉ hỏi một kết quả" không.
- [x] Chỉnh prompt chỉ trên tập `dev`; commit rồi gắn tag `prompt-v1` (gắn sớm, ngày 29/11, sau lần chạy thử 6; hạn là 20/12). Từ tag này, prompt, schema và tham số `run.generator`/`run.solver` của `configs/llm_eval.yaml` giữ nguyên cho tập `eval`. Lần chạy thử 7 (kiểm tra riêng `require_task` cho C2) không chạy: chỗ sửa này chỉ thu hẹp `status` về `ok`, giống cơ chế đã chạy ổn với C1 ở lần 2–6, và đã có test.
- [ ] Đo độ chính xác của bộ kiểm tra đáp án và chọn `grounding_primary` bằng nhãn của P3-04. Cách làm ở `lmsrag/data/cards/human_eval.md`. Phiếu `grounding` lấy từ `dev` (lần chạy thử 6), hạn chấm 24/12, nên `grounding_primary` chốt trước khi chạy `eval`. Độ chính xác của bộ kiểm tra lấy từ phiếu `difficulty` của `eval`; nếu dưới 0,85 thì kết quả H7a/H7b phải ghi kèm cảnh báo. Cập nhật 29/11: hai người chấm thấy gần như mọi câu của C2 và C3 đều có căn cứ (0 và 1 câu `không` trên 100), nên rubric lên v1.1 với quy tắc dự phòng (so tỷ lệ khớp khi người có dưới 10 câu `không`; xem `lmsrag/data/labels/d_grounding_BIEN_BAN.md`). Vì vậy H7c phải viết kèm tỷ lệ `có` của người theo điều kiện và tỷ lệ báo nhầm của chỉ số chính. Kết quả (29/11, rubric v1.2): `grounding_primary` = **judge** (tỷ lệ khớp 0,71 so với NLI 0,60), đã sửa trong `configs/llm_eval.yaml`. Người thấy C2 và C3 như nhau (0,98 và 0,98), nhưng tỷ lệ báo nhầm của máy phụ thuộc điều kiện, theo hai hướng ngược nhau: judge làm C3 − C2 thấp đi khoảng 0,13, NLI làm cao lên 0,33. Người 3 chọn giữ kiểm định H7c bằng LLM-judge trong cùng họ Holm với H7a và H7b. Báo kèm đối chiếu trên `dev` khi diễn giải kết quả ([phương án H7](../../../prereg/hypotheses.md)).
- [ ] Sau Mốc B: chạy tập `eval` một lần với `final-config`.

Đã thấy khi chạy thử Moodle ngày 28/11 (P3-06): `qwen3:8b` sinh đáp án sai ở 3/3 bài kiểm tra tay. Đáp án đúng vì vậy là chỉ số có rủi ro lớn nhất của H7. Cập nhật 29/11 sau sáu lần chạy thử trên `dev`: phần lớn khóa sai là do mô hình ghi `answer_key` mà không có chỗ để giải, vì chế độ thinking tắt và schema không có trường lời giải. Thêm trường riêng `working` đứng trước `answer_key` đã đưa `task_correct` từ 0,75/0,725/0,475 lên 1,00/0,85/0,85 (C1/C2/C3, 120 bản ghi). Sai số còn lại vẫn là rủi ro chính, nhất là C2 Quadratic và C3 Conversion. Độ chính xác của chính bộ kiểm tra (5 lần giải bằng `llama3.1:8b`, lấy đa số) phải đo bằng nhãn người của P3-04 trước khi đọc kết quả H7a/H7b.

## 5. H7 v2: generator và giám khảo qua OpenRouter (thăm dò, 10/12/2026)

**Lý do.** H7 không đạt giả thuyết nào. Đối chiếu với người cho thấy chính công cụ đo yếu: judge `llama3.1:8b` cho tỷ
lệ bám nguồn khoảng 0,5 trong khi người chấm khoảng 0,98, và bộ giải không đạt đa số ở 11–13% bài của C2, C3. Ngày
10/12/2026, Người 1 quyết định chạy lại cả ba điều kiện bằng mô hình lớn hơn qua OpenRouter, trong ngân sách 5 USD.
Đây là lần đánh giá thứ hai, mang tính thăm dò, theo [phương án H7 v2](../../../prereg/hypotheses.md). Kết quả H7 ở
các mục trên giữ nguyên.

**Cấu hình** (`configs/llm_eval_v2.yaml`):

- Generator `qwen/qwen3-32b`. Solver và judge `deepseek/deepseek-v4-flash-0731` (bản có ngày cố định, khác họ với
  Qwen). Cả hai chạy trên DeepInfra fp8 qua OpenRouter: endpoint flex trước, rồi đến endpoint thường, không chuyển
  sang nhà cung cấp khác. Endpoint flex rẻ hơn khoảng 20%, nhưng OpenRouter chỉ chọn nó khi tên được ghi trong
  `order`.
- Giá ở endpoint flex, USD cho 1 triệu token vào/ra: qwen3-32b 0,064/0,224; deepseek 0,048/0,144.
- Mã:
  - `llm_client.openrouter_chat` trả kết quả cùng dạng với Ollama, kèm chi phí từng lời gọi. Hàm thử lại khi gặp lỗi
    tạm thời và dừng khi chạm trần `--budget`.
  - `run.py` thêm backend `openrouter`, bộ giải hai tầng (`solve_cascade`), judge chấm mọi câu của một bài trong một
    lời gọi, judge độ khó và bài thước đo (`contexts.yardstick`).
  - `scoring.py` thêm H7d. `instruments.py` kiểm tra solver và judge trên nhãn người.

**Lượt thử trên `dev`** (20 yêu cầu × C1–C3 × seed 0, không phải số liệu) dẫn tới bốn quyết định:

1. Grammar JSON của DeepInfra cho phép khoảng trắng không giới hạn. qwen3-32b lặp dòng trống hoặc "$ $ $" tới hết
   giới hạn token: 12/52 lời gọi bị cắt ở C2, 8/61 ở C3; có bài ở C2 16/20, ở C3 19/20. Khi ghi schema trong prompt
   thay vì ép bằng grammar (`constrained: false`), số lời gọi bị cắt còn 0/53 và 1/58, có bài ở C2 20/20, ở C3
   18/20. Lần sửa thứ k dùng seed + 1.000k, để mô hình không lặp lại đúng đầu ra hỏng.
2. top_k 20, theo tham số mặc định Ollama dùng cho qwen3, tức tham số H7 đã chạy.
3. DeepSeek viết đáp án trong `\( … \)`. Bộ đọc đáp án bỏ các dấu này (`strip_math_delimiters`), chỉ trên đường v2.
4. Bộ giải: giải một lần không suy luận, và chỉ giải lại có suy luận khi đáp án khác khóa. Lý do: nhãn người của
   P3-04 không ghi lần nhận nhầm nào, chỉ có các lần bác nhầm.

**Kiểm tra công cụ đo trên nhãn người** (`python -m lmsrag.llm_eval.instruments`, `d_v2_instruments.json`, 0,015 USD),
chạy trước lượt `eval`. Các bài và câu dùng ở đây do `qwen3:8b` sinh trong H7.

| Công cụ | Dữ liệu | Kết quả | Tiêu chí ghi trước |
| --- | --- | --- | --- |
| Bộ giải hai tầng | 133 bài có `answer_ok` | Khớp người 0,932: 0 lần nhận nhầm, 9 lần bác nhầm (bộ giải của H7: 0,887) | ≥ 0,85: đạt |
| Judge độ khó | 133 bài sinh ra, 100 bài ngân hàng `a3` | κ bậc hai trung bình hai người 0,651 và 0,722; judge thấp hơn người 0,35 và 0,39 mức | ≥ 0,60 cả hai: đạt, nên H7d được kiểm định |
| Judge độ bám nguồn | 98 câu có/không của `d_grounding_dev` | Khớp người: cách hỏi `human_v1.2` 0,796, NLI 0,602, cách hỏi `entailment` 0,102 | Cao nhất thắng: judge `human_v1.2` |

Với cách hỏi `entailment`, DeepSeek coi mọi câu có số mới là không suy ra được từ nguồn, nên báo nhầm 92% số câu.

**Lượt `eval`** gồm 300 yêu cầu × C1–C3 × seed 0, 1, tổng 1.800 bản ghi. Hội thoại Socratic chỉ chạy ở seed 0.
Thời gian chạy: `generate` 41 phút với 20 lời gọi song song, `solve` 10 phút, `judge` 30 phút. Chi phí 0,92 USD:
`generate` 0,74, `solve` 0,06, `judge` 0,12. Cả dự án tốn 1,05 USD, tính cả các lượt thử và bước kiểm tra công cụ đo.

| Chỉ số (trung bình 2 seed) | C1 | C2 | C3 | H7: C1 / C2 / C3 |
| --- | --- | --- | --- | --- |
| `task_correct` | 0,962 | 0,872 | 0,812 | 0,897 / 0,723 / 0,729 |
| `has_task` | 0,997 | 0,982 | 0,940 | |
| `answer_correct` (trên bài đã sinh) | 0,965 | 0,888 | 0,864 | |
| `no_majority` (không có đáp án quyết định) | 0,000 | 0,005 | 0,025 | |
| Bộ giải phải giải lại có suy luận | 0,059 | 0,127 | 0,145 | |
| `grounding_judge` (cách hỏi `human_v1.2`) | – | 0,891 | 0,874 | – / 0,530 / 0,499 (judge H7) |
| `grounding_nli` (phụ; khớp người 0,602) | – | 0,387 | 0,391 | – / 0,328 / 0,398 |
| `difficulty_fit` | 0,846 | 0,883 | 0,880 | |
| `copied_exercise` | – | 0,003 | 0,028 | |
| `duplicate` (cosine > 0,9 trong cùng kỹ năng) | 0,679 | 0,650 | 0,697 | 0,837 / 0,784 / 0,776 |
| `skill_judge` | 0,988 | 0,885 | 0,849 | |
| `leaked` (Socratic, seed 0) | 0 | 0 | 0 | |
| Token prompt | 1.621 | 5.058 | 5.253 | |

| Mã | So sánh | Chênh lệch [KTC 95%] | p Holm | Kết luận |
| --- | --- | --- | --- | --- |
| H7a | C3 − C2, `task_correct` | −0,060 [−0,098; −0,025] | 0,004 | Không đạt, ngược chiều |
| H7b | C3 − C1, `task_correct` | −0,150 [−0,190; −0,112] | < 0,001 | Không đạt, ngược chiều |
| H7c | C3 − C2, `grounding_judge` (289 yêu cầu) | −0,029 [−0,054; −0,002] | 0,034 | Không đạt, ngược chiều |
| H7d | C3 − C2, `difficulty_fit` | −0,003 [−0,033; +0,025] | 0,902 | Không đạt |
| H7d | C3 − C1, `difficulty_fit` | +0,035 [+0,008; +0,059] | 0,036 | Đạt |

Bảng `reports/tables/llm_v2/d_llm_h7.csv`, `d_llm_h7d.csv`, `d_llm_auto.csv` và `d_llm_difficulty_by_level.csv`.

**Đọc kết quả.**

- Mô hình mới nâng `task_correct` của cả ba điều kiện (C1 +0,065, C2 +0,149, C3 +0,083 so với H7), và judge mới
  khớp người hơn hẳn. Thứ tự C1 > C2 > C3 vẫn giữ: thêm tài liệu vào prompt không làm bài đúng hơn.
- C3 sinh hỏng 36/600 bản ghi, C2 11, C1 2. 26 lần hỏng của C3 có cùng một nguyên nhân: `supporting_doc_ids` trích
  mã của bài tham chiếu ZPD (53 lần) hoặc một chunk khác của bài đó (25 lần). Prompt C3 có đưa bài này, nhưng chunk
  của nó bị loại khỏi tài liệu, để mô hình không chép lại. Ở H7, grammar của Ollama chỉ cho trích các mã đã cung
  cấp, nên lỗi này không xảy ra. v2 bỏ grammar (quyết định 1), nên lỗi lộ ra, và chỉ C3 gặp phải.
- Phân tích mô tả, làm sau khi có kết quả nên không phải kiểm định: bỏ 26 bản ghi đó thì C3 − C2 còn −0,019
  [−0,051; +0,015]. Vậy khoảng hai phần ba chênh lệch của H7a đến từ lỗi trích mã. Phần còn lại cùng chiều với H7 và
  không có ý nghĩa thống kê.
- NLI, công cụ phụ, cho C3 ngang C2 (0,391 và 0,387), trong khi judge cho C3 thấp hơn 0,017. Mức của NLI thấp hơn
  hẳn judge ở cả hai điều kiện. Kết luận về độ bám nguồn dựa trên judge, vì trên 98 câu của `d_grounding_dev` judge
  khớp người 0,796, NLI 0,602.
- H7d: C3 khớp độ khó yêu cầu hơn C1 (+0,035), ngang C2. Bài thước đo của C3 là bài tham chiếu có trong prompt, và
  `copied_exercise` của C3 là 0,028, nên một phần lợi thế có thể đến từ việc bám bài đó. Theo từng mức, judge chấm
  cả bài sinh ra lẫn bài thước đo trong khoảng 1–2,7 (`d_llm_difficulty_by_level.csv`). Thang của judge bị nén,
  giống thang của người.
- Đường cong độ khó: hiệu chỉnh judge về thang người bằng 133 bài kiểm tra (người = 0,729 + 0,760 × judge). Trên 100
  bài của H7, đường cong theo judge đã hiệu chỉnh là 1,419 + 0,129 × mức yêu cầu, gần đường cong của người
  (1,459 + 0,136 ×). Với qwen3-32b trên 870 bài practice (cả ba điều kiện, theo mức mục tiêu 3–5 của yêu cầu), đường
  cong là 1,715 + 0,083 × mức yêu cầu, độ lệch 0,625. Mức trung bình ở mức yêu cầu 3/4/5 là 1,96/2,06/2,12, so với
  1,86/2,02/2,13 của qwen3:8b theo người.
- **Hai thang** (sửa 11/12/2026). Các con số trên là điểm trên phiếu chấm 1–5, một thang tuyệt đối (số bước, độ trừu
  tượng). Mức 1–5 của hệ thống là ngũ phân vị trong kho. Bài có sẵn trong kho cũng chỉ được người chấm khoảng 1,6 ở mức
  1 và 3,1 ở mức 5 (P1-06, 75 bài Khan và GSM8K: điểm = 1,182 + 0,384 × mức của kho). Bản trước của thẻ này viết "mô
  hình lớn hơn vẫn sinh bài khoảng mức 2, bất kể mức yêu cầu"; câu đó so điểm chấm với mức của kho nên sai. Đổi sang
  mức của kho, đường 870 bài ở trên cho 2,03 / 2,29 / 2,44 ở mức mục tiêu 3 / 4 / 5: khi chỉ ghi mức mục tiêu trong
  prompt, bài vẫn dồn về khoảng mức 2–2,5 của kho.
- Đường cong cho dịch vụ (`python -m lmsrag.service.flow curves`): dịch vụ hỏi theo kiểu C3, với độ khó của bài tham
  chiếu. Vì vậy đường cong đọc theo mức của bài tham chiếu (`requested_level`), trên 564 bài C3 của cả hai chế độ, với
  cùng phép quy đổi judge → người (dựng lại từ `d_v2_instruments_items.csv`). Điểm trung bình ở mức 1–5 là 1,70 / 1,71 /
  1,98 / 2,36 / 2,62; đổi sang mức của kho qua đường P1-06 là **1,35 / 1,38 / 2,08 / 3,07 / 3,75**. Khi viết lại một bài
  gốc, bài sinh ra đi theo mức yêu cầu, nhưng ở mức 4–5 vẫn dễ hơn yêu cầu khoảng 1 mức. Hai cách đọc khác, để kiểm độ
  nhạy: thang riêng của judge trên chính các bài P1-06 cho 1,00 / 1,00 / 1,44 / 3,51 / 4,95; so với bài gốc mà từng bài
  C3 viết lại (cùng judge) cho 1,90 / 1,94 / 2,96 / 4,39 / 5,00. Ba cách khác nhau nhiều ở mức 1–3, nhưng cùng cho thấy
  bài ở mức yêu cầu 4–5 nằm ở mức 3–5 của kho. Cách đọc cũ (coi điểm chấm là mức của kho, 2,36 / 2,62) làm dịch vụ
  tưởng bộ sinh không với tới mức 4. Bảng `d_llm_generator_curve.csv` (cột `bank_level`, `bank_level_judge`,
  `bank_level_ref`, `bank_level_identity`); dịch vụ đọc `lmsrag/data/service/generator_curves.json`, gồm cả đường
  `rubric_to_bank`.

**Độ hợp với người học** (thăm dò, chọn sau khi có kết quả). Các chỉ số tự động của P3-02 xét từng bài riêng lẻ,
nên không đo được bài có đổi theo người học hay không. Tập `eval` hỏi mỗi kỹ năng và chế độ ở ba mức mastery (0,30;
0,55; 0,80), nên so được bài sinh cho các học sinh khác nhau trong cùng kỹ năng, chế độ và seed
(`python -m lmsrag.llm_eval.learner_fit`, bảng `d_llm_learner_fit.csv` và `d_llm_learner_fit_tests.csv`):

- `mastery_order`: tau-a của Kendall giữa mastery và mức độ khó judge chấm cho bài sinh ra. Bằng 1 khi học sinh giỏi
  hơn luôn nhận bài khó hơn, bằng 0 khi bài không đổi theo người học. Cả ba điều kiện đều yêu cầu bài khó hơn cho
  học sinh giỏi hơn.
- `same_task`: tỷ lệ cặp học sinh khác nhau nhận cùng một bài, tức hai đề có cùng các số theo cùng thứ tự và
  ROUGE-L ≥ 0,8. Càng thấp càng tốt.

| Chỉ số | C1 | C2 | C3 | C3 − C1 [KTC 95%], p Holm |
| --- | --- | --- | --- | --- |
| `mastery_order` (v2) | 0,078 | 0,110 | 0,103 | +0,024 [−0,059; +0,108], 1,0 |
| `same_task` (v2) | 0,150 | 0,032 | 0,032 | −0,116 [−0,157; −0,076], < 0,001 |
| `same_task` (H7, `qwen3:8b`) | 0,420 | 0,047 | 0,142 (`adaptive_ltr`), 0,054 (`adaptive_old`) | −0,278 và −0,367, < 0,001 |

Bootstrap ghép cặp theo 100 nhóm kỹ năng × chế độ (giá trị của nhóm là trung bình qua seed), 2.000 lần, seed 2026,
Holm trên bốn giá trị p của mỗi lượt. C3 − C2 không khác ở cả hai chỉ số của v2.

- Độ khó gần như không đổi theo người học ở cả ba điều kiện. Judge chấm hai bài bằng nhau ở 69–76% số cặp, và không
  điều kiện nào hơn rõ. Thang của judge bị nén, phần lớn ở mức 1–2, nên chỉ số này khó phân biệt các điều kiện.
- C1 cho hai học sinh khác nhau cùng một bài nhiều hơn hẳn, chủ yếu do đầu vào. Với quy tắc theo mức, mức mục tiêu
  của các mastery khác nhau thường trùng nhau, nên 296/596 cặp học sinh của C1 nhận prompt giống hệt nhau. Ở C3 chỉ
  28/532 cặp, vì bài tham chiếu chọn theo ZPD khác nhau theo mastery. Khi prompt khác nhau, tỷ lệ trùng bài là 0,067
  ở C1 và 0,030 ở C3 (H7: 0,269 và 0,060).
- Lượt `eval` cố định seed cho mỗi điều kiện. Khi triển khai, đổi seed mỗi lần gọi cũng làm C1 ra bài khác, nhưng
  khác ngẫu nhiên chứ không theo người học.
- `duplicate` (cosine BGE > 0,9 trong cùng kỹ năng) đánh dấu khoảng 65–70% số bài ở cả ba điều kiện của v2, nên
  chỉ cho biết các bài cùng kỹ năng giống nhau về chủ đề. Khi nói về lặp bài, dùng `same_task`.

**Bài lệch kỹ năng của C3** (thăm dò, 10/12/2026). Cùng judge và cùng câu hỏi của `skill_judge` chấm kỹ năng của
chính 98 cặp kỹ năng–bài tham chiếu mà C3 dùng (`d_v2_reference_skill.csv`, 0,001 USD). Judge cho 21 cặp là lệch
kỹ năng. Bài sinh từ 21 bài tham chiếu đó lệch kỹ năng 57% (60/105), còn bài sinh từ bài tham chiếu đúng kỹ năng chỉ
lệch 5,4% (25/459). Như vậy khoảng 70% số bài lệch kỹ năng của C3 đến từ bài tham chiếu, tức từ cách gắn kỹ năng
trong ngân hàng. Một số trường hợp rõ là gắn sai: hai kỹ năng "viết phương trình từ hệ số góc và tung độ gốc" và
"tìm hệ số góc từ phương trình" nhận bài "đường thẳng qua hai điểm". Một số khác có vẻ do judge hiểu tên kỹ năng quá
hẹp, như bài diện tích hình vuông cho kỹ năng diện tích hình chữ nhật, hay bài thuế bán hàng cho kỹ năng phần trăm
tăng giảm. Một judge chấm cả bài tham chiếu lẫn bài sinh ra, nên hai kết quả không độc lập.

**Rà soát kỹ năng của ngân hàng bài** (10/12/2026, thăm dò, quyết định sau khi có kết quả). Service có thể chọn
bất kỳ bài nào trong ngân hàng của một kỹ năng, nên việc rà soát xét cả ngân hàng, không chỉ 21 cặp ở trên.

1. Judge chấm kỹ năng của cả ngân hàng (`python -m lmsrag.llm_eval.bank_skill`, `d_v2_bank_skill.csv`, 0,030 USD).
   Kỹ năng của bài Khan được gán theo cặp (template, dạng bài), nên mỗi dạng chấm 2 bài mẫu: 371 dạng. Bài GSM8K
   được gắn bằng luật chữ, nên chấm từng bài: 1.892 bài. Phạm vi là 80 kỹ năng chuẩn. Judge cho 65 dạng Khan và
   718 bài GSM8K là lệch.
2. Claude đọc từng bài và soạn quyết định trong `lmsrag/data/mappings/bank_skill_review.csv` (632 dòng). Người 1
   kiểm tra lại và xác nhận ngày 11/12/2026, nên cột `reviewer` ghi `nguoi1`:
   - Khan: xét cả 65 dạng bị judge chấm lệch và hai dạng của 21 cặp. Bỏ 21 dạng, giữ 46. Judge đúng ở khoảng một
     phần ba số dạng. Số còn lại, judge hiểu tên kỹ năng quá hẹp, hoặc đề gốc có hình nhưng bản chữ không còn hình.
   - GSM8K: xét hết các bài bị chấm lệch của Mean, Finding-Percents, Percent-Discount, Percent-Of, Probability và
     Perimeter. Riêng Multiplication-Fractions (202 bài bị chấm lệch) và Unit-Rate (416 bài) chỉ đọc một mẫu 30 bài
     mỗi kỹ năng. Thêm một luật: bài của kỹ năng phần trăm phải có phần trăm, luật này bắt được 7 bài judge bỏ sót.
     Kết quả: bỏ 39 bài, giữ 100. Ở Multiplication-Fractions, judge sai gần hết (1/30 bài lệch thật), vì luật
     "a/b of" bắt đúng phép lấy phân số của một số lượng.
   - Unit-Rate: dùng một luật trên cả 627 bài. Ở phiếu D của bảng kỹ năng v1.1, template `rate_problems_2` bị loại
     vì các dạng của nó là "tốc độ trung bình và năng suất, không phải đơn giá". Theo cùng định nghĩa đó, Unit-Rate
     là đơn giá: tìm, so sánh hoặc dùng số tiền trên một đơn vị. Luật giữ bài có tiền trên một đơn vị ("$20 per
     hour", "$3/gallon", "5 cents per visit", hoặc hỏi "how much … each" trong bài có tiền) và bỏ bài chỉ có vận
     tốc, năng suất, tiêu hao hay tần suất. Kết quả: giữ 202 bài, bỏ 425. Đọc mẫu cả hai phía (39 bài giữ, 60 bài
     bỏ), sau khi thêm dạng `$X/giờ` chỉ còn 1 bài bị bỏ sót: giá mỗi thùng nước viết "on sale for $12". Bài này
     được giữ bằng tay. Judge hiểu ngược lại: 185 trong 211 bài nó cho là
     Unit-Rate là bài vận tốc hoặc năng suất.
3. Kết quả: 546 trong 4.105 cặp bài–kỹ năng bị bỏ khỏi ngân hàng của kỹ năng đó (425 trong số này là Unit-Rate). Bài vẫn giữ các kỹ năng khác của
   nó. Các nhóm bị bỏ chính:
   - bài "qua hai điểm" và "từ bảng giá trị" khỏi `Finding-Slope-From-Equation` và
     `Write-Linear-Equation-from-Slope-and-y-intercept`;
   - các dạng có chu vi khỏi kỹ năng tính chất đường tròn, và ngược lại;
   - phân loại nghiệm bằng biệt thức khỏi kỹ năng giải bằng công thức nghiệm;
   - hoa hồng và lương khỏi phần trăm tăng giảm;
   - 30 bài giảm giá tính bằng tiền khỏi Percent-Discount;
   - 425 bài vận tốc, năng suất, tần suất khỏi Unit-Rate.

   `Write-Linear-Equation-from-Slope-and-y-intercept` không còn bài nào: cả 8 bài đều cho điểm hoặc bảng giá trị.
   Lỗi nằm ở chính bảng kỹ năng, vì template `slope_intercept_form` không có dạng bài cho sẵn hệ số góc và tung độ
   gốc.
4. Bảng chỉ tác động đến ngân hàng của từng kỹ năng, tức bài tham chiếu ZPD và bài service gợi ý
   (`lmsrag.corpus.bank_review`, `V2Content`, và `Corpus` khi cấu hình chạy có khóa `bank_review`). Corpus v2,
   truy xuất và các lượt chạy đã báo cáo (H1–H7, H7 v2, C6) không đổi. Khi một kỹ năng không còn bài, service trả
   `needs_review`, và C3 trong eval cũng không sinh bài.

**Chạy lại C3 với ngân hàng đã rà soát** (`configs/llm_eval_v2_review.yaml`, `python -m lmsrag.llm_eval.review_rerun`,
bảng `reports/tables/llm_v2_review/d_review_rerun*.csv`, 0,019 USD). Chỉ chạy lại 26 yêu cầu `eval` chịu ảnh hưởng,
mỗi yêu cầu 2 seed, giữ nguyên mọi thứ khác của H7 v2:

| Nhóm | Bản ghi | Có bài trước → sau | Lệch kỹ năng trước → sau | `task_correct` trước → sau |
| --- | --- | --- | --- | --- |
| Đổi bài tham chiếu (20 yêu cầu) | 40 | 39 → 38 | 20 → 0 | 33 → 37 |
| Kỹ năng không còn bài (6 yêu cầu) | 12 | 12 → 0 | 12 → – | 1 → 0 |

Ghép 52 bản ghi này vào 600 bản ghi C3 của H7 v2, `skill_judge` của C3 tăng từ 0,849 lên 0,904 (C2 0,885, C1 0,988),
còn `task_correct` chỉ đổi từ 0,812 lên 0,817. Rà soát chữa được phần lệch kỹ năng do đầu vào, nhưng không chữa được
khoảng cách `task_correct` với C1. Vẫn cùng một judge chấm cả bài sinh ra lẫn các cờ dùng để rà soát, nên mức giảm
lệch kỹ năng có thể bị phóng đại. Bài tham chiếu mới đều là bài judge cho là đúng kỹ năng.

Bốn câu còn mở, Người 1 giao Claude chọn (10/12/2026), rồi kiểm tra lại và đồng ý (11/12/2026). Mỗi câu theo quyết định đã có trong phiếu rà soát bảng
kỹ năng v1.1:
- Unit-Rate là đơn giá, như phiếu D (xem mục 2 ở trên). Không đổi bài tham chiếu nào của `eval`, vì Unit-Rate không
  thuộc lượt `eval`.
- Bài "biết diện tích hình vuông, tìm cạnh" giữ trong Area-Rectangle. Phiếu A giữ cả template
  `area_of_squares_and_rectangles`, và tìm cạnh còn thiếu từ diện tích là một phần của kỹ năng diện tích hình chữ
  nhật (CCSS 4.MD.3).
- `functions_3` giữ trong Composition-of-Function-Adding. Phiếu B thêm tay template này với độ tin cậy high; đề có cả
  cộng hàm lẫn hợp hàm. Nếu bỏ thì kỹ năng không còn bài nào.
- Không dựng lại corpus và không sửa bảng kỹ năng trước khi bảo vệ, vì mọi kết quả H1–H7 đều dựng trên corpus v2
  hiện tại. Bảng rà soát là nơi ghi quyết định duy nhất. Quyết định của bài GSM8K là theo từng bài, nên không đưa
  vào `khan_types` được. Khi dựng corpus lần sau, chuyển 21 dòng bỏ theo dạng bài Khan thành `khan_types` của bảng
  kỹ năng v1.2.

**Hạn chế.**

- Đánh giá này quyết định sau khi đã có kết quả H7, nên chỉ là thăm dò.
- Chỉ có 2 seed.
- Solver và judge được kiểm tra trên bài của `qwen3:8b`, không phải của qwen3-32b.
- Phần kiểm tra độ bám nguồn gửi 1–2 câu cho mỗi bài, trong khi lượt `eval` gửi khoảng 5 câu, vì bản ghi `dev` của
  H7 không còn.
- H7c và H7d đo bằng LLM-judge: judge chấm độ khó thấp hơn người khoảng 0,35 mức, và báo nhầm độ bám nguồn 21% trên
  `dev`.

**Dịch vụ.** Đường gọi OpenRouter của dịch vụ (`llm_client._generate_openrouter`) vẫn ép schema bằng grammar, ở
temperature 0, nên không gặp lỗi trích mã ở trên. Đã kiểm tra ngày 10/12/2026 bằng `LLMGenerator()` mặc định với
`LLM_BACKEND=openrouter` và ngữ cảnh kiểu C3, trên 6 yêu cầu `eval` (3 practice, 3 Socratic). Cả 6 sinh được bài, qua
8 lời gọi, không lời gọi nào bị cắt, tốn 0,0025 USD. Lỗi lặp khoảng trắng ở lượt thử 1 chỉ gặp khi lấy mẫu với
temperature 0,7.
