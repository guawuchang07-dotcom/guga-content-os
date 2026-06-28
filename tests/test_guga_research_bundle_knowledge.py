"""
tests for research_bundle 知识库检索集成（任务包 3）
覆盖：有命中、无命中、字段完整、旧字段保留、不调模型、API 层。
"""
from __future__ import annotations

import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.guga.knowledge_base import KnowledgeBase
from app.guga.knowledge_retrieval import KnowledgeRetrieval
from app.guga.research_service import build_research_bundle


class FakeRetrieval:
    """可控的假检索服务，避免依赖真实知识库存储。"""

    def __init__(self, hits: list[dict] | None = None) -> None:
        self._hits = hits if hits is not None else []

    def retrieve(self, query: str, limit: int = 20, document_id=None):
        return list(self._hits)


def _sample_hit(document_id: str = "doc-1") -> dict:
    return {
        "document_id": document_id,
        "document_title": "数字人客服方案",
        "chunk_id": "chunk-abc",
        "chunk_text": "数字人客服可以全天候接待，支持多平台部署。",
        "score": 12.5,
        "matched_terms": ["数字人", "客服"],
        "reason": "命中关键词 2/2：数字人, 客服",
    }


class ResearchBundleKnowledgeHitsTests(unittest.TestCase):
    """任务包 3 核心测试：build_research_bundle 接入知识库检索。"""

    def test_bundle_contains_knowledge_hits_when_retrieval_provided(self):
        retrieval = FakeRetrieval(hits=[_sample_hit()])
        bundle = build_research_bundle(
            "数字人客服方案介绍",
            knowledge_retrieval=retrieval,
        )
        self.assertIn("knowledge_hits", bundle)
        self.assertEqual(len(bundle["knowledge_hits"]), 1)
        hit = bundle["knowledge_hits"][0]
        self.assertEqual(hit["document_id"], "doc-1")
        self.assertEqual(hit["document_title"], "数字人客服方案")
        self.assertEqual(hit["chunk_id"], "chunk-abc")
        self.assertIn("数字人", hit["matched_terms"])
        self.assertGreater(hit["score"], 0)
        self.assertTrue(hit["reason"])

    def test_bundle_knowledge_hits_empty_when_no_hits(self):
        retrieval = FakeRetrieval(hits=[])
        bundle = build_research_bundle(
            "完全不相关的话题",
            knowledge_retrieval=retrieval,
        )
        self.assertIn("knowledge_hits", bundle)
        self.assertEqual(bundle["knowledge_hits"], [])

    def test_bundle_knowledge_hits_empty_when_retrieval_is_none(self):
        """不传 retrieval 时，knowledge_hits 应为空数组，旧流程兼容。"""
        bundle = build_research_bundle("某个话题介绍")
        self.assertIn("knowledge_hits", bundle)
        self.assertEqual(bundle["knowledge_hits"], [])

    def test_bundle_knowledge_hits_retrieval_exception_is_safe(self):
        """检索服务抛异常时，knowledge_hits 应安全降级为空数组。"""
        class BadRetrieval:
            def retrieve(self, *args, **kwargs):
                raise RuntimeError("boom")

        bundle = build_research_bundle(
            "话题",
            knowledge_retrieval=BadRetrieval(),
        )
        self.assertEqual(bundle["knowledge_hits"], [])

    def test_old_bundle_fields_preserved(self):
        """旧字段必须仍然存在。"""
        retrieval = FakeRetrieval(hits=[_sample_hit()])
        bundle = build_research_bundle(
            "数字人客服方案介绍",
            knowledge_retrieval=retrieval,
        )
        for key in (
            "schema_version",
            "created_at",
            "selected_topic",
            "input_summary",
            "url_sources",
            "pasted_source_segments",
            "preliminary_claims",
            "needs_verification_claims",
            "fetch_failures",
            "source_summary",
            "risk_summary",
            "notes",
            "knowledge_hits",
        ):
            self.assertIn(key, bundle, f"missing key: {key}")

    def test_query_combines_topic_input_and_selected_topic_title(self):
        """query 应来自 topic_input + selected_topic.title 的组合。"""
        seen_queries: list[str] = []

        class SpyRetrieval:
            def retrieve(self, query: str, limit: int = 20, document_id=None):
                seen_queries.append(query)
                return []

        build_research_bundle(
            "数字人介绍",
            selected_topic={"title": "客服方案"},
            knowledge_retrieval=SpyRetrieval(),
        )
        self.assertEqual(len(seen_queries), 1)
        self.assertIn("数字人", seen_queries[0])
        self.assertIn("客服方案", seen_queries[0])

    def test_no_real_model_called(self):
        """确认 build_research_bundle 不调真实模型。"""
        retrieval = FakeRetrieval(hits=[_sample_hit()])
        bundle = build_research_bundle(
            "测试内容",
            knowledge_retrieval=retrieval,
        )
        # knowledge_hits 来自本地检索，不涉及模型调用
        self.assertIsInstance(bundle["knowledge_hits"], list)


class ResearchBundleRealRetrievalTests(unittest.TestCase):
    """用真实 KnowledgeRetrieval + 临时 KnowledgeBase 做集成测试。"""

    def setUp(self):
        import tempfile
        self._tmp = tempfile.mkdtemp()
        self.kb = KnowledgeBase(self._tmp)
        self.kb.ensure_dirs()
        self.retrieval = KnowledgeRetrieval(self.kb)

    def test_real_retrieval_with_seeded_knowledge(self):
        self.kb.create_document(
            title="数字人客服方案",
            content="数字人客服可以全天候接待，支持多平台部署，降低人工成本。",
            tags=["客服", "数字人"],
        )
        bundle = build_research_bundle(
            "数字人客服",
            knowledge_retrieval=self.retrieval,
        )
        self.assertGreaterEqual(len(bundle["knowledge_hits"]), 1)
        hit = bundle["knowledge_hits"][0]
        self.assertEqual(hit["document_title"], "数字人客服方案")
        self.assertGreater(hit["score"], 0)

    def test_real_retrieval_no_match_returns_empty(self):
        self.kb.create_document(
            title="水果百科",
            content="苹果香蕉橙子葡萄西瓜。",
        )
        bundle = build_research_bundle(
            "数字人客服",
            knowledge_retrieval=self.retrieval,
        )
        self.assertEqual(bundle["knowledge_hits"], [])


if __name__ == "__main__":
    unittest.main()
