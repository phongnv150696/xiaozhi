#!/usr/bin/env python3
"""Xiaozhi ESP32 WebSocket voice adapter for the Termux deployment."""
from __future__ import annotations

import asyncio
import array
import base64
import hmac
import io
import json
import logging
import os
import re
import threading
import subprocess
import tempfile
import uuid
import wave
from pathlib import Path
from typing import Any

import requests
import websockets
import yaml
from dotenv import load_dotenv

from xiaozhi_lookup_backend import call_llm_with_fallback

LOG = logging.getLogger("xiaozhi.voice")
load_dotenv(override=True)
ROOT = Path(__file__).resolve().parent
_asr_lock = threading.Lock()
_asr_recognizer = None


def env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def message(message_type: str, **fields: Any) -> str:
    return json.dumps({"type": message_type, **fields}, ensure_ascii=False)


def trim_tts_text(text: str) -> str:
    cleaned = " ".join(str(text or "").split())
    cleaned = re.sub(r"(?:^|\s)[-*+•]\s+", " ", cleaned)
    cleaned = re.sub(r"[*#`_>]+", "", cleaned)
    cleaned = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", " ", cleaned)
    return " ".join(cleaned.split())


def _opus_library_candidates() -> list[Path]:
    directories: list[Path] = []
    explicit = env("OPUS_LIBRARY_DIR")
    if explicit:
        directories.append(Path(explicit))
    prefix = env("PREFIX")
    if prefix:
        directories.append(Path(prefix) / "lib")
    directories.extend(Path(part) for part in env("LD_LIBRARY_PATH").split(os.pathsep) if part)
    directories.append(Path("/data/data/com.termux/files/usr/lib"))
    candidates: list[Path] = []
    seen: set[str] = set()
    for directory in directories:
        for name in ("libopus.so", "libopus.so.0"):
            candidate = directory / name
            key = str(candidate)
            if key not in seen and candidate.is_file():
                seen.add(key)
                candidates.append(candidate)
    return candidates


def _import_opuslib():
    import ctypes
    import ctypes.util

    candidates = _opus_library_candidates()
    loaded = None
    library_path = ""
    for candidate in candidates:
        try:
            loaded = ctypes.CDLL(str(candidate), mode=getattr(ctypes, "RTLD_GLOBAL", 0))
            library_path = str(candidate)
            break
        except OSError:
            continue
    original_find_library = ctypes.util.find_library
    if loaded is not None:
        def find_library(name: str):
            if name == "opus":
                return library_path
            return original_find_library(name)

        ctypes.util.find_library = find_library
    try:
        import opuslib
        return opuslib
    finally:
        if loaded is not None:
            ctypes.util.find_library = original_find_library


def decode_opus(frames: list[bytes], sample_rate: int) -> bytes:
    try:
        opuslib = _import_opuslib()
    except Exception as exc:
        raise RuntimeError("Thiếu thư viện Opus; cài libopus và opuslib (requirements-termux.txt)") from exc
    decoder = opuslib.Decoder(sample_rate, 1)
    frame_size = int(sample_rate * 0.06)
    return b"".join(decoder.decode(frame, frame_size, False) for frame in frames if frame)


