import json
import tempfile
import unittest
from pathlib import Path

from app.guga.account_loader import GugaAccountLoader
from app.guga.artifacts import GugaArtifactStore
from app.guga.quality_service import GugaQualityService, STATUS_BLOCKED
from app.guga.writer_service import GugaWriterService


class UnconfiguredProvider:
    model = "claude-sonnet-test"
    base_url = ""
    api_key = ""

    def is_configured(self):
        return False


class ConfiguredFakeProvider:
    model = "claude-sonnet-test"
    base_url = "https://writer.example.test"
    api_key = "fake-key"

    def __init__(self):
        self.calls = []

    def is_configured(self):
        return True

    async def complete(self, messages, *, max_tokens=4096, temperature=0.3):
        from app.providers.claude_writer import WriterResult

        self.calls.append({"messages": messages, "max_tokens": max_tokens, "temperature": temperature})
        return WriterResult(
            content="# Real provider sample\n\nThis is returned by the fake real provider path.",
            model=self.model,
            response_id="resp-test",
            usage={"prompt_tokens": 7, "completion_tokens": 11, "total_tokens": 18},
        )


class GugaWriterQualityTests(unittest.IsolatedAsyncioTestCase):
    async def test_writer_creates_placeholder_artifact_refs_when_provider_unconfigured(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            research = store.write_markdown(
                task_id="task-1",
                kind="research_bundle",
                content="# Research\n\nplaceholder",
            )
            service = GugaWriterService(rules, artifact_store=store, provider=UnconfiguredProvider())

            result = await service.run_staged_writing(
                task_id="task-1",
                selected_topic={
                    "id": "topic-1",
                    "title": "AI content workflow",
                    "truth_label": "needs_review",
                },
                research_bundle_ref=research.ref,
            )

            self.assertTrue(result.article_ref.startswith("artifact://task-1/"))
            self.assertEqual(
                list(result.platform_draft_refs.keys()),
                ["xiaohongshu", "wechat", "douyin", "x-twitter"],
            )
            self.assertFalse(result.provider_configured)
            self.assertEqual(result.provider_status["mode"], "placeholder")
            self.assertEqual(result.provider_status["stages"]["stage_1_article"]["mode"], "placeholder")
            self.assertGreaterEqual(len(result.claims_to_verify), 1)
            article_meta = json.loads(
                (
                    store.resolve_ref(result.article_ref).with_name(
                        store.resolve_ref(result.article_ref).name + ".meta.json"
                    )
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(article_meta["provider_mode"], "placeholder")
            douyin = store.read_text(result.platform_draft_refs["douyin"])
            self.assertIn("Provider", douyin)

    async def test_writer_real_provider_smoke_calls_only_main_article_stage(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            research = store.write_markdown(task_id="task-real", kind="research_bundle", content="# Research")
            provider = ConfiguredFakeProvider()
            service = GugaWriterService(rules, artifact_store=store, provider=provider)

            result = await service.run_staged_writing(
                task_id="task-real",
                selected_topic={"id": "topic-1", "title": "Real writer smoke", "truth_label": "needs_review"},
                research_bundle_ref=research.ref,
            )

            self.assertEqual(len(provider.calls), 1)
            self.assertEqual(provider.calls[0]["max_tokens"], 2600)
            self.assertTrue(result.provider_configured)
            self.assertEqual(result.provider_status["stages"]["stage_1_article"]["mode"], "real")
            self.assertIn("elapsed_ms", result.provider_status["stages"]["stage_1_article"])
            self.assertEqual(result.provider_status["stages"]["stage_2_xiaohongshu"]["mode"], "placeholder")
            self.assertEqual(result.token_usage["stage_1_article_total_tokens"], 18)
            article = store.read_text(result.article_ref)
            self.assertIn("Real provider sample", article)
            article_meta = json.loads(
                (
                    store.resolve_ref(result.article_ref).with_name(
                        store.resolve_ref(result.article_ref).name + ".meta.json"
                    )
                ).read_text(encoding="utf-8")
            )
            self.assertEqual(article_meta["provider_mode"], "real")
            self.assertEqual(article_meta["model"], "claude-sonnet-test")
            self.assertEqual(article_meta["response_id"], "resp-test")
            self.assertIn("elapsed_ms", article_meta)
            self.assertEqual(article_meta["usage"]["total_tokens"], 18)

    async def test_writer_compacts_research_bundle_before_real_article_prompt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            long_tail = "FULL_RESEARCH_SHOULD_NOT_BE_INCLUDED " * 200
            research = store.write_json(
                task_id="task-compact",
                kind="research_bundle",
                data={
                    "input_summary": {
                        "char_count": 5000,
                        "preview": "compact preview for writing",
                    },
                    "source_summary": {"total_sources": 1},
                    "pasted_source_segments": [
                        {
                            "text_excerpt": "important source excerpt",
                            "text": long_tail,
                        }
                    ],
                    "preliminary_claims": [
                        {
                            "claim": "claim to handle carefully",
                            "evidence_status": "supported_by_input",
                            "source_label": "input:1",
                            "review_status": "pending",
                        }
                    ],
                    "debug_full_payload": long_tail,
                },
            )
            provider = ConfiguredFakeProvider()
            service = GugaWriterService(rules, artifact_store=store, provider=provider)

            await service.run_staged_writing(
                task_id="task-compact",
                selected_topic={
                    "id": "topic-1",
                    "title": "Compact research prompt",
                    "truth_label": "needs_review",
                    "raw": {"large": long_tail},
                },
                research_bundle_ref=research.ref,
            )

            prompt = provider.calls[0]["messages"][1].content
            self.assertIn("Research Context", prompt)
            self.assertIn("compact preview for writing", prompt)
            self.assertIn("important source excerpt", prompt)
            self.assertIn("claim to handle carefully", prompt)
            self.assertNotIn("FULL_RESEARCH_SHOULD_NOT_BE_INCLUDED", prompt)
            self.assertIn("[omitted from writing prompt]", prompt)

    async def test_writer_can_real_generate_selected_platform_drafts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            research = store.write_markdown(task_id="task-real-platforms", kind="research_bundle", content="# Research")
            provider = ConfiguredFakeProvider()
            service = GugaWriterService(rules, artifact_store=store, provider=provider)

            result = await service.run_staged_writing(
                task_id="task-real-platforms",
                selected_topic={"id": "topic-1", "title": "Real platform package", "truth_label": "needs_review"},
                research_bundle_ref=research.ref,
                platforms=["xiaohongshu", "wechat", "x-twitter"],
                real_platforms=["xiaohongshu", "wechat", "x-twitter"],
            )

            self.assertEqual(len(provider.calls), 4)
            self.assertEqual(provider.calls[0]["max_tokens"], 2600)
            self.assertEqual(provider.calls[1]["max_tokens"], 1800)
            self.assertEqual(result.provider_status["stages"]["stage_1_article"]["mode"], "real")
            self.assertEqual(result.provider_status["stages"]["stage_2_xiaohongshu"]["mode"], "real")
            self.assertEqual(result.provider_status["stages"]["stage_2_wechat"]["mode"], "real")
            self.assertEqual(result.provider_status["stages"]["stage_2_x-twitter"]["mode"], "real")
            for platform, ref in result.platform_draft_refs.items():
                meta_path = store.resolve_ref(ref).with_name(store.resolve_ref(ref).name + ".meta.json")
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                self.assertEqual(meta["provider_mode"], "real", platform)
                self.assertEqual(meta["response_id"], "resp-test")
                self.assertEqual(meta["elapsed_ms"], result.provider_status["stages"][f"stage_2_{platform}"]["elapsed_ms"])

    async def test_writer_can_be_configured_but_disabled_for_normal_workflow(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            research = store.write_markdown(task_id="task-safe", kind="research_bundle", content="# Research")
            provider = ConfiguredFakeProvider()
            service = GugaWriterService(rules, artifact_store=store, provider=provider)

            result = await service.run_staged_writing(
                task_id="task-safe",
                selected_topic={"id": "topic-1", "title": "Safe default workflow", "truth_label": "needs_review"},
                research_bundle_ref=research.ref,
                max_real_writes=0,
            )

            self.assertEqual(provider.calls, [])
            self.assertTrue(result.provider_configured)
            self.assertEqual(result.provider_status["mode"], "placeholder")
            self.assertEqual(result.provider_status["stages"]["stage_1_article"]["mode"], "placeholder")
            self.assertIn("manual provider smoke test", result.provider_status["reason"])

    async def test_quality_service_flags_placeholder_article_for_human_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            service = GugaQualityService(rules, artifact_store=store)
            result = service.check_article(
                article="This paragraph has no usable hook. It is intentionally weak for quality testing.",
                selected_topic={"title": "Test", "truth_label": "needs_review"},
                claims_to_verify=[{"claim": "Needs review"}],
                research_bundle_ref="artifact://task/research.md",
            )
            report_ref = service.write_report(task_id="task-2", result=result, selected_topic={"id": "topic-2"})

            self.assertEqual(result.status, STATUS_BLOCKED)
            self.assertTrue(report_ref.startswith("artifact://task-2/"))
            self.assertIn("Auto Quality Report", store.read_text(report_ref))

    async def test_quality_service_includes_fact_risk_summary_from_research_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            research = store.write_json(
                task_id="task-3",
                kind="research_bundle",
                data={
                    "preliminary_claims": [
                        {
                            "claim": "OpenAI said the process is 30% faster in 2026.",
                            "source_ref": "input:1",
                            "source_label": "User input",
                            "evidence_status": "supported_by_input",
                            "risk_tags": ["number", "date", "judgement"],
                            "why_needs_verification": "User input only.",
                        }
                    ],
                    "needs_verification_claims": [
                        {
                            "claim": "OpenAI said the process is 30% faster in 2026.",
                            "source_ref": "input:1",
                            "source_label": "User input",
                            "evidence_status": "supported_by_input",
                            "risk_tags": ["number", "date", "judgement"],
                            "why_needs_verification": "User input only.",
                        }
                    ],
                    "fetch_failures": [
                        {"source_ref": "url:1", "url": "https://example.com/a", "reason": "timeout"}
                    ],
                    "source_summary": {"fetched_url_count": 0, "failed_url_count": 1},
                },
            )
            service = GugaQualityService(rules, artifact_store=store)
            result = service.check_article(
                article="This quality test should include fact risk details in the report.",
                selected_topic={"title": "Test", "truth_label": "needs_review"},
                claims_to_verify=[{"claim": "Needs review"}],
                research_bundle_ref=research.ref,
            )

            self.assertIn("fact_check_summary", result.summary)
            self.assertGreaterEqual(result.summary["claims_to_verify_count"], 2)
            self.assertIn("Fact Risk Summary", result.report_markdown)
            self.assertIn("URL fetch failures", result.report_markdown)
            self.assertIn("Claim Status Governance", result.report_markdown)
            self.assertIn("Source Credibility", result.report_markdown)
            self.assertIn("Publish Readiness", result.report_markdown)

    async def test_quality_service_counts_review_statuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rules = self._rules(root / "account")
            store = GugaArtifactStore(root=root / "artifacts")
            research = store.write_json(
                task_id="task-4",
                kind="research_bundle",
                data={
                    "preliminary_claims": [
                        {
                            "claim_id": "claim-1",
                            "claim": "Confirmed claim.",
                            "source_ref": "input:1",
                            "source_label": "User input",
                            "evidence_status": "supported_by_input",
                            "review_status": "confirmed",
                        },
                        {
                            "claim_id": "claim-2",
                            "claim": "Disputed claim.",
                            "source_ref": "input:2",
                            "source_label": "User input",
                            "evidence_status": "supported_by_input",
                            "review_status": "disputed",
                        },
                        {
                            "claim_id": "claim-3",
                            "claim": "Removed claim.",
                            "source_ref": "url:1",
                            "source_label": "Example",
                            "evidence_status": "fetch_failed",
                            "review_status": "removed",
                        },
                    ],
                    "fetch_failures": [
                        {"source_ref": "url:1", "url": "https://example.com/a", "reason": "timeout", "source_type": "fetch_failed"}
                    ],
                    "source_catalog": [
                        {"source_ref": "input:1", "source_label": "User input", "source_type": "user_pasted"},
                        {"source_ref": "url:1", "source_label": "Example", "source_type": "fetch_failed"},
                    ],
                },
            )
            service = GugaQualityService(rules, artifact_store=store)
            result = service.check_article(
                article="This paragraph has no usable hook.",
                selected_topic={"title": "Test", "truth_label": "needs_review"},
                claims_to_verify=[],
                research_bundle_ref=research.ref,
            )

            fact_summary = result.summary["fact_check_summary"]
            self.assertEqual(fact_summary["confirmed_count"], 1)
            self.assertEqual(fact_summary["disputed_count"], 1)
            self.assertEqual(fact_summary["removed_count"], 1)
            self.assertGreaterEqual(fact_summary["high_risk_sources_count"], 1)
            self.assertIn("Confirmed", result.report_markdown)
            self.assertIn("Disputed", result.report_markdown)
            self.assertIn("Removed", result.report_markdown)

    def _rules(self, account_dir: Path):
        account_dir.mkdir(parents=True)
        (account_dir / "account_profile.md").write_text("profile", encoding="utf-8")
        (account_dir / "quality_gates.md").write_text("quality", encoding="utf-8")
        (account_dir / "voice_profile.json").write_text(
            json.dumps(
                {
                    "persona": {"brand_name": "Guga AI Lab"},
                    "sentence_rules": {
                        "hard_max_chinese_chars": 35,
                        "long_sentence_ratio_limit": 0.1,
                        "paragraph_max_sentences": 3,
                    },
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (account_dir / "banned_lexicon.json").write_text(
            json.dumps(
                {
                    "strict_ban": {"terms": ["forbidden strict phrase"]},
                    "warn": {"terms": ["generic warn phrase"]},
                    "pattern_rules": [
                        {
                            "id": "generic_opening",
                            "pattern": "intentionally weak",
                            "threshold": 1,
                            "severity": "strict_ban",
                            "action": "rewrite opening",
                        }
                    ],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (account_dir / "content_matrix.json").write_text("{}", encoding="utf-8")
        (account_dir / "task_schema.json").write_text("{}", encoding="utf-8")
        (account_dir / "visual_style.json").write_text(
            json.dumps({"brand": "Guga AI Lab"}, ensure_ascii=False),
            encoding="utf-8",
        )
        return GugaAccountLoader(account_dir).load()


if __name__ == "__main__":
    unittest.main()
