#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Chạy giả lập toàn bộ backend Xiaozhi + RAG trước khi deploy.

Script tạo một "sandbox" tạm (copy mã nguồn Python, tự tạo `.env`, database
auth, tài liệu mẫu, vector store mới) rồi khởi động backend thật trong đó và
gọi HTTP y hệt frontend. Không đụng tới `.env`, `xiaozhi_auth.sqlite3`,
`data/datahoc`, `billing_state.json` hay chỉ mục vector thật của bạn.

Hai chế độ:
  mock (mặc định) : dựng FreeLLMAPI giả ngay trong script (offline, miễn phí).
  real            : dùng FreeLLMAPI thật lấy từ `.env` (hoặc biến môi trường).

Cách dùng:
  python tools/simulate_local.py                       # giả lập offline
  python tools/simulate_local.py --mode real           # gọi FreeLLMAPI thật
  python tools/simulate_local.py --mode real --real-docs   # + copy data/datahoc/*.md
  python tools/simulate_local.py --keep                # giữ lại thư mục sandbox

Mã thoát: 0 nếu mọi kiểm tra PASS, 1 nếu có FAIL.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = Path(__file__).resolve().parent.parent
DIM = 256
SIM_ADMIN_EMAIL = "admin@xiaozhi.local"
SIM_ADMIN_PASSWORD = "SimAdmin12345"
SIM_API_KEY = "sim-unified-key"

SAMPLE_PYTHON = """# Lập trình Python cơ bản

## Python là gì?

Python là ngôn ngữ lập trình bậc cao, thông dịch, dễ học và dễ đọc. Python
được Guido van Rossum tạo ra và phát hành lần đầu năm 1991. Python hỗ trợ
nhiều mô hình lập trình: hướng đối tượng, hướng thủ tục và hàm.

Python được dùng rộng rãi trong phát triển web, phân tích dữ liệu, học máy,
tự động hóa và trí tuệ nhân tạo. Cú pháp Python dùng thụt đầu dòng để phân
tách khối lệnh thay vì dấu ngoặc nhọn.

## Kiểu dữ liệu trong Python

Các kiểu dữ liệu cơ bản trong Python gồm: số nguyên (int), số thực (float),
chuỗi (str), boolean (bool), danh sách (list), bộ (tuple), từ điển (dict) và
tập hợp (set). Python có kiểu động, nghĩa là kiểu của biến được xác định khi
chương trình chạy.

## Cấu trúc điều khiển trong Python

Python dùng `if`, `elif`, `else` cho rẽ nhánh; `for` và `while` cho vòng lặp;
`def` để định nghĩa hàm; `class` để định nghĩa lớp. Hàm trong Python được
định nghĩa bằng từ khóa `def`, theo sau là tên hàm và danh sách tham số trong
ngoặc đơn.

## Thư viện chuẩn Python

Python đi kèm thư viện chuẩn phong phú, bao gồm các mô-đun như `os`, `sys`,
`json`, `math`, `datetime`, `sqlite3`, `http` và `unittest`. Cài đặt gói bên
ngoài được thực hiện bằng `pip install tên_gói`.

## Môi trường ảo trong Python

Môi trường ảo (virtual environment) giúp cô lập các gói phụ thuộc cho từng dự
án. Tạo môi trường ảo bằng lệnh `python -m venv .venv`, sau đó kích hoạt bằng
`source .venv/bin/activate` trên Linux/macOS hoặc `.venv\\Scripts\\activate`
trên Windows.
"""

SAMPLE_PHO = """# Cách nấu phở bò Hà Nội

## Nguyên liệu chính của phở bò

Nguyên liệu chính để nấu phở bò gồm: xương ống bò, thịt bắp bò, bánh phở tươi,
hành tây, gừng, quế, hồi, thảo quả, đinh hương, nước mắm, muối và đường phèn.
Gia vị ăn kèm gồm hành lá, rau mùi, giá đỗ, chanh, ớt và tương ớt.

## Ninh nước dùng phở bò

Xương bò rửa sạch, chần qua nước sôi rồi rửa lại. Hành tây và gừng nướng chín
thơm rồi đập dập. Cho xương vào nồi nước lạnh, ninh nhỏ lửa ít nhất 6 đến 8
giờ, thường xuyên hớt bọt. Nướng quế, hồi, thảo quả, đinh hương rồi cho vào
nồi cùng hành tây và gừng nướng ở khoảng 90 phút cuối. Nêm nước mắm, muối và
đường phèn vừa ăn. Lọc nước dùng qua rây để nước trong.

## Trần bánh phở và trình bày

Bánh phở trần qua nước sôi khoảng 10 đến 15 giây rồi xếp vào bát. Xếp thịt bò
chín và thịt bò tái lên trên. Rưới nước dùng đang sôi lên bát để thịt tái chín
tới. Ăn kèm hành lá, rau mùi, giá đỗ, chanh và ớt.

## Nước dùng phở bò

Nước dùng phở bò phải trong, ngọt thanh từ xương và thơm mùi quế hồi gừng
nướng. Không nên ninh lửa quá lớn vì nước dùng sẽ bị đục và mất vị ngọt.
"""

SAMPLE_UPLOAD = """# Thành phố Đà Nẵng

## Giới thiệu chung

Đà Nẵng là thành phố ven biển miền Trung Việt Nam, là trung tâm kinh tế, văn
hóa và du lịch của khu vực miền Trung. Đà Nẵng có bán đảo Sơn Trà, bãi biển Mỹ
Khê và sông Hàn chảy qua trung tâm thành phố.

## Cây cầu Rồng

Cầu Rồng bắc qua sông Hàn, khánh thành năm 2013. Cầu Rồng dài 666 mét, nổi
tiếng với hình dáng rồng và khả năng phun lửa, phun nước vào cuối tuần.

## Ẩm thực Đà Nẵng

Đà Nẵng nổi tiếng với mì Quảng, bánh xèo, gỏi cá Nam Ô và bánh tráng cuốn thịt
heo. Du khách thường ghé chợ Hàn và chợ Cồn để thưởng thức đặc sản địa phương.
"""


