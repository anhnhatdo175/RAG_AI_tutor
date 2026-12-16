# Moodle Docker và plugin `local_aitutor` (P3-06)

> **Phương án B · 16/12/2026** — [Hướng dẫn triển khai và nghiệm thu](../docs/plan_b/README.md).
> Dịch vụ v2 mở bài ngân hàng trực tiếp bằng \`/topics/open\`. Moodle mặc định ẩn màn sinh bài.
> Bài ngân hàng có thể xin hỗ trợ qua \`/tutor\`. Tầng 4 dùng ZPD. Phần mô tả \`/rounds\`
> bên dưới dành cho chế độ cũ khi bật tùy chọn sinh bài. [Bản phản biện](../reports/PHAN_BIEN_PHUONG_AN_B.md).


Plugin `local_aitutor` nối Moodle với dịch vụ gia sư `lmsrag/service` (P3-05) qua REST. Moodle chỉ gọi HTTP tới dịch vụ. Đáp án (`answer_key`) và việc chấm bài nằm ở dịch vụ; khi giáo viên sửa bài chưa duyệt, đáp án được tải riêng để điền vào form nhưng không lưu trong Moodle hay gửi cho học sinh. Id người dùng và id khóa học được đổi thành bí danh HMAC trước khi gửi.

```
Giáo viên ─ teacher.php ─┐                       ┌─ /skills, /rounds, /tasks/{id}/review, /tasks/{id}
Học sinh  ─ practice.php ┼─ classes/client.php ──┼─ /submit, /tutor, /tasks/rank
           ─ profile.php ┘    (\curl, Bearer)    ├─ /profile/{user_id}, /profiles
