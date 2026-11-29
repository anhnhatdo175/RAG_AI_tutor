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
4. **Truy xuất:** 360 yêu cầu được đổi thành bảng truy vấn dạng gold (cùng câu `TEMPLATE`), để `bge_ce` và `adaptive_ltr` chạy đúng như trong đánh giá truy xuất. Sau Mốc B chỉ cần thay `models/b3_ltr.txt` bằng mô hình chốt của P2-06.
5. **Sửa generator cho C1 và C2:** khi hồ sơ rỗng, `personalization_basis` phải là `[]`. Khi `reference_material: none`, `supporting_doc_ids` phải là `[]` và `grounded` phải là false. Dịch vụ không đặt `reference_material`, nên vẫn bắt buộc có trích dẫn và có hồ sơ như cũ.
6. **Bộ giải độc lập và judge:** `llama3.1:8b`, khác họ với Qwen và vừa GPU T4. Bộ giải chạy 5 lần (seed 0–4, temperature 0,7) và lấy đa số tuyệt đối. Judge chạy với temperature 0. Lần chạy thử 20 yêu cầu sẽ quyết định có đổi sang mô hình lớn hơn hay không (xem mục 4).
7. **Đáp án đúng cho H7 (`task_correct`):** bằng 1 khi có bài và `answer_key` khớp SymPy hoặc khớp đa số của bộ giải. Bằng 0 khi sinh lỗi, khi `insufficient_context`, hoặc khi không có đa số. Nhờ vậy một điều kiện không thể được lợi nhờ bỏ qua yêu cầu khó. Tỷ lệ có điều kiện (`answer_correct`, chỉ tính trên bài đã sinh) và tỷ lệ không có đa số (`no_majority`) được báo cáo riêng.
8. **Bám nguồn:** các câu của đề và hints được đo bằng NLI (`cross-encoder/nli-deberta-v3-base`, entailment lớn nhất trên các chunk ≥ 0,5) và bằng LLM-judge. Chỉ số chính (`grounding_primary`) là cách khớp hơn với 100 nhãn người của P3-04, và phải chốt trước khi chạy tập `eval`. C1 ghi "không áp dụng".

## 3. Bản nháp H7 (gửi Người 2 trước 22/12)

| Mã | Giả thuyết | Dữ liệu, chỉ số | Tiêu chí kết luận | Họ Holm |
| --- | --- | --- | --- | --- |
| H7a | Hệ đề xuất (C3) sinh bài có đáp án đúng nhiều hơn RAG truyền thống + LLM (C2) | 300 yêu cầu `eval` của P3-02; `task_correct`, mỗi yêu cầu lấy trung bình 5 seed | Bootstrap ghép cặp theo yêu cầu (2.000 lần, seed 2026): chênh lệch C3 − C2 > 0 và p hai phía sau hiệu chỉnh Holm < 0,05 | LLM |
| H7b | C3 sinh bài có đáp án đúng nhiều hơn LLM thuần (C1) | như H7a, C3 − C1 | như H7a | LLM |
| H7c | C3 bám nguồn hơn C2 | 300 yêu cầu `eval`; tỷ lệ câu được chunk hỗ trợ theo chỉ số bám nguồn chính (chốt sau P3-04, trước khi chạy `eval`) | như H7a, C3 − C2 | LLM |

Họ LLM gồm đúng ba so sánh trên. Mọi chỉ số khác (JSON hợp lệ, sao chép, trùng lặp, độ phủ kỹ năng, lộ đáp án, độ trễ, token) chỉ dùng để mô tả. Nếu Kaggle không đủ giờ GPU cho 5 seed × 300 yêu cầu × 3 điều kiện, phương án ghi trước là: 5 seed trên 100 yêu cầu (chọn theo `data_seed`), 1 seed trên 200 yêu cầu còn lại. Khi đó giá trị của mỗi yêu cầu là trung bình các seed hiện có.

## 4. Việc còn mở

- [ ] Lấy corpus v2 (`corpus_chunks.jsonl`, `exercise_bank_v2.jsonl`), `interactions_junyi2015.parquet` và `models/b3_ltr.txt` từ máy của Người 1/Người 2 vào `lmsrag/artifacts/v2/`. Máy của Người 3 không có log Junyi gốc nên không build lại được.
- [ ] Chạy thử 20 yêu cầu `dev` trên Kaggle để đo thời gian mỗi yêu cầu và mỗi lần giải. Tổng là 300 × 3 × 5 = 4.500 lần sinh, cộng khoảng 2.250 × 3 lượt trả lời Socratic và tối đa 22.500 lần giải.
- [ ] Chỉnh prompt chỉ trên tập `dev`; commit rồi gắn tag `prompt-v1` ngày 20/12.
- [ ] Đo độ chính xác của bộ kiểm tra đáp án và chọn `grounding_primary` bằng nhãn của P3-04.
- [ ] Sau Mốc B: chạy tập `eval` một lần với `final-config`.

Đã thấy khi chạy thử Moodle ngày 28/11 (P3-06): `qwen3:8b` sinh đáp án sai ở 3/3 bài kiểm tra tay. Đáp án đúng vì vậy là chỉ số có rủi ro lớn nhất của H7.
