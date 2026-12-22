# Đưa mã nguồn lên GitHub và chạy frontend trên Vercel

> **Backend chạy trên Termux/Android** theo [TERMUX.md](TERMUX.md), không dùng
> systemd/UFW/fail2ban/Nginx Ubuntu. Các file `deploy/nginx.conf` và
> `deploy/harden_ubuntu.sh` chỉ là legacy cho VPS Ubuntu, **không dùng cho Termux**
> và đã được đánh dấu tương ứng.

## Kiến trúc

- GitHub lưu mã nguồn Python ở thư mục gốc và frontend ở `xiaozhi-nextjs/`.
- Vercel build frontend Next.js thành web tĩnh (`output: 'export'`, đầu ra `out/`).
- Backend Python, dữ liệu RAG, SQLite và các dịch vụ mô hình chạy trên **Termux**
  (hoặc máy chủ có lưu trữ bền vững), bind loopback và public qua tunnel HTTPS có
  kiểm soát truy cập. Không deploy toàn bộ backend này như một Vercel Function.
- Các thư mục dữ liệu, `.env`, database và repo bên thứ ba được loại khỏi Git bằng `.gitignore`. Chúng không bị xóa trên máy.

## 1. Tạo repository GitHub

Cài Git for Windows từ https://git-scm.com/downloads/win rồi mở lại terminal.
Tạo một repository **Private**, trống, tại https://github.com/new (không thêm README, license hoặc .gitignore).

Trong PowerShell tại thư mục gốc dự án:

```powershell
git init -b main
git status --short --untracked-files=all
```

**Kiểm tra danh sách trước khi thêm file:** không được chứa `.env`, khóa API, database, tài liệu riêng tư hoặc lịch sử người dùng. `.gitignore` chỉ là lớp phòng ngừa, không thay thế việc rà soát mã nguồn để tìm bí mật hardcode.

```powershell
git add .
git diff --cached --stat
git diff --cached
```

Chỉ khi đã kiểm tra nội dung staged, chạy (thay URL bằng repo thật):

```powershell
git commit -m "Prepare frontend and backend for deployment"
git remote add origin https://github.com/YOUR_USERNAME/xiaozhi.git
git push -u origin main
```

Đăng nhập GitHub bằng luồng trình duyệt/Git Credential Manager. Không ghi token vào mã nguồn hoặc URL remote.

Các thư mục `freellmapi/`, `xiaozhi-local-chat/`, `xiaozhi-esp32-main/` hiện được loại vì chứa repo phụ, tài liệu hoặc thành phần riêng. Nếu backend cần chúng, cài riêng trên máy chủ sau khi kiểm tra license và cấu hình; repo chính chưa phải bộ đóng gói backend độc lập.

## 2. Chuẩn bị backend HTTPS trên Termux

Làm theo [TERMUX.md](TERMUX.md): cài gói Termux, chạy
`bash deploy/termux/install.sh`, sinh `.env` production bằng
`deploy/termux/generate_env.py`, khởi động bằng
`bash deploy/termux/xiaozhi.sh start`, rồi tạo Cloudflare Tunnel + Access chỉ
tới `127.0.0.1:5000`. Không mở cổng 5000/3001/5002 ra Internet.

Trong `.env` **của backend** (mẫu đầy đủ ở `.env.example`), các giá trị quan trọng:

```dotenv
APP_ENV=production
API_HOST=127.0.0.1
FLASK_DEBUG=false
JWT_SECRET_KEY=<CHUOI_NGAU_NHIEN_DAI_TU_SINH>
CORS_ALLOWED_ORIGINS=https://YOUR_PROJECT.vercel.app
PUBLIC_REGISTRATION_ENABLED=false
ENABLE_DEMO_BILLING=false
ADMIN_INITIAL_PASSWORD=<MAT_KHAU_MANH_TU_SINH>
PUBLIC_API_BASE_URL=https://YOUR_BACKEND_DOMAIN
TRUSTED_PROXY_IPS=127.0.0.1,::1
```

