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
$string['timeout_desc'] = 'Sinh bài bằng LLM chạy local có thể mất vài phút.';
$string['skills'] = 'Kỹ năng gợi ý';
$string['skills_desc'] = 'Danh sách này chỉ dùng làm gợi ý dự phòng khi không tải được danh mục từ kho ngữ liệu. Giáo viên vẫn có thể gõ mã khác.';
$string['skill_catalog_unavailable'] = 'Không tải được danh mục chủ đề từ kho ngữ liệu ({$a}); đang dùng danh sách gợi ý dự phòng.';
$string['skill_catalog_empty'] = 'Kho ngữ liệu hiện không có bài tập đã ánh xạ kỹ năng.';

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
$string['skilltag_help'] = 'Danh sách được tải từ các kỹ năng có bài tập gốc trong kho ngữ liệu; có thể gõ để tìm hoặc nhập chủ đề khác. Một số chủ đề có thể không có bài ở mức khó đã chọn.';
$string['skilltag_choose'] = 'Chọn hoặc gõ kỹ năng';
$string['level'] = 'Mức khó';
$string['level0'] = 'Theo dữ liệu lớp (khuyến nghị)';
$string['level_help'] = 'Theo dữ liệu lớp: dịch vụ đếm, với mỗi học sinh, số bài chưa làm trong kho của lớp mà khả năng làm đúng dự đoán nằm trong vùng phát triển gần (ZPD). Học sinh thiếu bài được chia tối đa ba nhóm theo mức thành thạo; mỗi nhóm có độ khó mục tiêu d* (khả năng làm đúng 0,7). Dịch vụ chỉ sinh bài cho nhóm mà đường cong độ khó đã đo của mô hình sinh đạt tới d* (sai lệch không quá 0,10); nhóm còn lại dùng bài ngân hàng. Lần đầu, các bài ngân hàng tự chấm được của kỹ năng được thêm vào kho của lớp. Chọn mức 1–5 để sinh cùng một mức cho cả lớp.';
$string['count_help'] = 'Theo dữ liệu lớp: số bài sinh cho mỗi nhóm cần bài. Mức cố định: tổng số bài.';
$string['roundrunning'] = 'Đang lập vòng sinh cho lớp và sinh bài cho các nhóm cần (khoảng 30–60 giây mỗi bài)… Đừng tải lại trang.';
$string['roundsummary'] = 'Vòng sinh: {$a->lacking}/{$a->size} học sinh thiếu bài vừa sức. Kho của lớp có {$a->bank} bài ngân hàng; đã sinh {$a->new} bài mới, {$a->review} bài cần sửa trước khi duyệt.';
$string['roundgroup_generate'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): sinh {$a->count} bài, yêu cầu mức {$a->level}.';
$string['roundgroup_bank'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): mô hình sinh không đạt độ khó này, dùng bài ngân hàng.';
$string['roundgroup_nobank'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): kỹ năng không có bài ngân hàng tự chấm được, nên sinh {$a->count} bài ở mức gần nhất ({$a->level}).';
$string['roundgroup_nocurve'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): mô hình sinh chưa được đo đường cong độ khó, dùng bài ngân hàng.';
$string['roundgroup_nosource'] = 'Nhóm {$a->learners} học sinh (d* = {$a->dstar}): kỹ năng không có bài ngân hàng tự chấm được, cũng không có bài mẫu gần mức mà mô hình sinh đạt được, nên không chuẩn bị được bài; giáo viên cần thêm bài thủ công.';
$string['bankpoolinfo'] = 'Kho của lớp còn có {$a} bài ngân hàng (đã có đáp án, không cần duyệt); học sinh thấy chúng trong trang luyện tập.';
$string['source_bank'] = 'Ngân hàng';
$string['level1'] = '1 (rất dễ)';
$string['level2'] = '2 (dễ)';
$string['level3'] = '3 (trung bình)';
$string['level4'] = '4 (khó)';
$string['level5'] = '5 (rất khó)';
$string['count'] = 'Số bài (mỗi nhóm khi theo dữ liệu lớp)';
$string['grade'] = 'Lớp (không bắt buộc)';
$string['grade_help'] = 'Để trống để dịch vụ tự chọn lớp của bài gốc.';
$string['generate'] = 'Sinh bài';
$string['generating'] = 'Đang sinh {$a} bài, khoảng 30–60 giây mỗi bài… Đừng tải lại trang.';
$string['generated'] = 'Đã sinh {$a->count} bài; {$a->review} bài cần duyệt lại. Bài phải được duyệt thì học sinh mới thấy.';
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
$string['review_approve_done'] = 'Đã duyệt bài: học sinh có thể luyện tập.';
$string['review_reject_done'] = 'Đã loại bài.';
$string['review_edit_done'] = 'Đã lưu bài ở trạng thái nháp. Hãy duyệt để giao cho học sinh.';

// Trạng thái.
$string['status_draft'] = 'Nháp';
$string['status_needs_review'] = 'Cần duyệt';
$string['status_approved'] = 'Đã duyệt';
$string['status_rejected'] = 'Bị loại';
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
$string['coldstart'] = 'Chưa có câu trả lời nào: mỗi kỹ năng bắt đầu ở mức thành thạo trung bình của kỹ năng đó (0,5 nếu dịch vụ không có số liệu).';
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
$string['tutorpanel_help'] = 'Trả lời gia sư từng bước. Sai thì được gợi ý, đúng thì sang câu hỏi tiếp; gia sư không bao giờ đưa đáp án.';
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
$string['nofiltered'] = 'Không có bài nào ở trạng thái này.';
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
$string['classoverview_help'] = 'Mức thành thạo của từng học sinh ở các kỹ năng có bài trong khóa, lấy từ dịch vụ. Số mờ là kỹ năng học sinh chưa luyện (mức trung bình của kỹ năng); ×n là số câu trả lời đã được chấm.';
$string['classmean'] = 'Trung bình lớp';
$string['nooverview'] = 'Chưa lấy được tổng quan lớp: {$a}';
$string['attemptscount'] = '{$a} câu trả lời đã chấm';
