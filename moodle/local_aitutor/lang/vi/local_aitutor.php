<?php
// This file is part of the RAG AI tutor project (P3-06).

/**
 * Chuỗi tiếng Việt cho local_aitutor.
 *
 * @package    local_aitutor
 * @license    http://www.gnu.org/copyleft/gpl.html GNU GPL v3 or later
 */

defined('MOODLE_INTERNAL') || die();

$string['pluginname'] = 'Gia sư AI';
$string['aitutor:manage'] = 'Sinh và duyệt bài của Gia sư AI';
$string['aitutor:practice'] = 'Luyện tập bài của Gia sư AI';

// Cài đặt.
$string['serviceurl'] = 'URL dịch vụ';
$string['serviceurl_desc'] = 'Địa chỉ gốc của dịch vụ gia sư. Từ container Moodle Docker, dịch vụ chạy trên máy host có địa chỉ http://host.docker.internal:8800.';
$string['servicetoken'] = 'Token dịch vụ';
$string['servicetoken_desc'] = 'Trùng với SERVICE_TOKEN trong file .env của dịch vụ. Gửi kèm dạng "Authorization: Bearer".';
$string['idsalt'] = 'Chuỗi băm id';
$string['idsalt_desc'] = 'Khóa bí mật dùng để đổi id người dùng và khóa học của Moodle thành bí danh trước khi gửi đi. Không đổi sau khi học sinh đã bắt đầu, nếu không lịch sử của họ trên dịch vụ sẽ mất.';
$string['timeout'] = 'Thời gian chờ (giây)';
$string['timeout_desc'] = 'Một vòng sinh mất khoảng 30–60 giây cho mỗi bài, nên vòng có ba nhóm có thể kéo dài vài phút. Đặt 900 giây là an toàn.';
$string['skill_catalog_unavailable'] = 'Không tải được danh sách kỹ năng của kho ngữ liệu ({$a}); khi dịch vụ phản hồi lại thì sinh bài được.';
$string['skill_catalog_empty'] = 'Kho ngữ liệu hiện không có bài tập đã ánh xạ kỹ năng.';
$string['generate_unavailable'] = 'Chưa sinh bài được: không tải được danh sách kỹ năng từ dịch vụ.';
$string['generate_nooffered'] = 'Chưa sinh bài được: kho ngữ liệu chưa có chủ đề nào có bài mà dịch vụ tự chấm được.';

// Lỗi.
$string['error_notconfigured'] = 'Gia sư AI chưa được cấu hình: hãy nhập URL và token dịch vụ trong trang cài đặt plugin.';
$string['error_nosalt'] = 'Gia sư AI chưa được cấu hình: hãy nhập chuỗi băm id trong trang cài đặt plugin.';
$string['error_unreachable'] = 'Không kết nối được dịch vụ gia sư ({$a}).';
$string['error_httperror'] = 'Dịch vụ gia sư từ chối yêu cầu ({$a}).';
$string['error_badresponse'] = 'Dịch vụ gia sư trả về dữ liệu không phải JSON.';
$string['formexpired'] = 'Form này không còn hợp lệ. Hãy tải lại trang rồi thử lại.';
$string['notenrolled'] = 'Người dùng này không ghi danh trong khóa học.';

// Trang.
$string['teacherpage'] = 'Gia sư AI: bài tập';
$string['practicepage'] = 'Gia sư AI: luyện tập';
$string['profilepage'] = 'Gia sư AI: hồ sơ năng lực';
$string['task_sync'] = 'Gửi bài làm quiz và các lượt đang chờ sang dịch vụ gia sư';

