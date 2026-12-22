#!/usr/bin/env python3
"""Safely reset the local Xiaozhi admin password (Termux / offline recovery).

Usage examples:
  python deploy/reset_admin_password.py                 # prompt twice (hidden)
  python deploy/reset_admin_password.py --generate      # generate & print once
  printf '%s\n' "$NEW_PASSWORD" | python deploy/reset_admin_password.py --password-stdin
  python deploy/reset_admin_password.py --root /path/to/app

The script updates ``xiaozhi_auth.sqlite3`` directly, revokes existing refresh
sessions for that account, and never writes the password to disk in plain text.
Passwords supplied on the command line are intentionally NOT accepted.
"""
from __future__ import annotations

import argparse
import getpass
import secrets
import sqlite3
import string
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from security_config import is_strong_admin_password  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402

DEFAULT_EMAIL = "admin@xiaozhi.local"


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _generate_password(length: int = 24) -> str:
    alphabet = string.ascii_letters + string.digits + "!@#%+-_"
    while True:
        candidate = "".join(secrets.choice(alphabet) for _ in range(length))
        if is_strong_admin_password(candidate):
            return candidate


def _read_password(generate: bool, from_stdin: bool) -> tuple[str, bool]:
    if generate:
        return _generate_password(), True
    if from_stdin:
        value = sys.stdin.readline().rstrip("\r\n")
        if not value:
            raise ValueError("Không nhận được mật khẩu từ stdin.")
        return value, False
    if not sys.stdin.isatty():
        raise ValueError("Không có terminal tương tác. Dùng --generate hoặc --password-stdin.")
    first = getpass.getpass("Mật khẩu admin mới: ")
    second = getpass.getpass("Nhập lại mật khẩu: ")
    if first != second:
        raise ValueError("Hai lần nhập mật khẩu không khớp.")
    return first, False


def reset_password(root: Path, email: str, password: str) -> str:
    if not is_strong_admin_password(password):
        raise ValueError(
            "Mật khẩu quá yếu: cần tối thiểu 12 ký tự, có chữ cái và chữ số, "
            "không dùng giá trị mặc định."
        )
    db_path = (root / "xiaozhi_auth.sqlite3").resolve()
    if not db_path.is_file():
        raise FileNotFoundError(
            f"Không tìm thấy database xác thực: {db_path}. "
            "Hãy khởi động backend một lần để tạo DB trước khi reset."
        )

    normalized_email = email.strip().lower()
    password_hash = generate_password_hash(password)
    now = _now_iso()

    conn = sqlite3.connect(db_path)
    try:
        conn.row_factory = sqlite3.Row
        table = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='users'"
        ).fetchone()
        if not table:
            raise RuntimeError("Database chưa có bảng users. Hãy khởi động backend một lần trước.")
        exists = conn.execute(
            "SELECT id, role FROM users WHERE email = ?", (normalized_email,)
        ).fetchone()
        if exists:
            conn.execute(
                "UPDATE users SET password_hash = ?, role = 'admin', status = 'active', updated_at = ? WHERE email = ?",
                (password_hash, now, normalized_email),
            )
            action = "updated"
        else:
            import uuid

            conn.execute(
                "INSERT INTO users (id, email, password_hash, full_name, role, status, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, 'admin', 'active', ?, ?)",
                (str(uuid.uuid4()), normalized_email, password_hash, "Admin User", now, now),
            )
            action = "created"
        conn.execute(
            "UPDATE refresh_sessions SET revoked_at = ? WHERE user_email = ? AND revoked_at IS NULL",
            (now, normalized_email),
        )
        conn.commit()
    finally:
        conn.close()

    try:
        db_path.chmod(0o600)
    except OSError:
        pass
    return action


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=str(ROOT), help="Thư mục gốc ứng dụng chứa xiaozhi_auth.sqlite3")
    parser.add_argument("--email", default=DEFAULT_EMAIL, help="Tài khoản cần reset (mặc định admin@xiaozhi.local)")
    parser.add_argument("--generate", action="store_true", help="Sinh mật khẩu mạnh ngẫu nhiên và in ra một lần")
    parser.add_argument("--password-stdin", action="store_true", help="Đọc mật khẩu từ stdin (dùng cho script/1Password)")
    args = parser.parse_args(argv)

    try:
        password, generated = _read_password(args.generate, args.password_stdin)
        action = reset_password(Path(args.root), args.email, password)
    except Exception as exc:  # noqa: BLE001
        print(f"LỖI: {exc}", file=sys.stderr)
        return 1

    print(f"Đã {action} tài khoản admin {args.email.strip().lower()} và thu hồi toàn bộ refresh token cũ.")
    if generated:
        print("Mật khẩu mới (chỉ hiển thị một lần, hãy lưu vào trình quản lý mật khẩu):")
        print(password)
    print("Sau khi reset, khởi động lại backend/restart dịch vụ Termux rồi đăng nhập lại.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
