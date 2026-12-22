#!/usr/bin/env python3
"""Consistent offline backup for Xiaozhi running on Termux.

SQLite databases are copied with the SQLite backup API (never by copying live
WAL/SHM files) so auth sessions, the RAG vector store and the optional local
FreeLLMAPI database stay internally consistent while the services run.

Examples:
  python deploy/backup_state.py                       # backup to ./backups, keep 7
  python deploy/backup_state.py --include-secrets     # also include .env (sensitive!)
  python deploy/backup_state.py --keep 14 --output-dir /sdcard/xiaozhi-backups

Schedule it from Termux cron (`pkg install cronie`, `crontab -e`), for example:
  15 3 * * * cd ~/xiaozhi && .venv/bin/python deploy/backup_state.py >> logs/backup.log 2>&1
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Iterable, Optional

ROOT = Path(__file__).resolve().parents[1]

JSON_STATE_FILES = (
    "billing_state.json",
    "document_owners.json",
    "admin_console_data.json",
    "registered_devices.json",
    "lookup_search_history.json",
    "lookup_vector_sync_state.json",
)


def _load_env_file(path: Path) -> dict[str, str]:
    """Minimal .env parser used only to locate configured DB paths."""
    values: dict[str, str] = {}
    if not path.is_file():
        return values
    try:
        for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    except OSError:
        pass
    return values


def _backup_sqlite(source: Path, destination: Path, label: str) -> dict:
    if not source.is_file():
        return {"label": label, "status": "missing", "path": str(source)}
    destination.parent.mkdir(parents=True, exist_ok=True)
    source_conn = None
    dest_conn = None
    try:
        source_conn = sqlite3.connect(str(source), timeout=30)
        dest_conn = sqlite3.connect(str(destination))
        source_conn.backup(dest_conn)
        dest_conn.commit()
        # Run a quick integrity check on the snapshot before archiving it.
        integrity = dest_conn.execute("PRAGMA quick_check").fetchone()
        if not integrity or str(integrity[0]).lower() != "ok":
            raise RuntimeError(f"quick_check thất bại: {integrity}")
    finally:
        if dest_conn is not None:
            dest_conn.close()
        if source_conn is not None:
            source_conn.close()
    return {
        "label": label,
        "status": "ok",
        "source": str(source),
        "bytes": destination.stat().st_size,
    }


def _iter_data_files(datahoc_dir: Path) -> Iterable[Path]:
    if not datahoc_dir.is_dir():
        return []
    return sorted(path for path in datahoc_dir.rglob("*") if path.is_file())


def create_backup(
    root: Path,
    output_dir: Path,
    keep: int = 7,
    include_secrets: bool = False,
    include_audio_templates: bool = False,
    gateway_db: Optional[Path] = None,
) -> Path:
    root = root.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    env_values = _load_env_file(root / ".env")

    vector_db = Path(env_values.get("LIGHT_VECTOR_DB_PATH", "demo-rag-chroma/light_rag.sqlite3"))
    if not vector_db.is_absolute():
        vector_db = root / vector_db
    freeapi_db = Path(gateway_db) if gateway_db else root / "freellmapi" / "server" / "data" / "freeapi.db"

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    archive_path = output_dir / f"xiaozhi-backup-{timestamp}.zip"
    counter = 1
    while archive_path.exists():
        archive_path = output_dir / f"xiaozhi-backup-{timestamp}-{counter}.zip"
        counter += 1

    manifest = {
        "created_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "app_root": str(root),
        "format": 1,
        "databases": [],
        "files": [],
        "notes": [
            "SQLite snapshots created with sqlite3 backup API (not live WAL copies).",
            "Restore while backend is stopped; keep .env/secrets separate if not included.",
        ],
    }

    with tempfile.TemporaryDirectory(prefix="xiaozhi_backup_") as tmp_name:
        tmp = Path(tmp_name)
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            db_specs = [
                ("auth", root / "xiaozhi_auth.sqlite3"),
                ("light_rag", vector_db),
                ("freellmapi", freeapi_db),
            ]
            for label, source in db_specs:
                snap = tmp / f"{label}.sqlite3"
                info = _backup_sqlite(source, snap, label)
                manifest["databases"].append(info)
                if info["status"] == "ok":
                    zf.write(snap, f"databases/{label}.sqlite3")

            for filename in JSON_STATE_FILES:
                source = root / filename
                if source.is_file():
                    zf.write(source, f"state/{filename}")
                    manifest["files"].append(filename)

            datahoc = root / "data" / "datahoc"
            docs = list(_iter_data_files(datahoc))
            for source in docs:
                relative = source.relative_to(datahoc).as_posix()
                zf.write(source, f"data/datahoc/{relative}")
            if docs:
                manifest["files"].append(f"data/datahoc/ ({len(docs)} files)")

            for rel in (
                "data/.config.yaml",
                "data/tmp/device_configs.json",
                "data/tmp/conversation_memory.json",
            ):
                source = root / rel
                if source.is_file():
                    zf.write(source, rel)
                    manifest["files"].append(rel)

            if include_audio_templates:
                templates = root / "data" / "audio_templates"
                if templates.is_dir():
                    count = 0
                    for source in sorted(templates.glob("*")):
                        if source.is_file():
                            zf.write(source, f"data/audio_templates/{source.name}")
                            count += 1
                    manifest["files"].append(f"data/audio_templates/ ({count} files)")

            if include_secrets:
                for rel in (".env", ".secrets/jwt_secret", "freellmapi/.env"):
                    source = root / rel
                    if source.is_file():
                        zf.write(source, f"secrets/{rel}")
                        manifest["files"].append(f"secrets/{rel}")
                manifest["contains_secrets"] = True
            else:
                manifest["contains_secrets"] = False

            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))

    try:
        archive_path.chmod(0o600)
    except OSError:
        pass

    # Rotate old archives created by this script only.
    archives = sorted(output_dir.glob("xiaozhi-backup-*.zip"), key=lambda p: p.stat().st_mtime, reverse=True)
    for stale in archives[max(1, keep):]:
        try:
            stale.unlink()
        except OSError:
            pass
    return archive_path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=str(ROOT), help="Thư mục gốc ứng dụng Xiaozhi")
    parser.add_argument("--output-dir", default=None, help="Thư mục lưu backup (mặc định <root>/backups)")
    parser.add_argument("--keep", type=int, default=7, help="Số bản backup giữ lại (mặc định 7)")
    parser.add_argument("--include-secrets", action="store_true", help="Đưa .env và khóa bí mật vào zip (cẩn trọng!)")
    parser.add_argument("--include-audio-templates", action="store_true", help="Đưa data/audio_templates vào zip")
    parser.add_argument("--gateway-db", default=None, help="Đường dẫn freeapi.db nếu FreeLLMAPI ở nơi khác")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    output_dir = Path(args.output_dir).resolve() if args.output_dir else root / "backups"
    try:
        archive = create_backup(
            root=root,
            output_dir=output_dir,
            keep=max(1, args.keep),
            include_secrets=args.include_secrets,
            include_audio_templates=args.include_audio_templates,
            gateway_db=Path(args.gateway_db) if args.gateway_db else None,
        )
    except Exception as exc:  # noqa: BLE001
        print(f"LỖI backup: {exc}", file=sys.stderr)
        return 1

    with zipfile.ZipFile(archive) as zf:
        manifest = json.loads(zf.read("manifest.json").decode("utf-8"))
    print(f"Backup: {archive} ({archive.stat().st_size} bytes)")
    for db in manifest["databases"]:
        print(f"  - DB {db['label']}: {db['status']}")
    if manifest.get("contains_secrets"):
        print("  ! Bản backup có chứa .env/khóa bí mật: hãy bảo quản như mật khẩu.")
    print("Khôi phục: dừng backend, giải nén DB/state/docs vào thư mục gốc rồi khởi động lại.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
