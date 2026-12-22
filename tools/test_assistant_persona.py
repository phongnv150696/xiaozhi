"""Prompt persona regressions without importing backend runtime services."""
import ast
from pathlib import Path
from typing import Dict, List, Optional
import unittest


ROOT = Path(__file__).resolve().parents[1]
PERSONA = (
    "Bạn là Trợ lý giáo dục chính trị, hỗ trợ học tập và tra cứu tài liệu giáo dục chính trị.\n"
    "Xưng “tôi”, gọi người dùng là “bạn”.\n"
    "Không tự giới thiệu ở đầu mỗi câu trả lời; chỉ giới thiệu khi được hỏi.\n"
)


def load_prompt_functions():
    tree = ast.parse((ROOT / "xiaozhi_lookup_backend.py").read_text(encoding="utf-8-sig"))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in {"format_conversation_history", "get_optimized_prompt"}]
    namespace = {
        "List": List, "Dict": Dict, "Optional": Optional,
        "normalize_search_text": str.lower,
        "COUNT_QUERY_KEYWORDS": ("bao nhiêu", "có mấy"),
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), "prompt_functions", "exec"), namespace)
    return namespace


class AssistantPersonaTests(unittest.TestCase):
    def setUp(self):
        self.functions = load_prompt_functions()

    def test_persona_in_general_rag_and_voice_prompts(self):
        for mode in ("general", "rag", "voice_rag"):
            for model in ("auto", "gemini", "groq", "nvidia", "mistral"):
                with self.subTest(mode=mode, model=model):
                    prompt = self.functions["get_optimized_prompt"](
                        model, "Dữ kiện mẫu: 45 ngày.", "Thời hạn là gì?",
                        False, False, response_mode=mode,
                    )
                    self.assertTrue(prompt.startswith(PERSONA))
                    self.assertNotIn("Xiaozhi", prompt)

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


if __name__ == "__main__":
    unittest.main()
