# Chạy Xiaozhi backend + RAG trên Termux (online 100%: FreeLLMAPI + SQLite)

Dự án chạy **online 100%**:

- **LLM trả lời RAG/chat**: gọi **FreeLLMAPI** `/v1/chat/completions` (`LLM_PRIMARY=freellmapi`, `FREELLMAPI_MODEL=auto` để FreeLLMAPI tự chọn/fallback model).
- **Embeddings cho RAG**: cũng gọi **FreeLLMAPI** `/v1/embeddings` với một **embedding family cố định** (`FREELLMAPI_EMBEDDING_MODEL`). FreeLLMAPI chỉ failover giữa các provider cùng family nên vector luôn tương thích.
- **Vector store**: **SQLite** (`demo-rag-chroma/light_rag.sqlite3`) — không cần `torch`, `sentence-transformers`, `chromadb`, `numpy` hay model offline trên điện thoại.

Các model local (`dangvantuan/vietnamese-embedding`, cross-encoder, ChromaDB...) chỉ là code cũ còn sót lại; chế độ mặc định **không dùng** chúng nữa (chỉ còn nếu ép `VECTOR_BACKEND=chroma`).

## 1. Kiến trúc khi chạy trên Termux

Backend Python (cổng `5000`) cần gọi được FreeLLMAPI (cổng `3001`):

```text
Termux / điện thoại                FreeLLMAPI (Node.js, cổng 3001)        Internet
┌──────────────────────┐  HTTP    ┌────────────────────────────┐  HTTPS   ┌─────────────┐
│ api_server.py :5000  │ ───────▶ │ /v1/chat/completions       │ ───────▶ │ model random│
│ RAG + SQLite vectors │          │ /v1/embeddings             │ ───────▶ │ embeddings  │
└──────────────────────┘          └────────────────────────────┘          └─────────────┘
```

Có 2 cách đặt FreeLLMAPI:

- **Cách A (khuyến nghị nếu muốn điện thoại nhẹ, ổn định 24/7):** chạy FreeLLMAPI trên PC/VPS/Render (hoặc chính máy đang bật sẵn), mở ra Internet bằng HTTPS (cloudflared/reverse proxy), rồi đặt `FREELLMAPI_URL=https://<domain>/v1` trong `.env` trên Termux.
- **Cách B (chạy tất cả trên Termux):** cài Node.js và chạy luôn FreeLLMAPI trên điện thoại, `FREELLMAPI_URL=http://127.0.0.1:3001/v1`.

> `freellmapi/` **không nằm trong repo GitHub chính** (bị `.gitignore` loại vì là repo phụ, chứa `server/data/freeapi.db` và `.env` có khoá bí mật). Khi clone `xiaozhi` trên Termux sẽ không có thư mục này; phải copy/chạy riêng.

## 2. Cài Termux và backend Python (chế độ online, nhẹ)

Cài **Termux từ F-Droid** (bản Play Store lỗi thời), rồi chạy:

```bash
pkg update && pkg upgrade -y
pkg install python git openssl -y
```

Không cần `clang`, `rust`, `cmake` nếu chỉ chạy backend. Nếu chạy luôn FreeLLMAPI trên Termux (Cách B) hoặc frontend thì cài thêm Node.js 20+:

```bash
pkg install nodejs-lts -y
```

Lấy mã nguồn và cài dependencies nhẹ:

```bash
git clone https://github.com/phongnv150696/xiaozhi.git
cd xiaozhi
python -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements-termux.txt
```

Nếu `pip install PyYAML` lỗi, thử `pkg install python-yaml` hoặc `pip install --no-build-isolation PyYAML`.

## 3. Chạy FreeLLMAPI

### Cách B — chạy trên cùng Termux

Copy thư mục `freellmapi/` từ máy tính sang điện thoại (qua `adb push`, `termux-setup-storage` + copy, hoặc nén tar rồi chuyển). Cần mang theo:

- Toàn bộ mã nguồn `freellmapi/` (hoặc clone `https://github.com/tashfeenahmed/freellmapi.git`)
- `freellmapi/.env` — chứa `ENCRYPTION_KEY` và `PORT=3001`
- `freellmapi/server/data/freeapi.db` (cùng `-wal`/`-shm` nếu có) — chứa API key các provider đã mã hoá
- `freellmapi/server/dist/` và `node_modules/` đã build sẵn từ máy tính nếu có (tránh phải biên dịch lại trên điện thoại)

Chạy:

```bash
cd ~/xiaozhi/freellmapi
# Nếu chưa có node_modules/dist thì cài & build (cần thêm: pkg install python clang make):
# npm ci
# npm run build:server
node server/dist/index.js
```

FreeLLMAPI đọc `.env` và DB theo đường dẫn tương đối với thư mục `server/`, nên chạy từ đâu cũng được miễn giữ đúng cấu trúc thư mục.

Lưu ý trên Android/Termux:

- `better-sqlite3` là module native; nếu chưa có bản build sẵn cho Android arm64, cần `pkg install python clang make` rồi `npm rebuild better-sqlite3` (có thể mất vài phút).
- `ENCRYPTION_KEY` trong `freellmapi/.env` **phải giống hệt** máy đã tạo `freeapi.db`, nếu không FreeLLMAPI không giải mã được API key.
- Kiểm tra FreeLLMAPI sống:

```bash
curl http://127.0.0.1:3001/v1/models \
  -H "Authorization: Bearer <FREELLMAPI_KEY>"
```

Trong Termux chỉ nên bind `127.0.0.1` (mặc định FreeLLMAPI lắng nghe `::`/mọi interface; nếu muốn giới hạn, đặt `HOST=127.0.0.1` khi chạy `HOST=127.0.0.1 node server/dist/index.js`).

### Cách A — FreeLLMAPI ở máy khác

Chạy FreeLLMAPI trên PC/VPS như bình thường (port `3001`), expose HTTPS (ví dụ `cloudflared tunnel --url http://localhost:3001`) rồi dùng URL đó cho `FREELLMAPI_URL`. Nhớ rằng proxy `/v1` vẫn yêu cầu unified key trong header `Authorization: Bearer <FREELLMAPI_KEY>`.

## 4. Tạo file `.env` cho backend trên Termux

Tạo `.env` trong thư mục `xiaozhi`:

```dotenv
API_PORT=5000
API_HOST=0.0.0.0
FLASK_DEBUG=false

JWT_SECRET_KEY=THAY_BANG_CHUOI_NGAU_NHIEN_DAI
CORS_ALLOWED_ORIGINS=*

# LLM: FreeLLMAPI tự chọn/fallback model (không dùng trực tiếp Gemini API)
LLM_PRIMARY=freellmapi
FREELLMAPI_URL=http://127.0.0.1:3001/v1
FREELLMAPI_KEY=THAY_BANG_UNIFIED_KEY_CUA_FREELLMAPI
FREELLMAPI_MODEL=auto
GEMINI_TEMPERATURE=0.1
GEMINI_MAX_TOKENS=1200

# RAG: embeddings qua FreeLLMAPI + vector store SQLite
RAG_MODE=true
VECTOR_BACKEND=sqlite
FREELLMAPI_EMBEDDING_MODEL=gemini-embedding-001
FREELLMAPI_EMBEDDING_BATCH_SIZE=32
CHROMA_PATH=demo-rag-chroma
LIGHT_VECTOR_DB_PATH=demo-rag-chroma/light_rag.sqlite3
```

Không cần `GEMINI_API_KEY` cho cấu hình này. Không đưa file `.env` lên GitHub.

Chọn `FREELLMAPI_EMBEDDING_MODEL`:

