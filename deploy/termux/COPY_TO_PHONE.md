# Gói backend riêng để chuyển sang Termux

**Gói ZIP có `.env`, khóa FreeLLMAPI, DB tài khoản và tài liệu cá nhân. Không
đưa ZIP lên GitHub, link công khai hoặc gửi vào cuộc trò chuyện.** ZIP không mã
hóa; hãy chuyển bằng USB hoặc kênh riêng đáng tin cậy, rồi xóa bản trong Downloads.

## Đã gom những gì?

- Backend: `wsgi.py`, `api_server.py`, `xiaozhi_backend.py`,
  `xiaozhi_lookup_backend.py`, `light_rag.py`, `security_config.py`,
  `conversation_memory.py`, `property_graph_context.py`, `device_config.py`,
  `model_quota.py`, `voice_server.py`, `requirements-termux.txt`.
- **`.env` hiện có được giữ nguyên**, bao gồm `FREELLMAPI_KEY` và JWT secret.
- `deploy/termux/`, `deploy/backup_state.py`, `deploy/reset_admin_password.py`.
- Snapshot `xiaozhi_auth.sqlite3`: giữ tài khoản, mật khẩu băm và phiên đăng nhập;
  file ownership/billing/history/devices hiện có được giữ kèm.
- `data/datahoc/`: tài liệu thật; `data/audio_templates/`: âm thanh thu sẵn;
  `data/.config.yaml` và cấu hình/ghi nhớ trong `data/tmp/` nếu có.
- FreeLLMAPI local: `.env` nguyên bản, snapshot `server/data/freeapi.db`,
  `server/dist/` (JavaScript đã build), mã nguồn server/shared, package manifests
  và lockfile. `client/package.json` chỉ là metadata workspace cho npm, **không
  phải frontend/dashboard đã build**.
- `TRANSFER_MANIFEST.json`: danh sách file và cảnh báo cấu hình, không in key.

Không gồm `.git`, `.venv`, `node_modules`, logs, PID, backup cũ, Chroma cũ,
frontend Next.js, firmware ESP32, model Sherpa-ONNX (nặng khoảng 300 MB) hay
cấu hình Cloudflare. `voice_server.py` đã có trong gói nhưng cần tải model
Sherpa một lần trên điện thoại (xem bước 2); đây chưa phải bản firmware ESP32
hay cấu hình tunnel hoàn chỉnh.

Không chuyển vector DB, `lookup_vector_sync_state.json` và graph cache từ
Windows vì chúng chứa đường dẫn cũ. Rebuild chỉ mục RAG trên điện thoại sau khi
khởi động. Embedding family vẫn giữ nguyên, không tự đổi model embedding.

## 1. Giải nén vào HOME của Termux

Chuyển ZIP sang Downloads, rồi trong Termux:

```bash
termux-setup-storage
pkg update
pkg install -y unzip
umask 077
cd ~
# Thay TEN_FILE bằng tên ZIP; giải nén vào thư mục mới, không ghi đè máy đang chạy.
unzip ~/storage/downloads/TEN_FILE.zip
cd ~/xiaozhi
chmod 700 . freellmapi
chmod 600 .env freellmapi/.env
```

Không chạy dự án ở `/sdcard` hoặc shared storage vì quyền file và native module
không tương thích; mã nguồn và secrets phải nằm trong `~/xiaozhi`.

## 2. Cài dependencies ngay trên Android

```bash
bash deploy/termux/install.sh --local-gateway
pkg install -y clang make pkg-config
cd ~/xiaozhi/freellmapi
# Chỉ cài dependencies server; không cài/build giao diện dashboard.
npm_config_python="$(command -v python)" npm ci --omit=dev --workspace=server --include-workspace-root --no-audit --no-fund
cd ~/xiaozhi
# Tải model STT Sherpa tiếng Việt dùng bởi voice_server.py (khoảng 300 MB):
.venv/bin/python deploy/termux/download_sherpa_model.py
```

Đã có `freellmapi/server/dist/`, không cần build TypeScript để khởi động.
`better-sqlite3` là native module, phải được cài/build trên Android, **không
copy node_modules Windows**. Bước native build này chưa được nghiệm thu trên
điện thoại thật; nếu npm lỗi, giữ lại lỗi build để xử lý, không bỏ SQLite hoặc
dùng binary Windows. Cài đặt cần Internet.

