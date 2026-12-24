# Triển khai Xiaozhi trên Termux/Android

Tài liệu này là hướng dẫn chính để chạy backend Xiaozhi trên **Termux/Android**.
Không dùng systemd, UFW, fail2ban, Nginx hay Docker làm mặc định: Termux thường
**không có root**, không có các dịch vụ đó và không nên mở cổng trực tiếp ra Internet.

- LLM/RAG: mọi request đi qua **FreeLLMAPI** (`LLM_PRIMARY=freellmapi`), gồm cả
  `/v1/chat/completions` và `/v1/embeddings`.
- Vector store: **SQLite** (`demo-rag-chroma/light_rag.sqlite3`), không cần
  `torch`, `sentence-transformers`, `chromadb`, `numpy` hay model offline.
- Backend production: **Waitress** (`wsgi.py`) bind `127.0.0.1:5000`.
- Truy cập từ ngoài: **tunnel HTTPS có kiểm soát truy cập** (Cloudflare Tunnel +
  Access hoặc tương đương). Không mở `3001`, `5000`, `5002` ra Internet.
- Audio: `/api/audio/list` cần Bearer token; `/api/audio/play/<file>?exp=&sig=`
  dùng URL ký HMAC ngắn hạn. Không chạy/tunnel `audio_server.py` (cổng 5002).

> Kiến trúc này chưa được chạy thử trên thiết bị Android thật trong quá trình
> phát triển (môi trường phát triển là Windows). Hãy làm theo mục 10 để kiểm tra
> trước khi mở cho người dùng ngoài.

## 1. Kiến trúc và mô hình bảo mật

```text
Điện thoại Android / Termux                         Internet
┌──────────────────────────────────────────────┐
│ cloudflared (kết nối ra ngoài, HTTPS)        │
│        │                                     │
│        ▼                                     │
│ waitress 127.0.0.1:5000  ──► FreeLLMAPI      │
│   API + auth + RAG SQLite     127.0.0.1:3001 │──► model/embeddings
│   audio URL ký HMAC           (tuỳ chọn)     │
│                                              │
│ static frontend 127.0.0.1:3000 (tuỳ chọn)   │
└──────────────────────────────────────────────┘
```

Nguyên tắc:

1. Mọi tiến trình nội bộ bind `127.0.0.1`; không port-forward điện thoại.
2. Chỉ tunnel mới nhận kết nối từ Internet, và phải có kiểm soát truy cập
   (Cloudflare Access / danh sách người dùng /Service Token) hoặc ít nhất là
   ứng dụng có đăng nhập mạnh, tắt đăng ký công khai, rate limit.
3. Tên miền mới xuất hiện trong **Certificate Transparency logs** gần như ngay
   lập tức, bot quét `.env`, `/wp-admin`, `/api/...` trong vài giây. Không dựa
   vào URL bí mật hay che giấu tên miền.
4. `.env`, `.git`, database, tài liệu riêng tư không bao giờ nằm trong thư mục
   web tĩnh hay bị commit. Backend không phục vụ file tĩnh của frontend.
5. `APP_ENV=production` bắt backend fail-fast nếu cấu hình chưa an toàn: mật
   khẩu admin yếu, `JWT_SECRET_KEY` mẫu/ngắn, CORS `*`, bật debug, bật demo
   billing, bật đăng ký công khai, `API_HOST` không phải loopback, hoặc
   `PUBLIC_API_BASE_URL` không phải HTTPS.

## 2. Cài Termux và mã nguồn

Cài **Termux từ F-Droid** (bản Play Store lỗi thời). Mở Termux rồi chạy:

```bash
pkg update && pkg upgrade -y
pkg install -y python openssl git
```

Nếu dùng `freellmapi` local (mục 4B), cài thêm Node.js LTS:

```bash
pkg install -y nodejs-lts
```

Lấy mã nguồn (hoặc copy từ máy tính, **không mang `.venv/` hay `node_modules/` từ Windows**):

```bash
cd ~
git clone https://github.com/phongnv150696/xiaozhi.git
cd ~/xiaozhi
```

Cài dependencies Python nhẹ và sinh `.env` production:

```bash
bash deploy/termux/install.sh
# Nếu chạy luôn FreeLLMAPI trên điện thoại:
# bash deploy/termux/install.sh --local-gateway
```

Script sẽ tạo `.venv`, cài `requirements-termux.txt` (gồm `waitress`), tạo
`run/`, `logs/`, `backups/` với quyền hạn chế và gọi `generate_env.py` nếu chưa
có `.env`. Nếu `pip install PyYAML` lỗi trên máy mới, cài thêm
`pkg install -y clang make libffi` rồi chạy lại, hoặc thử
`.venv/bin/python -m pip install --no-build-isolation PyYAML`.

## 3. Cấu hình `.env` an toàn

