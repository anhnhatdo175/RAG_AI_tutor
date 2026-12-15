# Chốt cấu hình cuối (07/12/2026)

Có hai thứ khác nhau, không được trộn:

1. **Tag `final-config`** (commit `7a81300`, Mốc B, 02/12). Đây là cấu hình được khóa trước các lần chạy final và là thứ
   mọi giả thuyết H1–H7 đã đánh giá. Tag giữ nguyên, không sửa, không gắn lại. Kết quả H1–H7 giữ nguyên.
2. **Cấu hình khuyến nghị sau đánh giá** (bảng dưới). Mỗi thành phần chọn theo nguyên tắc: *cải tiến không hơn bản cũ
   có ý nghĩa thì giữ bản cũ*. Riêng Lớp 5 có ngoại lệ: C3 là yêu cầu của đề tài (xem dòng Lớp 5). Đây là quyết định
   chọn sau khi xem kết quả test, không phải kết quả ghi trước.

## Bảng chốt

| Thành phần | Ở tag `final-config` | Bằng chứng | Khuyến nghị cuối |
|---|---|---|---|
| Mô hình kiến thức p̂ (Lớp 1, 4, 6) | `ema_skill+item` | H3a–c đạt. AUC hơn EMA +0,019 / +0,035 / +0,019 (ASSIST2009 / ASSIST2012 / Junyi). Cũng hơn BKT, PFA, AFM có ý nghĩa. Thua `pfa_item` −0,004 / −0,006 / −0,004 (2009 không có ý nghĩa, 2012 và Junyi có) | **Giữ `ema_skill+item`**. Ghi hạn chế: `pfa_item` nhỉnh hơn rất ít |
| Luật ZPD | dải xác suất trên p̂ (P2-04): [0,65; 0,75] / [0,45; 0,85] / [0,50; 0,80] | Tỷ lệ làm đúng trong dải trên test 0,70 / 0,70 / 0,69 so với luật Δ cũ 0,35 / 0,37 / 0,27 (mục tiêu 0,7) | **Giữ luật v2** |
| Vòng lặp thích ứng (mô phỏng) | proposed | H6 đạt. Trúng ZPD hơn fixed +0,033 / +0,042 / +0,052 (flat / info / zpd) | **Giữ** |
| Gợi ý bài tập | `hybrid_ltr` | H4 đạt: +0,096 NDCG@5 so với ALS. H5 đạt: +0,054 khi cold-start | **Giữ `hybrid_ltr`** |
| Truy xuất ví dụ mẫu (Lớp 3) | `adaptive_ltr` | H1, H2 không đạt. NDCG@5 gold: 0,263 so với `adaptive_old` 0,761 và `bge_ce` 0,724. Thêm nhãn AI cho top 5 LTR: 0,683, vẫn thua `adaptive_old` −0,069 [−0,109; −0,032]. Thêm CF 75 % của bản v1 vào `adaptive_old` làm NDCG@5 giảm 0,02–0,045. β = 0,65 nằm trên vùng phẳng (chênh giá trị tốt nhất không quá 0,006) | **Đổi về `adaptive_old`, không có CF** (0,35·ngữ nghĩa + 0,65·hồ sơ × ZPD). Dịch vụ đã chuyển ngày 07/12 |
| Sinh bài / Socratic (Lớp 5) | C3: tài liệu `adaptive_ltr` + hồ sơ + ZPD đưa vào prompt | Không giả thuyết H7 nào đạt. `task_correct` C3 0,729 so với C1 (LLM thuần) 0,897: −0,168 [−0,211; −0,126], ngược chiều. Phiếu người Socratic (mô tả): đúng bước 0,55 / 0,60 / 0,35 và hữu ích 0,60 / 0,55 / 0,50 (C1 / C2 / C3). Lộ đáp án 0 ở cả ba | **Giữ C3** vì đề tài là gia sư RAG cá nhân hóa, còn C1 không có hồ sơ, ZPD hay nguồn trích dẫn. Lấy tài liệu từ `adaptive_old`. Kèm ba thay đổi: (1) chỉ đưa bài cho học sinh khi bộ kiểm đáp án ra đa số khớp đáp án; (2) `num_ctx` 8192; (3) báo rõ cái giá về độ đúng so với C1. Ba thay đổi này và việc đổi nguồn tài liệu chưa được đánh giá end-to-end |

