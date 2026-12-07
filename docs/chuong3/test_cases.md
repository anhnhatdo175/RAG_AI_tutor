# Bảng test case cho mục 3.4

Mỗi dòng ứng với một test tự động trong `lmsrag/tests/`. Cột cuối là kết quả lần chạy ngày 03/12/2026 trong image dịch vụ (`deploy-service`, Python 3.11, mô hình v2), với `configs/` được chép vào container:

```powershell
docker compose -f deploy\docker-compose.yml --env-file .env up -d --build
docker cp configs deploy-service-1:/app/configs
docker exec -w /app deploy-service-1 python -m pytest lmsrag/tests -q
```

Kết quả toàn bộ: **338 passed** trong 104 giây. Image không chứa `configs/`. Nếu không chép thư mục này vào, 6 test đọc `configs/*.yaml` sẽ lỗi `FileNotFoundError`; đây là thiếu tệp cấu hình, không phải lỗi mã.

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
| TC23 | Tầng 4 (v2) | Tính p̂ hiệu chỉnh, nhãn vùng ZPD, mastery cho truy vấn LTR | Đúng công thức của cấu hình đã chốt | `test_service_v2.py::test_p_hat_band_fit_and_ltr_query_mastery` | Đạt |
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
| TC39 | Tầng 3 (v2, dự phòng) | `SERVICE_RETRIEVAL=adaptive_ltr`, có tài liệu cần loại | Thứ tự `template_order`, tài liệu của bài gốc bị bỏ | `test_service_v2.py::test_ltr_retriever_orders_templates_first_and_drops_excluded_documents` | Đạt (07/12) |
| TC40 | Tái lập (dự phòng) | Truy xuất `adaptive_ltr` trên artifacts thật | Trùng danh sách của lần chạy C3 (P3-03) | `test_service_v2.py::test_real_artifacts_reproduce_the_c3_retrieval_run` | Đạt (07/12) |

## B. Kiểm thử thủ công trên Moodle

Chạy trên Moodle 5.3.1+ (moodle-docker, PostgreSQL) với plugin `local_aitutor`; chi tiết ở `reports/RESULTS.md`, dòng P3-06 ngày 28/11. Ảnh từng bước ở `docs/chuong3/img/p3-06/`.

| Mã | Tình huống | Kết quả mong đợi | Ảnh | Kết quả |
|---|---|---|---|---|
| M01 | Quản trị nhập URL, token, chuỗi băm id | Plugin gọi được `/health` | `01-settings.jpg` | Đạt |
| M02 | Giáo viên sinh 2 bài Unit-Rate mức 2 | Bài ở trạng thái Draft trong danh sách | `02-teacher-generate-and-list.jpg` | Đạt |
| M03 | Giáo viên sửa đáp án sai của LLM rồi duyệt | Bài quay về Draft sau khi sửa, rồi Approved | `03`–`05` | Đạt |
| M04 | Học sinh mở trang luyện tập | Chỉ thấy bài đã duyệt, kèm lý do giao bài và trích dẫn | `06`, `07` | Đạt |
| M05 | Học sinh nộp bài | Dịch vụ chấm theo đáp án đã sửa, mastery tăng | `08-learner-result.jpg` | Đạt |
| M06 | Học sinh và giáo viên xem hồ sơ năng lực | Mastery theo kỹ năng, lịch sử trả lời, tổng quan lớp | `09`, `10` | Đạt |
| M07 | Học sinh mở trang giáo viên | Bị chặn bởi quyền `local/aitutor:manage` | `11-learner-no-permission.jpg` | Đạt |