// Trang giáo viên.
$string['generateheader'] = 'Sinh bài tập';
$string['skilltag'] = 'Chủ đề';
$string['skilltag_help'] = 'Các chủ đề mà vòng sinh phục vụ được cả lớp: có bài thật trong kho ngữ liệu mà dịch vụ tự chấm, và mô hình sinh được bài ở ít nhất một mức. Nhóm nào có mức AI sinh tới được thì nhận bài mới, các nhóm khác nhận bài ngân hàng, nên không học sinh nào bị bỏ trống. Xếp theo mảng kiến thức; gõ tên chủ đề (có dấu hay không dấu đều được) hoặc mã kỹ năng, ví dụ Percent-Of. Mỗi chủ đề cho biết số bài ngân hàng, các mức AI sinh được và số bài lớp đang có.';
$string['skilltag_choose'] = 'Chọn chủ đề';
$string['count_help'] = 'Dịch vụ tự chọn mức khó từ dữ liệu của lớp. Với mỗi học sinh, dịch vụ đếm số bài chưa làm trong kho của lớp mà khả năng làm đúng dự đoán nằm trong vùng phát triển gần (ZPD). Học sinh thiếu bài được chia tối đa ba nhóm theo mức thành thạo; mỗi nhóm có độ khó mục tiêu d* (khả năng làm đúng 0,7). Dịch vụ sinh số bài này cho mỗi nhóm mà đường cong độ khó đã đo của mô hình sinh đạt tới d* (sai lệch không quá 0,10), và chỉ từ bài gốc gần mức đó; các nhóm còn lại dùng bài ngân hàng. Lần đầu, các bài ngân hàng tự chấm được của kỹ năng được thêm vào kho của lớp.';
$string['roundrunning'] = 'Đang lập vòng sinh cho lớp và sinh bài cho các nhóm cần (khoảng 30–60 giây mỗi bài)… Đừng tải lại trang.';
$string['roundsummary'] = 'Vòng sinh: {$a->lacking}/{$a->size} học sinh thiếu bài vừa sức. Kho của lớp có {$a->bank} bài ngân hàng; đã sinh {$a->new} bài mới, {$a->review} bài cần sửa trước khi duyệt.';
$string['roundgroup_generate'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): sinh {$a->count} bài, yêu cầu mức {$a->level}.';
$string['roundgroup_bank'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): mô hình sinh không đạt độ khó này, dùng bài ngân hàng.';
$string['roundgroup_nobank'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): kỹ năng không có bài ngân hàng tự chấm được, nên sinh {$a->count} bài ở mức gần nhất ({$a->level}).';
$string['roundgroup_nocurve'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): mô hình sinh chưa được đo đường cong độ khó, dùng bài ngân hàng.';
$string['roundgroup_nosource'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): kỹ năng không có bài ngân hàng tự chấm được, cũng không có bài mẫu gần mức mà mô hình sinh đạt được, nên không chuẩn bị được bài; giáo viên cần thêm bài thủ công.';
$string['bankpoolinfo'] = 'Kho của lớp còn có {$a} bài ngân hàng (đã có đáp án, không cần duyệt); học sinh thấy chúng trong trang luyện tập. Xem và ẩn từng bài ở mục "Ngân hàng".';
$string['bankview_help'] = 'Bài ngân hàng lấy từ Khan Academy và GSM8K, đã có đáp án nên không cần duyệt. Bài bị ẩn không hiện cho học sinh lớp này, và hệ thống không tính nó khi chia nhóm hay gợi ý bài. Bấm "Hiện lại" để dùng lại; các lớp khác không bị ảnh hưởng.';
$string['source_bank'] = 'Ngân hàng';
$string['level1'] = '1 (rất dễ)';
$string['level2'] = '2 (dễ)';
$string['level3'] = '3 (trung bình)';
$string['level4'] = '4 (khó)';
$string['level5'] = '5 (rất khó)';
$string['count'] = 'Số bài mỗi nhóm';
$string['count_invalid'] = 'Chọn từ 1 đến 10 bài mỗi nhóm.';
$string['generate'] = 'Sinh bài';
$string['duplicateprompt'] = 'Trùng đề với bài khác';
$string['emptyprompt'] = 'Bài này không có đề (sinh bài bị lỗi). Hãy sửa hoặc loại bài.';
$string['softfailed'] = 'Không cập nhật được trang. Hãy tải lại trang để xem trạng thái mới nhất.';
$string['grading'] = 'Đang chấm bài…';
$string['tasklist'] = 'Bài tập của khóa học';
$string['notasks'] = 'Chưa có bài nào. Hãy dùng form phía trên.';
$string['attempts'] = 'Số lượt làm';
$string['needsreview_help'] = 'Kết quả của mô hình không qua được bước kiểm tra. Nếu các ô bài tập đang trống, mô hình chưa tạo được đề hợp lệ; hãy nhập đề và đáp án mới hoặc loại bài.';
$string['edittask'] = 'Sửa bài';
$string['prompt'] = 'Đề bài';
$string['prompt_placeholder'] = 'Nhập đầy đủ nội dung đề bài.';
$string['hints'] = 'Gợi ý';
$string['hints_help'] = 'Mỗi dòng một gợi ý, tối đa 10.';
$string['reason'] = 'Lý do giao bài';
$string['answerkey'] = 'Đáp án';
$string['answerkey_help'] = 'Đáp án hiện tại được điền từ dịch vụ. Sửa nếu cần; để trống thì giữ đáp án cũ. Trường này chỉ hiển thị cho giáo viên, không hiển thị cho học sinh.';
$string['answerkey_placeholder'] = 'Nhập đáp án đúng của bài tập mới.';
$string['review_empty_task'] = 'Dịch vụ không trả về đề bài hợp lệ nên các ô đang trống. Hãy nhập đầy đủ đề và đáp án mới, lưu lại rồi duyệt bài — hoặc loại bài.';
$string['toomanyhints'] = 'Tối đa 10 gợi ý.';
$string['review_approve'] = 'Duyệt';
$string['review_edit'] = 'Sửa';
$string['review_reject'] = 'Loại';
$string['review_hide'] = 'Ẩn khỏi lớp';
$string['review_show'] = 'Hiện lại';
$string['review_delete'] = 'Xóa';
$string['review_approve_done'] = 'Đã duyệt bài: học sinh có thể luyện tập.';
$string['review_reject_done'] = 'Đã loại bài.';
$string['review_hide_done'] = 'Đã ẩn bài: học sinh lớp này không thấy bài nữa.';
$string['review_show_done'] = 'Đã hiện lại bài cho học sinh.';
$string['review_delete_done'] = 'Đã xóa bài.';
$string['review_edit_done'] = 'Đã lưu bài ở trạng thái nháp. Hãy duyệt để giao cho học sinh.';

