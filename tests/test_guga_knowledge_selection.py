import unittest
from typing import Any

from app.guga.research_service import build_research_bundle


class _FakeKnowledgeRetrieval:
    """记录调用次数的假检索器，用于验证 selected_knowledge_hits 优先级。"""

    def __init__(self, hits: list[dict[str, Any]] | None = None):
        self._hits = hits or []
        self.retrieve_called = 0
        self.last_query: str | None = None

    def retrieve(self, query: str, limit: int = 20) -> list[dict[str, Any]]:
        self.retrieve_called += 1
        self.last_query = query
        return list(self._hits[:limit])


def _sample_hit(chunk_id: str = "chunk-1", title: str = "内部资料A") -> dict[str, Any]:
    return {
        "document_id": "doc-1",
        "document_title": title,
        "chunk_id": chunk_id,
        "chunk_text": "这是私有知识库中的一段引用资料。",
        "score": 0.92,
        "matched_terms": ["工作流", "发布包"],
        "document_category": "产品手册",
    }


class GugaKnowledgeSelectionTests(unittest.TestCase):
    def test_selected_knowledge_hits_override_auto_retrieval(self):
        retriever = _FakeKnowledgeRetrieval(hits=[_sample_hit("auto-1", "自动命中")])
        user_hit = _sample_hit("user-1", "用户勾选资料")

        bundle = build_research_bundle(
            "AI 内容工作流怎么做成可复用发布包",
            knowledge_retrieval=retriever,
            selected_knowledge_hits=[user_hit],
        )

        self.assertEqual(retriever.retrieve_called, 0)
        self.assertEqual(len(bundle["knowledge_hits"]), 1)
        self.assertEqual(bundle["knowledge_hits"][0]["chunk_id"], "user-1")
        self.assertTrue(bundle["knowledge_hits"][0].get("selected_by_user"))

    def test_empty_selected_knowledge_hits_disables_retrieval(self):
        retriever = _FakeKnowledgeRetrieval(hits=[_sample_hit("auto-1", "自动命中")])

        bundle = build_research_bundle(
            "AI 内容工作流怎么做成可复用发布包",
            knowledge_retrieval=retriever,
            selected_knowledge_hits=[],
        )

        self.assertEqual(retriever.retrieve_called, 0)
        self.assertEqual(bundle["knowledge_hits"], [])

    def test_use_knowledge_false_disables_retrieval(self):
        retriever = _FakeKnowledgeRetrieval(hits=[_sample_hit("auto-1", "自动命中")])

        bundle = build_research_bundle(
            "AI 内容工作流怎么做成可复用发布包",
            knowledge_retrieval=retriever,
            use_knowledge=False,
        )

        self.assertEqual(retriever.retrieve_called, 0)
        self.assertEqual(bundle["knowledge_hits"], [])

    def test_default_falls_back_to_auto_retrieval(self):
        retriever = _FakeKnowledgeRetrieval(hits=[_sample_hit("auto-1", "自动命中")])

        bundle = build_research_bundle(
            "AI 内容工作流怎么做成可复用发布包",
            knowledge_retrieval=retriever,
        )

        self.assertEqual(retriever.retrieve_called, 1)
        self.assertEqual(len(bundle["knowledge_hits"]), 1)
        self.assertEqual(bundle["knowledge_hits"][0]["chunk_id"], "auto-1")

    def test_use_knowledge_true_triggers_auto_retrieval(self):
        retriever = _FakeKnowledgeRetrieval(hits=[_sample_hit("auto-1", "自动命中")])

        bundle = build_research_bundle(
            "AI 内容工作流怎么做成可复用发布包",
            knowledge_retrieval=retriever,
            use_knowledge=True,
        )

        self.assertEqual(retriever.retrieve_called, 1)
        self.assertEqual(len(bundle["knowledge_hits"]), 1)

    def test_selected_hits_skip_invalid_entries(self):
        retriever = _FakeKnowledgeRetrieval()
        good_hit = _sample_hit("good-1", "有效资料")
        bad_hit_no_chunk = {"document_title": "无 chunk_id", "chunk_text": "应被过滤"}

        bundle = build_research_bundle(
            "AI 内容工作流",
            knowledge_retrieval=retriever,
            selected_knowledge_hits=[good_hit, bad_hit_no_chunk],
        )

        self.assertEqual(len(bundle["knowledge_hits"]), 1)
        self.assertEqual(bundle["knowledge_hits"][0]["chunk_id"], "good-1")

    def test_selected_hits_sanitize_unknown_fields(self):
        retriever = _FakeKnowledgeRetrieval()
        raw_hit = {
            "document_id": "doc-x",
            "document_title": "带额外字段的资料",
            "chunk_id": "chunk-x",
            "chunk_text": "引用内容",
            "score": 0.5,
            "extra_field": "should be ignored",
        }

        bundle = build_research_bundle(
            "AI 内容工作流",
            knowledge_retrieval=retriever,
            selected_knowledge_hits=[raw_hit],
        )

        hit = bundle["knowledge_hits"][0]
        self.assertEqual(hit["chunk_id"], "chunk-x")
        self.assertEqual(hit["source_type"], "private_knowledge")
        self.assertTrue(hit["selected_by_user"])
        self.assertNotIn("extra_field", hit)


if __name__ == "__main__":
    unittest.main()
