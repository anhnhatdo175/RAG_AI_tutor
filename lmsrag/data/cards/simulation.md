# Bộ học sinh mô phỏng (A6, P1-08) và thí nghiệm vòng kín (C5, P1-09)

Học sinh ảo có tham số thật đã biết, để đo hệ thống chọn bài có rơi đúng vùng ZPD không (P1-09). Mọi kết quả chạy trên
bộ này là **kết quả mô phỏng**, không phải kết quả trên người học thật.

- **Mã:** `lmsrag/sim/model.py` (mô hình, hiệu chỉnh), `lmsrag/sim/env.py` (môi trường), `lmsrag/sim/calibrate.py`
  (kiểm tra và bảng báo cáo). Cấu hình: `configs/sim.yaml`. Test: `lmsrag/tests/test_sim.py`.
- **Đầu vào (không commit):** kho bài tập `lmsrag/artifacts/v2/exercise_bank_v2.jsonl` (P1-04, sau quyết định P1-06)
  và phần **history** của `interactions_junyi2015.parquet` (P1-03).
- **Báo cáo:** `reports/tables/a6_sim_calibration.csv`, `a6_sim_learning.csv`, `a6_sim_items.csv`.

## Mô hình

```text
Xác suất đúng      P(u, i) = g_i + (1 − g_i − s_i) · σ(a_i · (θ_{u,k} − b_i)),   k = skill_tag của bài i
Độ khó bài         b_i = logit(1 − p_correct_hist_i), p cắt về [0,01; 0,99]       (bài có số liệu Junyi, bậc 1)
                   b_i = Q_b(difficulty_i), ánh xạ phân vị                         (bài bậc 2 và 3)
Độ phân biệt       a_i ~ LogNormal(0; 0,3), rút một lần theo world_seed = 2026
Guess, slip        g_i = 0,20 nếu answer_type = radio (chọn đáp án), 0,02 với bài điền; s_i = 0,05
Người học          θ_{u,k} ~ Normal(μ_k, 1), độc lập giữa các kỹ năng
Hiệu chỉnh μ_k     (1/|I_k|) Σ_{i∈I_k} E_θ[P(θ, i)] = tỷ lệ đúng của kỹ năng k trong history Junyi
Tốc độ học         η_u ~ Uniform(0,0218; 0,0871), một giá trị cho mọi kỹ năng của người học (xem "Tốc độ học")
Học sau mỗi lượt   θ_{u,k} ← θ_{u,k} + η_u · G(P),  P tính trước lượt đó, cập nhật dù đúng hay sai
```

| Quy tắc học | G(P) | Lý do |
|---|---|---|
| `flat` | 1 | Học như nhau dù bài dễ hay khó |
| `info` | 4 · P · (1 − P) | Học nhiều nhất ở bài vừa sức theo lý thuyết thông tin, đỉnh tại P = 0,5 |
| `zpd` | exp(−(P − 0,7)² / (2 · 0,15²)) | Giả định ZPD của đề tài |

Quy tắc `zpd` cho hệ nhắm vào 0,7 lợi thế sẵn có. Vì vậy kết luận "hiểu đúng vùng ZPD" chỉ dựa vào tỷ lệ bài có
`true_p` trong [0,6; 0,8] (không phụ thuộc quy tắc học), còn kết luận "học nhanh hơn" phải nêu rõ đúng với quy tắc nào.

Chi tiết cài đặt:

- **Ánh xạ phân vị cho bài không có số liệu Junyi.** Lấy các bài bậc 1, sắp xếp riêng `difficulty` và b, nội suy
  tuyến tính, giữ nguyên ở hai đầu. Ánh xạ đơn điệu, nên trong mọi nguồn `difficulty` cao hơn thì b cao hơn. Với bài
  bậc 1, `difficulty` là hạng của 1 − p, nên ánh xạ trả lại đúng b của chúng. Ánh xạ fit trên cả kho, trước khi lọc kỹ năng.
- **Kỳ vọng theo θ** tính bằng cầu phương Gauss–Hermite 64 nút; μ_k tìm bằng chia đôi trên [−10; 10] (tỷ lệ đúng tăng theo μ).
- **Bài vào mô phỏng:** bài có `skill_tag` có ít nhất 200 lượt trong history Junyi (`min_junyi_responses`). Bài thuộc
  nhiều kỹ năng chỉ dùng `skill_tag` (phần tử đầu của `skill_tags`).
- **"Tỷ lệ đúng ban đầu" của mô phỏng** là trung bình đều trên các bài của kỹ năng; Junyi thì theo số lượt làm từng
  bài. Hai cách lấy trung bình này khác nhau khi chính sách chọn bài không đều.

## Môi trường (`env.py`)

| Hàm | Ai được gọi | Trả về |
|---|---|---|
| `reset(seed)` | chính sách | rút θ_{u,k} và η_u cho `n_learners` người học |
| `catalog` | chính sách | bảng bài công khai: `item_id`, `skill_tag`, `source`, `difficulty`, `difficulty_level`, `difficulty_tier`, `difficulty_reliable`, `answer_type`, `khan_slug`, `problem_type`; không có a, b, g, s |
| `observe(u)` | chính sách | các lượt đã làm: `(t, item_id, correct)`; không có θ, η hay P |
| `step(u, item_id)` | chính sách | 0/1, rồi cập nhật θ |
| `true_p(u, item_id)` | chỉ để tính chỉ số | P hiện tại |
| `true_theta(u, skill_tag)` | chỉ để tính chỉ số | θ hiện tại (cho chỉ số "tăng mastery" của P1-09) |

Số ngẫu nhiên: `reset(seed)` rút mọi người học từ một bộ sinh, nên cùng seed thì cùng người học ở cả ba quy tắc học.
Mỗi người học có luồng đúng/sai riêng (`SeedSequence(seed).spawn`), nên đúng/sai của một người chỉ phụ thuộc seed và
các bài người đó được giao, không phụ thuộc thứ tự chính sách đi qua các người học. `world_seed` cố định bài (a_i);
P1-09 chỉnh tham số trên `world_seed + 1` = 2027 và chạy cuối trên 2026.

## Quy mô

| Nguồn | Bậc độ khó | Bài trong kho | Bài vào mô phỏng | b: p10 / trung vị / p90 |
|---|---:|---:|---:|---|
| Khan, từ Junyi | 1 | 1.273 | 1.273 | −1,93 / −1,01 / 0,00 |
| Khan, từ số bước gợi ý | 2 | 791 | 476 | −1,13 / −0,88 / −0,67 |
| GSM8K | 3 | 1.892 | 1.193 | −1,48 / −1,04 / 0,00 |
| **Tổng** | | **3.956** | **2.942** | |

83 kỹ năng (59 tag chuẩn, 24 tag `junyi:<topic>`); số bài mỗi kỹ năng: trung vị 16, ít nhất 4, nhiều nhất 462
(Percent-Of). Bỏ 1.014 bài: 950 bài của 42 tag không có lượt nào trong Junyi (lớn nhất là Unit-Rate, 627 bài GSM8K;
các tag `khan:<slug>`), và 64 bài của 5 tag có dưới 200 lượt (Parallel-and-Perpendicular-Lines 80 lượt,
Area-Irregular-Figure 126, Solving-for-a-variable 130, Finding-y-intercept-from-Linear-Equation 103, Intercept 30).

## Kiểm tra

Chạy `python -m lmsrag.sim.calibrate --config configs/sim.yaml` (khoảng 20 giây). Ngày 20/11/2026:

- **Tỷ lệ đúng ban đầu theo kỹ năng so với Junyi:** 10.000 người học ảo (seed 0), mỗi người làm một bài ngẫu nhiên
  của từng kỹ năng qua `step`. |mô phỏng − Junyi| trung bình 0,0035, lớn nhất **0,0125**
  (Multiplying-non-Monomial-Polynomials); không kỹ năng nào lệch ≥ 0,05. Theo công thức (cầu phương), lệch lớn nhất
  là 0,0045. Đó là ở Area-Parallelogram: Junyi đúng 0,955, vượt mức trần 1 − s = 0,95 của mô hình, nên μ chạm biên 10.
  Tỷ lệ đúng Junyi của 83 kỹ năng: từ 0,357 (Percent-Of) đến 0,955, trung vị 0,767. Bảng: `a6_sim_calibration.csv`.
- **Test (`test_sim.py`):** cùng seed cho cùng chuỗi, kể cả khi đổi thứ tự đi qua người học; đúng/sai khớp `true_p`
  trên 10.000 lượt trong 4 sai số chuẩn, cả trên toàn bộ và theo từng khoảng P; `observe` chỉ trả `(t, item_id,
  correct)`; `catalog` không có a, b, g, s; mỗi lượt chỉ θ của kỹ năng vừa làm thay đổi, đúng một lượng η · G(P).

## Tốc độ học (chọn η)

Kế hoạch: η_u ~ Uniform(0,02; 0,08), "chọn sao cho học sinh trung bình cần khoảng 30 lượt để lên một đơn vị θ".

- **Cách đo:** số lượt đến khi θ_{u,k} tăng 1 đơn vị; 1.000 người học, mỗi người một kỹ năng ngẫu nhiên, bài rút ngẫu
  nhiên trong kỹ năng đó (như chính sách `random` của P1-09). "Học sinh trung bình" = trung vị gộp cả ba quy tắc học,
  vì ba quy tắc dùng chung một phân phối η. Người không đạt trong 400 lượt được tính là trên trung vị.
- **Cách tìm** (`python -m lmsrag.sim.calibrate --tune-eta`): giữ tỷ lệ cận trên / cận dưới = 4 như kế hoạch, co giãn
  cả khoảng bằng chia đôi trên log(hệ số), tìm trên `world_seed + 1` = 2027 để world chạy cuối không tham gia chọn η.
  Mỗi lần thử dùng cùng người học và cùng lượt rút bài (seed 0), nên các lần so được với nhau. Nhật ký:
  `a6_sim_eta_tuning.csv`.
- **Kết quả:** hệ số 1,089, làm tròn thành **η ~ U(0,0218; 0,0871)**. Khoảng của kế hoạch cho 33 lượt; khoảng mới cho
  30 lượt, cả trên world 2027 (dùng để tìm) và world 2026 (kiểm tra).

Theo từng quy tắc, với η mới (`a6_sim_learning.csv`, world 2026):

| Quy tắc | Bài ngẫu nhiên trong kỹ năng: trung vị | Trung bình (người đạt) | Đạt trong 400 lượt | Nếu P luôn = 0,7: trung bình qua người học |
|---|---:|---:|---:|---:|
| `flat` | 19 | 21,9 | 100% | 21,2 |
| `info` | 40 | 51,2 | 100% | 25,3 |
| `zpd` | 38 | 49,1 | 99,0% | 21,2 |