// Trạng thái.
$string['status_draft'] = 'Nháp';
$string['status_needs_review'] = 'Cần duyệt';
$string['status_approved'] = 'Đã duyệt';
$string['status_rejected'] = 'Bị loại';
$string['status_hidden'] = 'Đã ẩn';
$string['status_pending'] = 'Đang chờ gửi';
$string['status_graded'] = 'Đã chấm';
$string['status_processing'] = 'Đang chấm';
$string['statusinfo_pending'] = 'Không kết nối được dịch vụ. Bài làm của em đã được lưu và sẽ được chấm tự động.';
$string['statusinfo_needs_review'] = 'Giáo viên sẽ kiểm tra câu trả lời này.';
$string['statusinfo_processing'] = 'Bài làm đang được chấm. Tải lại trang sau ít phút.';
$string['statusinfo_rejected'] = 'Dịch vụ không nhận câu trả lời này.';

// Trang luyện tập.
$string['nopractice'] = 'Khóa học chưa có bài nào được duyệt.';
$string['lastresult'] = 'Kết quả gần nhất';
$string['start'] = 'Làm bài';
$string['tryagain'] = 'Làm lại';
$string['nexttask'] = 'Bài tiếp theo';
$string['viewresult'] = 'Xem kết quả';
$string['nonexttask'] = 'Bạn đã làm hết các bài của khóa học.';
$string['youranswer'] = 'Câu trả lời';
$string['submitanswer'] = 'Nộp bài';
$string['savedforlater'] = 'Dịch vụ gia sư đang không hoạt động. Bài làm đã được lưu và sẽ được chấm sau.';
$string['result'] = 'Kết quả';
$string['correct'] = 'Đúng';
$string['incorrect'] = 'Chưa đúng';
$string['newmastery'] = 'Mức thành thạo';
$string['masterybefore'] = 'Trước';
$string['masteryafter'] = 'Sau';
$string['showhints'] = 'Xem gợi ý';
$string['sources'] = 'Nguồn';
$string['backtolist'] = 'Quay lại danh sách bài';

// Trang hồ sơ.
$string['nolearners'] = 'Khóa học chưa có học sinh.';
$string['viewprofile'] = 'Xem hồ sơ';
$string['totalattempts'] = 'Số câu trả lời đã được dịch vụ chấm: {$a}';
$string['coldstart'] = 'Đang làm quen';
$string['weakskills'] = 'Kỹ năng yếu';
$string['strongskills'] = 'Kỹ năng mạnh';
$string['mastery'] = 'Mức thành thạo';
$string['practisedskills'] = 'Kỹ năng đã luyện';
$string['allskills'] = 'Tất cả kỹ năng ({$a})';
$string['history'] = 'Các câu trả lời gần nhất';

// Quyền riêng tư.
$string['privacy:metadata:attempt'] = 'Câu trả lời của học sinh cho bài của Gia sư AI.';
$string['privacy:metadata:attempt:userid'] = 'Học sinh.';
$string['privacy:metadata:attempt:taskid'] = 'Bài được trả lời.';
$string['privacy:metadata:attempt:answer'] = 'Câu trả lời.';
$string['privacy:metadata:attempt:correct'] = 'Câu trả lời có đúng không.';
$string['privacy:metadata:attempt:feedback'] = 'Phản hồi của dịch vụ.';
$string['privacy:metadata:attempt:masteryafter'] = 'Mức thành thạo kỹ năng sau câu trả lời.';
$string['privacy:metadata:attempt:timecreated'] = 'Thời điểm trả lời.';
$string['privacy:metadata:task'] = 'Bài được sinh cho một khóa học.';
$string['privacy:metadata:task:createdby'] = 'Giáo viên đã sinh bài.';
$string['privacy:metadata:service'] = 'Câu trả lời được gửi sang dịch vụ gia sư để chấm và cập nhật mô hình người học. Người dùng chỉ được nhận diện bằng bí danh có khóa.';
$string['privacy:metadata:service:pseudonym'] = 'Bí danh HMAC của id người dùng Moodle.';
$string['privacy:metadata:service:answer'] = 'Câu trả lời.';
$string['privacy:metadata:service:message'] = 'Tin nhắn học sinh gửi cho gia sư Socratic.';
$string['privacy:metadata:turn'] = 'Hội thoại Socratic giữa học sinh và gia sư về một bài.';
$string['privacy:metadata:turn:userid'] = 'Học sinh.';
$string['privacy:metadata:turn:content'] = 'Tin nhắn của học sinh hoặc câu trả lời của gia sư.';

// Chế độ và nguồn (trang giáo viên và trang luyện tập).
$string['mode'] = 'Chế độ';
$string['mode_help'] = 'Luyện tập: học sinh trả lời, dịch vụ chấm. Socratic: học sinh có thêm gia sư hỏi từng câu một và gợi ý dần từng bước, không đưa đáp án; đáp án cuối vẫn được chấm như chế độ luyện tập.';
$string['mode_practice'] = 'Luyện tập';
$string['mode_socratic'] = 'Socratic';
$string['firstquestion'] = 'Câu hỏi đầu của gia sư';
$string['citationexcerpts'] = 'Xem {$a} đoạn trích dẫn';

