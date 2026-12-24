#!/usr/bin/env bash
# Xiaozhi service manager for Termux/Android (no root, no systemd, no UFW).
#
# Usage:
#   bash deploy/termux/xiaozhi.sh start|stop|restart|status|ensure
#   bash deploy/termux/xiaozhi.sh watch [seconds]
#   bash deploy/termux/xiaozhi.sh logs [backend|gateway|voice|tunnel|boot|watch] [lines]
#   bash deploy/termux/xiaozhi.sh backup [--keep 14] [--output-dir DIR]
#   bash deploy/termux/xiaozhi.sh rotate
#   bash deploy/termux/xiaozhi.sh check
#
# The API only listens on loopback (127.0.0.1:5000). Put a tunnel with access
# control (Cloudflare Tunnel + Access, etc.) in front; never expose 3001/5000/5002.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"
ENV_FILE="$APP_DIR/.env"
RUN_DIR="$APP_DIR/run"
LOG_DIR="$APP_DIR/logs"
VENV_PY="$APP_DIR/.venv/bin/python"
SELF_PATH="$SCRIPT_DIR/$(basename "${BASH_SOURCE[0]}")"
LOG_MAX_BYTES="${XIAOZHI_LOG_MAX_BYTES:-5242880}"

mkdir -p "$RUN_DIR" "$LOG_DIR"
chmod 700 "$RUN_DIR" "$LOG_DIR" 2>/dev/null || true

log() { printf '[xiaozhi] %s\n' "$*"; }
die() { printf '[xiaozhi] LỖI: %s\n' "$*" >&2; exit 1; }

env_value() {
  local key="$1" default="${2:-}" line value
  [[ -f "$ENV_FILE" ]] || { printf '%s' "$default"; return 0; }
  line="$(grep -E "^[[:space:]]*${key}=" "$ENV_FILE" | tail -n 1 || true)"
  if [[ -z "$line" ]]; then
    printf '%s' "$default"
    return 0
  fi
  value="${line#*=}"
  value="${value%$'\r'}"
  if [[ ${#value} -ge 2 && ( "${value:0:1}" == '"' && "${value: -1}" == '"' || "${value:0:1}" == "'" && "${value: -1}" == "'" ) ]]; then
    value="${value:1:${#value}-2}"
  fi
  printf '%s' "$value"
}

read_pid() {
  local file="$1"
  [[ -f "$file" ]] && tr -d '[:space:]' < "$file" 2>/dev/null || true
}

is_our_process() {
  local pid="$1" needle="$2"
  [[ -n "$pid" ]] || return 1
  kill -0 "$pid" 2>/dev/null || return 1
  if [[ -r "/proc/$pid/cmdline" ]]; then
    tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -Fq -- "$needle" || return 1
  fi
  return 0
}

http_ok() {
  "$VENV_PY" - "$1" <<'PY' >/dev/null 2>&1
import sys
import urllib.request
try:
    with urllib.request.urlopen(sys.argv[1], timeout=4) as response:
        raise SystemExit(0 if response.status == 200 else 1)
except Exception:
    raise SystemExit(1)
PY
}

wait_tcp() {
  local host="$1" port="$2" timeout="${3:-20}"
  "$VENV_PY" - "$host" "$port" "$timeout" <<'PY' >/dev/null 2>&1
import socket
import sys
import time
host, port, timeout = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
deadline = time.time() + timeout
while time.time() < deadline:
    try:
        with socket.create_connection((host, port), timeout=1):
            raise SystemExit(0)
    except OSError:
        time.sleep(0.25)
raise SystemExit(1)
PY
}

backend_health_url() {
  local host port health_host
  host="$(env_value API_HOST 127.0.0.1)"
  port="$(env_value API_PORT 5000)"
  case "$host" in
    0.0.0.0|"") health_host="127.0.0.1" ;;
    ::|::1) health_host="[::1]" ;;
    *) health_host="$host" ;;
  esac
  printf 'http://%s:%s/api/health' "$health_host" "$port"
}

gateway_health_url() {
  printf 'http://127.0.0.1:%s/api/ping' "$(env_value GATEWAY_PORT 3001)"
}