`install.sh` đã sinh `.env` với `APP_ENV=production`, `API_HOST=127.0.0.1`,
`ENABLE_DEMO_BILLING=false`, `PUBLIC_REGISTRATION_ENABLED=false`, JWT secret
ngẫu nhiên và mật khẩu admin mạnh (in ra một lần). Có thể sinh lại thủ công:

```bash
.venv/bin/python deploy/termux/generate_env.py \
  --frontend-origin "https://xiaozhi.example.com" \
  --public-api-base-url "https://xiaozhi.example.com"
# hoặc --local-gateway nếu FreeLLMAPI chạy cùng máy
chmod 600 .env
```

Mở `.env` và sửa tối thiểu:

- `FREELLMAPI_KEY`: unified key của FreeLLMAPI (không dùng khóa mẫu).
- `FREELLMAPI_URL`: `http://127.0.0.1:3001/v1` nếu gateway chạy local; nếu ở
  máy khác thì dùng HTTPS hoặc mạng riêng (Tailscale/WireGuard), không để
  gateway trần trên Internet.
- `CORS_ALLOWED_ORIGINS`: đúng origin frontend HTTPS, phân tách bằng dấu phẩy.
  Không dùng `*`.
- `PUBLIC_API_BASE_URL`: URL HTTPS công khai của backend (dùng để tạo URL audio
  tuyệt đối đã ký). Có thể để trống nếu muốn tự suy ra từ `Host` +
  `X-Forwarded-Proto` của tunnel, nhưng nên đặt cố định khi đã có tên miền.
- `FREELMAPI_LOCAL_ENABLED=true` nếu manager script cần tự bật FreeLLMAPI local.
  Chỉ bật khi `freellmapi/server/dist/index.js` tồn tại.

`generate_env.py` **không chấp nhận** secret mẫu; file được ghi quyền 600.
Không đưa `.env`, `.secrets/`, database hay tài liệu cá nhân lên GitHub.

Kiểm tra cấu hình trước khi chạy:

```bash
.venv/bin/python deploy/termux/check_env.py
```

Các biến bảo mật liên quan:

| Biến | Ý nghĩa |
|---|---|
| `APP_ENV=production` | Bật fail-fast cấu hình production |
| `API_HOST=127.0.0.1` | Bắt buộc loopback ở production |
| `PUBLIC_REGISTRATION_ENABLED=false` | Chặn đăng ký công khai; admin tạo tài khoản nội bộ |
| `ENABLE_DEMO_BILLING=false` | Khoá nạp tiền giả lập và mock-IPN |
| `TRUSTED_PROXY_IPS=127.0.0.1,::1` | Chỉ tin `CF-Connecting-IP`/`X-Forwarded-For` từ proxy nội bộ |
| `PUBLIC_API_BASE_URL=https://...` | Base URL HTTPS cho URL audio đã ký |
| `AUDIO_URL_TTL_SECONDS=3600` | Thời hạn URL audio đã ký |
| `JWT_SECRET_KEY` | Chuỗi ngẫu nhiên >= 32 ký tự, không dùng giá trị mẫu |
| `ADMIN_INITIAL_PASSWORD` | Mật khẩu khởi tạo admin >= 12 ký tự, có chữ và số |

Quên mật khẩu hoặc cần đổi admin:

```bash
.venv/bin/python deploy/reset_admin_password.py --generate
# hoặc nhập ẩn:
.venv/bin/python deploy/reset_admin_password.py
# rồi khởi động lại: bash deploy/termux/xiaozhi.sh restart
```

Script reset cập nhật trực tiếp `xiaozhi_auth.sqlite3`, thu hồi toàn bộ refresh
token cũ và không ghi mật khẩu ra đĩa. Không truyền mật khẩu qua tham số dòng lệnh.

## 4. Đặt FreeLLMAPI

### Cách A — FreeLLMAPI ở máy khác (điện thoại nhẹ, ổn định hơn)

Chạy FreeLLMAPI trên PC/VPS theo hướng dẫn riêng của nó, rồi đặt
`FREELLMAPI_URL` trong `.env` trên Termux thành URL HTTPS (hoặc IP mạng riêng
Tailscale/WireGuard). Yêu cầu:

- Gateway `/v1` phải yêu cầu unified key trong header `Authorization: Bearer ...`.
- Không mở dashboard/gateway trần ra Internet. Nếu dùng Cloudflare Tunnel cho
  gateway, thêm Access/WAF; nhớ FreeLLMAPI tự gọi provider và tự failover.
- Nếu gateway chạy trên PC/VPS khác, hãy bind nó vào loopback hoặc mạng riêng
  (Tailscale/WireGuard) và dùng chính sách firewall/Access của máy đó; không
  publish cổng 3001 trực tiếp ra Internet. Đây chỉ là lưu ý cho máy chạy
  gateway, không phải cách vận hành backend Termux.