Cron ─ task\sync_attempts ───────────────────────┴─ /sync
```

Luồng bắt buộc (luồng của hệ thống, `lmsrag/service/flow.py`):

1. **Vòng sinh** (mỗi buổi, cả lớp). Giáo viên chỉ chọn chủ đề (một kỹ năng có bài tự chấm trong kho ngữ liệu và có mức mà mô hình sinh được, lấy từ `/skills`), chế độ và số bài mỗi nhóm; giáo viên không chọn mức khó. Plugin gửi danh sách học sinh của khóa tới `/rounds`, và dịch vụ:
   - thêm các bài ngân hàng tự chấm được của kỹ năng (đáp án là một số) vào **kho của lớp** ở lần đầu; bài ngân hàng đã có đáp án nên không cần duyệt, nhưng giáo viên có thể ẩn từng bài khỏi lớp (xem dưới); bài đã ẩn không được tính lại ở các vòng sau;
   - với mỗi học sinh, đếm số bài chưa làm trong kho có `p_hat` nằm trong vùng ZPD [0,5; 0,8]; học sinh có dưới 5 bài là *thiếu bài*;
   - xếp học sinh thiếu bài theo d* (độ khó mà `p_hat` = 0,7) và chia tối đa 3 nhóm;
   - chỉ sinh cho nhóm có d* nằm trong tầm của đường cong độ khó đã đo của mô hình sinh (lệch không quá 0,10); nhóm khác dùng bài ngân hàng. Mô hình chưa đo đường cong (`lmsrag/data/service/generator_curves.json`) thì không sinh bài nào.
2. Giáo viên **duyệt** bài sinh (dịch vụ chỉ nhận bài làm cho bài đã duyệt).
3. **Vòng học** (mỗi lượt). Học sinh mở trang luyện tập. `/tasks/rank` xếp kho của lớp (ngân hàng và bài sinh đã duyệt) theo |p̂ − 0,7|, bỏ những bài học sinh đã làm ở khóa khác. Bài Socratic trả lời bằng chính tài liệu của bài, không truy xuất lại mỗi tin nhắn.
4. `/submit` (hoặc `/sync` mỗi 15 phút) chấm ở dịch vụ, cập nhật mastery (EMA), và với bài sinh thì cập nhật độ khó của bài (Elo phía bài, k0 = 1,0, k_min = 0,3). Trang hiện đúng/sai, phản hồi và mastery trước/sau.

Plugin chỉ có một cách sinh bài là vòng sinh. Từ 11/12/2026 form sinh bài bỏ ô mức khó cố định (1–5, gọi `/generate`), ô Grade và danh sách kỹ năng gợi ý dự phòng trong cài đặt; chủ đề chỉ chọn được trong danh mục `/skills` của service, không gõ tự do. Không tải được danh mục thì trang giáo viên không hiện form và báo chưa sinh bài được. Vòng sinh cần service chạy mô hình v2 (`SERVICE_MODELS=v2`, mặc định). Endpoint `/generate` vẫn còn ở service cho pipeline v1 và kiểm thử, nhưng Moodle không gọi.

Ô *Chủ đề* (từ 12/12/2026) chỉ liệt kê các chủ đề mà vòng sinh phục vụ được cả lớp (`skills::offered`): có bài trong kho ngữ liệu mà service tự chấm (đáp án số), và mô hình sinh được bài ở ít nhất một mức. Với những chủ đề này, nhóm nào có mức AI sinh tới được thì nhận bài mới, nhóm còn lại nhận bài ngân hàng (`flow.plan_requests`, lý do `out_of_reach`), nên không học sinh nào bị bỏ trống và một vòng sinh cho thấy cả hai nguồn bài. Danh mục hiện tại có 60 chủ đề như vậy trong 138 kỹ năng của từ điển; 70 kỹ năng chỉ AI sinh được (không có bài tự chấm), 4 kỹ năng chỉ có bài ngân hàng, 4 kỹ năng không có gì, và các kỹ năng hóa học, đường cong Bézier đều không nằm trong 60 chủ đề. Service chưa đo đường cong của mô hình sinh thì không chủ đề nào sinh được, nên ô liệt kê các chủ đề có bài ngân hàng; service cũ không gửi `catalog` thì ô liệt kê đủ 138 kỹ năng. Bài đã có của chủ đề ngoài danh sách (ví dụ bài Socratic *Giải phương trình nhiều hơn hai bước*) vẫn ở trong kho của lớp. Ô hiện tên tiếng Việt (hoặc tiếng Anh) thay cho mã (`Percent-Of`, `junyi:statistics`, `khan:logarithms_1.5`), xếp theo mảng kiến thức. Tên lấy từ chuỗi ngôn ngữ `skill:<mã>`, mảng lấy từ `classes/skills.php`; kỹ năng mới mà plugin chưa có tên thì hiện mã viết thành chữ, ở mảng *Khác*. Gõ để tìm: có dấu hay không dấu đều được, theo tên hoặc theo mã. Nếu không chủ đề nào khớp tên thì tìm theo tên mảng, ví dụ "hình học" liệt kê các chủ đề hình học. Mỗi chủ đề cho biết vòng sinh làm được gì với nó, lấy từ `catalog` của `/skills`: số bài ngân hàng tự chấm, các mức mà mô hình sinh được (có bài gốc gần mức đó, đếm như `plan_round`), và số bài lớp đang có. Gửi thẳng một chủ đề có trong danh mục nhưng ngoài danh sách thì server từ chối và nói lý do; chủ đề không còn trong danh mục của dịch vụ (trang mở từ trước khi danh mục đổi) thì form báo chọn lại. Số bài mỗi nhóm ngoài 1–10 cũng bị từ chối (trước đây client lặng lẽ đổi thành 1 rồi chạy vòng sinh). Không có JS thì ô là một danh sách chọn, nhóm theo mảng. Thẻ bài, bộ lọc, tổng quan lớp, hồ sơ và lịch sử cũng hiện tên chủ đề, mã nằm trong tooltip; ô tìm bài tìm được theo tên chủ đề.

Bài đã bị ẩn, loại hoặc xóa trong lúc học sinh đang mở thì khi mở lại hay nộp, học sinh được đưa về danh sách kèm thông báo, thay vì trang lỗi CSDL. Giáo viên thao tác trên bài đã bị xóa ở thẻ khác cũng được đưa về danh sách kèm thông báo.

Danh sách bài tập của giáo viên chia 10 bài mỗi trang; bộ lọc trạng thái (tất cả, chờ duyệt, đã duyệt, đã loại) được giữ khi chuyển trang, duyệt/sửa bài và sinh thêm bài. Các bộ lọc này chỉ áp vào bài sinh. Bài ngân hàng của kho lớp (mã bắt đầu bằng `bank-`) không cần duyệt; một dòng phía trên cho biết số bài đó, và chip *Ngân hàng* liệt kê chúng (cùng ô tìm kiếm, lọc kỹ năng, phân trang). Mỗi bài có nút *Ẩn khỏi lớp*, bài đã ẩn có nút *Hiện lại* (`/tasks/{id}/review` với `hide`, `show`; trạng thái `hidden`). Bài bị ẩn không hiện trong trang luyện tập, không được `/tasks/rank` xếp, không nhận bài nộp, và vòng sinh không đếm nó khi tính học sinh nào thiếu bài. Chỉ bản của khóa đó bị ẩn: mỗi khóa có mã bài riêng. Học sinh thấy bài ngân hàng trong trang luyện tập, kèm nhãn *Ngân hàng*.

Bài sinh chưa có học sinh nào trả lời (không có bài làm, không có lượt chat Socratic, ở cả Moodle và service) có nút *Xóa*, kèm hộp xác nhận. Plugin gọi `DELETE /tasks/{id}`: service xóa bài cùng trích dẫn, giao bài và độ khó, rồi ghi vào `decision_log`; sau đó Moodle xóa bản của mình. Bài đã có người trả lời thì không xóa được (service trả 409), vì bài làm và mastery của học sinh dựa vào nó; khi đó hãy *Loại* bài. Bài ngân hàng không xóa, chỉ ẩn.

Danh sách bài học viên cũng chia 10 bài mỗi trang. Tiến độ vẫn tính trên toàn bộ bài đã duyệt của khóa, và số trang được giữ khi mở bài rồi quay lại danh sách.

Cả hai danh sách có ô tìm bài (tìm trong đề và tên kỹ năng) và bộ lọc theo kỹ năng, chế độ (luyện tập/Socratic); danh sách học viên lọc thêm theo trạng thái của chính học viên (chưa làm, đã làm, làm đúng, làm sai). Tìm kiếm, bộ lọc, chip trạng thái, phân trang và duyệt/loại bài đều cập nhật danh sách tại chỗ, không tải lại trang; địa chỉ trang đổi theo nên nút Back và tải lại vẫn ra đúng danh sách. Một lượt gõ tìm chỉ thêm một bước vào lịch sử, nên Back đưa về danh sách trước khi tìm. Nội dung được thay bằng script báo cho bộ lọc văn bản của Moodle (`core_filters/events`), nên MathJax định dạng công thức ngay, không cần tải lại trang.

Nhãn mức trên thẻ bài (1–5) là mức gần nhất trong các tâm ngũ phân vị `[0.1, 0.3, 0.5, 0.7, 0.9]` của độ khó chuẩn hóa trong corpus v2, tính từ độ khó mà hệ thống dùng: với bài sinh là độ khó ước lượng (khởi đầu từ đường cong của mô hình sinh, sau đó cập nhật theo bài làm), không phải mức được yêu cầu. Nhãn vùng ZPD (*Vừa sức*, *Hơi khó*, …) lấy nguyên từ service; plugin không tự tính. Bài sinh thất bại (LLM trả JSON hỏng, tự báo thiếu ngữ cảnh, để lộ đáp án trong gợi ý sau 3 lần thử, hoặc không còn bài gốc) được giữ ở **Cần duyệt** với đề trống thay vì tạo nội dung không có căn cứ; hãy nhập đề và đáp án mới hoặc loại bài.

Các mục "nên có" đã làm: trang hồ sơ năng lực, giáo viên sửa hoặc loại bài trước khi giao, hiện lý do giao bài và nguồn trích dẫn, tác vụ định kỳ gửi bài làm quiz sang `/sync`.

### Giao diện

Các trang của plugin dùng các mẫu của Material Design 3 (Google): thẻ (card), chip, thanh tiến độ, nút phân đoạn để chuyển trang, danh sách có biểu tượng trạng thái, khung chat, trạng thái rỗng. Màu, bo góc và khoảng cách lấy từ token của theme: bộ token `--mds-*` của Moodle 5, hoặc biến Bootstrap ở Moodle 4.5. Nhờ vậy giao diện theo màu và phông của site, và có sẵn chế độ tối. Header, menu và footer vẫn là của Moodle. Mọi quy tắc trong `styles.css` chỉ áp dụng trong trang của plugin (`.path-local-aitutor`). Các khối giao diện dùng chung nằm ở `classes/output/ui.php`.

Về trải nghiệm:

- Trên mỗi trang có nút chuyển nhanh giữa *Luyện tập*, *Tiến bộ của tôi* (giáo viên: *Tổng quan lớp*) và *Bài tập*, không phải tìm trong menu *More*.
- Gợi ý được mở từng cái một.
- Trong khung chat Socratic, Enter để gửi, Shift+Enter để xuống dòng. Tin nhắn của học sinh hiện ngay, kèm hiệu ứng "gia sư đang trả lời".
- Muốn loại bài thì phải xác nhận.
- Công thức viết giữa hai dấu `$` (bài Khan) được MathJax hiển thị. Trong danh sách bài, công thức được đọc thành chữ thường.
- Trạng thái luôn có đủ màu, icon và chữ. Khi người dùng bật chế độ giảm chuyển động, hiệu ứng được tắt.

### Các tầng của pipeline trong Moodle

| Tầng | Trong pipeline | Trong Moodle |
| --- | --- | --- |
| 3. Truy xuất (Adaptive RAG) | Bài sinh ra bám vào các đoạn tài liệu truy xuất được | Giáo viên thấy nguồn, chủ đề và trích đoạn của từng đoạn được trích (để duyệt độ bám nguồn). Học sinh chỉ thấy nguồn và chủ đề, không thấy trích đoạn, vì ví dụ mẫu có kèm lời giải |
| 4. Gợi ý | `/recommend` xếp hạng bài trong ngân hàng; cấu hình v2 mặc định xếp theo độ phù hợp của xác suất đúng dự đoán đã hiệu chỉnh với mục tiêu ZPD 0,7 | `/tasks/rank` xếp **kho của lớp** (bài ngân hàng và bài sinh đã duyệt) bằng bộ xếp hạng đang chạy trong service. Bài ngân hàng dùng tỷ lệ đúng lịch sử của dạng bài; bài sinh dùng độ khó ước lượng hiện tại. Với v2 hiện hành, thứ hạng dựa trên độ phù hợp của `p_hat` với mục tiêu 0,7; các điểm CF, ngữ nghĩa và hồ sơ là `null` và không tham gia. Kết quả hiện ở mục "Gợi ý cho bạn", nút "Bài tiếp theo" và trang hồ sơ (kèm mastery, độ khó, Δ, vùng ZPD, khả năng làm đúng dự đoán). Khi service không trả lời, trang quay về thứ tự giao bài |
| 5. Sinh bài: chế độ luyện tập và Socratic | `mode = practice / socratic`, `SocraticTutor` | Form sinh bài có ô **Chế độ**. Bài Socratic có khung **Gia sư Socratic**: học sinh trả lời từng câu hỏi qua `/tutor`; sai thì nhận gợi ý, đúng thì sang câu tiếp, gia sư không đưa đáp án. Bước làm tắt hay theo cách khác vẫn là bước đúng: với phương trình, dịch vụ thay đáp án vào phương trình học sinh viết để kiểm tra, không dựa vào phán đoán của LLM. Đáp án cuối vẫn nộp qua `/submit` và chỉ đáp án đó cập nhật mastery |
| 6. Phản hồi và mô hình người học | Chấm, EMA mastery, kỹ năng yếu/mạnh; độ khó của bài sinh cập nhật theo câu trả lời (Elo phía bài) | Mastery trước/sau mỗi bài, hồ sơ từng học sinh, và **Tổng quan lớp** cho giáo viên (`/profiles`: mastery mỗi học sinh × mỗi kỹ năng của khóa, kèm trung bình lớp) |

Phần nghiên cứu v2 (LTR, mô phỏng, chấm LLM, thống kê) chạy offline để đánh giá. Đó không phải tính năng lúc chạy, nên không có trong plugin.

## 0. Cách nhanh: `moodle/dev.sh`

Script làm thay các bước ở mục 1–4. Chạy trong Git Bash, từ thư mục gốc repo:

LLM của dịch vụ đặt trong `.env` gốc. Mặc định cho demo là `LLM_BACKEND=openrouter`, `GENERATION_MODEL=qwen/qwen3-32b`: đây là bộ sinh đã đo đường cong độ khó (`lmsrag/data/service/generator_curves.json`), nên vòng sinh dùng được ngay. `dev.sh up` đọc `OPENROUTER_API_KEY` từ `lmsrag/.env` (không lấy biến môi trường cũ của Windows) và truyền vào dịch vụ. Mỗi tiến trình dịch vụ chi tối đa `OPENROUTER_BUDGET_USD` (mặc định 1,0 USD). `dev.sh status` in số credit còn lại. Muốn dùng Ollama trên Kaggle thì đặt `LLM_BACKEND=ollama`, `GENERATION_MODEL=qwen3:8b` rồi dùng `dev.sh llm <url>` như bên dưới.

```bash
bash moodle/dev.sh up                                    # bật Docker, dịch vụ, Moodle; lần đầu tự cài và tạo dữ liệu demo
bash moodle/dev.sh llm https://<tên>.trycloudflare.com   # trỏ dịch vụ sang đường hầm Kaggle mới
bash moodle/dev.sh status                                # kiểm tra dịch vụ, LLM, Moodle, token
bash moodle/dev.sh sync                                  # sau khi sửa plugin trong repo
bash moodle/dev.sh stop                                  # dừng, giữ dữ liệu
```

#### Chạy từ PowerShell trên Windows

```powershell
# Chạy notebook notebooks/kaggle_ollama_tunnel.ipynb trên Kaggle, rồi dán URL ô 3:
.\moodle\dev.ps1 up 'https://<url-tunnel-moi>.trycloudflare.com'

