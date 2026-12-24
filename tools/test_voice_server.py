"""Pure voice-server helper tests; no audio devices or network required."""
import ast
import hmac
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest


ROOT = Path(__file__).resolve().parents[1]


def load_helpers(env_values=None):
    values = env_values or {}
    tree = ast.parse((ROOT / "voice_server.py").read_text(encoding="utf-8"))
    names = {
        "_split_long_segment", "split_tts_chunks", "trim_tts_text",
        "_opus_library_candidates", "_authorization_header", "websocket_authorized",
    }
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    namespace = {
        "re": re, "os": os, "hmac": hmac, "Path": Path,
        "env": lambda name, default="": values.get(name, default),
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "voice_helpers", "exec"), namespace)
    return namespace


class VoiceHelperTests(unittest.TestCase):
    def test_split_tts_chunks_preserves_text_and_respects_limit(self):
        helpers = load_helpers()
        text = ("Câu thứ nhất khá ngắn. " * 4) + ("Một câu rất dài " * 20).strip() + "!"
        chunks = helpers["split_tts_chunks"](text, max_chars=60)
        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(len(chunk) <= 60 for chunk in chunks))
        self.assertEqual(" ".join(chunks), " ".join(text.split()))

    def test_split_tts_chunks_handles_short_and_empty_text(self):
        helpers = load_helpers()
        self.assertEqual(helpers["split_tts_chunks"]("  Xin chào bạn.  "), ["Xin chào bạn."])
        self.assertEqual(helpers["split_tts_chunks"]("   "), [])

    def test_split_tts_chunks_strips_markdown_and_emoji(self):
        helpers = load_helpers()
        text = "**Xin chào** bạn 😀\n- _Trợ lý_ giáo dục `chính trị`!"
        self.assertEqual(helpers["split_tts_chunks"](text), ["Xin chào bạn Trợ lý giáo dục chính trị!"])

    def test_opus_library_candidates_prefers_explicit_and_prefix_paths(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            prefix = root / "usr"
            (prefix / "lib").mkdir(parents=True)
            (prefix / "lib" / "libopus.so").write_bytes(b"fixture")
            custom = root / "custom"
            custom.mkdir()
            (custom / "libopus.so.0").write_bytes(b"fixture")
            ld_dir = root / "ld"
            ld_dir.mkdir()
            (ld_dir / "libopus.so.0").write_bytes(b"fixture")
            helpers = load_helpers({
                "PREFIX": str(prefix), "OPUS_LIBRARY_DIR": str(custom),
                "LD_LIBRARY_PATH": str(ld_dir),
            })
            candidates = helpers["_opus_library_candidates"]()
            self.assertEqual(
                [str(path) for path in candidates[:3]],
                [str(custom / "libopus.so.0"), str(prefix / "lib" / "libopus.so"),
                 str(ld_dir / "libopus.so.0")],
            )

    def test_optional_websocket_token_matches_bearer_or_raw_token(self):
        def fake(headers):
            return SimpleNamespace(request=SimpleNamespace(headers=headers))

        disabled = load_helpers({})
        self.assertTrue(disabled["websocket_authorized"](fake({})))

        helpers = load_helpers({"VOICE_WS_TOKEN": "secret-token"})
        self.assertTrue(helpers["websocket_authorized"](fake({"Authorization": "Bearer secret-token"})))
        self.assertTrue(helpers["websocket_authorized"](fake({"Authorization": "secret-token"})))
        self.assertFalse(helpers["websocket_authorized"](fake({})))
        self.assertFalse(helpers["websocket_authorized"](fake({"Authorization": "Bearer wrong"})))
        legacy = SimpleNamespace(request_headers={"Authorization": "Bearer secret-token"})
        self.assertTrue(helpers["websocket_authorized"](legacy))


if __name__ == "__main__":
    unittest.main()
