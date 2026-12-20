import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional


ROOT_DIR = Path(__file__).resolve().parent
FIRMWARE_DIR = ROOT_DIR / "data" / "firmware"
RELEASES_PATH = ROOT_DIR / "data" / "tmp" / "firmware_releases.json"


def _load_releases() -> List[Dict]:
    try:
        if RELEASES_PATH.exists():
            data = json.loads(RELEASES_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return data
    except Exception:
        pass
    return []


def _save_releases(releases: List[Dict]) -> None:
    RELEASES_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = RELEASES_PATH.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(releases, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp_path, RELEASES_PATH)


def list_firmware_releases() -> List[Dict]:
    releases = _load_releases()
    return sorted(releases, key=lambda r: r.get("uploaded_at", ""), reverse=True)


def get_firmware_release(firmware_id: Optional[str]) -> Optional[Dict]:
    fid = (firmware_id or "").strip()
    if not fid:
        return None
    for item in _load_releases():
        if item.get("id") == fid:
            return item
    return None


def get_firmware_file_path(filename: str) -> Optional[Path]:
    safe_name = os.path.basename((filename or "").strip())
    if not safe_name or not safe_name.lower().endswith(".bin"):
        return None
    path = (FIRMWARE_DIR / safe_name).resolve()
    if path.parent != FIRMWARE_DIR.resolve() or not path.exists():
        return None
    return path


def save_firmware_release(
    version: str,
    original_filename: str,
    file_bytes: bytes,
    notes: str = "",
    uploaded_by: str = "",
) -> Dict:
    clean_version = (version or "").strip()
    if not clean_version:
        raise ValueError("Vui lòng nhập phiên bản firmware (VD: 1.0.2)")
    if not file_bytes:
        raise ValueError("File firmware rỗng")

    FIRMWARE_DIR.mkdir(parents=True, exist_ok=True)
    release_id = uuid.uuid4().hex[:12]
    safe_ver = re.sub(r"[^a-zA-Z0-9._-]+", "_", clean_version).strip("_") or "fw"
    stored_filename = f"xiaozhi_{safe_ver}_{release_id}.bin"
    target_path = FIRMWARE_DIR / stored_filename
    target_path.write_bytes(file_bytes)

    release = {
        "id": release_id,
        "version": clean_version,
        "filename": stored_filename,
        "original_filename": os.path.basename(original_filename or stored_filename),
        "size": len(file_bytes),
        "sha256": hashlib.sha256(file_bytes).hexdigest(),
        "notes": (notes or "").strip(),
        "uploaded_by": (uploaded_by or "").strip().lower(),
        "uploaded_at": datetime.now(timezone.utc).isoformat(),
    }
    releases = _load_releases()
    releases.append(release)
    _save_releases(releases)
    return release


def delete_firmware_release(firmware_id: str) -> bool:
    fid = (firmware_id or "").strip()
    releases = _load_releases()
    target = next((r for r in releases if r.get("id") == fid), None)
    if not target:
        return False
    file_path = get_firmware_file_path(target.get("filename", ""))
    if file_path and file_path.exists():
        try:
            file_path.unlink()
        except Exception:
            pass
    _save_releases([r for r in releases if r.get("id") != fid])
    return True