# Nếu Moodle đã chạy, chỉ cập nhật URL LLM:
.\moodle\dev.ps1 llm 'https://<tên>.trycloudflare.com'
.\moodle\dev.ps1 status

# Hết buổi demo: dừng session Kaggle trong Kaggle, rồi dừng Docker:
.\moodle\dev.ps1 stop
```

Sau khi sửa plugin Moodle trong repo, chạy `.\moodle\dev.ps1 sync`. Wrapper tự tìm Git Bash của Git for Windows và chuẩn bị `PATH`, không dùng Bash của WSL. Nếu PowerShell chặn script, chỉ mở quyền trong cửa sổ hiện tại bằng `Set-ExecutionPolicy -Scope Process Bypass`.

Moodle mở tại <http://localhost:8000>. Trong khóa **Toán – Demo**, chọn *More → AI tutor: tasks* để sinh/duyệt bài. Chỉ bài đã duyệt mới xuất hiện với học sinh.

Lần chạy đầu, script tải `moodle-docker` về `D:\moodle-docker` và Moodle 5.3 về `D:\moodle-src`; đổi chỗ bằng biến `MOODLE_DOCKER_DIR`, `MOODLE_SRC`. Nó cũng đặt URL dịch vụ, token lấy từ `.env` và chuỗi băm cho plugin. Chuỗi băm chỉ đặt khi còn trống. Mật khẩu: `admin` / `test`, tài khoản demo `Demo#2026`.

