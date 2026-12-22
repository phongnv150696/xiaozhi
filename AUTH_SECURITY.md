# Local auth & security

The Flask API uses local authentication backed by SQLite and must run behind a
loopback-only WSGI server (Waitress) plus an HTTPS tunnel with access control on
Termux. See [TERMUX.md](TERMUX.md) for deployment steps.

## Files

- `xiaozhi_auth.sqlite3` — users and refresh sessions
- `.secrets/jwt_secret` — auto-generated JWT signing secret in development when
  `JWT_SECRET_KEY` is not set (in production `JWT_SECRET_KEY` is mandatory)
- `.env` — secrets/configuration, permissions `600`, never committed
- `registered_devices.json`, `document_owners.json`, `billing_state.json`,
  `admin_console_data.json`, `lookup_search_history.json`,
  `lookup_vector_sync_state.json` — runtime state; keep private and back up

## Environment (production)

```env
APP_ENV=production
API_HOST=127.0.0.1
FLASK_DEBUG=false
JWT_SECRET_KEY=<random >= 32 chars>
CORS_ALLOWED_ORIGINS=https://xiaozhi.example.com
PUBLIC_REGISTRATION_ENABLED=false
ENABLE_DEMO_BILLING=false
ADMIN_INITIAL_PASSWORD=<strong >= 12 chars with letters + digits>
PUBLIC_API_BASE_URL=https://xiaozhi.example.com
TRUSTED_PROXY_IPS=127.0.0.1,::1
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=30
LOGIN_RATE_LIMIT_WINDOW_SECONDS=900
LOGIN_RATE_LIMIT_MAX_ATTEMPTS=5
AUDIO_URL_TTL_SECONDS=3600
```

Use `.venv/bin/python deploy/termux/generate_env.py` to generate a safe `.env`
and `.venv/bin/python deploy/termux/check_env.py` to validate it. Production
startup fails fast if any of the following is unsafe: debug enabled, weak or
placeholder JWT secret, wildcard/invalid CORS origin, weak admin password,
demo billing enabled, public registration enabled, non-loopback `API_HOST`, or
non-HTTPS `PUBLIC_API_BASE_URL`.

## Auth behavior

- Passwords are stored with Werkzeug password hashing, never plain text.
- Access JWTs are short-lived, HS256, with issuer `xiaozhi-api`.
- Refresh tokens are random, stored server-side as SHA-256 hashes, and rotated on refresh.
- Password changes and `deploy/reset_admin_password.py` revoke existing refresh sessions.
- Login/register attempts are rate-limited by resolved client IP and email.
- `CF-Connecting-IP` / `X-Forwarded-For` are only trusted when the direct peer is
  in `TRUSTED_PROXY_IPS` (default loopback). Untrusted clients cannot spoof an IP.
- Pending/blocked non-admin accounts are rejected; admin-only endpoints manage
  RAG rebuild/sync, dashboard/logs, settings, devices and hardware status.
- Demo billing endpoints (`topup`, `payments/create`, `mock-ipn`) are disabled
  unless `ENABLE_DEMO_BILLING=true` is explicitly set in development/testing.
- Upload/delete paths are validated and scoped to the owner; document access is
  checked against ownership (admin can manage all).
- Audio list/play is served by the main API: list requires a Bearer token, play
  requires a short-lived HMAC signature (`exp`, `sig`) generated with the JWT
  secret. The legacy `audio_server.py` on port 5002 is local-only and must not be
  exposed through a tunnel.
- A security middleware adds headers/CSP/no-store, blocks common probe paths
  (`.env`, `.git`, `.secrets`, WordPress/PHP probes, path traversal) and bans
  repeat offenders temporarily.

## Admin password recovery

```bash
.venv/bin/python deploy/reset_admin_password.py --generate   # print once
# or hidden prompt:
.venv/bin/python deploy/reset_admin_password.py
bash deploy/termux/xiaozhi.sh restart
```

The script validates password strength, never accepts a password on the command
line, never writes plaintext to disk, and updates `xiaozhi_auth.sqlite3`
directly. Old `admin123` credentials are refused at production startup; also set
a strong `ADMIN_INITIAL_PASSWORD` for fresh databases.

## Backups and deployment notes

- Back up with `bash deploy/termux/xiaozhi.sh backup` (SQLite backup API +
  `PRAGMA quick_check`); never copy live WAL/SHM files as a backup.
- Keep `.env` and `.secrets/` out of Git and out of any static webroot. Do not
  include them in backups unless using `--include-secrets` and storing the zip
  with the same care as a password.
- Termux has no root/systemd/UFW/fail2ban by default. Security relies on
  loopback binds, no inbound ports, Cloudflare Access/WAF or an equivalent tunnel
  policy, application auth/rate limits, key-only SSH on a private network (if
  enabled), and least-privilege file permissions (`600`/`700`).
- For multi-server deployments, replace SQLite with Postgres/MySQL and use shared
  rate limiting such as Redis bound to localhost/private network.
