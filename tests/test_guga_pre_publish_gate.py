import unittest

from app.guga.pre_publish_gate import evaluate_pre_publish_gate


class GugaPrePublishGateTests(unittest.TestCase):
    def test_all_confirmed_claims_pass(self):
        gate = evaluate_pre_publish_gate(
            research_bundle={
                "preliminary_claims": [
                    {"claim_id": "claim_1", "claim": "Confirmed claim", "review_status": "confirmed"}
                ]
            },
            article_text="Confirmed claim",
        )

        self.assertEqual(gate["status"], "pass")
        self.assertTrue(gate["can_publish"])
        self.assertEqual(gate["confirmed_count"], 1)

    def test_disputed_claim_blocks(self):
        gate = evaluate_pre_publish_gate(
            research_bundle={
                "preliminary_claims": [
                    {"claim_id": "claim_1", "claim": "Disputed claim", "review_status": "disputed"}
                ]
            }
        )

        self.assertEqual(gate["status"], "blocked")
        self.assertFalse(gate["can_publish"])
        self.assertEqual(gate["disputed_count"], 1)
        self.assertTrue(gate["disputed_claims"])

    def test_pending_claims_trigger_review(self):
        gate = evaluate_pre_publish_gate(
            research_bundle={
                "preliminary_claims": [
                    {"claim_id": "claim_1", "claim": "Pending claim", "review_status": "pending"}
                ]
            }
        )

        self.assertEqual(gate["status"], "review")
        self.assertTrue(gate["can_publish"])
        self.assertEqual(gate["pending_count"], 1)
        self.assertTrue(gate["warning_reasons"])

    def test_removed_claim_still_in_text_blocks(self):
        gate = evaluate_pre_publish_gate(
            research_bundle={
                "preliminary_claims": [
                    {
                        "claim_id": "claim_1",
                        "claim": "OpenAI improved review speed by 30%",
                        "review_status": "removed",
                    }
                ]
            },
            article_text="Intro. OpenAI improved review speed by 30%. Outro.",
        )

        self.assertEqual(gate["status"], "blocked")
        self.assertFalse(gate["can_publish"])
        self.assertEqual(gate["removed_count"], 1)
        self.assertEqual(gate["removed_claims_still_present"][0]["claim_id"], "claim_1")

    def test_no_claims_review_not_pass(self):
        gate = evaluate_pre_publish_gate(research_bundle={"preliminary_claims": []})

        self.assertEqual(gate["status"], "review")
        self.assertTrue(gate["can_publish"])
        self.assertIn("No claims", gate["warning_reasons"][0])


if __name__ == "__main__":
    unittest.main()
