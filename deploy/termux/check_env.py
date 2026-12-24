#!/usr/bin/env python3
"""Validate the production ``.env`` before starting Xiaozhi on Termux.

Exit code 0 = safe to start, 1 = configuration problems found.
Never prints secret values.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from security_config import parse_bool, production_problems  # noqa: E402

PLACEHOLDER_PREFIXES = ("replace_with", "your_", "thay_bang", "changeme")


def _load_env(path: Path) -> dict[str, str]:
    """Load KEY=VALUE pairs from .env (local file only, no process env)."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key.strip()] = value
    return values


def check(env_path: Path) -> tuple[list[str], list[str]]:
    problems: list[str] = []
    warnings: list[str] = []
    if not env_path.is_file():
        return [f"Không tìm thấy {env_path}"], warnings

    values = _load_env(env_path)
    app_env = str(values.get("APP_ENV", "development")).strip().lower()
    if app_env != "production":
        warnings.append(
            f"APP_ENV hiện là {app_env!r}; chỉ nên chạy Internet công khai với APP_ENV=production."
        )
    problems.extend(production_problems(values))

    key = str(values.get("FREELLMAPI_KEY", "")).strip()
    lowered = key.lower()
    if not key or lowered.startswith(PLACEHOLDER_PREFIXES) or "replace_with" in lowered:
        problems.append("FREELLMAPI_KEY chưa được điền trong .env (không in giá trị ra log).")

    gateway_url = str(values.get("FREELLMAPI_URL", "")).strip()
    if not gateway_url:
        problems.append("Thiếu FREELLMAPI_URL (ví dụ http://127.0.0.1:3001/v1).")
    elif gateway_url.startswith("http://") and not any(
        host in gateway_url for host in ("127.0.0.1", "localhost", "[::1]")
    ):
        warnings.append("FREELLMAPI_URL dùng HTTP tới máy khác; nên dùng HTTPS hoặc mạng nội bộ riêng.")

    try:
        mode = env_path.stat().st_mode & 0o777
        if mode & 0o077:
            warnings.append(f"Quyền .env là {oct(mode)}; nên chạy: chmod 600 .env")
    except OSError:
        pass

    origins = [o.strip() for o in str(values.get("CORS_ALLOWED_ORIGINS", "")).split(",") if o.strip()]
    if app_env == "production" and any(o.startswith("http://localhost") or o.startswith("http://127.0.0.1") for o in origins):
        warnings.append("CORS_ALLOWED_ORIGINS còn origin localhost; frontend Vercel/domain riêng cần origin HTTPS cụ thể.")

    if not str(values.get("VOICE_WS_TOKEN", "")).strip():
        warnings.append(
            "VOICE_WS_TOKEN đang trống: ai biết URL /xiaozhi/v1/ cũng có thể gọi voice. "
            "Đặt trùng CONFIG_LOCAL_SERVER_TOKEN của firmware (header Authorization: Bearer ...)."
        )

    if parse_bool(values.get("PUBLIC_REGISTRATION_ENABLED"), False):
        warnings.append(
            "Đăng ký công khai đang bật; tài khoản mới vẫn ở trạng thái chờ Quản trị viên phê duyệt mới đăng nhập được."
        )

    return problems, warnings


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", default=str(ROOT / ".env"), help="Đường dẫn .env (mặc định <app>/.env)")
    args = parser.parse_args(argv)

    problems, warnings = check(Path(args.env_file))
    for warning in warnings:
        print(f"CẢNH BÁO: {warning}")
    if problems:
        print("CẤU HÌNH CHƯA AN TOÀN:", file=sys.stderr)
        for problem in problems:
            print(f"- {problem}", file=sys.stderr)
        return 1
    print("Cấu hình production hợp lệ.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
