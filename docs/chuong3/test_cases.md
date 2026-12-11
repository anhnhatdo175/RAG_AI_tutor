# Bảng test case cho mục 3.4

Mỗi dòng ứng với một test tự động trong `lmsrag/tests/`. Cột cuối là kết quả lần chạy ngày 03/12/2026 trong image dịch vụ (`deploy-service`, Python 3.11, mô hình v2), với `configs/` được chép vào container:

```powershell
docker compose -f deploy\docker-compose.yml --env-file .env up -d --build
docker cp configs deploy-service-1:/app/configs
docker exec -w /app deploy-service-1 python -m pytest lmsrag/tests -q
```

Kết quả toàn bộ: **338 passed** trong 104 giây. Image không chứa `configs/`. Nếu không chép thư mục này vào, 6 test đọc `configs/*.yaml` sẽ lỗi `FileNotFoundError`; đây là thiếu tệp cấu hình, không phải lỗi mã.

Cập nhật 11/12/2026: đường cong độ khó của bộ sinh đổi điểm chấm theo phiếu (thang tuyệt đối 1–5) sang mức của kho qua bài ngân hàng có người chấm ở P1-06, trước khi đổi thành độ khó (TC46). Toàn bộ `lmsrag/tests` chạy trên máy dev (`.venv`) cho 460 passed. M11 bên dưới ghi số của lần chạy 10/12, trước khi sửa.

Cập nhật 10/12/2026: dịch vụ theo luồng của hệ thống (`lmsrag/service/flow.py`): vòng sinh `/rounds` cho cả lớp, kho của lớp gồm ngân hàng và bài sinh đã duyệt, độ khó bài sinh cập nhật theo câu trả lời. TC41–TC47 chạy ngày 10/12 trên máy dev (`.venv`), chưa chạy lại trong image. Cùng lần chạy: `test_service.py`, `test_service_v2.py`, `test_service_flow.py`, `test_bank_review.py`, `test_sim_classes.py`, `test_llm_eval_v2.py`, `test_layer5_6.py` cho 139 passed. Plugin chạy thử trên Moodle cùng ngày (M08–M11, mục B); lần chạy đó tìm ra lỗi của TC48.

Cập nhật 07/12/2026: truy xuất của dịch vụ v2 chuyển sang `adaptive_old` không có CF (`reports/FINAL_CONFIG.md`). TC24, TC26, TC30 và TC38–TC40 ứng với cấu hình này. Chúng chạy ngày 07/12 trên máy dev (`.venv`, Python 3.11, BGE và cross-encoder đã tải sẵn), chưa chạy lại trong image: `test_service_v2.py` 13 passed, `test_service.py` và `test_layer5_6.py` 59 passed.

## A. Test tự động của dịch vụ REST và các tầng 3–6

