# Nguồn dựng báo cáo đồ án

Bản báo cáo hiện tại (Chương 1–3, phụ lục): `output/Chuong1_2_3_hoan_thien_13-12_v2.docx`.
Bản này được dựng từ nguồn trong thư mục này; mục lục và danh mục hình, bảng đã cập nhật.
Các quyết định nội dung đã chốt, nguồn số liệu và việc còn mở ở `AGENTS.md` tại gốc repo.

## Cấu trúc

- `tools/content_front.py`: bìa, lời cảm ơn, danh mục viết tắt, Mở đầu.
- `tools/content_c1.py`, `content_c2.py` + `content_c2b.py`, `content_c3.py` + `content_c3b.py`: Chương 1, 2, 3.
- `tools/content_end.py`: Kết luận và các phụ lục; `tools/refs.py`: tài liệu tham khảo.
- `../so_do/`: sơ đồ draw.io (`.drawio` mở được bằng draw.io), ảnh PNG dùng trong báo cáo ở `../so_do/png/`.
  Sơ đồ được sinh bằng `tools/diag_c12.py` (Chương 1–2) và `tools/diag_c3.py` (Chương 3), dùng `tools/dio.py`.
- `../hinh/`: hình khác (biểu đồ độ tin cậy do `tools/hinh_do_tin_cay.py` vẽ; ảnh giao diện đã cắt khung Moodle
  do `tools/cat_anh_giao_dien.py` tạo từ `docs/chuong3/img/p3-06/`).

Mỗi khối nội dung là một tuple: `("h1"|"h2"|"h3", tiêu đề)`, `("p", đoạn)`, `("bul", [ý, …])`,
`("tab", chú thích, khóa, tiêu đề cột, dòng, độ rộng cột, tùy chọn)`, `("fig", tệp, chú thích, khóa, rộng_cm)`,
`("eq", LaTeX, khóa)`. Tham chiếu chéo viết `{f:khóa}` (hình), `{t:khóa}` (bảng), `{e:khóa}` (công thức),
`{c:mã}` (trích dẫn); số được đánh tự động theo chương.

## Sửa báo cáo

Nên sửa trong `tools/content_*.py` rồi dựng lại. Nếu sửa thẳng trong file Word, hãy ghi lại chỗ đã sửa để đưa vào
nguồn, vì lần dựng sau sẽ ghi đè bản Word.

Quy ước đã thống nhất:

- Sơ đồ chỉ đen trắng (`dio.py` tự đổi màu sang thang xám khi lưu).
- Không viết đoạn giới thiệu, lộ trình ở đầu chương hay đầu mục ("Chương này trình bày…, mục 2.1 trình bày…").
- Không ghi tên tệp mã nguồn, đường dẫn mô-đun hay câu lệnh trong văn bản và sơ đồ; gọi theo vai trò
  (tệp tham số, kho đoạn, ngân hàng bài, trang giáo viên, lớp client…). Tên lớp, bảng CSDL, endpoint và
  biến môi trường được giữ vì là nội dung thiết kế.
- Không phần nào nêu trước kết quả của phần sau: Chương 1 không nêu kết quả Chương 2–3; mục 2.1–2.7 chỉ trỏ tới
  2.9.x, không nêu kết quả; mục 3.1–3.3 (yêu cầu, phân tích, thiết kế) không chứa số đo, ảnh chụp hay mã test,
  những thứ đó nằm ở 3.4–3.6.
- Mô tả dữ liệu một cách trung tính; lý do chọn dữ liệu hay tham số đặt ở chỗ dùng.

## Dựng lại

1. `cd mathconv && npm ci` (một lần, để chuyển công thức LaTeX sang MathML).
2. Sơ đồ (khi sửa sơ đồ): `cd tools && python -I diag_c12.py ../../so_do && python -I diag_c3.py ../../so_do`,
   rồi `python -I render.py ../../so_do ../../so_do/png` (cần Google Chrome).
3. `python -I tools/build_report.py <đường_dẫn>.docx` (cần python-docx, lxml, pillow; công thức cần
   `MML2OMML.XSL` của Microsoft Office).
4. Cập nhật mục lục, danh mục bảng/hình và số trang bằng Microsoft Word, rồi xuất PDF:
   `powershell -ExecutionPolicy Bypass -File tools/word_fields.ps1 -Docx <tệp>.docx -Pdf <tệp>.pdf`.
   Script tự mở WINWORD.EXE và chỉ làm việc trên đúng tệp đó; không dùng `Word.Application`
   vì trên một số máy tên đó trỏ tới WPS. Đóng WPS trước khi chạy.
