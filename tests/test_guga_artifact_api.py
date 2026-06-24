import tempfile
import unittest
import hashlib
from pathlib import Path
from types import SimpleNamespace

from fastapi import HTTPException

from app.api.v1.guga_workflow import (
    UpdateGugaClaimReviewRequest,
    LabelGugaArtifactVersionRequest,
    RollbackGugaArtifactRequest,
    UpdateGugaArtifactRequest,
    ResumeGugaWorkflowRequest,
    _build_artifact_response,
    _build_history_artifact_response,
    _diff_artifact_versions,
    _diff_artifact_history,
    _label_artifact_version,
    _list_artifact_history,
    _list_artifact_audit,
    _list_research_claims,
    _rollback_artifact_content,
    _update_research_claim_review,
    _update_artifact_content,
    _ensure_publish_gate_allows_approve,
)
from app.guga.artifacts import GugaArtifactStore


class GugaArtifactApiTests(unittest.TestCase):
    def test_reads_json_with_parsed_and_raw_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_json(
                task_id="task-1",
                kind="visual_plan",
                data={"plans": [{"platform": "xiaohongshu"}]},
            )

            response = _build_artifact_response(artifact.ref, store=store)

            self.assertEqual(response.kind, "json")
            self.assertEqual(response.parsed_json["plans"][0]["platform"], "xiaohongshu")
            self.assertIn('"plans"', response.raw_text)
            self.assertEqual(response.static_url, None)

    def test_reads_markdown_as_raw_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="# Article\n\nBody")

            response = _build_artifact_response(artifact.ref, store=store)

            self.assertEqual(response.kind, "markdown")
            self.assertEqual(response.raw_text, "# Article\n\nBody")
            self.assertEqual(response.parsed_json, None)

    def test_image_ref_returns_metadata_without_base64_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image_path = root / "task-1" / "001_cover.png"
            image_path.parent.mkdir(parents=True)
            image_path.write_bytes(b"fake-png")
            store = GugaArtifactStore(root=root)

            response = _build_artifact_response("artifact://task-1/001_cover.png", store=store)

            self.assertEqual(response.kind, "image")
            self.assertEqual(response.mime_type, "image/png")
            self.assertEqual(response.raw_text, None)
            self.assertEqual(response.parsed_json, None)
            self.assertEqual(response.size_bytes, len(b"fake-png"))

    def test_rejects_refs_that_escape_artifact_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "guga_artifacts"
            evil = Path(tmp) / "guga_artifacts_evil"
            root.mkdir()
            evil.mkdir()
            (evil / "secret.txt").write_text("nope", encoding="utf-8")
            store = GugaArtifactStore(root=root)

            with self.assertRaises(HTTPException) as raised:
                _build_artifact_response("artifact://../guga_artifacts_evil/secret.txt", store=store)

            self.assertEqual(raised.exception.status_code, 400)

    def test_missing_artifact_returns_clear_404(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)

            with self.assertRaises(HTTPException) as raised:
                _build_artifact_response("artifact://task-1/missing.md", store=store)

            self.assertEqual(raised.exception.status_code, 404)

    def test_updates_markdown_and_preserves_history_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="# Article\n\nOld")
            version = _build_artifact_response(artifact.ref, store=store).metadata

            response = _update_artifact_content(
                UpdateGugaArtifactRequest(ref=artifact.ref, raw_text="# Article\n\nNew"),
                store=store,
            )

            self.assertEqual(response.updated_ref, artifact.ref)
            self.assertEqual(store.read_text(artifact.ref), "# Article\n\nNew")
            self.assertTrue((Path(tmp) / response.backup_path).exists())
            self.assertIn("sha256", response.model_dump())
            self.assertIsInstance(version, dict)

    def test_save_writes_audit_entry_with_actor_reason_and_label(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            actor = SimpleNamespace(id="editor-1", username="Editor One")
            artifact = store.write_markdown(task_id="task-1", kind="article", content="# Article\n\nOld")

            response = _update_artifact_content(
                UpdateGugaArtifactRequest(
                    ref=artifact.ref,
                    raw_text="# Article\n\nNew",
                    reason="Polish the opening",
                    version_label="人工精修版",
                ),
                store=store,
                current_user=actor,
            )
            audit = _list_artifact_audit(artifact.ref, store=store)

            self.assertEqual(response.audit_entry["operation_type"], "save")
            self.assertEqual(response.audit_entry["actor_id"], "editor-1")
            self.assertEqual(response.audit_entry["reason"], "Polish the opening")
            self.assertEqual(response.audit_entry["version_label"], "人工精修版")
            self.assertEqual(audit.total, 1)
            self.assertEqual(audit.audit[0].new_version, response.version)

    def test_rejects_invalid_json_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_json(task_id="task-1", kind="visual_plan", data={"plans": []})

            with self.assertRaises(HTTPException) as raised:
                _update_artifact_content(
                    UpdateGugaArtifactRequest(ref=artifact.ref, raw_text='{"plans": '),
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 400)

    def test_rejects_unwritable_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            script_path = root / "task-1" / "tool.py"
            script_path.parent.mkdir(parents=True)
            script_path.write_text("print('no')", encoding="utf-8")
            store = GugaArtifactStore(root=root)

            with self.assertRaises(HTTPException) as raised:
                _update_artifact_content(
                    UpdateGugaArtifactRequest(ref="artifact://task-1/tool.py", raw_text="print('still no')"),
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 400)

    def test_rejects_version_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="# Article\n\nOld")

            with self.assertRaises(HTTPException) as raised:
                _update_artifact_content(
                    UpdateGugaArtifactRequest(
                        ref=artifact.ref,
                        raw_text="# Article\n\nNew",
                        expected_version="not-the-current-hash",
                    ),
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 409)

    def test_rejects_publish_manifest_with_missing_required_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_json(
                task_id="task-1",
                kind="publish_package_manifest",
                data={
                    "task_id": "task-1",
                    "selected_topic": {},
                    "text": {"platform_drafts": {}},
                    "audit": {},
                    "source": {},
                    "images": [],
                    "publish_targets": [],
                    "status": "ready_for_final_review",
                },
            )

            with self.assertRaises(HTTPException) as raised:
                _update_artifact_content(
                    UpdateGugaArtifactRequest(ref=artifact.ref, raw_text='{"task_id": "task-1"}'),
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 400)

    def test_lists_reads_diffs_and_rolls_back_history_versions(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="line 1\nold line\n")

            _update_artifact_content(
                UpdateGugaArtifactRequest(ref=artifact.ref, raw_text="line 1\nnew line\n"),
                store=store,
            )
            _update_artifact_content(
                UpdateGugaArtifactRequest(ref=artifact.ref, raw_text="line 1\nnew line\nsecond edit\n"),
                store=store,
            )

            history = _list_artifact_history(artifact.ref, store=store)
            self.assertGreaterEqual(history.total, 2)
            old_version = next(item.version for item in history.history if "old line" in item.preview_text)

            historical = _build_history_artifact_response(artifact.ref, old_version, store=store)
            self.assertEqual(historical.raw_text, "line 1\nold line\n")

            diff = _diff_artifact_history(artifact.ref, old_version, store=store)
            self.assertIn("-old line", diff.unified_diff)
            self.assertIn("+new line", diff.unified_diff)
            self.assertGreaterEqual(diff.changed_lines_count, 2)

            rollback = _rollback_artifact_content(
                RollbackGugaArtifactRequest(ref=artifact.ref, version=old_version),
                store=store,
            )
            self.assertEqual(rollback.updated_ref, artifact.ref)
            self.assertEqual(store.read_text(artifact.ref), "line 1\nold line\n")
            self.assertGreaterEqual(_list_artifact_history(artifact.ref, store=store).total, 3)

    def test_labels_history_version_and_records_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            actor = SimpleNamespace(id="editor-1", username="Editor One")
            artifact = store.write_markdown(task_id="task-1", kind="article", content="first draft")
            _update_artifact_content(
                UpdateGugaArtifactRequest(ref=artifact.ref, raw_text="polished draft"),
                store=store,
            )
            version = _list_artifact_history(artifact.ref, store=store).history[0].version

            response = _label_artifact_version(
                LabelGugaArtifactVersionRequest(
                    ref=artifact.ref,
                    version=version,
                    label="初稿",
                    note="Original model output",
                ),
                store=store,
                current_user=actor,
            )
            history = _list_artifact_history(artifact.ref, store=store)
            audit = _list_artifact_audit(artifact.ref, store=store)

            self.assertEqual(response.label, "初稿")
            self.assertEqual(history.history[0].version_label, "初稿")
            self.assertEqual(history.history[0].label_note, "Original model output")
            self.assertEqual(audit.audit[0].operation_type, "label_version")

    def test_diffs_any_two_versions_without_using_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="line 1\nold line\n")
            _update_artifact_content(
                UpdateGugaArtifactRequest(ref=artifact.ref, raw_text="line 1\nnew line\n"),
                store=store,
            )
            _update_artifact_content(
                UpdateGugaArtifactRequest(ref=artifact.ref, raw_text="line 1\nnew line\nsecond edit\n"),
                store=store,
            )
            history = _list_artifact_history(artifact.ref, store=store)
            old_version = next(item.version for item in history.history if "old line" in item.preview_text)
            new_version = next(item.version for item in history.history if "new line" in item.preview_text)

            diff = _diff_artifact_versions(artifact.ref, old_version, new_version, store=store)

            self.assertIn("-old line", diff.unified_diff)
            self.assertIn("+new line", diff.unified_diff)
            self.assertGreaterEqual(diff.changed_lines_count, 2)

    def test_rollback_writes_reason_and_target_version_to_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="old copy")
            _update_artifact_content(
                UpdateGugaArtifactRequest(ref=artifact.ref, raw_text="bad edit"),
                store=store,
            )
            old_version = _list_artifact_history(artifact.ref, store=store).history[0].version

            _rollback_artifact_content(
                RollbackGugaArtifactRequest(
                    ref=artifact.ref,
                    version=old_version,
                    reason="Bad edit introduced factual risk",
                    version_label="回滚版本",
                ),
                store=store,
            )
            audit = _list_artifact_audit(artifact.ref, store=store)

            rollback_entry = next(item for item in audit.audit if item.operation_type == "rollback")
            self.assertEqual(rollback_entry.reason, "Bad edit introduced factual risk")
            self.assertEqual(rollback_entry.rollback_target_version, old_version)
            self.assertEqual(rollback_entry.version_label, "回滚版本")

    def test_history_version_cannot_be_used_as_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="old")
            _update_artifact_content(
                UpdateGugaArtifactRequest(ref=artifact.ref, raw_text="new"),
                store=store,
            )

            with self.assertRaises(HTTPException) as raised:
                _build_history_artifact_response(artifact.ref, "../secret", store=store)

            self.assertEqual(raised.exception.status_code, 400)

    def test_history_ignores_files_that_do_not_match_artifact_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="old")
            path = store.resolve_ref(artifact.ref)
            history_dir = path.parent / ".history"
            history_dir.mkdir()
            (history_dir / "other.md.20260101T000000Z.bak").write_text("not this artifact", encoding="utf-8")

            history = _list_artifact_history(artifact.ref, store=store)

            self.assertEqual(history.total, 0)

    def test_rollback_rejects_unwritable_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image_path = root / "task-1" / "cover.png"
            image_path.parent.mkdir(parents=True)
            image_path.write_bytes(b"png")
            history_dir = image_path.parent / ".history"
            history_dir.mkdir()
            history_file = history_dir / "cover.png.20260101T000000Z.bak"
            history_file.write_text("not png", encoding="utf-8")
            version = "manual-version"
            store = GugaArtifactStore(root=root)

            with self.assertRaises(HTTPException) as raised:
                _rollback_artifact_content(
                    RollbackGugaArtifactRequest(ref="artifact://task-1/cover.png", version=version),
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 400)

    def test_rollback_rejects_invalid_publish_manifest_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_json(
                task_id="task-1",
                kind="publish_package_manifest",
                data={
                    "task_id": "task-1",
                    "selected_topic": {},
                    "text": {"platform_drafts": {}},
                    "audit": {},
                    "source": {},
                    "images": [],
                    "publish_targets": [],
                    "status": "ready_for_final_review",
                },
            )
            path = store.resolve_ref(artifact.ref)
            history_dir = path.parent / ".history"
            history_dir.mkdir()
            invalid_manifest = '{"task_id": "task-1"}'
            history_file = history_dir / f"{path.name}.20260101T000000Z.bak"
            history_file.write_text(invalid_manifest, encoding="utf-8")
            version = hashlib.sha256(invalid_manifest.encode("utf-8")).hexdigest()

            with self.assertRaises(HTTPException) as raised:
                _rollback_artifact_content(
                    RollbackGugaArtifactRequest(ref=artifact.ref, version=version),
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 400)

    def test_lists_and_updates_research_claim_review_with_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            actor = SimpleNamespace(id="editor-1", username="Editor One")
            artifact = store.write_json(
                task_id="task-1",
                kind="research_bundle",
                data={
                    "preliminary_claims": [
                        {
                            "claim_id": "claim_1",
                            "claim": "OpenAI improved review speed by 30% in 2026.",
                            "source_ref": "input:1",
                            "source_label": "用户输入",
                            "evidence_status": "supported_by_input",
                            "review_status": "pending",
                        }
                    ],
                    "needs_verification_claims": [
                        {
                            "claim_id": "claim_1",
                            "claim": "OpenAI improved review speed by 30% in 2026.",
                            "source_ref": "input:1",
                            "source_label": "用户输入",
                            "evidence_status": "supported_by_input",
                            "review_status": "pending",
                        }
                    ],
                    "pasted_source_segments": [
                        {"source_ref": "input:1", "source_label": "用户输入", "text": "OpenAI improved review speed by 30% in 2026."}
                    ],
                },
            )
            claims = _list_research_claims(artifact.ref, store=store)

            response = _update_research_claim_review(
                UpdateGugaClaimReviewRequest(
                    ref=artifact.ref,
                    claim_id=claims.claims[0].claim_id,
                    review_status="confirmed",
                    review_note="Confirmed in source notes.",
                    expected_version=claims.version,
                ),
                store=store,
                current_user=actor,
            )
            updated = store.read_json(artifact.ref)
            audit = _list_artifact_audit(artifact.ref, store=store)

            self.assertEqual(response.old_status, "pending")
            self.assertEqual(response.new_status, "confirmed")
            self.assertEqual(updated["preliminary_claims"][0]["review_status"], "confirmed")
            self.assertEqual(updated["claim_review_summary"]["confirmed_count"], 1)
            claim_entry = next(item for item in audit.audit if item.operation_type == "claim_review_update")
            self.assertEqual(claim_entry.metadata["claim_id"], claims.claims[0].claim_id)
            self.assertEqual(claim_entry.metadata["new_status"], "confirmed")

    def test_claim_review_requires_research_json_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_markdown(task_id="task-1", kind="article", content="# Article")

            with self.assertRaises(HTTPException) as raised:
                _list_research_claims(artifact.ref, store=store)

            self.assertEqual(raised.exception.status_code, 400)

    def test_claim_review_rejects_version_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_json(
                task_id="task-1",
                kind="research_bundle",
                data={
                    "preliminary_claims": [
                        {
                            "claim_id": "claim_1",
                            "claim": "Claim to review.",
                            "source_ref": "input:1",
                            "evidence_status": "supported_by_input",
                        }
                    ]
                },
            )

            with self.assertRaises(HTTPException) as raised:
                _update_research_claim_review(
                    UpdateGugaClaimReviewRequest(
                        ref=artifact.ref,
                        claim_id="claim_1",
                        review_status="disputed",
                        expected_version="stale",
                    ),
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 409)

    def test_blocked_publish_approve_attempt_writes_audit(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_json(
                task_id="task-1",
                kind="publish_package_manifest",
                data={
                    "task_id": "task-1",
                    "selected_topic": {},
                    "text": {"platform_drafts": {}},
                    "audit": {},
                    "source": {},
                    "images": [],
                    "publish_targets": [],
                    "pre_publish_gate": {
                        "status": "blocked",
                        "can_publish": False,
                        "blocked_reasons": ["1 disputed claim must be resolved."],
                        "warning_reasons": [],
                        "confirmed_count": 0,
                        "pending_count": 0,
                        "disputed_count": 1,
                        "removed_count": 0,
                    },
                    "status": "ready_for_final_review",
                },
            )
            actor = SimpleNamespace(id="editor-1", username="Editor One")

            with self.assertRaises(HTTPException) as raised:
                _ensure_publish_gate_allows_approve(
                    request=ResumeGugaWorkflowRequest(action="approve"),
                    values={"publish_package_ref": artifact.ref},
                    interrupt_info={"action_required": "review_guga_publish_package"},
                    current_user=actor,
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 409)
            audit = _list_artifact_audit(artifact.ref, store=store)
            attempt = next(item for item in audit.audit if item.operation_type == "blocked_publish_attempt")
            self.assertEqual(attempt.actor_id, "editor-1")
            self.assertEqual(attempt.metadata["status"], "blocked")

    def test_blocked_publish_approve_attempt_checks_package_ref_without_interrupt_payload(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=tmp)
            artifact = store.write_json(
                task_id="task-1",
                kind="publish_package_manifest",
                data={
                    "task_id": "task-1",
                    "selected_topic": {},
                    "text": {"platform_drafts": {}},
                    "audit": {},
                    "source": {},
                    "images": [],
                    "publish_targets": [],
                    "pre_publish_gate": {
                        "status": "blocked",
                        "can_publish": False,
                        "blocked_reasons": ["1 disputed claim must be resolved."],
                        "warning_reasons": [],
                        "confirmed_count": 0,
                        "pending_count": 0,
                        "disputed_count": 1,
                        "removed_count": 0,
                    },
                    "status": "ready_for_final_review",
                },
            )

            with self.assertRaises(HTTPException) as raised:
                _ensure_publish_gate_allows_approve(
                    request=ResumeGugaWorkflowRequest(action="approve"),
                    values={"publish_package_ref": artifact.ref},
                    interrupt_info=None,
                    current_user=None,
                    store=store,
                )

            self.assertEqual(raised.exception.status_code, 409)
            audit = _list_artifact_audit(artifact.ref, store=store)
            self.assertTrue(
                any(item.operation_type == "blocked_publish_attempt" for item in audit.audit)
            )


if __name__ == "__main__":
    unittest.main()
