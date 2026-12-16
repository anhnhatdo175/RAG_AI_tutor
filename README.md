# LMS AI Tutor — Adaptive RAG + gợi ý cá nhân hóa

> **Phương án B · 16/12/2026** — [Hướng dẫn triển khai và nghiệm thu](docs/plan_b/README.md).
> Dịch vụ v2 mở bài ngân hàng trực tiếp bằng \`/topics/open\`. Moodle mặc định ẩn màn sinh bài.
> Bài ngân hàng có thể xin hỗ trợ qua \`/tutor\`. Tầng 4 dùng ZPD. Phần mô tả \`/rounds\`
> bên dưới dành cho chế độ cũ khi bật tùy chọn sinh bài. [Bản phản biện](reports/PHAN_BIEN_PHUONG_AN_B.md).


Trợ giảng AI cho LMS: xây learner profile từ log ASSISTments, truy xuất thích ứng trên kho bài tập toán (GSM8K, MATH, Khan Academy), gợi ý bài theo ZPD + CF, sinh nội dung bằng LLM và cập nhật mastery sau khi chấm.

Sửa báo cáo đồ án: nguồn ở `docs/bao_cao/nguon/`; quy ước, quyết định đã chốt và nguồn số liệu ở `AGENTS.md` (đọc trước, kể cả khi dùng trợ lý AI).

## Cấu trúc repo

```text
lmsrag/
  config.py, data.py, profile.py, skill_mapping.py   # cấu hình, log ASSISTments, profile, từ điển kỹ năng
  embedder.py, vectorstore.py, llm_client.py         # thành phần dùng chung
  layer1_data/ ... layer6_feedback/                  # 6 tầng của kiến trúc
  application.py, app.py, run_pipeline.py            # luồng học terminal Layer 1–6
  experiments/assistments.py                         # thực nghiệm offline
  data/assistments/skill_builder_data.csv            # ASSISTments Skill Builder 2009–2010
  data/khan/khan_exercises.jsonl                     # mẫu Khan Academy
  data/raw/        (không commit)                    # GSM8K, MATH — tải bằng download_data
  artifacts/       (không commit)                    # output sinh ra, build lại được
  tests/
output/                                              # kết quả smoke test LLM
```

Chạy test: `python -m pytest lmsrag/tests -q`

Một số test kiểm thử trực tiếp FAISS cần Windows cho phép nạp extension native `_swigfaiss.pyd`. Nếu Code Integrity trên máy này chặn extension, các test phụ thuộc FAISS sẽ hiện là skipped; chạy lại sau khi policy Windows được cấu hình để tin cậy các binary cần thiết. Không tắt toàn bộ chính sách bảo mật. Python 3.11 cũng cần được phép nạp các extension nhị phân của thư viện (ví dụ pandas).

## Cấu hình môi trường

`lmsrag.settings.load("data")` đọc `configs/data.yaml`, kiểm tra các khóa bắt buộc và chuyển đường dẫn cấu hình thành đường dẫn tuyệt đối. Dùng `lmsrag.settings.seeds()` và `lmsrag.settings.data_seed()` để lấy seed thống nhất.

Cài các phụ thuộc theo mục đích:

```powershell
python -m pip install -r requirements.txt
python -m pip install -r requirements-render.txt
python -m pip install -r requirements-kaggle.txt
```

`requirements-render.txt` chỉ dành cho sinh corpus bằng Playwright. `requirements-kaggle.txt` bổ sung `pykt-toolkit` cho notebook GPU.

Trong Kaggle/Colab, không chạy `pip install -r requirements.txt`:
các pin trong file dành cho môi trường Windows có thể thay NumPy, pandas, Jupyter, Torch
và các package runtime đã cung cấp. Nếu đã chạy lệnh đó và thấy cảnh báo dependency,
hãy restart session để khôi phục runtime sạch, rồi chỉ cài toolkit bằng:

```python
%pip install -r requirements-kaggle.txt
import torch, pykt
print("torch:", torch.__version__, "CUDA:", torch.cuda.is_available())
```

File Kaggle chỉ cài `pykt-toolkit` và các dependency mà toolkit thật sự yêu cầu; không kéo
các pin NumPy/pandas/Torch của môi trường Windows. Nếu pip còn báo conflict, lưu log và
kiểm tra package nào vừa bị thay đổi; không cài toàn bộ `requirements.txt`.

Trong môi trường Windows mới:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest lmsrag/tests -q
.\.venv\Scripts\python.exe -m lmsrag.app --help
```

