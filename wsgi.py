#!/usr/bin/env python3
"""Production WSGI entrypoint for Xiaozhi API (Termux / low-memory hosts).

Uses Waitress (pure Python, no root, no systemd) instead of Flask's development
server. The service manager in ``deploy/termux/xiaozhi.sh`` starts this file.

    .venv/bin/python wsgi.py

Environment:
    API_HOST   bind address (production requires loopback: 127.0.0.1)
    API_PORT   listen port (default 5000)
    API_THREADS  waitress worker threads (default 8)
    WAITRESS_CHANNEL_TIMEOUT  seconds before an idle request is dropped (default 600,
                              large rebuilds/LLM calls can take minutes)
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api_server import IS_PRODUCTION, app  # noqa: E402


def main() -> int:
    try:
        from waitress import serve
    except ImportError:
        print(
            "Thiếu waitress. Hãy chạy: pip install -r requirements-termux.txt",
            file=sys.stderr,
        )
        return 2

    host = os.getenv("API_HOST", "127.0.0.1").strip() or "127.0.0.1"
    try:
        port = int(os.getenv("API_PORT", "5000"))
        threads = max(2, int(os.getenv("API_THREADS", "8")))
        channel_timeout = max(30, int(os.getenv("WAITRESS_CHANNEL_TIMEOUT", "600")))
    except ValueError:
        print("API_PORT / API_THREADS / WAITRESS_CHANNEL_TIMEOUT phải là số nguyên.", file=sys.stderr)
        return 2

    if not (1 <= port <= 65535):
        print("API_PORT không hợp lệ.", file=sys.stderr)
        return 2

    loopback = {"127.0.0.1", "localhost", "::1"}
    if IS_PRODUCTION and host not in loopback:
        print("API_HOST phải là loopback (127.0.0.1) trong production.", file=sys.stderr)
        return 2

    print(
        f"Xiaozhi API (waitress) nghe http://{host}:{port} "
        f"(threads={threads}, production={IS_PRODUCTION})",
        flush=True,
    )
    # Loopback bind means only local cloudflared/proxy can connect. Keep the
    # forwarded headers so the app can resolve the real client IP and HTTPS
    # scheme from its own trusted-proxy allow-list (security_config.py).
    serve(
        app,
        host=host,
        port=port,
        threads=threads,
        ident="Xiaozhi",
        channel_timeout=channel_timeout,
        clear_untrusted_proxy_headers=False,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