- Sinh secret riêng bằng `deploy/termux/generate_env.py`, không dùng chuỗi mẫu và không commit `.env`.
- Production dùng `wsgi.py` (Waitress) sau tunnel; không công khai Flask development server.
- Cho phép đúng origin Vercel. Nếu dùng tên miền riêng, thêm origin đó vào danh sách phân cách bằng dấu phẩy. Không mở CORS `*` chỉ để khắc phục lỗi CORS.
- Nếu thử bằng tunnel nhanh (`trycloudflare.com`), URL đổi sau mỗi lần khởi động và không có Access policy; chỉ dùng tạm thời, không dùng production. Cập nhật biến Vercel và redeploy khi URL thay đổi.
- Audio được phục vụ qua API chính bằng URL ký HMAC ngắn hạn (`/api/audio/list`, `/api/audio/play/<file>`); không dùng/chạy public cổng 5002.
- Sao lưu SQLite, dữ liệu và secret trên máy chủ bằng `bash deploy/termux/xiaozhi.sh backup`; chúng không được lưu trong GitHub.
- `deploy/nginx.conf` và `deploy/harden_ubuntu.sh` là legacy cho VPS Ubuntu có systemd/root, không áp dụng cho Termux.

## 3. Import frontend vào Vercel

1. Vào https://vercel.com/new, đăng nhập và liên kết GitHub.
2. Import repository vừa push.
3. Đặt **Root Directory** là `xiaozhi-nextjs` — không phải thư mục gốc repo.
4. Chọn **Framework Preset: Next.js**. File `xiaozhi-nextjs/vercel.json` đã đặt `npm ci`, `npm run build`, output `out`.
5. Thêm biến môi trường cho Production (và Preview nếu cần):

   ```dotenv
   NEXT_PUBLIC_API_URL=https://YOUR_BACKEND_DOMAIN
   NEXT_PUBLIC_APP_NAME=Xiaozhi Core
   ```

   URL backend không có hậu tố `/api`, vì client đã thêm `/api/...` vào mỗi endpoint. Không dùng localhost hoặc HTTP trên bản Vercel HTTPS.
6. Nhấn **Deploy**. Lấy domain được cấp rồi cập nhật `CORS_ALLOWED_ORIGINS` phía backend và khởi động lại backend.
7. Sau khi đổi biến `NEXT_PUBLIC_*`, phải redeploy vì giá trị được nhúng vào frontend khi build.

Không đưa `GEMINI_API_KEY`, `JWT_SECRET_KEY`, token TTS hoặc mật khẩu vào Vercel frontend. Mọi giá trị `NEXT_PUBLIC_*` đều có thể xem được trong trình duyệt.

## 4. Kiểm tra sau deploy

- Mở trực tiếp và tải lại `/login`, `/chat`, `/documents` để kiểm tra route tĩnh.
- Kiểm tra đăng ký/đăng nhập (production: đăng ký công khai phải bị 403) và một yêu cầu tìm kiếm bằng dữ liệu thử nghiệm.
- Kiểm tra RAG trực tiếp trên UI: hỏi câu tổng hợp nhiều dữ kiện, xác nhận đúng nguồn, đúng ngữ cảnh và đúng nội dung trả lời; kiểm tra trang Âm thanh phát file qua URL đã ký.
- Trong DevTools > Network, request `/api/...` phải đi tới backend HTTPS, không phải domain Vercel hoặc localhost.
- Kiểm tra nạp tiền demo bị khoá (403 `DEMO_BILLING_DISABLED`), URL audio không ký bị 403, và các endpoint admin-only từ chối user thường.
- Nếu vẫn gọi backend cũ: xóa mục `xiaozhi_backend_url` trong localStorage của site hoặc cập nhật địa chỉ trong phần cài đặt. Giá trị đã lưu ưu tiên cao hơn biến môi trường.
- Nếu lỗi CORS: kiểm tra origin frontend chính xác trong `CORS_ALLOWED_ORIGINS`, rồi restart backend.
- Nếu Vercel chặn phiên bản Next.js do lỗ hổng: nâng Next.js và `eslint-config-next` lên bản còn được hỗ trợ/đã vá, cập nhật lockfile rồi build kiểm thử lại; không tắt bảo vệ để deploy.

## 5. Các lần cập nhật sau

Push commit mới lên `main` để Vercel tự build lại. Backend vẫn cần quy trình cập nhật/restart riêng; push Git không tự deploy backend.
