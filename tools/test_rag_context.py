"""Offline parent-context regression without importing backend runtime services."""
import ast
from pathlib import Path
import re
import unittest

from light_rag import Document, RecursiveCharacterTextSplitter


ROOT = Path(__file__).resolve().parents[1]
FUNCTION_NAMES = {
    "_is_heading_only_content",
    "_merge_heading_only_sections",
    "split_markdown_sections",
    "split_markdown_parent_child",
}


def load_splitter_functions():
    tree = ast.parse((ROOT / "xiaozhi_lookup_backend.py").read_text(encoding="utf-8-sig"))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in FUNCTION_NAMES]
    namespace = {
        "Path": Path, "List": list, "Tuple": tuple, "Document": Document,
        "re": re, "RecursiveCharacterTextSplitter": RecursiveCharacterTextSplitter,
        "normalize_search_text": str.lower,
        "extract_search_tokens": lambda text, **kwargs: text.lower().split(),
        "QUESTION_STOPWORDS": set(),
        "config": type("Config", (), {"LEXICAL_INDEX_MAX_TOKENS": 1000}),
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), "backend_functions", "exec"), namespace)
    return namespace["split_markdown_sections"], namespace["split_markdown_parent_child"]


class ParentContextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        split_sections, split_parent_child = load_splitter_functions()
        cls.split_sections = staticmethod(split_sections)
        cls.split_parent_child = staticmethod(split_parent_child)

    def test_short_markdown_preserves_sibling_facts(self):
        fixture = ROOT / "tools/fixtures/ui_rag_sample.md"
        entries, documents = self.split_parent_child(
            fixture.read_text(encoding="utf-8"), fixture)
        self.assertTrue(entries)
        for entry in entries:
            for fact in ("45 ngay", "Nguyen Minh An", "12 phut", "SM-27"):
                self.assertIn(fact, entry["parent_content"])
        self.assertEqual(len({entry["parent_id"] for entry in entries}), 1)
        self.assertTrue(documents)

    def test_long_markdown_never_returns_heading_only_parent(self):
        sections = []
        facts = []
        for index in range(1, 13):
            fact = f"MA-SO-{index:02d} co thoi han {index * 7} ngay"
            facts.append(fact)
            body = (f"Quy trinh so {index} ap dung cho bo phan van hanh. " * 8) + fact
            sections.append(f"## Muc {index}\n\n{body}")
        # H1 and one H2 are wrappers with children but no direct body text.
        long_text = "# Tai lieu van hanh tong hop\n\n## Phan A\n\n### Muc 1\n\n"
        long_text += sections[0].split("\n\n", 1)[1]
        long_text += "\n\n" + "\n\n".join(sections[1:])
        long_text += "\n\n## Muc cuoi khong co noi dung"
        self.assertGreater(len(long_text), 2000)

        entries, documents = self.split_parent_child(long_text, Path("long_fixture.md"))
        self.assertGreater(len({entry["parent_id"] for entry in entries}), 1)
        self.assertTrue(documents)
        for entry in entries:
            meaningful = [
                line for line in entry["parent_content"].splitlines()
                if line.strip() and not line.strip().startswith("#")
            ]
            self.assertTrue(meaningful, f"heading-only parent: {entry['parent_id']}")
        combined_parents = "\n".join(entry["parent_content"] for entry in entries)
        for fact in facts:
            self.assertIn(fact, combined_parents)
        self.assertIn("Tai lieu van hanh tong hop", entries[0]["parent_content"])
        self.assertIn("Muc cuoi khong co noi dung", combined_parents)
        for document in documents:
            self.assertTrue(document.metadata.get("parent_content", "").strip())


if __name__ == "__main__":
    unittest.main()