Với `info` và `zpd`, bài ngẫu nhiên cho học chậm gấp đôi bài vừa sức. Khoảng cách đó chính là chỗ để chính sách chọn
bài tạo khác biệt trong P1-09. Với 50 lượt, người học trung bình tăng khoảng 1,3–2,6 đơn vị θ, tùy quy tắc và chính sách.

## Thí nghiệm vòng kín (P1-09, C5)

`lmsrag/sim/run.py`, chính sách baseline ở `lmsrag/sim/baselines.py`, cấu hình ở mục `closed_loop` của `sim.yaml`.

- **Thiết kế:** 1.000 học sinh × 50 lượt × 5 seed (0–4) × 3 quy tắc học. Mỗi học sinh luyện một kỹ năng, rút đều
  trong các kỹ năng mà học sinh đó **chưa thành thạo** trước lượt 1 (`skill_assignment: uniform_unmastered`, chọn ở
  mục "Chọn thiết kế" bên dưới). Cùng một seed thì mọi chính sách và mọi quy tắc gặp cùng học sinh, cùng kỹ năng, nên
  chênh lệch giữa hai chính sách là ghép cặp theo học sinh.
- **Giao diện chính sách** (như P2-08): `choose(observed_history, candidate_items) -> item_id`.
  `observed_history` là `observe(u)`; `candidate_items` là các dòng công khai của `catalog` thuộc kỹ năng đang luyện.
  Bài trả về phải nằm trong danh sách đó, nếu không thì `run.py` báo lỗi. `reset(seed)` được gọi trước mỗi seed nếu
  chính sách có hàm này. `ProposedPolicy` được tạo bằng `ProposedPolicy.from_config(cfg, catalog)` nếu có, nếu không
  thì bằng `ProposedPolicy()`.
- **Chính sách:** cả ba baseline đưa bài học sinh đã gặp ít lần nhất trước, nên một bài chỉ lặp lại khi các bài cùng
  hạng đã được đưa đủ.
  - `random`: một bài ngẫu nhiên.
  - `fixed`: luôn mức khó 3. Kỹ năng không có bài mức 3 thì dùng mức gần nhất có bài; nếu cách đều hai phía thì lấy
    mức thấp hơn.
  - `most_popular`: bài có nhiều lượt nhất trong history Junyi, tính theo đơn vị (template, dạng bài), rồi theo
    template. Junyi ghi dạng bài lúc theo mã, lúc theo số thứ tự (`khan_problem_types.csv`), nên một đơn vị cộng cả
    hai cách ghi; 64,6% bài Khan có số lượt ở mức đơn vị. Bài GSM8K có số lượt 0 nên xếp cuối.
  - `proposed`: `ProposedPolicy` của P2-08 (Người 2, `lmsrag/sim/policies.py`): ước lượng mastery theo Elo và chọn
    bài theo xác suất đúng dự đoán gần 0,7. Tham số chọn ngày 26/11/2026 trên world 2027 bằng
    `python -m lmsrag.sim.tune_proposed` (`proposed_params` trong `sim.yaml`, nhật ký `c5_proposed_tuning_tune.csv`).
  - `oracle` (dòng tham chiếu, `references`): đọc P thật của mọi bài ứng viên và đưa bài có P gần 0,7 nhất,
    được lặp bài. Đây là trần của tỷ lệ trúng ZPD có thể đạt, không phải một chính sách, và không nằm trong H6.
- **Chỉ số:**

| Chỉ số | Định nghĩa |
|---|---|
| `zpd_hit_rate` | Tỷ lệ lượt có `true_p` trong [0,6; 0,8], tính trước khi trả lời |
| `mastery_gain` | θ sau lượt 50 trừ θ trước lượt 1, trên kỹ năng được luyện |
| `turns_to_mastery` | Lượt đầu tiên mà sau đó σ(a_m(θ − b_m)) ≥ 0,95 ở bài trung vị m (b trung vị) của kỹ năng; chưa đạt thì ghi 50 (`not_mastered` = 1); đạt từ đầu thì ghi 0 (`mastered_at_start` = 1) |

  **Lệch so với kế hoạch:** kế hoạch ghi "P đúng ở bài trung vị ≥ 0,95". Điều này không bao giờ xảy ra, vì P < 1 − s
  = 0,95. Ngưỡng vì vậy đặt trên phần của P không kể guess và slip, tương đương P ≥ 0,904 với bài điền và P ≥ 0,9125 với
  bài radio.
- **Báo cáo:** trung bình qua 5 seed, độ lệch chuẩn qua seed, khoảng 95% bootstrap theo học sinh (1.000 lần lấy lại
  học sinh trong từng seed, cùng chỉ số lấy mẫu cho mọi chính sách). Bảng chênh lệch so với `fixed` (H6) có thêm
  p bootstrap hai phía để P2-10 hiệu chỉnh Holm. Mọi bảng có cột `label` = "Kết quả mô phỏng", và tiêu đề hình bắt đầu
  bằng chữ đó.
- **Quy trình:** `--world tune` chạy trên world 2027, dùng để chỉnh tham số của `proposed`; bảng có hậu tố `_tune`.
  `--world final` chạy một lần trên world 2026 sau Mốc B, bắt buộc đủ bốn chính sách và không nhận `--policies` hay
  `--n-learners`. Chạy đủ mất khoảng 3,5 phút cho ba baseline và oracle.

### Chọn thiết kế (cách giao kỹ năng)

Kế hoạch không nói học sinh luyện kỹ năng nào. Bản đầu rút đều trong 83 kỹ năng, và 25,5% học sinh luyện một kỹ năng
đã thành thạo từ đầu. Với họ, hầu như không bài nào có P trong vùng ZPD, nên mọi chính sách đều trượt và chênh lệch bị
loãng; ngoài ra không ai giao luyện một kỹ năng đã thành thạo. `lmsrag/sim/design_check.py` so bốn cách trên world
2027 (2 seed; ba baseline và oracle; `proposed` không tham gia nên việc chọn không thể có lợi cho nó), theo quy tắc ghi
**trước** khi chạy:

1. hợp lệ: không học sinh nào luyện kỹ năng đã thành thạo từ đầu;
2. độ nhạy: (oracle − `fixed`) trúng ZPD chia cho nửa độ rộng khoảng 95% ghép cặp, trung bình qua ba quy tắc;
3. hòa (trong 10%) thì chọn cách đơn giản hơn.

| `skill_assignment` | Thành thạo từ đầu | `fixed` trúng ZPD (flat / info / zpd) | oracle trúng ZPD | Độ nhạy |
|---|---:|---|---|---:|
| `uniform` (bản đầu) | 26,2% | 0,17 / 0,22 / 0,18 | 0,45 / 0,52 / 0,45 | 25,9 |
| `junyi` (theo số lượt Junyi) | 54,8% | 0,09 / 0,12 / 0,10 | 0,26 / 0,31 / 0,27 | 17,6 |
| **`uniform_unmastered`** | **0%** | 0,23 / 0,29 / 0,22 | 0,59 / 0,67 / 0,57 | **34,8** |
| `junyi_unmastered` | 0% | 0,18 / 0,24 / 0,20 | 0,50 / 0,59 / 0,51 | 31,0 |

Chọn `uniform_unmastered`. Rút theo số lượt Junyi gần thực tế hơn, nhưng dồn học sinh vào các kỹ năng dễ, phổ biến
(55% thành thạo từ đầu), và kém nhạy hơn cả khi đã loại kỹ năng thành thạo. Độ nhạy của cả bốn cách đều dư cho H6
(khoảng cách oracle − `fixed` lớn gấp 18–35 lần nửa khoảng tin cậy), nên điểm quyết định thực ra là quy tắc 1.
Bảng đầy đủ: `c5_design_check_tune.csv`. Việc chọn dùng tham số thật để dựng thí nghiệm (θ trước lượt 1), giống giáo
viên giao bài; chính sách vẫn chỉ thấy `observe(u)`.

### Lần chạy trên world chỉnh tham số (2027)

`c5_closed_loop_tune.csv`, 5 seed, khoảng 95% bootstrap theo học sinh. Ba baseline và oracle chạy ngày 20/11/2026;
dòng `proposed` thêm sau P2-08. Đây là kết quả mô phỏng, chưa phải lần chạy cuối:

| Quy tắc | Chính sách | Trúng ZPD | Tăng θ | Lượt đến thành thạo | Chưa đạt |
|---|---|---|---|---|---:|
| flat | random | 0,226 [0,221; 0,231] | 2,71 [2,68; 2,73] | 34,2 [33,7; 34,6] | 36,8% |
| flat | fixed | 0,231 [0,226; 0,237] | 2,71 [2,68; 2,73] | 34,2 [33,7; 34,6] | 36,8% |
| flat | most_popular | 0,223 [0,218; 0,228] | 2,71 [2,68; 2,73] | 34,2 [33,7; 34,6] | 36,8% |
| flat | proposed | 0,266 [0,260; 0,271] | 2,71 [2,68; 2,73] | 34,2 [33,7; 34,6] | 36,8% |
| flat | *oracle (trần)* | *0,585 [0,576; 0,594]* | *2,71 [2,68; 2,73]* | *34,2 [33,7; 34,6]* | *36,8%* |
| info | random | 0,290 [0,285; 0,296] | 1,52 [1,50; 1,54] | 42,3 [41,9; 42,6] | 67,3% |
| info | fixed | 0,295 [0,288; 0,301] | 1,51 [1,50; 1,53] | 42,2 [41,8; 42,5] | 67,2% |
| info | most_popular | 0,288 [0,282; 0,294] | 1,51 [1,50; 1,53] | 42,3 [42,0; 42,7] | 67,2% |
| info | proposed | 0,338 [0,332; 0,344] | 1,55 [1,54; 1,57] | 41,9 [41,6; 42,3] | 66,4% |
| info | *oracle (trần)* | *0,664 [0,655; 0,673]* | *1,92 [1,91; 1,94]* | *38,8 [38,4; 39,2]* | *53,1%* |
| zpd | random | 0,234 [0,228; 0,240] | 1,43 [1,41; 1,45] | 41,0 [40,6; 41,4] | 62,6% |
| zpd | fixed | 0,229 [0,223; 0,235] | 1,42 [1,41; 1,44] | 40,9 [40,5; 41,3] | 62,6% |
| zpd | most_popular | 0,232 [0,226; 0,237] | 1,43 [1,41; 1,44] | 41,0 [40,6; 41,4] | 62,7% |
| zpd | proposed | 0,280 [0,274; 0,286] | 1,55 [1,53; 1,56] | 40,5 [40,1; 40,9] | 60,4% |
| zpd | *oracle (trần)* | *0,571 [0,561; 0,580]* | *2,08 [2,06; 2,10]* | *36,5 [36,1; 36,9]* | *45,9%* |