voice_port() {
  printf '%s' "$(env_value VOICE_PORT 8001)"
}

start_tunnel() {
  local enabled; enabled="$(env_value CLOUDFLARED_ENABLED false)"
  [[ "$enabled" == "true" ]] || return 0
  local pid_file="$RUN_DIR/cloudflared.pid" pid bin config name
  pid="$(read_pid "$pid_file")"
  if is_our_process "$pid" "cloudflared"; then
    log "Cloudflare Tunnel đã chạy (pid $pid)"
    return 0
  fi
  rm -f "$pid_file"
  bin="$(env_value CLOUDFLARED_BIN cloudflared)"
  config="$(env_value CLOUDFLARED_CONFIG "$HOME/.cloudflared/config.yml")"
  config="${config/#\$HOME/$HOME}"
  config="${config/#\~/$HOME}"
  name="$(env_value CLOUDFLARED_TUNNEL_NAME xiaozhi)"
  command -v "$bin" >/dev/null 2>&1 || die "Thiếu cloudflared. Cài cloudflared hoặc đặt CLOUDFLARED_BIN."
  [[ -f "$config" ]] || die "Thiếu cấu hình Cloudflare Tunnel: $config"
  rotate_log "$LOG_DIR/cloudflared.log"
  nohup "$bin" --config "$config" tunnel run "$name" >> "$LOG_DIR/cloudflared.log" 2>&1 &
  echo $! > "$pid_file"
  pid="$(read_pid "$pid_file")"
  sleep 1
  if ! is_our_process "$pid" "cloudflared"; then
    log "Cloudflare Tunnel không khởi động. Log cuối:"
    tail -n 40 "$LOG_DIR/cloudflared.log" >&2 || true
    rm -f "$pid_file"
    return 1
  fi
  log "Cloudflare Tunnel đã chạy (pid $pid), tunnel $name"
}

rotate_force() {
  local file="$1"
  [[ -f "$file" && -s "$file" ]] || return 0
  rm -f "$file.2"
  [[ -f "$file.1" ]] && mv "$file.1" "$file.2"
  # copy + truncate keeps the inode intact for a running process holding the fd.
  cp "$file" "$file.1"
  : > "$file"
}

rotate_log() {
  local file="$1" size
  [[ -f "$file" ]] || return 0
  size="$(wc -c < "$file" | tr -d '[:space:]')"
  if [[ "${size:-0}" -ge "$LOG_MAX_BYTES" ]]; then
    rotate_force "$file"
  fi
}

rotate_logs_silent() {
  rotate_log "$LOG_DIR/backend.log"
  rotate_log "$LOG_DIR/gateway.log"
  rotate_log "$LOG_DIR/voice.log"
  rotate_log "$LOG_DIR/cloudflared.log"
  rotate_log "$LOG_DIR/boot.log"
  rotate_log "$LOG_DIR/watch.log"
}

acquire_wake_lock() {
  if command -v termux-wake-lock >/dev/null 2>&1; then
    termux-wake-lock 2>/dev/null || true
  fi
}

release_wake_lock() {
  if command -v termux-wake-unlock >/dev/null 2>&1; then
    termux-wake-unlock 2>/dev/null || true
  fi
}