- Phải là một **family** đang bật và có provider key trong FreeLLMAPI, ví dụ `gemini-embedding-001` (mặc định), `llama-nemotron-embed-1b-v2`, `llama-nemotron-embed-vl-1b-v2`, `nv-embedqa-e5-v5`; nếu đã thêm key Cloudflare/HuggingFace/GitHub Models thì có thêm `bge-m3`, `qwen3-embedding-0.6b`, `embeddinggemma-300m`, `text-embedding-3-large`...
- **Giữ cố định một family cho một vector store.** Nếu đổi `FREELLMAPI_EMBEDDING_MODEL`, backend sẽ phát hiện family khác với family đã index, bỏ qua tìm kiếm vector và yêu cầu rebuild; khi đó chạy lại `POST /api/vector/rebuild`.
- **Giới hạn quota embeddings (lỗi 429):** FreeLLMAPI trả lỗi 429 khi provider tạm hết giới hạn token/phút (ví dụ Google AI Studio free tier cho `gemini-embedding-001` chỉ ~30.000 token/phút). Backend tự retry lỗi 429/5xx tối đa 5 lần, chờ theo `Retry-After` hoặc tăng dần 5s → 10s → 20s → 30s. Bộ tài liệu lớn (~550 chunks) có thể mất 4–5 phút cho lần index đầu do phải chờ quota; các lần sau embeddings đã được cache trong process nên nhanh hơn nhiều. Nếu vẫn thất bại, rebuild trả lỗi 500 rõ ràng và **chỉ mục cũ vẫn nguyên vẹn** (chỉ mục mới được dựng trong `light_rag.sqlite3.rebuilding` rồi mới thay thế khi thành công). Có thể giảm `FREELLMAPI_EMBEDDING_BATCH_SIZE` (ví dụ 16) hoặc đổi sang family khác (bắt buộc rebuild lại chỉ mục).

## 5. Dữ liệu tài liệu

Repo GitHub đã loại các thư mục dữ liệu (`data/`, `demo-rag-chroma/`, `xiaozhi_auth.sqlite3`). Cần chép thủ công:

- `xiaozhi_auth.sqlite3` → thư mục gốc dự án (nếu muốn giữ tài khoản cũ).
- `data/datahoc/` (các file `.md`) → thư mục gốc dự án. Đây là nguồn tài liệu để RAG index.
- Có thể chép cả `data/` để giữ lịch sử, cấu hình thiết bị.
- **Không cần** chép `demo-rag-chroma/` cũ: vector của ChromaDB local không dùng được với embeddings online. Backend sẽ tạo `demo-rag-chroma/light_rag.sqlite3` và index lại từ file `.md`.

Trên điện thoại có thể dùng `termux-setup-storage` rồi copy từ bộ nhớ dùng chung, hoặc dùng `adb push` từ máy tính.

## 6. Chạy backend và build chỉ mục RAG

```bash
cd ~/xiaozhi
source .venv/bin/activate
python api_server.py
```

Build vector index lần đầu (qua giao diện hoặc API sau khi đăng nhập):

```bash
curl -X POST http://127.0.0.1:5000/api/vector/rebuild \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

Kiểm tra trạng thái RAG:

```bash
curl http://127.0.0.1:5000/api/vector/status \
  -H "Authorization: Bearer <ACCESS_TOKEN>"
```

Kết quả mong đợi ở chế độ này:

```json
{
  "backend": "freellmapi_sqlite",
  "rag_mode": true,
  "rag_available": true,
  "embedding_family": "gemini-embedding-001",
  "total_chunks": 1234
}
```

Log khi index sẽ hiện:

```text
Lightweight SQLite vector store sẵn sàng tại .../demo-rag-chroma/light_rag.sqlite3
✅ Đã thêm N chunks vào vector store
```

Backend gọi FreeLLMAPI `/v1/embeddings` theo từng batch (`FREELLMAPI_EMBEDDING_BATCH_SIZE`, mặc định 32 đoạn/lần; có retry 3 lần khi lỗi mạng/5xx/429). FreeLLMAPI sẽ tự failover trong cùng embedding family. Sau khi index xong, `light_rag.sqlite3` được giữ lại; các lần sau chỉ index tài liệu mới.

## 7. Public backend bằng cloudflared

Thử cài trực tiếp trong Termux:

```bash
pkg install cloudflared -y
cloudflared tunnel --url http://localhost:5000
```

Nếu Termux không có gói `cloudflared`, dùng `proot-distro` (Ubuntu), cài binary Linux arm64 tương thích, hoặc dùng ngrok. Sau khi có URL `https://xxxx.trycloudflare.com`, cập nhật `NEXT_PUBLIC_API_URL` trên Vercel (hoặc file `.env.local` khi build frontend) và redeploy.

