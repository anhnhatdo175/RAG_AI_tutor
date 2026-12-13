# Tư liệu Chương 3 (P3-07)

Thư mục này chứa nguồn sơ đồ, ảnh, bảng test case và phiếu khảo sát cho Chương 3. Mọi sơ đồ vẽ theo mã của dịch vụ mô hình v2 (`final-config`) và plugin `local_aitutor` ngày 03/12/2026.

## Sơ đồ PlantUML

| Tệp nguồn | Ảnh | Mục | Nội dung |
|---|---|---|---|
| `01_use_case.puml` | `img/so_do/01_use_case.png` | 3.1 | Use case tổng quát: Học sinh, Giáo viên, Quản trị; hệ ngoài LLM và cron Moodle |
| `02_lop_phan_tich.puml` | `img/so_do/02_lop_phan_tich.png` | 3.2 | Lớp thực thể pha phân tích |
| `03_tuan_tu_sinh_nhiem_vu.puml` | `img/so_do/03_tuan_tu_sinh_nhiem_vu.png` | 3.2 | Tuần tự: vòng sinh (`/rounds`) và duyệt bài |
| `04_tuan_tu_nop_bai.puml` | `img/so_do/04_tuan_tu_nop_bai.png` | 3.2 | Tuần tự: xếp bài, nộp bài, chấm và cập nhật mastery, kể cả nộp trùng |
| `05_tuan_tu_socratic.puml` | `img/so_do/05_tuan_tu_socratic.png` | 3.2 | Tuần tự: một lượt hội thoại Socratic (`/tutor`) |
| `06_trien_khai.puml` | `img/so_do/06_trien_khai.png` | 3.3 | Triển khai: Moodle, dịch vụ, PostgreSQL, Ollama trên Kaggle qua cloudflared |
| `07_kien_truc_tang.puml` | `img/so_do/07_kien_truc_tang.png` | 3.3 | Ánh xạ 6 tầng sang mô-đun của dịch vụ và plugin |
| `08_lop_thiet_ke.puml` | `img/so_do/08_lop_thiet_ke.png` | 3.3 | Lớp pha thiết kế (tên lớp, phương thức như trong mã) |
| `09_luoc_do_csdl.puml` | `img/so_do/09_luoc_do_csdl.png` | 3.3 | Lược đồ CSDL của dịch vụ (`sql/001_init.sql`, 11 bảng) |
| `10_trang_thai_socratic.puml` | `img/so_do/10_trang_thai_socratic.png` | 3.3 | Máy trạng thái Socratic (`socratic.py`, tối đa 4 lượt) |
| `11_trang_thai_nhiem_vu.puml` | `img/so_do/11_trang_thai_nhiem_vu.png` | 3.2–3.3 | Vòng đời nhiệm vụ: draft, needs_review, approved, rejected; bài ngân hàng: approved, hidden |

`_style.iuml` giữ kiểu chung (đen trắng, Times New Roman). Sơ đồ dùng engine `smetana` có sẵn trong PlantUML nên không cần Graphviz. Xuất lại ảnh (PlantUML 1.2026.10, Java 11 trở lên):

```powershell
cd docs\chuong3
java -jar plantuml.jar -charset UTF-8 -tpng -Sdpi=150 -o img/so_do 0*.puml 1*.puml
```

## Ảnh giao diện

`img/p3-06/`: 17 ảnh chụp ngày 11/12 với giao diện tiếng Việt và dịch vụ v2: cài đặt, tài liệu API, vòng sinh theo lớp và duyệt bài, trang học sinh (luyện tập, gợi ý, kết quả, Socratic, hồ sơ, người học mới), tổng quan lớp, phân quyền, điện thoại. Chú thích đề xuất và mục tương ứng (3.2–3.4) ở `img/p3-06/README.md`.

## Kiểm thử

`test_cases.md`: 40 test case tự động (dịch vụ REST, các tầng 3–6, bốn ngoại lệ) và 7 kiểm thử thủ công trên Moodle, kèm lệnh chạy. Lần chạy ngày 03/12/2026: 338 passed. Độ trễ p50/p95 từng tầng ở `reports/RESULTS.md`, dòng P3-05 ngày 03/12.

## Khảo sát người dùng

- `khao_sat/phieu_khao_sat.md`: cách tổ chức, kịch bản 15 phút, 10 câu SUS và 5 câu riêng.
- `khao_sat/mau_ket_qua.csv`: dòng tiêu đề để nhập phiếu, mỗi người một dòng, chỉ có mã ẩn danh.
- Tính điểm: `python -m lmsrag.stats.sus <file kết quả>.csv --json <file>.json` (`lmsrag/stats/sus.py`, test ở `lmsrag/tests/test_sus.py`).

Kết quả khảo sát chưa có trong repo: khảo sát cần người thật tham gia (dự kiến 2–5/1). File kết quả có thể giữ ngoài repo; Chương 3 chỉ cần bảng tóm tắt mà lệnh trên in ra.
