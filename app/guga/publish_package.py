"""Build local publish packages for Guga AI Lab content tasks."""
from __future__ import annotations

import json
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.guga.artifacts import GugaArtifactStore
from app.guga.pre_publish_gate import evaluate_pre_publish_gate, summarize_pre_publish_gate
from app.guga.research_service import build_fact_review_summary, normalize_research_bundle


@dataclass
class PublishPackageResult:
    publish_package_ref: str
    package_dir: Path
    manifest: dict[str, Any]


class GugaPublishPackageService:
    """Exports text, audit refs, source refs, and generated assets for review."""

    def __init__(self, *, artifact_store: GugaArtifactStore | None = None):
        self.store = artifact_store or GugaArtifactStore()

    def build_package(
        self,
        *,
        task_id: str,
        selected_topic: dict[str, Any],
        article_ref: str,
        platform_draft_refs: dict[str, str],
        quality_report_ref: str,
        visual_plan_ref: str,
        generated_assets: list[dict[str, Any]],
        research_bundle_ref: str,
        provider_status: dict[str, Any] | None = None,
        token_usage: dict[str, Any] | None = None,
    ) -> PublishPackageResult:
        package_dir = self.store.task_dir(task_id) / "publish_package"
        for dirname in ["text", "images", "audit", "source", "revision"]:
            (package_dir / dirname).mkdir(parents=True, exist_ok=True)

        article_path = self._copy_ref(article_ref, package_dir / "text" / "article.md")
        platform_paths = {
            platform: str(self._copy_ref(ref, package_dir / "text" / f"{self._safe_platform(platform)}.md"))
            for platform, ref in platform_draft_refs.items()
        }
        quality_path = self._copy_ref(quality_report_ref, package_dir / "audit" / "quality_report.md")
        research_path = self._copy_ref(research_bundle_ref, package_dir / "source" / "research_bundle.md")
        visual_plan_path = self._copy_ref(visual_plan_ref, package_dir / "source" / "visual_plan.json")
        copied_images = self._copy_assets(generated_assets, package_dir / "images")

        research_bundle = self._research_bundle(research_bundle_ref)
        fact_review_summary = self._fact_review_summary(research_bundle)
        article_text = article_path.read_text(encoding="utf-8") if article_path.exists() else ""
        platform_texts = {
            platform: Path(path).read_text(encoding="utf-8")
            for platform, path in platform_paths.items()
            if Path(path).exists()
        }
        pre_publish_gate = evaluate_pre_publish_gate(
            research_bundle=research_bundle,
            article_text=article_text,
            platform_draft_texts=platform_texts,
        )
        manual_copy = self._manual_copy_payload(
            selected_topic=selected_topic,
            platform_texts=platform_texts,
            copied_images=copied_images,
        )

        manifest = {
            "task_id": task_id,
            "selected_topic": selected_topic,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "text": {
                "article": str(article_path),
                "platform_drafts": platform_paths,
            },
            "audit": {
                "quality_report": str(quality_path),
                "fact_review_summary": fact_review_summary,
            },
            "source": {
                "research_bundle": str(research_path),
                "visual_plan": str(visual_plan_path),
            },
            "images": copied_images,
            "publish_targets": list(platform_draft_refs.keys()),
            "pre_publish_gate": pre_publish_gate,
            "publish_mode": "manual_copy_ready",
            "safety_boundary": "not_published",
            "manual_copy_ready": True,
            "manual_copy": manual_copy,
            "providers": provider_status or {},
            "usage": token_usage or {},
            "status": "ready_for_final_review",
            "note": "This is a local manual-copy package for human review. It does not mean the content has been published to any platform.",
        }
        manifest_path = package_dir / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        readme_path = package_dir / "README.md"
        readme_path.write_text(self._readme(manifest), encoding="utf-8")
        review_notes_path = package_dir / "review_notes.md"
        if not review_notes_path.exists():
            review_notes_path.write_text("# Review Notes\n\n- \n", encoding="utf-8")

        manifest_ref = self.store.write_json(
            task_id=task_id,
            kind="publish_package_manifest",
            data={
                **manifest,
                "package_dir": str(package_dir),
                "manifest_path": str(manifest_path),
                "readme_path": str(readme_path),
                "review_notes_path": str(review_notes_path),
            },
            version=1,
            metadata={"status": "ready_for_final_review"},
        ).ref
        self._write_gate_audit(manifest_ref, pre_publish_gate)

        return PublishPackageResult(
            publish_package_ref=manifest_ref,
            package_dir=package_dir,
            manifest=manifest,
        )

    def _copy_ref(self, ref: str, destination: Path) -> Path:
        source = self.store.resolve_ref(ref)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        return destination

    def _copy_assets(self, assets: list[dict[str, Any]], image_dir: Path) -> list[dict[str, Any]]:
        copied = []
        for asset in assets:
            item = dict(asset)
            file_path = asset.get("file_path")
            if file_path and Path(file_path).exists():
                source = Path(file_path)
                destination = image_dir / source.name
                shutil.copyfile(source, destination)
                item["package_path"] = str(destination)
            copied.append(item)
        return copied

    def _safe_platform(self, platform: str) -> str:
        return platform.replace("/", "_").replace("\\", "_").replace(":", "_")

    def _manual_copy_payload(
        self,
        *,
        selected_topic: dict[str, Any],
        platform_texts: dict[str, str],
        copied_images: list[dict[str, Any]],
    ) -> dict[str, Any]:
        topic_title = str(selected_topic.get("title") or "").strip() or "Guga Content Package"
        xhs_image = self._cover_for_platform(copied_images, "xiaohongshu")
        payload: dict[str, Any] = {}
        if "xiaohongshu" in platform_texts:
            body = platform_texts.get("xiaohongshu", "")
            payload["xiaohongshu"] = {
                "title": self._title_from_markdown(body) or topic_title,
                "body": body,
                "tags": self._tags_for_platform("xiaohongshu", selected_topic),
                "cover_image": xhs_image,
            }
        if "wechat" in platform_texts:
            body = platform_texts.get("wechat", "")
            payload["wechat"] = {
                "title": self._title_from_markdown(body) or topic_title,
                "summary": self._summary_from_text(body),
                "body": body,
                "cover_image": self._cover_for_platform(copied_images, "wechat") or xhs_image,
            }
        if "douyin" in platform_texts:
            body = platform_texts.get("douyin", "")
            payload["douyin"] = {
                "title": self._title_from_markdown(body) or topic_title,
                "body": body,
                "cover_image": self._cover_for_platform(copied_images, "douyin") or xhs_image,
                "note": "抖音图文只生成图文文案和封面图，不生成短视频脚本，也不自动发布。",
            }
        if "x-twitter" in platform_texts:
            body = platform_texts.get("x-twitter", "")
            thread = self._thread_items(body)
            payload["x-twitter"] = {
                "hook": thread[0] if thread else self._summary_from_text(body),
                "thread": thread,
                "body": body,
            }
        return payload

    def _cover_for_platform(self, images: list[dict[str, Any]], platform: str) -> dict[str, Any]:
        generated = [
            item
            for item in images
            if str(item.get("platform") or "").lower() == platform
            and item.get("status") == "generated"
        ]
        if not generated and platform != "xiaohongshu":
            generated = [
                item
                for item in images
                if str(item.get("platform") or "").lower() == "xiaohongshu"
                and item.get("status") == "generated"
            ]
        if not generated:
            return {}
        image = generated[0]
        return {
            "platform": image.get("platform", platform),
            "static_url": image.get("static_url") or image.get("image_url") or "",
            "file_path": image.get("file_path", ""),
            "package_path": image.get("package_path", ""),
            "model": image.get("model", ""),
            "provider": image.get("provider", ""),
            "provider_mode": image.get("provider_mode", ""),
        }

    def _title_from_markdown(self, text: str) -> str:
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                return stripped.lstrip("#").strip()[:80]
        for line in text.splitlines():
            stripped = line.strip()
            if stripped:
                return stripped[:80]
        return ""

    def _summary_from_text(self, text: str, limit: int = 180) -> str:
        cleaned = " ".join(
            line.strip().lstrip("#").strip()
            for line in text.splitlines()
            if line.strip()
        )
        return cleaned[:limit]

    def _tags_for_platform(self, platform: str, selected_topic: dict[str, Any]) -> list[str]:
        tags = ["#AI工作流", "#自媒体运营", "#内容生产"]
        content_type = str(selected_topic.get("content_type") or "").strip()
        if content_type:
            tags.append(f"#{content_type}")
        return tags[:5]

    def _thread_items(self, text: str) -> list[str]:
        items: list[str] = []
        for line in text.splitlines():
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            stripped = stripped.lstrip("-*0123456789. ").strip()
            if stripped:
                items.append(stripped)
        if len(items) < 2:
            summary = self._summary_from_text(text, limit=280)
            if summary:
                items = [summary]
        return items[:12]

    def _research_bundle(self, research_bundle_ref: str) -> dict[str, Any]:
        try:
            bundle = self.store.read_json(research_bundle_ref)
        except Exception:
            return {}
        return bundle if isinstance(bundle, dict) else {}

    def _fact_review_summary(self, bundle: dict[str, Any]) -> dict[str, Any]:
        if not bundle:
            return {
                "available": False,
                "claims_total": 0,
                "confirmed_count": 0,
                "pending_count": 0,
                "disputed_count": 0,
                "removed_count": 0,
                "high_risk_sources_count": 0,
                "note": "Research bundle could not be parsed or is not available.",
            }
        summary = build_fact_review_summary(normalize_research_bundle(bundle))
        return {
            "available": True,
            "claims_total": summary.get("claims_total", 0),
            "confirmed_count": summary.get("confirmed_count", 0),
            "pending_count": summary.get("pending_count", 0),
            "disputed_count": summary.get("disputed_count", 0),
            "removed_count": summary.get("removed_count", 0),
            "high_risk_sources_count": summary.get("high_risk_sources_count", 0),
            "source_type_counts": summary.get("source_type_counts", {}),
            "publish_review_guidance": summary.get("publish_review_guidance", ""),
            "note": "This local package records human review state; it does not mean facts are absolutely true or externally published.",
        }

    def _readme(self, manifest: dict[str, Any]) -> str:
        topic = manifest.get("selected_topic", {}).get("title", "")
        targets = ", ".join(manifest.get("publish_targets", []))
        fact_review = manifest.get("audit", {}).get("fact_review_summary", {})
        gate = manifest.get("pre_publish_gate", {})
        return "\n".join(
            [
                "# Guga Publish Package",
                "",
                f"- Topic: {topic}",
                f"- Publish Targets: {targets}",
                f"- Status: {manifest.get('status')}",
                f"- Publish Mode: {manifest.get('publish_mode')}",
                f"- Safety Boundary: {manifest.get('safety_boundary')}",
                "",
                "## Review",
                "",
                "Check text, quality report, visual plan, and generated assets before publishing.",
                f"Fact review: {fact_review.get('confirmed_count', 0)} confirmed, {fact_review.get('pending_count', 0)} pending, {fact_review.get('disputed_count', 0)} disputed, {fact_review.get('removed_count', 0)} removed.",
                f"Pre-publish fact gate: {gate.get('status', 'review')} - {summarize_pre_publish_gate(gate)}",
                "This package does not perform automatic platform publishing.",
                "This is a manual-copy-ready local package. The system has not published it to any platform.",
                "",
            ]
        )

    def _write_gate_audit(self, manifest_ref: str, gate: dict[str, Any]) -> None:
        try:
            path = self.store.resolve_ref(manifest_ref).resolve()
            root = self.store.root.resolve()
            path.relative_to(root)
        except Exception:
            return
        audit_dir = (path.parent / ".audit").resolve()
        try:
            audit_dir.relative_to(root)
        except ValueError:
            return
        audit_dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "actor_id": "system",
            "actor_name": "system",
            "operation_type": "pre_publish_gate_evaluated",
            "target_ref": manifest_ref,
            "target_filename": path.name,
            "target_relative_path": "/".join(path.relative_to(root).parts),
            "reason": summarize_pre_publish_gate(gate),
            "version_label": "",
            "old_version": "",
            "new_version": "",
            "rollback_target_version": "",
            "backup_path": "",
            "related_refs": [],
            "metadata": {
                "status": gate.get("status", "review"),
                "can_publish": gate.get("can_publish", False),
                "blocked_reasons": gate.get("blocked_reasons", []),
                "warning_reasons": gate.get("warning_reasons", []),
                "confirmed_count": gate.get("confirmed_count", 0),
                "pending_count": gate.get("pending_count", 0),
                "disputed_count": gate.get("disputed_count", 0),
                "removed_count": gate.get("removed_count", 0),
            },
        }
        with (audit_dir / "guga_audit_log.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