- **Ba baseline gần như bằng nhau:** trúng ZPD chênh so với `fixed` không quá 0,8 điểm phần trăm. Với `flat`, tăng θ
  và số lượt giống hệt nhau ở mọi dòng, kể cả oracle, vì G = 1 nên θ tăng η_u mỗi lượt bất kể bài nào. Đây cũng là một
  kiểm tra của mã.
- **Trần:** oracle trúng ZPD 0,57–0,66, hơn `fixed` 0,34–0,37 (khoảng 95% rộng ±0,007). Trần thấp hơn 1 vì có kỹ năng
  mà không bài nào có P trong vùng: ở θ = μ_k, 77% kỹ năng có ít nhất một bài trong [0,6; 0,8], và P của các bài trong
  một kỹ năng trải rộng 0,21 (trung vị).
- **`proposed`:** trúng ZPD hơn `fixed` 3,4 / 4,4 / 5,1 điểm phần trăm (flat / info / zpd; khoảng 95% ghép cặp
  [3,1; 3,7], [4,1; 4,7], [4,8; 5,5]; `c5_closed_loop_vs_fixed_tune.csv`). Như vậy nó lấp 9,7% / 11,8% / 15,1% khoảng
  cách (proposed − fixed) / (oracle − fixed). Tăng θ hơn `fixed` 0,04 [0,035; 0,045] với `info` và 0,12 [0,11; 0,13]
  với `zpd`; với `flat` thì bằng nhau, như mọi chính sách. Tham số của `proposed` được chọn trên chính world này, nên
  các số trên lạc quan; kết luận H6 chỉ lấy từ lần chạy cuối trên world 2026.
- **Lượt đến thành thạo là chỉ số yếu ở 50 lượt:** 37–67% học sinh chưa đạt, nên trung bình gần như là số lượt bị cắt
  ở 50. Kết luận nên dựa vào trúng ZPD và tăng θ; chỉ số này giữ theo kế hoạch, kèm tỷ lệ chưa đạt.

## Thí nghiệm theo lớp (C6, thăm dò)

`lmsrag/sim/classes.py`, cấu hình ở mục `class_groups` của `sim.yaml`. Thiết kế đặt ngày 10/12/2026, **sau** H6 và không
đăng ký trước, nên đây là phân tích thăm dò: không thuộc H6, không vào họ Holm. Mọi bảng có `label` = "Kết quả mô
phỏng (thăm dò)".

- **Câu hỏi.** Dịch vụ hiện sinh bài cho cả lớp theo mức giáo viên chọn, rồi xếp các bài đã duyệt cho từng học sinh
  theo p̂ (Chương 3). Phương án B để hệ thống gợi ý mức: với mỗi học sinh tính độ khó d* mà tại đó p̂ = 0,7, chia lớp
  thành G nhóm, sinh K bài cho mỗi nhóm, giáo viên duyệt, rồi mỗi học sinh nhận bài đã duyệt có p̂ gần 0,7 nhất. Chia
  nhóm mất bao nhiêu so với sinh riêng cho từng học sinh? Được bao nhiêu so với một mức cho cả lớp? Kết quả phụ thuộc
  bao nhiêu vào việc bộ sinh giữ đúng độ khó được yêu cầu?
- **Thế giới.** World của H6 (bài, tham số thật, học sinh, quy tắc học) cộng thêm bài sinh. Với mỗi kỹ năng có một lưới
  độ khó yêu cầu 0,05; 0,10; …; 0,95, mỗi điểm 150 bản. Bài sinh là bài điền đáp án (g = 0,02, s = 0,05), với
  a_i ~ LogNormal(0; 0,3) rút từ một luồng ngẫu nhiên riêng. `difficulty` công khai của bài sinh là độ khó được yêu
  cầu: hệ thống tin bộ sinh, giống dịch vụ. Độ khó thật có ba trường hợp:
  - `exact`: đúng bằng độ khó yêu cầu (bộ sinh lý tưởng);
  - `qwen32b` (thêm ngày 11/12/2026): bộ sinh mà dịch vụ đang chạy, qwen3-32b hỏi theo kiểu C3 (H7 v2). Mức trung bình
    của kho ở mức yêu cầu 1–5 lấy đúng từ `generator_curves.json` của dịch vụ: 1,35 / 1,38 / 2,08 / 3,07 / 3,75, nội
    suy tuyến tính ở giữa. Độ lệch theo mức là độ lệch chuẩn của điểm chấm: 0,40 / 0,39 / 0,55 / 0,64 / 0,69. Các số
    này đọc là mức của kho, giống cách làm với `observed`. Không có người chấm bài của mô hình này: điểm đến từ judge đã
    quy về thang người, nên độ lệch gồm cả nhiễu của judge. Trong mô phỏng, độ khó thật trung bình nằm trong khoảng
    0,26–0,70, nên đường cong cho sinh khi d* trong khoảng 0,16–0,80, khớp với cổng của dịch vụ (0,15–0,80). Test
    `test_service_flow.py` kiểm tra số trong `sim.yaml` khớp với tệp đường cong của dịch vụ;
  - `observed`: như qwen3:8b trên phiếu chấm độ khó của người (`d_difficulty_eval`, 100 bài, trung bình hai người
    chấm): điểm chấm trung bình = 1,459 + 0,136 × mức yêu cầu, đổi sang mức của kho qua đường P1-06
    (điểm = 1,182 + 0,384 × mức, 75 bài Khan và GSM8K), rồi cộng N(0; 0,716²) mức, cắt về [1; 5]. Mức trung bình ở mức
    yêu cầu 1–5 là 1,08 / 1,43 / 1,78 / 2,14 / 2,49.
  - **Sửa 11/12/2026.** Phiếu chấm là thang tuyệt đối (số bước, độ trừu tượng), còn mức của kho là ngũ phân vị, nên
    điểm chấm không phải là mức của kho: bài mức 5 của kho chỉ được người chấm khoảng 3,1. Bản chạy ngày 10/12 coi điểm
    chấm là mức của kho (mức thật = 1,459 + 0,136 × mức yêu cầu + nhiễu, tức 1,60 → 2,14). C6 và C6b chạy lại với
    thang đã sửa; mọi dòng không dùng `observed` cho đúng từng số như trước. Độ nhiễu giữ 0,716 mức như trước: chính
    bài của kho cũng lệch 0,732 điểm quanh đường P1-06, nên điểm chấm không tách được phần nào của 0,716 là của bộ sinh.

  Mức và độ khó đổi qua lại bằng nội suy tuyến tính qua trung vị `difficulty` của từng mức trong ngân hàng (0,157 /
  0,413 / 0,626 / 0,727 / 0,875). Bộ eval LLM đổi mức thành trung vị độ khó của các worked example cùng kỹ năng, nên đây
  là một xấp xỉ chung cho mọi kỹ năng. Độ khó thật đổi sang b bằng chính ánh xạ difficulty → b của world. Bài sinh
  không làm đổi μ_k, học sinh, hay bài trung vị dùng cho "lượt đến thành thạo": `env.py` bỏ qua bài sinh khi tìm bài
  trung vị, và test kiểm điều này.
- **Lớp.** 40 học sinh liên tiếp thành một lớp (25 lớp), cùng luyện một kỹ năng trong 50 lượt, chia 10 buổi × 5 lượt.
  Kỹ năng của lớp được rút theo seed trong các kỹ năng mà dưới một nửa lớp đã thành thạo trước lượt 1
  (`class_skill: majority_unmastered`, bản theo lớp của `uniform_unmastered` ở H6). Học sinh đã thành thạo vẫn ở trong
  lớp, như ở lớp thật. Đầu mỗi buổi là một vòng sinh của giáo viên (kế hoạch của chính sách). Sau đó mỗi học sinh làm 5
  bài, chọn trong các bài mà kế hoạch đã mở cho học sinh đó.
- **Phía hệ thống** (mọi chính sách trừ `fixed` và oracle): dùng mô hình học sinh của `ProposedPolicy` (P2-08) với đúng
  tham số của H6, cập nhật trực tuyến: θ̂ theo Elo, b̂ = 0,5 · logit(difficulty), p̂ = σ(θ̂ − b̂); d*(θ̂) là nghiệm của
  p̂ = 0,7. Học sinh nhận bài có p̂ gần 0,7 nhất, cộng phạt 0,05 cho mỗi lần đã gặp bài đó (luật chọn của
  `ProposedPolicy`). Test kiểm rằng `bank` chọn đúng từng bài như `ProposedPolicy`.
- **Chính sách** (K = 5 bài cho mỗi nhóm mỗi buổi):

| Chính sách | Kế hoạch mỗi buổi | Bài giáo viên duyệt mỗi buổi |
|---|---|---:|
| `fixed` | Baseline H6: bài ngân hàng mức 3, chọn ngẫu nhiên | 0 |
| `bank` | Không sinh; mỗi học sinh chọn trong toàn bộ ngân hàng của kỹ năng (`proposed` của H6, chạy theo lớp) | 0 |
| `teacher_level1`…`5` | Dịch vụ hiện nay: giáo viên chọn một mức cho cả lớp, không có dữ liệu; độ khó = `LEVELS` trong `store.php` (0,1 / 0,3 / 0,5 / 0,7 / 0,9); form mặc định chọn mức 3 | 5 |
| `class_gen` | Phương án B với G = 1: d* tại trung vị θ̂ của cả lớp | 5 |
| `group2_gen`, `group3_gen` | Phương án B với G = 2 / 3: xếp lớp theo θ̂, chia đều, d* tại trung vị θ̂ của từng nhóm | 10 / 15 |
| `individual_gen` | K bài cho từng học sinh tại d* của chính học sinh đó, đưa vào kho chung của lớp | 200 |
| `individual_own` | Như trên, nhưng chỉ học sinh đó được dùng | 200 |
| `group3_bank` | Như `group3_gen`, nhưng lấy K bài ngân hàng gần d* nhất thay cho bài sinh | 15 |
| `group3_gen_observed` | `group3_gen` với bộ sinh `observed` | 15 |
| *`oracle_bank`, `oracle_gen`* | *Tham chiếu: bài có P thật gần 0,7 nhất trong ngân hàng / trong ngân hàng cộng một bài `exact` mỗi điểm lưới* | – |

  Trừ `individual_own`, mọi bài trong kho của lớp mở cho mọi học sinh của lớp, vì dịch vụ xếp tất cả bài đã duyệt của
  khóa học cho từng học sinh.
