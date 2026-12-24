#!/usr/bin/env python3
"""Generate a strong production .env for Xiaozhi on Termux.

The generated file uses APP_ENV=production, binds the API to loopback, disables
demo billing, creates a random JWT secret and a strong admin password. Values
that need user input (FreeLLMAPI key, public tunnel URL) are left as comments /
placeholders so the app cannot accidentally run with a weak secret.
"""
from __future__ import annotations

import argparse
import getpass
import os
import secrets
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from security_config import is_strong_admin_password, production_problems  # noqa: E402


def generate_admin_password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#%+-_"
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        if is_strong_admin_password(candidate):
            return candidate


def _ask_admin_password(auto_generate: bool) -> tuple[str, bool]:
    if auto_generate or not sys.stdin.isatty():
        return generate_admin_password(), True
    first = getpass.getpass("Mật khẩu admin mới (Enter để tự sinh mật khẩu mạnh): ")
    if not first:
        return generate_admin_password(), True
    second = getpass.getpass("Nhập lại mật khẩu admin: ")
    if first != second:
        raise ValueError("Hai lần nhập mật khẩu không khớp.")
    if not is_strong_admin_password(first):
        raise ValueError("Mật khẩu cần tối thiểu 12 ký tự, có chữ cái và chữ số, không dùng giá trị mặc định.")
    return first, False


