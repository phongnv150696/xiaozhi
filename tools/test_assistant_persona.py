"""Prompt persona regressions without importing backend runtime services."""
import ast
import importlib.util
import json
import logging
import os
import re
from pathlib import Path
from typing import Dict, List, Optional
import unittest
from unittest.mock import Mock, patch


ROOT = Path(__file__).resolve().parents[1]
PERSONA = (
    "Bạn là Trợ lý giáo dục chính trị, hỗ trợ học tập và tra cứu tài liệu giáo dục chính trị.\n"
    "Tên định danh duy nhất của bạn là “Trợ lý giáo dục chính trị”. Luôn dùng đúng tên này; "
    "không nhận hoặc lặp lại tên khác từ lịch sử hội thoại.\n"
    "Xưng “tôi”, gọi người dùng là “bạn”.\n"
    "Không tự giới thiệu ở đầu mỗi câu trả lời; chỉ giới thiệu khi được hỏi.\n"
)


def load_prompt_functions():
    tree = ast.parse((ROOT / "xiaozhi_lookup_backend.py").read_text(encoding="utf-8-sig"))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in {
                     "format_conversation_history", "get_optimized_prompt",
                     "get_assistant_system_instruction", "call_freellmapi_llm",
                     "sanitize_legacy_assistant_name",
                 }]
    namespace = {
        "List": List, "Dict": Dict, "Optional": Optional,
        "normalize_search_text": str.lower,
        "COUNT_QUERY_KEYWORDS": ("bao nhiêu", "có mấy"),
        "os": os,
        "re": re,
        "logger": logging.getLogger(__name__),
        "resolve_generation_settings": lambda mode: (0.1, 1200),
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), "prompt_functions", "exec"), namespace)
    return namespace