- **Chỉ số:** như H6, thêm `believed_hit_rate`: tỷ lệ lượt mà p̂ của hệ thống đặt bài trong [0,6; 0,8]. Đặt cạnh
  `zpd_hit_rate` (tính theo P thật), chỉ số này cho biết hệ thống tự tin quá mức đến đâu.
- **Báo cáo:** học sinh cùng lớp dùng chung bài, nên khoảng 95% bootstrap lấy lại **lớp** (1.000 lần trong từng seed),
  không lấy lại học sinh. Chênh lệch được ghép cặp theo lớp. Khi vế thứ hai của một so sánh là một danh sách (các mức
  giáo viên), lấy chính sách có trúng ZPD trung bình cao nhất trong quy tắc đó. Lựa chọn này làm sau khi chạy, tức là
  có lợi cho phía giáo viên.
- **Quy trình:** chạy thử trên world 2027 (200 học sinh, seed 0) để kiểm mã và thời gian. Sau lần chạy thử, hai điểm
  thiết kế được sửa trước khi chạm vào world 2026. (1) Bài sinh riêng cho từng học sinh được đưa vào kho chung của lớp,
  như dịch vụ; bản kho riêng giữ lại với tên `individual_own`, vì lần thử cho thấy kho riêng thua kho chung. (2) Thêm đủ
  năm mức giáo viên thay vì chỉ mức 3, kèm so sánh với mức tốt nhất. World 2026 chạy một lần với thiết kế đã chốt.

### Kết quả trên world 2026 (chạy ngày 10/12/2026; chạy lại ngày 11/12/2026 sau khi sửa thang của `observed`)

Bảng `c6_class_groups.csv` và `c6_class_groups_vs.csv`: 25 lớp × 40 học sinh × 5 seed, chạy hết 295 giây (lần chạy lại
356 giây; chỉ dòng `group3_gen_observed` đổi, bản cũ ghi trong ngoặc ở hai bảng dưới). Dòng `group3_gen_qwen32b` thêm
cùng ngày, sau các lần chạy trên (lần chạy 411 giây); mọi dòng khác cho đúng từng số như trước. Máy chạy
không đọc được parquet (pyarrow bị Windows chặn), nên tỷ lệ đúng Junyi lấy từ `a6_sim_calibration.csv`. μ_k lệch tối
đa 4,3·10⁻⁵ so với world dựng từ parquet. 9,8% học sinh đã thành thạo kỹ năng của lớp từ trước lượt 1. Đây là kết quả
mô phỏng thăm dò.

| Chính sách | Bài GV duyệt mỗi buổi | Trúng ZPD (flat / info / zpd) | Hệ thống tưởng trúng (zpd) | Tăng θ (info / zpd) |
|---|---:|---|---:|---|
| `fixed` | 0 | 0,209 / 0,265 / 0,205 | 0,310 | 1,45 / 1,38 |
| `bank` | 0 | 0,239 / 0,304 / 0,253 | 0,463 | 1,48 / 1,48 |
| `teacher_level1` | 5 | 0,111 / 0,154 / 0,125 | 0,122 | 1,15 / 1,25 |
| `teacher_level2` | 5 | 0,184 / 0,240 / 0,191 | 0,259 | 1,38 / 1,37 |
| `teacher_level3` (mặc định) | 5 | 0,207 / 0,266 / 0,207 | 0,350 | 1,45 / 1,38 |
| `teacher_level4` | 5 | 0,228 / 0,290 / 0,221 | 0,364 | 1,51 / 1,39 |
| `teacher_level5` | 5 | 0,266 / 0,327 / 0,236 | 0,302 | 1,66 / 1,34 |
| `class_gen` | 5 | 0,284 / 0,371 / 0,298 | 0,598 | 1,62 / 1,58 |
| `group2_gen` | 10 | 0,304 / 0,403 / 0,338 | 0,712 | 1,64 / 1,67 |
| `group3_gen` | 15 | 0,307 / 0,407 / 0,346 | 0,741 | 1,64 / 1,69 |
| `individual_gen` | 200 | 0,306 / 0,406 / 0,357 | 0,781 | 1,62 / 1,72 |
| `individual_own` | 200 | 0,295 / 0,396 / 0,345 | 0,771 | 1,61 / 1,70 |
| `group3_bank` | 15 | 0,238 / 0,302 / 0,247 | 0,437 | 1,49 / 1,47 |
| `group3_gen_observed` | 15 | 0,203 / 0,271 / 0,225 (cũ 0,194 / 0,257 / 0,210) | 0,635 (cũ 0,620) | 1,42 / 1,45 (cũ 1,40 / 1,41) |
| `group3_gen_qwen32b` | 15 | 0,233 / 0,311 / 0,257 | 0,662 | 1,49 / 1,51 |
| *`oracle_bank` (trần)* | – | *0,547 / 0,617 / 0,536* | *0,433* | *1,86 / 2,03* |
| *`oracle_gen` (trần)* | – | *0,685 / 0,758 / 0,692* | *0,451* | *1,98 / 2,27* |

Khoảng 95% của trúng ZPD rộng khoảng ±0,010–0,022 ở các chính sách và ±0,035 ở oracle (đủ trong CSV). Với `flat`,
tăng θ bằng nhau ở mọi dòng (2,71), như ở H6. Chênh lệch trúng ZPD, ghép cặp theo lớp, khoảng 95% trong ngoặc:

| So sánh | flat | info | zpd |
|---|---|---|---|
| `group3_gen` − `teacher_level3` | +0,100 [0,095; 0,105] | +0,141 [0,136; 0,147] | +0,139 [0,134; 0,145] |
| `group3_gen` − mức GV tốt nhất (mức 5 ở cả ba quy tắc) | +0,041 [0,032; 0,050] | +0,080 [0,070; 0,091] | +0,111 [0,098; 0,124] |
| `group3_gen` − `class_gen` | +0,023 [0,019; 0,028] | +0,036 [0,030; 0,042] | +0,048 [0,040; 0,057] |
| `group3_gen` − `individual_gen` | +0,001 [−0,002; 0,003] | +0,001 [−0,001; 0,003] | −0,010 [−0,013; −0,007] |
| `individual_gen` − `individual_own` | +0,012 [0,010; 0,014] | +0,011 [0,009; 0,013] | +0,011 [0,009; 0,013] |
| `group3_gen` − `group3_bank` | +0,069 [0,057; 0,082] | +0,105 [0,090; 0,121] | +0,100 [0,086; 0,114] |
| `group3_gen` − `bank` | +0,068 [0,055; 0,083] | +0,103 [0,086; 0,121] | +0,094 [0,078; 0,111] |
| `group3_gen_observed` − `group3_gen` (cũ −0,113 / −0,150 / −0,136) | −0,104 [−0,109; −0,100] | −0,136 [−0,142; −0,131] | −0,122 [−0,126; −0,117] |
| `group3_gen_qwen32b` − `group3_gen` | −0,074 [−0,078; −0,070] | −0,096 [−0,100; −0,092] | −0,090 [−0,094; −0,085] |
| `bank` − `fixed` (H6 theo lớp) | +0,030 [0,020; 0,040] | +0,039 [0,027; 0,051] | +0,048 [0,035; 0,062] |

- **Phương án B hơn cách giao bài hiện nay.** So với mức mặc định của form (mức 3), ba nhóm trúng ZPD hơn 10–14 điểm
  phần trăm. So với mức cố định tốt nhất nhìn lại sau khi chạy (mức 5), vẫn hơn 4–11 điểm. Chỉ một mức cho cả lớp
  nhưng chọn theo dữ liệu (`class_gen`) đã cao hơn mọi mức cố định về trung bình; chia nhóm thêm 2–5 điểm nữa.
- **Chia nhóm gần như không mất gì so với sinh riêng.** Ba nhóm bằng sinh riêng cho từng học sinh trong khoảng 1 điểm
  (bằng nhau với `flat` và `info`, kém 1,0 điểm với `zpd`), trong khi giáo viên duyệt 15 bài mỗi buổi thay vì 200.
  Hai nhóm đã đạt gần hết (kém ba nhóm không quá 0,8 điểm). Kho chung của lớp đáng giá hơn việc sinh riêng: cùng là bài
  sinh riêng, để chung kho hơn để riêng 1,1–1,2 điểm.
- **Phần lợi đến từ bài sinh lấp chỗ trống của ngân hàng.** Cùng kế hoạch ba nhóm nhưng dùng bài ngân hàng gần d* nhất
  thì kém 7–10,5 điểm. Xếp toàn bộ ngân hàng cho từng học sinh (`bank`) cũng kém 7–10 điểm. Trần oracle tăng từ
  0,54–0,62 (chỉ ngân hàng) lên 0,69–0,76 khi có bài sinh.
- **Mọi lợi ích phụ thuộc vào việc bộ sinh giữ đúng độ khó.** Với bộ sinh `observed` (độ nén mức của qwen3:8b), ba nhóm
  mất 10–14 điểm và rơi về ngang `fixed` (0,203 / 0,271 / 0,225 so với 0,209 / 0,265 / 0,205). Trong khi đó hệ thống
  vẫn tưởng mình trúng 62–67%, nên không thể tự phát hiện lỗi này qua p̂ của chính nó. Vì vậy phép đo độ khớp độ khó
  của bộ sinh (H7d) là điều kiện để dùng phương án B. Sửa thang ngày 11/12 chỉ bớt mức mất khoảng 1–1,5 điểm, vì đường
  cong của qwen3:8b trên mức của kho vẫn phẳng (1,08 → 2,49). Với qwen3-32b, bộ sinh dịch vụ đang chạy (đường cong 1,35
  → 3,75), ba nhóm mất 7,4–9,6 điểm thay vì 10–14. Kết quả (0,233 / 0,311 / 0,257) cao hơn `fixed` nhưng chỉ ngang
  `bank` (0,239 / 0,304 / 0,253). Như vậy với bộ sinh thật, ba nhóm sinh bài mọi buổi chưa hơn việc xếp ngân hàng; luồng
  C6b (ngân hàng trước, cập nhật độ khó bài, biết đường cong) mới hơn được (xem (e) của C6b).