## Chạy pipeline `lmsrag` (Layer 1–2)

```powershell
python -m pip install -r requirements.txt
python -m lmsrag.data_tools.download_data
python -m lmsrag.layer1_data.build
python -m lmsrag.layer2_embedding.build --embedder lsa
```

## Data v1: bảng tương tác chung (kế hoạch v2)

Cấu hình trong `configs/data.yaml`; mã trong `lmsrag/datasets/`; data card trong `lmsrag/data/cards/`.

```powershell
python -m lmsrag.datasets.build --config configs/data.yaml --only assist2009   # P1-01, khoảng 10 giây
python -m lmsrag.datasets.build --config configs/data.yaml --only assist2012   # P1-02, khoảng 1 phút; cần tệp 3 GB trong lmsrag/data/raw/
python -m lmsrag.datasets.build --config configs/data.yaml --only junyi2015    # P1-03, khoảng 3 phút
python -m lmsrag.corpus.build_corpus --config configs/data.yaml                  # P1-04, khoảng 35 giây
python -m lmsrag.labels.review_draft                                             # P1-05: phiếu rà soát từ điển nháp
python -m lmsrag.labels.review_recheck                                           # P1-05: phiếu D, xem lại các cặp bị bỏ
python -m lmsrag.labels.build_skill_map                                          # P1-05: skill_map_v1.csv từ phiếu A–E (map_version 1.1)
python -m lmsrag.labels.make_sheets                                              # P1-05: phiếu 150 cặp cho Người 2, Người 3
python -m lmsrag.labels.agreement                                                # P1-05: κ, phân xử, a4_mapping_audit.csv
python -m lmsrag.labels.difficulty_sheets                                        # P1-06: phiếu chấm độ khó 100 bài
python -m lmsrag.labels.difficulty_agreement                                     # P1-06: Spearman, κ, bộ lọc Khan, a3_difficulty_audit.csv
python -m lmsrag.labels.gold_queries                                             # P1-07: 180 truy vấn gold set (một lần)
python -m lmsrag.mastery.baselines --dataset assist2009                          # P2-01: baseline dự đoán (cũng junyi2015, assist2012)
python -m lmsrag.mastery.variants --dataset assist2009                           # P2-03: biến thể EMA, hiệu chỉnh, p̂(u, i)
python -m lmsrag.mastery.reliability_plot                                       # C2: biểu đồ độ tin cậy 3 bộ dữ liệu từ b1_variants_reliability_*.csv (chạy sau variants)
python -m lmsrag.mastery.zpd --dataset assist2009                                # P2-04: ZPD theo p̂(u, i) so với hàm ngưỡng cũ
python -m lmsrag.sim.tune_proposed                                               # P2-08: chọn tham số ProposedPolicy trên world tune
python -m lmsrag.retrieval.pool_runs --config configs/data.yaml                 # P2-02: top-10 của bm25, lsa, bge_ce, adaptive_old (bge_ce/adaptive_old cần HuggingFace)
python -m lmsrag.labels.gold_pool                                                # P1-07: pool từ pool_runs của P2-02, phiếu gán
python -m lmsrag.labels.gold_finalize                                            # P1-07: κ, phân xử, đóng băng gold_v1.csv
python -m lmsrag.sim.calibrate --config configs/sim.yaml                        # P1-08: học sinh mô phỏng, so tỷ lệ đúng với Junyi
python -m lmsrag.sim.design_check --config configs/sim.yaml                   # P1-09: chọn cách giao kỹ năng (world chỉnh tham số)
python -m lmsrag.sim.run --config configs/sim.yaml --world tune                # P1-09: vòng kín trên world chỉnh tham số (final: sau Mốc B)
python -m lmsrag.stats.bootstrap --dataset assist2009                          # P2-10: bootstrap ghép cặp theo người học, Holm (kèm DKT/SAKT nếu có)
python -m lmsrag.retrieval.ltr --config configs/data.yaml                       # P2-05: LTR học trên log Junyi (validation), run cho truy vấn gold
python -m lmsrag.retrieval.gold_eval                                            # P2-05: chấm cuối trên gold-v1 (một lần)
python -m lmsrag.retrieval.ltr_ties                                             # P2-06: hòa điểm của LTR truy xuất và quy tắc phá hòa (chỉ validation)
python -m lmsrag.ranking.tasks --dataset assist2009 --cold                      # P2-06: xếp hạng bài tập (junyi2015/assist2012: --sample-users 4000)
python -m lmsrag.ranking.ablation --dataset assist2009                          # P2-07: ablation bộ xếp hạng bài tập
python -m lmsrag.retrieval.gold_ablation --encoder lexical                      # P2-07: ablation điểm truy xuất trên gold (--encoder bge cần HuggingFace)
python -m lmsrag.kaggle_bundle pack D:\kaggle_bundle.zip                        # gói dữ liệu cho notebooks/kaggle_*.ipynb (LightGCN, DKT/SAKT)
python -m lmsrag.kaggle_bundle unpack D:\results_lightgcn.zip                   # đưa kết quả Kaggle về repo
```

