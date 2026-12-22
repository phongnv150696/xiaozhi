"""Portable online embeddings and SQLite vector storage, without ML dependencies."""
from array import array
from contextlib import contextmanager
import json
import math
import os
import sqlite3
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from operator import mul
from pathlib import Path

import requests


@dataclass
class Document:
    page_content: str
    metadata: dict = field(default_factory=dict)


class RecursiveCharacterTextSplitter:
    def __init__(self, chunk_size=400, chunk_overlap=100, **kwargs):
        if not 0 <= chunk_overlap < chunk_size:
            raise ValueError("Require 0 <= overlap < chunk size")
        self.size, self.overlap = chunk_size, chunk_overlap
        self.separators = kwargs.get("separators", ["\n\n", "\n", " ", ""])

    def split_text(self, text):
        chunks, start = [], 0
        while start < len(text):
            end = min(start + self.size, len(text))
            if end < len(text):
                for sep in self.separators:
                    if not sep:
                        continue
                    boundary = text.rfind(sep, start + self.size // 2, end)
                    if boundary >= 0:
                        end = boundary + len(sep)
                        break
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end == len(text):
                break
            start = max(start + 1, end - self.overlap)
        return chunks

    def split_documents(self, documents):
        return [Document(chunk, dict(doc.metadata)) for doc in documents
                for chunk in self.split_text(doc.page_content)]


def family():
    return os.getenv("FREELLMAPI_EMBEDDING_MODEL", "gemini-embedding-001")


def online_embeddings(texts):
    result = []
    size = max(1, int(os.getenv("FREELLMAPI_EMBEDDING_BATCH_SIZE", "32")))
    for start in range(0, len(texts), size):
        batch = list(texts[start:start + size])
        for attempt in range(5):
            response = requests.post(
                os.getenv("FREELLMAPI_URL", "http://127.0.0.1:3001/v1").rstrip("/") + "/embeddings",
                headers={"Authorization": "Bearer " + os.getenv("FREELLMAPI_KEY", "")},
                json={"model": family(), "input": batch}, timeout=(10, 120),
            )
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < 4:
                    delay = min(5 * 2 ** attempt, 30)
                    retry_after = response.headers.get("Retry-After")
                    if retry_after:
                        try:
                            delay = max(0, float(retry_after))
                        except ValueError:
                            try:
                                delay = max(0, (parsedate_to_datetime(retry_after) - datetime.now(timezone.utc)).total_seconds())
                            except (ValueError, TypeError):
                                pass
                    response.close()
                    time.sleep(delay)
                    continue
            try:
                if response.status_code == 429:
                    raise RuntimeError("FreeLLMAPI embeddings 429: đã hết lượt retry. Chờ hết giới hạn, giảm FREELLMAPI_EMBEDDING_BATCH_SIZE hoặc kiểm tra quota của FREELLMAPI_EMBEDDING_MODEL; đổi model cần rebuild chỉ mục.")
                response.raise_for_status()
                data = sorted(response.json()["data"], key=lambda item: item["index"])
                if [item["index"] for item in data] != list(range(len(batch))):
                    raise ValueError("Embedding response has missing or duplicate indices")
                for item in data:
                    vector = [float(x) for x in item["embedding"]]
                    norm = math.sqrt(sum(x * x for x in vector))
                    if not vector or not math.isfinite(norm) or norm == 0:
                        raise ValueError("Invalid embedding vector")
                    result.append([x / norm for x in vector])
            finally:
                response.close()
            break
    if result and any(len(vector) != len(result[0]) for vector in result):
        raise ValueError("Inconsistent embedding dimensions")
    return result


class SQLiteManager:
    def __init__(self, config):
        self.config = config
        self.path = Path(os.getenv("LIGHT_VECTOR_DB_PATH", str(Path(config.CHROMA_PATH) / "light_rag.sqlite3"))).resolve()
        self.lock = threading.RLock()
        self._rebuild_lock = threading.Lock()
        self.local = threading.local()
        self._initialized = set()
        self._cache = None
        self._cache_path = None

    def _target_path(self):
        return getattr(self.local, "path", self.path)

    def _is_main_path(self):
        return self._target_path() == self.path

    def _initialize(self, path):
        # Schema setup runs once per database file; only the main (live) index
        # uses WAL. Staging indexes stay in rollback-journal mode so the final
        # os.replace() swaps a single self-contained file.
        path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(str(path), timeout=30)
        try:
            if path == self.path:
                db.execute("PRAGMA journal_mode=WAL")
            db.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS chunks (id TEXT PRIMARY KEY, document TEXT, metadata TEXT, vector TEXT)")
            stored = db.execute("SELECT value FROM meta WHERE key='family'").fetchone()
            if stored and stored[0] != family():
                raise RuntimeError("Embedding family changed; rebuild vector index first")
            if not stored:
                db.execute("INSERT OR IGNORE INTO meta VALUES ('family', ?)", (family(),))
                db.commit()
        finally:
            db.close()

    def connect(self):
        path = self._target_path()
        with self.lock:
            if not (path.exists() and path in self._initialized):
                self._initialize(path)
                self._initialized.add(path)
        db = sqlite3.connect(str(path), timeout=30)
        try:
            db.execute("PRAGMA busy_timeout=30000")
            db.execute("PRAGMA synchronous=NORMAL")
            stored = db.execute("SELECT value FROM meta WHERE key='family'").fetchone()
            if stored and stored[0] != family():
                raise RuntimeError("Embedding family changed; rebuild vector index first")
        except Exception:
            db.close()
            raise
        return db

    @contextmanager
    def connection(self):
        db = self.connect()
        try:
            with db:
                yield db
        finally:
            db.close()

    def _invalidate_cache(self):
        self._cache = None
        self._cache_path = None

    def _load_cache(self):
        # Caller holds self.lock. Vectors are kept as compact float32 arrays
        # (~12 KB/vector at 3072 dims) and metadata JSON stays undecoded until
        # a chunk actually lands in the top-k results.
        if self._cache is not None and self._cache_path == self.path:
            return self._cache
        with self.connection() as db:
            rows = db.execute("SELECT id, document, metadata, vector FROM chunks").fetchall()
        cache = [(ident, doc, meta, array("f", json.loads(vector)))
                 for ident, doc, meta, vector in rows]
        self._cache = cache
        self._cache_path = self.path
        return cache

    def _clear_wal_sidecars(self):
        for suffix in ("-wal", "-shm"):
            sidecar = Path(str(self.path) + suffix)
            try:
                sidecar.unlink(missing_ok=True)
            except OSError as exc:
                raise RuntimeError(f"Không thể thay chỉ mục: {sidecar.name} đang được mở ({exc})") from exc

    def _enable_wal(self, path):
        db = sqlite3.connect(str(path), timeout=30)
        try:
            db.execute("PRAGMA journal_mode=WAL")
        finally:
            db.close()

    def get_collection(self):
        return self

    def count(self):
        with self.lock, self.connection() as db:
            return db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]

    def get(self, include=None, **kwargs):
        with self.lock, self.connection() as db:
            rows = db.execute("SELECT id, document, metadata FROM chunks").fetchall()
        return {"ids": [r[0] for r in rows], "documents": [r[1] for r in rows],
                "metadatas": [json.loads(r[2]) for r in rows]}

    def upsert(self, documents, metadatas, ids, embeddings):
        if not (len(documents) == len(metadatas) == len(ids) == len(embeddings)):
            raise ValueError("Mismatched vector store inputs")
        with self.lock:
            with self.connection() as db:
                old = db.execute("SELECT vector FROM chunks LIMIT 1").fetchone()
                dimension = len(json.loads(old[0])) if old else (len(embeddings[0]) if embeddings else 0)
                if any(len(v) != dimension for v in embeddings):
                    raise ValueError("Embedding dimension changed; rebuild index")
                db.executemany("INSERT OR REPLACE INTO chunks VALUES (?, ?, ?, ?)",
                               [(i, d, json.dumps(m, ensure_ascii=False), json.dumps(list(v)))
                                for i, d, m, v in zip(ids, documents, metadatas, embeddings)])
            if self._is_main_path():
                self._invalidate_cache()

    def query(self, query_embeddings, n_results=12, **kwargs):
        if self._is_main_path():
            with self.lock:
                cache = self._load_cache()
        else:
            # Staging index (rebuild in this thread): bypass the live cache.
            with self.connection() as db:
                rows = db.execute("SELECT id, document, metadata, vector FROM chunks").fetchall()
            cache = [(ident, doc, meta, array("f", json.loads(vector)))
                     for ident, doc, meta, vector in rows]
        by_id = {row[0]: row for row in cache}
        output = {key: [] for key in ("ids", "documents", "metadatas", "distances")}
        for query in query_embeddings:
            scored = []
            for ident, _doc, _meta, vector in cache:
                if len(vector) != len(query):
                    raise ValueError("Embedding dimension mismatch; rebuild index")
                scored.append((1 - sum(map(mul, query, vector)), ident))
            scored.sort(key=lambda row: row[0])
            selected = scored[:n_results]
            ids = [row[1] for row in selected]
            output["ids"].append(ids)
            output["documents"].append([by_id[ident][1] for ident in ids])
            output["metadatas"].append([json.loads(by_id[ident][2]) for ident in ids])
            output["distances"].append([row[0] for row in selected])
        return output

    def delete(self, ids=None, where=None):
        with self.lock:
            with self.connection() as db:
                if ids is None:
                    ids = [i for i, raw in db.execute("SELECT id, metadata FROM chunks")
                           if all(json.loads(raw).get(k) == v for k, v in (where or {}).items())]
                db.executemany("DELETE FROM chunks WHERE id=?", [(i,) for i in ids])
            if self._is_main_path():
                self._invalidate_cache()

    def get_stats(self):
        # Read persisted identity even if configuration now requests another family.
        if not self.path.exists():
            return {"total_chunks": 0, "backend": "freellmapi_sqlite", "embedding_family": family()}
        with self.lock:
            db = sqlite3.connect(str(self.path), timeout=30)
            try:
                stored = db.execute("SELECT value FROM meta WHERE key='family'").fetchone()
                count = db.execute("SELECT COUNT(*) FROM chunks").fetchone()[0]
            finally:
                db.close()
        return {"total_chunks": count, "backend": "freellmapi_sqlite",
                "embedding_family": stored[0] if stored else None,
                "requires_rebuild": bool(stored and stored[0] != family())}

    def get_ingested_documents(self):
        grouped = {}
        for meta in self.get()["metadatas"]:
            source = meta.get("source", "unknown")
            item = grouped.setdefault(source, {"source": source, "path": meta.get("path", ""),
                                               "file_type": meta.get("file_type", "markdown"), "chunks": 0})
            item["chunks"] += 1
        return list(grouped.values())

    def get_ingested_paths(self):
        try:
            return {str(Path(m["path"]).resolve()) for m in self.get()["metadatas"] if m.get("path")}
        except RuntimeError:
            return set()

    def reset_collection(self):
        with self.lock:
            with self.connection() as db:
                db.execute("DELETE FROM chunks")
            if self._is_main_path():
                self._invalidate_cache()
        return True, "SQLite index cleared"

    def rebuild(self, ingest, empty=False):
        # Build the staging database without self.lock so searches keep using
        # the live index while embeddings are fetched; only the final swap (and
        # cache invalidation) happens under self.lock.
        with self._rebuild_lock:
            staging = self.path.with_name(self.path.name + ".rebuilding")
            state = Path(self.config.VECTOR_SYNC_STATE_FILE)
            previous_state = state.read_bytes() if state.exists() else None
            try:
                staging.unlink(missing_ok=True)
                self._initialized.discard(staging)
                self.local.path = staging
                with self.connection():
                    pass
                ok, message = (True, "Empty index rebuilt") if empty else ingest()
                if not ok:
                    raise RuntimeError(message)
                with self.lock:
                    self._clear_wal_sidecars()
                    os.replace(staging, self.path)
                    self._enable_wal(self.path)
                    self._invalidate_cache()
                return True, message
            except Exception as exc:
                if previous_state is not None:
                    state.write_bytes(previous_state)
                else:
                    state.unlink(missing_ok=True)
                return False, str(exc)
            finally:
                del self.local.path
                self._initialized.discard(staging)
                staging.unlink(missing_ok=True)