Mã Moodle được chép vào Docker volume `moodle-src-vol`, ghi trong `D:\moodle-docker\local.yml`, chứ không gắn thẳng từ ổ `D:`. Trên Docker Desktop cho Windows, gắn thẳng làm mỗi trang mất 25–30 giây; chạy từ volume chỉ khoảng 0,3 giây. Lần chép đầu mất khoảng 20 phút. Cũng vì thế, sửa plugin xong phải chạy `sync` (hoặc `up`). Cả hai lệnh đều khởi động lại webserver và xóa cache của Moodle, vì opcache không kiểm tra lại tệp: nếu chỉ chép tệp, trang vẫn chạy mã cũ. Xóa `local.yml` thì quay về cách gắn thẳng.

Ô 3 của notebook Kaggle tự thử lại khi trycloudflare trả lỗi 429 và in sẵn lệnh `dev.sh llm <địa chỉ>` để chép.

## 1. Chuẩn bị

- Docker Desktop đang chạy, Git, và **Git Bash** (script `bin/moodle-docker-compose` là bash).
- Ổ chứa dữ liệu Docker còn ít nhất khoảng 10 GB trống. Nếu ổ C: gần đầy, chuyển đĩa ảo của Docker sang ổ khác trước: Docker Desktop → *Settings → Resources → Advanced → Disk image location* → chọn ví dụ `D:\DockerData` → *Apply & restart*.
- Dịch vụ P3-05 chạy trên máy host ở cổng 8800 (xem README gốc, mục Docker):

  ```powershell
  Copy-Item deploy\.env.example .env   # đặt SERVICE_TOKEN
  docker compose -f deploy\docker-compose.yml up --build -d
  Invoke-RestMethod http://localhost:8800/health   # {"status":"ok"}
  ```