start_gateway() {
  local enabled; enabled="$(env_value FREELMAPI_LOCAL_ENABLED false)"
  [[ "$enabled" == "true" ]] || return 0

  local pid_file="$RUN_DIR/gateway.pid" gw_pid
  gw_pid="$(read_pid "$pid_file")"
  if is_our_process "$gw_pid" "server/dist/index.js"; then
    log "FreeLLMAPI đã chạy (pid $gw_pid)"
    return 0
  fi
  rm -f "$pid_file"

  local gw_dir="$APP_DIR/freellmapi"
  local gw_entry="$gw_dir/server/dist/index.js"
  [[ -f "$gw_entry" ]] || die "FREELMAPI_LOCAL_ENABLED=true nhưng thiếu $gw_entry. Xem TERMUX.md để build/copy freellmapi."
  command -v node >/dev/null 2>&1 || die "Thiếu node. Chạy: pkg install nodejs-lts"
  [[ -f "$gw_dir/.env" ]] || log "CẢNH BÁO: thiếu $gw_dir/.env (cần ENCRYPTION_KEY khớp freeapi.db)."

  local gw_host gw_port
  gw_host="$(env_value GATEWAY_HOST 127.0.0.1)"
  gw_port="$(env_value GATEWAY_PORT 3001)"
  if [[ "$gw_host" != "127.0.0.1" && "$gw_host" != "localhost" && "$gw_host" != "::1" ]]; then
    die "GATEWAY_HOST phải là loopback (127.0.0.1); không mở FreeLLMAPI ra mạng."
  fi

  rotate_log "$LOG_DIR/gateway.log"
  (
    cd "$gw_dir"
    HOST=127.0.0.1 PORT="$gw_port" NODE_ENV=production \
      nohup node "$gw_entry" >> "$LOG_DIR/gateway.log" 2>&1 &
    echo $! > "$pid_file"
  )
  gw_pid="$(read_pid "$pid_file")"
  if ! wait_tcp 127.0.0.1 "$gw_port" 25; then
    log "FreeLLMAPI không lắng nghe kịp trên 127.0.0.1:$gw_port. Log cuối:"
    tail -n 30 "$LOG_DIR/gateway.log" >&2 || true
    return 1
  fi
  local health_url i
  health_url="$(gateway_health_url)"
  for i in $(seq 1 20); do
    if http_ok "$health_url"; then
      log "FreeLLMAPI đã chạy (pid $gw_pid) trên 127.0.0.1:$gw_port"
      return 0
    fi
    is_our_process "$gw_pid" "server/dist/index.js" || break
    sleep 0.5
  done
  log "FreeLLMAPI đã mở cổng nhưng $health_url không phản hồi. Log cuối:"
  tail -n 30 "$LOG_DIR/gateway.log" >&2 || true
  return 1
}

start_backend() {
  local pid_file="$RUN_DIR/backend.pid" pid
  pid="$(read_pid "$pid_file")"
  if is_our_process "$pid" "wsgi.py"; then
    log "Backend đã chạy (pid $pid)"
    return 0
  fi
  rm -f "$pid_file"

  [[ -x "$VENV_PY" ]] || die "Chưa có $VENV_PY. Chạy: bash deploy/termux/install.sh"
  [[ -f "$ENV_FILE" ]] || die "Chưa có $ENV_FILE. Chạy: .venv/bin/python deploy/termux/generate_env.py"

  local check_output
  if ! check_output="$("$VENV_PY" "$APP_DIR/deploy/termux/check_env.py" --env-file "$ENV_FILE" 2>&1)"; then
    printf '%s\n' "$check_output" >&2
    die "Cấu hình .env chưa đạt; sửa .env rồi chạy lại."
  fi

  acquire_wake_lock
  rotate_log "$LOG_DIR/backend.log"
  local host port
  host="$(env_value API_HOST 127.0.0.1)"
  port="$(env_value API_PORT 5000)"

  (
    cd "$APP_DIR"
    nohup "$VENV_PY" "$APP_DIR/wsgi.py" >> "$LOG_DIR/backend.log" 2>&1 &
    echo $! > "$pid_file"
  )
  pid="$(read_pid "$pid_file")"

  local health_url i
  health_url="$(backend_health_url)"
  for i in $(seq 1 60); do
    if ! is_our_process "$pid" "wsgi.py"; then
      log "Backend thoát ngay khi khởi động. Log cuối:"
      tail -n 40 "$LOG_DIR/backend.log" >&2 || true
      rm -f "$pid_file"
      return 1
    fi
    if http_ok "$health_url"; then
      log "Backend đã chạy (pid $pid) tại http://$host:$port"
      log "Health: $health_url"
      return 0
    fi
    sleep 0.5
  done
  log "Backend chưa phản hồi /api/health sau 30 giây. Log cuối:"
  tail -n 30 "$LOG_DIR/backend.log" >&2 || true
  return 1
}