## 8. (Tuỳ chọn) Chạy frontend trên Termux

Frontend đã được deploy sẵn trên Vercel. Nếu muốn chạy luôn trên điện thoại:

```bash
cd xiaozhi-nextjs
npm ci
NEXT_PUBLIC_API_URL=http://127.0.0.1:5000 npm run build
python -m http.server 3000 --directory out
```

Sau đó mở `http://127.0.0.1:3000` trên điện thoại. Để truy cập từ máy khác, tạo thêm tunnel cho cổng `3000` (hoặc dùng Vercel).

Lưu ý: `NEXT_PUBLIC_API_URL` được nhúng lúc build; nếu backend đổi URL (ví dụ URL tunnel), phải build lại frontend.

## 9. Chạy giả lập kiểm thử trước khi deploy

Script `tools/simulate_local.py` dựng một **sandbox tạm** (copy toàn bộ `*.py`, tự sinh `.env`, `xiaozhi_auth.sqlite3`, tài liệu mẫu và vector store mới), chạy backend thật trong đó rồi gọi API như frontend. Không đụng tới `.env`, database, `data/datahoc` hay chỉ mục thật của bạn.

```bash
# Chế độ mặc định: FreeLLMAPI giả lập ngay trong script (offline, không tốn quota)
python tools/simulate_local.py

# Dùng FreeLLMAPI thật (cần bật FreeLLMAPI trước) với tài liệu mẫu
python tools/simulate_local.py --mode real

# Dùng FreeLLMAPI thật + copy data/datahoc/*.md thật vào sandbox
python tools/simulate_local.py --mode real --real-docs

# Giữ thư mục sandbox (kèm backend.log) để xem chi tiết
python tools/simulate_local.py --keep
```

Kịch bản kiểm tra: health, xác thực + refresh token, trạng thái RAG, rebuild/sync (idempotent), tìm kiếm RAG (đúng tài liệu, câu hỏi vô nghĩa, chế độ `general`), upload → tự index → tìm kiếm → xoá, mất kết nối FreeLLMAPI / thiếu key / lỗi 429 (retry, báo lỗi, giữ chỉ mục cũ), lệch embedding family. Mỗi bước in `[PASS]`/`[FAIL]`, tổng kết cuối cùng; mã thoát `0` nếu tất cả PASS, `1` nếu có FAIL. Script chỉ cần `requests` (đã có trong `requirements-termux.txt`).

## Tóm tắt

- **Termux (khuyến nghị)**: `requirements-termux.txt` + FreeLLMAPI chạy ở đâu đó reachable + `VECTOR_BACKEND=sqlite` → RAG online đầy đủ (FreeLLMAPI embeddings + SQLite), LLM trả lời qua FreeLLMAPI, không cần `torch`/`chromadb`/`numpy`/`GEMINI_API_KEY`.
- **FreeLLMAPI**: bắt buộc phải chạy (trên Termux hoặc máy khác) vì cả LLM lẫn embeddings đều đi qua nó; cần `FREELLMAPI_URL` + `FREELLMAPI_KEY` + provider key hợp lệ trong FreeLLMAPI cho embedding family đã chọn.
- **Code local cũ** (`sentence-transformers`, ChromaDB...): không dùng mặc định nữa; chỉ còn nếu ép `VECTOR_BACKEND=chroma`.