### LLM trên Kaggle (khi máy không đủ RAM/VRAM)

Moodle, dịch vụ và `qwen3:8b` cùng chạy trên máy 8 GB RAM thì không đủ bộ nhớ. Khi đó để LLM chạy trên Kaggle:

1. Tải `notebooks/kaggle_ollama_tunnel.ipynb` lên Kaggle. Bật *Accelerator* = GPU T4 x2 và *Internet* = On, rồi *Run all*.
2. Ô 3 in ra `OLLAMA_BASE_URL = https://<tên>.trycloudflare.com`.
3. Trên máy local, khởi động lại dịch vụ với địa chỉ đó:

   ```powershell
   $env:GENERATION_MODEL = "qwen3:8b"
   $env:OLLAMA_BASE_URL = "https://<tên>.trycloudflare.com"
   docker compose -f deploy\docker-compose.yml --env-file .env up -d service
   ```

Đường hầm không có mật khẩu, nên chỉ bật trong lúc demo. Mỗi phiên Kaggle có địa chỉ mới, nên mỗi lần chạy lại notebook phải làm lại bước 3.

## 2. Dựng Moodle bằng `moodlehq/moodle-docker`

Dùng nhánh LTS hiện hành **Moodle 5.3** (`MOODLE_503_STABLE`, ra 10/2026). Nhánh `_STABLE` luôn có bản vá mới nhất, nên hãy `git pull` thường xuyên (Moodle HQ đã cảnh báo lỗ hổng PHP2SHELL công bố ngày 21/10/2026). Không dùng ảnh Bitnami.

