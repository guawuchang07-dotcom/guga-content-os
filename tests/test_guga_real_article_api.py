import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.api.v1.guga_workflow import (
    StartRealGugaArticleRequest,
    _build_real_article_once,
)
from app.guga.artifacts import GugaArtifactStore
from app.guga.writer_service import StagedWritingResult


class FakeTopicService:
    def __init__(self, rules):
        self.rules = rules

    def generate_candidates(self, direction):
        return [
            {"id": "low", "title": "Low score", "score": 62, "pillar_id": "guga_workflow"},
            {"id": "high", "title": "High score", "score": 91, "pillar_id": "guga_workflow"},
            {"id": "mid", "title": "Mid score", "score": 75, "pillar_id": "guga_workflow"},
        ]


class FakeGraph:
    def __init__(self):
        self.updated = None

    async def aupdate_state(self, config, values, as_node=None):
        self.updated = {"config": config, "values": values, "as_node": as_node}


class RealArticleApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_real_article_requires_confirm_cost(self):
        with self.assertRaises(HTTPException) as raised:
            await _build_real_article_once(
                StartRealGugaArticleRequest(topic_direction="AI workflow", confirm_cost=False),
                current_user=SimpleNamespace(id="local-dev", username="local-dev"),
            )

        self.assertEqual(raised.exception.status_code, 400)

    async def test_start_real_article_returns_real_article_metadata_and_selects_top_topic(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = GugaArtifactStore(root=root / "artifacts")
            graph = FakeGraph()
            calls = {"writer": 0}

            class FakeWriterService:
                def __init__(self, rules, *, artifact_store=None):
                    self.store = artifact_store

                async def run_staged_writing(self, **kwargs):
                    calls["writer"] += 1
                    article = self.store.write_markdown(
                        task_id=kwargs["task_id"],
                        kind="sonnet_final_article",
                        content="# Real article\n\nThis article came from the fake real provider.",
                        version=12,
                        metadata={
                            "provider": "claude_sonnet_writer",
                            "provider_mode": "real",
                            "model": "claude-sonnet-test",
                            "response_id": "chatcmpl-real-test",
                            "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
                            "elapsed_ms": 1234,
                        },
                    )
                    return StagedWritingResult(
                        article_ref=article.ref,
                        platform_draft_refs={"xiaohongshu": "artifact://draft.md"},
                        metadata_refs={},
                        claims_to_verify=[],
                        token_usage={"stage_1_article_total_tokens": 30},
                        provider_configured=True,
                        provider_status={
                            "provider": "claude_sonnet_writer",
                            "stages": {"stage_1_article": {"mode": "real"}},
                        },
                        errors=[],
                    )

            with (
                patch("app.api.v1.guga_workflow.GugaArtifactStore", return_value=store),
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()),
                patch("app.api.v1.guga_workflow.GugaTopicService", FakeTopicService),
                patch("app.api.v1.guga_workflow.build_research_bundle", return_value={"bundle": "ok"}),
                patch("app.api.v1.guga_workflow.GugaWriterService", FakeWriterService),
                patch("app.api.v1.guga_workflow.get_compiled_guga_graph", AsyncMock(return_value=graph)),
            ):
                response = await _build_real_article_once(
                    StartRealGugaArticleRequest(topic_direction="AI workflow", confirm_cost=True),
                    current_user=SimpleNamespace(id="local-dev", username="local-dev"),
                )

            serialized = json.dumps(response.model_dump(), ensure_ascii=False)
            self.assertEqual(calls["writer"], 1)
            self.assertEqual(response.status, "real_article_ready")
            self.assertEqual(response.selected_topic["id"], "high")
            self.assertTrue(response.article_ref.startswith("artifact://"))
            self.assertIn("Real article", response.article_preview)
            self.assertEqual(response.writer_metadata["provider_mode"], "real")
            self.assertEqual(response.writer_metadata["model"], "claude-sonnet-test")
            self.assertEqual(response.writer_metadata["response_id"], "chatcmpl-real-test")
            self.assertEqual(response.writer_metadata["usage"]["total_tokens"], 30)
            self.assertEqual(response.writer_metadata["elapsed_ms"], 1234)
            self.assertEqual(graph.updated["values"]["status"], "real_article_ready")
            self.assertFalse(graph.updated["values"]["metadata"]["image_provider_called"])
            self.assertFalse(graph.updated["values"]["metadata"]["publish_package_built"])
            self.assertNotIn("secret", serialized.lower())

    async def test_start_real_article_rejects_placeholder_writer_result(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")

            class PlaceholderWriterService:
                def __init__(self, rules, *, artifact_store=None):
                    self.store = artifact_store

                async def run_staged_writing(self, **kwargs):
                    article = self.store.write_markdown(
                        task_id=kwargs["task_id"],
                        kind="sonnet_final_article",
                        content="# Placeholder\n\n当前还没有调用 Sonnet，因为写稿 Provider 尚未配置或调用失败。",
                        version=12,
                        metadata={
                            "provider": "claude_sonnet_writer",
                            "provider_mode": "placeholder",
                            "model": "claude-sonnet-test",
                        },
                    )
                    return StagedWritingResult(
                        article_ref=article.ref,
                        platform_draft_refs={},
                        metadata_refs={},
                        claims_to_verify=[],
                        token_usage={},
                        provider_configured=True,
                        provider_status={"stages": {"stage_1_article": {"mode": "placeholder"}}},
                        errors=[],
                    )

            with (
                patch("app.api.v1.guga_workflow.GugaArtifactStore", return_value=store),
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()),
                patch("app.api.v1.guga_workflow.GugaTopicService", FakeTopicService),
                patch("app.api.v1.guga_workflow.build_research_bundle", return_value={"bundle": "ok"}),
                patch("app.api.v1.guga_workflow.GugaWriterService", PlaceholderWriterService),
            ):
                with self.assertRaises(HTTPException) as raised:
                    await _build_real_article_once(
                        StartRealGugaArticleRequest(topic_direction="AI workflow", confirm_cost=True),
                        current_user=SimpleNamespace(id="local-dev", username="local-dev"),
                    )

            self.assertEqual(raised.exception.status_code, 502)
            self.assertIn("writer_metadata", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