def pcm_to_wav(pcm: bytes, sample_rate: int) -> bytes:
    stream = io.BytesIO()
    with wave.open(stream, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(sample_rate)
        output.writeframes(pcm)
    return stream.getvalue()


def _configured_asr() -> tuple[str, Path]:
    config_path = ROOT / "data" / ".config.yaml"
    provider = env("VOICE_ASR_PROVIDER", "")
    model_dir = env("VOICE_ASR_MODEL_DIR", "")
    if config_path.is_file():
        try:
            config = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
            selected = config.get("selected_module", {})
            provider = provider or str(selected.get("ASR", "")).strip()
            provider_config = (config.get("ASR", {}) or {}).get(provider, {})
            model_dir = model_dir or str(provider_config.get("model_dir", "")).strip()
        except Exception as exc:
            LOG.warning("Không đọc được cấu hình ASR cũ %s: %s", config_path, exc)
    if model_dir:
        configured_path = (ROOT / model_dir).resolve()
        if configured_path.is_dir():
            return provider or "sherpa_provider", configured_path
        data_path = (ROOT / "data" / model_dir).resolve()
        if data_path.is_dir():
            return provider or "sherpa_provider", data_path
        return provider or "sherpa_provider", configured_path
    return provider or "sherpa_provider", ROOT / "data" / "models" / "sherpa-onnx-zipformer-vi-2025-04-20"


def _find_model_file(model_dir: Path, names: tuple[str, ...], contains: tuple[str, ...] = ()) -> Path | None:
    for name in names:
        candidate = model_dir / name
        if candidate.is_file():
            return candidate
    for candidate in sorted(model_dir.rglob("*.onnx")):
        lowered = candidate.name.lower()
        if all(part in lowered for part in contains):
            return candidate
    return None


def _create_sherpa_recognizer(model_dir: Path):
    try:
        import sherpa_onnx
    except ImportError as exc:
        raise RuntimeError("Thiếu sherpa-onnx; chạy deploy/termux/install.sh để cài ASR local") from exc
    if not model_dir.is_dir():
        raise RuntimeError(f"Thiếu model Sherpa-ONNX: {model_dir}")
    tokens = model_dir / "tokens.txt"
    encoder = _find_model_file(model_dir, ("encoder.onnx", "encoder-epoch-99-avg-1.onnx"), ("encoder",))
    decoder = _find_model_file(model_dir, ("decoder.onnx", "decoder-epoch-99-avg-1.onnx"), ("decoder",))
    joiner = _find_model_file(model_dir, ("joiner.onnx", "joiner-epoch-99-avg-1.onnx"), ("joiner",))
    missing = [str(path.name) for path in (tokens, encoder, decoder, joiner) if not path or not path.is_file()]
    if missing:
        raise RuntimeError(f"Model Sherpa-ONNX thiếu file: {', '.join(missing)} trong {model_dir}")
    return sherpa_onnx.OfflineRecognizer.from_transducer(
        tokens=str(tokens), encoder=str(encoder), decoder=str(decoder), joiner=str(joiner),
        num_threads=int(env("VOICE_ASR_THREADS", "2")), sample_rate=16000, feature_dim=80,
        decoding_method=env("VOICE_ASR_DECODING_METHOD", "greedy_search"),
    )


def _transcribe_sherpa(pcm: bytes, sample_rate: int) -> str:
    global _asr_recognizer
    provider, model_dir = _configured_asr()
    if provider not in {"sherpa_provider", "sherpa", "sherpa-onnx"}:
        raise RuntimeError(f"ASR provider không được hỗ trợ: {provider}")
    with _asr_lock:
        if _asr_recognizer is None:
            _asr_recognizer = _create_sherpa_recognizer(model_dir)
        recognizer = _asr_recognizer
        samples = array.array("h")
        samples.frombytes(pcm)
        if os.sys.byteorder != "little":
            samples.byteswap()
        stream = recognizer.create_stream()
        stream.accept_waveform(sample_rate, [sample / 32768.0 for sample in samples])
        recognizer.decode_stream(stream)
        return str(stream.result.text).strip()


def _transcribe_remote(wav_data: bytes) -> str:
    endpoint = env("VOICE_STT_URL")
    if not endpoint:
        raise RuntimeError("Chưa có model Sherpa-ONNX hoặc VOICE_STT_URL cho nhận dạng giọng nói")
    headers = {}
    token = env("VOICE_STT_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    response = requests.post(
        endpoint,
        headers=headers,
        files={"file": ("speech.wav", wav_data, "audio/wav")},
        data={"model": env("VOICE_STT_MODEL", "whisper-1")},
        timeout=int(env("VOICE_STT_TIMEOUT", "90")),
    )
    response.raise_for_status()
    text = response.json().get("text")
    if not isinstance(text, str) or not text.strip():
        raise RuntimeError("STT trả về kết quả không có trường text")
    return text.strip()


def transcribe(pcm: bytes, sample_rate: int) -> str:
    provider, _ = _configured_asr()
    if provider in {"sherpa_provider", "sherpa", "sherpa-onnx"}:
        try:
            text = _transcribe_sherpa(pcm, sample_rate)
            if text:
                return text
        except Exception:
            if not env("VOICE_STT_URL"):
                raise
            LOG.exception("Sherpa-ONNX ASR lỗi; chuyển sang STT remote")
    return _transcribe_remote(pcm_to_wav(pcm, sample_rate))


def llm_answer(text: str) -> str:
    chunks = call_llm_with_fallback(
        context="", query=text, detailed_mode=True,
        model=env("FREELLMAPI_MODEL", "auto"),
        conversation_history=[], response_mode="voice",
    )
    return "".join(str(chunk) for chunk in chunks if chunk).strip()


def _split_long_segment(segment: str, max_chars: int) -> list[str]:
    parts = []
    while len(segment) > max_chars:
        cut = segment.rfind(" ", 0, max_chars + 1)
        if cut < max_chars // 2:
            cut = max_chars
        head = segment[:cut].strip()
        if head:
            parts.append(head)
        segment = segment[cut:].strip()
    if segment:
        parts.append(segment)
    return parts


def split_tts_chunks(text: str, max_chars: int = 250) -> list[str]:
    cleaned = trim_tts_text(text)
    if not cleaned:
        return []
    max_chars = max(40, max_chars)
    chunks: list[str] = []
    current = ""
    for sentence in re.split(r"(?<=[.!?…;:])\s+", cleaned):
        for part in _split_long_segment(sentence, max_chars):
            if current and len(current) + 1 + len(part) > max_chars:
                chunks.append(current)
                current = part
            else:
                current = f"{current} {part}".strip()
    if current:
        chunks.append(current)
    return chunks


def tts_audio(text: str) -> bytes:
    provider = env("VOICE_TTS_PROVIDER", "viettel").lower()
    if provider == "fpt":
        response = requests.post(
            env("FPT_TTS_ENDPOINT", "https://api.fpt.ai/hmi/tts/v5"),
            headers={"api-key": env("FPT_TTS_API_KEY")},
            data={"voice": env("FPT_TTS_VOICE", "banmai"), "speed": env("FPT_TTS_SPEED", "0"), "text": text},
            timeout=30,
        )
    else:
        response = requests.post(
            env("VIETTEL_TTS_ENDPOINT", "https://viettelai.vn/tts/speech_synthesis"),
            headers={"token": env("VIETTEL_TTS_TOKEN")},
            json={"text": text, "voice": env("VIETTEL_TTS_VOICE", "hcm-diemmy"), "speed": int(env("VIETTEL_TTS_SPEED", "1")), "tts_return_option": int(env("VIETTEL_TTS_RETURN_OPTION", "3"))},
            timeout=30,
        )
    response.raise_for_status()
    if "audio" in response.headers.get("content-type", ""):
        return response.content
    payload = response.json()
    encoded = payload.get("audio") or payload.get("data")
    if isinstance(encoded, str):
        try:
            return base64.b64decode(encoded)
        except Exception:
            pass
    url = payload.get("url") or payload.get("audio_url")
    if isinstance(url, str):
        downloaded = requests.get(url, timeout=60)
        downloaded.raise_for_status()
        return downloaded.content
    raise RuntimeError("TTS không trả về audio hoặc URL audio")


def audio_to_pcm(audio: bytes, sample_rate: int = 24000) -> bytes:
    with tempfile.NamedTemporaryFile(suffix=".audio", delete=False) as source:
        source.write(audio)
        source_path = source.name
    try:
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", source_path, "-f", "s16le", "-ac", "1", "-ar", str(sample_rate), "pipe:1"],
            check=True, capture_output=True,
        )
        return result.stdout
    except FileNotFoundError as exc:
        raise RuntimeError("Thiếu ffmpeg để chuyển audio TTS sang Opus") from exc
    finally:
        Path(source_path).unlink(missing_ok=True)