# ---------------------------------------------------------------------------
# Tiện ích
# ---------------------------------------------------------------------------

def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def read_env_file(path: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def wait_for_port(port: int, timeout: float = 30.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return True
        except OSError:
            time.sleep(0.15)
    return False


class Runner:
    def __init__(self) -> None:
        self.results: List[Dict[str, Any]] = []

    def check(self, name: str, condition: Any, detail: str = "") -> bool:
        ok = bool(condition)
        self.results.append({"name": name, "ok": ok, "detail": detail})
        prefix = "[PASS]" if ok else "[FAIL]"
        suffix = f" — {detail}" if detail else ""
        print(f"  {prefix} {name}{suffix}", flush=True)
        return ok

    def note(self, message: str) -> None:
        print(f"  [INFO] {message}", flush=True)

    def summary(self) -> int:
        failed = [r for r in self.results if not r["ok"]]
        print("\n" + "=" * 72)
        print(f"KẾT QUẢ: {len(self.results) - len(failed)}/{len(self.results)} kiểm tra PASS")
        if failed:
            print("Các kiểm tra FAIL:")
            for item in failed:
                print(f"  - {item['name']}: {item['detail']}")
        print("=" * 72)
        return 1 if failed else 0


# ---------------------------------------------------------------------------
# FreeLLMAPI giả (offline)
# ---------------------------------------------------------------------------

def embed_text(text: str, dim: int = DIM) -> List[float]:
    """Embedding giả lập theo bag-of-words + bigram có băm ổn định."""
    vec = [0.0] * dim
    tokens = re.findall(r"\w+", (text or "").lower(), flags=re.UNICODE)
    for index, token in enumerate(tokens):
        digest = hashlib.blake2b(token.encode("utf-8"), digest_size=8).digest()
        bucket = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if digest[4] & 1 else -1.0
        vec[bucket] += sign
        if index + 1 < len(tokens):
            bigram = f"{token}_{tokens[index + 1]}"
            digest2 = hashlib.blake2b(bigram.encode("utf-8"), digest_size=8).digest()
            bucket2 = int.from_bytes(digest2[:4], "big") % dim
            sign2 = 1.0 if digest2[4] & 1 else -1.0
            vec[bucket2] += 0.5 * sign2
    norm = math.sqrt(sum(value * value for value in vec))
    if norm == 0.0:
        vec[0] = 1.0
        return vec
    return [value / norm for value in vec]


class MockFreeLLMAPI:
    """FreeLLMAPI giả lập: /v1/models, /v1/embeddings, /v1/chat/completions (SSE)."""

    def __init__(self, api_key: str = SIM_API_KEY, default_family: str = "gemini-embedding-001") -> None:
        self.api_key = api_key
        self.default_family = default_family
        self.port: Optional[int] = None
        self._server: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.requests_log: List[Dict[str, Any]] = []
        self.embedding_mode = "ok"  # ok | fail_once | fail_always
        self._embedding_failures_left = 0

    def set_embedding_mode(self, mode: str) -> None:
        with self._lock:
            self.embedding_mode = mode
            self._embedding_failures_left = 1 if mode == "fail_once" else 0
            if mode == "ok":
                self._embedding_failures_left = 0

    # -- vòng đời ----------------------------------------------------------
    def start(self) -> "MockFreeLLMAPI":
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, fmt: str, *args: Any) -> None:  # im lặng
                return

            def _authorized(self) -> bool:
                return self.headers.get("Authorization", "") == f"Bearer {outer.api_key}"

            def _send_json(self, status: int, payload: Dict[str, Any], extra_headers: Optional[Dict[str, str]] = None) -> None:
                body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                for header_name, header_value in (extra_headers or {}).items():
                    self.send_header(header_name, header_value)
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
                self.close_connection = True

            def _record(self, path: str, payload: Any) -> None:
                with outer._lock:
                    outer.requests_log.append({"path": path, "payload": payload, "ts": time.time()})

            def _reject_auth(self) -> None:
                self._send_json(401, {"error": {"message": "Invalid API key", "type": "authentication_error"}})

            def do_GET(self) -> None:  # noqa: N802
                path = self.path.split("?", 1)[0]
                if path != "/v1/models":
                    self._send_json(404, {"error": {"message": "not found"}})
                    return
                if not self._authorized():
                    self._reject_auth()
                    return
                self._record(path, None)
                self._send_json(200, {
                    "object": "list",
                    "data": [
                        {"id": "auto", "object": "model", "owned_by": "router", "name": "Auto"},
                        {"id": "@cf/moonshotai/kimi-k2.6", "object": "model", "owned_by": "cloudflare", "name": "Kimi K2.6"},
                        {"id": "gemini-2.5-flash-lite", "object": "model", "owned_by": "google", "name": "Gemini 2.5 Flash-Lite"},
                        {"id": "gemini-embedding-001", "object": "model", "owned_by": "google", "name": "Gemini Embedding"},
                    ],
                })

            def do_POST(self) -> None:  # noqa: N802
                path = self.path.split("?", 1)[0]
                length = int(self.headers.get("Content-Length") or 0)
                raw = self.rfile.read(length) if length else b""
                try:
                    payload = json.loads(raw.decode("utf-8") or "{}")
                except Exception:
                    self._send_json(400, {"error": {"message": "invalid json"}})
                    return
                if not path.startswith("/v1/"):
                    self._send_json(404, {"error": {"message": "not found"}})
                    return
                if not self._authorized():
                    self._reject_auth()
                    return
                self._record(path, payload)
                if path == "/v1/embeddings":
                    self._handle_embeddings(payload)
                elif path == "/v1/chat/completions":
                    self._handle_chat(payload)
                else:
                    self._send_json(404, {"error": {"message": "not found"}})

            def _handle_embeddings(self, payload: Dict[str, Any]) -> None:
                model = str(payload.get("model") or "auto").strip() or "auto"
                family = outer.default_family if model == "auto" else model
                inputs = payload.get("input")
                if isinstance(inputs, str):
                    inputs = [inputs]
                if not isinstance(inputs, list) or not inputs:
                    self._send_json(400, {"error": {"message": "Invalid request: `input` is required", "type": "invalid_request_error"}})
                    return
                with outer._lock:
                    mode = outer.embedding_mode
                    should_fail = mode == "fail_always"
                    if mode == "fail_once" and outer._embedding_failures_left > 0:
                        outer._embedding_failures_left -= 1
                        should_fail = True
                if should_fail:
                    self._send_json(429, {
                        "error": {
                            "message": "embedding error: All providers for embedding family failed (last: upstream 429 quota/rate limit)",
                            "type": "rate_limit_error",
                        }
                    }, {"Retry-After": "1"})
                    return
                vectors = [embed_text(str(item)) for item in inputs]
                self._send_json(200, {
                    "object": "list",
                    "data": [{"object": "embedding", "index": i, "embedding": vector} for i, vector in enumerate(vectors)],
                    "model": family,
                    "provider": "mock",
                    "usage": {"prompt_tokens": len(inputs) * 8, "total_tokens": len(inputs) * 8},
                })

            def _handle_chat(self, payload: Dict[str, Any]) -> None:
                messages = payload.get("messages") or []
                prompt = "\n".join(str(m.get("content") or "") for m in messages)
                match = re.search(r"Ngữ cảnh:\s*(.*?)\n\s*Câu hỏi:", prompt, re.DOTALL)
                context_text = match.group(1) if match else ""
                if context_text.strip():
                    excerpt = " ".join(context_text.split())[:160]
                    answer = f"[MOCK-LLM] Theo tài liệu: {excerpt}"
                else:
                    answer = "[MOCK-LLM] Trả lời chung (không có ngữ cảnh tài liệu)."
                model = str(payload.get("model") or "auto")

                if not payload.get("stream"):
                    self._send_json(200, {
                        "id": "chatcmpl-mock",
                        "object": "chat.completion",
                        "model": model,
                        "choices": [{"index": 0, "message": {"role": "assistant", "content": answer}, "finish_reason": "stop"}],
                        "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
                    })
                    return

                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()
                pieces = [answer[i:i + 24] for i in range(0, len(answer), 24)] or [answer]
                for index, piece in enumerate(pieces):
                    delta: Dict[str, Any] = {"content": piece}
                    if index == 0:
                        delta["role"] = "assistant"
                    frame = {
                        "id": "chatcmpl-mock",
                        "object": "chat.completion.chunk",
                        "model": model,
                        "choices": [{"index": 0, "delta": delta, "finish_reason": None}],
                    }
                    self.wfile.write(("data: " + json.dumps(frame, ensure_ascii=False) + "\n\n").encode("utf-8"))
                    self.wfile.flush()
                final = {
                    "id": "chatcmpl-mock",
                    "object": "chat.completion.chunk",
                    "model": model,
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                }
                self.wfile.write(("data: " + json.dumps(final, ensure_ascii=False) + "\n\n").encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
                self.close_connection = True

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self._server.daemon_threads = True
        self.port = int(self._server.server_address[1])
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        return self

    def stop(self) -> None:
        if self._server is not None:
            self._server.shutdown()
            self._server.server_close()
            self._server = None

    # -- truy vấn log ------------------------------------------------------
    def requests_to(self, path: str) -> List[Dict[str, Any]]:
        with self._lock:
            return [item for item in self.requests_log if item["path"] == path]

    def clear_log(self) -> None:
        with self._lock:
            self.requests_log.clear()


# ---------------------------------------------------------------------------
# Backend trong sandbox
# ---------------------------------------------------------------------------

class SandboxBackend:
    def __init__(self, sandbox: Path, log_path: Path) -> None:
        self.sandbox = sandbox
        self.log_path = log_path
        self.proc: Optional[subprocess.Popen] = None
        self._log_handle: Optional[Any] = None

    def write_env(self, values: Dict[str, str]) -> None:
        lines = [f"{key}={value}" for key, value in values.items()]
        (self.sandbox / ".env").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def start(self, port: int) -> None:
        env = os.environ.copy()
        for key in list(env):
            if key.startswith((
                "FREELLMAPI_", "GEMINI_", "LLM_", "VECTOR_", "RAG_", "CHROMA_", "LIGHT_",
                "ADMIN_INITIAL_PASSWORD", "JWT_", "XIAOZHI_", "API_", "CORS_", "FLASK_",
            )):
                env.pop(key, None)
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONUTF8"] = "1"
        self._log_handle = open(self.log_path, "ab")
        self.proc = subprocess.Popen(
            [sys.executable, "api_server.py"],
            cwd=str(self.sandbox),
            env=env,
            stdout=self._log_handle,
            stderr=subprocess.STDOUT,
        )
        deadline = time.time() + 60
        while time.time() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError(
                    f"Backend thoát sớm (mã {self.proc.returncode}). Log cuối:\n{self.tail_log()}"
                )
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                    return
            except OSError:
                time.sleep(0.25)
        raise RuntimeError("Backend không lắng nghe kịp. Log cuối:\n" + self.tail_log())

    def stop(self) -> None:
        if self.proc is not None and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=10)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=5)
        if self._log_handle is not None:
            try:
                self._log_handle.close()
            except Exception:
                pass
            self._log_handle = None

    def tail_log(self, lines: int = 40) -> str:
        if not self.log_path.exists():
            return ""
        text = self.log_path.read_text(encoding="utf-8", errors="replace")
        return "\n".join(text.splitlines()[-lines:])


