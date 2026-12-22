"""Offline security regression tests.

Run: .venv/bin/python -m unittest discover -s tools -p "test_*.py" -v
(network is not required; the API integration probe runs in a temp sandbox
copy of the project and never touches the real .env/database/documents).
"""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from werkzeug.security import check_password_hash

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import security_config as sc  # noqa: E402

DEPLOY_DIR = PROJECT_ROOT / "deploy"


def _load_deploy_module(filename: str, module_name: str):
    path = DEPLOY_DIR / filename
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


generate_env = _load_deploy_module("termux/generate_env.py", "xiaozhi_generate_env")
check_env = _load_deploy_module("termux/check_env.py", "xiaozhi_check_env")
reset_admin = _load_deploy_module("reset_admin_password.py", "xiaozhi_reset_admin")
backup_state = _load_deploy_module("backup_state.py", "xiaozhi_backup_state")


GOOD_PRODUCTION_ENV = {
    "APP_ENV": "production",
    "FLASK_DEBUG": "false",
    "JWT_SECRET_KEY": "Zx9mQ2vR7kL4pN8sT1wY6bC3dF0gH5jK2mP9qS4uV7x",
    "CORS_ALLOWED_ORIGINS": "https://xiaozhi.example.com",
    "ADMIN_INITIAL_PASSWORD": "StrongAdmin12345!",
    "ENABLE_DEMO_BILLING": "false",
    "PUBLIC_REGISTRATION_ENABLED": "false",
    "API_HOST": "127.0.0.1",
    "PUBLIC_API_BASE_URL": "https://api.xiaozhi.example.com",
    "FREELLMAPI_KEY": "fl-test-unified-key-123456",
    "FREELLMAPI_URL": "http://127.0.0.1:3001/v1",
}


def parse_env_text(text: str) -> dict[str, str]:
    values = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        values[key.strip()] = value.strip()
    return values


