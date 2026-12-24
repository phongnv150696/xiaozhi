#!/usr/bin/env python3
"""Download and extract the Sherpa-ONNX Vietnamese ASR model used by Xiaozhi.

The model is large and is intentionally not committed or bundled. Run this once
on Termux (or any machine that prepares the project) with internet access.
"""
from __future__ import annotations

import argparse
import shutil
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL_NAME = "sherpa-onnx-zipformer-vi-2025-04-20"
DEFAULT_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
    + MODEL_NAME
    + ".tar.bz2"
)


def model_is_ready(model_dir: Path) -> bool:
    if not (model_dir / "tokens.txt").is_file():
        return False
    files = [path.name.lower() for path in model_dir.iterdir() if path.is_file()]
    return all(any(part in name for name in files) for part in ("encoder", "decoder", "joiner"))


def download_model(target_root: Path, url: str = DEFAULT_URL) -> Path:
    target_root.mkdir(parents=True, exist_ok=True)
    model_dir = target_root / MODEL_NAME
    if model_is_ready(model_dir):
        return model_dir

    archive = target_root / f"{MODEL_NAME}.tar.bz2"
    partial = archive.with_name(archive.name + ".part")
    with urllib.request.urlopen(url, timeout=60) as response, partial.open("wb") as output:
        shutil.copyfileobj(response, output, length=1024 * 1024)
    partial.replace(archive)

    try:
        with tempfile.TemporaryDirectory(prefix="sherpa_model_") as tmp:
            tmp_root = Path(tmp).resolve()
            with tarfile.open(archive, "r:bz2") as compressed:
                for member in compressed.getmembers():
                    destination = (tmp_root / member.name).resolve()
                    if destination != tmp_root and tmp_root not in destination.parents:
                        raise RuntimeError(f"Archive chứa đường dẫn không an toàn: {member.name}")
                    if member.issym() or member.islnk():
                        raise RuntimeError(f"Archive chứa liên kết không được phép: {member.name}")
                compressed.extractall(tmp_root)
            extracted = tmp_root / MODEL_NAME
            if not extracted.is_dir():
                candidates = [path for path in tmp_root.iterdir() if path.is_dir()]
                if len(candidates) != 1:
                    raise RuntimeError("Archive không chứa đúng một thư mục model")
                extracted = candidates[0]
            if model_dir.exists():
                shutil.rmtree(model_dir)
            shutil.move(str(extracted), str(model_dir))
    finally:
        archive.unlink(missing_ok=True)
        partial.unlink(missing_ok=True)
    if not model_is_ready(model_dir):
        raise RuntimeError(f"Model tải xong nhưng thiếu encoder/decoder/joiner/tokens: {model_dir}")
    return model_dir


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--target-root", default=str(ROOT / "models"))
    parser.add_argument("--url", default=DEFAULT_URL)
    args = parser.parse_args()
    model_dir = download_model(Path(args.target_root), args.url)
    try:
        sys.stdout.reconfigure(errors="replace")
    except (AttributeError, ValueError):
        pass
    print(f"Sherpa-ONNX model ready: {model_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