start_voice() {
  local pid_file="$RUN_DIR/voice.pid" pid port
  pid="$(read_pid "$pid_file")"
  if is_our_process "$pid" "voice_server.py"; then
    log "Voice WebSocket đã chạy (pid $pid)"
    return 0
  fi
  rm -f "$pid_file"
  [[ -x "$VENV_PY" ]] || die "Chưa có $VENV_PY. Chạy: bash deploy/termux/install.sh"
  port="$(voice_port)"
  rotate_log "$LOG_DIR/voice.log"
  (
    cd "$APP_DIR"
    nohup "$VENV_PY" "$APP_DIR/voice_server.py" >> "$LOG_DIR/voice.log" 2>&1 &
    echo $! > "$pid_file"
  )
  pid="$(read_pid "$pid_file")"
  for _ in $(seq 1 20); do
    if ! is_our_process "$pid" "voice_server.py"; then
      log "Voice WebSocket thoát khi khởi động. Log cuối:"
      tail -n 40 "$LOG_DIR/voice.log" >&2 || true
      rm -f "$pid_file"
      return 1
    fi
    if wait_tcp 127.0.0.1 "$port" 1; then
      log "Voice WebSocket đã chạy (pid $pid) tại 127.0.0.1:$port"
      return 0
    fi
    sleep 0.5
  done
  log "Voice WebSocket chưa mở cổng 127.0.0.1:$port. Log cuối:"
  tail -n 40 "$LOG_DIR/voice.log" >&2 || true
  return 1
}

stop_one() {
  local name="$1" pid_file="$2" needle="$3" pid i
  pid="$(read_pid "$pid_file")"
  if [[ -z "$pid" ]] || ! kill -0 "$pid" 2>/dev/null; then
    rm -f "$pid_file"
    log "$name không chạy."
    return 0
  fi
  if ! is_our_process "$pid" "$needle"; then
    log "PID $pid không còn là $name (PID bị tái sử dụng); chỉ xoá pidfile."
    rm -f "$pid_file"
    return 0
  fi
  kill -TERM "$pid" 2>/dev/null || true
  for i in $(seq 1 30); do
    if ! kill -0 "$pid" 2>/dev/null; then
      rm -f "$pid_file"
      log "$name đã dừng (pid $pid)."
      return 0
    fi
    sleep 0.5
  done
  kill -KILL "$pid" 2>/dev/null || true
  rm -f "$pid_file"
  log "$name phải buộc dừng (SIGKILL, pid $pid)."
}

status_all() {
  local rc=0 pid health_url
  pid="$(read_pid "$RUN_DIR/backend.pid")"
  if is_our_process "$pid" "wsgi.py"; then
    health_url="$(backend_health_url)"
    if http_ok "$health_url"; then
      log "backend: RUNNING (pid $pid) - $health_url OK"
    else
      log "backend: RUNNING (pid $pid) nhưng health check KHÔNG phản hồi"
      rc=1
    fi
  else
    log "backend: STOPPED"
    rc=1
  fi

  if [[ "$(env_value FREELMAPI_LOCAL_ENABLED false)" == "true" ]]; then
    pid="$(read_pid "$RUN_DIR/gateway.pid")"
    if is_our_process "$pid" "server/dist/index.js"; then
      health_url="$(gateway_health_url)"
      if http_ok "$health_url"; then
        log "gateway: RUNNING (pid $pid) - $health_url OK"
      else
        log "gateway: RUNNING (pid $pid) nhưng $health_url KHÔNG phản hồi"
        rc=1
      fi
    else
      log "gateway: STOPPED"
      rc=1
    fi
  else
    log "gateway: LOCAL DISABLED (FREELLMAPI_URL=$(env_value FREELLMAPI_URL ''))"
  fi
  pid="$(read_pid "$RUN_DIR/voice.pid")"
  if is_our_process "$pid" "voice_server.py"; then
    if wait_tcp 127.0.0.1 "$(voice_port)" 1; then
      log "voice: RUNNING (pid $pid) - 127.0.0.1:$(voice_port) OK"
    else
      log "voice: RUNNING (pid $pid) nhưng cổng không phản hồi"
      rc=1
    fi
  else
    log "voice: STOPPED"
    rc=1
  fi
  if [[ "$(env_value CLOUDFLARED_ENABLED false)" == "true" ]]; then
    pid="$(read_pid "$RUN_DIR/cloudflared.pid")"
    if is_our_process "$pid" "cloudflared"; then
      log "cloudflared: RUNNING (pid $pid)"
    else
      log "cloudflared: STOPPED"
      rc=1
    fi
  else
    log "cloudflared: DISABLED"
  fi
  return "$rc"
}

