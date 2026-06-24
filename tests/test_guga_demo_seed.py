import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from app.api.v1.guga_workflow import (
    SeedGugaDemoRequest,
    _GUGA_DEMO_LATEST_THREAD,
    _GUGA_THREAD_INDEX,
    _seed_demo_state,
    get_latest_guga_demo_workflow,
    seed_guga_demo_workflow,
)
from app.guga.artifacts import GugaArtifactStore
from app.guga.demo_seed import DEMO_TASK_PREFIX, GugaDemoSeedService


class GugaDemoSeedServiceTests(unittest.TestCase):
    def test_demo_seed_creates_deterministic_local_artifacts_without_network(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            result = GugaDemoSeedService(artifact_store=store).create_demo(
                user_id="local-dev",
                thread_id="guga_local-dev_demo_test",
            )
            state = result.state

            self.assertTrue(state["task_id"].startswith(DEMO_TASK_PREFIX))
            self.assertTrue(state["metadata"]["demo_mode"])
            self.assertEqual(set(state["platform_draft_refs"]), {"xiaohongshu", "wechat", "douyin", "x-twitter"})
            self.assertEqual(state["pre_publish_gate"]["status"], "blocked")
            self.assertFalse(state["pre_publish_gate"]["can_publish"])
            self.assertTrue(all(asset["status"] == "skipped" for asset in state["generated_assets"]))

            research = store.read_json(state["research_bundle_ref"])
            self.assertEqual(research["source_summary"]["fetched_url_count"], 0)
            self.assertEqual(research["source_summary"]["failed_url_count"], 0)
            self.assertEqual(research["source_summary"]["pasted_segment_count"], 3)
            self.assertEqual(research["source_catalog"][0]["source_type"], "demo_source")
            self.assertIn("does not fetch real webpages", " ".join(research["notes"]))
            self.assertEqual(research["claim_review_summary"]["confirmed_count"], 1)
            self.assertEqual(research["claim_review_summary"]["pending_count"], 1)
            self.assertEqual(research["claim_review_summary"]["disputed_count"], 1)
            self.assertEqual(research["claim_review_summary"]["removed_count"], 1)

            manifest = store.read_json(state["publish_package_ref"])
            self.assertIn("pre_publish_gate", manifest)
            self.assertIn("does not mean the content has been published", manifest["note"])
            readme = Path(manifest["readme_path"]).read_text(encoding="utf-8")
            self.assertIn("This package does not perform automatic platform publishing.", readme)

            manifest_path = store.resolve_ref(state["publish_package_ref"])
            audit_log = manifest_path.parent / ".audit" / "guga_audit_log.jsonl"
            self.assertTrue(audit_log.exists())
            audit_text = audit_log.read_text(encoding="utf-8")
            self.assertIn("demo_seed_created", audit_text)
            self.assertIn("pre_publish_gate_evaluated", audit_text)

            labels_path = manifest_path.parent / ".audit" / "version_labels.json"
            self.assertTrue(labels_path.exists())
            self.assertIn("稳定演示版本", labels_path.read_text(encoding="utf-8"))


class GugaDemoSeedApiHelperTests(unittest.IsolatedAsyncioTestCase):
    async def test_seed_demo_state_is_remembered_for_state_and_list_helpers(self):
        user = SimpleNamespace(id="local-dev", username="local-dev")
        response = await _seed_demo_state(user)

        self.assertTrue(response.thread_id.startswith("guga_local-dev_demo_"))
        self.assertEqual(response.interrupt_info["action_required"], "review_guga_publish_package")
        self.assertTrue(response.values["metadata"]["demo_mode"])
        self.assertEqual(_GUGA_DEMO_LATEST_THREAD["local-dev"], response.thread_id)
        self.assertIn(response.thread_id, _GUGA_THREAD_INDEX["local-dev"])

    async def test_demo_seed_and_latest_route_functions_share_latest_thread(self):
        user = SimpleNamespace(id="local-dev", username="local-dev")

        seeded = await seed_guga_demo_workflow(SeedGugaDemoRequest(force_new=True), current_user=user)
        latest = await get_latest_guga_demo_workflow(current_user=user)

        self.assertEqual(latest.thread_id, seeded.thread_id)
        self.assertEqual(latest.values["metadata"]["demo_mode"], True)
        self.assertTrue(latest.values["task_id"].startswith(DEMO_TASK_PREFIX))


if __name__ == "__main__":
    unittest.main()