class SecurityConfigTests(unittest.TestCase):
    def test_good_production_config_passes(self):
        self.assertEqual(sc.production_problems(GOOD_PRODUCTION_ENV), [])

    def test_development_does_not_enforce_production_rules(self):
        env = dict(GOOD_PRODUCTION_ENV, APP_ENV="development", FLASK_DEBUG="true", CORS_ALLOWED_ORIGINS="*")
        self.assertEqual(sc.production_problems(env), [])
        self.assertFalse(sc.is_production(env))

    def test_each_unsafe_production_setting_is_reported(self):
        cases = {
            "FLASK_DEBUG": ("true", "FLASK_DEBUG"),
            "JWT_SECRET_KEY": ("short-or-placeholder", "JWT_SECRET_KEY"),
            "CORS_ALLOWED_ORIGINS": ("*", "CORS"),
            "ADMIN_INITIAL_PASSWORD": ("admin123", "ADMIN_INITIAL_PASSWORD"),
            "ENABLE_DEMO_BILLING": ("true", "ENABLE_DEMO_BILLING"),
            "API_HOST": ("0.0.0.0", "API_HOST"),
            "PUBLIC_API_BASE_URL": ("http://insecure.example.com", "PUBLIC_API_BASE_URL"),
        }
        for key, (value, expected_marker) in cases.items():
            with self.subTest(key=key):
                env = dict(GOOD_PRODUCTION_ENV, **{key: value})
                problems = sc.production_problems(env)
                self.assertTrue(
                    any(expected_marker in problem for problem in problems),
                    f"expected {expected_marker!r} in {problems!r}",
                )

    def test_additional_bad_values(self):
        for origin in ["", "http://example.com", "https://*,http://x", "https://*", "https://"]:
            env = dict(GOOD_PRODUCTION_ENV, CORS_ALLOWED_ORIGINS=origin)
            self.assertTrue(sc.production_problems(env), origin)
        for jwt_value in ["", "a" * 64, "generate-a-long-random-secret-for-production", "x" * 31]:
            env = dict(GOOD_PRODUCTION_ENV, JWT_SECRET_KEY=jwt_value)
            self.assertTrue(sc.production_problems(env), jwt_value[:20])
        for password in ["", "admin123", "abcdefghijkl", "123456789012", "replace_me_12345", "aaaaaaaaaaaa1"]:
            env = dict(GOOD_PRODUCTION_ENV, ADMIN_INITIAL_PASSWORD=password)
            self.assertTrue(sc.production_problems(env), password)
        self.assertEqual(sc.production_problems(dict(GOOD_PRODUCTION_ENV, PUBLIC_API_BASE_URL="")), [])
        # Missing PUBLIC_REGISTRATION_ENABLED defaults to closed; explicit opt-in
        # is allowed because new accounts still require admin approval.
        env = dict(GOOD_PRODUCTION_ENV)
        env.pop("PUBLIC_REGISTRATION_ENABLED")
        self.assertEqual(sc.production_problems(env), [])
        self.assertEqual(
            sc.production_problems(dict(GOOD_PRODUCTION_ENV, PUBLIC_REGISTRATION_ENABLED="true")),
            [],
        )

    def test_password_and_jwt_helpers(self):
        self.assertTrue(sc.is_acceptable_jwt_secret("Zx9mQ2vR7kL4pN8sT1wY6bC3dF0gH5jK"))
        self.assertFalse(sc.is_acceptable_jwt_secret("a" * 64))
        self.assertFalse(sc.is_acceptable_jwt_secret("replace_with_a_long_random_secret_123456"))
        self.assertTrue(sc.is_strong_admin_password("StrongAdmin12345!"))
        self.assertFalse(sc.is_strong_admin_password("aaaaaaaaaaaa1"))
        self.assertFalse(sc.is_strong_admin_password("Admin123"))  # too short

    def test_client_ip_trust_and_spoofing(self):
        # Direct public client cannot spoof headers.
        self.assertEqual(
            sc.resolve_client_ip("203.0.113.9", "1.2.3.4", direct_client_ip="5.6.7.8"),
            "203.0.113.9",
        )
        # Trusted loopback proxy (cloudflared) uses CF-Connecting-IP first.
        self.assertEqual(
            sc.resolve_client_ip("127.0.0.1", "198.51.100.1", direct_client_ip="203.0.113.5"),
            "203.0.113.5",
        )
        self.assertEqual(
            sc.resolve_client_ip("127.0.0.1", "198.51.100.1", direct_client_ip="not-an-ip"),
            "198.51.100.1",
        )
        # Right-most non-trusted hop from X-Forwarded-For is used.
        self.assertEqual(
            sc.resolve_client_ip("127.0.0.1", "10.0.0.5, 203.0.113.7"),
            "203.0.113.7",
        )
        self.assertEqual(
            sc.resolve_client_ip("127.0.0.1", "203.0.113.7, 127.0.0.1, ::1"),
            "203.0.113.7",
        )
        self.assertEqual(sc.resolve_client_ip("::1", "2001:db8::5"), "2001:db8::5")
        self.assertEqual(sc.resolve_client_ip("127.0.0.1", ""), "127.0.0.1")
        # Invalid entries are skipped.
        self.assertEqual(sc.resolve_client_ip("127.0.0.1", "evil, 203.0.113.8"), "203.0.113.8")
        # Custom trusted network.
        env = {"TRUSTED_PROXY_IPS": "10.0.0.0/8"}
        self.assertEqual(
            sc.resolve_client_ip("10.1.2.3", "203.0.113.9", env=env),
            "203.0.113.9",
        )
        self.assertEqual(
            sc.resolve_client_ip("8.8.8.8", "203.0.113.9", env=env),
            "8.8.8.8",
        )
        self.assertEqual(sc.resolve_client_ip("", ""), "unknown")

    def test_audio_signatures(self):
        secret = "unit-test-secret"
        exp = 2_000_000_000
        sig = sc.sign_audio_filename(secret, "bai hat.wav", exp)
        self.assertTrue(sc.verify_audio_signature(secret, "bai hat.wav", exp, sig, now=1_900_000_000))
        self.assertFalse(sc.verify_audio_signature(secret, "other.wav", exp, sig, now=1_900_000_000))
        self.assertFalse(sc.verify_audio_signature(secret, "bai hat.wav", exp, sig[:-1] + "0", now=1_900_000_000))
        self.assertFalse(sc.verify_audio_signature(secret, "bai hat.wav", exp, sig, now=exp + 1))
        self.assertFalse(sc.verify_audio_signature(secret, "bai hat.wav", "abc", sig, now=1_900_000_000))
        self.assertFalse(sc.verify_audio_signature(secret, "bai hat.wav", exp, "", now=1_900_000_000))

    def test_model_ids(self):
        for valid in ["auto", "google/gemini-2.5-flash", "deepseek/deepseek-v3.1:free", "openai/gpt-4o-mini"]:
            self.assertTrue(sc.is_valid_model_id(valid), valid)
        for invalid in ["", "auto\nFREELLMAPI_KEY=x", "has space", "-leading", "a" * 129, "x;rm -rf"]:
            self.assertFalse(sc.is_valid_model_id(invalid), invalid)

    def test_document_names_and_scoped_filename(self):
        for bad in ["", ".", "..", "../x.md", "a/b.md", "a\\b.md", "x\x00y.md", "a" * 201, "/etc/passwd"]:
            self.assertFalse(sc.is_safe_document_name(bad), repr(bad))
        for good in ["notes.md", "Bài hát 1.wav", "a..b.md", "tài-liệu_2026.md"]:
            self.assertTrue(sc.is_safe_document_name(good), good)

        scoped = sc.build_scoped_filename("../../etc/passwd.md", "User@Example.com", {".md"})
        self.assertIsNotNone(scoped)
        self.assertTrue(scoped.endswith(".md"))
        self.assertNotIn("/", scoped)
        self.assertNotIn("\\", scoped)
        self.assertNotIn("..", scoped)
        self.assertIn("__", scoped)
        # Owner hash is case-insensitive and stable; same input is not double-scoped.
        self.assertEqual(scoped, sc.build_scoped_filename("passwd.md", "user@example.com", {".md"}))
        self.assertEqual(scoped, sc.build_scoped_filename(scoped, "user@example.com", {".md"}))
        self.assertIsNone(sc.build_scoped_filename("script.exe", "user@example.com", {".md", ".txt"}))
        self.assertIsNone(sc.build_scoped_filename("../../", "user@example.com", {".md"}))

    def test_device_id(self):
        for valid in ["esp32-01", "xiaozhi_1", "A.b-c_9"]:
            self.assertTrue(sc.is_valid_device_id(valid), valid)
        for invalid in ["", "../x", "a b", "-leading", "a" * 65, "a/b"]:
            self.assertFalse(sc.is_valid_device_id(invalid), invalid)