# ---------------------------------------------------------------------------
# Kịch bản kiểm thử
# ---------------------------------------------------------------------------

def derive_real_doc_queries(limit: int = 2) -> List[str]:
    """Lấy vài câu hỏi/đoạn thật từ data/datahoc/*.md để làm truy vấn kiểm thử."""
    docs_dir = ROOT / "data" / "datahoc"
    queries: List[str] = []
    for md_file in sorted(docs_dir.glob("*.md")):
        text = md_file.read_text(encoding="utf-8", errors="replace")
        candidate = ""
        for raw_line in text.splitlines():
            line = raw_line.strip().lstrip("#").strip()
            if len(line) >= 30 and "?" in line:
                candidate = line
                break
        if not candidate:
            for raw_line in text.splitlines():
                line = raw_line.strip().lstrip("#").strip()
                if len(line) >= 40:
                    candidate = line[:120]
                    break
        if candidate and candidate not in queries:
            queries.append(candidate)
        if len(queries) >= limit:
            break
    # Dự phòng nếu tài liệu thật quá ngắn / rỗng
    while len(queries) < limit:
        queries.append("Cách ninh nước dùng phở bò như thế nào?" if len(queries) == 1 else "Python là ngôn ngữ lập trình gì?")
    return queries


def prepare_sandbox(use_real_docs: bool) -> Path:
    sandbox = Path(tempfile.mkdtemp(prefix="xiaozhi_sim_"))
    for py_file in ROOT.glob("*.py"):
        shutil.copy2(py_file, sandbox / py_file.name)
    docs_dir = sandbox / "data" / "datahoc"
    docs_dir.mkdir(parents=True, exist_ok=True)
    if use_real_docs:
        source_docs = ROOT / "data" / "datahoc"
        md_files = sorted(source_docs.glob("*.md"))
        if not md_files:
            raise SystemExit(f"Không tìm thấy file .md nào trong {source_docs}")
        for md_file in md_files:
            shutil.copy2(md_file, docs_dir / md_file.name)
    else:
        (docs_dir / "python_co_ban.md").write_text(SAMPLE_PYTHON, encoding="utf-8")
        (docs_dir / "nau_pho_bo.md").write_text(SAMPLE_PHO, encoding="utf-8")
    return sandbox