def render_env(
    *,
    jwt_secret: str,
    admin_password: str,
    frontend_origin: str,
    public_api_base_url: str = "",
    local_gateway: bool = False,
    public_registration: bool = False,
) -> str:
    origins = ",".join(part.strip() for part in frontend_origin.split(",") if part.strip())
    return f"""# Xiaozhi production configuration for Termux (chmod 600, KHÔNG commit).
# Sinh bởi deploy/termux/generate_env.py — hãy sửa FREELLMAPI_KEY bên dưới.
APP_ENV=production
API_HOST=127.0.0.1
API_PORT=5000
API_THREADS=8
FLASK_DEBUG=false
CORS_ALLOWED_ORIGINS={origins}
PUBLIC_REGISTRATION_ENABLED={'true' if public_registration else 'false'}
ENABLE_DEMO_BILLING=false
MAX_UPLOAD_BYTES=20971520

# Xác thực
JWT_SECRET_KEY={jwt_secret}
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=30
LOGIN_RATE_LIMIT_WINDOW_SECONDS=900
LOGIN_RATE_LIMIT_MAX_ATTEMPTS=5
REGISTER_RATE_LIMIT_WINDOW_SECONDS=3600
REGISTER_RATE_LIMIT_MAX_ATTEMPTS=10
ADMIN_INITIAL_PASSWORD={admin_password}

# Chỉ tin header IP từ proxy nội bộ (cloudflared kết nối 127.0.0.1)
TRUSTED_PROXY_IPS=127.0.0.1,::1

# URL HTTPS công khai của backend (nên đặt khi dùng named tunnel/domain riêng).
# Để trống sẽ tự suy ra từ Host + X-Forwarded-Proto của cloudflared.
PUBLIC_API_BASE_URL={public_api_base_url}

# RAG + LLM: mọi request đi qua FreeLLMAPI
LLM_PRIMARY=freellmapi
FREELLMAPI_URL=http://127.0.0.1:3001/v1
FREELLMAPI_KEY=REPLACE_WITH_FREELLMAPI_UNIFIED_KEY
FREELLMAPI_MODEL=auto
RAG_MODE=true
VECTOR_BACKEND=sqlite
FREELLMAPI_EMBEDDING_MODEL=gemini-embedding-001
FREELLMAPI_EMBEDDING_BATCH_SIZE=32
LIGHT_VECTOR_DB_PATH=demo-rag-chroma/light_rag.sqlite3
GEMINI_TEMPERATURE=0.1
GEMINI_MAX_TOKENS=1200

# false nếu FreeLLMAPI chạy ở PC/VPS khác; true chỉ khi chạy local trong freellmapi/
FREELMAPI_LOCAL_ENABLED={'true' if local_gateway else 'false'}

# Audio: backend ký URL HMAC ngắn hạn (không mở cổng 5002 ra Internet)
AUDIO_URL_TTL_SECONDS=3600

# ESP32 Xiaozhi WebSocket voice service (loopback only)
VOICE_HOST=127.0.0.1
VOICE_PORT=8001
VOICE_WS_TOKEN=
VOICE_STT_URL=
VOICE_STT_TOKEN=
VOICE_STT_MODEL=whisper-1
VOICE_STT_TIMEOUT=90
VOICE_MAX_UTTERANCE_SECONDS=30
VOICE_ASR_THREADS=2
VOICE_ASR_DECODING_METHOD=greedy_search
VOICE_TTS_PROVIDER=viettel
VOICE_TTS_MAX_CHARS=250
VOICE_MAX_TOKENS=1600
VOICE_LOG_LEVEL=INFO

# Named Cloudflare Tunnel (enable after ~/.cloudflared/config.yml is ready)
CLOUDFLARED_ENABLED=false
CLOUDFLARED_BIN=cloudflared
CLOUDFLARED_CONFIG=$HOME/.cloudflared/config.yml
CLOUDFLARED_TUNNEL_NAME=xiaozhi
"""


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--output", default=str(ROOT / ".env"), help="Đường dẫn file .env cần tạo")
    parser.add_argument(
        "--frontend-origin",
        default="http://localhost:3000",
        help="Origin frontend, ví dụ https://xiaozhi.vercel.app (có thể phân tách bằng dấu phẩy)",
    )
    parser.add_argument("--public-api-base-url", default="", help="URL HTTPS công khai của backend (tuỳ chọn)")
    parser.add_argument("--local-gateway", action="store_true", help="Sẽ chạy FreeLLMAPI local trong freellmapi/")
    parser.add_argument("--public-registration", action="store_true", help="Cho phép đăng ký công khai (chờ admin duyệt)")
    parser.add_argument("--generate-admin-password", action="store_true", help="Luôn sinh mật khẩu admin ngẫu nhiên")
    parser.add_argument("--force", action="store_true", help="Ghi đè .env đã tồn tại")
    args = parser.parse_args(argv)

    output = Path(args.output).expanduser()
    if output.exists() and not args.force:
        print(f"Đã tồn tại {output}; không ghi đè (dùng --force nếu thực sự muốn).")
        return 0
    if any(ch in args.frontend_origin for ch in ("\r", "\n")):
        print("LỖI: frontend origin không hợp lệ.", file=sys.stderr)
        return 1

    try:
        admin_password, generated = _ask_admin_password(args.generate_admin_password)
        env_text = render_env(
            jwt_secret=secrets.token_urlsafe(48),
            admin_password=admin_password,
            frontend_origin=args.frontend_origin,
            public_api_base_url=args.public_api_base_url.strip().rstrip("/"),
            local_gateway=args.local_gateway,
            public_registration=args.public_registration,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1

    # Validate production safety before writing anything.
    parsed = {}
    for line in env_text.splitlines():
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            parsed[key.strip()] = value.strip()
    problems = production_problems(parsed)
    if problems:
        print("LỖI cấu hình:\n- " + "\n- ".join(problems), file=sys.stderr)
        return 1

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(env_text, encoding="utf-8", newline="\n")
    try:
        output.chmod(0o600)
    except OSError:
        pass
    print(f"Đã tạo {output} (quyền 600).")
    print("CẦN LÀM TIẾP: mở .env và thay FREELLMAPI_KEY, CORS_ALLOWED_ORIGINS (nếu frontend khác),")
    print("PUBLIC_API_BASE_URL (nếu có domain HTTPS riêng), rồi khởi động lại dịch vụ.")
    if generated:
        print("Mật khẩu admin (chỉ hiển thị một lần — lưu ngay vào trình quản lý mật khẩu):")
        print(admin_password)
    print("Nếu quên mật khẩu: .venv/bin/python deploy/reset_admin_password.py --generate")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