// Gợi ý bài (xếp hạng của Tầng 4 trên các bài đã duyệt).
$string['recommended'] = 'Gợi ý cho bạn';
$string['recommendednext'] = 'Bài nên làm tiếp';
$string['recommended_help'] = 'Dịch vụ xếp hạng các bài chưa làm dựa trên mức thành thạo và khả năng làm đúng dự đoán của bạn. Với mô hình v2 hiện tại, bài có khả năng làm đúng dự đoán gần 70% được ưu tiên.';
$string['norecommendation'] = 'Hiện chưa lấy được gợi ý cá nhân hóa; danh sách bài theo thứ tự được giao.';
$string['rankreason'] = 'thành thạo {$a->skill} {$a->mastery}, độ khó bài {$a->difficulty} (Δ = {$a->delta}), khả năng làm đúng dự đoán {$a->phat}.';
$string['rankcoldstart'] = 'Chưa có câu trả lời nào nên mức thành thạo bắt đầu ở mức trung bình của kỹ năng.';
$string['zpd_in'] = 'Vừa sức';
$string['zpd_near'] = 'Sát trình độ';
$string['zpd_stretch'] = 'Thử thách';
$string['zpd_easy'] = 'Ôn lại';
$string['zpd_hard'] = 'Còn khó';
$string['nextwhy'] = 'Bài tiếp theo được chọn cho bạn:';

// Gia sư Socratic.
$string['tutorpanel'] = 'Gia sư Socratic';
$string['tutorpanel_help'] = 'Chia sẻ cách làm để nhận câu hỏi dẫn dắt. Nộp đáp án ở ô riêng bên dưới.';
$string['finalanswer'] = 'Đáp án cuối (được chấm)';
$string['finalanswer_help'] = 'Chỉ câu trả lời này được chấm và cập nhật mức thành thạo. Bạn nộp lúc nào cũng được, có hỏi gia sư hay không.';

// Trang học sinh: tiến độ, kết quả, lý do bằng lời thường.
$string['progresssummary'] = 'Bạn đã làm {$a->done}/{$a->total} bài, đúng {$a->correct} bài.';
$string['alltasks'] = 'Tất cả bài';
$string['notstarted'] = 'Chưa làm';
$string['chance'] = 'Khả năng bạn làm đúng: khoảng {$a}';
$string['rankdetail'] = 'mức thành thạo {$a->skill} của bạn {$a->mastery}, độ khó bài {$a->difficulty}';
$string['masterychange'] = '{$a->skill}: mức thành thạo từ {$a->before} thành {$a->after}';

// Bộ lọc danh sách bài của giáo viên.
$string['filter_all'] = 'Tất cả';
$string['filter_todo'] = 'Chờ duyệt';
$string['filter_approved'] = 'Đã duyệt';
$string['filter_rejected'] = 'Đã loại';
$string['filter_bank'] = 'Ngân hàng';
$string['nofiltered'] = 'Không có bài nào ở trạng thái này.';
$string['nobank'] = 'Lớp chưa có bài ngân hàng nào. Bài ngân hàng của một kỹ năng vào kho của lớp khi chạy vòng sinh cho kỹ năng đó.';
$string['tasksearch'] = 'Tìm bài';
$string['filter_allskills'] = 'Tất cả chủ đề';
$string['filter_allmodes'] = 'Mọi chế độ';
$string['filter_allstates'] = 'Mọi bài';
$string['filter_state_todo'] = 'Chưa làm';
$string['filter_state_done'] = 'Đã làm';
$string['filter_state_correct'] = 'Làm đúng';
$string['filter_state_incorrect'] = 'Làm sai';
$string['filter_apply'] = 'Lọc';
$string['filter_clear'] = 'Xóa bộ lọc';
$string['nomatch'] = 'Không có bài nào khớp với tìm kiếm và bộ lọc.';
$string['matchcount'] = '{$a->shown} / {$a->total} bài';
$string['tutorname'] = 'Gia sư';
$string['you'] = 'Bạn';
$string['tutormessage'] = 'Câu trả lời của bạn cho gia sư';
$string['tutorrestart'] = 'Bắt đầu hội thoại mới';
$string['tutorsend'] = 'Gửi';
$string['tutorsending'] = 'Gia sư đang đọc câu trả lời…';
$string['tutorfailed'] = 'Gia sư không trả lời được: {$a}';
$string['tutordone'] = 'Hội thoại đã kết thúc. Hãy nộp đáp án cuối ở bên dưới, hoặc bắt đầu hội thoại mới.';
$string['tutorstatus_next_step'] = 'Bước đúng';
$string['tutorstatus_hint'] = 'Gợi ý';
$string['tutorstatus_correct'] = 'Đúng';
$string['tutorstatus_limit_reached'] = 'Kết thúc hội thoại';

// Tổng quan lớp (trang hồ sơ, giáo viên).
$string['classoverview'] = 'Tổng quan lớp';
$string['classoverview_help'] = 'Mức thành thạo của từng học sinh ở các kỹ năng có bài trong khóa, lấy từ dịch vụ. Số trong khung viền đứt là kỹ năng học sinh chưa luyện (mức khởi đầu của kỹ năng); ×n là số câu trả lời đã được chấm. Bấm vào tên để mở hồ sơ của học sinh.';
$string['classmean'] = 'Trung bình lớp';
$string['nooverview'] = 'Chưa lấy được tổng quan lớp: {$a}';
$string['attemptscount'] = '{$a} câu trả lời đã chấm';

