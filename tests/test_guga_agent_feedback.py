import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

from app.api.v1.guga_workflow import (
    GugaAgentBriefRequest,
    ReviseGugaArtifactRequest,
    ReviseGugaCoverRequest,
    _build_agent_brief_once,
    _list_artifact_audit,
    _list_artifact_history,
    _revise_artifact_with_agent,
    _revise_cover_with_agent,
)
from app.guga.agent_feedback_service import AgentBriefResult, CoverRevisionResult, TextRevisionResult, GugaAgentFeedbackService
from app.guga.artifacts import GugaArtifactStore
from app.guga.visual_planner import PRIMARY_COVER_VISUAL_CONSTRAINT
from app.providers.guga_image import GugaImageProviderError


class FakeTopicService:
    def __init__(self, rules):
        self.rules = rules

    def generate_candidates(self, direction):
        return [
            {"id": "low", "title": "Low score", "score": 50},
            {"id": "high", "title": "High score", "score": 93, "angle": "Use the strongest angle."},
        ]


class GugaAgentFeedbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_agent_brief_writes_brief_artifact_and_audit_without_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")

            with (
                patch("app.api.v1.guga_workflow.GugaArtifactStore", return_value=store),
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()),
                patch("app.api.v1.guga_workflow.GugaTopicService", FakeTopicService),
            ):
                response = await _build_agent_brief_once(
                    GugaAgentBriefRequest(topic_direction="AI workflow source with 30% improvement", confirm_cost=False),
                    current_user=SimpleNamespace(id="local-dev", username="local-dev"),
                )

            self.assertEqual(response.status, "brief_ready")
            self.assertEqual(response.selected_topic["id"], "high")
            self.assertTrue(response.agent_brief_ref.startswith("artifact://"))
            self.assertEqual(response.provider_metadata["mode"], "deterministic")
            self.assertIn("core_point", response.brief)
            brief_path = store.resolve_ref(response.agent_brief_ref)
            self.assertTrue(brief_path.exists())
            self.assertFalse(any(brief_path.parent.glob("*sonnet_final_article.md")))
            self.assertFalse((brief_path.parent / "publish_package").exists())
            audit = _list_artifact_audit(response.agent_brief_ref, store=store)
            self.assertEqual(audit.audit[0].operation_type, "agent_brief_generated")

    async def test_agent_brief_confirm_cost_calls_writer_for_analysis_only(self):
        class FakeWriterProvider:
            def __init__(self):
                self.prompt = ""

            def is_configured(self):
                return True

            async def complete(self, messages, **kwargs):
                self.prompt = "\n".join(str(getattr(item, "content", "")) for item in messages)
                return SimpleNamespace(
                    content=json.dumps(
                        {
                            "core_point": "Analyze the source before writing.",
                            "target_reader": "content operators",
                            "recommended_angle": "explain the workflow first",
                            "platform_strategy": {
                                "article": "plan the long article structure",
                                "xiaohongshu": "plan note sections",
                                "wechat": "plan article sections",
                                "douyin": "plan image-text pages",
                                "x_twitter": "plan thread beats",
                            },
                            "cover_direction": {
                                "xiaohongshu": "high-click cover direction",
                                "wechat": "editorial cover direction",
                                "douyin": "vertical cover direction",
                                "x_twitter": "thread card direction",
                            },
                            "fact_risks": [],
                            "questions_for_user": [],
                        }
                    ),
                    model="claude-sonnet-test",
                    response_id="chatcmpl-brief",
                    usage={"total_tokens": 321},
                )

        fake_writer = FakeWriterProvider()
        service = GugaAgentFeedbackService(SimpleNamespace(), writer_provider=fake_writer)
        result = await service.create_brief(
            topic_direction="Please turn this source into an article about AI workflows.",
            selected_topic={"title": "AI workflow", "score": 99},
            topic_candidates=[{"id": "top", "title": "AI workflow", "score": 99}],
            confirm_cost=True,
        )

        self.assertEqual(result.provider_metadata["mode"], "real")
        self.assertEqual(result.provider_metadata["response_id"], "chatcmpl-brief")
        self.assertIn("do NOT write the article", fake_writer.prompt)
        self.assertIn("Only analyze", fake_writer.prompt)
        self.assertIn("writing plan, not draft copy", fake_writer.prompt)

    async def test_artifact_revision_requires_confirm_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            article = store.write_markdown(task_id="task-1", kind="article", content="# Old")

            with self.assertRaises(HTTPException) as raised:
                await _revise_artifact_with_agent(
                    ReviseGugaArtifactRequest(ref=article.ref, feedback="make it clearer", confirm_cost=False),
                    store=store,
                    current_user=SimpleNamespace(id="editor", username="Editor"),
                )

            self.assertEqual(raised.exception.status_code, 400)
            self.assertEqual(store.read_text(article.ref), "# Old")

    async def test_artifact_revision_updates_text_history_and_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            article = store.write_markdown(task_id="task-1", kind="article", content="# Old\n\nBody")

            class FakeAgentService:
                def __init__(self, rules):
                    pass

                async def revise_text(self, **kwargs):
                    return TextRevisionResult(
                        revised_text="# Revised\n\nBetter body.",
                        provider_metadata={
                            "provider": "claude_sonnet_writer",
                            "provider_mode": "real",
                            "model": "claude-sonnet-test",
                            "response_id": "chatcmpl-revision",
                            "usage": {"total_tokens": 12},
                            "elapsed_ms": 345,
                        },
                    )

            with (
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()),
                patch("app.api.v1.guga_workflow.GugaAgentFeedbackService", FakeAgentService),
            ):
                response = await _revise_artifact_with_agent(
                    ReviseGugaArtifactRequest(
                        ref=article.ref,
                        feedback="make it clearer",
                        platform="article",
                        confirm_cost=True,
                    ),
                    store=store,
                    current_user=SimpleNamespace(id="editor", username="Editor"),
                )

            self.assertEqual(response.status, "revised")
            self.assertEqual(store.read_text(article.ref), "# Revised\n\nBetter body.")
            self.assertEqual(response.writer_metadata["provider_mode"], "real")
            history = _list_artifact_history(article.ref, store=store)
            self.assertEqual(history.total, 1)
            audit = _list_artifact_audit(article.ref, store=store)
            self.assertEqual(audit.audit[0].operation_type, "artifact_revised")
            self.assertEqual(audit.audit[0].metadata["writer_metadata"]["response_id"], "chatcmpl-revision")

    async def test_artifact_revision_failure_does_not_overwrite_or_leak_key(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            article = store.write_markdown(task_id="task-1", kind="article", content="# Old\n\nBody")

            class FailedAgentService:
                def __init__(self, rules):
                    pass

                async def revise_text(self, **kwargs):
                    raise RuntimeError("upstream failed with Bearer fake-secret-token")

            with (
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()),
                patch("app.api.v1.guga_workflow.GugaAgentFeedbackService", FailedAgentService),
            ):
                with self.assertRaises(HTTPException) as raised:
                    await _revise_artifact_with_agent(
                        ReviseGugaArtifactRequest(
                            ref=article.ref,
                            feedback="revise",
                            confirm_cost=True,
                        ),
                        store=store,
                    )

            self.assertEqual(raised.exception.status_code, 502)
            self.assertEqual(store.read_text(article.ref), "# Old\n\nBody")
            self.assertNotIn("fake-secret-token", str(raised.exception.detail))
            self.assertEqual(_list_artifact_history(article.ref, store=store).total, 0)

    async def test_cover_prompt_revision_does_not_call_image_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            visual = store.write_json(
                task_id="task-2",
                kind="visual_plan",
                data={
                    "plans": [
                        {
                            "platform": "wechat",
                            "cover_style": "premium_infographic",
                            "aspect_ratio": "2.35:1",
                            "prompt": "old prompt",
                            "text_pack": {"main_title_lines": ["AI workflow"]},
                        }
                    ]
                },
            )

            with patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()):
                response = await _revise_cover_with_agent(
                    ReviseGugaCoverRequest(
                        visual_plan_ref=visual.ref,
                        platform="wechat",
                        feedback="make it more professional",
                        regenerate_image=False,
                    ),
                    store=store,
                    current_user=SimpleNamespace(id="editor", username="Editor"),
                )

            updated = store.read_json(visual.ref)
            self.assertEqual(response.status, "cover_revised")
            self.assertFalse(response.regenerated_image)
            self.assertIn("make it more professional", updated["plans"][0]["prompt"])
            self.assertIn(PRIMARY_COVER_VISUAL_CONSTRAINT, updated["plans"][0]["prompt"])
            self.assertNotIn("generated_assets", updated)
            history = _list_artifact_history(visual.ref, store=store)
            self.assertEqual(history.total, 1)
            audit = _list_artifact_audit(visual.ref, store=store)
            self.assertEqual(audit.audit[0].operation_type, "cover_prompt_revised")
            self.assertFalse(audit.audit[0].metadata["pixel_inspection"])

    async def test_cover_regeneration_requires_confirm_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            visual = store.write_json(
                task_id="task-3",
                kind="visual_plan",
                data={
                    "plans": [
                        {
                            "platform": "xiaohongshu",
                            "cover_style": "social_high_click",
                            "aspect_ratio": "3:4",
                            "prompt": "old prompt",
                        }
                    ]
                },
            )

            with patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()):
                with self.assertRaises(HTTPException) as raised:
                    await _revise_cover_with_agent(
                        ReviseGugaCoverRequest(
                            visual_plan_ref=visual.ref,
                            platform="xiaohongshu",
                            feedback="new image",
                            regenerate_image=True,
                            confirm_cost=False,
                        ),
                        store=store,
                    )

            self.assertEqual(raised.exception.status_code, 400)
            self.assertEqual(store.read_json(visual.ref)["plans"][0]["prompt"], "old prompt")

    async def test_cover_regeneration_records_single_generated_asset(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            visual = store.write_json(
                task_id="task-4",
                kind="visual_plan",
                data={
                    "plans": [
                        {
                            "platform": "xiaohongshu",
                            "cover_style": "social_high_click",
                            "aspect_ratio": "3:4",
                            "prompt": "old prompt",
                        }
                    ]
                },
            )

            class FakeAgentService:
                def __init__(self, rules):
                    pass

                async def revise_cover(self, **kwargs):
                    payload = {
                        "plans": [
                            {
                                "platform": "xiaohongshu",
                                "cover_style": "social_high_click",
                                "aspect_ratio": "3:4",
                                "prompt": "new prompt",
                            }
                        ],
                        "generated_assets": [
                            {
                                "platform": "xiaohongshu",
                                "status": "generated",
                                "provider_mode": "real",
                                "response_id": "img-rev",
                            }
                        ],
                    }
                    return CoverRevisionResult(
                        payload=payload,
                        plan=payload["plans"][0],
                        old_prompt="old prompt",
                        new_prompt="new prompt",
                        generated_asset=payload["generated_assets"][0],
                        provider_metadata={"provider_mode": "real", "response_id": "img-rev"},
                    )

            with (
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()),
                patch("app.api.v1.guga_workflow.GugaAgentFeedbackService", FakeAgentService),
            ):
                response = await _revise_cover_with_agent(
                    ReviseGugaCoverRequest(
                        visual_plan_ref=visual.ref,
                        platform="xiaohongshu",
                        feedback="regenerate one image",
                        regenerate_image=True,
                        confirm_cost=True,
                    ),
                    store=store,
                )

            self.assertTrue(response.regenerated_image)
            self.assertEqual(response.generated_asset["response_id"], "img-rev")
            self.assertEqual(len(store.read_json(visual.ref)["generated_assets"]), 1)
            audit = _list_artifact_audit(visual.ref, store=store)
            operations = [item.operation_type for item in audit.audit]
            self.assertIn("cover_prompt_revised", operations)
            self.assertIn("cover_image_regenerated", operations)

    async def test_cover_regeneration_failure_returns_structured_provider_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            visual = store.write_json(
                task_id="task-5",
                kind="visual_plan",
                data={
                    "plans": [
                        {
                            "platform": "xiaohongshu",
                            "cover_style": "social_high_click",
                            "aspect_ratio": "3:4",
                            "prompt": "old prompt",
                        }
                    ]
                },
            )

            class FailedAgentService:
                def __init__(self, rules):
                    pass

                async def revise_cover(self, **kwargs):
                    raise GugaImageProviderError(
                        "LCONAI image upstream returned an error: openai_error (request id: req-test)",
                        error_type="new_api_error",
                        response_text_preview='{"message":"openai_error (request id: req-test)"}',
                        disconnected=False,
                        attempts=1,
                    )

            with (
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=SimpleNamespace()),
                patch("app.api.v1.guga_workflow.GugaAgentFeedbackService", FailedAgentService),
            ):
                with self.assertRaises(HTTPException) as raised:
                    await _revise_cover_with_agent(
                        ReviseGugaCoverRequest(
                            visual_plan_ref=visual.ref,
                            platform="xiaohongshu",
                            feedback="regenerate one image",
                            regenerate_image=True,
                            confirm_cost=True,
                        ),
                        store=store,
                    )

            self.assertEqual(raised.exception.status_code, 502)
            detail = raised.exception.detail
            self.assertEqual(detail["message"], "封面图片生成失败，原封面方案没有被覆盖。")
            self.assertEqual(detail["provider_error"]["error_type"], "new_api_error")
            self.assertIn("当前内容不会丢失", detail["suggestion"])
            self.assertEqual(store.read_json(visual.ref)["plans"][0]["prompt"], "old prompt")


if __name__ == "__main__":
    unittest.main()
