import unittest

from app.guga.research_service import build_research_bundle, extract_page_parts, extract_urls, update_claim_review


class GugaResearchServiceTests(unittest.TestCase):
    def test_builds_bundle_from_url_and_pasted_source(self):
        def fake_fetcher(url, **kwargs):
            return {
                "url": url,
                "title": "OpenAI workflow report",
                "description": "A report says the workflow improved review speed by 30%.",
                "text_excerpt": "OpenAI released a workflow update in 2026. The team says review speed improved by 30%.",
                "content_type": "text/html",
            }

        bundle = build_research_bundle(
            "Source: OpenAI says review speed improved by 30% in 2026.\nhttps://example.com/report",
            fetcher=fake_fetcher,
        )

        self.assertEqual(bundle["source_summary"]["fetched_url_count"], 1)
        self.assertEqual(bundle["source_summary"]["pasted_segment_count"], 1)
        self.assertGreaterEqual(bundle["risk_summary"]["claims_total"], 1)
        self.assertGreaterEqual(bundle["risk_summary"]["needs_verification_count"], 1)
        self.assertTrue(bundle["url_sources"][0]["title"])
        self.assertTrue(bundle["url_sources"][0]["source_id"].startswith("source_"))
        self.assertIn(bundle["url_sources"][0]["source_type"], {"fetched_webpage", "media_report"})
        self.assertTrue(bundle["preliminary_claims"][0]["claim_id"].startswith("claim_"))
        self.assertEqual(bundle["preliminary_claims"][0]["review_status"], "pending")

    def test_blocks_localhost_url_without_calling_fetcher(self):
        called = False

        def fake_fetcher(url, **kwargs):
            nonlocal called
            called = True
            return {"title": "should not run"}

        bundle = build_research_bundle(
            "source: check http://127.0.0.1:8000/admin before publishing",
            fetcher=fake_fetcher,
        )

        self.assertFalse(called)
        self.assertEqual(bundle["source_summary"]["fetched_url_count"], 0)
        self.assertEqual(bundle["source_summary"]["failed_url_count"], 1)
        self.assertIn("not allowed", bundle["fetch_failures"][0]["reason"])

    def test_input_only_claim_is_marked_for_human_verification(self):
        bundle = build_research_bundle(
            "根据以下资料：Claude Sonnet 在 2026 年让内容团队效率提升 50%，这是最好的自动化方案。"
        )

        self.assertGreaterEqual(bundle["risk_summary"]["user_supported_count"], 1)
        self.assertGreaterEqual(bundle["risk_summary"]["needs_verification_count"], 1)
        first = bundle["needs_verification_claims"][0]
        self.assertEqual(first["evidence_status"], "supported_by_input")
        self.assertEqual(first["source_type"], "user_pasted")
        self.assertEqual(first["review_status"], "pending")

    def test_can_update_claim_review_status(self):
        bundle = build_research_bundle(
            "根据以下资料：Claude Sonnet 在 2026 年让内容团队效率提升 50%，这是最好的自动化方案。"
        )
        claim_id = bundle["preliminary_claims"][0]["claim_id"]

        updated, old_claim, new_claim = update_claim_review(
            bundle,
            claim_id=claim_id,
            review_status="confirmed",
            reviewer="Editor One",
            reviewed_at="2026-06-18T12:00:00+00:00",
            review_note="Checked against source material.",
        )

        self.assertEqual(old_claim["review_status"], "pending")
        self.assertEqual(new_claim["review_status"], "confirmed")
        self.assertEqual(new_claim["reviewer"], "Editor One")
        self.assertEqual(updated["claim_review_summary"]["confirmed_count"], 1)
        self.assertEqual(updated["claim_review_summary"]["pending_count"], 0)

    def test_removed_claim_is_excluded_from_needs_verification(self):
        bundle = build_research_bundle(
            "根据以下资料：OpenAI 在 2026 年让审核效率提升 30%，这是唯一正确方案。"
        )
        claim_id = bundle["preliminary_claims"][0]["claim_id"]

        updated, _old_claim, new_claim = update_claim_review(
            bundle,
            claim_id=claim_id,
            review_status="removed",
            reviewer="Editor One",
            reviewed_at="2026-06-18T12:00:00+00:00",
            removed_reason="Too broad for publication.",
        )

        self.assertEqual(new_claim["review_status"], "removed")
        self.assertEqual(updated["claim_review_summary"]["removed_count"], 1)
        self.assertEqual(updated["claim_review_summary"]["needs_verification_count"], 0)

    def test_extracts_basic_html_parts(self):
        title, description, excerpt = extract_page_parts(
            """
            <html><head><title>Test Page</title>
            <meta name="description" content="Short description"></head>
            <body><p>OpenAI shipped a product update in 2026 with 20% faster review.</p></body></html>
            """,
            content_type="text/html",
        )

        self.assertEqual(title, "Test Page")
        self.assertEqual(description, "Short description")
        self.assertIn("20% faster", excerpt)

    def test_extract_urls_dedupes_trailing_punctuation(self):
        self.assertEqual(
            extract_urls("See https://example.com/report, and https://example.com/report."),
            ["https://example.com/report"],
        )


if __name__ == "__main__":
    unittest.main()