- **Tăng θ chỉ theo trúng ZPD khi việc học đạt đỉnh gần P = 0,7.** Với `zpd`, ba nhóm tăng θ hơn mức 3 là 0,31
  [0,29; 0,33]. Với `info` (học nhiều nhất ở P = 0,5), mức 5 lại tăng θ hơn ba nhóm một chút: −0,020 [−0,032; −0,008],
  dù trúng ZPD thấp hơn. Kết luận chắc chắn nhất là về độ khớp bài (trúng ZPD); lợi về học còn tùy giả định về cách học.
- **Hệ thống tự tin quá mức, nên chỉ đọc chênh lệch, không đọc mức tuyệt đối.** Các chính sách dùng dữ liệu tưởng trúng
  0,60–0,81 trong khi trúng thật 0,28–0,41. Khoảng cách này đến từ mô hình học sinh (θ̂ Elo, b̂ suy từ difficulty), không
  phải từ nguồn bài: ba nhóm mới lấp được 21% / 29% / 29% khoảng cách từ `fixed` lên `oracle_gen`.
- **H6 lặp lại trên lớp.** `bank` − `fixed` = +0,030 / +0,039 / +0,048, sát với `proposed` − `fixed` của H6 trên world
  2026 (+0,033 / +0,042 / +0,052).

Giới hạn riêng của C6:

- Thiết kế đặt sau H6; hai điểm được sửa sau lần chạy thử trên world 2027 (xem Quy trình).
- `observed` mô tả qwen3:8b, không phải qwen3-32b của dịch vụ mới. Độ lệch 0,716 còn gồm cả nhiễu của người chấm.
  Cập nhật 10/12/2026, sau H7 v2 (`lmsrag/data/cards/llm_eval.md` mục 5): đo bằng judge độ khó đã hiệu chỉnh về thang
  người, qwen3-32b có đường cong 1,715 + 0,083 × mức yêu cầu (870 bài practice, độ lệch 0,625). Mức trung bình ở mức
  yêu cầu 3/4/5 là 1,96/2,06/2,12, so với 1,86/2,02/2,13 của qwen3:8b. Đường cong trung bình lệch không quá 0,1 điểm
  (khoảng 0,26 mức của kho sau khi đổi thang), nên `observed` vẫn mô tả mô hình mới khi yêu cầu chỉ ghi mức mục tiêu.
  Thêm vào đó, đường cong được khớp theo `target_level` của yêu cầu, chỉ gồm các mức 3–5, nhưng mô phỏng dùng nó trên
  cả thang 1–5. Cập nhật 11/12/2026: dịch vụ hỏi theo kiểu C3 (viết lại một bài gốc), và theo cách đó qwen3-32b ra ở mức
  1,35 / 1,38 / 2,08 / 3,07 / 3,75 của kho, dốc hơn hẳn `observed` (1,08 → 2,49). Vì vậy `observed` là kịch bản bi quan
  so với bộ sinh dịch vụ đang dùng. Cùng ngày, bộ sinh `qwen32b` theo đúng đường cong này được thêm vào C6 và C6b. Đường
  cong đó đo bằng judge chứ không phải người chấm, và độ lệch của nó gồm cả nhiễu của judge.
- Bài sinh được coi là hợp lệ (đáp án đúng, đúng kỹ năng). Trong thực tế bộ giải sẽ loại bớt một số bài.
- Giáo viên mô phỏng giữ một mức suốt 10 buổi. Giáo viên thật tự điều chỉnh theo cảm nhận, nên mức tốt nhất nhìn lại
  chỉ là cận trên của một giáo viên giữ mức cố định.
- Mỗi lớp luyện một kỹ năng; không tính độ trễ của việc sinh và duyệt. Các giới hạn của H6 bên dưới vẫn áp dụng.

## Thí nghiệm luồng (C6b, thăm dò)

`lmsrag/sim/classes.py --section class_flow`, cấu hình ở mục `class_flow` của `sim.yaml`. Mục này kế thừa world, lớp,
lưới và bộ sinh của `class_groups`. Điểm (a)–(c) đặt ngày 10/12/2026, sau C6 và trước mọi lần chạy C6b; điểm (d) thêm
sau lần chạy thử trên world 2027. Không đăng ký trước, nên đây cũng là phân tích thăm dò, không vào họ Holm. C6b kiểm
các điểm của luồng đề xuất rút ra từ C6:

- **(a) Ngân hàng trước, chỉ sinh khi thiếu.** Kho của lớp bắt đầu bằng toàn bộ ngân hàng của kỹ năng (`pool_bank`).
  Đầu mỗi buổi, học sinh nào có ít hơn `session_turns` bài chưa làm mà p̂ nằm trong [0,6; 0,8] thì được tính là thiếu
  (`trigger: gap`). Chỉ những học sinh này được xếp theo θ̂ và chia thành min(3, ⌈số thiếu × 3 / 40⌉) nhóm, nên vài học
  sinh thiếu chỉ tạo một nhóm.
- **(b) Tầng 6 cập nhật độ khó bài.** Sau mỗi câu trả lời, b̂ của bài dịch theo Elo phía bài:
  b̂ ← b̂ − max(k_min, k0 / (1 + n_i)) · (y − p̂), với n_i là số lần bài đã được trả lời trong lớp. `generated`: chỉ cập
  nhật bài sinh; `all`: cập nhật mọi bài. k0 và k_min được chọn trên world 2027 bằng `--tune-item`. Luật chọn ghi trước:
  trúng ZPD trung bình cao nhất qua ba quy tắc học và hai chính sách `flow_gap_item`, `flow_gap_item_observed`, seed 0–1,
  1.000 học sinh; hòa thì lấy điểm đứng trước trong lưới. Kết quả (10/12/2026, `c6b_class_flow_item_tuning_tune.csv`,
  136 giây): k0 = 1,0, k_min = 0,3, trúng ZPD trung bình 0,317. Cả chín điểm của lưới nằm trong 0,303–0,317, nên kết quả
  ít nhạy với k. k_min = 0,3 là biên của lưới; giữ đúng luật, không mở rộng lưới. Chạy lại ngày 11/12/2026 sau khi sửa
  thang của `observed`: vẫn k0 = 1,0, k_min = 0,3 (trung bình 0,322; lưới 0,308–0,322; 198 giây).
- **(c) Sinh dày hay thưa.** Một vòng sinh mỗi 5, 10 hoặc 25 lượt, với K bằng số lượt của buổi, nên số bài sinh trên
  mỗi lượt như nhau.
- **(d) Biết đường cong của bộ sinh** (thêm sau lần chạy thử, xem Quy trình). Hệ thống biết độ khó thật trung bình của
  bộ sinh tại từng điểm lưới: trung bình mọi bản của điểm đó trong world (150 bản × 83 kỹ năng), tức là thứ H7d sẽ
  đo. Khi cần bài ở d*, hệ
  thống yêu cầu điểm lưới có trung bình gần d* nhất, và b̂ ban đầu của bài mới lấy từ trung bình đó thay cho độ khó yêu
  cầu. Nếu không điểm nào có trung bình cách d* trong 0,10 (`curve_tolerance`), nhóm đó không được sinh bài và dùng
  ngân hàng. Với bộ sinh `exact`, đường cong trùng lưới, và test kiểm rằng khi đó (d) không đổi gì.
- **(e) Bộ sinh dịch vụ đang chạy** (thêm ngày 11/12/2026, sau khi đã có kết quả (a)–(d)). Ba chính sách của (b) và
  (d) chạy lại với bộ sinh `qwen32b` thay cho `observed`: `group3_gen_qwen32b`, `flow_gap_item_qwen32b` và
  `flow_gap_item_curve_qwen32b`. Chính sách cuối là luồng như dịch vụ đang chạy. Không chỉnh tham số nào.
- **Chỉ số mới:** `generated_per_class` (số bài sinh giáo viên phải duyệt cho một lớp trong 50 lượt) và
  `generation_rounds` (số buổi có sinh bài).

| Chính sách | Kho của lớp | Khi nào sinh | Cập nhật độ khó bài |
|---|---|---|---|
| `bank` | ngân hàng | không sinh | không |
| `group3_gen` | bài sinh | 3 nhóm, mọi buổi (như C6) | không |
| `group3_genbank` | ngân hàng + bài sinh | 3 nhóm, mọi buổi | không |
| `flow_gap` | ngân hàng + bài sinh | khi có học sinh thiếu bài | không |
| `flow_gap_item` | ngân hàng + bài sinh | khi có học sinh thiếu bài | bài sinh |
| `flow_gap_item_all` | ngân hàng + bài sinh | khi có học sinh thiếu bài | mọi bài |
| `flow_gap_item_s10`, `flow_gap_item_s25` | như `flow_gap_item` | mỗi 10 / 25 lượt, K = 10 / 25 | bài sinh |
| `group3_gen_observed`, `group3_gen_item_observed`, `flow_gap_observed`, `flow_gap_item_observed` | như dòng cùng tên bỏ `_observed` (`group3_gen_item_observed` là `group3_gen` có cập nhật bài sinh) | như dòng đó | như dòng đó; bộ sinh `observed` thay cho `exact` |
| `flow_gap_item_curve_observed` | ngân hàng + bài sinh | khi có học sinh thiếu bài và bộ sinh đạt được d* (d) | bài sinh; bộ sinh `observed` |
| *`oracle_gen`* | *tham chiếu như C6* | – | – |

Mọi tùy chọn mới mặc định tắt. Sau khi thêm chúng, bản chạy thử C6 trên world 2027 cho kết quả giống hệt trước khi sửa
(288/288 dòng, 162/162 dòng so sánh).

- **Quy trình:** chọn k0, k_min trên world 2027 (mục (b)), rồi chạy thử trên world 2027 (200 học sinh, seed 0). Lần chạy
  thử cho thấy với bộ sinh `observed`, luồng có cập nhật bài vẫn dưới `bank` (trúng ZPD 0,187 / 0,245 / 0,208 so với
  0,217 / 0,282 / 0,229). Lý do: mỗi vòng, b̂ của bài mới lại bắt đầu từ độ khó yêu cầu, mà độ khó này sai với
  `observed`. Vì vậy (d) được thêm trước khi chạm vào world 2026. Lần chạy thử lại sau đó chỉ để kiểm mã, không sửa gì
  thêm. World 2026 chạy một lần với thiết kế đã chốt.

### Kết quả C6b trên world 2026 (chạy ngày 10/12/2026; chạy lại ngày 11/12/2026 sau khi sửa thang của `observed`)

