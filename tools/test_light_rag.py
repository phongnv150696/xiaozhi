"""Offline adapter regression tests: python -m unittest discover -s tools -p test_light_rag.py."""
import os
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from light_rag import SQLiteManager, online_embeddings


class SQLiteTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.env = patch.dict(os.environ, {
            "LIGHT_VECTOR_DB_PATH": str(root / "vectors.db"),
            "FREELLMAPI_EMBEDDING_MODEL": "family-a",
        })
        self.env.start()
        self.state = root / "state.json"
        self.manager = SQLiteManager(SimpleNamespace(
            CHROMA_PATH=str(root), VECTOR_SYNC_STATE_FILE=str(self.state)))
        self.manager.upsert(["old"], [{"path": "old.md"}], ["1"], [[1.0, 0.0]])

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_failed_rebuild_restores_index_and_state(self):
        self.state.write_bytes(b"old state")

        def ingest():
            self.manager.upsert(["new"], [{}], ["2"], [[0.0, 1.0]])
            self.state.write_bytes(b"new state")
            return False, "ingest failed"

        self.assertFalse(self.manager.rebuild(ingest)[0])
        self.assertEqual(self.manager.get()["documents"], ["old"])
        self.assertEqual(self.state.read_bytes(), b"old state")
        self.assertFalse(self.manager.path.with_name("vectors.db.rebuilding").exists())

    def test_successful_rebuild_replaces_database(self):
        def ingest():
            self.manager.upsert(["new"], [{}], ["2"], [[0.0, 1.0]])
            return True, "ok"
        self.assertTrue(self.manager.rebuild(ingest)[0])
        self.assertEqual(self.manager.get()["documents"], ["new"])

    def test_family_mismatch_preserves_persisted_identity(self):
        with patch.dict(os.environ, {"FREELLMAPI_EMBEDDING_MODEL": "family-b"}):
            self.assertTrue(self.manager.get_stats()["requires_rebuild"])
            self.assertEqual(self.manager.get_stats()["embedding_family"], "family-a")
            with self.assertRaises(RuntimeError):
                self.manager.get()

    def test_dimension_mismatch_is_atomic(self):
        with self.assertRaises(ValueError):
            self.manager.upsert(["bad"], [{}], ["2"], [[1.0]])
        self.assertEqual(self.manager.count(), 1)

    def test_query_cache_is_invalidated_by_writes(self):
        self.assertEqual(self.manager.query([[1.0, 0.0]])["ids"][0], ["1"])
        self.manager.upsert(["new"], [{"path": "new.md"}], ["2"], [[0.0, 1.0]])
        result = self.manager.query([[0.0, 1.0]])
        self.assertEqual(result["ids"][0][0], "2")
        self.assertEqual(result["metadatas"][0][0], {"path": "new.md"})
        self.manager.delete(ids=["2"])
        self.assertEqual(self.manager.query([[0.0, 1.0]])["ids"][0], ["1"])
        self.manager.reset_collection()
        self.assertEqual(self.manager.query([[1.0, 0.0]])["ids"][0], [])

    def test_query_keeps_serving_old_index_during_rebuild(self):
        started, release = threading.Event(), threading.Event()

        def ingest():
            self.manager.upsert(["new"], [{}], ["2"], [[0.0, 1.0]])
            started.set()
            release.wait(5)
            return True, "ok"

        rebuild_result, query_result = [], []
        rebuilder = threading.Thread(target=lambda: rebuild_result.append(self.manager.rebuild(ingest)))
        rebuilder.start()
        self.assertTrue(started.wait(3))
        querier = threading.Thread(target=lambda: query_result.append(self.manager.query([[1.0, 0.0]])))
        querier.start()
        querier.join(timeout=2)
        blocked = querier.is_alive()
        release.set()
        rebuilder.join(timeout=5)
        querier.join(timeout=5)
        self.assertFalse(blocked, "Truy vấn bị chặn trong lúc rebuild")
        self.assertEqual(query_result[0]["documents"][0], ["old"])
        self.assertEqual(rebuild_result[0], (True, "ok"))
        self.assertEqual(self.manager.query([[0.0, 1.0]])["documents"][0], ["new"])

    def test_database_uses_wal_after_rebuild_and_leaves_no_sidecars(self):
        def ingest():
            self.manager.upsert(["new"], [{}], ["2"], [[0.0, 1.0]])
            return True, "ok"

        self.assertTrue(self.manager.rebuild(ingest)[0])
        with self.manager.connection() as db:
            self.assertEqual(db.execute("PRAGMA journal_mode").fetchone()[0].lower(), "wal")
        self.assertEqual(self.manager.query([[0.0, 1.0]])["ids"][0], ["2"])
        self.assertFalse(self.manager.path.with_name("vectors.db-wal").exists())
        self.assertFalse(self.manager.path.with_name("vectors.db-shm").exists())
        self.assertFalse(self.manager.path.with_name("vectors.db.rebuilding").exists())


class EmbeddingTests(unittest.TestCase):
    def response(self, data):
        response = Mock(status_code=200)
        response.json.return_value = {"data": data}
        return response

    def test_normalizes_and_orders_response(self):
        response = self.response([{"index": 1, "embedding": [0, 2]},
                                  {"index": 0, "embedding": [3, 0]}])
        with patch("light_rag.requests.post", return_value=response):
            self.assertEqual(online_embeddings(["a", "b"]), [[1, 0], [0, 1]])
        response.close.assert_called_once()

    def test_invalid_responses_close_connection(self):
        for data in ([{"index": 1, "embedding": [1]}],
                     [{"index": 0, "embedding": [0, 0]}],
                     [{"index": 0, "embedding": [float("nan")]}]):
            with self.subTest(data=data):
                response = self.response(data)
                with patch("light_rag.requests.post", return_value=response):
                    with self.assertRaises(ValueError):
                        online_embeddings(["a"])
                response.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
