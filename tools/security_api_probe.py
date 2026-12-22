#!/usr/bin/env python3
"""Security regression probe executed inside an isolated sandbox copy.

Normally launched by ``tools/test_security.py``; it imports the real
``api_server.py`` from the current working directory (a temporary copy) and
uses Flask's test client so no real database, .env or documents are touched.
"""
from __future__ import annotations

import io
import os
import sys
import time
import urllib.parse
from pathlib import Path

from werkzeug.security import generate_password_hash

sys.path.insert(0, os.getcwd())

import api_server as srv  # noqa: E402
from security_config import sign_audio_filename  # noqa: E402

WAV_BYTES = b"RIFF\x24\x00\x00\x00WAVEfmt \x10\x00\x00\x00\x01\x00\x01\x00\x44\xac\x00\x00\x88\x58\x01\x00\x02\x00\x10\x00data\x00\x00\x00\x00"
FAILURES: list[str] = []


def check(name: str, condition: bool, detail: str = "") -> None:
    print(f"[{'PASS' if condition else 'FAIL'}] {name}" + (f" -- {detail}" if detail and not condition else ""))
    if not condition:
        FAILURES.append(name)


def body_of(response) -> dict:
    data = response.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def bearer(email: str) -> dict:
    row = srv._get_user_by_email(email)
    assert row is not None, f"missing user {email}"
    return {"Authorization": "Bearer " + srv._create_access_token(dict(row))}


