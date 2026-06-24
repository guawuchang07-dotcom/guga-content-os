import importlib.util
import tempfile
import unittest
import zipfile
from types import SimpleNamespace
from uuid import uuid4


@unittest.skipIf(importlib.util.find_spec("langgraph") is None, "langgraph is not installed in this environment")
class GugaWorkflowApiTests(unittest.TestCase):
    def test_thread_prefix_uses_guga_namespace_and_user_id(self):
        from app.api.v1.guga_workflow import _thread_prefix

        user_id = uuid4()
        user = SimpleNamespace(id=user_id)

        self.assertEqual(_thread_prefix(user), f"guga_{user_id}_")

    def test_resume_value_supports_topic_selection_and_review_actions(self):
        from app.api.v1.guga_workflow import ResumeGugaWorkflowRequest, _build_resume_value, _resume_message

        select_request = ResumeGugaWorkflowRequest(
            action="select_topic",
            data={"selected_topic_id": "topic-1"},
        )
        review_request = ResumeGugaWorkflowRequest(
            action="request_changes",
            data={"feedback": "make it shorter"},
        )

        self.assertEqual(_build_resume_value(select_request), {"selected_topic_id": "topic-1"})
        self.assertEqual(
            _build_resume_value(review_request),
            {"action": "request_changes", "feedback": "make it shorter"},
        )
        self.assertEqual(
            _resume_message("approve", False, {"action_required": "review_guga_publish_package"}),
            "\u5185\u5bb9\u5df2\u901a\u8fc7\uff0c\u89c6\u89c9\u8ba1\u5212\u548c\u53d1\u5e03\u5305\u5df2\u751f\u6210\uff0c\u8bf7\u6700\u7ec8\u5ba1\u6838",
        )

    def test_summarize_state_exposes_product_history_fields(self):
        from app.api.v1.guga_workflow import _summarize_state

        snapshot = SimpleNamespace(
            values={
                "task_id": "task-1",
                "status": "publish_package_ready",
                "selected_topic": {
                    "title": "Why content workflows need review gates",
                    "angle": "Explain the workflow value before publishing.",
                },
                "topic_candidates": [{"id": "topic-1"}],
                "platform_draft_refs": {"xiaohongshu": "artifact://draft-xhs"},
                "generated_assets": [{"platform": "xiaohongshu"}],
                "publish_package_ref": "artifact://pkg",
                "metadata": {
                    "created_at": "2026-06-22T00:00:00+00:00",
                    "updated_at": "2026-06-22T00:10:00+00:00",
                },
            },
            next=[],
            tasks=[],
        )

        item = _summarize_state("guga_user_thread", snapshot)

        self.assertEqual(item.title, "Why content workflows need review gates")
        self.assertEqual(item.summary, "Explain the workflow value before publishing.")
        self.assertEqual(item.content_counts["topics"], 1)
        self.assertEqual(item.content_counts["platforms"], 1)
        self.assertEqual(item.content_counts["assets"], 1)
        self.assertTrue(item.has_publish_package)
        self.assertEqual(item.updated_at, "2026-06-22T00:10:00+00:00")

    def test_summarize_state_exposes_task_library_metadata(self):
        from app.api.v1.guga_workflow import _summarize_state

        snapshot = SimpleNamespace(
            values={
                "task_id": "task-2",
                "status": "real_content_package_ready",
                "selected_topic": {"title": "Original generated title", "angle": "Original angle"},
                "publish_package_ref": "artifact://pkg",
                "metadata": {
                    "display_title": "My renamed task",
                    "archived": True,
                    "deleted": False,
                    "source_thread_id": "guga_user_original",
                    "created_at": "2026-06-22T01:00:00+00:00",
                    "updated_at": "2026-06-22T01:10:00+00:00",
                },
            },
            next=[],
            tasks=[],
        )

        item = _summarize_state("guga_user_copy", snapshot)

        self.assertEqual(item.title, "My renamed task")
        self.assertTrue(item.is_archived)
        self.assertFalse(item.is_deleted)
        self.assertEqual(item.project_status, "archived")
        self.assertEqual(item.source_thread_id, "guga_user_original")

    def test_task_library_event_history_is_capped(self):
        from app.api.v1.guga_workflow import _append_task_library_event

        metadata = {"task_library_events": [{"action": f"event-{index}"} for index in range(25)]}
        events = _append_task_library_event(metadata, {"action": "latest"})

        self.assertEqual(len(events), 20)
        self.assertEqual(events[-1]["action"], "latest")
        self.assertEqual(events[0]["action"], "event-6")

    def test_task_library_index_round_trips_state_by_user(self):
        from app.api.v1 import guga_workflow as api

        with tempfile.TemporaryDirectory() as temp_dir:
            original_root = api.settings.guga_artifact_root
            api.settings.guga_artifact_root = temp_dir
            try:
                user = SimpleNamespace(id="user-a", username="User A")
                other_user = SimpleNamespace(id="user-b", username="User B")
                thread_id = "guga_user-a_demo_thread"
                values = {
                    "task_id": "task-persisted",
                    "thread_id": thread_id,
                    "status": "publish_package_ready",
                    "metadata": {"display_title": "Persisted local task"},
                }

                api._persist_task_library_state(
                    user,
                    thread_id,
                    values,
                    latest_demo=True,
                    next_nodes=["human_review_publish_package"],
                    interrupt_info={"action_required": "review_guga_publish_package"},
                )

                self.assertEqual(api._load_persisted_state_values(thread_id, user)["task_id"], "task-persisted")
                self.assertIsNone(api._load_persisted_state_values(thread_id, other_user))
                self.assertIn(thread_id, api._remember_persisted_threads(user))
            finally:
                api.settings.guga_artifact_root = original_root

    def test_summarize_state_uses_persisted_interrupt_info(self):
        from app.api.v1.guga_workflow import _summarize_state

        snapshot = SimpleNamespace(
            values={"task_id": "task-3", "status": "publish_package_ready", "metadata": {}},
            next=[],
            tasks=[],
            interrupt_info={"action_required": "review_guga_publish_package"},
        )

        item = _summarize_state("guga_user_thread", snapshot)

        self.assertFalse(item.is_completed)
        self.assertEqual(item.interrupt_info["action_required"], "review_guga_publish_package")

    def test_summarize_state_ignores_empty_values(self):
        from app.api.v1.guga_workflow import _summarize_state

        snapshot = SimpleNamespace(values={}, next=[], tasks=[])

        self.assertIsNone(_summarize_state("guga_user_empty", snapshot))

    def test_summarize_state_uses_demo_title_fallback(self):
        from app.api.v1.guga_workflow import _summarize_state

        snapshot = SimpleNamespace(
            values={
                "task_id": "demo_content_ops_20260622_000000_demo",
                "status": "demo_publish_package_ready_for_review",
                "metadata": {"demo_mode": True},
            },
            next=[],
            tasks=[],
        )

        item = _summarize_state("guga_user_demo", snapshot)

        self.assertEqual(item.title, "Demo content package")

    def test_task_library_status_counts_threads(self):
        from app.api.v1 import guga_workflow as api

        with tempfile.TemporaryDirectory() as temp_dir:
            original_root = api.settings.guga_artifact_root
            api.settings.guga_artifact_root = temp_dir
            try:
                user = SimpleNamespace(id="user-a", username="User A")
                api._persist_task_library_state(
                    user,
                    "guga_user-a_active",
                    {"task_id": "active", "metadata": {"display_title": "Active"}},
                )
                api._persist_task_library_state(
                    user,
                    "guga_user-a_archived",
                    {"task_id": "archived", "metadata": {"archived": True}},
                    latest_demo=True,
                )

                status = api._task_library_status(user)

                self.assertEqual(status.status, "ok")
                self.assertEqual(status.current_user_threads, 2)
                self.assertEqual(status.active_threads, 1)
                self.assertEqual(status.archived_threads, 1)
                self.assertTrue(status.index_path.endswith(".task_library/workflows.json"))
                self.assertNotIn(temp_dir, status.index_path)
            finally:
                api.settings.guga_artifact_root = original_root

    def test_task_library_backup_creates_local_copy(self):
        from pathlib import Path

        from app.api.v1 import guga_workflow as api

        with tempfile.TemporaryDirectory() as temp_dir:
            original_root = api.settings.guga_artifact_root
            api.settings.guga_artifact_root = temp_dir
            try:
                user = SimpleNamespace(id="user-a", username="User A")
                api._persist_task_library_state(
                    user,
                    "guga_user-a_active",
                    {"task_id": "active", "metadata": {"display_title": "Active"}},
                )

                backup = api._backup_task_library_index()
                backup_path = Path(temp_dir) / backup.backup_path

                self.assertEqual(backup.status, "created")
                self.assertTrue(backup_path.exists())
                self.assertGreater(backup.backup_size_bytes, 0)
                self.assertIn(".task_library/backups/", backup.backup_path)
                self.assertNotIn(temp_dir, backup.backup_path)
            finally:
                api.settings.guga_artifact_root = original_root

    def test_workflow_export_package_includes_state_and_artifacts(self):
        from pathlib import Path

        from app.api.v1 import guga_workflow as api
        from app.guga.artifacts import GugaArtifactStore

        with tempfile.TemporaryDirectory() as temp_dir:
            original_root = api.settings.guga_artifact_root
            api.settings.guga_artifact_root = temp_dir
            try:
                store = GugaArtifactStore(root=temp_dir)
                artifact = store.write_markdown(
                    task_id="task-export",
                    kind="article",
                    content="# Export me",
                    metadata={"provider": "test"},
                )
                values = {
                    "task_id": "task-export",
                    "status": "ready",
                    "article_ref": artifact.ref,
                    "generated_assets": [
                        {
                            "platform": "xiaohongshu",
                            "status": "generated",
                            "file_path": str(Path(temp_dir) / "outside.png"),
                        }
                    ],
                }

                export = api._create_workflow_export_package("guga_user-a_export", SimpleNamespace(id="user-a"), values)
                export_path = Path(temp_dir) / export.export_path

                self.assertEqual(export.status, "created")
                self.assertTrue(export_path.exists())
                self.assertTrue(export.skipped_files)
                with zipfile.ZipFile(export_path) as archive:
                    names = set(archive.namelist())
                self.assertIn("workflow_state.json", names)
                self.assertIn("export_manifest.json", names)
                self.assertIn("README.md", names)
                self.assertIn("artifacts/task-export/001_article.md", names)
                self.assertIn("artifacts/task-export/001_article.md.meta.json", names)
            finally:
                api.settings.guga_artifact_root = original_root


if __name__ == "__main__":
    unittest.main()