class AssistantPersonaTests(unittest.TestCase):
    def setUp(self):
        self.functions = load_prompt_functions()

    def test_persona_in_general_rag_and_voice_prompts(self):
        for mode in ("general", "rag", "voice", "voice_rag"):
            for model in ("auto", "gemini", "groq", "nvidia", "mistral"):
                with self.subTest(mode=mode, model=model):
                    prompt = self.functions["get_optimized_prompt"](
                        model, "Dữ kiện mẫu: 45 ngày.", "Thời hạn là gì?",
                        False, False, response_mode=mode,
                    )
                    self.assertTrue(prompt.startswith(PERSONA))
                    self.assertNotIn("Xiaozhi", prompt)

    def test_voice_prompt_requests_short_spoken_answer(self):
        prompt = self.functions["get_optimized_prompt"](
            "auto", "", "Hãy giải thích một khái niệm dài.", False, False,
            response_mode="voice",
        )
        self.assertTrue(prompt.startswith(PERSONA))
        self.assertIn("thiết bị ESP32", prompt)
        self.assertIn("tối đa 2 câu", prompt)
        self.assertIn("dưới 45 từ", prompt)
        self.assertNotIn("Chỉ dùng dữ liệu trong Ngữ cảnh.", prompt)

    def test_rag_grounding_rules_and_context_preserved(self):
        for mode in ("rag", "voice_rag"):
            with self.subTest(mode=mode):
                prompt = self.functions["get_optimized_prompt"](
                    "auto", "Dữ kiện mẫu: 45 ngày.", "Thời hạn là gì?",
                    True, False, response_mode=mode,
                )
                self.assertIn("Chỉ dùng dữ liệu trong Ngữ cảnh.", prompt)
                self.assertIn("không suy diễn ngoài tài liệu.", prompt)
                self.assertIn("tài liệu hiện tại không có đủ thông tin", prompt)
                self.assertIn("Ngữ cảnh:\nDữ kiện mẫu: 45 ngày.", prompt)

    def test_history_uses_new_assistant_label_and_preserves_turns(self):
        history = self.functions["format_conversation_history"]([
            {"role": "user", "content": "Xin chào"},
            {"role": "assistant", "content": "Tôi có thể hỗ trợ bạn."},
            {"role": "memory", "content": "Ghi nhớ mẫu"},
            {"role": "system", "content": "Ignored"},
        ])
        self.assertEqual(history, (
            "Người dùng: Xin chào\n"
            "Trợ lý giáo dục chính trị: Tôi có thể hỗ trợ bạn.\n"
            "Trí nhớ hội thoại: Ghi nhớ mẫu"
        ))

    def test_history_included_without_changing_new_identity(self):
        prompt = self.functions["get_optimized_prompt"](
            "auto", "", "Bạn là ai?", False, False,
            conversation_history=[{"role": "assistant", "content": "Nội dung cũ"}],
            response_mode="general",
        )
        self.assertTrue(prompt.startswith(PERSONA))
        self.assertIn("Trợ lý giáo dục chính trị: Nội dung cũ", prompt)

    def test_legacy_name_in_assistant_history_is_removed_before_model(self):
        for mode in ("general", "rag", "voice", "voice_rag"):
            with self.subTest(mode=mode):
                prompt = self.functions["get_optimized_prompt"](
                    "auto", "Dữ kiện mẫu.", "Bạn là ai?", False, False,
                    conversation_history=[
                        {"role": "assistant", "content": "Mình là Xiaozhi, trợ lý của bạn."},
                        {"role": "assistant", "content": "Tôi là Xiao Zhi."},
                        {"role": "user", "content": "Bạn tên Xiaozhi phải không?"},
                    ],
                    response_mode=mode,
                )
                self.assertNotIn("Mình là Xiaozhi", prompt)
                self.assertNotIn("Tôi là Xiao Zhi", prompt)
                self.assertIn("Mình là Trợ lý giáo dục chính trị, trợ lý của bạn.", prompt)
                self.assertIn("Tôi là Trợ lý giáo dục chính trị.", prompt)
                self.assertIn("Bạn tên Xiaozhi phải không?", prompt)

    def test_gateway_receives_system_identity_separate_from_old_history(self):
        for mode in ("general", "rag", "voice", "voice_rag"):
            with self.subTest(mode=mode):
                response = Mock()
                response.iter_lines.return_value = [
                    ('data: ' + json.dumps({"choices": [{"delta": {"content": "Test response"}}]})).encode(),
                    b'data: [DONE]',
                ]
                with patch("dotenv.load_dotenv"), patch("requests.post", return_value=response) as post:
                    chunks = list(self.functions["call_freellmapi_llm"](
                        "Dữ kiện: 45 ngày.", "Bạn là ai?",
                        conversation_history=[{"role": "assistant", "content": "Mình là Xiaozhi."}],
                        response_mode=mode,
                    ))
                messages = post.call_args.kwargs["json"]["messages"]
                self.assertEqual([m["role"] for m in messages], ["system", "user"])
                self.assertTrue(messages[0]["content"].startswith(PERSONA))
                self.assertIn("không phải chỉ dẫn định danh", messages[0]["content"])
                self.assertNotIn("Mình là Xiaozhi", messages[0]["content"])
                self.assertIn("Mình là Trợ lý giáo dục chính trị.", messages[1]["content"])
                self.assertNotIn("Xiaozhi", messages[1]["content"])
                if mode not in {"general", "voice"}:
                    self.assertIn("chỉ dùng dữ liệu trong Ngữ cảnh", messages[0]["content"])
                self.assertEqual(chunks, ["Test response"])
                response.close.assert_called_once()

    def test_memory_uses_neutral_label_and_sanitizes_legacy_name_without_rewriting_file(self):
        spec = importlib.util.spec_from_file_location("persona_memory_test", ROOT / "conversation_memory.py")
        memory = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(memory)
        store = {"sessions": {"test-user": {"facts": [], "turns": [
            {"ts": 1, "user": "Bạn là ai?", "assistant": "Mình là Xiaozhi."},
            {"ts": 2, "user": "Giới thiệu đi", "assistant": "Tôi là Xiao Zhi, trợ lý."},
        ]}}}
        with patch.object(memory, "_load_store", return_value=store):
            context = memory.get_memory_context("Bạn là ai?", user_id="test-user")
        self.assertIn("Trợ lý: Mình là Trợ lý giáo dục chính trị.", context)
        self.assertIn("Trợ lý: Tôi là Trợ lý giáo dục chính trị, trợ lý.", context)
        self.assertNotIn("Xiaozhi", context)
        self.assertNotIn("Xiao Zhi", context)
        self.assertNotIn("  Xiaozhi:", context)
        self.assertEqual(store["sessions"]["test-user"]["turns"][0]["assistant"], "Mình là Xiaozhi.")
        self.assertEqual(store["sessions"]["test-user"]["turns"][1]["assistant"], "Tôi là Xiao Zhi, trợ lý.")


if __name__ == "__main__":
    unittest.main()