def main() -> int:
    cwd = Path.cwd()
    datahoc = cwd / "data" / "datahoc"
    audio_dir = cwd / "data" / "audio_templates"
    datahoc.mkdir(parents=True, exist_ok=True)
    audio_dir.mkdir(parents=True, exist_ok=True)
    (audio_dir / "test_tone.wav").write_bytes(WAV_BYTES)
    unicode_name = "Bài hát thử.wav"
    percent_name = "a%20b.wav"
    (audio_dir / unicode_name).write_bytes(WAV_BYTES)
    (audio_dir / percent_name).write_bytes(WAV_BYTES)

    client = srv.app.test_client()

    # Seed a normal active user in the sandbox auth DB.
    now = srv._iso(srv._utcnow())
    with srv._auth_db() as conn:
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, full_name, role, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "test-user-id",
                "user@test.local",
                generate_password_hash("UserPass12345!"),
                "Normal User",
                "user",
                "active",
                now,
                now,
            ),
        )

    admin = bearer("admin@xiaozhi.local")
    user = bearer("user@test.local")

    # Health and security headers
    health = client.get("/api/health")
    check("GET /api/health = 200", health.status_code == 200, f"status={health.status_code}")
    check(
        "Security headers present on API responses",
        health.headers.get("X-Content-Type-Options") == "nosniff"
        and health.headers.get("X-Frame-Options") == "DENY"
        and "no-store" in (health.headers.get("Cache-Control") or ""),
        str(dict(health.headers)),
    )

    # Public registration is disabled in production mode/config
    reg = client.post(
        "/api/auth/register",
        json={"email": "new@test.local", "password": "NewUserPass12345!", "full_name": "New"},
    )
    check(
        "Public registration rejected with 403 PUBLIC_REGISTRATION_DISABLED",
        reg.status_code == 403 and body_of(reg).get("error") == "PUBLIC_REGISTRATION_DISABLED",
        f"status={reg.status_code} body={body_of(reg)}",
    )

    # Demo billing locked by default
    topup = client.post("/api/billing/topup", headers=admin, json={"package_id": "starter"})
    check(
        "POST /api/billing/topup = 403 DEMO_BILLING_DISABLED",
        topup.status_code == 403 and body_of(topup).get("error") == "DEMO_BILLING_DISABLED",
        f"status={topup.status_code} body={body_of(topup)}",
    )
    pay = client.post(
        "/api/billing/payments/create",
        headers=admin,
        json={"package_id": "starter", "gateway": "vnpay"},
    )
    check(
        "POST /api/billing/payments/create = 403 DEMO_BILLING_DISABLED",
        pay.status_code == 403 and body_of(pay).get("error") == "DEMO_BILLING_DISABLED",
        f"status={pay.status_code} body={body_of(pay)}",
    )
    ipn = client.post(
        "/api/billing/payments/mock-ipn",
        headers=admin,
        json={"order_id": "x", "signature": "bad"},
    )
    check(
        "POST /api/billing/payments/mock-ipn = 403 DEMO_BILLING_DISABLED",
        ipn.status_code == 403 and body_of(ipn).get("error") == "DEMO_BILLING_DISABLED",
        f"status={ipn.status_code} body={body_of(ipn)}",
    )

    # Non-admin user must not reach admin-only endpoints
    admin_only = [
        ("POST", "/api/vector/rebuild", {}),
        ("POST", "/api/vector/sync", {}),
        ("GET", "/api/admin/dashboard", None),
        ("GET", "/api/admin/logs", None),
        ("POST", "/api/settings/rag-mode", {"rag_mode": False}),
        ("POST", "/api/settings/tts-voice", {"voice": "hcm-diemmy"}),
        ("POST", "/api/devices/register", {"device_id": "esp32-01", "ip_address": "127.0.0.1"}),
        ("GET", "/api/hardware/status", None),
    ]
    for method, path, payload in admin_only:
        response = client.open(path, method=method, headers=user, json=payload)
        check(
            f"Non-admin {method} {path} = 403",
            response.status_code == 403,
            f"status={response.status_code} body={body_of(response)}",
        )

    # Normal user can still read status with a valid token (sanity)
    status_resp = client.get("/api/vector/status", headers=user)
    check("Non-admin GET /api/vector/status = 200", status_resp.status_code == 200, f"status={status_resp.status_code}")

    # Model settings: no raw API key via HTTP, validated model, never switches
    # LLM_PRIMARY away from FreeLLMAPI even for Gemini models.
    env_path = cwd / ".env"
    before_env = env_path.read_text(encoding="utf-8")
    reject_key = client.post(
        "/api/settings/model",
        headers=admin,
        json={"model": "auto", "api_key": "sk-should-never-be-written"},
    )
    check(
        "POST /api/settings/model rejects api_key (400 API_KEY_NOT_ACCEPTED)",
        reject_key.status_code == 400 and body_of(reject_key).get("error") == "API_KEY_NOT_ACCEPTED",
        f"status={reject_key.status_code} body={body_of(reject_key)}",
    )
    reject_bad = client.post(
        "/api/settings/model",
        headers=admin,
        json={"model": "auto\nFREELLMAPI_KEY=evil"},
    )
    check(
        "POST /api/settings/model rejects invalid model ids",
        reject_bad.status_code == 400,
        f"status={reject_bad.status_code}",
    )
    user_model = client.post("/api/settings/model", headers=user, json={"model": "auto"})
    check(
        "Non-admin model change is scoped to user and returns 200",
        user_model.status_code == 200
        and body_of(user_model).get("scope") == "user"
        and body_of(user_model).get("provider") == "freellmapi"
        and env_path.read_text(encoding="utf-8") == before_env,
        f"status={user_model.status_code} body={body_of(user_model)}",
    )
    admin_model = client.post(
        "/api/settings/model",
        headers=admin,
        json={"model": "google/gemini-2.5-flash"},
    )
    env_after = env_path.read_text(encoding="utf-8")
    check(
        "Admin Gemini model stays on FreeLLMAPI and does not write API keys",
        admin_model.status_code == 200
        and body_of(admin_model).get("provider") == "freellmapi"
        and "LLM_PRIMARY=freellmapi" in env_after
        and "LLM_PRIMARY=gemini" not in env_after
        and "FREELLMAPI_MODEL=google/gemini-2.5-flash" in env_after
        and "sk-should-never-be-written" not in env_after
        and "evil" not in env_after,
        f"status={admin_model.status_code} env={env_after!r}",
    )

    # Signed audio delivery
    unauth_audio = client.get("/api/audio/list")
    check("GET /api/audio/list without token = 401", unauth_audio.status_code == 401, f"status={unauth_audio.status_code}")

    audio_list = client.get(
        "/api/audio/list",
        headers={**admin, "X-Forwarded-Proto": "https"},
    )
    audio_body = body_of(audio_list)
    files = audio_body.get("files") or []
    tone = next((item for item in files if item.get("filename") == "test_tone.wav"), None)
    check(
        "GET /api/audio/list with token returns signed HTTPS URL",
        audio_list.status_code == 200
        and tone is not None
        and str(tone.get("url", "")).startswith("https://")
        and "sig=" in str(tone.get("url", ""))
        and "exp=" in str(tone.get("url", "")),
        f"status={audio_list.status_code} body={audio_body}",
    )

    if tone is not None:
        url = str(tone["url"])
        parts = urllib.parse.urlsplit(url)
        play_path = parts.path + "?" + parts.query
        played = client.get(play_path)
        check(
            "Signed audio URL plays the file without Bearer token",
            played.status_code == 200 and played.data == WAV_BYTES,
            f"status={played.status_code} len={len(played.data)}",
        )
        query = urllib.parse.parse_qs(parts.query)
        sig = (query.get("sig") or [""])[0]
        exp = (query.get("exp") or [""])[0]
        tampered_sig = ("0" if sig[:1] != "0" else "1") + sig[1:]
        tampered = client.get(
            parts.path + "?" + urllib.parse.urlencode({"exp": exp, "sig": tampered_sig})
        )
        check("Tampered audio signature = 403", tampered.status_code == 403, f"status={tampered.status_code}")
        missing_sig = client.get(parts.path)
        check("Unsigned audio URL = 403", missing_sig.status_code == 403, f"status={missing_sig.status_code}")
        expired_exp = int(time.time()) - 30
        expired_sig = sign_audio_filename(srv.app.config["SECRET_KEY"], "test_tone.wav", expired_exp)
        expired = client.get(
            f"/api/audio/play/test_tone.wav?exp={expired_exp}&sig={expired_sig}"
        )
        check("Expired audio signature = 403", expired.status_code == 403, f"status={expired.status_code}")
        wrong_name_sig = sign_audio_filename(srv.app.config["SECRET_KEY"], "other.wav", int(exp))
        wrong_name = client.get(
            parts.path + "?" + urllib.parse.urlencode({"exp": exp, "sig": wrong_name_sig})
        )
        check("Audio signature bound to filename = 403", wrong_name.status_code == 403, f"status={wrong_name.status_code}")

    traversal_audio = client.get("/api/audio/play/..%2F.env")
    check(
        "Audio path traversal is blocked",
        traversal_audio.status_code in (400, 403, 404),
        f"status={traversal_audio.status_code}",
    )

    # Unicode, spaces and literal percent sequences must survive exactly one
    # URL decode: the signed filename is bound to the real file name.
    for special_name in (unicode_name, percent_name):
        special_entry = next((item for item in files if item.get("filename") == special_name), None)
        check(
            f"Audio list includes special filename {special_name!r}",
            special_entry is not None,
            f"files={[item.get('filename') for item in files]}",
        )
        if special_entry is not None:
            parts = urllib.parse.urlsplit(str(special_entry["url"]))
            special_play = client.get(parts.path + "?" + parts.query)
            check(
                f"Signed URL for special filename {special_name!r} plays correctly",
                special_play.status_code == 200 and special_play.data == WAV_BYTES,
                f"status={special_play.status_code} path={parts.path}",
            )

    missing_exp = int(time.time()) + 300
    missing_sig = sign_audio_filename(srv.app.config["SECRET_KEY"], "not-there.wav", missing_exp)
    signed_missing = client.get(f"/api/audio/play/not-there.wav?exp={missing_exp}&sig={missing_sig}")
    check(
        "Signed URL for a missing audio file = 404",
        signed_missing.status_code == 404,
        f"status={signed_missing.status_code}",
    )
    unsigned_missing = client.get("/api/audio/play/not-there.wav")
    check(
        "Unsigned URL for an unknown audio file = 403 (no filename enumeration)",
        unsigned_missing.status_code == 403,
        f"status={unsigned_missing.status_code}",
    )

    # Upload/delete path traversal and ownership
    marker = "pwn_traversal_marker.wav"
    upload = client.post(
        "/api/documents/upload",
        headers=admin,
        data={"file": (io.BytesIO(b"RIFF-test"), "../../" + marker)},
        content_type="multipart/form-data",
    )
    upload_body = body_of(upload)
    stored_name = str(upload_body.get("indexed_filename") or "")
    check(
        "Upload filename traversal is sanitized into data/datahoc",
        upload.status_code == 200
        and stored_name.endswith(".wav")
        and "/" not in stored_name
        and "\\" not in stored_name
        and ".." not in stored_name
        and (datahoc / stored_name).is_file()
        and not (cwd.parent / marker).exists()
        and not (cwd / marker).exists(),
        f"status={upload.status_code} body={upload_body} stored={stored_name!r}",
    )
    if stored_name:
        user_delete = client.delete(f"/api/documents/{urllib.parse.quote(stored_name)}", headers=user)
        check(
            "Non-owner cannot delete another user's document (403)",
            user_delete.status_code == 403 and (datahoc / stored_name).is_file(),
            f"status={user_delete.status_code} body={body_of(user_delete)}",
        )
        bad_delete = client.delete("/api/documents/..%2F..%2F.env", headers=admin)
        check(
            "Delete path traversal is blocked",
            bad_delete.status_code in (400, 404),
            f"status={bad_delete.status_code}",
        )
        admin_delete = client.delete(f"/api/documents/{urllib.parse.quote(stored_name)}", headers=admin)
        check(
            "Admin can delete scoped document",
            admin_delete.status_code == 200 and not (datahoc / stored_name).exists(),
            f"status={admin_delete.status_code} body={body_of(admin_delete)}",
        )

    if FAILURES:
        print(f"SECURITY_API_PROBE_FAILED: {len(FAILURES)} failure(s)")
        for item in FAILURES:
            print(f" - {item}")
        return 1
    print("SECURITY_API_PROBE_OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