Trong Git Bash:

```bash
cd /d
git clone https://github.com/moodlehq/moodle-docker.git
git clone -b MOODLE_503_STABLE --depth 1 https://github.com/moodle/moodle.git /d/moodle-src

export MOODLE_DOCKER_WWWROOT=/d/moodle-src
export MOODLE_DOCKER_DB=pgsql
cd /d/moodle-docker
cp config.docker-template.php $MOODLE_DOCKER_WWWROOT/config.php
```

Chép plugin vào cây Moodle. Từ Moodle 5.1 mã web nằm trong thư mục `public/`, nên plugin đặt ở `public/local/aitutor`. Với Moodle 4.5 thì đặt ở `local/aitutor`.

```bash
cp -r /d/RAG_AI_tutor/moodle/local_aitutor $MOODLE_DOCKER_WWWROOT/public/local/aitutor
```

Khởi động và cài CSDL:

```bash
bin/moodle-docker-compose up -d
bin/moodle-docker-wait-for-db
bin/moodle-docker-compose exec webserver php admin/cli/install_database.php \
  --agree-license --fullname="Moodle Demo" --shortname="demo" \
  --adminpass="test" --adminemail="admin@example.com"
```

Nếu lệnh báo không tìm thấy `admin/cli/install_database.php` (cấu trúc `public/` của 5.1+), chạy lại với `public/admin/cli/install_database.php`. Các lệnh CLI bên dưới cũng đổi tiền tố như vậy.

Moodle chạy tại <http://localhost:8000> (tài khoản `admin` / `test`). Dừng bằng `bin/moodle-docker-compose stop` (giữ dữ liệu); `down` thì xóa container.

## 3. Cài đặt plugin

1. Đăng nhập admin → *Site administration → Notifications* → nâng cấp để cài `local_aitutor`.
2. *Site administration → Plugins → Local plugins → AI tutor*:
   - **Service URL**: `http://host.docker.internal:8800` (container gọi sang dịch vụ trên máy host).
   - **Service token**: trùng `SERVICE_TOKEN` trong `.env` của dịch vụ.
   - **Pseudonym salt**: một chuỗi ngẫu nhiên dài, ví dụ lấy từ `openssl rand -hex 32`. Không đổi sau khi học sinh đã làm bài.
3. (Tùy chọn) cài gói tiếng Việt: *Site administration → Language → Language packs → Tiếng Việt*. Plugin có sẵn `lang/vi`.

Plugin gọi dịch vụ bằng `\curl` với `ignoresecurity`, vì `host.docker.internal` là địa chỉ nội bộ và cổng 8800 nằm ngoài danh sách cổng mặc định của Moodle. URL này chỉ admin đặt được.

## 4. Dữ liệu demo

```bash
bin/moodle-docker-compose exec webserver php public/local/aitutor/cli/setup_demo.php --password='Demo#2026'
```

Script tạo khóa **"Toán – Demo"** (`TOAN-DEMO`), giáo viên `gv.demo` và 10 học sinh mô phỏng `hs01`…`hs10` với tên giả. Không có dữ liệu người thật. Chạy lại script không tạo bản trùng.