// Bố cục trang (mẫu Material Design 3 trên token của theme).
$string['tab_practice'] = 'Luyện tập';
$string['tab_profile'] = 'Tiến bộ của tôi';
$string['tab_class'] = 'Tổng quan lớp';
$string['tab_teacher'] = 'Bài tập';
$string['subtitle_practice'] = 'Bài tập vừa sức với bạn, có gia sư gợi ý từng bước.';
$string['subtitle_profile'] = 'Mức thành thạo từng kỹ năng, cập nhật sau mỗi câu trả lời được chấm.';
$string['subtitle_class'] = 'Mức thành thạo của từng học sinh ở các kỹ năng của khóa học.';
$string['subtitle_teacher'] = 'Quản lý bài tập và chủ đề cho lớp.';
$string['stat_done'] = 'Bài đã làm';
$string['stat_correct'] = 'Câu đúng';
$string['stat_accuracy'] = 'Tỉ lệ đúng';
$string['stat_graded'] = 'Câu đã chấm';
$string['stat_practised'] = 'Kỹ năng đã luyện';
$string['recommended_top'] = 'Nên làm ngay';
$string['empty_practice_title'] = 'Chưa có bài tập';
$string['empty_teacher_title'] = 'Chưa có bài sinh nào';
$string['whythistask'] = 'Vì sao có bài này?';
$string['hint_next'] = 'Gợi ý tiếp theo';
$string['answer_placeholder'] = 'Nhập đáp án, ví dụ 42';
$string['tutor_placeholder'] = 'Trả lời gia sư… (Enter để gửi, Shift+Enter để xuống dòng)';
$string['correct_title'] = 'Chính xác!';
$string['incorrect_title'] = 'Chưa đúng';
$string['band_low'] = 'Cần luyện thêm';
$string['band_mid'] = 'Đang tiến bộ';
$string['band_high'] = 'Thành thạo';
$string['band_prior'] = 'Chưa luyện: mức thành thạo khởi đầu của kỹ năng';
$string['coldstart_title'] = 'Hồ sơ bắt đầu từ câu trả lời đầu tiên';
$string['startpractice'] = 'Bắt đầu luyện tập';
$string['skillsearch'] = 'Tìm kỹ năng';
$string['learnercount'] = '{$a} học sinh';
$string['backtoclass'] = 'Quay lại tổng quan lớp';
$string['backtotasks'] = 'Quay lại danh sách bài';
$string['edittask_help'] = 'Lưu xong, bài trở về trạng thái nháp: hãy duyệt lại để học sinh thấy bài.';
$string['step1'] = 'Chọn chủ đề và chế độ';
$string['step2'] = 'Dịch vụ chia lớp theo mức thành thạo và chuẩn bị bài cho các nhóm cần';
$string['step3'] = 'Duyệt bài sinh ra: học sinh chỉ thấy bài đã duyệt';
$string['reject_confirm_title'] = 'Loại bài này?';
$string['reject_confirm'] = 'Học sinh sẽ không thấy bài này, và không duyệt lại được từ trang này.';
$string['delete_confirm_title'] = 'Xóa bài này?';
$string['delete_confirm'] = 'Bài bị xóa hẳn khỏi Moodle và dịch vụ, không khôi phục được. Chỉ xóa được bài chưa học sinh nào làm.';
$string['delete_answered'] = 'Bài đã có học sinh làm nên không xóa được (lịch sử và mức thành thạo của học sinh dựa trên nó). Hãy loại bài nếu không muốn giao nữa.';
$string['topic_search'] = 'Tìm chủ đề: phần trăm, phương trình, ma trận…';
$string['topic_showall'] = 'Hiện danh sách chủ đề';
$string['topic_count'] = '{$a} chủ đề';
$string['topic_none'] = 'Không có chủ đề nào khớp với "{$a}".';
$string['topic_bank'] = '{$a} bài ngân hàng';
$string['topic_levels'] = 'AI sinh mức {$a}';
$string['topic_nolevels'] = 'AI chưa sinh được';
$string['topic_pool'] = 'Lớp đang có {$a} bài';
$string['topic_hint_both'] = 'Vòng sinh: nhóm có mức mà AI sinh tới được thì nhận bài mới, các nhóm khác dùng bài ngân hàng.';
$string['topic_hint_bank'] = 'Dịch vụ chưa đo đường cong của mô hình sinh nên chưa sinh bài: vòng sinh chỉ thêm bài ngân hàng vào kho của lớp.';
$string['topic_gone'] = 'Chủ đề này không còn trong kho ngữ liệu của dịch vụ. Hãy chọn lại.';
$string['topic_notoffered'] = 'Chủ đề này không có trong danh sách: kho ngữ liệu không có bài tự chấm của nó, hoặc mô hình sinh không sinh được ở mức nào, nên vòng sinh không phục vụ được cả lớp. Hãy chọn chủ đề khác.';

$string['task_gone'] = 'Bài này không còn được giao: giáo viên đã ẩn, loại hoặc xóa bài. Câu trả lời (nếu có) chưa được gửi.';