### Cách B — FreeLLMAPI chạy cùng Termux

Copy thư mục `freellmapi/` sang điện thoại (thư mục này bị `.gitignore` của repo
chính vì chứa DB/khóa riêng). Cần mang:

- Mã nguồn `freellmapi/` (hoặc clone repo gốc).
- `freellmapi/.env` chứa `ENCRYPTION_KEY` (phải khớp DB) và `PORT=3001`.
- `freellmapi/server/data/freeapi.db` snapshot tạo bằng SQLite backup API,
  không copy DB đang chạy cùng `-wal`/`-shm` rời rạc.
- `freellmapi/server/dist/` nếu có; không copy `node_modules/` từ Windows.

Cài và build lại trên điện thoại:

```bash
cd ~/xiaozhi/freellmapi
npm ci
npm run build:server     # nếu chưa có server/dist
cd ~/xiaozhi
```

Đặt `FREELMAPI_LOCAL_ENABLED=true` trong `.env` (và `FREELLMAPI_URL=http://127.0.0.1:3001/v1`).
Manager script sẽ chạy `node server/dist/index.js` với `HOST=127.0.0.1`,
`PORT=3001`, `NODE_ENV=production`, log vào `logs/gateway.log`. Không bind
`::`/`0.0.0.0` và không tunnel cổng 3001.

> Cảnh báo: `FREELMAPI_LOCAL_ENABLED=true` yêu cầu đã có `freellmapi/server/dist/index.js`.
> Nếu chưa, `xiaozhi.sh start` sẽ báo lỗi thay vì chạy backend thiếu gateway.

## 5. Dữ liệu tài liệu và database

Repo không chứa dữ liệu riêng tư. Copy thủ công vào thư mục gốc dự án:

- `data/datahoc/` (các file `.md`, file audio mẫu nếu có) — nguồn tài liệu RAG.
- `xiaozhi_auth.sqlite3` — nếu muốn giữ tài khoản cũ; nên tạo snapshot bằng
  `deploy/backup_state.py` hoặc SQLite backup API thay vì copy file đang mở.
- Một số file trạng thái JSON ở thư mục gốc nếu cần giữ: `billing_state.json`,
  `document_owners.json`, `registered_devices.json`,
  `lookup_search_history.json`, `lookup_vector_sync_state.json`,
  `admin_console_data.json`; bộ nhớ hội thoại nằm ở
  `data/tmp/conversation_memory.json`, cấu hình thiết bị ở
  `data/tmp/device_configs.json`.
- `data/audio_templates/` nếu muốn trang Âm thanh có dữ liệu.
- **Không cần** copy `demo-rag-chroma/` cũ từ Windows: backend sẽ tạo
  `demo-rag-chroma/light_rag.sqlite3` và index lại bằng embeddings online của
  FreeLLMAPI. Đổi embedding family bắt buộc rebuild chỉ mục.

Trên điện thoại có thể dùng `termux-setup-storage` để truy cập bộ nhớ dùng chung,
hoặc `adb push` từ máy tính. Giới hạn quyền thư mục dữ liệu nếu chứa tài liệu nội bộ:

```bash
chmod 700 data data/datahoc 2>/dev/null || true
chmod 600 xiaozhi_auth.sqlite3 demo-rag-chroma/light_rag.sqlite3 2>/dev/null || true
```

## 6. Khởi động, rebuild RAG và kiểm tra

```bash
cd ~/xiaozhi
.venv/bin/python deploy/termux/check_env.py
bash deploy/termux/xiaozhi.sh start
bash deploy/termux/xiaozhi.sh status
bash deploy/termux/xiaozhi.sh logs backend 80
```

`start` làm các việc sau:

- Kiểm tra `.env` bằng `check_env.py`; dừng nếu chưa an toàn.
- Bật FreeLLMAPI local trước nếu `FREELMAPI_LOCAL_ENABLED=true` và chờ cổng
  `127.0.0.1:3001` mở.
- Giữ `termux-wake-lock` (nếu có) để Android không ngủ tiến trình.
- Chạy `.venv/bin/python wsgi.py` (Waitress, không dùng Flask dev server) và
  chờ `GET http://127.0.0.1:5000/api/health` trả 200.
- Ghi PID vào `run/`, log vào `logs/backend.log`; tự xoay log khi vượt 5 MB.

Lần đầu sau khi deploy, đăng nhập bằng giao diện hoặc API rồi rebuild chỉ mục
RAG (cần token admin):

```bash
# Đăng nhập lấy token
curl -s http://127.0.0.1:5000/api/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@xiaozhi.local","password":"<MAT_KHAU_ADMIN>"}'

# Rebuild chỉ mục (thay <TOKEN>)
curl -X POST http://127.0.0.1:5000/api/vector/rebuild \
  -H "Authorization: Bearer <TOKEN>"

# Trạng thái RAG
curl -s http://127.0.0.1:5000/api/vector/status \
  -H "Authorization: Bearer <TOKEN>"
```