Đầu ra: `lmsrag/artifacts/v2/interactions_<dataset>.parquet` (không commit) và bảng báo cáo `reports/tables/a1_*.csv`.

ASSISTments và Khan Academy sample data được lưu trong repository. GSM8K và MATH được tải vào `lmsrag/data/raw/`; các tệp đó và output sinh ra trong `lmsrag/artifacts/` không được commit, vì có thể tạo lại bằng các lệnh trên. Cần kết nối Internet khi tải corpus lần đầu.

## Layer 3–4: truy xuất thích ứng và gợi ý bài tập

Layer 3 dùng `AdaptiveRetriever`: bắt buộc lọc chính xác theo subject + grade, có thể giới hạn thêm `target_skill`, sau đó dense search bằng chính embedder đã tạo index và Cross-Encoder reranking. Lần đầu dùng Cross-Encoder cần tải model đã cấu hình từ Hugging Face. Ví dụ:

```python
from lmsrag.layer2_embedding.index import load_and_verify
from lmsrag.layer3_retrieval.retriever import (
    AdaptiveRetriever, CrossEncoderReranker, load_query_encoder,
)

store, _ = load_and_verify()
retriever = AdaptiveRetriever(store, load_query_encoder("lsa"), CrossEncoderReranker())
hits = retriever.retrieve(
    "How do I add fractions with different denominators?",
    target_subject="Mathematics",
    target_grade="lower_secondary",
    target_skill="Addition-and-Subtraction-Fractions",
)
```

Layer 4 dùng `HybridRecommender` để xếp hạng bài trong exercise bank theo semantic score, profile similarity được điều chỉnh bởi ZPD và CF. Các thành phần được đưa về [0,1]; `Score_profile` trong công thức hybrid là `normalized_profile_cosine * zpd_score`. Nếu chưa có mastery theo kỹ năng, hệ thống dùng accuracy toàn cục của người học; với cold start dùng mastery trung tính 0.5 và ghi rõ nguồn fallback trong kết quả. Do log ASSISTments không dùng cùng ID bài với kho GSM8K/MATH/Khan, CF ở đây là **canonical-skill-level**, không phải item-level. CF chỉ fit từ tương tác `history`, learner state dùng output lịch sử của Layer 1. Khung khởi tạo:

```python
import json
from lmsrag import config, data
from lmsrag.layer1_data.state_store import StateStore
from lmsrag.layer2_embedding.index import load_and_verify
from lmsrag.layer3_retrieval.retriever import load_query_encoder
from lmsrag.layer4_recommender import HybridRecommender
from lmsrag.skill_mapping import SkillMapper

store, _ = load_and_verify()
bank = [json.loads(line) for line in (config.ART / "exercise_bank.jsonl").read_text(encoding="utf-8").splitlines() if line]
catalog = json.loads(config.SKILL_CATALOG_JSON.read_text(encoding="utf-8"))
logs = data.load_logs(SkillMapper())
recommender = HybridRecommender(store, bank, catalog, logs)
state_store = StateStore(config.ART / "learner_state.sqlite")
state = state_store.get(user_id=123)  # for a read-only/offline demonstration
encoder = load_query_encoder("lsa")
query_vector = encoder.encode_queries(["Practice adding fractions"])[0]
recommendations = recommender.recommend(
    user_id=123,
    state=state,
    query_vector=query_vector,
    target_subject="Mathematics",
    target_grade="lower_secondary",
    target_skill="Addition-and-Subtraction-Fractions",
    top_k=5,
)
state_store.close()
```

Bài đã có trong `state.seen` được loại mặc định; có thể truyền `seen_item_ids` để ghi đè.

Để chuẩn bị context Layer 5, `LearnerState.context_snapshot()` cung cấp accuracy, consistency, pace, canonical mastery và danh sách kỹ năng yếu/mạnh ở dạng JSON-safe. Để chạy feedback Layer 6, dùng một DB live riêng để Layer 1 có thể rebuild snapshot lịch sử mà không xóa tiến độ online. Khởi tạo DB live một lần từ snapshot:

```python
state_store = StateStore(config.ART / "learner_state_live.sqlite")
if state_store.count() == 0:
    state_store.initialize_from_snapshot(config.ART / "learner_state.sqlite")
```

Ghi kết quả chấm theo `canonical_skill_tag` của bài, không ánh xạ ngược tùy tiện sang một source skill ID ASSISTments. `StateStore.apply_canonical_event` cập nhật EMA, trọng số profile theo difficulty bucket, danh sách weak/strong canonical skills và `seen`; các đề xuất tiếp theo sẽ ưu tiên canonical mastery/profile vừa cập nhật:

```python
updated_state = state_store.apply_canonical_event(
    user_id=123,
    skill_tag="Addition-and-Subtraction-Fractions",
    score=0.0,  # auto-graded score in [0, 1]
    rt_ms=25_000,
    alpha=0.25,
    prior=0.5,
    bucket=1,  # 0 easy, 1 medium, 2 hard
    tau_base=25_000,
    task_id="T-123",
)
```

Đối với truy xuất, `load_query_encoder()` đọc loại embedder từ manifest; truyền loại khác sẽ báo lỗi thay vì tạo query vector trong không gian không khớp. Các learner state cũ vẫn đọc được; canonical fields mặc định rỗng và Layer 4 tiếp tục dùng EMA source-skill đã ánh xạ cho đến khi có event canonical.

## Layer 5–6: sinh nội dung và phản hồi thích ứng

Implementation có thể gọi trực tiếp qua `lmsrag.layer5_generation` (`GenerationContext`, `LLMGenerator`, `SocraticTutor`) và `lmsrag.layer6_feedback` (`FeedbackLoop`, `GradingResult`). Layer 5 dùng backend đã cấu hình; Layer 6 nhận `StateStore` live và trả learner state/snapshot mới sau khi chấm.

Tạo bộ yêu cầu cố định P3-02 (60 kỹ năng, 360 yêu cầu; seed lấy từ `configs/data.yaml`):

```powershell
python -m lmsrag.llm_eval.requests --config llm_eval
```

Tập `dev` và `eval` được chia theo kỹ năng; lệnh chỉ chấp nhận ghi lại `requests_v1.jsonl` nếu nội dung tái tạo trùng hoàn toàn.

Để chạy inference LLM local thật qua Layer 5 (không dùng mock), cài Ollama, pull model rồi chạy:

Mặc định dùng `qwen3:8b` (Q4_K_M khoảng 5,2 GB), đúng model chốt ở P3-03. Không dùng tag `qwen3:30b` vì đó là bản Thinking luôn bật suy nghĩ; nếu nhóm đổi sang 30B thì dùng `qwen3:30b-instruct` trên Kaggle T4 x2 (Quy ước chung mục 6).

```powershell
$env:OLLAMA_HOST = "127.0.0.1:11435"
$env:OLLAMA_MODELS = "D:\OllamaModels"
ollama pull qwen3:8b
ollama serve
```

Ở một PowerShell khác trong thư mục repository:

```powershell
./.venv/Scripts/python.exe -m lmsrag.layer5_generation.live_smoke_test --model qwen3:8b --base-url http://127.0.0.1:11435 --output output/layer5_live_llm_smoke_test.json
```

Lệnh này gọi model local thật, kiểm tra schema qua Layer 5 và lưu model, endpoint, thời gian chạy cùng kết quả vào JSON.

### Ba điều kiện LLM (P3-03)

C1 là LLM thuần (không tài liệu, không hồ sơ). C2 dùng top-5 của `bge_ce` (RAG truyền thống, không hồ sơ, không ZPD). C3 là hệ đề xuất: truy xuất thích ứng P2-06, hồ sơ người học, chọn bài gốc theo ZPD. Cả ba dùng chung khung prompt của `LLMGenerator` và chung tham số `run.generator` trong `configs/llm_eval.yaml` (`qwen3:8b`, `think: false`, temperature 0,7, top_p 0,9, ngữ cảnh 4.096, tối đa 768 token, seed 0–4). Chi tiết cách dựng ngữ cảnh ở docstring của `lmsrag/llm_eval/contexts.py`.

Phần cần GPU chạy trên Kaggle bằng `notebooks/kaggle/llm_eval.ipynb`. Phần tính chỉ số chạy trên máy:

```powershell
python -m lmsrag.llm_eval.kaggle pack D:\llm_eval_bundle.zip       # cần corpus v2 trong lmsrag/artifacts/v2
# Kaggle: lmsrag.llm_eval.retrieval_runs, rồi lmsrag.llm_eval.run generate | solve | judge | models
python -m lmsrag.llm_eval.kaggle unpack D:\llm_runs.zip
python -m lmsrag.llm_eval.scoring --split dev                       # eval: chỉ sau Mốc B, với tag final-config
```

`scoring` ghi `reports/tables/d_llm_auto.csv` (mỗi điều kiện × chế độ × chỉ số: trung bình các seed, độ lệch chuẩn giữa seed) và, với `--split eval`, ghi thêm `reports/tables/d_llm_h7.csv` (bootstrap ghép cặp theo yêu cầu, hiệu chỉnh Holm). H7c kiểm định C3 − C2 bằng LLM-judge cùng nhóm hiệu chỉnh với H7a và H7b. Các tệp `lmsrag/artifacts/v2/llm_runs/*.jsonl` chứa `answer_key`, nên giữ riêng tư. [Phương án H7](prereg/hypotheses.md)

Trên Kaggle T4 x2, notebook mở một server Ollama cho mỗi GPU (`OLLAMA_PER_GPU = True`) và truyền cả hai cho `run.py --ollama http://127.0.0.1:11434,http://127.0.0.1:11435`. Mọi điều kiện × seed dùng chung một hàng chờ, 6 lời gọi song song mỗi server. Mỗi bản ghi tốn khoảng 15,7 giây GPU, nên tập `eval` (4.500 bản ghi) cần khoảng 20 giờ, chia 3 phiên chạy nền: `SEEDS = "0 1"`, `"2 3"`, `"4"`. Nếu một phiên bị dừng, gắn `llm_runs.zip` của phiên đó làm input rồi chạy lại: notebook chép kết quả cũ vào, và mỗi bước chỉ làm phần còn thiếu. Khi chạy thử trên `dev`, dùng phiên tương tác (chế độ chạy nền phải xếp hàng 1–1,5 giờ) và tắt phiên khi xong. Số đo của các lần chạy thử ở `lmsrag/data/cards/llm_eval.md` mục 4.