class GenerateEnvTests(unittest.TestCase):
    def test_render_env_is_safe_and_free_llmapi_only(self):
        text = generate_env.render_env(
            jwt_secret=GOOD_PRODUCTION_ENV["JWT_SECRET_KEY"],
            admin_password=GOOD_PRODUCTION_ENV["ADMIN_INITIAL_PASSWORD"],
            frontend_origin="https://xiaozhi.example.com",
            public_api_base_url="https://api.xiaozhi.example.com",
            local_gateway=True,
        )
        values = parse_env_text(text)
        self.assertEqual(sc.production_problems(values), [])
        self.assertEqual(values["APP_ENV"], "production")
        self.assertEqual(values["API_HOST"], "127.0.0.1")
        self.assertEqual(values["CORS_ALLOWED_ORIGINS"], "https://xiaozhi.example.com")
        self.assertEqual(values["PUBLIC_REGISTRATION_ENABLED"], "false")
        self.assertEqual(values["ENABLE_DEMO_BILLING"], "false")
        self.assertEqual(values["LLM_PRIMARY"], "freellmapi")
        self.assertEqual(values["FREELMAPI_LOCAL_ENABLED"], "true")
        self.assertEqual(values["PUBLIC_API_BASE_URL"], "https://api.xiaozhi.example.com")
        self.assertEqual(values["JWT_SECRET_KEY"], GOOD_PRODUCTION_ENV["JWT_SECRET_KEY"])
        self.assertIn("REPLACE_WITH_FREELLMAPI_UNIFIED_KEY", values["FREELLMAPI_KEY"])

    def test_cli_writes_private_env_and_does_not_overwrite_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / ".env"
            args = [
                "--output", str(output),
                "--frontend-origin", "https://xiaozhi.example.com",
                "--public-api-base-url", "https://api.xiaozhi.example.com",
                "--generate-admin-password",
            ]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(generate_env.main(args), 0)
            self.assertTrue(output.is_file())
            original = output.read_text(encoding="utf-8")
            self.assertEqual(sc.production_problems(parse_env_text(original)), [])

            # Existing .env is preserved unless --force is passed.
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(generate_env.main(args[:2] + ["--frontend-origin", "https://other.example.com", "--generate-admin-password"]), 0)
            self.assertEqual(output.read_text(encoding="utf-8"), original)

            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(generate_env.main(args + ["--force"]), 0)
            self.assertIn("PUBLIC_API_BASE_URL=https://api.xiaozhi.example.com", output.read_text(encoding="utf-8"))

    def test_admin_password_generator(self):
        for _ in range(5):
            self.assertTrue(sc.is_strong_admin_password(generate_env.generate_admin_password()))


