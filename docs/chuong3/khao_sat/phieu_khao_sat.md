# Phiếu khảo sát người dùng: trợ giảng AI trong Moodle (P3-07, mục 3.6)

## Cách tổ chức

- **Người tham gia:** 10–15 bạn cùng lớp, tự nguyện. Không ai trong nhóm làm đồ án tham gia.
- **Thời gian:** khoảng 15 phút dùng thử và 5 phút điền phiếu cho mỗi người.
- **Môi trường:** Moodle demo chạy bằng `bash moodle/dev.sh up`. Mỗi người dùng một tài khoản học sinh giả (`hs01`–`hs10`) trong khóa `TOAN-DEMO`. Giáo viên của nhóm đã duyệt sẵn ít nhất 5 bài luyện tập và 2 bài Socratic.
- **Ẩn danh:** phiếu không hỏi tên, email hay mã sinh viên. Người phụ trách ghi mỗi phiếu một mã `R01`, `R02`, …, không ghi lại ai ứng với mã nào. Tài khoản `hsXX` đã dùng không được ghi vào phiếu.
- **Nhập kết quả:** chép đáp án vào một file theo mẫu `mau_ket_qua.csv`, rồi chạy:

```powershell
python -m lmsrag.stats.sus ket_qua_khao_sat.csv --json ket_qua_khao_sat.json
```

Báo cáo trong Chương 3 ghi: cỡ mẫu, số phiếu bị loại, SUS trung bình và khoảng tin cậy 95%, trung bình và tỷ lệ đồng ý của 5 câu riêng. Chương 3 cũng ghi rõ đây là mẫu nhỏ, chọn thuận tiện, không đại diện cho người dùng thật.

## Kịch bản dùng thử (đọc cho người tham gia)

1. Đăng nhập bằng tài khoản được phát, mở khóa "Toán – Demo", vào trang **Gia sư AI: luyện tập**.
2. Xem danh sách bài được gợi ý và đọc lý do giao bài của bài đầu tiên.
3. Làm và nộp 3 bài luyện tập. Sau mỗi bài, xem kết quả và mức thành thạo mới.
4. Làm 1 bài Socratic: trả lời từng câu hỏi của trợ giảng, đọc gợi ý khi trả lời sai.
5. Mở trang **Gia sư AI: hồ sơ năng lực** và xem mức thành thạo theo kỹ năng.

Người phụ trách chỉ trả lời câu hỏi về thao tác, không gợi ý cách giải.

## Phần 1. Thang SUS (10 câu)

Chọn một mức cho mỗi câu: 1 = Hoàn toàn không đồng ý, 2 = Không đồng ý, 3 = Trung lập, 4 = Đồng ý, 5 = Hoàn toàn đồng ý.

| Mã | Câu hỏi | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| sus1 | Tôi nghĩ tôi sẽ muốn dùng hệ thống này thường xuyên. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus2 | Tôi thấy hệ thống phức tạp một cách không cần thiết. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus3 | Tôi thấy hệ thống dễ sử dụng. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus4 | Tôi nghĩ tôi sẽ cần người hỗ trợ kỹ thuật mới dùng được hệ thống này. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus5 | Tôi thấy các chức năng của hệ thống được kết hợp với nhau tốt. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus6 | Tôi thấy hệ thống có quá nhiều chỗ không nhất quán. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus7 | Tôi nghĩ hầu hết mọi người sẽ học cách dùng hệ thống này rất nhanh. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus8 | Tôi thấy hệ thống rất rườm rà khi sử dụng. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus9 | Tôi cảm thấy rất tự tin khi dùng hệ thống. | ☐ | ☐ | ☐ | ☐ | ☐ |
| sus10 | Tôi cần học nhiều thứ trước khi có thể dùng được hệ thống này. | ☐ | ☐ | ☐ | ☐ | ☐ |

## Phần 2. Câu hỏi riêng về trợ giảng (5 câu, cùng thang 1–5)

| Mã | Câu hỏi | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| q1 | Bài được giao vừa sức với tôi, không quá dễ cũng không quá khó. | ☐ | ☐ | ☐ | ☐ | ☐ |
| q2 | Lý do giao bài (mức thành thạo, độ khó, vùng phù hợp) dễ hiểu. | ☐ | ☐ | ☐ | ☐ | ☐ |
| q3 | Câu hỏi và gợi ý Socratic giúp tôi tự tìm ra cách giải. | ☐ | ☐ | ☐ | ☐ | ☐ |
| q4 | Tài liệu trích dẫn kèm bài giúp tôi hiểu bài. | ☐ | ☐ | ☐ | ☐ | ☐ |
| q5 | Hồ sơ năng lực phản ánh đúng mức của tôi sau khi làm bài. | ☐ | ☐ | ☐ | ☐ | ☐ |

## Phần 3. Góp ý (không bắt buộc)

Điều bạn thấy hữu ích nhất, và điều cần sửa trước tiên:

&nbsp;

&nbsp;
