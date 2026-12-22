"""Security configuration helpers shared by the API, tests and deploy checks.

Kept dependency-free so it can be imported without Flask, models or network.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import os
import re
import time
from pathlib import Path
from typing import Iterable, Mapping, Optional


DEFAULT_TRUSTED_PROXIES = "127.0.0.1,::1"
MODEL_ID_RE = re.compile(r"^[A-Za-z0-9@][A-Za-z0-9@._:/\-]{0,127}$")
AUDIO_EXTENSIONS = {".wav", ".mp3", ".ogg", ".m4a"}
PLACEHOLDER_JWT_SECRETS = {
    "",
    "generate-a-long-random-secret-for-production",
    "your-secret-key-change-in-production",
    "replace_with_a_long_random_secret",
    "secret",
    "changeme",
}
WEAK_ADMIN_PASSWORDS = {
    "",
    "admin123",
    "admin1234",
    "password123",
    "changeme",
    "replace_me",
    "replace-with-a-strong-password",
}
USER_SCOPED_FILENAME_RE = re.compile(r"[^\w-]+", re.UNICODE)


def parse_bool(value, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "on"}


def is_production(env: Optional[Mapping[str, str]] = None) -> bool:
    env = os.environ if env is None else env
    return str(env.get("APP_ENV", "development")).strip().lower() == "production"


def is_acceptable_jwt_secret(secret: str) -> bool:
    value = str(secret or "").strip()
    lowered = value.lower()
    if len(value) < 32 or lowered in PLACEHOLDER_JWT_SECRETS:
        return False
    if any(marker in lowered for marker in ("replace_with", "generate-a-long", "change-in-production")):
        return False
    # Reject low-entropy strings such as "aaaaaaaa...".
    if len(set(value)) < 8:
        return False
    return True


def is_strong_admin_password(password: str) -> bool:
    value = str(password or "")
    lowered = value.strip().lower()
    if lowered in WEAK_ADMIN_PASSWORDS or len(value) < 12:
        return False
    if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
        return False
    if any(marker in lowered for marker in ("replace", "change_me", "changeme", "your_")):
        return False
    if len(set(value)) < 4:
        return False
    return True


def production_problems(env: Optional[Mapping[str, str]] = None) -> list[str]:
    """Return a list of unsafe/missing settings when APP_ENV=production."""
    env = os.environ if env is None else env
    if not is_production(env):
        return []

    problems: list[str] = []
    if parse_bool(env.get("FLASK_DEBUG"), False):
        problems.append("FLASK_DEBUG phải là false trong production.")

    if not is_acceptable_jwt_secret(env.get("JWT_SECRET_KEY", "")):
        problems.append("JWT_SECRET_KEY phải là chuỗi bí mật ngẫu nhiên tối thiểu 32 ký tự (không dùng giá trị mẫu).")

    origins = [item.strip() for item in str(env.get("CORS_ALLOWED_ORIGINS", "")).split(",") if item.strip()]
    if not origins:
        problems.append("CORS_ALLOWED_ORIGINS phải liệt kê origin frontend cụ thể (không để trống).")
    for origin in origins:
        if "*" in origin:
            problems.append("CORS_ALLOWED_ORIGINS không được chứa '*': hãy đặt đúng domain HTTPS của frontend.")
        elif not (origin.startswith("https://") or origin.startswith("http://localhost") or origin.startswith("http://127.0.0.1")):
            problems.append(f"CORS origin không hợp lệ trong production (cần https://...): {origin}")
        elif not origin.split("://", 1)[1].split("/", 1)[0]:
            problems.append(f"CORS origin thiếu host: {origin}")

    if not is_strong_admin_password(env.get("ADMIN_INITIAL_PASSWORD", "")):
        problems.append("ADMIN_INITIAL_PASSWORD phải tối thiểu 12 ký tự, có chữ và số, không dùng giá trị mặc định.")

    if parse_bool(env.get("ENABLE_DEMO_BILLING"), False):
        problems.append("ENABLE_DEMO_BILLING phải là false trong production; các endpoint nạp tiền giả mô phỏng bị khóa.")

    if parse_bool(env.get("PUBLIC_REGISTRATION_ENABLED"), False):
        problems.append(
            "PUBLIC_REGISTRATION_ENABLED phải là false trong production (mặc định đã tắt); "
            "quản trị viên tạo tài khoản nội bộ thay vì mở đăng ký công khai."
        )

    api_host = str(env.get("API_HOST", "127.0.0.1")).strip() or "127.0.0.1"
    if api_host not in {"127.0.0.1", "localhost", "::1"}:
        problems.append("API_HOST phải là loopback (127.0.0.1) khi chạy sau cloudflared/tunnel; không mở trực tiếp cổng API ra Internet.")

    public_base = str(env.get("PUBLIC_API_BASE_URL", "")).strip()
    if public_base and not public_base.startswith("https://"):
        problems.append("PUBLIC_API_BASE_URL phải là URL HTTPS công khai (hoặc để trống để tự suy ra từ request).")

    return problems


def _parse_networks(values: Iterable[str]):
    networks = []
    for item in values:
        value = str(item or "").strip()
        if not value:
            continue
        try:
            networks.append(ipaddress.ip_network(value, strict=False))
        except ValueError:
            continue
    return networks


def trusted_proxy_networks(env: Optional[Mapping[str, str]] = None):
    env = os.environ if env is None else env
    raw = env.get("TRUSTED_PROXY_IPS", DEFAULT_TRUSTED_PROXIES)
    return _parse_networks(str(raw).split(","))


def _is_trusted_ip(value: str, networks) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    return any(address in network for network in networks)


def resolve_client_ip(
    remote_addr: Optional[str],
    forwarded_for: Optional[str],
    trusted_proxies: Optional[Iterable] = None,
    env: Optional[Mapping[str, str]] = None,
    direct_client_ip: Optional[str] = None,
) -> str:
    """Resolve the client IP without trusting headers from arbitrary peers.

    Only requests coming from a loopback/configured reverse proxy may use
    ``CF-Connecting-IP`` or ``X-Forwarded-For``. Cloudflare overwrites the
    former at its edge and cloudflared forwards it to localhost; if present it
    is the most reliable value. Otherwise the right-most non-proxy address in
    ``X-Forwarded-For`` is selected.
    """
    remote = str(remote_addr or "").strip()
    networks = list(trusted_proxies) if trusted_proxies is not None else trusted_proxy_networks(env)
    if not remote:
        return "unknown"
    if not _is_trusted_ip(remote, networks):
        return remote

    direct = str(direct_client_ip or "").strip()
    if direct:
        try:
            ipaddress.ip_address(direct)
            return direct
        except ValueError:
            pass

    if not forwarded_for:
        return remote

    candidates = [part.strip() for part in str(forwarded_for).split(",") if part.strip()]
    for candidate in reversed(candidates):
        try:
            ipaddress.ip_address(candidate)
        except ValueError:
            continue
        if not _is_trusted_ip(candidate, networks):
            return candidate
    # Every hop is a trusted proxy; return the right-most valid address.
    for candidate in reversed(candidates):
        try:
            ipaddress.ip_address(candidate)
            return candidate
        except ValueError:
            continue
    return remote


def is_valid_model_id(value: str) -> bool:
    return bool(MODEL_ID_RE.fullmatch(str(value or "").strip()))


def sign_audio_filename(secret: str, filename: str, expires_at: int) -> str:
    message = f"{filename}\n{int(expires_at)}".encode("utf-8")
    return hmac.new(str(secret).encode("utf-8"), message, hashlib.sha256).hexdigest()


def verify_audio_signature(
    secret: str,
    filename: str,
    expires_at,
    signature: str,
    now: Optional[float] = None,
) -> bool:
    try:
        exp = int(expires_at)
    except (TypeError, ValueError):
        return False
    current = time.time() if now is None else now
    if exp < int(current):
        return False
    expected = sign_audio_filename(secret, filename, exp)
    return hmac.compare_digest(str(signature or ""), expected)


def is_safe_document_name(filename: str) -> bool:
    value = str(filename or "")
    if not value or len(value) > 200 or "\x00" in value:
        return False
    if value in {".", ".."} or "/" in value or "\\" in value:
        return False
    return Path(value).name == value


def build_scoped_filename(filename: str, user_email: str, allowed_extensions=None) -> Optional[str]:
    """Return a single safe filename scoped to the owning user.

    Preserves the existing ``__<owner-hash>`` convention used by stored
    documents, while stripping directories and unsafe characters.
    """
    raw = str(filename or "").replace("\\", "/")
    name = raw.rsplit("/", 1)[-1].strip()
    if not name or name in {".", ".."}:
        return None
    path = Path(name)
    suffix = path.suffix.lower()
    stem = path.stem if suffix else path.name
    if allowed_extensions is not None and suffix not in allowed_extensions:
        return None
    safe_stem = USER_SCOPED_FILENAME_RE.sub("_", stem).strip("._-") or "document"
    safe_stem = safe_stem[:80]
    owner_hash = hashlib.sha256(str(user_email or "").strip().lower().encode("utf-8")).hexdigest()[:10]
    if safe_stem.endswith(f"__{owner_hash}"):
        return f"{safe_stem}{suffix}"
    return f"{safe_stem}__{owner_hash}{suffix}"


def is_valid_device_id(value: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", str(value or "").strip()))