$string['task_missing'] = 'Bài này không còn trong danh sách, có thể đã được xóa ở một thẻ khác.';

$string['topic_required'] = 'Hãy chọn một chủ đề.';

// Topics: the areas, then the name of each skill of the corpus (classes/skills.php).
$string['skillarea_number'] = 'Số và phép tính';
$string['skillarea_fraction'] = 'Phân số, số thập phân, phần trăm, tỉ lệ';
$string['skillarea_algebra'] = 'Biểu thức, phương trình, bất phương trình';
$string['skillarea_functions'] = 'Hàm số và đồ thị';
$string['skillarea_geometry'] = 'Hình học và đo lường';
$string['skillarea_trig'] = 'Lượng giác';
$string['skillarea_stats'] = 'Thống kê, xác suất, tổ hợp';
$string['skillarea_matrix'] = 'Ma trận và vectơ';
$string['skillarea_chemistry'] = 'Hóa học';
$string['skillarea_other'] = 'Khác';
$string['skill:Absolute-Value'] = 'Giá trị tuyệt đối';
$string['skill:Addition-and-Subtraction-Integers'] = 'Cộng, trừ số nguyên';
$string['skill:Addition-Whole-Numbers'] = 'Cộng số tự nhiên';
$string['skill:Divisibility-Rules'] = 'Dấu hiệu chia hết';
$string['skill:Division-Whole-Numbers'] = 'Chia số tự nhiên';
$string['skill:Expanded-Standard-and-Word-Notation'] = 'Viết số dạng khai triển, chuẩn và bằng chữ';
$string['skill:Exponents'] = 'Lũy thừa';
$string['skill:Greatest-Common-Factor'] = 'Ước chung lớn nhất';
$string['skill:junyi:addition-subtraction'] = 'Phép cộng và phép trừ';
$string['skill:junyi:complex-numbers'] = 'Số phức';
$string['skill:junyi:exponents-radicals'] = 'Lũy thừa và căn thức';
$string['skill:junyi:multiplication-division'] = 'Phép nhân và phép chia';
$string['skill:khan:comparing_whole_numbers'] = 'So sánh số tự nhiên';
$string['skill:khan:comparing_whole_numbers_2'] = 'So sánh số tự nhiên (dạng 2)';
$string['skill:khan:cube_roots_2'] = 'Căn bậc ba';
$string['skill:khan:logarithms_1.5'] = 'Logarit';
$string['skill:Least-Common-Multiple'] = 'Bội chung nhỏ nhất';
$string['skill:Multiplication-and-Division-Integers'] = 'Nhân, chia số nguyên';
$string['skill:Multiplication-Whole-Numbers'] = 'Nhân số tự nhiên';
$string['skill:Order-of-Operations-All'] = 'Thứ tự thực hiện phép tính';
$string['skill:Order-of-Operations-positive-reals'] = 'Thứ tự thực hiện phép tính với số thực dương';
$string['skill:Prime-Factor'] = 'Phân tích ra thừa số nguyên tố';
$string['skill:Prime-Number'] = 'Số nguyên tố';
$string['skill:Rounding'] = 'Làm tròn số';
$string['skill:Scientific-Notation'] = 'Ký hiệu khoa học';
$string['skill:Square-Root'] = 'Căn bậc hai';
$string['skill:Subtraction-Whole-Numbers'] = 'Trừ số tự nhiên';
$string['skill:Addition-and-Subtraction-Fractions'] = 'Cộng, trừ phân số';
$string['skill:Addition-and-Subtraction-Positive-Decimals'] = 'Cộng, trừ số thập phân dương';
$string['skill:Conversion-of-Fraction-Decimals-Percents'] = 'Đổi giữa phân số, số thập phân và phần trăm';
$string['skill:Division-Fractions'] = 'Chia phân số';
$string['skill:Equivalent-Fractions'] = 'Phân số bằng nhau';
$string['skill:Finding-Percents'] = 'Tìm tỉ số phần trăm';
$string['skill:Fraction-Of'] = 'Phân số của một số';
$string['skill:junyi:decimals'] = 'Số thập phân';
$string['skill:junyi:fractions'] = 'Phân số';
$string['skill:junyi:rates-and-ratios'] = 'Tỉ số và tỉ lệ';
$string['skill:Multiplication-and-Division-Positive-Decimals'] = 'Nhân, chia số thập phân dương';
$string['skill:Multiplication-Fractions'] = 'Nhân phân số';
$string['skill:Ordering-Fractions'] = 'So sánh, sắp xếp phân số';
$string['skill:Ordering-Positive-Decimals'] = 'So sánh, sắp xếp số thập phân dương';
$string['skill:Percent-Discount'] = 'Giảm giá theo phần trăm';
$string['skill:Percent-Increase-or-Decrease'] = 'Phần trăm tăng, giảm';
$string['skill:Percent-Of'] = 'Phần trăm của một số';
$string['skill:Proportion'] = 'Tỉ lệ thức';
$string['skill:Unit-Rate'] = 'Tỉ số đơn vị (đơn giá, vận tốc)';
$string['skill:Algebraic-Simplification'] = 'Rút gọn biểu thức đại số';
$string['skill:Choose-an-Equation-from-Given-Information'] = 'Lập phương trình từ đề bài';
$string['skill:Combining-Like-Terms'] = 'Thu gọn số hạng đồng dạng';
$string['skill:Distributive-Property'] = 'Tính chất phân phối';
$string['skill:Equation-Solving-More-Than-Two-Steps'] = 'Giải phương trình (nhiều hơn hai bước)';
$string['skill:Equation-Solving-Two-or-Fewer-Steps'] = 'Giải phương trình (tối đa hai bước)';
$string['skill:Factoring-Polynomials-Standard'] = 'Phân tích đa thức thành nhân tử';
$string['skill:junyi:linear-equations-and-inequalitie'] = 'Phương trình và bất phương trình bậc nhất';
$string['skill:junyi:polynomials'] = 'Đa thức';
$string['skill:junyi:quadtratics'] = 'Phương trình và hàm số bậc hai';
$string['skill:junyi:sequence_and_series'] = 'Dãy số và cấp số';
$string['skill:junyi:solving-linear-equations-and-inequalities'] = 'Giải phương trình và bất phương trình bậc nhất';
$string['skill:junyi:systems-of-eq-and-ineq'] = 'Hệ phương trình và hệ bất phương trình';
$string['skill:khan:adding_and_subtracting_rational_expressions'] = 'Cộng, trừ phân thức đại số';
$string['skill:khan:adding_and_subtracting_rational_expressions_0.5'] = 'Cộng, trừ phân thức đại số (dạng 0,5)';
$string['skill:khan:adding_and_subtracting_rational_expressions_1.5'] = 'Cộng, trừ phân thức đại số (dạng 1,5)';
$string['skill:khan:adding_and_subtracting_rational_expressions_2'] = 'Cộng, trừ phân thức đại số (dạng 2)';
$string['skill:khan:completing_the_square_in_quadratic_expressions'] = 'Đưa về dạng bình phương đủ';
$string['skill:khan:extraneous_solutions'] = 'Nghiệm ngoại lai';
$string['skill:khan:multiplying_and_dividing_rational_expressions_1'] = 'Nhân, chia phân thức đại số (dạng 1)';
$string['skill:khan:multiplying_and_dividing_rational_expressions_2'] = 'Nhân, chia phân thức đại số (dạng 2)';
$string['skill:khan:multiplying_and_dividing_rational_expressions_3'] = 'Nhân, chia phân thức đại số (dạng 3)';
$string['skill:khan:multiplying_polynomials_0.5'] = 'Nhân đa thức (dạng 0,5)';
$string['skill:khan:partial_fraction_expansion_1'] = 'Tách phân thức thành tổng phân thức đơn giản';
$string['skill:khan:simplifying_rational_expressions_2'] = 'Rút gọn phân thức đại số';
$string['skill:khan:solving_rational_equations_2'] = 'Giải phương trình chứa ẩn ở mẫu';
$string['skill:Linear-Equations'] = 'Phương trình bậc nhất';
$string['skill:Multiplying-non-Monomial-Polynomials'] = 'Nhân hai đa thức';
$string['skill:Pattern-Finding'] = 'Tìm quy luật';
$string['skill:Picking-Expressions-From-Choices'] = 'Chọn biểu thức phù hợp';
$string['skill:Polynomial-Factors'] = 'Nhân tử của đa thức';
$string['skill:Quadratic-Formula-to-Solve-Quadratic-Equation'] = 'Giải phương trình bậc hai bằng công thức nghiệm';
$string['skill:Recognize-Linear-Pattern'] = 'Nhận biết quy luật tuyến tính';
$string['skill:Simplifying-Expressions-positive-exponents'] = 'Rút gọn biểu thức có số mũ dương';
$string['skill:Solving-for-a-variable'] = 'Biểu diễn một biến theo các biến khác';
$string['skill:Solving-Inequalities'] = 'Giải bất phương trình';
$string['skill:Solving-Systems-of-Linear-Equations'] = 'Giải hệ phương trình bậc nhất';
$string['skill:Substitution'] = 'Thay số vào biểu thức';
$string['skill:Composition-of-Function-Adding'] = 'Hàm hợp và tổng hai hàm';
$string['skill:Finding-Slope-From-Equation'] = 'Tìm hệ số góc từ phương trình';
$string['skill:Finding-Slope-from-Ordered-Pairs'] = 'Tìm hệ số góc qua hai điểm';
$string['skill:Finding-y-intercept-from-Linear-Equation'] = 'Tìm tung độ gốc từ phương trình';
$string['skill:Intercept'] = 'Giao điểm với các trục tọa độ';
$string['skill:junyi:algebra-functions'] = 'Hàm số';
$string['skill:junyi:conic-sections'] = 'Đường conic';
$string['skill:khan:decasteljau'] = 'Đường cong Bézier (thuật toán de Casteljau)';
$string['skill:Midpoint'] = 'Trung điểm đoạn thẳng';
$string['skill:Parallel-and-Perpendicular-Lines'] = 'Đường thẳng song song, vuông góc';
$string['skill:Write-Linear-Equation-from-Ordered-Pairs'] = 'Viết phương trình đường thẳng qua hai điểm';
$string['skill:Area-Circle'] = 'Diện tích hình tròn';
$string['skill:Area-Irregular-Figure'] = 'Diện tích hình ghép';
$string['skill:Area-Parallelogram'] = 'Diện tích hình bình hành';
$string['skill:Area-Rectangle'] = 'Diện tích hình chữ nhật';
$string['skill:Calculations-with-Similar-Figures'] = 'Tính toán với hình đồng dạng';
$string['skill:Circumference'] = 'Chu vi hình tròn';
$string['skill:Complementary-and-Supplementary-Angles'] = 'Góc phụ nhau, góc bù nhau';
$string['skill:junyi:area-perimeter-and-volume'] = 'Diện tích, chu vi và thể tích';
$string['skill:junyi:circle-properties'] = 'Tính chất đường tròn';
$string['skill:junyi:pythagorean-theorem'] = 'Định lý Pythagore';
$string['skill:junyi:segments-and-angles'] = 'Đoạn thẳng và góc';
$string['skill:Perimeter-of-a-Polygon'] = 'Chu vi đa giác';
$string['skill:Properties-and-Classification-Circle'] = 'Các yếu tố của đường tròn';
$string['skill:Volume-Prism'] = 'Thể tích hình lăng trụ';
$string['skill:Volume-Rectangular-Prism'] = 'Thể tích hình hộp chữ nhật';
$string['skill:junyi:trigonometry'] = 'Lượng giác';
$string['skill:khan:pythagorean_identities'] = 'Hệ thức sin² + cos² = 1';
$string['skill:khan:reciprocal_trig_funcs'] = 'Các hàm sec, csc, cot';
$string['skill:khan:trig_addition_identities'] = 'Công thức cộng lượng giác';
$string['skill:Counting-Methods'] = 'Quy tắc đếm';
$string['skill:junyi:probability'] = 'Xác suất';
$string['skill:junyi:statistics'] = 'Thống kê';
$string['skill:khan:expected_value'] = 'Kỳ vọng';
$string['skill:Mean'] = 'Số trung bình cộng';
$string['skill:Median'] = 'Số trung vị';
$string['skill:Mode'] = 'Mốt của mẫu số liệu';
$string['skill:Probability-of-a-Single-Event'] = 'Xác suất của một biến cố';
$string['skill:Probability-of-Two-Distinct-Events'] = 'Xác suất của hai biến cố';
$string['skill:junyi:vectors-matrix'] = 'Vectơ và ma trận';
$string['skill:khan:defined_and_undefined_matrix_operations'] = 'Phép toán ma trận thực hiện được hay không';
$string['skill:khan:matrix_addition_and_subtraction'] = 'Cộng, trừ ma trận';
$string['skill:khan:matrix_determinant_2x2'] = 'Định thức ma trận 2×2';
$string['skill:khan:matrix_determinant_3x3'] = 'Định thức ma trận 3×3';
$string['skill:khan:matrix_dimensions'] = 'Cỡ của ma trận';
$string['skill:khan:matrix_inverse_2x2'] = 'Ma trận nghịch đảo 2×2';
$string['skill:khan:matrix_inverse_3x3'] = 'Ma trận nghịch đảo 3×3';
$string['skill:khan:multiplying_a_matrix_by_a_matrix'] = 'Nhân hai ma trận';
$string['skill:khan:multiplying_a_matrix_by_a_vector'] = 'Nhân ma trận với vectơ';
$string['skill:khan:scalar_matrix_multiplication'] = 'Nhân một số với ma trận';
$string['skill:khan:balancing_chemical_equations'] = 'Cân bằng phương trình hóa học';
$string['skill:khan:ideal_stoichiometry'] = 'Tính theo phương trình hóa học';
$string['skill:khan:limiting_reagent_stoichiometry'] = 'Chất phản ứng hết, chất dư';
$string['skill:junyi:logical-reasoning'] = 'Suy luận logic';