def api(method: str, base: str, path: str, token: Optional[str] = None, timeout: float = 180, **kwargs: Any):
    import requests

    headers = dict(kwargs.pop("headers", {}) or {})
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return requests.request(method, base + path, headers=headers, timeout=timeout, **kwargs)


def sources_of(payload: Dict[str, Any]) -> List[str]:
    return [str((m or {}).get("source") or "") for m in (payload.get("matches") or [])]


def run_scenario(args: argparse.Namespace) -> int:
    import requests

    mode = args.mode
    use_real_docs = bool(args.real_docs)
    runner = Runner()
    print("=" * 72)
    print(f"XIAOZHI LOCAL SIMULATION — mode={mode}, docs={'real data/datahoc' if use_real_docs else 'synthetic'}")
    print("=" * 72)

    # ----- chuẩn bị cấu hình FreeLLMAPI ---------------------------------
    real_env: Dict[str, str] = {}
    if mode == "real":
        real_env = read_env_file(ROOT / ".env")
        gateway_url = (
            os.getenv("FREELLMAPI_URL")
            or real_env.get("FREELLMAPI_URL")
            or "http://localhost:3001/v1"
        ).strip().rstrip("/")
        gateway_key = (os.getenv("FREELLMAPI_KEY") or real_env.get("FREELLMAPI_KEY") or "").strip()
        embedding_model = (
            os.getenv("FREELLMAPI_EMBEDDING_MODEL")
            or real_env.get("FREELLMAPI_EMBEDDING_MODEL")
            or "gemini-embedding-001"
        ).strip()
        chat_model = (os.getenv("FREELLMAPI_MODEL") or real_env.get("FREELLMAPI_MODEL") or "auto").strip()
        if not gateway_key:
            print("Không tìm thấy FREELLMAPI_KEY trong .env hoặc biến môi trường.")
            return 2
    else:
        mock = MockFreeLLMAPI(api_key=SIM_API_KEY).start()
        gateway_url = f"http://127.0.0.1:{mock.port}/v1"
        gateway_key = SIM_API_KEY
        embedding_model = "gemini-embedding-001"
        chat_model = "auto"
        print(f"Mock FreeLLMAPI: {gateway_url}")

    sandbox = prepare_sandbox(use_real_docs)
    backend_port = free_port()
    backend_log = sandbox / "backend.log"
    base_url = f"http://127.0.0.1:{backend_port}"
    backend = SandboxBackend(sandbox, backend_log)

    base_env: Dict[str, str] = {
        "API_PORT": str(backend_port),
        "API_HOST": "127.0.0.1",
        "FLASK_DEBUG": "false",
        "FLASK_ENV": "production",
        "CORS_ALLOWED_ORIGINS": "*",
        "JWT_SECRET_KEY": secrets.token_urlsafe(48),
        "ADMIN_INITIAL_PASSWORD": SIM_ADMIN_PASSWORD,
        "LLM_PRIMARY": "freellmapi",
        "FREELLMAPI_URL": gateway_url,
        "FREELLMAPI_KEY": gateway_key,
        "FREELLMAPI_MODEL": chat_model,
        "GEMINI_TEMPERATURE": "0.1",
        "GEMINI_MAX_TOKENS": "600",
        "RAG_MODE": "true",
        "VECTOR_BACKEND": "sqlite",
        "FREELLMAPI_EMBEDDING_MODEL": embedding_model,
        "FREELLMAPI_EMBEDDING_BATCH_SIZE": "32",
        "CHROMA_PATH": "demo-rag-chroma",
        "LIGHT_VECTOR_DB_PATH": "demo-rag-chroma/light_rag.sqlite3",
    }
    backend.write_env(base_env)
    print(f"Sandbox: {sandbox}")
    print(f"Backend: {base_url}")

    token: Optional[str] = None

    def restart_backend(overrides: Optional[Dict[str, str]] = None) -> None:
        backend.stop()
        env_values = dict(base_env)
        if overrides:
            env_values.update(overrides)
        backend.write_env(env_values)
        backend.start(backend_port)

    def get_status() -> Dict[str, Any]:
        response = api("GET", base_url, "/api/vector/status", token=token, timeout=30)
        return {"http": response.status_code, **(response.json() if response.headers.get("content-type", "").startswith("application/json") else {})}

    def wait_chunks(predicate, timeout: float = 25.0) -> Optional[int]:
        deadline = time.time() + timeout
        last = None
        while time.time() < deadline:
            status = get_status()
            last = status.get("total_chunks")
            if predicate(last):
                return last
            time.sleep(0.5)
        return last

    try:
        # ----- 1. khởi động & xác thực ----------------------------------
        print("\n[1] Khởi động backend & xác thực")
        backend.start(backend_port)
        health = api("GET", base_url, "/api/health", timeout=15)
        runner.check("GET /api/health = 200", health.status_code == 200, f"status={health.status_code}")

        no_auth = api("GET", base_url, "/api/vector/status", timeout=15)
        runner.check("Không có token bị từ chối (401)", no_auth.status_code == 401, f"status={no_auth.status_code}")

        bad_login = api("POST", base_url, "/api/auth/login", json={"email": SIM_ADMIN_EMAIL, "password": "sai-mat-khau"}, timeout=15)
        runner.check("Đăng nhập sai mật khẩu = 401", bad_login.status_code == 401, f"status={bad_login.status_code}")

        login = api("POST", base_url, "/api/auth/login", json={"email": SIM_ADMIN_EMAIL, "password": SIM_ADMIN_PASSWORD}, timeout=15)
        login_body = login.json() if login.status_code == 200 else {}
        token = login_body.get("token")
        refresh_token = login_body.get("refresh_token")
        runner.check("Đăng nhập admin thành công", login.status_code == 200 and bool(token), f"status={login.status_code}")
        if not token:
            raise RuntimeError("Không đăng nhập được, dừng mô phỏng: " + login.text[:300])

        refreshed = api("POST", base_url, "/api/auth/refresh", json={"refresh_token": refresh_token}, timeout=15)
        refreshed_body = refreshed.json() if refreshed.status_code == 200 else {}
        runner.check(
            "Refresh token cấp access token mới",
            refreshed.status_code == 200 and bool(refreshed_body.get("token")),
            f"status={refreshed.status_code}",
        )
        if refreshed_body.get("token"):
            token = refreshed_body["token"]

        # ----- 2. trạng thái RAG ban đầu --------------------------------
        print("\n[2] Trạng thái RAG ban đầu")
        status = get_status()
        runner.check(
            "Backend RAG = freellmapi_sqlite, rag_available = True",
            status.get("http") == 200 and status.get("backend") == "freellmapi_sqlite" and status.get("rag_available") is True,
            f"status={status}",
        )
        runner.check("Chỉ mục ban đầu rỗng (total_chunks = 0)", status.get("total_chunks") == 0, f"total_chunks={status.get('total_chunks')}")

        # ----- 3. rebuild & idempotency ---------------------------------
        print("\n[3] Rebuild chỉ mục vector")
        started = time.time()
        rebuild = api("POST", base_url, "/api/vector/rebuild", token=token, timeout=900)
        rebuild_body = rebuild.json() if rebuild.headers.get("content-type", "").startswith("application/json") else {}
        runner.check(
            "POST /api/vector/rebuild = 200 và success=true",
            rebuild.status_code == 200 and rebuild_body.get("success") is True,
            f"status={rebuild.status_code} elapsed={time.time() - started:.1f}s body={str(rebuild_body)[:160]}",
        )

        status = get_status()
        base_chunks = int(status.get("total_chunks") or 0)
        runner.check("Đã index được chunks", base_chunks > 0, f"total_chunks={base_chunks}")
        runner.check(
            "embedding_family khớp cấu hình",
            status.get("embedding_family") == embedding_model,
            f"family={status.get('embedding_family')!r} expected={embedding_model!r}",
        )

        rebuild2 = api("POST", base_url, "/api/vector/rebuild", token=token, timeout=900)
        rebuild2_body = rebuild2.json() if rebuild2.headers.get("content-type", "").startswith("application/json") else {}
        runner.check(
            "Rebuild lần 2 = 200 (embeddings lấy từ cache)",
            rebuild2.status_code == 200 and rebuild2_body.get("success") is True,
            f"status={rebuild2.status_code}",
        )
        status2 = get_status()
        runner.check(
            "Rebuild lặp lại không nhân đôi chunks",
            status2.get("total_chunks") == base_chunks,
            f"before={base_chunks} after={status2.get('total_chunks')}",
        )
        sync = api("POST", base_url, "/api/vector/sync", token=token, timeout=900)
        status3 = get_status()
        runner.check(
            "POST /api/vector/sync = 200 và giữ nguyên số chunks",
            sync.status_code == 200 and status3.get("total_chunks") == base_chunks,
            f"status={sync.status_code} chunks={status3.get('total_chunks')}",
        )

        # ----- 4. tìm kiếm RAG ------------------------------------------
        print("\n[4] Tìm kiếm RAG (/api/search)")

        def rag_search(query: str, **extra: Any):
            payload = {"query": query, **extra}
            return api("POST", base_url, "/api/search", token=token, json=payload, timeout=300)

        if use_real_docs:
            q1_text, q2_text = derive_real_doc_queries(2)
            runner.note(f"Truy vấn lấy từ tài liệu thật: {q1_text[:90]}")
        else:
            q1_text = "Python là ngôn ngữ lập trình gì?"
            q2_text = "Cách ninh nước dùng phở bò như thế nào?"

        q1 = rag_search(q1_text)
        q1_body = q1.json() if q1.status_code == 200 else {}
        runner.check("RAG q1 (Python) = 200", q1.status_code == 200, f"status={q1.status_code} body={q1.text[:160]}")
        runner.check("RAG q1 có matches", bool(q1_body.get("matches")), f"matches={len(q1_body.get('matches') or [])}")
        if not use_real_docs:
            runner.check("RAG q1 top match đúng tài liệu Python", sources_of(q1_body)[:1] == ["python_co_ban.md"], f"top={sources_of(q1_body)[:3]}")
        msg1 = str(q1_body.get("message") or "")
        runner.check("RAG q1 có câu trả lời từ LLM", bool(msg1.strip()), f"len={len(msg1)}")
        if mode == "mock":
            runner.check("RAG q1 câu trả lời đến từ mock LLM", "[MOCK-LLM]" in msg1, msg1[:120])
            chat_reqs = mock.requests_to("/v1/chat/completions")
            last_prompt = ""
            if chat_reqs:
                last_prompt = "\n".join(str(m.get("content") or "") for m in (chat_reqs[-1]["payload"].get("messages") or []))
            prompt_needle = "Python" if not use_real_docs else q1_text.split()[0]
            runner.check(
                "Prompt gửi LLM có chứa ngữ cảnh tài liệu",
                "Ngữ cảnh:" in last_prompt and (prompt_needle in last_prompt or not use_real_docs),
                f"prompt_len={len(last_prompt)}",
            )
        else:
            runner.check(
                "RAG q1 không báo lỗi LLM",
                not msg1.startswith("❌") and "Lỗi khi gọi" not in msg1 and "tạm thời đạt giới hạn" not in msg1,
                msg1[:160],
            )
            runner.note(f"Câu trả lời thật ({len(msg1)} ký tự): {msg1[:160].replace(chr(10), ' ')}...")

        q2 = rag_search(q2_text)
        q2_body = q2.json() if q2.status_code == 200 else {}
        runner.check("RAG q2 (phở bò) = 200", q2.status_code == 200, f"status={q2.status_code}")
        runner.check("RAG q2 có matches", bool(q2_body.get("matches")), f"matches={len(q2_body.get('matches') or [])}")
        if not use_real_docs:
            runner.check("RAG q2 top match đúng tài liệu phở bò", sources_of(q2_body)[:1] == ["nau_pho_bo.md"], f"top={sources_of(q2_body)[:3]}")

        q3 = rag_search("zzzz qqqq xxxx khong lien quan")
        runner.check("RAG câu hỏi vô nghĩa vẫn trả 200 (không crash)", q3.status_code == 200, f"status={q3.status_code} body={q3.text[:120]}")

        if mode == "mock":
            mock.clear_log()
        q4 = rag_search("Hôm nay trời đẹp không?", mode="general")
        q4_body = q4.json() if q4.status_code == 200 else {}
        runner.check("Chế độ general = 200 và không trả matches", q4.status_code == 200 and not q4_body.get("matches"), f"status={q4.status_code} matches={len(q4_body.get('matches') or [])}")
        if mode == "mock":
            chat_reqs = mock.requests_to("/v1/chat/completions")
            general_prompt = ""
            if chat_reqs:
                general_prompt = "\n".join(str(m.get("content") or "") for m in (chat_reqs[-1]["payload"].get("messages") or []))
            runner.check(
                "General mode không gửi ngữ cảnh tài liệu vào prompt",
                bool(general_prompt) and "Ngữ cảnh:" not in general_prompt and "Hôm nay trời đẹp không?" in general_prompt,
                f"prompt_len={len(general_prompt)}",
            )

        # ----- 5. các endpoint phụ trợ ----------------------------------
        print("\n[5] Các endpoint phụ trợ")
        models_resp = api("GET", base_url, "/api/settings/available-models", token=token, timeout=30)
        models_body = models_resp.json() if models_resp.status_code == 200 else {}
        runner.check(
            "GET /api/settings/available-models = 200 và có model",
            models_resp.status_code == 200 and bool(models_body.get("models")),
            f"status={models_resp.status_code} models={len(models_body.get('models') or [])}",
        )
        stats_resp = api("GET", base_url, "/api/documents/stats", token=token, timeout=30)
        runner.check("GET /api/documents/stats = 200", stats_resp.status_code == 200, f"status={stats_resp.status_code} body={stats_resp.text[:120]}")
        rag_toggle = api("GET", base_url, "/api/settings/rag-mode", token=token, timeout=30)
        runner.check("GET /api/settings/rag-mode = 200", rag_toggle.status_code == 200, f"status={rag_toggle.status_code} body={rag_toggle.text[:120]}")

        # ----- 6. upload + index + search + delete ----------------------
        print("\n[6] Upload tài liệu mới → tự index → tìm kiếm → xoá")
        upload = api(
            "POST", base_url, "/api/documents/upload", token=token, timeout=60,
            files={"file": ("da_nang.md", SAMPLE_UPLOAD.encode("utf-8"), "text/markdown")},
        )
        upload_body = upload.json() if upload.headers.get("content-type", "").startswith("application/json") else {}
        runner.check("POST /api/documents/upload = 200", upload.status_code == 200 and upload_body.get("success") is True, f"status={upload.status_code} body={str(upload_body)[:160]}")
        indexed_name = upload_body.get("indexed_filename") or ""
        if indexed_name:
            after_upload_chunks = wait_chunks(lambda value: value is not None and value > base_chunks, timeout=30)
            runner.check(
                "Upload xong tự động index thêm chunks",
                after_upload_chunks is not None and after_upload_chunks > base_chunks,
                f"before={base_chunks} after={after_upload_chunks}",
            )
            uq = rag_search("Cầu Rồng ở Đà Nẵng dài bao nhiêu mét?")
            uq_body = uq.json() if uq.status_code == 200 else {}
            runner.check("Tìm kiếm tài liệu vừa upload = 200", uq.status_code == 200, f"status={uq.status_code}")
            runner.check(
                "Kết quả tìm kiếm có tài liệu vừa upload",
                any(indexed_name == src or indexed_name in src for src in sources_of(uq_body)),
                f"indexed={indexed_name} sources={sources_of(uq_body)[:4]}",
            )

            import urllib.parse

            delete = api("DELETE", base_url, "/api/documents/" + urllib.parse.quote(indexed_name, safe=""), token=token, timeout=60)
            delete_body = delete.json() if delete.headers.get("content-type", "").startswith("application/json") else {}
            runner.check("DELETE tài liệu vừa upload = 200", delete.status_code == 200 and delete_body.get("success") is True, f"status={delete.status_code} body={str(delete_body)[:160]}")
            after_delete_chunks = wait_chunks(lambda value: value is not None and value == base_chunks, timeout=30)
            runner.check(
                "Xoá tài liệu dọn sạch chunks tương ứng",
                after_delete_chunks == base_chunks,
                f"expected={base_chunks} got={after_delete_chunks}",
            )
        else:
            runner.check("Upload trả về indexed_filename", False, str(upload_body)[:200])

        # ----- 7. FreeLLMAPI không gọi được -----------------------------
        print("\n[7] FreeLLMAPI không phản hồi (cổng chết) → phải suy giảm nhẹ nhàng")
        dead_url = f"http://127.0.0.1:{free_port()}/v1"
        restart_backend({"FREELLMAPI_URL": dead_url})
        dead_status = get_status()
        runner.check(
            "Status khi FreeLLMAPI chết: backend vẫn báo available (chỉ kiểm tra cấu hình)",
            dead_status.get("http") == 200 and dead_status.get("backend") == "freellmapi_sqlite",
            f"status={dead_status}",
        )
        started = time.time()
        dead_search = rag_search(q1_text)
        elapsed = time.time() - started
        dead_body = dead_search.json() if dead_search.status_code == 200 else {}
        runner.check(
            "Search khi FreeLLMAPI chết không crash (200) và vẫn có kết quả lexical",
            dead_search.status_code == 200 and bool(dead_body.get("matches")),
            f"status={dead_search.status_code} matches={len(dead_body.get('matches') or [])} elapsed={elapsed:.1f}s",
        )
        if not use_real_docs:
            runner.check(
                "Khi embeddings lỗi vẫn tìm được tài liệu đúng bằng lexical",
                sources_of(dead_body)[:1] == ["python_co_ban.md"],
                f"top={sources_of(dead_body)[:3]}",
            )
        runner.check(
            "Gateway chết thì báo lỗi nhanh (không thử lần lượt 7 model)",
            elapsed < 15.0,
            f"elapsed={elapsed:.1f}s (giới hạn 15s)",
        )
        dead_msg = str(dead_body.get("message") or "")
        runner.check(
            "Thông báo lỗi khi gateway chết rõ ràng cho người dùng",
            "FreeLLMAPI" in dead_msg,
            dead_msg[:140],
        )

        # ----- 8. thiếu FREELLMAPI_KEY ----------------------------------
        print("\n[8] Thiếu FREELLMAPI_KEY → RAG không khả dụng, tự chuyển general")
        restart_backend({"FREELLMAPI_KEY": ""})
        no_key_status = get_status()
        runner.check(
            "Status báo backend=none, rag_available=False",
            no_key_status.get("http") == 200 and no_key_status.get("backend") == "none" and no_key_status.get("rag_available") is False,
            f"status={no_key_status}",
        )
        import time as _time

        _started = _time.time()
        no_key_search = rag_search("Python là ngôn ngữ lập trình gì?")
        _no_key_elapsed = _time.time() - _started
        no_key_body = no_key_search.json() if no_key_search.status_code == 200 else {}
        runner.check("Search khi thiếu key vẫn trả 200 (tự chuyển general)", no_key_search.status_code == 200, f"status={no_key_search.status_code} body={no_key_search.text[:120]}")
        no_key_msg = str(no_key_body.get("message") or "")
        runner.check(
            "Thiếu key (401) báo lỗi xác thực rõ ràng, không thử lần lượt 7 model",
            "FreeLLMAPI" in no_key_msg and "xác thực" in no_key_msg and _no_key_elapsed < 15.0,
            f"elapsed={_no_key_elapsed:.1f}s msg={no_key_msg[:120]}",
        )
        after_401_models = api("GET", base_url, "/api/settings/available-models", token=token, timeout=30)
        after_401_body = after_401_models.json() if after_401_models.status_code == 200 else {}
        runner.check(
            "Lỗi 401 không đánh dấu model nào là hết quota",
            len(after_401_body.get("models") or []) >= 2,
            f"models={[m.get('id') for m in (after_401_body.get('models') or [])]}",
        )

        # ----- 9. embeddings 429: retry, báo lỗi, không xoá chỉ mục cũ ----
        if mode == "mock":
            print("\n[9] FreeLLMAPI embeddings 429 → retry, báo lỗi rõ ràng, giữ nguyên chỉ mục cũ")
            mock.clear_log()
            mock.set_embedding_mode("fail_always")
            restart_backend()  # cache embeddings trong process bị xoá nên rebuild thực sự gọi lại API
            _started = _time.time()
            fail_rebuild = api("POST", base_url, "/api/vector/rebuild", token=token, timeout=300)
            fail_elapsed = _time.time() - _started
            fail_body = fail_rebuild.json() if fail_rebuild.headers.get("content-type", "").startswith("application/json") else {}
            fail_text = str(fail_body.get("error") or fail_body.get("message") or "")
            runner.check(
                "Rebuild khi embeddings luôn 429 trả 500 (không báo thành công giả)",
                fail_rebuild.status_code == 500 and fail_body.get("success") is False and bool(fail_text),
                f"status={fail_rebuild.status_code} body={str(fail_body)[:180]}",
            )
            runner.check(
                "Lỗi rebuild nêu rõ 429 + gợi ý cách khắc phục",
                "429" in fail_text and "FREELLMAPI_EMBEDDING_MODEL" in fail_text,
                fail_text[-220:],
            )
            emb_attempts = len(mock.requests_to("/v1/embeddings"))
            runner.check(
                "Có retry 429 trước khi bỏ cuộc (≥4 lần gọi embeddings)",
                emb_attempts >= 4,
                f"embedding_calls={emb_attempts} elapsed={fail_elapsed:.1f}s",
            )
            preserved_status = get_status()
            runner.check(
                "Chỉ mục cũ vẫn nguyên vẹn sau rebuild thất bại (không bị xoá trắng)",
                preserved_status.get("total_chunks") == base_chunks and preserved_status.get("embedding_family") == embedding_model,
                f"status={preserved_status}",
            )
            preserved_search = rag_search(q1_text)
            preserved_body = preserved_search.json() if preserved_search.status_code == 200 else {}
            runner.check(
                "Tìm kiếm vẫn hoạt động bình thường sau rebuild thất bại",
                preserved_search.status_code == 200 and bool(preserved_body.get("matches")),
                f"status={preserved_search.status_code} matches={len(preserved_body.get('matches') or [])}",
            )

            mock.clear_log()
            mock.set_embedding_mode("fail_once")
            restart_backend()
            retry_rebuild = api("POST", base_url, "/api/vector/rebuild", token=token, timeout=300)
            retry_body = retry_rebuild.json() if retry_rebuild.headers.get("content-type", "").startswith("application/json") else {}
            retry_calls = len(mock.requests_to("/v1/embeddings"))
            runner.check(
                "429 tạm thời: tự retry rồi rebuild thành công",
                retry_rebuild.status_code == 200 and retry_body.get("success") is True and retry_calls >= 2,
                f"status={retry_rebuild.status_code} embedding_calls={retry_calls}",
            )
            after_retry_status = get_status()
            runner.check(
                "Sau retry thành công chunks và family đúng",
                after_retry_status.get("total_chunks") == base_chunks and after_retry_status.get("embedding_family") == embedding_model,
                f"status={after_retry_status}",
            )
            mock.set_embedding_mode("ok")

        # ----- 10. đổi embedding family khi đã index ---------------------
        if mode == "mock":
            print("\n[10] Đổi embedding family khi chỉ mục đã tồn tại")
            mock.clear_log()
            restart_backend({"FREELLMAPI_EMBEDDING_MODEL": "other-family"})
            mismatch_status = get_status()
            runner.check(
                "Status vẫn hiển thị family cũ đã index",
                mismatch_status.get("embedding_family") == embedding_model and mismatch_status.get("total_chunks") == base_chunks,
                f"status={mismatch_status}",
            )
            mismatch_search = rag_search(derive_real_doc_queries(1)[0] if use_real_docs else "phở")
            mismatch_body = mismatch_search.json() if mismatch_search.status_code == 200 else {}
            runner.check(
                "Search khi lệch family vẫn trả 200 (bỏ qua vector, dùng lexical)",
                mismatch_search.status_code == 200 and bool(mismatch_body.get("matches")),
                f"status={mismatch_search.status_code} matches={len(mismatch_body.get('matches') or [])}",
            )
            emb_reqs = mock.requests_to("/v1/embeddings")
            runner.check(
                "Lệch family được chặn trước khi gọi embeddings (không trộn vector)",
                mismatch_status.get("requires_rebuild") is True and not emb_reqs,
                f"embedding_calls={len(emb_reqs)}",
            )
            mismatch_rebuild = api("POST", base_url, "/api/vector/rebuild", token=token, timeout=900)
            after_family = get_status()
            runner.check(
                "Rebuild với family mới thành công và cập nhật family",
                mismatch_rebuild.status_code == 200 and after_family.get("embedding_family") == "other-family" and after_family.get("total_chunks", 0) > 0,
                f"rebuild={mismatch_rebuild.status_code} status={after_family}",
            )
            mismatch_search2 = rag_search("Python là ngôn ngữ lập trình gì?")
            ms2_body = mismatch_search2.json() if mismatch_search2.status_code == 200 else {}
            runner.check(
                "Search sau rebuild với family mới hoạt động",
                mismatch_search2.status_code == 200 and bool(ms2_body.get("matches")),
                f"status={mismatch_search2.status_code} top={sources_of(ms2_body)[:2]}",
            )

    except Exception as exc:  # noqa: BLE001
        runner.check("Kịch bản chạy không lỗi ngoài dự kiến", False, f"{type(exc).__name__}: {exc}")
        print("\n--- Log backend (cuối) ---")
        print(backend.tail_log(60))
    finally:
        backend.stop()
        if mode == "mock":
            try:
                mock.stop()
            except Exception:
                pass

    # ----- log backend: cảnh báo/lỗi đáng chú ý -------------------------
    log_text = backend_log.read_text(encoding="utf-8", errors="replace") if backend_log.exists() else ""
    error_lines = [line for line in log_text.splitlines() if " - ERROR - " in line or "Traceback" in line]
    print(f"\nLog backend: {backend_log} ({len(log_text.splitlines())} dòng, {len(error_lines)} dòng ERROR)")
    for line in error_lines[-8:]:
        print("  ", line[:220])
    if error_lines and not runner.results:
        pass

    if args.keep:
        print(f"Sandbox giữ lại tại: {sandbox} (log: {backend_log})")
    else:
        shutil.rmtree(sandbox, ignore_errors=True)
    return runner.summary()


def main() -> int:
    parser = argparse.ArgumentParser(description="Chạy giả lập backend Xiaozhi + RAG trong sandbox tạm.")
    parser.add_argument("--mode", choices=["mock", "real"], default="mock", help="mock = FreeLLMAPI giả offline; real = FreeLLMAPI thật trong .env")
    parser.add_argument("--real-docs", action="store_true", help="Copy data/datahoc/*.md thật vào sandbox thay cho tài liệu mẫu")
    parser.add_argument("--keep", action="store_true", help="Giữ lại thư mục sandbox sau khi chạy")
    args = parser.parse_args()
    try:
        import requests  # noqa: F401
    except ImportError:
        print("Thiếu thư viện requests. Cài bằng: pip install -r requirements-termux.txt")
        return 2
    return run_scenario(args)


if __name__ == "__main__":
    sys.exit(main())