Kết quả mong đợi: `backend` là `freellmapi_sqlite`, `rag_available: true`,
`embedding_family` khớp `FREELLMAPI_EMBEDDING_MODEL`, `total_chunks > 0`.

- Giữ **một embedding family cố định** cho một vector store. Nếu đổi
  `FREELLMAPI_EMBEDDING_MODEL`, backend phát hiện lệch family, bỏ qua vector
  search và yêu cầu rebuild; chạy lại `POST /api/vector/rebuild`.
- Embedding gọi theo batch (`FREELLMAPI_EMBEDDING_BATCH_SIZE`, mặc định 32).
  Lỗi 429/5xx được retry tối đa 5 lần. Nếu vẫn lỗi, rebuild trả HTTP 500 và
  **chỉ mục cũ vẫn nguyên vẹn** (dựng `.rebuilding` rồi mới thay thế).
- Bộ tài liệu lớn có thể mất vài phút cho lần index đầu. Rebuild dựng DB tạm
  không chặn truy vấn đang chạy (chỉ khoá lúc thay file); vector đã parse được
  cache trong RAM dạng `float32` và chỉ cache embedding của câu hỏi (LRU nhỏ)
  để tiết kiệm RAM trên điện thoại. Có thể giảm batch size nếu bị 429.
- Chỉ chạy **một tiến trình API** (Waitress nhiều thread) vì SQLite không phù
  hợp ghi đồng thời từ nhiều process; không chạy Flask dev server trong production.

### Chuyển nguyên cấu hình hiện tại từ Windows

Có thể copy `.env` riêng sang điện thoại, chỉ không đưa lên Git. Để gom đúng
backend + FreeLLMAPI local + snapshot DB/tài liệu mà không lẫn dependencies
Windows, chạy `python deploy/termux/build_bundle.py` trên máy phát triển.
ZIP riêng được tạo trong `backups/`, **có chứa secrets**; hướng dẫn chuyển và
cài đặt nằm ở [deploy/termux/COPY_TO_PHONE.md](deploy/termux/COPY_TO_PHONE.md).
Không public ZIP và không giải nén đè lên hệ thống đang chạy.

## 7. Tự chạy khi khởi động lại máy (Termux:Boot)

1. Cài **Termux:Boot** từ F-Droid, mở app một lần.
2. Tắt tối ưu pin (battery optimization) cho Termux và Termux:Boot.
3. Tạo script boot:

```bash
bash deploy/termux/install_boot.sh
```

Script ghi `~/.termux/boot/xiaozhi.sh` (không cần root), bật
`termux-wake-lock` rồi chạy `xiaozhi.sh watch 60`: khởi động dịch vụ và duy trì
watchdog (mỗi 60 giây gọi `ensure` + xoay log, tự bật lại backend/gateway nếu bị
Android kill). Kiểm tra sau khi reboot:

```bash
bash deploy/termux/xiaozhi.sh status
bash deploy/termux/xiaozhi.sh logs watch 50
```

`xiaozhi.sh stop` dừng cả watchdog lẫn backend/gateway (dịch vụ sẽ đứng yên đến
khi bạn chạy `start`/`ensure`/`watch` trở lại hoặc reboot). `xiaozhi.sh restart`
giữ nguyên watchdog nếu nó đang chạy. Có thể chạy watchdog thủ công:

```bash
bash deploy/termux/xiaozhi.sh watch 60
```

Tùy chọn cron (cần `pkg install -y cronie`; đảm bảo `crond` đang chạy, ví dụ
thêm `crond` vào script boot hoặc khởi động sau khi mở Termux) nếu không dùng
Termux:Boot/watchdog:

```cron
*/5 * * * * cd ~/xiaozhi && bash deploy/termux/xiaozhi.sh ensure >> logs/ensure.log 2>&1
15 3 * * * cd ~/xiaozhi && bash deploy/termux/xiaozhi.sh backup --keep 7 >> logs/backup.log 2>&1
30 3 * * 0 cd ~/xiaozhi && bash deploy/termux/xiaozhi.sh rotate >> logs/rotate.log 2>&1
```

Android có thể vẫn kill tiến trình nếu cấu hình tiết kiệm pin quá mạnh; wake lock
và tắt tối ưu pin giúp giảm rủi ro nhưng không tuyệt đối như VPS.

## 8. Tunnel HTTPS có kiểm soát truy cập

Không mở cổng trên router/điện thoại. Dùng Cloudflare Tunnel (kết nối outbound):

```bash
# Nếu repo Termux có gói:
pkg install -y cloudflared
# Nếu không, tải binary cloudflared arm64 từ Cloudflare rồi chmod +x và đặt trong PATH.
cloudflared --version
```

