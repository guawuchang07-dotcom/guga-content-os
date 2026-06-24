import json
import tempfile
import unittest
from pathlib import Path

from app.guga.account_loader import GugaAccountLoader
from app.guga.artifacts import GugaArtifactStore
from app.guga.publish_package import GugaPublishPackageService
from app.guga.visual_service import GugaVisualService


class UnconfiguredImageProvider:
    model = "gpt-image-2"
    base_url = "https://s.lconai.com/v1"
    api_key = ""

    def is_configured(self):
        return False


class ConfiguredFakeImageProvider:
    model = "gpt-image-2"
    base_url = "https://s.lconai.com/v1"
    api_key = "fake-key"

    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.calls = []

    def is_configured(self):
        return True

    async def generate(self, *, prompt, size="1024x1024", quality=None, reference_image=None, output_prefix="guga_image"):
        from app.providers.guga_image import ImageGenerationResult

        self.calls.append({"prompt": prompt, "size": size, "reference_image": reference_image, "output_prefix": output_prefix})
        self.output_dir.mkdir(parents=True, exist_ok=True)
        path = self.output_dir / "sample.png"
        path.write_bytes(b"png")
        return ImageGenerationResult(
            image_url="/static/images/guga/sample.png",
            file_path=path,
            model=self.model,
            endpoint="https://s.lconai.com/v1/images/generations",
            source_type="b64_json",
            usage={"total_tokens": 1},
            revised_prompt="revised",
            response_id="img-test",
        )