cmd_start() {
  rotate_logs_silent
  start_gateway
  start_backend
  start_voice
  start_tunnel
}

stop_watchdog() {
  local pid_file="$RUN_DIR/watch.pid" pid i
  pid="$(read_pid "$pid_file")"
  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null && is_our_process "$pid" "xiaozhi.sh"; then
    kill -TERM "$pid" 2>/dev/null || true
    for i in $(seq 1 20); do
      kill -0 "$pid" 2>/dev/null || break
      sleep 0.25
    done
    if kill -0 "$pid" 2>/dev/null; then
      kill -KILL "$pid" 2>/dev/null || true
    fi
    log "Watchdog đã dừng (pid $pid)."
  fi
  rm -f "$pid_file"
}

cmd_stop() {
  stop_watchdog
  stop_one "backend" "$RUN_DIR/backend.pid" "wsgi.py"
  stop_one "gateway" "$RUN_DIR/gateway.pid" "server/dist/index.js"
  stop_one "voice" "$RUN_DIR/voice.pid" "voice_server.py"
  stop_one "cloudflared" "$RUN_DIR/cloudflared.pid" "cloudflared"
  release_wake_lock
}

cmd_restart() {
  local was_watching=0 interval=60 pid
  pid="$(read_pid "$RUN_DIR/watch.pid")"
  if [[ -n "$pid" ]] && is_our_process "$pid" "xiaozhi.sh"; then
    was_watching=1
    interval="$(read_pid "$RUN_DIR/watch.interval")"
    [[ "$interval" =~ ^[0-9]+$ ]] || interval=60
  fi
  cmd_stop
  cmd_start
  if [[ "$was_watching" == "1" ]]; then
    nohup bash "$SELF_PATH" watch "$interval" >> "$LOG_DIR/watch.log" 2>&1 &
    log "Đã khởi động lại watchdog (kiểm tra mỗi ${interval}s)."
  fi
}

cmd_ensure() {
  local pid
  rotate_logs_silent
  pid="$(read_pid "$RUN_DIR/backend.pid")"
  if ! is_our_process "$pid" "wsgi.py"; then
    cmd_start
    return $?
  fi
  if ! http_ok "$(backend_health_url)"; then
    log "Backend còn tiến trình nhưng /api/health lỗi; không tự kill để tránh vòng lặp. Xem logs."
    return 1
  fi
  if [[ "$(env_value FREELMAPI_LOCAL_ENABLED false)" == "true" ]]; then
    pid="$(read_pid "$RUN_DIR/gateway.pid")"
    if ! is_our_process "$pid" "server/dist/index.js"; then
      start_gateway
      return $?
    fi
    if ! http_ok "$(gateway_health_url)"; then
      log "Gateway còn tiến trình nhưng $(gateway_health_url) lỗi; không tự kill để tránh vòng lặp. Xem logs."
      return 1
    fi
  fi
  pid="$(read_pid "$RUN_DIR/voice.pid")"
  if ! is_our_process "$pid" "voice_server.py"; then
    start_voice
    return $?
  fi
  if ! wait_tcp 127.0.0.1 "$(voice_port)" 1; then
    log "Voice WebSocket còn tiến trình nhưng cổng không phản hồi; không tự kill để tránh vòng lặp. Xem logs."
    return 1
  fi
  if [[ "$(env_value CLOUDFLARED_ENABLED false)" == "true" ]]; then
    pid="$(read_pid "$RUN_DIR/cloudflared.pid")"
    if ! is_our_process "$pid" "cloudflared"; then
      start_tunnel
      return $?
    fi
  fi
  return 0
}