Muốn học sinh có lịch sử khác nhau để demo, chạy trên máy host (sau `dev.sh up`, trên khóa chưa có bài làm):

```bash
python moodle/demo_history.py --dry-run   # in kế hoạch, không gửi gì
python moodle/demo_history.py
```

`hs01`–`hs03` giỏi (làm bài khó, gần như đúng hết), `hs04`–`hs06` khá (bài vừa, đúng khoảng 2/3), `hs07`–`hs09` yếu (bài dễ, sai nhiều), `hs10` là học sinh mới, chưa làm bài nào. Mỗi học sinh có lịch sử trả lời 12 bài `Percent-Of`, 12 bài `Unit-Rate` và 10 trong 12 bài ngân hàng `junyi:statistics`. Câu trả lời đi qua Moodle (`cli/replay_answers.php`, cùng đường với trang luyện tập) và được service chấm, nên bài làm, mastery và mọi trang đều là của câu trả lời thật. Script chỉ chọn trả lời đúng hay sai: đáp án đúng đọc từ CSDL của service (chỉ dùng cho demo local). Chạy lại script không gửi thêm gì, vì mỗi bài làm có khóa riêng.

Sau đó, vòng sinh trên `junyi:statistics` chia lớp thành 3 nhóm. Kế hoạch đo trên service ngày 12/12/2026: 4 học sinh yếu và mới dùng ngân hàng (d* ≈ 0,03, ngoài tầm của bộ sinh), 3 học sinh khá được sinh bài mức 2 (1 bài), 3 học sinh giỏi được sinh bài mức 4 (3 bài). Vòng sinh trên `Percent-Of` hoặc `Unit-Rate` chỉ có `hs10` thiếu bài, vì ngân hàng của hai kỹ năng này lớn.

## 5. Chạy luồng bắt buộc

| Bước | Ai | Ở đâu | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | `gv.demo` | Khóa Toán – Demo → *More → AI tutor: tasks* (`/local/aitutor/teacher.php?courseid=<id>`) | Form sinh bài |
| 2 | `gv.demo` | Chọn kỹ năng, chế độ, số bài mỗi nhóm → *Generate* | Thông báo vòng sinh: số học sinh thiếu bài, từng nhóm sinh mấy bài hay dùng ngân hàng; kho lớp có bài ngân hàng; bài sinh (nếu có) ở *Draft* hoặc *Needs review*. Lớp chưa làm bài nào thì thường chưa sinh gì: d* của học sinh mới thấp hơn mức thấp nhất bộ sinh đạt được, nên ngân hàng phục vụ |
| 3 | `gv.demo` | Tự giải bài; nếu đáp án sai hoặc bài *Needs review* thì sửa ✎ trước, rồi bấm ✓ (*Approve*) | Trạng thái *Approved* |
| 4 | `hs01` | *More → AI tutor: practice* | Danh sách bài đã duyệt |
| 5 | `hs01` | *Start* → nhập câu trả lời → *Submit answer* | Đúng/sai, phản hồi, bảng mastery trước/sau |
| 6 | `hs01` hoặc `gv.demo` | *More → AI tutor: profile* | Mastery theo kỹ năng, kỹ năng yếu/mạnh, lịch sử, bài nên làm tiếp |
| 7 | `gv.demo` | Sinh bài với *Chế độ* = Socratic, duyệt | Bài có nhãn *Socratic* và câu hỏi đầu của gia sư |
| 8 | `hs01` | Mở bài Socratic → trả lời trong khung *Gia sư Socratic* | Gợi ý hoặc câu hỏi tiếp; nộp đáp án cuối ở form bên dưới |
| 9 | `hs01` | Trang luyện tập sau vài bài | Mục *Gợi ý cho bạn* đổi thứ tự theo mastery mới |
| 10 | `gv.demo` | *AI tutor: profile* (không chọn học sinh) | Bảng *Tổng quan lớp*: mastery mỗi học sinh × kỹ năng |

Mỗi bài sinh cần một bài gốc của kỹ năng trong khoảng ±0,10 quanh mức yêu cầu; vòng sinh chỉ yêu cầu những mức có bài gốc. Kỹ năng có nhiều bài ngân hàng tự chấm được: `Percent-Of`, `Multiplication-Fractions`, `Unit-Rate`, `Mean`, `Percent-Discount`. Một vòng sinh có thể sinh tới 3 nhóm × số bài mỗi nhóm, nên hãy đặt *timeout* của plugin (mặc định 300 giây) đủ lâu, ví dụ 900 giây; nếu Moodle hết giờ chờ, bài vẫn nằm ở dịch vụ nhưng chưa về Moodle.