class CheckEnvTests(unittest.TestCase):
    def _write_env(self, directory: str, values: dict[str, str]) -> Path:
        path = Path(directory) / ".env"
        path.write_text("\n".join(f"{key}={value}" for key, value in values.items()) + "\n", encoding="utf-8")
        return path

    def test_good_env_passes_and_bad_values_fail(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = self._write_env(tmp, GOOD_PRODUCTION_ENV)
            problems, _warnings = check_env.check(path)
            self.assertEqual(problems, [])

            placeholder = dict(GOOD_PRODUCTION_ENV, FREELLMAPI_KEY="REPLACE_WITH_FREELLMAPI_UNIFIED_KEY")
            problems, _warnings = check_env.check(self._write_env(tmp, placeholder))
            self.assertTrue(any("FREELLMAPI_KEY" in p for p in problems), problems)

            missing_key = dict(GOOD_PRODUCTION_ENV)
            missing_key.pop("FREELLMAPI_KEY")
            problems, _warnings = check_env.check(self._write_env(tmp, missing_key))
            self.assertTrue(any("FREELLMAPI_KEY" in p for p in problems), problems)

            insecure_url = dict(GOOD_PRODUCTION_ENV, PUBLIC_API_BASE_URL="http://api.example.com")
            problems, _warnings = check_env.check(self._write_env(tmp, insecure_url))
            self.assertTrue(any("PUBLIC_API_BASE_URL" in p for p in problems), problems)

            dev = dict(GOOD_PRODUCTION_ENV, APP_ENV="development")
            problems, warnings = check_env.check(self._write_env(tmp, dev))
            self.assertEqual(problems, [])
            self.assertTrue(any("APP_ENV" in w for w in warnings), warnings)

            self.assertTrue(check_env.check(Path(tmp) / "missing.env")[0])


class AdminResetTests(unittest.TestCase):
    @staticmethod
    def _create_auth_db(root: Path) -> Path:
        db_path = root / "xiaozhi_auth.sqlite3"
        con = sqlite3.connect(db_path)
        con.executescript(
            """
            CREATE TABLE users (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                full_name TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT 'user',
                status TEXT NOT NULL DEFAULT 'active',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                last_login_at TEXT
            );
            CREATE TABLE refresh_sessions (
                id TEXT PRIMARY KEY,
                user_email TEXT NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                user_agent TEXT NOT NULL DEFAULT '',
                ip_address TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                revoked_at TEXT,
                FOREIGN KEY(user_email) REFERENCES users(email) ON DELETE CASCADE
            );
            """
        )
        con.commit()
        con.close()
        return db_path

    def test_reset_creates_admin_revokes_sessions_and_rejects_weak(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            db_path = self._create_auth_db(root)
            with self.assertRaises(ValueError):
                reset_admin.reset_password(root, "admin@xiaozhi.local", "admin123")

            action = reset_admin.reset_password(root, "Admin@Xiaozhi.Local", "NewStrongPass12345!")
            self.assertEqual(action, "created")
            con = sqlite3.connect(db_path)
            con.row_factory = sqlite3.Row
            row = con.execute("SELECT * FROM users WHERE email = ?", ("admin@xiaozhi.local",)).fetchone()
            self.assertEqual(row["role"], "admin")
            self.assertEqual(row["status"], "active")
            self.assertTrue(check_password_hash(row["password_hash"], "NewStrongPass12345!"))

            con.execute(
                "INSERT INTO refresh_sessions (id, user_email, token_hash, created_at, expires_at) VALUES (?, ?, ?, ?, ?)",
                ("s1", "admin@xiaozhi.local", "hash1", "2026-01-01T00:00:00Z", "2026-02-01T00:00:00Z"),
            )
            con.commit()
            con.close()

            action = reset_admin.reset_password(root, "admin@xiaozhi.local", "AnotherStrongPass67890!")
            self.assertEqual(action, "updated")
            con = sqlite3.connect(db_path)
            con.row_factory = sqlite3.Row
            row = con.execute("SELECT * FROM users WHERE email = ?", ("admin@xiaozhi.local",)).fetchone()
            self.assertTrue(check_password_hash(row["password_hash"], "AnotherStrongPass67890!"))
            session = con.execute("SELECT revoked_at FROM refresh_sessions WHERE id = 's1'").fetchone()
            self.assertIsNotNone(session["revoked_at"])
            con.close()

        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(FileNotFoundError):
                reset_admin.reset_password(Path(tmp), "admin@xiaozhi.local", "NewStrongPass12345!")


class BackupTests(unittest.TestCase):
    @staticmethod
    def _make_db(path: Path, value: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(path)
        con.execute("CREATE TABLE t (v TEXT)")
        con.execute("INSERT INTO t VALUES (?)", (value,))
        con.commit()
        con.close()

    def _prepare_root(self, root: Path) -> None:
        self._make_db(root / "xiaozhi_auth.sqlite3", "auth")
        self._make_db(root / "rag" / "vectors.sqlite3", "rag")
        self._make_db(root / "freellmapi" / "server" / "data" / "freeapi.db", "gateway")
        (root / ".env").write_text(
            "LIGHT_VECTOR_DB_PATH=rag/vectors.sqlite3\nSECRET=do-not-copy-by-default\n",
            encoding="utf-8",
        )
        (root / "billing_state.json").write_text('{"wallets": {}}', encoding="utf-8")
        (root / "registered_devices.json").write_text("{}", encoding="utf-8")
        docs = root / "data" / "datahoc"
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "doc.md").write_text("# Tài liệu thử nghiệm\nNội dung", encoding="utf-8")
        memory = root / "data" / "tmp"
        memory.mkdir(parents=True, exist_ok=True)
        (memory / "conversation_memory.json").write_text('{"turns": []}', encoding="utf-8")
        audio = root / "data" / "audio_templates"
        audio.mkdir(parents=True, exist_ok=True)
        (audio / "tone.wav").write_bytes(b"RIFF")

    def test_backup_uses_sqlite_api_verifies_and_excludes_secrets_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "app"
            root.mkdir()
            self._prepare_root(root)
            out = Path(tmp) / "backups"

            archive = backup_state.create_backup(root, out, keep=2, include_secrets=False)
            with zipfile.ZipFile(archive) as zf:
                names = set(zf.namelist())
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                self.assertTrue({"databases/auth.sqlite3", "databases/light_rag.sqlite3", "databases/freellmapi.sqlite3"} <= names)
                self.assertTrue({"state/billing_state.json", "state/registered_devices.json", "data/datahoc/doc.md"} <= names)
                self.assertIn("data/tmp/conversation_memory.json", names)
                self.assertNotIn("secrets/.env", names)
                self.assertNotIn("data/audio_templates/tone.wav", names)
                self.assertFalse(manifest["contains_secrets"])
                self.assertTrue(all(db["status"] == "ok" for db in manifest["databases"]))

                extract = Path(tmp) / "extract"
                extract.mkdir()
                (extract / "auth.sqlite3").write_bytes(zf.read("databases/auth.sqlite3"))
                con = sqlite3.connect(extract / "auth.sqlite3")
                self.assertEqual(con.execute("SELECT v FROM t").fetchone()[0], "auth")
                self.assertEqual(con.execute("PRAGMA quick_check").fetchone()[0], "ok")
                con.close()

            archive2 = backup_state.create_backup(
                root, out, keep=2, include_secrets=True, include_audio_templates=True
            )
            with zipfile.ZipFile(archive2) as zf:
                names = set(zf.namelist())
                manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
                self.assertIn("secrets/.env", names)
                self.assertIn("data/audio_templates/tone.wav", names)
                self.assertTrue(manifest["contains_secrets"])

            # keep=2 rotates only this script's archives.
            backup_state.create_backup(root, out, keep=2)
            self.assertLessEqual(len(list(out.glob("xiaozhi-backup-*.zip"))), 2)


class ApiSecurityProbeTests(unittest.TestCase):
    def test_security_routes_in_isolated_sandbox(self):
        with tempfile.TemporaryDirectory(prefix="xiaozhi_sec_test_") as tmp:
            sandbox = Path(tmp) / "sandbox"
            sandbox.mkdir()
            for py_file in PROJECT_ROOT.glob("*.py"):
                shutil.copy2(py_file, sandbox / py_file.name)
            shutil.copy2(PROJECT_ROOT / "tools" / "security_api_probe.py", sandbox / "security_api_probe.py")
            (sandbox / "data" / "datahoc").mkdir(parents=True, exist_ok=True)
            (sandbox / "data" / "tmp").mkdir(parents=True, exist_ok=True)
            (sandbox / "demo-rag-chroma").mkdir(parents=True, exist_ok=True)

            # .env on disk intentionally has an old primary; process env wins on
            # import, while _persist_env_value should rewrite the file to freellmapi.
            env_file_lines = [
                "LLM_PRIMARY=gemini",
                "FREELLMAPI_MODEL=old-model",
                "FREELLMAPI_KEY=probe-test-key",
                "RAG_MODE=true",
            ]
            (sandbox / ".env").write_text("\n".join(env_file_lines) + "\n", encoding="utf-8")

            env = os.environ.copy()
            for key in list(env):
                if key.startswith(
                    (
                        "APP_ENV", "PUBLIC_", "ENABLE_", "TRUSTED_", "AUDIO_", "FREELMAPI_",
                        "FREELLMAPI_", "GEMINI_", "LLM_", "VECTOR_", "RAG_", "CHROMA_", "LIGHT_",
                        "ADMIN_", "JWT_", "API_", "CORS_", "FLASK_", "WAITRESS_", "GATEWAY_",
                    )
                ):
                    env.pop(key, None)
            env.update(
                {
                    "PYTHONIOENCODING": "utf-8",
                    "PYTHONUTF8": "1",
                    "PYTHONUNBUFFERED": "1",
                    "APP_ENV": "development",
                    "FLASK_DEBUG": "false",
                    "CORS_ALLOWED_ORIGINS": "*",
                    "JWT_SECRET_KEY": "ProbeSecret_9xQ2vR7kL4pN8sT1wY6bC3dF0gH5jK",
                    "ADMIN_INITIAL_PASSWORD": "ProbeAdminPass12345!",
                    "PUBLIC_REGISTRATION_ENABLED": "false",
                    "ENABLE_DEMO_BILLING": "false",
                    "API_HOST": "127.0.0.1",
                    "API_PORT": "5999",
                    "LLM_PRIMARY": "freellmapi",
                    "FREELLMAPI_URL": "http://127.0.0.1:9/v1",
                    "FREELLMAPI_KEY": "probe-test-key",
                    "FREELLMAPI_MODEL": "auto",
                    "GEMINI_TEMPERATURE": "0.1",
                    "GEMINI_MAX_TOKENS": "200",
                    "RAG_MODE": "true",
                    "VECTOR_BACKEND": "sqlite",
                    "FREELLMAPI_EMBEDDING_MODEL": "gemini-embedding-001",
                    "FREELLMAPI_EMBEDDING_BATCH_SIZE": "32",
                    "CHROMA_PATH": "demo-rag-chroma",
                    "LIGHT_VECTOR_DB_PATH": "demo-rag-chroma/light_rag.sqlite3",
                }
            )

            proc = subprocess.run(
                [sys.executable, "security_api_probe.py"],
                cwd=str(sandbox),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=180,
            )
            output = proc.stdout or ""
            self.assertEqual(
                proc.returncode,
                0,
                "Security API probe failed:\n" + "\n".join(output.splitlines()[-80:]),
            )
            self.assertIn("SECURITY_API_PROBE_OK", output)

            # The real project directory must not have gained probe artifacts.
            self.assertFalse((PROJECT_ROOT / "pwn_traversal_marker.wav").exists())
            self.assertFalse((PROJECT_ROOT.parent / "pwn_traversal_marker.wav").exists())


if __name__ == "__main__":
    unittest.main()