### 8A. Khuyến nghị: một hostname, frontend + API cùng domain

Cách này tránh phức tạp CORS/cookie của Cloudflare Access: người dùng đăng nhập
Access một lần cho cả web và API.

1. Build frontend tĩnh với cùng origin HTTPS:

```bash
cd ~/xiaozhi/xiaozhi-nextjs
npm ci
NEXT_PUBLIC_API_URL=https://xiaozhi.example.com npm run build
cd ~/xiaozhi
```

2. Phục vụ static frontend trên loopback (ví dụ bằng Python, chỉ bind local):

```bash
nohup python -m http.server 3000 --bind 127.0.0.1 --directory ~/xiaozhi/xiaozhi-nextjs/out \
  >> ~/xiaozhi/logs/frontend.log 2>&1 &
```

3. Tạo named tunnel và cấu hình `~/.cloudflared/config.yml`:

```yaml
tunnel: <TUNNEL_UUID>
credentials-file: /data/data/com.termux/files/home/.cloudflared/<TUNNEL_UUID>.json
ingress:
  # ESP32 voice protocol. Cloudflare forwards WebSocket upgrades automatically.
  - hostname: xiaozhi.example.com
    path: ^/xiaozhi/v1/.*
    service: http://127.0.0.1:8001
  - hostname: xiaozhi.example.com
    path: ^/api/.*
    service: http://127.0.0.1:5000
  - hostname: xiaozhi.example.com
    service: http://127.0.0.1:3000
  - service: http_status:404
```

The Termux service manager starts the voice WebSocket on `127.0.0.1:8001`
alongside the API and optional FreeLLMAPI gateway. The default ASR is the
existing local `sherpa_provider` from `data/.config.yaml`; install the
`sherpa-onnx` package and place `models/sherpa-onnx-zipformer-vi-2025-04-20`
in the project before running `bash deploy/termux/xiaozhi.sh start`. On a new
Termux install, fetch the model once with:

```bash
.venv/bin/python deploy/termux/download_sherpa_model.py
```

The model is ignored by Git. `VOICE_STT_URL` remains an optional
OpenAI-compatible fallback when the local model is unavailable. Trên Termux,
PyPI hiện phát hành wheel Android của `sherpa-onnx`
(`android_24_arm64_v8a`, `android_24_armeabi_v7a`) cho Python 3.14 — đúng bản
`python` hiện tại của Termux. Nếu `pip install sherpa-onnx` không tìm thấy bản
phù hợp, chạy `pkg upgrade && pkg install -y python`, xoá `.venv` cũ
(`rm -rf .venv`) rồi chạy lại `bash deploy/termux/install.sh`. `voice_server.py`
tự tìm `libopus.so` trong `$PREFIX/lib` (gói `libopus`) nếu `opuslib` không tự
tìm thấy thư viện trên Android.

Để hạn chế người lạ gọi endpoint công khai, đặt `VOICE_WS_TOKEN` trong `.env`
trùng với `CONFIG_LOCAL_SERVER_TOKEN` của firmware (firmware gửi header
`Authorization: Bearer <token>`). Để trống thì voice server chấp nhận mọi kết
nối như cấu hình cũ. Không đặt token TTS/LLM trong firmware.

Các lệnh Cloudflare (làm một lần):

```bash
cloudflared tunnel login
cloudflared tunnel create xiaozhi
cloudflared tunnel route dns xiaozhi xiaozhi.example.com
cloudflared tunnel run xiaozhi
```

Chạy nền (và thêm vào boot script nếu muốn tự bật):

```bash
nohup cloudflared tunnel run xiaozhi >> ~/xiaozhi/logs/cloudflared.log 2>&1 &
```

4. Trong Cloudflare Zero Trust → **Access → Applications**, tạo ứng dụng
   Self-hosted cho `xiaozhi.example.com`, policy chỉ cho phép email/domain quản
   trị hoặc Service Token. Không đặt policy `Bypass` cho toàn bộ domain.

Cập nhật `.env` backend:

```dotenv
APP_ENV=production
API_HOST=127.0.0.1
CORS_ALLOWED_ORIGINS=https://xiaozhi.example.com
PUBLIC_API_BASE_URL=https://xiaozhi.example.com
TRUSTED_PROXY_IPS=127.0.0.1,::1
```

Rồi chạy `.venv/bin/python deploy/termux/check_env.py` và
`bash deploy/termux/xiaozhi.sh restart`.

### 8B. Frontend trên Vercel, backend domain riêng

```dotenv
# Trên Vercel
NEXT_PUBLIC_API_URL=https://api.xiaozhi.example.com
```

```dotenv
# Trên Termux
CORS_ALLOWED_ORIGINS=https://YOUR_PROJECT.vercel.app
PUBLIC_API_BASE_URL=https://api.xiaozhi.example.com
```

