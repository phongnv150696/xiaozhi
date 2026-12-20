# Local auth security

The Flask API now uses local authentication backed by SQLite.

## Files

- `xiaozhi_auth.sqlite3`: users and refresh sessions
- `.secrets/jwt_secret`: auto-generated JWT signing secret when `JWT_SECRET_KEY` is not set

Back up both files for production deployments.

## Environment

```env
JWT_SECRET_KEY=generate-a-long-random-secret-for-production
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=30
LOGIN_RATE_LIMIT_WINDOW_SECONDS=900
LOGIN_RATE_LIMIT_MAX_ATTEMPTS=5
```

If `JWT_SECRET_KEY` is missing, the server creates a stable random secret in `.secrets/jwt_secret`.

## Auth behavior

- Passwords are stored with Werkzeug password hashing, never plain text.
- Access JWTs are short-lived.
- Refresh tokens are random, stored server-side as SHA-256 hashes, and rotated on refresh.
- Password changes revoke existing refresh sessions.
- Login attempts are rate-limited by IP address and email.

## Production notes

- Put the API behind HTTPS before using it over a network.
- Keep `.secrets/jwt_secret` private.
- Back up `xiaozhi_auth.sqlite3`.
- For multi-server deployments, replace SQLite with Postgres/MySQL and use shared rate limiting such as Redis.
