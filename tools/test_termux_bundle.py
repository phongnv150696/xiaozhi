"""Private transfer archive tests using synthetic secrets/data only."""
import importlib.util
import json
import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("termux_bundle", ROOT / "deploy/termux/build_bundle.py")
bundle = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bundle)


class BundleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "source"
        self.output = Path(self.tmp.name) / "output"
        for relative in bundle.RUNTIME_FILES:
            self.write(relative, "fixture\n")
        for relative in ("security_config.py", "deploy/termux/check_env.py"):
            self.write(relative, (ROOT / relative).read_text(encoding="utf-8"))
        self.write(".env", "FREELLMAPI_KEY=synthetic-private-key\nAPP_ENV=development\n")
        for relative in (
            "freellmapi/.env", "freellmapi/package.json", "freellmapi/package-lock.json",
            "freellmapi/server/package.json", "freellmapi/server/tsconfig.json",
            "freellmapi/shared/package.json", "freellmapi/client/package.json", "freellmapi/LICENSE",
            "freellmapi/server/dist/index.js", "freellmapi/server/src/index.ts",
            "freellmapi/shared/types.ts", "data/datahoc/sample.md",
            "data/audio_templates/sample.wav", "data/tmp/device_configs.json",
            "data/.config.yaml", "document_owners.json",
        ):
            self.write(relative, "fixture\n")
        for relative in ("xiaozhi_auth.sqlite3", "freellmapi/server/data/freeapi.db"):
            path = self.root / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE test (value TEXT)")
            db.execute("INSERT INTO test VALUES ('snapshot-data')")
            db.commit()
            db.close()

    def write(self, relative, text):
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_full_bundle_preserves_env_and_snapshots_wal_without_artifacts(self):
        excluded = (
            ".venv/sentinel", "node_modules/sentinel", ".git/config", "logs/test.log",
            "demo-rag-chroma/light_rag.sqlite3", "lookup_vector_sync_state.json",
            "data/tmp/property_graph_context.json", "freellmapi/server/dist/node_modules/sentinel",
            "freellmapi/server/src/__tests__/sentinel.ts",
        )
        for relative in excluded:
            self.write(relative, "MUST NOT BE PACKED")
        original_env = (self.root / ".env").read_bytes()
        # Keep a WAL connection alive to verify backup includes committed data
        # that has not been copied into the main database file yet.
        db = sqlite3.connect(self.root / "xiaozhi_auth.sqlite3")
        try:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("INSERT INTO test VALUES ('from-wal')")
            db.commit()
            archive = bundle.build_bundle(self.root, self.output)
        finally:
            db.close()
        self.assertEqual((self.root / ".env").read_bytes(), original_env)
        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
            self.assertEqual(zf.read("xiaozhi/.env"), original_env)
            for relative in excluded:
                self.assertNotIn("xiaozhi/" + relative, names)
            self.assertFalse(any(n.endswith(("-wal", "-shm", ".node", ".pyc")) for n in names))
            self.assertIn("xiaozhi/freellmapi/server/data/freeapi.db", names)
            self.assertIn("xiaozhi/data/datahoc/sample.md", names)
            self.assertIn("xiaozhi/data/audio_templates/sample.wav", names)
            manifest = zf.read("xiaozhi/TRANSFER_MANIFEST.json").decode("utf-8")
            self.assertNotIn("synthetic-private-key", manifest)
            self.assertTrue(json.loads(manifest)["contains_secrets"])
            snapshot = Path(self.tmp.name) / "snapshot.db"
            snapshot.write_bytes(zf.read("xiaozhi/xiaozhi_auth.sqlite3"))
        db = sqlite3.connect(snapshot)
        try:
            self.assertEqual(db.execute("SELECT value FROM test ORDER BY rowid").fetchall(),
                             [("snapshot-data",), ("from-wal",)])
            self.assertEqual(db.execute("PRAGMA quick_check").fetchone()[0], "ok")
        finally:
            db.close()

    def test_optional_gateway_and_audio_can_be_omitted(self):
        archive = bundle.build_bundle(self.root, self.output, include_gateway=False, include_audio=False)
        with zipfile.ZipFile(archive) as zf:
            self.assertFalse(any("/freellmapi/" in n or "/audio_templates/" in n for n in zf.namelist()))
            self.assertIn("xiaozhi/.env", zf.namelist())

    def test_missing_gateway_build_does_not_leave_partial_archive(self):
        (self.root / "freellmapi/server/dist/index.js").unlink()
        with self.assertRaises(FileNotFoundError):
            bundle.build_bundle(self.root, self.output)
        self.assertEqual(list(self.output.glob("*.zip")), [])


if __name__ == "__main__":
    unittest.main()