Tóm lại: giữ bốn cải tiến đã thắng (p̂, luật ZPD, vòng lặp thích ứng, `hybrid_ltr`). Truy xuất LTR không thắng nên quay
về `adaptive_old`, bỏ thành phần CF (khung ban đầu đặt CF ở tầng 4, không ở tầng 3). Lớp 5 giữ C3 vì yêu cầu đề tài, không phải vì số liệu cho thấy C3 hơn C1.

## Hệ quả khi chọn `adaptive_old` cho truy xuất

- **Không cần đánh giá lại.** `adaptive_old` là hệ so sánh ghi trước trong `configs/data.yaml`, được chấm trên cùng
  gold và cùng giao thức, nên NDCG@5 0,761 dùng được ngay.
- **Ba điểm phải nói kèm:**
  - Chọn sau khi xem test, nên số 0,761 hơi lạc quan (winner's curse). Mức lạc quan nhỏ, vì chỉ chọn giữa 5 hệ và đây là
    bản v1 có sẵn.
  - `adaptive_old` nằm trong pool lúc dựng gold, nên được lợi so với LTR.
  - Hơn `bge_ce` +0,037 [0,004; 0,070], p 0,03, nhưng không còn có ý nghĩa sau Holm (p 0,12). Vì vậy `adaptive_old`
    chắc chắn hơn LTR, nhưng không chắc chắn hơn `bge_ce`.
- **Hai định nghĩa ZPD cùng tồn tại.** `adaptive_old_scores` xếp chunk theo luật Δ cũ (`zpd_score(độ khó − mastery)`,
  trọng số `RAG_PROFILE_WEIGHT`), còn chọn bài dùng dải p̂ v2. Có bằng chứng cho cách tách này: ablation
  `swap_zpd_phat` (thay luật Δ bằng p̂ trong bộ xếp hạng chunk) làm NDCG@5 giảm −0,074 [−0,112; −0,038], p Holm < 0,001
  (`c3_ablation_retrieval_bge.csv`). Vậy luật Δ hợp với xếp chunk, dải p̂ hợp với chọn bài.
- **Lớp 5 đổi nguồn tài liệu.** C3 sẽ lấy tài liệu từ `adaptive_old` thay vì LTR. Cấu hình này chưa được đánh giá
  end-to-end. H7a cho thấy nguồn tài liệu ít quan trọng: tài liệu LTR so với `bge_ce` chỉ chênh +0,006, không có ý nghĩa.
- **Độ trễ chấp nhận được.** `adaptive_old` cần bộ mã hóa BGE và cross-encoder. Đo trên dịch vụ đã chuyển (07/12, máy
  dev, CPU, ngoài container, 180 truy vấn gold): p50 1,6 s, p95 3,1 s mỗi lượt truy xuất. LTR chỉ mất 31,5 ms (p50,
  P3-05). Tuy vậy truy xuất chỉ chạy trong `/generate`, nơi bước LLM mất khoảng 110 giây mỗi bài (P3-06: 2 bài trong
  3 phút 46 giây). Thêm khoảng 2 giây là dưới 2 % thời gian chờ. `/recommend` không bị ảnh hưởng. Chưa đo trong
  container.
- **Trọng số không phải tối ưu, nhưng ổn định.** Phân tích độ nhạy theo β trên pool có nhãn (mô tả, không dùng để chọn
  lại β): từ vựng β 0,60–1,0 và BGE β 0,45–0,75 đều chênh β = 0,65 không quá 0,006, không có ý nghĩa. β nhỏ (nghiêng
  về ngữ nghĩa) kém rõ: β = 0 thấp hơn 0,076 (từ vựng) và 0,038 (BGE). Kết quả: `lmsrag/artifacts/v2/beta_sweep/`.

## Vì sao C2/C3 thua C1 ở `task_correct` (phân tích sau, không phải kiểm định)

Tách lỗi trên 1.500 bản ghi `eval` mỗi điều kiện (`d_llm_records.csv`) và trên 100 bài người chấm (`d_difficulty_eval_*`):

| | C1 | C2 | C3 |
|---|---|---|---|
| Prompt trung bình / lớn nhất (token, `num_ctx` 4096) | 604 / 1.351 | 2.352 / 4.052 | 2.425 / 4.061 |
| Bản ghi chạm trần ngữ cảnh (`context_full`) | 0 % | 3,5 % | 9,1 % |
| `task_correct` khi chạm trần | – | 0,585 | 0,482 |
| Bộ kiểm tự động: đáp án đúng khi có bài | 0,898 | 0,736 | 0,753 |
| Bộ kiểm không ra đa số (`no_majority`) | 0,047 | 0,129 | 0,106 |
| **Người chấm: đáp án đúng** (100 bài, khoảng 33 bài mỗi điều kiện, hai người khớp 100 %) | **1,00** (34/34) | **0,94** (31/33) | **0,94** (31/33) |
| Bộ kiểm tự động bác nhầm bài người cho là đúng | 3/34 | 5/33 | 4/33 |

Đọc bảng:

1. **Một phần đúng là do mô hình yếu, nhưng là mô hình kiểm chứ không phải mô hình sinh.** `task_correct` dựa vào
   `llama3.1:8b` giải lại 5 lần. Khi bài dài và khó hơn (C2, C3), mô hình này hay không ra đa số và bác nhầm nhiều hơn.
   Theo người chấm, khoảng cách chỉ còn khoảng 6 điểm (1,00 so với 0,94), không phải 17 điểm. Với khoảng 33 bài mỗi
   điều kiện, khác biệt này không có ý nghĩa thống kê.
2. **Một phần là do cấu hình pipeline.** Năm chunk làm prompt dài gấp khoảng 4 lần. `num_ctx` 4096 không đủ cho 9 %
   bản ghi C3, và các bản ghi này chỉ đúng 0,48. Đây là lựa chọn cấu hình của nhóm, sửa được.
3. **Không chứng minh được là "chỉ do mô hình".** Nhóm chỉ thử một mô hình sinh (`qwen3:8b`) và một mô hình kiểm
   (`llama3.1:8b`). Kết luận H7 không đạt chỉ đúng cho cặp mô hình này và không tổng quát cho LLM mạnh hơn.
4. Kể cả khi người chấm, C3 cũng không hơn C1. Nhóm vẫn giữ C3 vì đề tài yêu cầu sinh bài cá nhân hóa có nguồn,
   và chấp nhận cái giá khoảng 6 điểm về độ đúng theo người chấm (không có ý nghĩa ở cỡ mẫu này). Lợi ích của C3
   (cá nhân hóa, trích dẫn nguồn) mới là tính năng, chưa được đo thành số: độ khó người chấm của C3 là 1,8 so với
   mức yêu cầu 3,8, không tốt hơn C1. Muốn chứng minh RAG có ích cho sinh bài thì phải chạy lại với `num_ctx` lớn hơn
   và một mô hình kiểm mạnh hơn. Đó là hướng phát triển.

## Đã đổi và giữ nguyên trước buổi bảo vệ

- Giữ nguyên: tag, kết quả test, số trong Chương 2 và `RESULTS.md`.
- Đã đổi (07/12/2026): dịch vụ demo (`lmsrag/service/models_v2.py`) chuyển truy xuất sang `adaptive_old` không có
  CF. Top 10 của dịch vụ trùng run gold của `adaptive_old` ở 180/180 truy vấn. `SERVICE_RETRIEVAL=adaptive_ltr` quay về
  cấu hình của tag. Sơ đồ Chương 3 (`docs/chuong3/*.puml`) và bảng test case đã sửa theo; ảnh PNG của sơ đồ, ảnh chụp
  giao diện và số đo latency P3-05 vẫn là của `adaptive_ltr`. Container chưa được dựng lại và chạy thử. Phần sinh bài
  (C3) với tài liệu `adaptive_old` chưa được đánh giá. Sinh bài và thứ tự bài (|p̂ − 0,7|) không đổi.
- Đã đổi (11/12/2026): dịch vụ bỏ hẳn công tắc `SERVICE_RETRIEVAL=adaptive_ltr` và lớp `LtrRetriever`. `service_v2.json`
  không còn cần `b3_ltr.txt` và bảng độ phổ biến template (đặc trưng của LTR); dựng lại ngày 11/12, vector BGE và mọi
  tham số giữ nguyên. Truy xuất `adaptive_ltr` và lần chạy C3 vẫn tái lập được bằng mã thực nghiệm
  (`lmsrag.retrieval.ltr`, `lmsrag.llm_eval`), không qua dịch vụ.
- Lý do bỏ CF ở truy xuất (phân tích thăm dò 07/12, sau khi có gold): thêm thành phần CF 75 % của bản v1 vào
  `adaptive_old` làm NDCG@5 trên pool có nhãn giảm 0,045 [0,022; 0,073] (từ vựng, p Holm < 0,001) và 0,019–0,031
  (BGE). Khung ban đầu cũng đặt CF ở tầng 4, không ở tầng 3. Kết quả: `lmsrag/artifacts/v2/cf_gold_probe/`.
- Lưu ý: H4/H5 đánh giá `hybrid_ltr`, còn dịch vụ đang xếp bài theo |p̂ − 0,7| (cách chọn bài của C3). Hai cách này
  khác nhau.
- Nhãn AI bổ sung nằm riêng ở `lmsrag/data/gold/supplement_claude_ltr_top5.csv` (κ có trọng số so với người 0,784
  [0,668; 0,887]). File này không gộp vào `gold_v1.csv`. Bảng kết quả: `reports/tables/b3_gold_ltr_supplement_claude.csv`.

## Câu nói khi bảo vệ

> "Cấu hình đánh giá được khóa ở tag `final-config` trước khi chạy test. Kết quả cho thấy bốn cải tiến vượt bản cũ có
> ý nghĩa: mô hình p̂, luật ZPD, vòng lặp thích ứng và xếp hạng bài tập. Hai thành phần không vượt: bộ xếp hạng LTR cho
> ví dụ mẫu, và sinh bài có tài liệu (C3) không đúng hơn LLM thuần (C1). Bộ truy xuất quay về `adaptive_old`, gồm
> ngữ nghĩa và hồ sơ × ZPD, không có CF, vì thêm CF làm kết quả trên tập vàng giảm. Lớp 5
> giữ C3 vì đề tài là gia sư RAG cá nhân hóa, và nhóm nói rõ cái giá: theo người chấm, C3 đúng 94 % so với 100 % của
> C1, không có ý nghĩa thống kê. Để bù, hệ thống chỉ đưa bài khi bộ kiểm đáp án xác nhận. Đây là quyết định sau khi
> xem kết quả, nên nhóm tách nó khỏi phần kiểm định giả thuyết."


## Phương án B, đối chiếu ngày 16/12/2026

Bản thử kỹ thuật riêng, chưa thay các kết quả đã khóa. Học viên luyện bài có sẵn, dùng trợ giảng Socratic khi cần. Đường gợi ý trên Moodle dùng xác suất đúng gần 0,70. Hybrid LTR vẫn chỉ có bằng chứng trên Junyi. Giao diện sinh đề cũ có thể bật lại. H7 và C6/C6b giữ làm kết quả đối chiếu của luồng cũ.

Xem [phân tích và giới hạn](PHAN_BIEN_PHUONG_AN_B.md) cùng [quy trình thử](../docs/plan_b/README.md). Chưa suy ra hiệu quả từ S0–S3 khi chưa có phiếu chấm độc lập.
