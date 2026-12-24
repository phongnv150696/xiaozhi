#!/usr/bin/env bash
# Install/update Python dependencies for Xiaozhi on Termux (no root required).
#
#   bash deploy/termux/install.sh
#   bash deploy/termux/install.sh --local-gateway   # cũng cài Node.js LTS, đặt FREELMAPI_LOCAL_ENABLED=true
#   bash deploy/termux/install.sh --skip-pkg        # bỏ qua bước pkg install
#
# Does not overwrite an existing .env and never copies .venv/node_modules from
# Windows. Run it from any directory; it uses the repo root relative to itself.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
LOCAL_GATEWAY="false"
SKIP_PKGS="false"

log() { printf '[xiaozhi-install] %s\n' "$*"; }
warn() { printf '[xiaozhi-install] CẢNH BÁO: %s\n' "$*" >&2; }
die() { printf '[xiaozhi-install] LỖI: %s\n' "$*" >&2; exit 1; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --local-gateway) LOCAL_GATEWAY="true"; shift ;;
    --skip-pkg) SKIP_PKGS="true"; shift ;;
    -h|--help)
      sed -n '2,10p' "${BASH_SOURCE[0]}"
      exit 0
      ;;
    *) die "Tham số không hợp lệ: $1" ;;
  esac
done

if [[ -z "${TERMUX_VERSION:-}" ]] && [[ "$(uname -o 2>/dev/null || true)" != "Android" ]]; then
  warn "Không phát hiện Termux/Android; script vẫn cài vào .venv của thư mục dự án."
fi
cd "$APP_DIR"

if [[ "$SKIP_PKGS" == "false" ]]; then
  if command -v pkg >/dev/null 2>&1; then
    log "Cài gói hệ thống Termux (python, openssl)..."
    pkg install -y python openssl libopus ffmpeg
    pkg install -y cloudflared || warn "Không cài được cloudflared từ pkg; cài binary Cloudflare thủ công nếu cần tunnel."
    if [[ "$LOCAL_GATEWAY" == "true" ]]; then
      log "Cài Node.js LTS cho FreeLLMAPI local..."
      pkg install -y nodejs-lts || warn "Không cài được nodejs-lts; hãy cài thủ công rồi chạy npm ci trong freellmapi/."
    fi
  else
    warn "Không có lệnh 'pkg' (không phải Termux). Bỏ qua cài gói hệ thống."
  fi
fi

command -v python >/dev/null 2>&1 || die "Thiếu python. Chạy: pkg install -y python openssl"

if [[ -x "$APP_DIR/.venv/bin/python" ]] && ! "$APP_DIR/.venv/bin/python" - <<'PY' >/dev/null 2>&1
import pathlib
import sysconfig

raise SystemExit(0 if pathlib.Path(sysconfig.get_paths()["purelib"]).is_dir() else 1)
PY
then
  die ".venv không còn khớp phiên bản Python hiện tại (thường do Termux vừa nâng cấp python). Chạy: rm -rf .venv rồi chạy lại bash deploy/termux/install.sh."
fi

if [[ ! -x "$APP_DIR/.venv/bin/python" ]]; then
  log "Tạo virtualenv .venv..."
  python -m venv "$APP_DIR/.venv"
fi

log "Cài dependencies Python nhẹ (online RAG: không torch/chromadb/numpy)..."
"$APP_DIR/.venv/bin/python" -m pip install -r "$APP_DIR/requirements-termux.txt"
if ! "$APP_DIR/.venv/bin/python" -m pip install sherpa-onnx; then
  warn "Không cài được sherpa-onnx. Wheel Android trên PyPI hiện cần Python 3.14 (Termux: pkg upgrade && pkg install -y python; sau đó rm -rf .venv và chạy lại install.sh). Có thể dùng VOICE_STT_URL làm fallback tạm thời."
fi

mkdir -p "$APP_DIR/run" "$APP_DIR/logs" "$APP_DIR/backups"
chmod 700 "$APP_DIR/run" "$APP_DIR/logs" "$APP_DIR/backups" 2>/dev/null || true

if [[ ! -f "$APP_DIR/.env" ]]; then
  log "Chưa có .env — sinh cấu hình production mặc định an toàn..."
  gen_args=(--output "$APP_DIR/.env")
  if [[ "$LOCAL_GATEWAY" == "true" ]]; then
    gen_args+=(--local-gateway)
  fi
  "$APP_DIR/.venv/bin/python" "$APP_DIR/deploy/termux/generate_env.py" "${gen_args[@]}"
else
  log ".env đã tồn tại; giữ nguyên (không ghi đè)."
fi
chmod 600 "$APP_DIR/.env" 2>/dev/null || true

cat <<EOF

Bước tiếp theo:
  1. Mở .env và điền FREELLMAPI_KEY (và CORS_ALLOWED_ORIGINS / PUBLIC_API_BASE_URL nếu có domain HTTPS).
  2. Kiểm tra cấu hình:  .venv/bin/python deploy/termux/check_env.py
  3. Khởi động:         bash deploy/termux/xiaozhi.sh start
  4. Xem trạng thái:    bash deploy/termux/xiaozhi.sh status
  5. Tự chạy khi boot:  bash deploy/termux/install_boot.sh
  6. Tải model STT Sherpa tiếng Việt (một lần):
     .venv/bin/python deploy/termux/download_sherpa_model.py
  7. Tunnel HTTPS có Access control: xem TERMUX.md (không mở cổng 3001/5000/5002 ra Internet).

Lưu ý: chỉ điền khóa bí mật vào .env trên máy này (chmod 600); không commit .env, không dùng
.gitignore thay cho rà soát, không copy .venv hoặc node_modules từ Windows sang Android.
EOF