class GugaVisualPublishTests(unittest.IsolatedAsyncioTestCase):
    async def test_visual_service_writes_plan_and_skips_generation_when_provider_unconfigured(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            (root / "account" / "guga_persona_reference.png").write_bytes(b"reference")
            store = GugaArtifactStore(root=root / "artifacts")
            service = GugaVisualService(
                rules,
                artifact_store=store,
                image_provider=UnconfiguredImageProvider(),
            )

            result = await service.create_visuals(
                task_id="task-1",
                selected_topic={
                    "id": "topic-1",
                    "title": "别急全自动，先搭工作流",
                    "content_type": "workflow",
                },
                platforms=["xiaohongshu"],
            )

            self.assertTrue(result.visual_plan_ref.startswith("artifact://task-1/"))
            self.assertFalse(result.provider_configured)
            self.assertFalse(result.provider_status["configured"])
            self.assertEqual(result.generated_assets[0]["status"], "skipped")
            self.assertEqual(result.generated_assets[0]["provider_mode"], "skipped")
            plan = store.read_json(result.visual_plan_ref)
            self.assertEqual(plan["plans"][0]["cover_style"], "social_high_click")

    async def test_visual_service_real_provider_smoke_generates_only_one_image(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            (root / "account" / "guga_persona_reference.png").write_bytes(b"reference")
            store = GugaArtifactStore(root=root / "artifacts")
            provider = ConfiguredFakeImageProvider(root / "static" / "images" / "guga")
            service = GugaVisualService(rules, artifact_store=store, image_provider=provider)

            result = await service.create_visuals(
                task_id="task-real-image",
                selected_topic={"id": "topic-1", "title": "真实封面最小样本", "content_type": "workflow"},
                platforms=["xiaohongshu", "wechat"],
                article_text="This full article should guide the cover instead of a fixed template.",
            )

            self.assertEqual(len(provider.calls), 1)
            self.assertTrue(result.provider_configured)
            self.assertEqual(result.provider_status["generated_count"], 1)
            self.assertEqual(result.generated_assets[0]["status"], "generated")
            self.assertEqual(result.generated_assets[0]["static_url"], "/static/images/guga/sample.png")
            self.assertEqual(result.generated_assets[0]["usage"]["total_tokens"], 1)
            self.assertEqual(result.generated_assets[0]["response_id"], "img-test")
            self.assertIn("elapsed_ms", result.generated_assets[0])
            self.assertEqual(result.generated_assets[1]["status"], "skipped")
            self.assertIn("This full article should guide the cover", provider.calls[0]["prompt"])
            self.assertNotIn("Exact text to render:", provider.calls[0]["prompt"])
            assets_ref = result.generated_assets[0]["assets_ref"]
            assets_meta_path = store.resolve_ref(assets_ref).with_name(store.resolve_ref(assets_ref).name + ".meta.json")
            assets_meta = json.loads(assets_meta_path.read_text(encoding="utf-8"))
            self.assertEqual(assets_meta["provider_status"]["generated_count"], 1)

    async def test_visual_service_can_be_configured_but_disabled_for_normal_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            (root / "account" / "guga_persona_reference.png").write_bytes(b"reference")
            store = GugaArtifactStore(root=root / "artifacts")
            provider = ConfiguredFakeImageProvider(root / "static" / "images" / "guga")
            service = GugaVisualService(rules, artifact_store=store, image_provider=provider)

            result = await service.create_visuals(
                task_id="task-safe-image",
                selected_topic={"id": "topic-1", "title": "安全封面默认", "content_type": "workflow"},
                platforms=["xiaohongshu"],
                generate_images=False,
            )

            self.assertEqual(provider.calls, [])
            self.assertTrue(result.provider_configured)
            self.assertEqual(result.provider_status["mode"], "skipped")
            self.assertEqual(result.generated_assets[0]["status"], "skipped")
            self.assertEqual(result.generated_assets[0]["reason"], "image generation disabled")

    async def test_visual_service_defaults_to_all_text_platforms(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            service = GugaVisualService(
                rules,
                artifact_store=store,
                image_provider=UnconfiguredImageProvider(),
            )

            result = await service.create_visuals(
                task_id="task-default-platforms",
                selected_topic={
                    "id": "topic-1",
                    "title": "别急全自动，先搭工作流",
                    "content_type": "workflow",
                },
            )

            plan = store.read_json(result.visual_plan_ref)
            self.assertEqual(
                [item["platform"] for item in plan["plans"]],
                ["xiaohongshu", "wechat", "douyin", "x-twitter"],
            )
            self.assertEqual(len(result.generated_assets), 4)

    async def test_visual_service_can_generate_all_platform_cover_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            (root / "account" / "guga_persona_reference.png").write_bytes(b"reference")
            store = GugaArtifactStore(root=root / "artifacts")
            provider = ConfiguredFakeImageProvider(root / "static" / "images" / "guga")
            service = GugaVisualService(rules, artifact_store=store, image_provider=provider)

            result = await service.create_visuals(
                task_id="task-real-cover-pack",
                selected_topic={
                    "id": "topic-1",
                    "title": "AI自媒体工作流不是只让模型写一篇文章",
                    "content_type": "workflow",
                    "truth_label": "待验证",
                },
                max_real_images=4,
                real_image_platforms=["xiaohongshu", "wechat", "douyin", "x-twitter"],
                article_text="A complete article about AI creators needing selection, research, writing, review, cover design, adaptation, and fact checks.",
                source_material="Original user material about turning job experience into an AI skill candidate and smoke testing it.",
            )

            self.assertEqual(len(provider.calls), 4)
            self.assertEqual(result.provider_status["generated_count"], 4)
            self.assertEqual([call["size"] for call in provider.calls], ["1024x1536", "1792x768", "1024x1792", "1536x864"])
            self.assertTrue(all(asset["status"] == "generated" for asset in result.generated_assets))
            self.assertTrue(all(asset["text_pack"]["main_title_lines"] for asset in result.generated_assets))
            self.assertIn("原始素材：", result.generated_assets[0]["prompt"])
            self.assertIn("Original user material", result.generated_assets[0]["prompt"])
            self.assertNotIn("A complete article about AI creators", result.generated_assets[0]["prompt"])
            self.assertNotIn("Exact text to render:", result.generated_assets[0]["prompt"])
            self.assertNotIn("Use the SOCIAL_HIGH_CLICK template.", result.generated_assets[0]["prompt"])
            prompts_by_platform = {asset["platform"]: asset["prompt"] for asset in result.generated_assets}
            self.assertIn("适合公众号文章横版头图", prompts_by_platform["wechat"])
            self.assertIn("适合抖音图文第一张封面", prompts_by_platform["douyin"])
            self.assertIn("不要生成环形工作流", prompts_by_platform["douyin"])
            plan_payload = store.read_json(result.visual_plan_ref)
            self.assertEqual(plan_payload["prompt_strategy"], "source_material_minimal_cn_cover_prompt")
            self.assertEqual(plan_payload["cover_context_source"], "source_material")
            self.assertGreater(plan_payload["source_material_chars"], 0)

    async def test_visual_service_defaults_to_all_requested_platforms_for_real_images(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            (root / "account" / "guga_persona_reference.png").write_bytes(b"reference")
            store = GugaArtifactStore(root=root / "artifacts")
            provider = ConfiguredFakeImageProvider(root / "static" / "images" / "guga")
            service = GugaVisualService(rules, artifact_store=store, image_provider=provider)

            result = await service.create_visuals(
                task_id="task-real-cover-default",
                selected_topic={
                    "id": "topic-1",
                    "title": "Real cover default platforms",
                    "content_type": "workflow",
                },
                platforms=["xiaohongshu", "wechat", "douyin", "x-twitter"],
                max_real_images=4,
            )

            self.assertEqual(len(provider.calls), 4)
            self.assertEqual(result.provider_status["generated_count"], 4)
            self.assertEqual(result.provider_status["real_image_platforms"], ["xiaohongshu", "wechat", "douyin", "x-twitter"])

    async def test_publish_package_collects_text_audit_source_and_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = GugaArtifactStore(root=root / "artifacts")
            article = store.write_markdown(task_id="task-2", kind="article", content="# Article")
            xhs = store.write_markdown(task_id="task-2", kind="xiaohongshu", content="# XHS")
            quality = store.write_markdown(task_id="task-2", kind="quality", content="# Quality")
            research = store.write_json(
                task_id="task-2",
                kind="research_bundle",
                data={
                    "preliminary_claims": [
                        {
                            "claim_id": "claim-1",
                            "claim": "Confirmed claim.",
                            "source_ref": "input:1",
                            "evidence_status": "supported_by_input",
                            "review_status": "confirmed",
                        },
                        {
                            "claim_id": "claim-2",
                            "claim": "Pending claim.",
                            "source_ref": "input:1",
                            "evidence_status": "supported_by_input",
                            "review_status": "pending",
                        },
                    ],
                    "pasted_source_segments": [
                        {"source_ref": "input:1", "source_label": "用户输入", "text": "Confirmed claim. Pending claim."}
                    ],
                },
            )
            visual = store.write_json(task_id="task-2", kind="visual_plan", data={"plans": []})
            image_path = root / "static" / "images" / "guga" / "cover.png"
            image_path.parent.mkdir(parents=True)
            image_path.write_bytes(b"png")

            service = GugaPublishPackageService(artifact_store=store)
            result = service.build_package(
                task_id="task-2",
                selected_topic={"title": "测试选题"},
                article_ref=article.ref,
                platform_draft_refs={"xiaohongshu": xhs.ref},
                quality_report_ref=quality.ref,
                visual_plan_ref=visual.ref,
                generated_assets=[{"status": "generated", "file_path": str(image_path)}],
                research_bundle_ref=research.ref,
            )

            manifest = store.read_json(result.publish_package_ref)
            self.assertEqual(manifest["status"], "ready_for_final_review")
            self.assertTrue(manifest["manual_copy_ready"])
            self.assertEqual(manifest["publish_mode"], "manual_copy_ready")
            self.assertEqual(manifest["safety_boundary"], "not_published")
            self.assertIn("manual_copy", manifest)
            self.assertIn("xiaohongshu", manifest["manual_copy"])
            self.assertEqual(manifest["audit"]["fact_review_summary"]["confirmed_count"], 1)
            self.assertEqual(manifest["audit"]["fact_review_summary"]["pending_count"], 1)
            self.assertIn("high_risk_sources_count", manifest["audit"]["fact_review_summary"])
            self.assertEqual(manifest["pre_publish_gate"]["status"], "review")
            self.assertEqual(manifest["pre_publish_gate"]["pending_count"], 1)
            self.assertTrue((result.package_dir / "manifest.json").exists())
            self.assertTrue((result.package_dir / "text" / "article.md").exists())
            self.assertTrue((result.package_dir / "images" / "cover.png").exists())
            readme = (result.package_dir / "README.md").read_text(encoding="utf-8")
            self.assertIn("Pre-publish fact gate", readme)

    async def test_publish_package_blocks_removed_claim_still_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = GugaArtifactStore(root=root / "artifacts")
            article = store.write_markdown(
                task_id="task-3",
                kind="article",
                content="# Article\n\nOpenAI improved review speed by 30%.",
            )
            quality = store.write_markdown(task_id="task-3", kind="quality", content="# Quality")
            research = store.write_json(
                task_id="task-3",
                kind="research_bundle",
                data={
                    "preliminary_claims": [
                        {
                            "claim_id": "claim_removed",
                            "claim": "OpenAI improved review speed by 30%",
                            "source_ref": "input:1",
                            "review_status": "removed",
                            "removed_reason": "Too broad.",
                        }
                    ]
                },
            )
            visual = store.write_json(task_id="task-3", kind="visual_plan", data={"plans": []})

            service = GugaPublishPackageService(artifact_store=store)
            result = service.build_package(
                task_id="task-3",
                selected_topic={"title": "测试选题"},
                article_ref=article.ref,
                platform_draft_refs={},
                quality_report_ref=quality.ref,
                visual_plan_ref=visual.ref,
                generated_assets=[],
                research_bundle_ref=research.ref,
            )

            manifest = store.read_json(result.publish_package_ref)
            self.assertEqual(manifest["pre_publish_gate"]["status"], "blocked")
            self.assertFalse(manifest["pre_publish_gate"]["can_publish"])
            self.assertEqual(
                manifest["pre_publish_gate"]["removed_claims_still_present"][0]["claim_id"],
                "claim_removed",
            )

    def _rules(self, account_dir: Path):
        account_dir.mkdir(parents=True)
        (account_dir / "account_profile.md").write_text("profile", encoding="utf-8")
        (account_dir / "quality_gates.md").write_text("quality", encoding="utf-8")
        (account_dir / "voice_profile.json").write_text(
            json.dumps({"persona": {"brand_name": "咕嘎AI实验室"}}, ensure_ascii=False),
            encoding="utf-8",
        )
        for name in ["banned_lexicon.json", "content_matrix.json", "task_schema.json"]:
            (account_dir / name).write_text("{}", encoding="utf-8")
        (account_dir / "visual_style.json").write_text(
            json.dumps(
                {
                    "brand": "咕嘎AI实验室",
                    "base_prompt": "anime-style Guga mascot",
                    "negative_prompt": "watermark",
                    "persona_reference": {
                        "primary_image": str(account_dir / "guga_persona_reference.png"),
                        "required_for_character_generation": True,
                        "fallback_policy": "fallback",
                    },
                    "cover_style_templates": {
                        "selection_policy": {
                            "default": "premium_infographic",
                            "platform_defaults": {"xiaohongshu": "social_high_click"},
                            "content_type_defaults": {"workflow": "premium_infographic"},
                        },
                        "social_high_click": {
                            "palette": ["Guga blue"],
                            "layout_logic": ["big title"],
                            "text_policy": ["readable title"],
                        },
                        "premium_infographic": {
                            "palette": ["warm off-white"],
                            "layout_logic": ["dashboard cards"],
                            "text_policy": ["sharp headline"],
                        },
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        return GugaAccountLoader(account_dir).load()


if __name__ == "__main__":
    unittest.main()