Ở bước 3, giáo viên luôn phải tự kiểm tra đáp án. Khi chạy thử ngày 28/11/2026, `qwen3:8b` sinh đáp án sai ở cả 3 bài được kiểm tra tay (xem `reports/RESULTS.md`, dòng P3-06). Trang sửa bài điền sẵn đáp án từ endpoint chỉ dành cho thao tác duyệt; đáp án không lưu ở Moodle và không có trong API/giao diện học viên. Giáo viên có thể sửa đáp án; để trống thì dịch vụ giữ đáp án cũ.

Trên Docker Desktop cho Windows, mã Moodle được gắn từ ổ Windows vào container nên mỗi trang mất 20–60 giây, nhất là lần mở đầu tiên sau khi khởi động. Đó là do Docker, không phải lỗi plugin. Sinh bài trên Kaggle T4 mất khoảng 2–3 phút mỗi bài, nên đừng bấm *Generate* hai lần.

Nếu dịch vụ tắt khi học sinh nộp bài, bài làm vẫn được lưu ở trạng thái *Waiting to be sent*, và tác vụ định kỳ sẽ gửi lại sau.

## 6. Bài làm từ quiz và tác vụ `/sync`

Tác vụ `\local_aitutor\task\sync_attempts` chạy 15 phút một lần:

1. Đọc các lượt quiz đã nộp (`$DB`, bảng `question_attempts` và `quiz_attempts`) của những câu hỏi có **ID number** dạng `aitutor:<task_id>` trong ngân hàng câu hỏi. Câu hỏi đó phải ứng với một bài đã duyệt của plugin.
2. Gửi mọi lượt đang chờ (từ quiz hoặc từ trang luyện tập lúc dịch vụ tắt) sang `/sync`, mỗi lô 100 lượt. Lượt bị dịch vụ từ chối được đánh dấu *Rejected* kèm lý do, và không chặn các lượt khác.

Chạy tay để kiểm tra:

```bash
bin/moodle-docker-compose exec webserver php admin/cli/scheduled_task.php --execute='\local_aitutor\task\sync_attempts'
```

## 7. Cấu trúc plugin

| File | Vai trò |
| --- | --- |
| `version.php`, `settings.php` | Phiên bản; cài đặt URL, token, chuỗi băm, timeout |
| `db/access.php` | `local/aitutor:manage` (giáo viên), `local/aitutor:practice` (học sinh) |
| `db/install.xml`, `db/upgrade.php` | Bảng `local_aitutor_task` (bài của khóa, không có đáp án; chế độ, câu hỏi Socratic đầu, nguồn trích dẫn), `local_aitutor_attempt` (bài làm, khóa idempotency duy nhất), `local_aitutor_turn` (hội thoại Socratic) |
| `db/tasks.php`, `classes/task/sync_attempts.php` | Tác vụ định kỳ gửi `/sync` |
| `classes/client.php` | Gọi REST tới dịch vụ, tạo bí danh HMAC |
| `classes/store.php` | Lưu bài, lượt làm, hiển thị trạng thái và mastery |
| `classes/form/*` | Form sinh bài, sửa bài, trả lời, nhắn gia sư Socratic |
| `classes/privacy/provider.php` | Khai báo và xuất/xóa dữ liệu cá nhân (GDPR) |
| `teacher.php`, `practice.php`, `profile.php` | Ba trang chính |
| `lib.php` | Thêm liên kết vào menu khóa học |
| `cli/setup_demo.php` | Tạo dữ liệu demo |
| `lang/en`, `lang/vi` | Chuỗi tiếng Anh và tiếng Việt |

Nộp trùng: mỗi lần mở form trả lời sẽ sinh một khóa ngẫu nhiên. Gửi lại cùng một form (bấm hai lần, tải lại trang) vẫn dùng chung khóa idempotency, nên dịch vụ trả kết quả đã lưu và không cập nhật mastery lần hai.

LTI 1.3 không làm: plugin cục bộ gọi REST là đủ cho phạm vi đồ án. LTI để làm hướng mở rộng (Chương 3).
