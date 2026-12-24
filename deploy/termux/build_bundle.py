#!/usr/bin/env python3
"""Build a PRIVATE Termux transfer zip including existing secrets and data.

Run locally, never publish the resulting archive. No source configuration is
rewritten. SQLite files are snapshotted through the SQLite backup API.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNTIME_FILES = (
    "wsgi.py", "voice_server.py", "api_server.py", "xiaozhi_backend.py", "xiaozhi_lookup_backend.py",
    "light_rag.py", "security_config.py", "conversation_memory.py",
    "property_graph_context.py", "device_config.py", "model_quota.py",
    "requirements-termux.txt", ".env", ".env.example", ".gitignore",
    "TERMUX.md", "AUTH_SECURITY.md",
    "deploy/backup_state.py", "deploy/reset_admin_password.py",
)
STATE_FILES = (
    "billing_state.json", "document_owners.json", "admin_console_data.json",
    "registered_devices.json", "lookup_search_history.json",
    "data/.config.yaml", "data/tmp/device_configs.json",
    "data/tmp/conversation_memory.json", "data/tmp/devices.json",
    ".secrets/jwt_secret",
)
EXCLUDED_PARTS = {"node_modules", ".git", "__pycache__", ".venv", ".pytest_cache", "__tests__"}


def copy_file(root: Path, target: Path, relative: str, required: bool = False):
    source = root / relative
    if not source.is_file():
        if required:
            raise FileNotFoundError(f"Missing required file: {relative}")
        return
    destination = target / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def copy_tree(root: Path, target: Path, relative: str):
    source = root / relative
    if not source.is_dir():
        return
    for path in sorted(source.rglob("*")):
        local = path.relative_to(source)
        if not path.is_file() or any(part in EXCLUDED_PARTS for part in local.parts):
            continue
        if path.suffix in {".pyc", ".pyo", ".log", ".node", ".exe"}:
            continue
        copy_file(root, target, path.relative_to(root).as_posix())


def snapshot_database(source: Path, target: Path):
    if not source.is_file():
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    source_db = sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
    destination_db = sqlite3.connect(str(target))
    try:
        source_db.backup(destination_db)
        destination_db.commit()
        if destination_db.execute("PRAGMA quick_check").fetchone()[0] != "ok":
            raise RuntimeError(f"SQLite snapshot failed quick_check: {target.name}")
    finally:
        destination_db.close()
        source_db.close()


def configuration_problems(root: Path) -> list[str]:
    # Import only the standalone checker, never the backend (which has DB side
    # effects at import time). Its messages intentionally omit secret values.
    spec = importlib.util.spec_from_file_location("bundle_check_env", root / "deploy/termux/check_env.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    problems, warnings = module.check(root / ".env")
    return problems + warnings


def build_bundle(root: Path, output_dir: Path, include_gateway: bool = True, include_audio: bool = True) -> Path:
    root = root.resolve()
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    name = "xiaozhi-termux-private-" + datetime.now().strftime("%Y%m%d-%H%M%S-%f") + ".zip"
    archive = output_dir / name
    notes = configuration_problems(root)
    try:
        with tempfile.TemporaryDirectory(prefix="xiaozhi_transfer_") as tmp:
            target = Path(tmp) / "xiaozhi"
            target.mkdir(mode=0o700)
            for relative in RUNTIME_FILES:
                copy_file(root, target, relative, required=True)
            for relative in STATE_FILES:
                copy_file(root, target, relative)
            for path in sorted((root / "deploy/termux").glob("*")):
                if path.is_file() and path.suffix in {".py", ".sh", ".md"}:
                    copy_file(root, target, path.relative_to(root).as_posix())
            copy_tree(root, target, "data/datahoc")
            if include_audio:
                copy_tree(root, target, "data/audio_templates")
            snapshot_database(root / "xiaozhi_auth.sqlite3", target / "xiaozhi_auth.sqlite3")

            if include_gateway:
                for relative in (
                    "freellmapi/.env", "freellmapi/package.json", "freellmapi/package-lock.json",
                    "freellmapi/server/package.json", "freellmapi/server/tsconfig.json",
                    "freellmapi/shared/package.json", "freellmapi/client/package.json", "freellmapi/LICENSE",
                ):
                    copy_file(root, target, relative, required=True)
                if not (root / "freellmapi/server/dist/index.js").is_file():
                    raise FileNotFoundError("Build FreeLLMAPI first: npm run build:server")
                if not (root / "freellmapi/server/data/freeapi.db").is_file():
                    raise FileNotFoundError("Missing FreeLLMAPI database; cannot preserve existing provider/key configuration")
                for relative in ("freellmapi/server/src", "freellmapi/server/dist", "freellmapi/shared"):
                    copy_tree(root, target, relative)
                snapshot_database(root / "freellmapi/server/data/freeapi.db", target / "freellmapi/server/data/freeapi.db")

            files = sorted(p for p in target.rglob("*") if p.is_file())
            manifest = {
                "format": 1, "created_at": datetime.now().astimezone().isoformat(),
                "contains_secrets": True, "gateway_included": include_gateway,
                "audio_included": include_audio, "configuration_review": notes,
                "rag_rebuild_required": True,
                "notes": [
                    "Existing .env files copied unchanged; values never printed.",
                    "Databases copied using SQLite backup API, not raw WAL/SHM copies.",
                    "RAG index, sync state and graph cache omitted: rebuild on Android to replace Windows paths.",
                    "Stop source services for a coordinated snapshot of documents and all databases.",
                    "No Windows venv/node_modules, frontend, firmware or tunnel credentials included.",
                    "Sherpa-ONNX ASR model is not bundled; run deploy/termux/download_sherpa_model.py on Termux.",
                ],
                "files": [{"path": p.relative_to(target).as_posix(), "bytes": p.stat().st_size} for p in files],
            }
            (target / "TRANSFER_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
                for path in sorted(target.rglob("*")):
                    if not path.is_file():
                        continue
                    path.chmod(0o600)
                    zf.write(path, "xiaozhi/" + path.relative_to(target).as_posix())
        archive.chmod(0o600)
        return archive
    except Exception:
        archive.unlink(missing_ok=True)
        raise


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", default=str(ROOT / "backups"))
    parser.add_argument("--without-gateway", action="store_true")
    parser.add_argument("--without-audio", action="store_true")
    args = parser.parse_args(argv)
    path = build_bundle(ROOT, Path(args.output_dir), not args.without_gateway, not args.without_audio)
    print(f"PRIVATE transfer bundle: {path}")
    print(f"Size: {path.stat().st_size / 1048576:.1f} MiB")
    print("Contains .env, database keys, user accounts and personal documents. NEVER publish or commit.")
    print("Existing .env preserved. See xiaozhi/deploy/termux/COPY_TO_PHONE.md after extraction.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
