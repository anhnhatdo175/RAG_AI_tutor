# Moodle Docker và plugin `local_aitutor` (P3-06)

Plugin `local_aitutor` nối Moodle với dịch vụ gia sư `lmsrag/service` (P3-05) qua REST. Moodle chỉ gọi HTTP tới dịch vụ. Đáp án (`answer_key`) và việc chấm bài nằm hoàn toàn ở dịch vụ. Id người dùng và id khóa học được đổi thành bí danh HMAC trước khi gửi.

```
Giáo viên ─ teacher.php ─┐                       ┌─ /generate, /tasks/{id}/review, /tasks/{id}
Học sinh  ─ practice.php ┼─ classes/client.php ──┼─ /submit, /tutor, /tasks/rank
           ─ profile.php ┘    (\curl, Bearer)    ├─ /profile/{user_id}, /profiles
Cron ─ task\sync_attempts ───────────────────────┴─ /sync
```

Luồng bắt buộc: giáo viên đặt kỹ năng, mức khó (1–3) và số bài → `/generate` → giáo viên **duyệt** bài (dịch vụ chỉ nhận bài làm cho bài đã duyệt) → học sinh mở trang luyện tập và làm bài → `/submit` chấm ở dịch vụ → trang hiện đúng/sai, phản hồi và mastery trước/sau.

Các mục "nên có" đã làm: trang hồ sơ năng lực, giáo viên sửa hoặc loại bài trước khi giao, hiện lý do giao bài và nguồn trích dẫn, tác vụ định kỳ gửi bài làm quiz sang `/sync`.

### Các tầng của pipeline trong Moodle

| Tầng | Trong pipeline | Trong Moodle |
| --- | --- | --- |
| 3. Truy xuất (Adaptive RAG) | Bài sinh ra bám vào các đoạn tài liệu truy xuất được | Giáo viên thấy nguồn, chủ đề và trích đoạn của từng đoạn được trích (để duyệt độ bám nguồn). Học sinh chỉ thấy nguồn và chủ đề, không thấy trích đoạn, vì ví dụ mẫu có kèm lời giải |
| 4. Gợi ý (hybrid: ngữ nghĩa, hồ sơ × ZPD, CF) | `/recommend` xếp hạng bài trong ngân hàng | `/tasks/rank` xếp các bài **đã duyệt** của khóa cho từng học sinh bằng đúng công thức đó. Kết quả hiện ở mục "Gợi ý cho bạn" trên trang luyện tập, ở nút "Bài tiếp theo" (kèm lý do: mastery, độ khó, Δ, vùng ZPD, khả năng làm đúng dự đoán) và trên trang hồ sơ. Khi dịch vụ không trả lời, trang quay về thứ tự giao bài |
| 5. Sinh bài: chế độ luyện tập và Socratic | `mode = practice / socratic`, `SocraticTutor` | Form sinh bài có ô **Chế độ**. Bài Socratic có khung **Gia sư Socratic**: học sinh trả lời từng câu hỏi qua `/tutor`; sai thì nhận gợi ý, đúng thì sang câu tiếp, gia sư không đưa đáp án. Đáp án cuối vẫn nộp qua `/submit` và chỉ đáp án đó cập nhật mastery |
| 6. Phản hồi và mô hình người học | Chấm, EMA mastery, kỹ năng yếu/mạnh | Mastery trước/sau mỗi bài, hồ sơ từng học sinh, và **Tổng quan lớp** cho giáo viên (`/profiles`: mastery mỗi học sinh × mỗi kỹ năng của khóa, kèm trung bình lớp) |

Phần nghiên cứu v2 (LTR, mô phỏng, chấm LLM, thống kê) chạy offline để đánh giá. Đó không phải tính năng lúc chạy, nên không có trong plugin.

## 0. Cách nhanh: `moodle/dev.sh`

Script làm thay các bước ở mục 1–4. Chạy trong Git Bash, từ thư mục gốc repo:

```bash
bash moodle/dev.sh up                                    # bật Docker, dịch vụ, Moodle; lần đầu tự cài và tạo dữ liệu demo
bash moodle/dev.sh llm https://<tên>.trycloudflare.com   # trỏ dịch vụ sang đường hầm Kaggle mới
bash moodle/dev.sh status                                # kiểm tra dịch vụ, LLM, Moodle, token
bash moodle/dev.sh sync                                  # sau khi sửa plugin trong repo
bash moodle/dev.sh stop                                  # dừng, giữ dữ liệu
```

Lần chạy đầu, script tải `moodle-docker` về `D:\moodle-docker` và Moodle 5.3 về `D:\moodle-src`; đổi chỗ bằng biến `MOODLE_DOCKER_DIR`, `MOODLE_SRC`. Nó cũng đặt URL dịch vụ, token lấy từ `.env`, chuỗi băm và kỹ năng gợi ý cho plugin. Chuỗi băm chỉ đặt khi còn trống. Mật khẩu: `admin` / `test`, tài khoản demo `Demo#2026`.