Bảng `c6b_class_flow.csv` và `c6b_class_flow_vs.csv`: cùng world, lớp và seed với C6 (25 lớp × 40 học sinh × 5 seed),
chạy hết 263 giây (lần chạy lại 239 giây), tỷ lệ đúng Junyi lấy từ `a6_sim_calibration.csv` như C6. Bốn dòng chung với
C6 (`bank`, `group3_gen`, `group3_gen_observed`, `oracle_gen`) cho đúng từng số của C6. Lần chạy lại giữ nguyên thiết
kế, k0 và k_min; chỉ năm dòng `observed` đổi. Ba dòng `qwen32b` thêm ngày 11/12/2026, sau các lần chạy trên, không
chỉnh tham số nào (lần chạy 379 giây); mọi dòng khác cho đúng từng số như trước. Đây là kết quả mô phỏng thăm dò.

| Chính sách | Trúng ZPD (flat / info / zpd) | Hệ thống tưởng trúng (zpd) | Tăng θ (info / zpd) | Bài sinh mỗi lớp | Buổi có sinh bài |
|---|---|---:|---|---:|---:|
| `bank` | 0,239 / 0,304 / 0,253 | 0,463 | 1,48 / 1,48 | 0 | 0 |
| `group3_gen` | 0,307 / 0,407 / 0,346 | 0,741 | 1,64 / 1,69 | 150 | 10 |
| `group3_genbank` | 0,308 / 0,409 / 0,356 | 0,774 | 1,63 / 1,72 | 150 | 10 |
| `flow_gap` | 0,307 / 0,409 / 0,358 | 0,777 | 1,62 / 1,73 | 91 | 9,3 |
| `flow_gap_item` | 0,334 / 0,441 / 0,388 | 0,833 | 1,69 / 1,78 | 97 | 9,3 |
| `flow_gap_item_all` | 0,341 / 0,443 / 0,391 | 0,839 | 1,69 / 1,79 | 97 | 9,3 |
| `flow_gap_item_s10` | 0,328 / 0,432 / 0,378 | 0,820 | 1,67 / 1,76 | 111 | 4,7 |
| `flow_gap_item_s25` | 0,303 / 0,406 / 0,352 | 0,762 | 1,64 / 1,71 | 135 | 1,8 |
| `group3_gen_observed` | 0,203 / 0,271 / 0,225 | 0,635 | 1,42 / 1,45 | 150 | 10 |
| `group3_gen_item_observed` | 0,229 / 0,308 / 0,255 | 0,697 | 1,48 / 1,52 | 150 | 10 |
| `flow_gap_observed` | 0,224 / 0,294 / 0,252 | 0,689 | 1,45 / 1,50 | 99 | 9,3 |
| `flow_gap_item_observed` | 0,238 / 0,322 / 0,273 | 0,736 | 1,50 / 1,57 | 107 | 9,3 |
| `flow_gap_item_curve_observed` | 0,259 / 0,338 / 0,287 | 0,596 | 1,51 / 1,57 | 24 | 3,6 |
| `group3_gen_qwen32b` | 0,233 / 0,311 / 0,257 | 0,662 | 1,49 / 1,51 | 150 | 10 |
| `flow_gap_item_qwen32b` | 0,264 / 0,353 / 0,300 | 0,756 | 1,56 / 1,62 | 104 | 9,3 |
| `flow_gap_item_curve_qwen32b` (luồng như dịch vụ) | 0,277 / 0,362 / 0,307 | 0,638 | 1,57 / 1,61 | 34 | 5,2 |
| *`oracle_gen` (trần)* | *0,685 / 0,758 / 0,692* | *0,451* | *1,98 / 2,27* | – | – |

Bản ngày 10/12 (thang sai) của năm dòng `observed`, theo thứ tự trong bảng: trúng ZPD 0,194 / 0,257 / 0,210;
0,218 / 0,294 / 0,241; 0,217 / 0,284 / 0,242; 0,230 / 0,309 / 0,261; 0,249 / 0,323 / 0,274. Bài sinh mỗi lớp: 150,
150, 100, 108, 16. Bảng đầy đủ của bản đó nằm ở commit `596271b`.

"Bài sinh mỗi lớp" là số bài giáo viên duyệt cho một lớp trong 50 lượt. "Buổi có sinh bài" đếm trên 10 buổi (5 với
`_s10`, 2 với `_s25`). Hai cột này lấy theo quy tắc `zpd`; hai quy tắc kia lệch không quá 4 bài và 0,4 buổi. Khoảng
95% của trúng ZPD rộng khoảng ±0,012–0,022 ở các chính sách và ±0,033 ở oracle (đủ trong CSV). Với `flat`, tăng θ bằng
nhau ở mọi dòng, như ở C6. Chênh lệch trúng ZPD, ghép cặp theo lớp, khoảng 95% trong ngoặc; cột cuối là chênh lệch số
bài sinh mỗi lớp:

| So sánh | flat | info | zpd | Bài sinh |
|---|---|---|---|---:|
| (a) `group3_genbank` − `group3_gen` | +0,001 [−0,002; 0,004] | +0,002 [−0,002; 0,005] | +0,010 [0,005; 0,015] | 0 |
| (a) `flow_gap` − `group3_genbank` | −0,001 [−0,003; 0,002] | +0,000 [−0,002; 0,002] | +0,002 [−0,000; 0,004] | −59 |
| (b) `flow_gap_item` − `flow_gap` | +0,027 [0,023; 0,032] | +0,032 [0,027; 0,037] | +0,029 [0,025; 0,034] | +7 |
| (b) `flow_gap_item_all` − `flow_gap_item` | +0,006 [0,003; 0,010] | +0,001 [−0,002; 0,005] | +0,003 [−0,001; 0,007] | 0 |
| (b) `group3_gen_item_observed` − `group3_gen_observed` | +0,026 [0,023; 0,029] | +0,037 [0,033; 0,042] | +0,030 [0,027; 0,034] | 0 |
| (b) `flow_gap_item_observed` − `flow_gap_observed` | +0,014 [0,011; 0,017] | +0,028 [0,024; 0,033] | +0,021 [0,017; 0,025] | +8 |
| `flow_gap_item` − `bank` | +0,095 [0,082; 0,111] | +0,137 [0,120; 0,156] | +0,135 [0,120; 0,152] | +97 |
| `flow_gap_item` − `group3_gen` | +0,027 [0,023; 0,032] | +0,034 [0,030; 0,039] | +0,041 [0,036; 0,046] | −53 |
| `flow_gap_item_observed` − `bank` | −0,002 [−0,013; 0,011] | +0,018 [0,003; 0,033] | +0,020 [0,007; 0,034] | +107 |
| (c) `flow_gap_item_s10` − `flow_gap_item` | −0,006 [−0,009; −0,003] | −0,009 [−0,013; −0,005] | −0,010 [−0,013; −0,006] | +14 |
| (c) `flow_gap_item_s25` − `flow_gap_item` | −0,031 [−0,037; −0,026] | −0,036 [−0,042; −0,030] | −0,036 [−0,042; −0,030] | +38 |
| (d) `flow_gap_item_curve_observed` − `flow_gap_item_observed` | +0,021 [0,015; 0,026] | +0,016 [0,010; 0,022] | +0,015 [0,008; 0,021] | −83 |
| (d) `flow_gap_item_curve_observed` − `bank` | +0,019 [0,010; 0,030] | +0,034 [0,022; 0,046] | +0,035 [0,024; 0,047] | +24 |
| (e) `flow_gap_item_qwen32b` − `bank` | +0,025 [0,013; 0,039] | +0,049 [0,034; 0,065] | +0,048 [0,033; 0,063] | +104 |
| (e) `flow_gap_item_curve_qwen32b` − `flow_gap_item_qwen32b` | +0,013 [0,007; 0,017] | +0,009 [0,003; 0,015] | +0,007 [0,001; 0,013] | −70 |
| (e) `flow_gap_item_curve_qwen32b` − `bank` | +0,038 [0,026; 0,050] | +0,058 [0,044; 0,075] | +0,055 [0,042; 0,068] | +34 |
| (e) `flow_gap_item_curve_qwen32b` − `flow_gap_item` | −0,058 [−0,064; −0,051] | −0,079 [−0,087; −0,071] | −0,080 [−0,089; −0,073] | −63 |
| (e) `flow_gap_item_curve_qwen32b` − `flow_gap_item_curve_observed` | +0,018 [0,013; 0,024] | +0,025 [0,018; 0,031] | +0,020 [0,015; 0,026] | +10 |

- **(a) Ngân hàng trước, chỉ sinh khi thiếu: giữ độ khớp, bớt 39% bài phải duyệt.** Đưa ngân hàng vào kho của lớp chỉ
  đổi trúng ZPD trong khoảng 1 điểm phần trăm (+0,1 / +0,2 / +1,0; chỉ `zpd` có khoảng không chứa 0). Chỉ sinh cho học
  sinh thiếu bài lệch không quá 0,2 điểm (cả ba khoảng chứa 0), trong khi giáo viên duyệt 91 bài mỗi lớp thay vì 150.
- **(b) Cập nhật độ khó bài sinh là phần lợi lớn nhất của luồng.** Trong luồng với bộ sinh `exact`, cập nhật thêm
  2,7–3,2 điểm. Với `observed`, cập nhật thêm 1,4–2,8 điểm trong luồng và 2,6–3,7 điểm khi kho chỉ có bài sinh. Cập
  nhật cả bài ngân hàng chỉ thêm 0,1–0,6 điểm (chỉ `flat` có khoảng không chứa 0).
- **Luồng đầy đủ (`flow_gap_item`) hơn ba nhóm của C6 mà ít bài hơn.** Hơn `group3_gen` 2,7–4,1 điểm, trong khi giáo
  viên duyệt 97 bài mỗi lớp thay vì 150 (ít hơn 35%). Hơn `bank` 9,5–13,7 điểm.
- **(c) Sinh mỗi buổi (5 lượt) tốt nhất trong ba mức thử.** Một vòng mỗi 10 lượt kém 0,6–1,0 điểm; mỗi 25 lượt kém
  3,1–3,6 điểm. Sinh thưa không bớt bài phải duyệt mà còn tăng (111 và 135 bài mỗi lớp so với 97): học sinh bị tính là
  thiếu khi có ít hơn 10 hoặc 25 bài phù hợp chưa làm, và mỗi nhóm nhận 10 hoặc 25 bài. Lý do khả dĩ cho phần kém: lô
  bài được chọn theo θ̂ ở đầu buổi, nên buổi càng dài thì bài về cuối buổi càng lệch khỏi học sinh. Đổi lại, giáo viên
  chỉ duyệt 4,7 hoặc 1,8 lần thay vì 9,3 lần. Nếu cái giá của giáo viên tính theo số lần duyệt chứ không theo số bài,
  mỗi 10 lượt là mức dung hòa (kém khoảng 1 điểm).