Tunnel `https://api.xiaozhi.example.com` → `http://127.0.0.1:5000`; thêm rule
`path: ^/xiaozhi/v1/.*` → `http://127.0.0.1:8001` **trước** rule `/api/.*`
trên cùng hostname API để firmware ESP32 kết nối được WebSocket. Bảo vệ
hostname API bằng Cloudflare Access/WAF/rate limiting; lưu ý Access có thể yêu
cầu trình duyệt hoàn tất đăng nhập/cookie cho hostname API trước khi gọi XHR —
hãy kiểm thử luồng đăng nhập + gọi API thật trên trình duyệt. Nếu Access chặn
XHR của frontend Vercel, chuyển sang phương án 8A hoặc dùng Service Token/WAF
rule phù hợp; không tắt bảo vệ chỉ để hết lỗi CORS.

### 8D. Cấu hình production hiện tại của Xiaozhi

- Frontend Vercel: `https://xiaozhi-phongnguyenvan150696-2798s-projects.vercel.app`
- API công khai: `https://api-xiaozhi.phongxiaozhi.online`
- Firmware ESP32: `wss://api-xiaozhi.phongxiaozhi.online/xiaozhi/v1/`

`~/.cloudflared/config.yml` trên điện thoại:

```yaml
tunnel: <TUNNEL_UUID>
credentials-file: /data/data/com.termux/files/home/.cloudflared/<TUNNEL_UUID>.json
ingress:
  - hostname: api-xiaozhi.phongxiaozhi.online
    path: ^/xiaozhi/v1/.*
    service: http://127.0.0.1:8001
  - hostname: api-xiaozhi.phongxiaozhi.online
    path: ^/api/.*
    service: http://127.0.0.1:5000
  - service: http_status:404
```

Thêm DNS route một lần (nếu chưa có): `cloudflared tunnel route dns xiaozhi
api-xiaozhi.phongxiaozhi.online`. Đặt trong `.env`: `CORS_ALLOWED_ORIGINS` bằng
đúng origin Vercel ở trên, `PUBLIC_API_BASE_URL=https://api-xiaozhi.phongxiaozhi.online`,
`CLOUDFLARED_ENABLED=true`. Sau đó chạy `bash deploy/termux/xiaozhi.sh restart`
và kiểm tra `status`. `GET /api/health` phải trả 200; WebSocket `/xiaozhi/v1/`
phải bắt tay được (duyệt HTTP thường có thể trả 404/426, không được là
`trycloudflare.com`). Cloudflare Access cho hostname API không được chặn
WebSocket của ESP32; nếu bật Access cho trình duyệt, dùng policy riêng cho path
`/api/` hoặc Service Token phù hợp.

### 8C. Tunnel nhanh `trycloudflare.com` (chỉ thử nghiệm ngắn)

`cloudflared tunnel --url http://127.0.0.1:5000` tạo URL công khai ngẫu nhiên,
không gắn Access policy và đổi mỗi lần chạy. Chỉ dùng để thử vài phút; không
dùng làm production. Dù vậy backend vẫn phải giữ `APP_ENV=production`, mật khẩu
mạnh, tắt đăng ký công khai, tắt demo billing.

### Kiểm tra tunnel và audio

- `https://<domain>/api/health` trả `{"status":"healthy",...}` (không lộ
  secret/danh sách thiết bị).
- `GET /api/audio/list` thiếu Bearer token phải trả **401**; có token trả danh
  sách kèm URL `.../api/audio/play/<file>?exp=...&sig=...`.
- Mở URL audio đã ký: phát được; sửa `sig`/`file` hoặc để hết hạn phải bị
  **403** (file không tồn tại: 404).
- `audio_server.py` (cổng 5002) **không** được chạy trong production và không
  được thêm vào ingress tunnel.

## 9. SSH, quyền riêng tư và các lưu ý bảo mật khác

- Termux không có UFW/fail2ban/systemd mặc định; đừng cài script Ubuntu
  `deploy/harden_ubuntu.sh` hay `deploy/nginx.conf` trên điện thoại (đã đánh dấu
  legacy). Bảo mật dựa vào: không mở cổng trực tiếp, bind loopback, Cloudflare
  Access/WAF, xác thực ứng dụng + rate limit, quyền file 600/700.
- Nếu bật SSH Termux (`pkg install openssh`, cổng 8022): chỉ dùng qua mạng riêng
  (Tailscale/WireGuard) hoặc ADB, không port-forward ra Internet. Dùng key-only:
  đặt `PasswordAuthentication no`, `KbdInteractiveAuthentication no`,
  `PubkeyAuthentication yes`, `PermitRootLogin no` trong `$PREFIX/etc/ssh/sshd_config`,
  chỉ để public key trong `~/.ssh/authorized_keys` (chmod 600). Không dùng mật
  khẩu SSH, không đặt `PermitRootLogin yes`.