def encode_opus(pcm: bytes, sample_rate: int = 24000) -> list[bytes]:
    try:
        opuslib = _import_opuslib()
    except Exception as exc:
        raise RuntimeError("Thiếu thư viện Opus; cài libopus và opuslib (requirements-termux.txt)") from exc
    encoder = opuslib.Encoder(sample_rate, 1, "voip")
    frame_size = int(sample_rate * 0.06)
    bytes_per_frame = frame_size * 2
    packets = []
    for offset in range(0, len(pcm), bytes_per_frame):
        frame = pcm[offset:offset + bytes_per_frame]
        frame += b"\x00" * (bytes_per_frame - len(frame))
        packets.append(encoder.encode(frame, frame_size))
    return packets


class VoiceSession:
    def __init__(self, websocket):
        self.websocket = websocket
        self.session_id = str(uuid.uuid4())
        self.version = 3
        self.sample_rate = 16000
        self.frames: list[bytes] = []
        self.listening = False
        self.max_frames = max(1, int(env("VOICE_MAX_UTTERANCE_SECONDS", "30")) * 1000 // 60)

    async def send_json(self, message_type: str, **fields: Any):
        await self.websocket.send(message(message_type, session_id=self.session_id, **fields))

    async def process_utterance(self):
        if not self.frames:
            return
        frames, self.frames = self.frames, []
        tts_started = False
        try:
            pcm = await asyncio.to_thread(decode_opus, frames, self.sample_rate)
            text = await asyncio.to_thread(transcribe, pcm, self.sample_rate)
            await self.send_json("stt", state="stop", text=text)
            answer = await asyncio.to_thread(llm_answer, text)
            if not answer:
                raise RuntimeError("LLM không trả về nội dung")
            chunks = split_tts_chunks(answer, int(env("VOICE_TTS_MAX_CHARS", "250")))
            if not chunks:
                raise RuntimeError("Câu trả lời không có nội dung đọc được")
            await self.send_json("llm", state="stop", text=answer)
            await self.send_json("tts", state="start", text=answer)
            tts_started = True
            await self.send_json("tts", state="sentence_start", text=answer)
            for chunk in chunks:
                pcm_out = await asyncio.to_thread(audio_to_pcm, tts_audio(chunk))
                for packet in await asyncio.to_thread(encode_opus, pcm_out):
                    await self.websocket.send(bytes((0, 0)) + len(packet).to_bytes(2, "big") + packet)
            await self.send_json("tts", state="stop")
        except Exception as exc:
            LOG.exception("voice session failed")
            if tts_started:
                try:
                    await self.send_json("tts", state="stop")
                except Exception:
                    LOG.exception("cannot send tts stop after failure")
            await self.send_json("error", code="VOICE_PROCESSING_FAILED", message=str(exc))

    async def run(self):
        async for incoming in self.websocket:
            if isinstance(incoming, bytes):
                if self.listening:
                    data = incoming
                    if self.version == 3 and len(data) >= 4 and data[0] == 0 and data[1] == 0:
                        size = int.from_bytes(data[2:4], "big")
                        if size <= len(data) - 4:
                            data = data[4:4 + size]
                    if data and len(self.frames) < self.max_frames:
                        self.frames.append(data)
                continue
            try:
                payload = json.loads(incoming)
            except json.JSONDecodeError:
                continue
            message_type = payload.get("type")
            if message_type == "hello":
                self.version = int(payload.get("version") or 3)
                self.sample_rate = int((payload.get("audio_params") or {}).get("sample_rate") or 16000)
                await self.send_json("hello", transport="websocket", audio_params={"format": "opus", "sample_rate": 24000, "channels": 1, "frame_duration": 60})
            elif message_type == "listen":
                state = payload.get("state")
                if state in {"start", "detect"}:
                    self.frames = []
                    self.listening = True
                    await self.send_json("stt", state="start")
                elif state == "stop":
                    self.listening = False
                    await self.process_utterance()
            elif message_type == "abort":
                self.frames = []
                self.listening = False


def _authorization_header(websocket) -> str:
    request = getattr(websocket, "request", None)
    headers = getattr(request, "headers", None)
    if headers is None:
        headers = getattr(websocket, "request_headers", None)
    if headers is None:
        return ""
    return str(headers.get("Authorization") or "").strip()


def websocket_authorized(websocket) -> bool:
    expected = env("VOICE_WS_TOKEN")
    if not expected:
        return True
    supplied = _authorization_header(websocket)
    return hmac.compare_digest(supplied, f"Bearer {expected}") or hmac.compare_digest(supplied, expected)


async def handler(websocket):
    if not websocket_authorized(websocket):
        LOG.warning("voice handshake rejected: invalid or missing token")
        await websocket.close(code=1008, reason="Unauthorized")
        return
    await VoiceSession(websocket).run()


async def main():
    logging.basicConfig(level=getattr(logging, env("VOICE_LOG_LEVEL", "INFO").upper(), logging.INFO))
    async with websockets.serve(handler, env("VOICE_HOST", "127.0.0.1"), int(env("VOICE_PORT", "8001")), max_size=2 * 1024 * 1024, ping_interval=20, ping_timeout=60):
        LOG.info("Xiaozhi voice WebSocket listening")
        await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())