## 3. Giữ key, chỉ sửa cấu hình cho điện thoại

`install.sh` không ghi đè `.env` có sẵn. Không chạy `generate_env.py --force`.
Mở `.env` bằng trình sửa văn bản trong Termux và đặt:

```dotenv
APP_ENV=production
API_HOST=127.0.0.1
API_PORT=5000
FLASK_DEBUG=false
ENABLE_DEMO_BILLING=false
PUBLIC_REGISTRATION_ENABLED=false
LLM_PRIMARY=freellmapi
FREELLMAPI_URL=http://127.0.0.1:3001/v1
FREELLMAPI_MODEL=auto
FREELMAPI_LOCAL_ENABLED=true
GATEWAY_HOST=127.0.0.1
GATEWAY_PORT=3001
VECTOR_BACKEND=sqlite
RAG_MODE=true
CHROMA_PATH=demo-rag-chroma
LIGHT_VECTOR_DB_PATH=demo-rag-chroma/light_rag.sqlite3
TRUSTED_PROXY_IPS=127.0.0.1,::1
```

- **Giữ `FREELLMAPI_KEY`, `JWT_SECRET_KEY` và embedding model đang có.**
- Đặt `CORS_ALLOWED_ORIGINS` bằng origin frontend thật, không có `*`. Nếu chỉ
  thử trên điện thoại, có thể dùng `http://127.0.0.1:3000,http://localhost:3000`;
  frontend HTTPS cần origin HTTPS đúng của nó.
- Đặt `PUBLIC_API_BASE_URL` bằng URL HTTPS thật của API khi dùng tunnel; để
  trống khi chỉ thử loopback.
- `ADMIN_INITIAL_PASSWORD` cần chuỗi mạnh (ít nhất 12 ký tự có chữ/số).
  **Đổi biến này không thay mật khẩu admin đã có trong DB snapshot.** Nếu quên
  hoặc mật khẩu cũ yếu, reset trên điện thoại:

  ```bash
  .venv/bin/python deploy/reset_admin_password.py --generate
  ```

  Lưu mật khẩu được sinh vào trình quản lý mật khẩu. Dùng `--email` nếu admin
  không phải `admin@xiaozhi.local`.
- Giữ nguyên `freellmapi/.env` đi kèm DB: không sinh lại `ENCRYPTION_KEY` khi
  còn dùng `freeapi.db` cũ.
- Xem thêm `TRANSFER_MANIFEST.json` và chạy checker dưới đây để biết các mục
  còn thiếu. Không đưa file này cùng secrets vào Git.

## 4. Chạy backend và kiểm tra

```bash
.venv/bin/python deploy/termux/check_env.py
bash deploy/termux/xiaozhi.sh start
bash deploy/termux/xiaozhi.sh status
```

Kết nối frontend hiện có tới API qua tunnel được bảo vệ (xem `TERMUX.md`),
đăng nhập tài khoản cũ, mở `/documents` và rebuild RAG. Hỏi lại dữ kiện trong
tài liệu thật, kiểm tra nguồn và thử `/music` nếu dùng audio.

Sau khi chạy ổn, cài Termux:Boot từ F-Droid, mở app một lần, tắt tối ưu pin
cho Termux/Termux:Boot, rồi:

```bash
bash deploy/termux/install_boot.sh
```

Boot script sẽ bật watchdog 60 giây. Để bật watchdog ngay trong phiên hiện tại:

```bash
nohup bash deploy/termux/xiaozhi.sh watch 60 >> logs/watch.log 2>&1 &
```

`stop` dừng cả watchdog và dịch vụ. Không mở cổng 3001/5000/5002 trực tiếp ra
Internet. Cloudflare Named Tunnel/Access phải cấu hình riêng; không có token
tunnel trong gói này. Nếu Android kill cả ứng dụng Termux thì watchdog cũng
dừng, cần mở lại Termux hoặc reboot; wake-lock không bảo đảm sống tuyệt đối.

## Gom lại bản mới từ máy phát triển

Nên dừng ghi dữ liệu trong lúc đóng gói để DB và tài liệu khớp cùng một mốc:

```bash
python deploy/termux/build_bundle.py
```

ZIP nằm trong `backups/` (đã ignore trong Git). Có thể bỏ gateway hoặc audio
bằng `--without-gateway` / `--without-audio`. Bản mặc định có cả hai.