- Không đưa `.env`, `.secrets/`, `xiaozhi_auth.sqlite3`, `light_rag.sqlite3`,
  `freellmapi/.env`, `freeapi.db`, `data/` hay backup chứa secret lên GitHub.
  `.gitignore` chỉ là lớp phụ; luôn rà soát `git status` trước khi commit/push.
- Backup mặc định không gồm secret; nếu dùng `--include-secrets`, bảo quản file
  zip như mật khẩu (quyền 600) và không để trên bộ nhớ công khai.
- `TRUSTED_PROXY_IPS` chỉ để loopback; không thêm dải mạng lạ nếu không kiểm soát
  được proxy, nếu không kẻ tấn công có thể giả IP để vượt rate limit.
- Nếu chạy frontend trên cùng điện thoại, nhớ tunnel/port 3000 cũng chỉ bind
  loopback và nằm sau Access; không mở 3000 trực tiếp.

## 10. Kiểm tra sau deploy (bắt buộc trước khi mở cho người khác)

1. **Cấu hình fail-fast:** thử tạm đặt `FLASK_DEBUG=true` hoặc
   `CORS_ALLOWED_ORIGINS=*` trong `.env` rồi chạy
   `.venv/bin/python deploy/termux/check_env.py` — phải báo lỗi. Khôi phục lại.
2. **Dịch vụ:** `bash deploy/termux/xiaozhi.sh status` — backend RUNNING,
   health OK; gateway RUNNING nếu bật local.
3. **Không lộ port:** từ máy khác trong mạng/Internet thử kết nối trực tiếp
   `http://<IP-điện-thoại>:5000`, `:3001`, `:5002` — phải bị từ chối/timeout.
4. **Auth:** đăng nhập admin bằng mật khẩu mới; đăng ký công khai
   `POST /api/auth/register` phải trả 403 `PUBLIC_REGISTRATION_DISABLED`.
5. **Demo billing:** `POST /api/billing/topup` (có token) phải trả 403
   `DEMO_BILLING_DISABLED` khi `ENABLE_DEMO_BILLING=false`.
6. **Admin-only:** user thường gọi rebuild/sync/dashboard/logs,
   `/api/settings/model`, `/api/settings/rag-mode`, `/api/settings/tts-voice`,
   `/api/devices/register`, `/api/hardware/status` phải bị 403; tài liệu của
   người khác không được sửa/xoá.
7. **RAG trên UI thật:** mở `/documents`, rebuild chỉ mục; mở `/chat`, hỏi câu
   hỏi tổng hợp có nhiều dữ kiện trong tài liệu dài. Phải kiểm tra cả nguồn,
   nội dung đưa vào ngữ cảnh và câu trả lời đúng dữ kiện — không chỉ kiểm tra
   API trả 200.
8. **Audio:** `/music` tải danh sách bằng token; phát được file; URL không ký
   hoặc sửa chữ ký bị 403; không gọi cổng 5002.
9. **Upload/xoá:** thử tên file có `../`, tên trùng, file không phải tài liệu;
   kiểm tra file được lưu đúng phạm vi người dùng và xoá không ảnh hưởng file khác.
10. **Backup/restore:** chạy `bash deploy/termux/xiaozhi.sh backup`, tải thử
    giải nén ở máy khác và kiểm tra `manifest.json` + `PRAGMA integrity_check`.

## 11. Vận hành, backup và cập nhật

```bash
bash deploy/termux/xiaozhi.sh status
bash deploy/termux/xiaozhi.sh restart
bash deploy/termux/xiaozhi.sh logs backend 100
bash deploy/termux/xiaozhi.sh logs gateway 100
bash deploy/termux/xiaozhi.sh rotate
bash deploy/termux/xiaozhi.sh backup --keep 7
# backup ra thẻ nhớ/thư mục riêng:
bash deploy/termux/xiaozhi.sh backup --keep 14 --output-dir /sdcard/xiaozhi-backups
```

`deploy/backup_state.py` dùng **SQLite backup API** (không copy live WAL/SHM),
chạy `PRAGMA quick_check` trên snapshot, đóng gói DB (`xiaozhi_auth.sqlite3`,
`light_rag.sqlite3`, `freeapi.db` nếu có), file trạng thái JSON và tài liệu
`data/datahoc` vào zip kèm `manifest.json`. Mặc định không gồm `.env`/secret;
thêm `--include-secrets` nếu thực sự cần (zip sẽ chứa khóa bí mật). Script chỉ
xoay các file `xiaozhi-backup-*.zip` do chính nó tạo.

Khôi phục (làm trên staging trước):