- **(d) Với lỗi độ khó của qwen3:8b, luồng chỉ hơn ngân hàng tối đa 2 điểm; biết đường cong của bộ sinh thì hơn 2–3,5
  điểm với rất ít bài.** Không biết đường cong, luồng với `observed` gần bằng `bank` (−0,2 / +1,8 / +2,0 điểm; `info`
  và `zpd` có khoảng không chứa 0, `flat` thì chứa 0), dù giáo viên duyệt 107 bài mỗi lớp. Biết đường cong, trúng ZPD
  tăng 1,5–2,1 điểm, số bài giảm còn 24, và luồng hơn `bank` 1,9–3,5 điểm (khoảng không chứa 0). Mức này vẫn kém xa
  luồng với `exact` (0,259 / 0,338 / 0,287 so với 0,334 / 0,441 / 0,388). Lý do: độ khó thật trung bình của `observed`
  chỉ nằm trong khoảng 0,24–0,51 dù yêu cầu 0,05 hay 0,95, nên chỉ nhóm có d* trong khoảng 0,14–0,61 được sinh bài. Như
  vậy, đo đường cong của bộ sinh (H7d) có ích ngay cả khi bộ sinh kém, vì nó cho biết lúc nào không nên sinh. Nhưng phần
  lợi lớn chỉ đến khi bộ sinh bám được độ khó yêu cầu. Bản 10/12 (thang sai) cho kết luận cùng chiều nhưng yếu hơn:
  không đường cong −1,0 / +0,4 / +0,9 điểm (cả ba khoảng chứa 0), có đường cong hơn `bank` 1,0–2,2 điểm với 16 bài.
- **(e) Với qwen3-32b, bộ sinh mà dịch vụ đang chạy, luồng như dịch vụ hơn ngân hàng 3,8–5,8 điểm với 34 bài mỗi
  lớp.** Phần này thêm ngày 11/12/2026, sau các lần chạy trên, không chỉnh tham số.
  - Không biết đường cong, luồng đã hơn `bank` 2,5–4,9 điểm (khoảng không chứa 0), nhưng giáo viên duyệt 104 bài mỗi
    lớp.
  - Biết đường cong, như dịch vụ đang làm, trúng ZPD tăng thêm 0,7–1,3 điểm. Số bài giảm còn 34 (ít hơn 67%), và số
    buổi có sinh bài còn 5,2 trên 10. Tăng θ so với `bank` là +0,09 / +0,13 (info / zpd, khoảng không chứa 0).
  - So với qwen3:8b cũng biết đường cong, luồng hơn 1,8–2,5 điểm.
  - So với bộ sinh lý tưởng `exact`, luồng vẫn kém 5,8–8,0 điểm. Nghĩa là với qwen3-32b, luồng lấy được khoảng 40% phần
    hơn `bank` mà luồng với `exact` đạt được (3,8 / 5,8 / 5,5 so với 9,5 / 13,7 / 13,5 điểm). Phần còn lại phụ thuộc vào
    việc bộ sinh viết đúng độ khó được yêu cầu.
- **Hệ thống vẫn tự tin quá mức, nên chỉ đọc chênh lệch.** Với `zpd`, các luồng tưởng trúng 0,60–0,84 trong khi trúng
  thật 0,25–0,39. Cập nhật độ khó bài làm cả hai cùng tăng (0,777 → 0,833 và 0,358 → 0,388). Biết đường cong thu hẹp
  khoảng cách giữa hai số từ 0,46 xuống 0,31, vì b̂ ban đầu của bài mới đúng về trung bình. Luồng đầy đủ lấp 26% / 36% /
  38% khoảng cách từ `fixed` (C6) lên `oracle_gen`, so với 21% / 29% / 29% của ba nhóm.
- **Tăng θ** (info / zpd) theo cùng chiều với trúng ZPD ở các chênh lệch lớn: (b) +0,06 / +0,06; luồng so với ba nhóm
  +0,05 / +0,09, so với `bank` +0,21 / +0,30; (c) mỗi 25 lượt −0,04 / −0,08. Ở các chênh lệch nhỏ thì không chắc: (a)
  làm tăng θ với `info` giảm 0,005–0,007 (khoảng không chứa 0) dù trúng ZPD không đổi, còn (d) tăng trúng ZPD 1,5–2,1
  điểm mà tăng θ chỉ thêm +0,013 [0,002; 0,023] với `info` và không khác rõ với `zpd` (+0,003, khoảng chứa 0). Như ở
  C6, kết luận chắc nhất là về độ khớp bài.
- **Hàm ý cho luồng** (thăm dò, trên mô phỏng): kho của lớp bắt đầu bằng ngân hàng, và chỉ sinh cho học sinh thiếu bài;
  Tầng 6 cập nhật b̂ của bài sinh theo Elo phía bài (k0 = 1,0, k_min = 0,3); một vòng sinh mỗi buổi, hoặc mỗi 10 lượt
  nếu số lần duyệt đắt hơn số bài; trước khi dùng một bộ sinh, đo đường cong độ khó của nó và chỉ yêu cầu những mức nó
  đạt được. Với bộ sinh dịch vụ đang dùng (qwen3-32b), luồng này hơn việc chỉ xếp ngân hàng khoảng 4–6 điểm trên mô
  phỏng.
- **Trong dịch vụ** (10/12/2026): `lmsrag/service/flow.py`, endpoint `/rounds` và `/rounds/plan`, bảng `task_difficulty`.
  Các tham số giữ như C6b: 3 nhóm, K = 5, cần 5 bài, dung sai 0,10, k0 = 1,0, k_min = 0,3. Khác mô phỏng ở năm điểm:
  - d* tính từ p̂ hiệu chỉnh của dịch vụ (P2-03 `+item`), không từ θ̂ Elo;
  - bước Elo phía bài đặt trên thang logit của p̂: logit e += K (y − p̂) / c_e;
  - nhóm cùng quyết định được gộp thành một yêu cầu;
  - kho chỉ có bài ngân hàng có đáp án là số. Kỹ năng không có bài nào như vậy (32/79) thì nhóm ngoài tầm vẫn được sinh ở
    mức gần nhất có bài mẫu;
  - chỉ yêu cầu mức mà kỹ năng có bài mẫu trong khoảng 0,10 quanh độ khó yêu cầu, vì bộ sinh viết lại một bài mẫu (mô
    phỏng không có giới hạn này). Không có mức nào như vậy và không có ngân hàng thì nhóm không được sinh (`no_source`).
    Mỗi yêu cầu xin tối đa một bài cho mỗi dạng bài mẫu (bài Khan cùng dạng chỉ khác con số), và mỗi bài trong một đợt
    viết lại một dạng khác nhau.

  Đường cong của bộ sinh trong dịch vụ (`generator_curves.json`) đọc điểm chấm theo phiếu rồi đổi sang mức của kho qua
  đường P1-06 (`rubric_to_bank`, cùng thang với `observed` của mô phỏng; sửa 11/12/2026). Với qwen3-32b hỏi theo kiểu
  C3, bài sinh ở mức 1,35 / 1,38 / 2,08 / 3,07 / 3,75 của kho. Vì vậy cổng đường cong cho sinh khi d* nằm trong khoảng
  0,15–0,80; nhóm cần bài khó hơn (mức 5 của kho, trung vị 0,875) thì không được sinh và dùng ngân hàng.
  `test_service_flow.py` kiểm tra cách chia nhóm trùng `plan_groups` của mô phỏng, và mô phỏng với dịch vụ dùng cùng
  một thang.

Giới hạn riêng của C6b:

- Điểm (a)–(c) đặt sau khi đã thấy kết quả C6; (d) thêm sau lần chạy thử. k0, k_min chọn trên world 2027, và k_min
  nằm ở biên lưới.
- (d) và (e) biết đúng đường cong của bộ sinh, không có sai số đo. Thực tế đường cong phải ước lượng từ vài trăm bài
  có người hoặc judge chấm, kèm nhiễu của người chấm và của mẫu. Vì vậy (d) và (e) là cận lạc quan của việc đo đường
  cong.
- (e) đặt sau khi đã thấy kết quả (a)–(d). Đường cong của qwen3-32b đo bằng judge đã quy về thang người, không phải
  người chấm, và độ lệch theo mức của nó gồm cả nhiễu của judge. Cách đổi thang khác cho mức yêu cầu 5 ra 4,95 hoặc 5,0
  thay vì 3,75 (`llm_eval.md` mục 5), nên (e) chỉ là một kịch bản.
- Cập nhật độ khó bài chỉ dùng câu trả lời của một lớp. Dịch vụ có thể gộp câu trả lời của nhiều lớp, nên bài sẽ được
  hiệu chỉnh nhanh hơn ở đây.
- Điều kiện "thiếu bài" dùng p̂ của hệ thống, mà p̂ tự tin quá mức (C6). Vì vậy hệ thống có thể tưởng học sinh đủ bài
  trong khi thực tế không.
- Các giới hạn của C6 vẫn áp dụng: `observed` là qwen3:8b, có đường cong phẳng hơn bộ sinh dịch vụ đang chạy, nên các
  dòng `observed` là kịch bản bi quan; các dòng `qwen32b` gần với dịch vụ hơn. Bài sinh được coi là hợp lệ; mỗi lớp
  một kỹ năng; không tính độ trễ của việc sinh và duyệt.

## Thí nghiệm pha hiệu chỉnh (C6c, thăm dò)

`lmsrag/sim/classes.py --section class_calibration`, cấu hình ở mục `class_calibration` của `sim.yaml`. Mục này kế thừa
`class_flow`: world, lớp, lưới, bộ sinh, k0 = 1,0, k_min = 0,3, dung sai 0,10. Thí nghiệm đặt ngày 11/12/2026, sau C6b
và trước mọi lần chạy. Không đăng ký trước, nên không vào họ Holm.

- **Câu hỏi.** Lúc cold-start, θ̂ của mọi học sinh bắt đầu từ θ0. Ở thí nghiệm này, n câu trả lời đầu của mỗi học sinh
  được giao bài có p̂ gần 0,5 nhất, vì ở đó một câu trả lời cho biết nhiều nhất về θ. Từ câu thứ n + 1, hệ thống quay
  về nhắm 0,7. Vòng sinh vẫn tính d* ở 0,7. Lượt hiệu chỉnh cố ý nằm ngoài ZPD, nên câu hỏi là: θ̂ tốt hơn về sau có bù
  được những lượt đó không?
- **Chính sách.** `flow_gap_item` với n = 0 (như C6b), 3, 5 (một buổi) và 10. `bank` và
  `flow_gap_item_curve_observed` với n = 0 và 5.