$string['enablegeneration'] = 'Cho phép sinh bài AI';
$string['enablegeneration_desc'] = 'Hiện công cụ tạo bài và duyệt bài tùy chọn.';
$string['topics'] = 'Chủ đề luyện tập';
$string['topics_help'] = 'Mở hoặc đóng bài ngân hàng cho lớp. Bài đã nộp vẫn được lưu.';
$string['topicsaved'] = 'Đã cập nhật kho bài của lớp.';
$string['opentopic'] = 'Mở chủ đề';
$string['closetopic'] = 'Đóng chủ đề';
$string['bankquestion'] = 'Em đã làm đến bước nào rồi? Em đang vướng ở đâu?';
$string['askhelp'] = 'Xin trợ giúp';
$string['via_retrieval'] = 'Dựa trên ví dụ tham khảo ·';
$string['via_method_question'] = 'Gợi ý phương pháp ·';
$string['assisted'] = 'Có trợ giúp';
$string['independent'] = 'Tự giải';
$string['privacy:metadata:attempt:assisted'] = 'Học viên đã nhận trợ giúp khi làm bài hay chưa.';
$string['privacy:metadata:attempt:helpturns'] = 'Số lượt trợ giúp.';
$string['privacy:metadata:attempt:hintlevelmax'] = 'Mức gợi ý cao nhất đã dùng.';
$string['reviewwrong'] = 'Ôn lại bài sai';
$string['referenceexamples'] = 'Ví dụ tham khảo';
$string['openedtopics'] = 'Chủ đề đang mở';