### Đánh giá của người cho LLM (P3-04)

Người 1 và Người 2 chấm độc lập ba phiếu không cho biết điều kiện; hướng dẫn và rubric ở `lmsrag/data/labels/d_<phiếu>_HUONG_DAN.md`, thiết kế ở `lmsrag/data/cards/human_eval.md`.

```powershell
python -m lmsrag.llm_eval.human_eval sheets --sheet grounding --split dev     # 100 câu C2/C3, chọn grounding_primary trước eval
python -m lmsrag.llm_eval.human_eval agree --sheet grounding --split dev      # κ, phiếu phân xử; khi đủ final: so với NLI và LLM-judge
python -m lmsrag.llm_eval.human_eval sheets --sheet difficulty --split eval   # sau lần chạy eval: 100 bài practice
python -m lmsrag.llm_eval.human_eval sheets --sheet socratic --split eval     # 60 hội thoại
```

## Chạy luồng học terminal Layer 1–6

Luồng terminal (`LearningPipeline`, `python -m lmsrag.app`) là nguyên mẫu trên mô hình v1: sinh bài riêng cho từng học sinh, không qua bước giáo viên duyệt. Bản triển khai và được đánh giá là dịch vụ v2 ở mục sau. Để chạy hai vòng của dịch vụ v2 trên Kaggle, xem mục [Chạy dịch vụ v2 trên Kaggle](#chạy-dịch-vụ-v2-trên-kaggle).

Build dữ liệu và index một lần (Layer 1–2):

```powershell
python -m pip install -r requirements.txt
python -m lmsrag.data_tools.download_data
python -m lmsrag.layer1_data.build
python -m lmsrag.layer2_embedding.build --embedder lsa
```

Khởi động Ollama trong một PowerShell riêng:

```powershell
$env:OLLAMA_HOST = "127.0.0.1:11435"
ollama pull qwen3:8b
ollama serve
```

Trong PowerShell khác, tại thư mục repository, cấu hình backend và bắt đầu phiên học:

```powershell
$env:LLM_BACKEND = "ollama"
$env:GENERATION_MODEL = "qwen3:8b"
$env:OLLAMA_BASE_URL = "http://127.0.0.1:11435"
python -m lmsrag.app --user-id 123 --skill Addition-and-Subtraction-Fractions
```

Có thể truyền `--query`, `--subject`, hoặc `--grade`; mặc định query được tạo từ skill, môn là `Mathematics`, lớp là `lower_secondary`, và mode là `practice`. Skill cần dùng canonical tag đã có trong corpus. Nhập câu trả lời để chấm và cập nhật learner state; nhập `:quit` để giữ bài đang chờ cho lần chạy tiếp theo.

Ứng dụng nối retrieval, gợi ý bài, sinh nội dung và feedback cho từng lượt học. Snapshot offline `learner_state.sqlite` không bị ghi đè; state online và bài đang chờ được lưu tại `lmsrag/artifacts/learner_state_live.sqlite`. Bài chưa có answer key tự động sẽ không được phát; câu trả lời không chấm được sẽ chuyển sang `needs_review` mà không cập nhật mastery. MVP hiện chấm một lần cho mỗi bài và chưa tự chấm bài tự luận/Socratic nhiều lượt. Lần đầu tạo retriever có thể cần tải Cross-Encoder model từ Hugging Face.

## Moodle REST service (P3-05)

Service FastAPI nằm trong `lmsrag.service`. PostgreSQL được dùng khi deploy; SQLite được hỗ trợ cho kiểm thử. Schema SQL ban đầu ở `sql/001_init.sql`.

Từ 03/12/2026 service mặc định chạy **mô hình v2** (`SERVICE_MODELS=v2`), tức các mô hình đã chốt ở tag `final-config`; mã ở `lmsrag/service/models_v2.py`. Nội dung là corpus v2 và ngân hàng bài v2. Từ 07/12/2026 truy xuất mặc định là `adaptive_old` không có CF (cấu hình khuyến nghị trong `reports/FINAL_CONFIG.md`): BGE lấy 50 bài giải mẫu của kỹ năng, cross-encoder chấm lại, rồi điểm 0,35·ngữ nghĩa + 0,65·hồ sơ × ZPD, đúng như hệ đã chấm trên tập vàng (trùng top 10 ở 180/180 truy vấn). Vector BGE của bài giải mẫu nằm trong `models/service_v2_bge.npz`; container tải BGE và cross-encoder vào `HF_HOME` ở lần khởi động đầu. Đây là bộ truy xuất duy nhất của service: từ 11/12/2026 công tắc `SERVICE_RETRIEVAL=adaptive_ltr` (bộ xếp hạng LTR của tag `final-config`, truy xuất mà điều kiện C3 đã dùng) đã bỏ; LTR chỉ còn trong thực nghiệm (Phụ lục D). Mastery là EMA alpha 0,1, bắt đầu từ mức trung bình của kỹ năng trên Junyi (P2-03). Bài được xếp theo |p̂ − 0,7|, với p̂ hiệu chỉnh theo bài (P2-03 `+item`) và vùng ZPD [0,5; 0,8] (P2-04). Khi sinh bài, mô hình nhận top 5 của bộ truy xuất, bỏ tài liệu của chính bài gốc, như điều kiện C3. Tham số được đóng băng vào `lmsrag/artifacts/v2/models/service_v2.json` kèm mã băm của mọi đầu vào. Service không khởi động nếu corpus, ngân hàng bài hoặc vector BGE đã khác lúc dựng file này; khi đó dựng lại bằng `python -m lmsrag.service.models_v2 build`. Đặt `SERVICE_MODELS=v1` để chạy pipeline cũ; pipeline này cần artifacts Layer 1–2 và dữ liệu ASSISTments. `/health` trả `{"status": "ok", "models": "v2"}`. Vì corpus v2 không có khối lớp, `/generate` bỏ qua `grade`. Plugin không có ô Grade.

### Chạy bằng Docker Compose

Tạo `.env` ở thư mục gốc từ mẫu, rồi thay các giá trị giả bằng mật khẩu, bearer token và salt riêng, ngẫu nhiên, tối thiểu 32 ký tự. Để `POSTGRES_PASSWORD` chỉ gồm ký tự chữ và số vì giá trị được dùng trong SQLAlchemy URL. Không commit `.env`; không dùng chung token với salt.

```powershell
Copy-Item deploy\.env.example .env
# Sửa .env: đặt POSTGRES_PASSWORD, SERVICE_TOKEN và LEARNER_ID_SALT riêng biệt.
docker compose -f deploy\docker-compose.yml up --build
```

Compose khởi động PostgreSQL, chờ DB khỏe rồi chạy API tại `http://localhost:8800` (đổi bằng `SERVICE_PORT` trong `.env`; plugin Moodle trong container gọi `http://host.docker.internal:8800`). Endpoint `/health` không yêu cầu xác thực; các endpoint còn lại yêu cầu `Authorization: Bearer <SERVICE_TOKEN>`. Ví dụ PowerShell:

```powershell
$headers = @{ Authorization = "Bearer <SERVICE_TOKEN>" }
Invoke-RestMethod -Method Post -Uri http://localhost:8800/recommend `
  -Headers $headers -ContentType "application/json" `
  -Body '{"user_id":"moodle-user-123","skill_tag":"Unit-Rate","k":5}'
```

API hiện có `GET /skills`, `POST /rounds`, `POST /rounds/plan`, `POST /recommend`, `POST /generate`, `GET /tasks/{task_id}`, `GET`/`POST /tasks/{task_id}/review`, `POST /tasks/rank`, `POST /submit`, `GET /profile/{user_id}`, `POST /profiles`, `POST /tutor` và `POST /sync`. Moodle sinh bài chỉ qua vòng sinh `POST /rounds` (cần v2): giáo viên chọn kỹ năng, chế độ, số bài mỗi nhóm, còn mức khó do dịch vụ tính từ dữ liệu lớp (`lmsrag/service/flow.py`). `POST /generate` (sinh ở một độ khó cho trước) chỉ còn cho pipeline v1 và kiểm thử; plugin không gọi. Ba endpoint khác phục vụ Moodle:

- `POST /tasks/rank` xếp các bài đã duyệt của một khóa cho một học sinh bằng bộ xếp bài của Tầng 4. Mỗi bài có lý do kèm theo: mastery, Δ, p̂, điểm ZPD và nhãn `zpd_band`. Với v2, CF, điểm ngữ nghĩa và điểm hồ sơ là `null`.
- `POST /profiles` trả mastery của nhiều học sinh trong một lần gọi.
- `GET /tasks/{task_id}` trả bài công khai, kèm chế độ và các đoạn được trích dẫn.

`POST /tutor` chấm mỗi tin nhắn của hội thoại Socratic bằng đáp án ở máy chủ. Đúng đáp án cuối thì kết thúc phiên. Chưa đúng thì LLM trả lời bằng prompt đã đánh giá ở P3-03 (`build_reply_prompt`). Câu trả lời bị loại và hỏi lại, tối đa 3 lần, nếu sai lược đồ, nếu mô hình tự báo có đáp án, hoặc nếu bộ phát hiện lộ đáp án của P3-03 tìm thấy đáp án. Khi đó, hoặc khi không gọi được LLM, gợi ý soạn sẵn của bài được dùng thay. Một phiên tối đa 4 lượt. `decision_log.reasons.reply` ghi nguồn trả lời (`llm` hoặc `state_machine`) và lý do dùng gợi ý soạn sẵn.

Bài sinh ra ở trạng thái `draft`; giáo viên phải duyệt trước khi học viên gửi đáp án. `answer_key` chỉ lưu nội bộ và không xuất hiện trong response task. Moodle ID được HMAC-SHA256 bằng `LEARNER_ID_SALT` trước khi lưu; giữ salt ổn định để tra lại đúng learner sau khi service restart. Submit cần `idempotency_key`; replay cùng key và cùng payload trả lại kết quả cũ, không cập nhật mastery lần hai.

### Chạy dịch vụ v2 trên Kaggle

`notebooks/kaggle_tutor_pipeline_v2.ipynb` chạy `ServiceEngine` + `V2Pipeline` trong notebook, lưu vào SQLite, với `qwen3:8b` qua Ollama trên GPU T4. Notebook chạy vòng giáo viên (sinh bài, duyệt), vòng học (xếp hạng, nộp bài, xếp lại) và một hội thoại Socratic, rồi ghi `decision_log.csv`. Notebook cần 4 tệp mô hình v2 làm dataset đầu vào:

```powershell
Compress-Archive -Force -DestinationPath D:\lmsrag_v2_serving.zip -Path `
  lmsrag\artifacts\v2\corpus_chunks.jsonl, lmsrag\artifacts\v2\exercise_bank_v2.jsonl, `
  lmsrag\artifacts\v2\models\b3_ltr.txt, lmsrag\artifacts\v2\models\service_v2.json, `
  lmsrag\artifacts\v2\models\service_v2_bge.npz
```

### Kiểm thử và đo độ trễ

Chạy test tập trung:

```powershell
.\.venv\Scripts\python.exe -m pytest lmsrag\tests\test_service.py lmsrag\tests\test_layer5_6.py -q
```

Nếu Windows Application Control chặn extension nhị phân của Python, chạy cùng bộ test trong Linux test image (không cài PyTorch/CUDA):

```powershell
docker build --target service-test -t rag-ai-tutor-service-test .
docker run --rm rag-ai-tutor-service-test
```

Đo p50/p95 cho 200 request `POST /recommend` (độ trễ API, tổng service và từng stage từ `decision_log`). Chạy từ thư mục gốc với cùng biến môi trường `SERVICE_TOKEN`, `LEARNER_ID_SALT` và `DATABASE_URL` mà service đang dùng:

```powershell
docker compose -f deploy\docker-compose.yml exec service `
  python -m lmsrag.service.benchmark `
  --user-id benchmark-learner --skill-tag Unit-Rate --requests 200
```