| Mã | Nhóm | Tình huống | Kết quả mong đợi | Test | Kết quả |
|---|---|---|---|---|---|
| TC01 | API, bảo mật | Gọi `/health` không token; gọi `/recommend` có và không có Bearer | `/health` 200; thiếu hoặc sai token trả 401 | `test_service.py::test_health_recommendation_and_bearer_auth` | Đạt |
| TC02 | Bảo mật | Gọi mọi endpoint cần xác thực mà không có token | Mọi endpoint trả 401 | `test_service.py::test_every_protected_endpoint_requires_the_bearer_token` | Đạt |
| TC03 | Bảo mật | Gửi id người dùng rỗng, chỉ có khoảng trắng, dài quá 200 ký tự hoặc sai kiểu | 422 | `test_service.py::test_external_ids_are_validated` | Đạt |
| TC04 | Duyệt bài, quyền riêng tư | Học sinh nộp bài chưa duyệt; giáo viên duyệt rồi học sinh nộp; kiểm tra CSDL | Bài chưa duyệt trả 409; sau khi duyệt chấm được; CSDL chỉ có id đã băm, phản hồi không có `answer_key` | `test_service.py::test_review_gate_submission_idempotency_and_private_identity` | Đạt |
| TC05 | Ngoại lệ: người học mới | `/recommend` cho người học chưa có lượt nào | Mastery bắt đầu ở mức trung tính, độ bất định lớn nhất | `test_service.py::test_exception_new_learner_starts_neutral_with_largest_variance` | Đạt |
| TC06 | Ngoại lệ: JSON sai schema | LLM trả JSON sai schema | Lỗi được ghi vào `decision_log` kèm lý do | `test_service.py::test_exception_invalid_llm_json_is_logged_with_its_failure` | Đạt |
| TC07 | Ngoại lệ: `needs_review` | Bài sinh lỗi ở trạng thái `needs_review` | Học sinh không thấy bài cho tới khi giáo viên sửa và duyệt | `test_service.py::test_exception_needs_review_task_is_withheld_until_teacher_fixes_it` | Đạt |
| TC08 | Ngoại lệ: nộp trùng | Nộp hai lần cùng `idempotency_key` | Lần hai trả lại kết quả cũ, mastery không cập nhật lần hai | `test_service.py::test_exception_duplicate_submission_does_not_update_mastery_twice` | Đạt |
| TC09 | Sinh bài | LLM trả nội dung hỏng | Bài được giữ ở `needs_review` để giáo viên xem | `test_service.py::test_malformed_generation_is_held_for_teacher_review` | Đạt |
| TC10 | Sinh bài | Sinh nhiều bài trong một lần gọi | Mỗi bài dùng một bài gốc khác nhau | `test_service.py::test_generate_batch_uses_a_different_source_exercise_per_task` | Đạt |
| TC11 | Duyệt bài | Nộp hoặc duyệt lại bài đã bị từ chối | Trả 409 | `test_service.py::test_rejected_task_cannot_be_submitted_or_reviewed_again` | Đạt |
| TC12 | Duyệt bài | Gửi `action = edit` không kèm nội dung sửa | 422 | `test_service.py::test_edit_action_requires_edit_fields` | Đạt |
| TC13 | Lỗi tra cứu | Duyệt, nộp, hỏi Socratic với bài không tồn tại; gợi ý hoặc sinh bài cho kỹ năng/mức khó không có bài | Cả 5 trả 404, không lộ đáp án, vẫn ghi `decision_log` | `test_service.py::test_unknown_task_and_skill_return_not_found` | Đạt |
| TC14 | Socratic | Gửi một lượt trả lời cho bài Socratic đã duyệt | Trả câu hỏi hoặc gợi ý tiếp theo; lượt được lưu | `test_service.py::test_socratic_task_returns_a_persisted_turn` | Đạt |
| TC15 | Socratic | Gọi `/tutor` cho bài luyện tập, hoặc cho phiên đã kết thúc | 409 | `test_service.py::test_tutor_rejects_practice_tasks_and_completed_sessions` | Đạt |
| TC16 | Đồng bộ | `/sync` các lượt làm quiz của Moodle | Lượt được chấm, hồ sơ năng lực được lưu | `test_service.py::test_sync_accepts_submissions_and_persists_profile` | Đạt |
| TC17 | Đồng bộ | Một lô có lượt hỏng xen lượt đúng | Lượt hỏng bị `rejected` kèm lỗi, lượt đúng vẫn được áp dụng | `test_service.py::test_sync_rejects_bad_events_without_blocking_good_ones` | Đạt |
| TC18 | Lỗi hệ thống | Lỗi không lường trước trong engine | 500, vẫn có dòng `decision_log` | `test_service.py::test_unexpected_errors_return_500_and_are_still_logged` | Đạt |
| TC19 | Xếp bài | `/tasks/rank` với bài đã duyệt và chưa duyệt | Chỉ xếp bài đã duyệt, kèm lý do | `test_service.py::test_rank_tasks_orders_approved_tasks_for_the_learner_and_skips_the_rest` | Đạt |
| TC20 | Xếp bài | Yêu cầu `/tasks/rank` sai định dạng | 422 | `test_service.py::test_rank_tasks_validates_its_request` | Đạt |
| TC21 | Tổng quan lớp | `/profiles` cho nhiều học sinh | Mastery của từng học sinh trong một lần gọi | `test_service.py::test_profiles_summarise_several_learners_for_a_class_overview` | Đạt |
| TC22 | Bài công khai | `GET /tasks/{id}` | Có chế độ và chunk trích dẫn, không có đáp án | `test_service.py::test_public_task_carries_mode_and_citations` | Đạt |
| TC23 | Tầng 4 (v2) | Tính p̂ hiệu chỉnh, nhãn vùng ZPD, độ phù hợp ZPD | Đúng công thức của cấu hình đã chốt | `test_service_v2.py::test_p_hat_band_and_fit` | Đạt (phần mastery cho truy vấn LTR bỏ 11/12) |
| TC24 | Tầng 3 (v2) | Truy xuất `adaptive_old`, có tài liệu cần loại | Điểm đúng 0,35·ngữ nghĩa + 0,65·hồ sơ × ZPD, không CF; tài liệu của bài gốc bị bỏ | `test_service_v2.py::test_adaptive_old_retriever_is_the_gold_formula_without_cf` | Đạt (07/12) |
| TC25 | Tầng 4 (v2) | Gợi ý bài cho học sinh | Bài chưa làm, xếp theo khoảng cách tới mục tiêu 0,7 | `test_service_v2.py::test_recommend_orders_unseen_exercises_by_distance_to_the_target` | Đạt |
| TC26 | Tầng 5 (v2) | Chuẩn bị ngữ cảnh sinh bài | Ngữ cảnh lấy từ top-5 của bộ truy xuất, không có tài liệu của bài gốc | `test_service_v2.py::test_prepare_activity_grounds_on_retrieved_documents_without_the_reference` | Đạt (07/12) |
| TC27 | Tầng 6 (v2) | Lượt đầu của một kỹ năng | Mastery bắt đầu từ prior của kỹ năng | `test_service_v2.py::test_feedback_starts_a_skill_from_its_prior` | Đạt |
| TC28 | Luồng v2 | Sinh, duyệt, nộp, xem hồ sơ trên pipeline v2 | Cả luồng chạy, mastery cập nhật | `test_service_v2.py::test_service_flow_on_v2` | Đạt |
| TC29 | Toàn vẹn mô hình | Một tệp đầu vào đổi sau khi dựng `service_v2.json` | Dịch vụ từ chối khởi động | `test_service_v2.py::test_build_writes_the_serving_file_and_the_service_refuses_changed_inputs` | Đạt |
| TC30 | Tái lập | Truy xuất `adaptive_old` trên artifacts thật | Top 10 trùng run gold của `adaptive_old` (mẫu 20 truy vấn; kiểm riêng đủ 180/180) | `test_service_v2.py::test_real_artifacts_reproduce_the_gold_adaptive_old_run` | Đạt (07/12) |
| TC31 | Tầng 5 | JSON sai hai lần rồi đúng | Thử lại, lần ba thành công, ghi số lần sửa | `test_layer5_6.py::test_generator_retries_invalid_json_twice_before_success` | Đạt |
| TC32 | Tầng 5 | JSON sai cả ba lần | Dừng và báo lỗi | `test_layer5_6.py::test_generator_stops_after_two_invalid_json_retries` | Đạt |
| TC33 | Tầng 5 | Phản hồi không bám tài liệu được cấp | Bị từ chối | `test_layer5_6.py::test_generator_rejects_ungrounded_response` | Đạt |
| TC34 | Tầng 5, Socratic | Lượt Socratic chứa đáp án cuối | Bị từ chối | `test_layer5_6.py::test_socratic_generation_requires_no_answer_leakage` | Đạt |
| TC35 | Tầng 5, quyền riêng tư | Dựng ngữ cảnh cho LLM | Trường riêng tư của bài (đáp án) không vào prompt | `test_layer5_6.py::test_context_builder_limits_sources_and_hides_private_task_fields` | Đạt |
| TC36 | Tầng 6 | Chấm và áp dụng cùng một sự kiện hai lần | Chỉ áp dụng một lần | `test_layer5_6.py::test_feedback_grades_and_applies_event_once` | Đạt |
| TC37 | Tầng 6 | Bài không chấm tự động được | Mastery không đổi | `test_layer5_6.py::test_feedback_does_not_update_ungraded_submission` | Đạt |
| TC38 | Tầng 3 (v2) | Mastery của người học tăng | Tài liệu đưa lên khó hơn (thành phần ZPD) | `test_service_v2.py::test_adaptive_old_follows_the_learner_level` | Đạt (07/12) |
| TC39 | Tầng 3 (v2, dự phòng) | `SERVICE_RETRIEVAL=adaptive_ltr`, có tài liệu cần loại | Thứ tự `template_order`, tài liệu của bài gốc bị bỏ | `test_service_v2.py::test_ltr_retriever_orders_templates_first_and_drops_excluded_documents` | Bỏ (11/12): dịch vụ không còn `adaptive_ltr` |
| TC40 | Tái lập (dự phòng) | Truy xuất `adaptive_ltr` trên artifacts thật | Trùng danh sách của lần chạy C3 (P3-03) | `test_service_v2.py::test_real_artifacts_reproduce_the_c3_retrieval_run` | Bỏ (11/12): dịch vụ không còn `adaptive_ltr`; lần chạy C3 tái lập bằng mã thực nghiệm |
| TC41 | Vòng sinh | Lớp 6 học sinh mới, bộ sinh viết khoảng mức 2 | Cả lớp thiếu bài, 3 nhóm; d* thấp hơn tầm bộ sinh nên không sinh, ngân hàng phục vụ; kho có 12 bài ngân hàng | `test_service_v2.py::test_round_plan_cold_class_is_served_by_the_bank` | Đạt (10/12) |
| TC42 | Vòng sinh | Bộ sinh đạt d* của các nhóm | Nhóm cùng mức gộp thành một yêu cầu; bài ngân hàng vào kho ở trạng thái approved, một lần; bài sinh là draft, bắt đầu từ độ khó kỳ vọng của đường cong | `test_service_v2.py::test_round_adds_the_bank_and_generates_for_groups_in_reach` | Đạt (10/12) |
| TC43 | Tầng 6, phía bài | Học sinh trả lời bài sinh qua `/submit` và `/sync`, gửi lại cùng khóa | Độ khó bài đi theo Elo phía bài (K = 1, rồi 0,5); gửi lại không đổi; bài ngân hàng giữ độ khó. Từ 11/12 kết quả `/submit` và `/sync` có `difficulty_estimate` mới (bài ngân hàng: `null`) để Moodle cập nhật bản lưu của bài | `test_service_v2.py::test_answers_move_a_generated_tasks_difficulty_not_a_bank_exercises` | Đạt (10/12; thêm kiểm tra 11/12) |
| TC44 | Vòng học | Xếp kho của lớp; học sinh đã làm một bài ngân hàng ở khóa khác | Bài ngân hàng dùng tỷ lệ đúng lịch sử, thứ tự theo \|p̂ − 0,7\|; bản sao của bài đã làm bị bỏ | `test_service_v2.py::test_rank_orders_the_class_pool_and_skips_exercises_answered_elsewhere` | Đạt (10/12) |
| TC45 | Vòng sinh | Mô hình sinh chưa đo đường cong | Không sinh bài nào; kho vẫn mở bằng ngân hàng | `test_service_v2.py::test_rounds_need_a_measured_curve` | Đạt (10/12) |
| TC47 | Vòng sinh | Kỹ năng không có bài ngân hàng tự chấm được | Nhóm ngoài tầm bộ sinh vẫn được sinh ở mức gần nhất (lý do `no_bank`) | `test_service_v2.py::test_a_skill_without_gradable_bank_exercises_still_gets_tasks` | Đạt (10/12) |
| TC48 | Vòng sinh | Kỹ năng chỉ có bài mẫu ở một số mức (lỗi gặp khi chạy trên Moodle: `Area-Rectangle` chỉ có bài mẫu mức 1–2, vòng sinh yêu cầu mức 5) | Chỉ yêu cầu mức có bài mẫu trong khoảng 0,10 quanh độ khó yêu cầu, bài sinh ra là draft; không có mức nào và không có ngân hàng thì không sinh (lý do `no_source`) | `test_service_v2.py::test_a_round_asks_only_for_levels_the_skill_has_a_reference_at`, `test_service_flow.py::test_rounds_ask_only_for_levels_the_skill_can_be_seeded_at` | Đạt (10/12) |
| TC49 | Tầng 6, chấm đáp án | Đáp án viết cách khác: `x = 7/4`, `1.75`, `1,75`, `\frac{7}{4}`, `9 m`, `1.000`, `x = 2 hoặc x = 3` | Chấm đúng; bước trung gian (`4x - 3 = 4`) và giá trị khác vẫn sai | `test_answer_match.py` | Đạt (10/12) |
| TC50 | Socratic | Học sinh làm đúng từng bước rồi gõ đáp án cuối; một hội thoại chỉ toàn bước đúng | Bước đúng có trạng thái `next_step`, không tính vào 4 lượt sai; đáp án cuối kết thúc `correct`; tối đa 12 tin nhắn | `test_service.py::test_tutor_moves_on_after_a_right_step_without_counting_a_miss` | Đạt (10/12) |
| TC51 | Vòng sinh | Bài mẫu của một mức cùng một dạng (Khan, chỉ khác số) | Mỗi yêu cầu tối đa một bài cho mỗi dạng; mỗi bài trong đợt viết lại một dạng khác | `test_service_v2.py::test_a_round_asks_one_task_per_template_and_rewrites_each_once` | Đạt (10/12) |
| TC46 | Luồng lớp | d*, cổng đường cong, cách chia nhóm, bước Elo | d* cho p̂ = 0,7; nhóm trùng `sim.classes.plan_groups`; bước Elo đúng K = max(0,3; 1/(1+n)); điểm chấm của bộ sinh được đổi sang mức của kho trước khi thành độ khó, cùng thang với mô phỏng | `test_service_flow.py` (9 test) | Đạt (11/12) |