Mã Moodle được chép vào Docker volume `moodle-src-vol`, ghi trong `D:\moodle-docker\local.yml`, chứ không gắn thẳng từ ổ `D:`. Trên Docker Desktop cho Windows, gắn thẳng làm mỗi trang mất 25–30 giây; chạy từ volume chỉ khoảng 0,3 giây. Lần chép đầu mất khoảng 20 phút. Cũng vì thế, sửa plugin xong phải chạy `sync`. Xóa `local.yml` thì quay về cách gắn thẳng.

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
   - **Suggested skills**: mỗi dòng một mã kỹ năng có trong ngân hàng bài của dịch vụ.
3. (Tùy chọn) cài gói tiếng Việt: *Site administration → Language → Language packs → Tiếng Việt*. Plugin có sẵn `lang/vi`.

Plugin gọi dịch vụ bằng `\curl` với `ignoresecurity`, vì `host.docker.internal` là địa chỉ nội bộ và cổng 8800 nằm ngoài danh sách cổng mặc định của Moodle. URL này chỉ admin đặt được.

## 4. Dữ liệu demo

```bash
bin/moodle-docker-compose exec webserver php public/local/aitutor/cli/setup_demo.php --password='Demo#2026'
```

Script tạo khóa **"Toán – Demo"** (`TOAN-DEMO`), giáo viên `gv.demo` và 10 học sinh mô phỏng `hs01`…`hs10` với tên giả. Không có dữ liệu người thật. Chạy lại script không tạo bản trùng.

## 5. Chạy luồng bắt buộc

| Bước | Ai | Ở đâu | Kết quả mong đợi |
| --- | --- | --- | --- |
| 1 | `gv.demo` | Khóa Toán – Demo → *More → AI tutor: tasks* (`/local/aitutor/teacher.php?courseid=<id>`) | Form sinh bài |
| 2 | `gv.demo` | Chọn kỹ năng, mức khó 1–3, số bài → *Generate* | Bài mới ở trạng thái *Draft* hoặc *Needs review* |
| 3 | `gv.demo` | Tự giải bài; nếu đáp án sai hoặc bài *Needs review* thì sửa ✎ trước, rồi bấm ✓ (*Approve*) | Trạng thái *Approved* |
| 4 | `hs01` | *More → AI tutor: practice* | Danh sách bài đã duyệt |
| 5 | `hs01` | *Start* → nhập câu trả lời → *Submit answer* | Đúng/sai, phản hồi, bảng mastery trước/sau |
| 6 | `hs01` hoặc `gv.demo` | *More → AI tutor: profile* | Mastery theo kỹ năng, kỹ năng yếu/mạnh, lịch sử, bài nên làm tiếp |
| 7 | `gv.demo` | Sinh bài với *Chế độ* = Socratic, duyệt | Bài có nhãn *Socratic* và câu hỏi đầu của gia sư |
| 8 | `hs01` | Mở bài Socratic → trả lời trong khung *Gia sư Socratic* | Gợi ý hoặc câu hỏi tiếp; nộp đáp án cuối ở form bên dưới |
| 9 | `hs01` | Trang luyện tập sau vài bài | Mục *Gợi ý cho bạn* đổi thứ tự theo mastery mới |
| 10 | `gv.demo` | *AI tutor: profile* (không chọn học sinh) | Bảng *Tổng quan lớp*: mastery mỗi học sinh × kỹ năng |

Ngân hàng bài của dịch vụ chỉ có ba mức khó (0,3 / 0,6 / 0,9), nên form có ba mức 1 (dễ), 2 (trung bình), 3 (khó), gửi sang dịch vụ đúng ba giá trị đó. Dịch vụ tìm bài gốc trong khoảng ±0,10. Ví dụ kỹ năng có đủ cả ba mức: `Unit-Rate`, `Percent-Of`, `Multiplication-Fractions`, `Mean`. Nếu báo lỗi 404 "No mapped source exercise…", hãy chọn kỹ năng hoặc mức khó khác.

Ở bước 3, giáo viên luôn phải tự kiểm tra đáp án. Khi chạy thử ngày 28/11/2026, `qwen3:8b` sinh đáp án sai ở cả 3 bài được kiểm tra tay (xem `reports/RESULTS.md`, dòng P3-06). Trang sửa bài không hiện đáp án cũ, vì Moodle không bao giờ nhận `answer_key`. Muốn đổi đáp án thì nhập đáp án đúng; để trống thì dịch vụ giữ đáp án cũ.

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
| `version.php`, `settings.php` | Phiên bản; cài đặt URL, token, chuỗi băm, timeout, kỹ năng gợi ý |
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
