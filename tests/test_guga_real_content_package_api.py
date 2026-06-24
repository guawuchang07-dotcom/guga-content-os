import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from fastapi import HTTPException

from app.api.v1.guga_workflow import (
    StartRealGugaContentPackageRequest,
    _build_real_content_package_once,
)
from app.guga.artifacts import GugaArtifactStore
from app.guga.visual_service import VisualGenerationResult
from app.guga.writer_service import StagedWritingResult


class FakeTopicService:
    def __init__(self, rules):
        self.rules = rules

    def generate_candidates(self, direction):
        return [
            {"id": "low", "title": "Low score", "score": 62, "pillar_id": "guga_workflow"},
            {"id": "high", "title": "High score", "score": 95, "pillar_id": "guga_workflow", "content_type": "workflow"},
        ]


class FakeGraph:
    def __init__(self):
        self.updated = None

    async def aupdate_state(self, config, values, as_node=None):
        self.updated = {"config": config, "values": values, "as_node": as_node}


class RealContentPackageApiTests(unittest.IsolatedAsyncioTestCase):
    async def test_start_real_content_package_requires_confirm_cost(self):
        with self.assertRaises(HTTPException) as raised:
            await _build_real_content_package_once(
                StartRealGugaContentPackageRequest(topic_direction="AI workflow", confirm_cost=False),
                current_user=SimpleNamespace(id="local-dev", username="local-dev"),
            )

        self.assertEqual(raised.exception.status_code, 400)

    async def test_start_real_content_package_returns_four_platforms_cover_and_publish_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = GugaArtifactStore(root=root / "artifacts")
            graph = FakeGraph()
            calls = {"writer": 0, "visual": 0}
            visual_kwargs = []

            class FakeWriterService:
                def __init__(self, rules, *, artifact_store=None):
                    self.store = artifact_store

                async def run_staged_writing(self, **kwargs):
                    calls["writer"] += 1
                    task_id = kwargs["task_id"]
                    article = self.store.write_markdown(
                        task_id=task_id,
                        kind="sonnet_final_article",
                        content="# Real main article\n\nThis is a real provider article.",
                        version=12,
                        metadata={
                            "provider": "claude_sonnet_writer",
                            "provider_mode": "real",
                            "model": "claude-sonnet-test",
                            "response_id": "chatcmpl-main",
                            "usage": {"prompt_tokens": 10, "completion_tokens": 20, "total_tokens": 30},
                            "elapsed_ms": 111,
                        },
                    )
                    platform_refs = {}
                    platforms = ["xiaohongshu", "wechat", "douyin", "x-twitter"]
                    for index, platform in enumerate(platforms, start=13):
                        artifact = self.store.write_markdown(
                            task_id=task_id,
                            kind=f"sonnet_{platform}_draft",
                            content=f"# Real {platform}\n\n1. Real platform draft from Sonnet.\n2. More content.",
                            version=index,
                            metadata={
                                "provider": "claude_sonnet_writer",
                                "provider_mode": "real",
                                "platform": platform,
                                "model": "claude-sonnet-test",
                                "response_id": f"chatcmpl-{platform}",
                                "usage": {"prompt_tokens": 5, "completion_tokens": 7, "total_tokens": 12},
                                "elapsed_ms": 222,
                            },
                        )
                        platform_refs[platform] = artifact.ref
                    return StagedWritingResult(
                        article_ref=article.ref,
                        platform_draft_refs=platform_refs,
                        metadata_refs={},
                        claims_to_verify=[],
                        token_usage={
                            "stage_1_article_total_tokens": 30,
                            "stage_2_xiaohongshu_total_tokens": 12,
                            "stage_2_wechat_total_tokens": 12,
                            "stage_2_douyin_total_tokens": 12,
                            "stage_2_x-twitter_total_tokens": 12,
                        },
                        provider_configured=True,
                        provider_status={
                            "provider": "claude_sonnet_writer",
                            "stages": {
                                "stage_1_article": {"mode": "real"},
                                "stage_2_xiaohongshu": {"mode": "real"},
                                "stage_2_wechat": {"mode": "real"},
                                "stage_2_douyin": {"mode": "real"},
                                "stage_2_x-twitter": {"mode": "real"},
                            },
                        },
                        errors=[],
                    )

            class FakeVisualService:
                def __init__(self, rules, *, artifact_store=None):
                    self.store = artifact_store

                async def create_visuals(self, **kwargs):
                    calls["visual"] += 1
                    visual_kwargs.append(kwargs)
                    visual = self.store.write_json(
                        task_id=kwargs["task_id"],
                        kind="visual_plan",
                        data={
                            "plans": [
                                {"platform": platform, "prompt": f"{platform} cover prompt"}
                                for platform in ["xiaohongshu", "wechat", "douyin", "x-twitter"]
                            ]
                        },
                    )
                    image_dir = root / "static" / "images" / "guga"
                    image_dir.mkdir(parents=True)
                    generated_assets = []
                    for platform in ["xiaohongshu", "wechat", "douyin", "x-twitter"]:
                        image_path = image_dir / f"{platform}.png"
                        image_path.write_bytes(b"png")
                        generated_assets.append(
                            {
                                "platform": platform,
                                "status": "generated",
                                "provider": "gpt_image_2_lconai",
                                "provider_mode": "real",
                                "model": "gpt-image-2",
                                "response_id": f"img-real-test-{platform}",
                                "usage": {"total_tokens": 1},
                                "elapsed_ms": 333,
                                "file_path": str(image_path),
                                "static_url": f"/static/images/guga/{platform}.png",
                                "prompt": f"{platform} cover prompt",
                            }
                        )
                    return VisualGenerationResult(
                        visual_plan_ref=visual.ref,
                        generated_assets=generated_assets,
                        provider_configured=True,
                        provider_status={"provider": "gpt_image_2_lconai", "generated_count": 4},
                        errors=[],
                    )

            fake_rules = SimpleNamespace(banned_lexicon={}, voice_profile={})
            with (
                patch("app.api.v1.guga_workflow.GugaArtifactStore", return_value=store),
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=fake_rules),
                patch("app.api.v1.guga_workflow.GugaTopicService", FakeTopicService),
                patch("app.api.v1.guga_workflow.build_research_bundle", return_value={"preliminary_claims": []}),
                patch("app.api.v1.guga_workflow.GugaWriterService", FakeWriterService),
                patch("app.api.v1.guga_workflow.GugaVisualService", FakeVisualService),
                patch("app.api.v1.guga_workflow.get_compiled_guga_graph", AsyncMock(return_value=graph)),
                patch("app.api.v1.guga_workflow._remember_thread"),
                patch("app.api.v1.guga_workflow._persist_task_library_state"),
            ):
                response = await _build_real_content_package_once(
                    StartRealGugaContentPackageRequest(
                        topic_direction="AI workflow",
                        confirm_cost=True,
                        targets=["xiaohongshu", "wechat", "douyin", "x-twitter"],
                        generate_cover=True,
                    ),
                    current_user=SimpleNamespace(id="local-dev", username="local-dev"),
                )

            serialized = json.dumps(response.model_dump(), ensure_ascii=False)
            self.assertEqual(calls, {"writer": 1, "visual": 1})
            self.assertEqual(visual_kwargs[0]["platforms"], ["xiaohongshu", "wechat", "douyin", "x-twitter"])
            self.assertEqual(visual_kwargs[0]["max_real_images"], 4)
            self.assertEqual(visual_kwargs[0]["real_image_platforms"], ["xiaohongshu", "wechat", "douyin", "x-twitter"])
            self.assertIn("This is a real provider article.", visual_kwargs[0]["article_text"])
            self.assertEqual(visual_kwargs[0]["source_material"], "AI workflow")
            self.assertEqual(response.status, "real_content_package_ready")
            self.assertEqual(response.selected_topic["id"], "high")
            self.assertEqual(set(response.platform_draft_refs), {"xiaohongshu", "wechat", "douyin", "x-twitter"})
            self.assertEqual(len(response.generated_assets), 4)
            self.assertTrue(response.publish_package_ref.startswith("artifact://"))
            self.assertEqual(response.cover_asset["provider_mode"], "real")
            self.assertEqual(response.image_metadata["model"], "gpt-image-2")
            self.assertEqual(response.writer_metadata["provider_mode"], "real")
            self.assertEqual(response.platform_writer_metadata["wechat"]["provider_mode"], "real")
            self.assertEqual(response.platform_writer_metadata["douyin"]["provider_mode"], "real")
            self.assertTrue(response.publish_package_summary["manual_copy_ready"])
            self.assertEqual(response.publish_package_summary["safety_boundary"], "not_published")
            self.assertEqual(graph.updated["values"]["status"], "real_content_package_ready")
            self.assertTrue(graph.updated["values"]["metadata"]["publish_package_built"])
            self.assertTrue(graph.updated["values"]["metadata"]["no_platform_login_required"])
            self.assertFalse(graph.updated["values"]["metadata"]["real_platform_publish_called"])
            manifest = store.read_json(response.publish_package_ref)
            self.assertTrue(manifest["manual_copy_ready"])
            self.assertEqual(manifest["publish_mode"], "manual_copy_ready")
            self.assertEqual(manifest["safety_boundary"], "not_published")
            self.assertIn("manual_copy", manifest)
            self.assertIn("douyin", manifest["manual_copy"])
            self.assertNotIn("fake-key", serialized)

    async def test_start_real_content_package_rejects_placeholder_platform(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = GugaArtifactStore(root=root / "artifacts")

            class PlaceholderPlatformWriter:
                def __init__(self, rules, *, artifact_store=None):
                    self.store = artifact_store

                async def run_staged_writing(self, **kwargs):
                    article = self.store.write_markdown(
                        task_id=kwargs["task_id"],
                        kind="sonnet_final_article",
                        content="# Real main article\n\nReal content.",
                        version=12,
                        metadata={"provider_mode": "real", "model": "claude-sonnet-test"},
                    )
                    draft = self.store.write_markdown(
                        task_id=kwargs["task_id"],
                        kind="sonnet_xiaohongshu_draft",
                        content="# Placeholder\n\nplaceholder",
                        version=13,
                        metadata={"provider_mode": "placeholder"},
                    )
                    return StagedWritingResult(
                        article_ref=article.ref,
                        platform_draft_refs={"xiaohongshu": draft.ref},
                        metadata_refs={},
                        claims_to_verify=[],
                        token_usage={},
                        provider_configured=True,
                        provider_status={"stages": {"stage_1_article": {"mode": "real"}}},
                        errors=[],
                    )

            fake_rules = SimpleNamespace(banned_lexicon={}, voice_profile={})
            with (
                patch("app.api.v1.guga_workflow.GugaArtifactStore", return_value=store),
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=fake_rules),
                patch("app.api.v1.guga_workflow.GugaTopicService", FakeTopicService),
                patch("app.api.v1.guga_workflow.build_research_bundle", return_value={"preliminary_claims": []}),
                patch("app.api.v1.guga_workflow.GugaWriterService", PlaceholderPlatformWriter),
                patch("app.api.v1.guga_workflow._remember_thread"),
                patch("app.api.v1.guga_workflow._persist_task_library_state"),
            ):
                with self.assertRaises(HTTPException) as raised:
                    await _build_real_content_package_once(
                        StartRealGugaContentPackageRequest(
                            topic_direction="AI workflow",
                            confirm_cost=True,
                            targets=["xiaohongshu"],
                        ),
                        current_user=SimpleNamespace(id="local-dev", username="local-dev"),
                    )

            self.assertEqual(raised.exception.status_code, 502)
            self.assertIn("platform_errors", raised.exception.detail)

    async def test_start_real_content_package_stops_after_article_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            calls = {"writer": 0, "visual": 0}
            stop_flags = []

            class FailedArticleWriter:
                def __init__(self, rules, *, artifact_store=None):
                    self.store = artifact_store

                async def run_staged_writing(self, **kwargs):
                    calls["writer"] += 1
                    stop_flags.append(kwargs.get("stop_on_article_error"))
                    article = self.store.write_markdown(
                        task_id=kwargs["task_id"],
                        kind="sonnet_final_article",
                        content="# Placeholder\n\n当前还没有调用 Sonnet，因为写稿 Provider 调用失败。",
                        version=12,
                        metadata={
                            "provider": "claude_sonnet_writer",
                            "provider_mode": "error",
                            "model": "claude-sonnet-test",
                            "provider_error": "upstream disconnected",
                        },
                    )
                    return StagedWritingResult(
                        article_ref=article.ref,
                        platform_draft_refs={},
                        metadata_refs={},
                        claims_to_verify=[],
                        token_usage={},
                        provider_configured=True,
                        provider_status={"stages": {"stage_1_article": {"mode": "error"}}},
                        errors=[{"stage": "stage_1_article", "error": "upstream disconnected"}],
                    )

            class VisualShouldNotRun:
                def __init__(self, rules, *, artifact_store=None):
                    pass

                async def create_visuals(self, **kwargs):
                    calls["visual"] += 1
                    raise AssertionError("visual service should not run after article failure")

            fake_rules = SimpleNamespace(banned_lexicon={}, voice_profile={})
            with (
                patch("app.api.v1.guga_workflow.GugaArtifactStore", return_value=store),
                patch("app.api.v1.guga_workflow.load_guga_account_rules", return_value=fake_rules),
                patch("app.api.v1.guga_workflow.GugaTopicService", FakeTopicService),
                patch("app.api.v1.guga_workflow.build_research_bundle", return_value={"preliminary_claims": []}),
                patch("app.api.v1.guga_workflow.GugaWriterService", FailedArticleWriter),
                patch("app.api.v1.guga_workflow.GugaVisualService", VisualShouldNotRun),
                patch("app.api.v1.guga_workflow._remember_thread"),
                patch("app.api.v1.guga_workflow._persist_task_library_state"),
            ):
                with self.assertRaises(HTTPException) as raised:
                    await _build_real_content_package_once(
                        StartRealGugaContentPackageRequest(
                            topic_direction="AI workflow",
                            confirm_cost=True,
                            targets=["xiaohongshu", "wechat", "douyin", "x-twitter"],
                            generate_cover=True,
                        ),
                        current_user=SimpleNamespace(id="local-dev", username="local-dev"),
                    )

            self.assertEqual(calls, {"writer": 1, "visual": 0})
            self.assertEqual(stop_flags, [True])
            self.assertEqual(raised.exception.status_code, 502)
            self.assertTrue(raised.exception.detail["stopped_before_platforms"])
            self.assertFalse(raised.exception.detail["image_provider_called"])
            self.assertIn("user_message", raised.exception.detail)


if __name__ == "__main__":
    unittest.main()