## B. Kiểm thử thủ công trên Moodle

Chạy trên Moodle 5.3.1+ (moodle-docker, PostgreSQL) với plugin `local_aitutor`; chi tiết ở `reports/RESULTS.md`, dòng P3-06 ngày 28/11. Ảnh từng bước ở `docs/chuong3/img/p3-06/`.
M08–M18 chạy ngày 10/12/2026 trên luồng lớp (bộ sinh qwen/qwen3-32b qua OpenRouter, lớp TOAN-DEMO 10 học sinh). Bộ ảnh chụp lại ngày 11/12 (17 ảnh, giao diện tiếng Việt); ảnh của M02 và M03 cũ (luồng giáo viên chọn mức khó, bỏ ngày 11/12) đã được thay bằng ảnh vòng sinh `03`–`07`.

| Mã | Tình huống | Kết quả mong đợi | Ảnh | Kết quả |
|---|---|---|---|---|
| M01 | Quản trị nhập URL, token, chuỗi băm id | Plugin gọi được `/health` | `01` | Đạt |
| M02 | Giáo viên sinh 2 bài Unit-Rate mức 2 | Bài ở trạng thái Draft trong danh sách | — (luồng cũ) | Đạt |
| M03 | Giáo viên sửa đáp án sai của LLM rồi duyệt | Bài quay về Draft sau khi sửa, rồi Approved | `07` | Đạt |
| M04 | Học sinh mở trang luyện tập | Chỉ thấy bài đã duyệt, kèm lý do giao bài và trích dẫn | `09`, `10` | Đạt |
| M05 | Học sinh nộp bài | Dịch vụ chấm theo đáp án đã sửa, mastery tăng | `11` | Đạt |
| M06 | Học sinh và giáo viên xem hồ sơ năng lực | Mastery theo kỹ năng, lịch sử trả lời, tổng quan lớp | `13`, `14`, `15` | Đạt |
| M07 | Học sinh mở trang giáo viên | Bị chặn bởi quyền `local/aitutor:manage` | `16` | Đạt |
| M08 | Giáo viên chạy vòng sinh `Percent-Of`, mức "Theo dữ liệu lớp" | 8/10 học sinh thiếu bài; d* = 0,02 ngoài tầm bộ sinh nên không sinh; 449 bài ngân hàng vào kho của lớp, không hiện trong danh sách duyệt | — | Đạt |
| M09 | Giáo viên chạy vòng sinh `Area-Rectangle` (không có bài ngân hàng tự chấm được) rồi duyệt | Sinh 5 bài ở mức có bài mẫu (mức 2), cả 5 là draft; duyệt xong vào kho của lớp | — | Đạt sau khi sửa (TC48); lần đầu cả 5 bài lỗi |
| M10 | Học sinh mở trang luyện tập | Gợi ý lấy từ kho của lớp (463 bài), bài ngân hàng có nhãn Ngân hàng, p̂ gần 0,7 | `09` | Đạt |
| M11 | hs01 trả lời đúng, hs02 trả lời sai cùng một bài sinh | Độ khó bài 0,286 → 0,176 → 0,426 (K = 1, rồi 0,5), số lần trả lời 2 | — | Đạt |
| M12 | Giáo viên chạy vòng sinh ở chế độ Socratic (`Equation-Solving-More-Than-Two-Steps`, 1 bài) rồi duyệt | Bài có câu hỏi mở đầu và câu hỏi tiếp theo, trích bài mẫu; trang học sinh hiện nhãn Socratic, khung hội thoại và ô đáp án cuối riêng | — | Đạt |
| M13 | Học sinh nhắn "không biết bắt đầu", gõ sai dấu, rồi xin đáp án | Gia sư (LLM) gợi ý từng bước, không lộ đáp án | — | Đạt (3 lượt đều do LLM trả lời, 1,2–1,9 s); lượt sai dấu được nhận xét "bỏ ngoặc đúng" trước khi nhắc kiểm tra dấu |
| M14 | Học sinh giải đúng từng bước rồi gõ "x = 7/4" | Gia sư ghi nhận từng bước; lời giải cuối được chấm đúng | — | Đạt sau khi sửa (TC49, TC50). Lần đầu: bước đúng mang nhãn Gợi ý, "x = 7/4" và "1.75" bị chấm sai, hội thoại dừng vì hết 4 lượt |
| M15 | Nộp đáp án cuối "7/4" | Chấm đúng; hội thoại còn hiển thị, chỉ đọc | — | Đạt |
| M16 | Chạy lại M13–M14 sau khi sửa (hs07 giải đúng từng bước, hs08 sai dấu rồi xin đáp án) | hs07: 3 lượt "Bước đúng", "x = 7/4" được chấm Đúng; hs08: lượt sai dấu được chỉ ra là sai, không lộ đáp án | `12` (hs07) | Đạt |
| M17 | Đáp án cuối "x = 7/4" (hs07) và "1,75" (hs08) | Cả hai được chấm đúng | — | Đạt |
| M18 | `dev.sh up` với `LLM_BACKEND=openrouter` | Dịch vụ nhận khóa OpenRouter từ `lmsrag/.env`; `status` báo credit còn lại | — | Đạt |