cmd_watch() {
  local interval="${1:-60}" pid_file="$RUN_DIR/watch.pid" existing q_pid_file
  [[ "$interval" =~ ^[0-9]+$ ]] || die "watch chỉ nhận số giây (mặc định 60)."
  [[ "$interval" -ge 10 ]] || interval=10
  existing="$(read_pid "$pid_file")"
  if [[ -n "$existing" && "$existing" != "$$" ]] && is_our_process "$existing" "xiaozhi.sh"; then
    log "Watchdog đã chạy (pid $existing)"
    return 0
  fi
  printf '%s\n' "$$" > "$pid_file"
  printf '%s\n' "$interval" > "$RUN_DIR/watch.interval"
  q_pid_file="$(printf '%q' "$pid_file")"
  trap "rm -f $q_pid_file" EXIT
  trap 'exit 0' INT TERM
  log "Watchdog chạy (pid $$), kiểm tra mỗi ${interval}s: ensure + xoay log."
  while true; do
    cmd_ensure || true
    rotate_logs_silent
    sleep "$interval" &
    wait $! || true
  done
}

cmd_logs() {
  local target="${1:-backend}" lines="${2:-100}" file
  [[ "$lines" =~ ^[0-9]+$ ]] || lines=100
  case "$target" in
    backend) file="$LOG_DIR/backend.log" ;;
    gateway) file="$LOG_DIR/gateway.log" ;;
    voice) file="$LOG_DIR/voice.log" ;;
    tunnel|cloudflared) file="$LOG_DIR/cloudflared.log" ;;
    boot) file="$LOG_DIR/boot.log" ;;
    watch) file="$LOG_DIR/watch.log" ;;
    *) die "logs chỉ nhận: backend | gateway | voice | tunnel | boot | watch" ;;
  esac
  [[ -f "$file" ]] || die "Chưa có log: $file"
  tail -n "$lines" "$file"
}

cmd_rotate() {
  rotate_logs_silent
  log "Đã kiểm tra và xoay log nếu vượt ${LOG_MAX_BYTES} bytes."
}

cmd_backup() {
  [[ -x "$VENV_PY" ]] || die "Chưa có $VENV_PY."
  "$VENV_PY" "$APP_DIR/deploy/backup_state.py" --root "$APP_DIR" "$@"
}

cmd_check() {
  [[ -x "$VENV_PY" ]] || die "Chưa có $VENV_PY."
  "$VENV_PY" "$APP_DIR/deploy/termux/check_env.py" --env-file "$ENV_FILE"
}

usage() {
  cat <<'EOF'
Xiaozhi service manager (Termux)
  bash deploy/termux/xiaozhi.sh start       # bật FreeLLMAPI local (nếu bật) + API + voice WebSocket
  bash deploy/termux/xiaozhi.sh stop
  bash deploy/termux/xiaozhi.sh restart
  bash deploy/termux/xiaozhi.sh status
  bash deploy/termux/xiaozhi.sh ensure      # cron: chỉ start nếu đang dừng
  bash deploy/termux/xiaozhi.sh watch [giây] # watchdog: ensure + xoay log định kỳ (mặc định 60s)
  bash deploy/termux/xiaozhi.sh logs [backend|gateway|voice|tunnel|boot|watch] [lines]
  bash deploy/termux/xiaozhi.sh backup [--keep 14] [--output-dir DIR]
  bash deploy/termux/xiaozhi.sh rotate
  bash deploy/termux/xiaozhi.sh check
EOF
}

command="${1:-}"
[[ $# -gt 0 ]] && shift
case "$command" in
  start) cmd_start ;;
  stop) cmd_stop ;;
  restart) cmd_restart ;;
  status) status_all ;;
  ensure) cmd_ensure ;;
  watch) cmd_watch "$@" ;;
  logs) cmd_logs "$@" ;;
  backup) cmd_backup "$@" ;;
  rotate) cmd_rotate ;;
  check) cmd_check ;;
  ""|help|-h|--help) usage ;;
  *) usage >&2; exit 2 ;;
esac