1. `bash deploy/termux/xiaozhi.sh stop`
2. Sao lưu thư mục hiện tại; giải nén zip vào thư mục tạm.
3. Chép `databases/auth.sqlite3` → `xiaozhi_auth.sqlite3`,
   `databases/light_rag.sqlite3` → đường dẫn `LIGHT_VECTOR_DB_PATH`,
   `databases/freellmapi.sqlite3` → `freellmapi/server/data/freeapi.db` (nếu có),
   các file `state/` và `data/datahoc/` về đúng vị trí.
4. `chmod 600` cho DB/state; `bash deploy/termux/xiaozhi.sh start`; kiểm tra lại
   đăng nhập, RAG và audio.

Cập nhật mã nguồn:

```bash
cd ~/xiaozhi
# sao lưu trước, rồi cập nhật mã nguồn theo cách bạn quản lý (git pull hoặc copy)
.venv/bin/python -m pip install -r requirements-termux.txt
.venv/bin/python deploy/termux/check_env.py
bash deploy/termux/xiaozhi.sh restart
```

Không ghi đè `.env`, `xiaozhi_auth.sqlite3`, `demo-rag-chroma/` hay `data/` khi cập
nhật. Nếu đổi embedding family hoặc cấu trúc chỉ mục, rebuild lại RAG từ UI/API.

## 12. Chạy frontend trên Termux (tuỳ chọn)

Frontend có thể ở Vercel (mục 8B) hoặc tự phục vụ static trên Termux (mục 8A).
Nếu build trên điện thoại:

```bash
cd ~/xiaozhi/xiaozhi-nextjs
npm ci
NEXT_PUBLIC_API_URL=https://xiaozhi.example.com npm run build
```

`NEXT_PUBLIC_API_URL` được nhúng lúc build; đổi URL phải build lại. Không đưa
`JWT_SECRET_KEY`, `FREELLMAPI_KEY`, token TTS hay mật khẩu vào biến `NEXT_PUBLIC_*`.

## 13. Kiểm thử và xử lý sự cố

Trên máy phát triển (không cần Termux) có thể chạy kiểm thử sandbox trước:

```bash
.venv/bin/python -m unittest discover -s tools -p "test_*.py" -v
.venv/bin/python tools/simulate_local.py                 # mock FreeLLMAPI
.venv/bin/python tools/simulate_local.py --mode real     # cần gateway thật
```

Xử lý sự cố thường gặp:

| Hiện tượng | Cách xử lý |
|---|---|
| `Backend thoát ngay khi khởi động` | Xem `bash deploy/termux/xiaozhi.sh logs backend 80`; thường do `.env` chưa đạt `check_env.py` hoặc thiếu `FREELLMAPI_KEY` |
| `Thiếu waitress` | Chạy `.venv/bin/python -m pip install -r requirements-termux.txt` |
| `FreeLLMAPI không lắng nghe kịp` | Kiểm tra `logs/gateway.log`, đã `npm ci` + `npm run build:server`, có `freellmapi/.env` với `ENCRYPTION_KEY` đúng |
| `FREELLMAPI_KEY` bị báo thiếu | Điền key thật trong `.env` (không dùng placeholder), `chmod 600 .env`, restart |
| RAG báo lệch embedding family | Giữ một `FREELLMAPI_EMBEDDING_MODEL` cố định rồi rebuild chỉ mục |
| Rebuild 500 do 429/5xx | Chờ quota hồi, giảm `FREELLMAPI_EMBEDDING_BATCH_SIZE`, kiểm tra provider key trong FreeLLMAPI; chỉ mục cũ vẫn còn |
| Android kill tiến trình | Tắt tối ưu pin cho Termux/Termux:Boot, dùng `termux-wake-lock`, chạy `xiaozhi.sh watch 60` (boot script đã bật sẵn), kiểm tra `status` |
| Đổi domain/tunnel | Cập nhật `CORS_ALLOWED_ORIGINS`, `PUBLIC_API_BASE_URL`, build lại frontend nếu đổi `NEXT_PUBLIC_API_URL`, rồi restart |
| Quên mật khẩu admin | `python deploy/reset_admin_password.py --generate` rồi restart |
| Audio không phát | Kiểm tra `PUBLIC_API_BASE_URL` HTTPS đúng domain, URL còn hạn, request `/api/audio/play/...` qua tunnel trả 200/206; không dùng cổng 5002 |

## Tóm tắt

- Cài: `bash deploy/termux/install.sh` (thêm `--local-gateway` nếu chạy gateway cùng máy).
- Cấu hình: `.env` do `generate_env.py` sinh, `chmod 600`, điền key/origin/URL thật.
- Chạy: `bash deploy/termux/xiaozhi.sh start` + `status`; tự boot: `bash deploy/termux/install_boot.sh`.
- Public: cloudflared + Cloudflare Access/WAF, chỉ tunnel tới `127.0.0.1`, không mở 3001/5000/5002.
- Dữ liệu: backup bằng `xiaozhi.sh backup`; rebuild RAG trên UI và nghiệm thu đúng dữ kiện/ngữ cảnh.
