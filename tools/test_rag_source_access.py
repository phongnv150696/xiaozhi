"""Offline source-authorization regressions; no backend imports or API calls."""
import ast
from pathlib import Path
from types import SimpleNamespace
from typing import Dict, List, Optional
import unittest
from unittest.mock import Mock


ROOT = Path(__file__).resolve().parents[1]


def section(source):
    return {
        "id": source + "::child", "parent_id": source + "::parent",
        "source": source, "file_stem": Path(source).stem,
        "parent_title": source, "parent_content": "parent " + source,
        "content": "child " + source, "path": "/fixtures/" + source,
    }


def load_search(sections, semantic=False):
    tree = ast.parse((ROOT / "xiaozhi_lookup_backend.py").read_text(encoding="utf-8-sig"))
    functions = [node for node in tree.body if isinstance(node, ast.FunctionDef)
                 and node.name in {"search_datahoc", "fulfill_lookup_query"}]
    namespace = {
        "List": List, "Dict": Dict, "Optional": Optional,
        "normalize_lookup_analysis_data": lambda value: {
            "intent": {"name": "general_lookup"}, "context": {},
        },
        "get_datahoc_index": Mock(return_value={"sections": sections}),
        "build_lookup_search_context": Mock(return_value={}),
        "score_indexed_section": Mock(side_effect=lambda sec, *args: {
            **sec, "lexical_score": 1.0 if not semantic else 0.0,
        }),
        "should_run_semantic_retrieval": Mock(return_value=semantic),
        "query_vector_store": Mock(return_value={
            "metadatas": [[{"id": sec["id"], "source": sec["source"]} for sec in sections]],
            "distances": [[0.1 for _ in sections]],
        }),
        "rerank_match_candidates": Mock(side_effect=lambda matches, *args, **kwargs: matches),
        "build_not_found_message": Mock(return_value="No authorized document found."),
        "normalize_lookup_fulfillment_data": lambda value: value,
        "config": SimpleNamespace(
            HYBRID_VECTOR_RESULTS=10, HYBRID_VECTOR_RESULTS_DETAILED=10,
            HYBRID_SKIP_VECTOR_SCORE=100,
            DIRECT_LOOKUP_RESULTS=10, DIRECT_LOOKUP_RESULTS_DETAILED=10,
        ),
    }
    exec(compile(ast.Module(body=functions, type_ignores=[]), "source_access_functions", "exec"), namespace)
    return namespace


class SourceAccessTests(unittest.TestCase):
    def test_empty_or_blank_allowlist_denies_before_index_or_retrieval(self):
        for allowed in ([], [""], [" ", None]):
            for semantic in (False, True):
                with self.subTest(allowed=allowed, semantic=semantic):
                    ns = load_search([section("unowned.md")], semantic)
                    self.assertEqual(ns["search_datahoc"]("query", allowed_sources=allowed), [])
                    for name in ("get_datahoc_index", "score_indexed_section", "query_vector_store"):
                        ns[name].assert_not_called()

    def test_empty_allowlist_produces_no_match_fulfillment(self):
        ns = load_search([section("bundled.md")], semantic=True)
        result = ns["fulfill_lookup_query"]("query", allowed_sources=[])
        self.assertEqual(result["matches"], [])
        self.assertEqual(result["fulfillment"]["matches_count"], 0)
        self.assertEqual(result["message"], "No authorized document found.")
        ns["query_vector_store"].assert_not_called()

    def test_exact_allowlist_restricts_lexical_and_vector_results(self):
        for semantic in (False, True):
            with self.subTest(semantic=semantic):
                ns = load_search([section("other.md"), section("owned.md")], semantic)
                matches = ns["search_datahoc"]("query", allowed_sources=["owned.md"])
                self.assertEqual([m["source"] for m in matches], ["owned.md"])
                scored = [call.args[0]["source"] for call in ns["score_indexed_section"].call_args_list]
                self.assertEqual(scored, ["owned.md"])
                if semantic:
                    ns["query_vector_store"].assert_called_once()
                    self.assertEqual(matches[0]["vector_rank"], 1)

    def test_filename_variants_and_stems_do_not_grant_access(self):
        for allowed in (["RESUME.md"], ["resume"], ["résumé.md"], ["missing.md"]):
            for semantic in (False, True):
                with self.subTest(allowed=allowed, semantic=semantic):
                    ns = load_search([section("resume.md")], semantic)
                    self.assertEqual(ns["search_datahoc"]("query", allowed_sources=allowed), [])
                    ns["query_vector_store"].assert_not_called()

    def test_internal_none_and_omitted_allowlist_preserve_search(self):
        for kwargs in ({}, {"allowed_sources": None}):
            for semantic in (False, True):
                with self.subTest(kwargs=kwargs, semantic=semantic):
                    ns = load_search([section("bundled.md")], semantic)
                    matches = ns["search_datahoc"]("query", **kwargs)
                    self.assertEqual([m["source"] for m in matches], ["bundled.md"])

    def test_dataset_filter_does_not_expand_authorized_sources(self):
        ns = load_search([section("chinh_tri_owned.md"), section("quan_su_other.md")], True)
        self.assertEqual(ns["search_datahoc"](
            "query", dataset="quan_su", allowed_sources=["chinh_tri_owned.md"],
        ), [])
        ns["query_vector_store"].assert_not_called()


if __name__ == "__main__":
    unittest.main()