- **Thước đo thêm.** `zpd_hit_late` là trúng ZPD ở lượt 11–50, tức sau mọi pha hiệu chỉnh đã thử. `p_error_late` là
  trung bình |p̂ − P thật| của bài được giao ở cùng các lượt. Thước đo này kiểm tra trực tiếp θ̂ có tốt hơn không.
- **Luật ghi trước.** So sánh chính là `flow_gap_item_cal5` − `flow_gap_item`, trúng ZPD trên cả 50 lượt, ghép cặp theo
  lớp. Pha hiệu chỉnh chỉ vào luồng khi khoảng 95% của hiệu nằm trên 0 ở cả ba quy tắc học. Nếu không, luồng giữ
  nguyên. Các so sánh khác chỉ để mô tả. Chạy một lần trên world 2026, không chỉnh tham số, không chạy thử trên world
  2027.

### Kết quả C6c trên world 2026 (chạy một lần ngày 11/12/2026)

Bảng `c6c_calibration.csv` và `c6c_calibration_vs.csv`: 25 lớp × 40 học sinh × 5 seed, chạy hết 133 giây, tỷ lệ đúng
Junyi lấy từ `a6_sim_calibration.csv`. Ba dòng không hiệu chỉnh (`bank`, `flow_gap_item`,
`flow_gap_item_curve_observed`) cho đúng từng số của C6b. Đây là kết quả mô phỏng thăm dò.

| Chính sách | Trúng ZPD, 50 lượt (flat / info / zpd) | Trúng ZPD, lượt 11–50 | \|p̂ − P\|, lượt 11–50 | Tăng θ (info / zpd) |
|---|---|---|---|---|
| `bank` | 0,239 / 0,304 / 0,253 | 0,210 / 0,285 / 0,226 | 0,080 / 0,080 / 0,081 | 1,48 / 1,48 |
| `bank_cal5` | 0,237 / 0,299 / 0,249 | 0,208 / 0,280 / 0,224 | 0,077 / 0,078 / 0,079 | 1,48 / 1,47 |
| `flow_gap_item` | 0,334 / 0,441 / 0,388 | 0,322 / 0,450 / 0,388 | 0,104 / 0,097 / 0,102 | 1,69 / 1,78 |
| `flow_gap_item_cal3` | 0,343 / 0,442 / 0,390 | 0,331 / 0,449 / 0,390 | 0,102 / 0,095 / 0,100 | 1,70 / 1,78 |
| `flow_gap_item_cal5` | 0,345 / 0,444 / 0,392 | 0,334 / 0,452 / 0,393 | 0,101 / 0,095 / 0,099 | 1,71 / 1,78 |
| `flow_gap_item_cal10` | 0,345 / 0,441 / 0,388 | 0,337 / 0,452 / 0,392 | 0,100 / 0,094 / 0,099 | 1,73 / 1,77 |
| `flow_gap_item_curve_observed` | 0,259 / 0,338 / 0,287 | 0,227 / 0,320 / 0,263 | 0,083 / 0,082 / 0,085 | 1,51 / 1,57 |
| `flow_gap_item_curve_observed_cal5` | 0,258 / 0,330 / 0,283 | 0,228 / 0,312 / 0,260 | 0,078 / 0,079 / 0,082 | 1,52 / 1,55 |

Chênh lệch trúng ZPD trên 50 lượt, ghép cặp theo lớp, khoảng 95% trong ngoặc:

| So sánh | flat | info | zpd |
|---|---|---|---|
| (chính) `flow_gap_item_cal5` − `flow_gap_item` | +0,011 [0,007; 0,015] | +0,003 [−0,002; 0,007] | +0,004 [−0,000; 0,009] |
| `flow_gap_item_cal3` − `flow_gap_item` | +0,008 [0,005; 0,012] | +0,000 [−0,003; 0,004] | +0,002 [−0,002; 0,006] |
| `flow_gap_item_cal10` − `flow_gap_item` | +0,011 [0,006; 0,016] | +0,000 [−0,005; 0,005] | +0,000 [−0,004; 0,005] |
| `bank_cal5` − `bank` | −0,002 [−0,004; 0,000] | −0,006 [−0,008; −0,004] | −0,004 [−0,005; −0,002] |
| `flow_gap_item_curve_observed_cal5` − `flow_gap_item_curve_observed` | −0,000 [−0,004; 0,004] | −0,008 [−0,013; −0,003] | −0,004 [−0,009; 0,000] |

- **Luật ghi trước không đạt, nên luồng giữ nguyên.** Một buổi hiệu chỉnh (5 lượt) tăng trúng ZPD 1,1 điểm phần trăm
  với `flat`. Với `info` và `zpd`, mức tăng chỉ 0,3 và 0,4 điểm, và cả hai khoảng chứa 0. Với 3 hay 10 lượt cũng vậy:
  chỉ `flat` có khoảng nằm trên 0.
- **θ̂ có tốt hơn, nhưng rất ít.** Ở lượt 11–50, |p̂ − P| giảm trong mọi so sánh (khoảng không chứa 0), nhưng chỉ giảm
  0,001–0,004 trên nền 0,08–0,10, tức 1–5%. Phần lớn sai số của p̂ không đến từ θ̂ lúc cold-start. Lý do khả dĩ: b̂ của
  bài suy từ `difficulty`, và bước Elo cố định 0,5 làm θ̂ dao động suốt 50 lượt.
- **Không có vòng sinh, hiệu chỉnh còn hơi thiệt.** `bank_cal5` − `bank` là −0,2 / −0,6 / −0,4 điểm (khoảng của `info`
  và `zpd` không chứa 0). Với bộ sinh `observed` và đường cong, hiệu là −0,0 / −0,8 / −0,4 điểm (chỉ `info` có khoảng
  không chứa 0). Lý do khả dĩ: trong luồng với bộ sinh `exact`, θ̂ tốt hơn còn giúp vòng sinh nhắm d* đúng hơn. Khi chỉ
  có ngân hàng, hoặc bộ sinh lệch độ khó, phần lợi này không có.
- **Tăng θ đi theo quy tắc học, không theo hiệu chỉnh.** Với `info` (học nhiều nhất ở P = 0,5), hiệu chỉnh tăng θ thêm
  0,003–0,043, vì lượt hiệu chỉnh trúng đúng đỉnh học của quy tắc này. Với `zpd` (đỉnh ở P = 0,7), tăng θ không đổi
  hoặc giảm tới 0,017 (10 lượt: −0,016 [−0,025; −0,006]). Đây là giả định của mô phỏng, không phải lợi của việc đo θ.
- **Hệ thống tưởng trúng ít hơn 4–12 điểm**, vì lượt hiệu chỉnh cố ý nằm ngoài dải. Con số này không nói gì về chất
  lượng.
- **Hàm ý** (thăm dò, trên mô phỏng): không thêm pha hiệu chỉnh vào luồng hay vào dịch vụ. Khoảng cách giữa "hệ thống
  tưởng trúng" và "trúng thật" ở C6 và C6b không nằm ở θ̂ lúc cold-start.

Giới hạn riêng của C6c:

- Thí nghiệm đặt sau C6b, khi đã biết chỗ yếu là p̂. Mục tiêu 0,5 và các mức n chọn theo lý thuyết, không chỉnh.
- Mô phỏng dùng θ̂ Elo với bước cố định 0,5 (P2-08). Dịch vụ dùng p̂ EMA hiệu chỉnh, có prior theo kỹ năng và theo dạng
  bài (P2-03 `+item`), nên lúc cold-start dịch vụ đã có thông tin mà mô phỏng không có. Kết quả về θ̂ không chuyển
  thẳng sang dịch vụ.
- `zpd_hit_late` bắt đầu từ lượt 11, nên với n = 10 nó đo ngay sau pha hiệu chỉnh.

## Giới hạn

- **Độ khó công khai của bài bậc 2 và 3 được coi là đúng.** b của các bài này suy ra trực tiếp từ `difficulty`, nên
  trong mô phỏng `difficulty` sắp thứ tự b hoàn hảo. Trên người thật, P1-06 đo Spearman với điểm của người chỉ 0,59
  (Khan từ số bước) và 0,42 (GSM8K). Vì vậy, chính sách chọn bài theo `difficulty` sẽ trông tốt hơn trên bài bậc 2–3
  so với thực tế. Có thể cộng nhiễu vào b theo bậc; bản này chưa làm.
- Ở bài bậc 1, `p_correct_hist` tính trên chính history Junyi, nên b và μ_k dùng chung dữ liệu. Đây là hiệu chỉnh, không
  phải kiểm định độc lập.
- Kỹ năng độc lập: luyện kỹ năng này không làm tăng θ của kỹ năng khác, và không có quên.
- Khoảng guess 0,20 áp chung cho mọi bài radio, không theo số phương án.

## Lệnh tái lập

```powershell
python -m lmsrag.datasets.build --config configs/data.yaml --only junyi2015   # P1-03, nếu chưa có parquet
python -m lmsrag.corpus.build_corpus --config configs/data.yaml               # P1-04
python -m lmsrag.sim.calibrate --config configs/sim.yaml --tune-eta           # chọn η, khoảng 15 giây (một lần)
python -m lmsrag.sim.calibrate --config configs/sim.yaml                      # P1-08, khoảng 20 giây
python -m lmsrag.sim.design_check --config configs/sim.yaml                    # P1-09: chọn cách giao kỹ năng, khoảng 5 phút
python -m lmsrag.sim.run --config configs/sim.yaml --world tune                 # P1-09, khoảng 3,5 phút
python -m lmsrag.sim.run --config configs/sim.yaml --world final                # P1-09, một lần sau Mốc B
python -m lmsrag.sim.classes --world final                                      # C6 (thăm dò), khoảng 7 phút
python -m lmsrag.sim.classes --world tune --section class_flow --tune-item      # C6b: chọn k0, k_min, khoảng 2,5 phút
python -m lmsrag.sim.classes --world final --section class_flow                 # C6b (thăm dò), khoảng 6,5 phút
python -m lmsrag.sim.classes --world final --section class_calibration          # C6c (thăm dò), khoảng 2,5 phút
# máy không đọc được parquet (pyarrow bị chặn): thêm vào mỗi lệnh classes ở trên tỷ lệ đúng Junyi từ bảng hiệu chỉnh
python -m lmsrag.sim.classes --world final --junyi-targets reports/tables/a6_sim_calibration.csv
python -m pytest lmsrag/tests/test_sim.py lmsrag/tests/test_sim_run.py lmsrag/tests/test_sim_classes.py -q
```
