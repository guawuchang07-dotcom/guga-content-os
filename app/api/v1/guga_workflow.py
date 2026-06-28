"""Guga Content OS workflow API.

This router is additive and intentionally separate from the existing
``/api/v1/workflow`` endpoints. The first MVP exposes the safe part of the new
Guga graph: scored topic cards, human topic selection, and a research bundle ref.
"""
from __future__ import annotations

import json
import difflib
import hashlib
import mimetypes
import re
import shutil
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from langgraph.types import Command
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.core.config import settings
from app.core.db import async_session_factory
from app.core.security import decode_access_token
from app.guga.artifacts import GugaArtifactStore
from app.guga.account_loader import load_guga_account_rules
from app.guga.agent_config import DEFAULT_AGENT_ID, agent_config_snapshot, get_agent_config
from app.guga.agent_feedback_service import GugaAgentFeedbackService
from app.guga.agent_optimization import agent_optimization_for
from app.guga.demo_seed import DEMO_TASK_PREFIX, GugaDemoSeedService
from app.guga.pre_publish_gate import summarize_pre_publish_gate
from app.guga.provider_smoke_test import (
    GugaProviderSmokeTestService,
    ProviderSmokeTestConfirmationError,
)
from app.guga.publish_package import GugaPublishPackageService
from app.guga.research_service import (
    build_fact_review_summary,
    build_research_bundle,
    normalize_research_bundle,
    update_claim_review,
)
from app.guga.knowledge_retrieval import knowledge_retrieval as _knowledge_retrieval_singleton
from app.guga.knowledge_retrieval import knowledge_retrieval_for as _knowledge_retrieval_for
from app.guga.topic_service import GugaTopicService
from app.guga.quality_service import GugaQualityService
from app.guga.visual_service import DEFAULT_VISUAL_PLATFORMS, GugaVisualService
from app.guga.writer_service import DEFAULT_PLATFORMS, GugaWriterService
from app.graph.guga_workflow import get_compiled_guga_graph, initial_guga_state
from app.models.user import User
from app.providers.guga_image import GugaImageProviderError

router = APIRouter(prefix="/guga-workflow", tags=["Guga Workflow"])
guga_security = HTTPBearer(auto_error=False)
_GUGA_THREAD_INDEX: dict[str, set[str]] = {}
_GUGA_DEMO_LATEST_THREAD: dict[str, str] = {}
TEXT_ARTIFACT_EXTENSIONS = {".md": "markdown", ".txt": "text"}
IMAGE_ARTIFACT_EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
WRITABLE_ARTIFACT_EXTENSIONS = {".md", ".txt", ".json"}
MAX_ARTIFACT_WRITE_BYTES = 200 * 1024
AUDIT_DIR_NAME = ".audit"
AUDIT_LOG_FILENAME = "guga_audit_log.jsonl"
VERSION_LABELS_FILENAME = "version_labels.json"
TASK_LIBRARY_DIR_NAME = ".task_library"
TASK_LIBRARY_INDEX_FILENAME = "workflows.json"


class StartGugaWorkflowRequest(BaseModel):
    topic_direction: str = Field(..., min_length=1, max_length=300, description="咕嘎内容方向")
    use_knowledge: Optional[bool] = Field(default=None, description="是否使用私有知识库资料；None=旧逻辑自动检索")
    selected_knowledge_hits: Optional[list[dict[str, Any]]] = Field(
        default=None, description="用户勾选的知识库资料；传入（含空列表）则只使用这些，跳过自动检索"
    )


class StartGugaWorkflowResponse(BaseModel):
    thread_id: str
    task_id: str
    status: str
    topic_candidates: list[dict[str, Any]] = Field(default_factory=list)
    message: str
    interrupt_info: dict[str, Any] | None = None


class StartRealGugaArticleRequest(BaseModel):
    topic_direction: str = Field(..., min_length=1, max_length=3000)
    confirm_cost: bool = False
    use_knowledge: Optional[bool] = Field(default=None, description="是否使用私有知识库资料")
    selected_knowledge_hits: Optional[list[dict[str, Any]]] = Field(
        default=None, description="用户勾选的知识库资料"
    )
    workspace_id: Optional[str] = Field(default=None, description="工作空间 ID，不传则使用默认知识库")


class StartRealGugaArticleResponse(BaseModel):
    thread_id: str
    task_id: str
    status: str = "real_article_ready"
    selected_topic: dict[str, Any] = Field(default_factory=dict)
    topic_candidates: list[dict[str, Any]] = Field(default_factory=list)
    research_bundle_ref: str = ""
    article_ref: str
    article_preview: str
    writer_metadata: dict[str, Any] = Field(default_factory=dict)
    platform_draft_refs: dict[str, str] = Field(default_factory=dict)
    provider_status: dict[str, Any] = Field(default_factory=dict)
    token_usage: dict[str, int] = Field(default_factory=dict)
    message: str = "真实长文已生成"


class StartRealGugaContentPackageRequest(BaseModel):
    topic_direction: str = Field(..., min_length=1, max_length=3000)
    confirm_cost: bool = False
    targets: list[Literal["xiaohongshu", "wechat", "douyin", "x-twitter"]] = Field(
        default_factory=lambda: ["xiaohongshu", "wechat", "douyin", "x-twitter"]
    )
    generate_cover: bool = True
    use_knowledge: Optional[bool] = Field(default=None, description="是否使用私有知识库资料")
    selected_knowledge_hits: Optional[list[dict[str, Any]]] = Field(
        default=None, description="用户勾选的知识库资料"
    )


class StartRealGugaContentPackageResponse(BaseModel):
    thread_id: str
    task_id: str
    status: str = "real_content_package_ready"
    selected_topic: dict[str, Any] = Field(default_factory=dict)
    topic_candidates: list[dict[str, Any]] = Field(default_factory=list)
    research_bundle_ref: str = ""
    article_ref: str
    article_preview: str = ""
    platform_draft_refs: dict[str, str] = Field(default_factory=dict)
    visual_plan_ref: str = ""
    generated_assets: list[dict[str, Any]] = Field(default_factory=list)
    cover_asset: dict[str, Any] = Field(default_factory=dict)
    quality_report_ref: str = ""
    quality_summary: dict[str, Any] = Field(default_factory=dict)
    publish_package_ref: str = ""
    publish_targets: list[str] = Field(default_factory=list)
    writer_metadata: dict[str, Any] = Field(default_factory=dict)
    platform_writer_metadata: dict[str, dict[str, Any]] = Field(default_factory=dict)
    image_metadata: dict[str, Any] = Field(default_factory=dict)
    provider_status: dict[str, Any] = Field(default_factory=dict)
    token_usage: dict[str, int] = Field(default_factory=dict)
    publish_package_summary: dict[str, Any] = Field(default_factory=dict)
    message: str = "Real content package is ready for manual copy publishing."


class GugaAgentBriefRequest(BaseModel):
    topic_direction: str = Field(..., min_length=1, max_length=5000)
    confirm_cost: bool = False
    use_knowledge: Optional[bool] = Field(default=None, description="是否使用私有知识库资料")
    selected_knowledge_hits: Optional[list[dict[str, Any]]] = Field(
        default=None, description="用户勾选的知识库资料"
    )


class GugaAgentBriefResponse(BaseModel):
    status: str = "brief_ready"
    task_id: str
    selected_topic: dict[str, Any] = Field(default_factory=dict)
    topic_candidates: list[dict[str, Any]] = Field(default_factory=list)
    agent_brief_ref: str = ""
    brief: dict[str, Any] = Field(default_factory=dict)
    provider_metadata: dict[str, Any] = Field(default_factory=dict)
    message: str = "Agent 理解总结已生成"


class ReviseGugaArtifactRequest(BaseModel):
    ref: str = Field(..., min_length=1)
    feedback: str = Field(..., min_length=1, max_length=2000)
    platform: Literal["article", "xiaohongshu", "wechat", "douyin", "x-twitter", "platform"] = "article"
    confirm_cost: bool = False
    version_label: str = Field(default="用户反馈修订版", max_length=40)
    expected_version: str | None = Field(default=None)


class ReviseGugaArtifactResponse(BaseModel):
    status: str = "revised"
    updated_ref: str
    preview_text: str = ""
    version_label: str = ""
    writer_metadata: dict[str, Any] = Field(default_factory=dict)
    update: dict[str, Any] = Field(default_factory=dict)
    audit_id: str = ""


class ReviseGugaCoverRequest(BaseModel):
    visual_plan_ref: str = Field(..., min_length=1)
    platform: Literal["xiaohongshu", "wechat", "douyin", "x-twitter"]
    feedback: str = Field(..., min_length=1, max_length=2000)
    regenerate_image: bool = False
    confirm_cost: bool = False
    version_label: str = Field(default="封面反馈修订版", max_length=40)


class ReviseGugaCoverResponse(BaseModel):
    status: str = "cover_revised"
    updated_ref: str
    platform: str
    prompt_preview: str = ""
    regenerated_image: bool = False
    generated_asset: dict[str, Any] = Field(default_factory=dict)
    provider_metadata: dict[str, Any] = Field(default_factory=dict)
    update: dict[str, Any] = Field(default_factory=dict)
    audit_id: str = ""


class GugaWorkflowStateResponse(BaseModel):
    thread_id: str
    task_id: str = ""
    status: str
    values: dict[str, Any] = Field(default_factory=dict)
    next_nodes: list[str] = Field(default_factory=list)
    is_completed: bool = False
    interrupt_info: dict[str, Any] | None = None


class SeedGugaDemoRequest(BaseModel):
    force_new: bool = True


class GugaWorkflowListItem(BaseModel):
    thread_id: str
    task_id: str = ""
    status: str
    next_nodes: list[str] = Field(default_factory=list)
    is_completed: bool = False
    interrupt_info: dict[str, Any] | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    title: str = ""
    summary: str = ""
    created_at: str = ""
    updated_at: str = ""
    content_counts: dict[str, int] = Field(default_factory=dict)
    has_publish_package: bool = False
    is_archived: bool = False
    is_deleted: bool = False
    project_status: str = "active"
    source_thread_id: str = ""
    research_bundle_ref: str = ""
    article_ref: str = ""
    platform_draft_refs: dict[str, str] = Field(default_factory=dict)
    visual_plan_ref: str = ""
    generated_assets_ref: str = ""
    publish_package_ref: str = ""
    knowledge_hits: list[dict[str, Any]] = Field(default_factory=list)


class GugaWorkflowListResponse(BaseModel):
    workflows: list[GugaWorkflowListItem] = Field(default_factory=list)
    total: int = 0


class GugaTaskLibraryStatusResponse(BaseModel):
    status: Literal["ok", "empty", "missing", "error"]
    message: str
    index_path: str
    index_exists: bool
    index_size_bytes: int = 0
    total_threads: int = 0
    active_threads: int = 0
    archived_threads: int = 0
    deleted_threads: int = 0
    current_user_threads: int = 0
    latest_demo_thread_id: str = ""
    updated_at: str = ""
    checked_at: str


class GugaTaskLibraryBackupResponse(BaseModel):
    status: Literal["created"]
    message: str
    backup_path: str
    backup_size_bytes: int
    source_path: str
    created_at: str


class GugaWorkflowExportResponse(BaseModel):
    status: Literal["created"]
    message: str
    thread_id: str
    task_id: str = ""
    export_path: str
    export_size_bytes: int
    included_files: list[dict[str, Any]] = Field(default_factory=list)
    skipped_files: list[dict[str, Any]] = Field(default_factory=list)
    created_at: str


class UpdateGugaWorkflowMetadataRequest(BaseModel):
    title: str | None = Field(default=None, max_length=160)
    archived: bool | None = None


class DuplicateGugaWorkflowRequest(BaseModel):
    title: str | None = Field(default=None, max_length=160)


class ResumeGugaWorkflowRequest(BaseModel):
    action: Literal["select_topic", "approve", "request_changes", "reject"] = Field(
        ...,
        description="选择选题或处理内容审稿",
    )
    data: dict[str, Any] = Field(default_factory=dict)


class ResumeGugaWorkflowResponse(BaseModel):
    thread_id: str
    task_id: str = ""
    status: str
    message: str
    next_nodes: list[str] = Field(default_factory=list)
    is_completed: bool = False
    selected_topic: dict[str, Any] = Field(default_factory=dict)
    research_bundle_ref: str = ""
    article_ref: str = ""
    platform_draft_refs: dict[str, str] = Field(default_factory=dict)
    quality_report_ref: str = ""
    quality_summary: dict[str, Any] = Field(default_factory=dict)
    visual_plan_ref: str = ""
    generated_assets: list[dict[str, Any]] = Field(default_factory=list)
    publish_package_ref: str = ""
    publish_targets: list[str] = Field(default_factory=list)
    pre_publish_gate: dict[str, Any] = Field(default_factory=dict)
    review_decision: dict[str, Any] = Field(default_factory=dict)
    interrupt_info: dict[str, Any] | None = None


class GugaArtifactResponse(BaseModel):
    ref: str
    kind: Literal["json", "markdown", "text", "image", "binary"]
    filename: str
    extension: str
    mime_type: str
    size_bytes: int
    raw_text: str | None = None
    parsed_json: Any | None = None
    static_url: str | None = None
    version: str = ""
    sha256: str = ""
    metadata: dict[str, Any] = Field(default_factory=dict)


class UpdateGugaArtifactRequest(BaseModel):
    ref: str = Field(..., min_length=1)
    raw_text: str = Field(...)
    expected_version: str | None = Field(default=None)
    reason: str = Field(default="", max_length=500)
    version_label: str = Field(default="", max_length=40)


class UpdateGugaArtifactResponse(BaseModel):
    updated_ref: str
    mtime: str
    size_bytes: int
    version: str
    sha256: str
    backup_path: str
    audit_entry: dict[str, Any] = Field(default_factory=dict)


class RebuildGugaPackageResponse(BaseModel):
    thread_id: str
    task_id: str
    publish_package_ref: str
    publish_targets: list[str] = Field(default_factory=list)
    status: str
    message: str


class GugaArtifactHistoryItem(BaseModel):
    version: str
    filename: str
    created_at: str
    size_bytes: int
    sha256: str
    preview_text: str = ""
    version_label: str = ""
    label_note: str = ""


class GugaArtifactHistoryResponse(BaseModel):
    ref: str
    history: list[GugaArtifactHistoryItem] = Field(default_factory=list)
    total: int = 0


class GugaArtifactDiffResponse(BaseModel):
    ref: str
    version: str
    unified_diff: str
    before_text: str
    after_text: str
    changed_lines_count: int


class RollbackGugaArtifactRequest(BaseModel):
    ref: str = Field(..., min_length=1)
    version: str = Field(..., min_length=1)
    reason: str = Field(default="", max_length=500)
    version_label: str = Field(default="回滚版本", max_length=40)


class LabelGugaArtifactVersionRequest(BaseModel):
    ref: str = Field(..., min_length=1)
    version: str = Field(..., min_length=1)
    label: str = Field(..., min_length=1, max_length=40)
    note: str = Field(default="", max_length=500)


class LabelGugaArtifactVersionResponse(BaseModel):
    ref: str
    version: str
    label: str
    note: str = ""
    audit_entry: dict[str, Any] = Field(default_factory=dict)


class GugaArtifactAuditEntry(BaseModel):
    id: str
    created_at: str
    actor_id: str = ""
    actor_name: str = ""
    operation_type: str
    target_ref: str = ""
    target_filename: str = ""
    target_relative_path: str = ""
    reason: str = ""
    version_label: str = ""
    old_version: str = ""
    new_version: str = ""
    rollback_target_version: str = ""
    backup_path: str = ""
    related_refs: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class GugaArtifactAuditResponse(BaseModel):
    ref: str
    audit: list[GugaArtifactAuditEntry] = Field(default_factory=list)
    total: int = 0


class GugaArtifactPairDiffResponse(BaseModel):
    ref: str
    before_version: str
    after_version: str
    before_label: str = ""
    after_label: str = ""
    unified_diff: str
    before_text: str
    after_text: str
    changed_lines_count: int


class RebuildGugaPackageRequest(BaseModel):
    reason: str = Field(default="", max_length=500)
    version_label: str = Field(default="发布前版本", max_length=40)


class GugaClaimReviewItem(BaseModel):
    claim_id: str
    claim: str = ""
    source_ref: str = ""
    source_label: str = ""
    evidence_status: str = ""
    source_type: str = ""
    credibility_level: str = ""
    credibility_hint: str = ""
    review_status: str = "pending"
    reviewer: str = ""
    reviewed_at: str = ""
    review_note: str = ""
    removed_reason: str = ""
    why_needs_verification: str = ""
    risk_tags: list[str] = Field(default_factory=list)


class GugaResearchClaimsResponse(BaseModel):
    ref: str
    version: str = ""
    claims: list[GugaClaimReviewItem] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)
    summary: dict[str, Any] = Field(default_factory=dict)


class UpdateGugaClaimReviewRequest(BaseModel):
    ref: str = Field(..., min_length=1)
    claim_id: str = Field(..., min_length=1)
    review_status: Literal["pending", "confirmed", "disputed", "removed"]
    review_note: str = Field(default="", max_length=600)
    removed_reason: str = Field(default="", max_length=600)
    expected_version: str | None = Field(default=None)
    thread_id: str = Field(default="", max_length=120)


class UpdateGugaClaimReviewResponse(BaseModel):
    ref: str
    claim: dict[str, Any]
    old_status: str = ""
    new_status: str = ""
    summary: dict[str, Any] = Field(default_factory=dict)
    update: UpdateGugaArtifactResponse


class GugaProviderStatusResponse(BaseModel):
    writer: dict[str, Any] = Field(default_factory=dict)
    image: dict[str, Any] = Field(default_factory=dict)
    workflow_real_provider_enabled: bool = False
    workflow_mode: Literal["real_provider_allowed", "manual_smoke_test_only"] = "manual_smoke_test_only"
    workflow_mode_label: str = "普通工作流不会自动调用真实模型"
    requires_restart_hint: str = "如果刚修改 .env，需要重启后端后才会生效"
    search_capability: dict[str, Any] = Field(default_factory=dict)
    summary: dict[str, Any] = Field(default_factory=dict)


class GugaProviderSmokeTestRequest(BaseModel):
    provider: Literal["writer", "image"]
    confirm_cost: bool = False


class GugaProviderSmokeTestResponse(BaseModel):
    id: str = ""
    provider: str
    status: Literal["success", "skipped", "failed"]
    ok: bool = False
    mode: str = ""
    configured: bool = False
    model: str = ""
    started_at: str = ""
    finished_at: str = ""
    latency_ms: int = 0
    elapsed_ms: int = 0
    missing: list[str] = Field(default_factory=list)
    base_url_configured: bool = False
    external_called: bool = False
    response_id: str | None = None
    usage: dict[str, Any] = Field(default_factory=dict)
    reason: str = ""
    error_message: str = ""
    error_type: str = ""
    http_status: int | None = None
    response_text_preview: str = ""
    disconnected: bool = False
    diagnostic_hint: str = ""
    provider_elapsed_ms: int | None = None
    sample_output: str = ""
    output_preview: str = ""
    image_path: str = ""
    static_url: str = ""
    image_url: str = ""
    artifact_ref: str = ""
    actor: dict[str, Any] = Field(default_factory=dict)


class GugaProviderSmokeTestListResponse(BaseModel):
    results: list[GugaProviderSmokeTestResponse] = Field(default_factory=list)
    total: int = 0


def _publish_gate_from_manifest_ref(
    publish_package_ref: str,
    store: GugaArtifactStore | None = None,
) -> tuple[dict[str, Any], Path | None, Path | None]:
    if not publish_package_ref:
        return {}, None, None
    artifact_store = store or GugaArtifactStore()
    path, root = _resolve_artifact_path(publish_package_ref, artifact_store)
    if path.suffix.lower() != ".json" or "publish_package_manifest" not in path.name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Publish package ref must point to a manifest JSON artifact")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Publish package artifact not found: {publish_package_ref}")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Publish package manifest is invalid JSON") from exc
    gate = manifest.get("pre_publish_gate", {}) if isinstance(manifest, dict) else {}
    return gate if isinstance(gate, dict) else {}, path, root


def _record_blocked_publish_attempt(
    *,
    publish_package_ref: str,
    current_user: Any | None,
    gate: dict[str, Any],
    reason: str = "",
    store: GugaArtifactStore | None = None,
) -> None:
    try:
        _gate, path, root = _publish_gate_from_manifest_ref(publish_package_ref, store=store)
        if path is None or root is None:
            return
        _append_audit_entry(
            path=path,
            root=root,
            operation_type="blocked_publish_attempt",
            actor=_actor_payload(current_user),
            reason=reason or summarize_pre_publish_gate(gate),
            metadata={
                "status": gate.get("status", "review"),
                "can_publish": gate.get("can_publish", False),
                "blocked_reasons": gate.get("blocked_reasons", []),
                "warning_reasons": gate.get("warning_reasons", []),
                "confirmed_count": gate.get("confirmed_count", 0),
                "pending_count": gate.get("pending_count", 0),
                "disputed_count": gate.get("disputed_count", 0),
                "removed_count": gate.get("removed_count", 0),
            },
        )
    except HTTPException:
        raise
    except Exception:
        return


def _ensure_publish_gate_allows_approve(
    *,
    request: ResumeGugaWorkflowRequest,
    values: dict[str, Any],
    interrupt_info: dict[str, Any] | None,
    current_user: Any | None,
    store: GugaArtifactStore | None = None,
) -> None:
    if request.action != "approve":
        return
    is_publish_review_interrupt = (
        bool(interrupt_info)
        and interrupt_info.get("action_required") == "review_guga_publish_package"
    )
    publish_package_ref = str(values.get("publish_package_ref") or "")
    if not is_publish_review_interrupt and not publish_package_ref:
        return
    gate, _path, _root = _publish_gate_from_manifest_ref(publish_package_ref, store=store)
    if not gate:
        gate = values.get("pre_publish_gate", {}) if isinstance(values.get("pre_publish_gate"), dict) else {}
    if gate.get("status") != "blocked":
        return
    reason = summarize_pre_publish_gate(gate)
    _record_blocked_publish_attempt(
        publish_package_ref=publish_package_ref,
        current_user=current_user,
        gate=gate,
        reason=reason,
        store=store,
    )
    blocked_reasons = gate.get("blocked_reasons", [])
    detail = reason
    if blocked_reasons:
        detail = f"{reason} " + " ".join(str(item) for item in blocked_reasons)
    raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


def _extract_interrupt_info(state_snapshot) -> dict[str, Any] | None:
    if not state_snapshot or not hasattr(state_snapshot, "tasks"):
        return None
    for task in state_snapshot.tasks:
        interrupts = getattr(task, "interrupts", None)
        if not interrupts:
            continue
        for interrupt_obj in interrupts:
            value = getattr(interrupt_obj, "value", None)
        if value is not None:
            return value
    return None


async def get_guga_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(guga_security),
) -> Any:
    if credentials is None:
        if settings.debug and settings.guga_debug_auth_enabled:
            return SimpleNamespace(id="local-dev", username="local-dev")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_access_token(credentials.credentials)
    user_id = payload.get("sub") if payload else None
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if settings.debug:
        return SimpleNamespace(id=user_id, username="token-user")

    async with async_session_factory() as db:
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def _safe_static_url(path: Path) -> str | None:
    static_root = Path("static").resolve()
    try:
        relative = path.resolve().relative_to(static_root)
    except ValueError:
        return None
    return "/static/" + "/".join(relative.parts)


def _read_artifact_metadata(path: Path, root: Path) -> dict[str, Any]:
    metadata: dict[str, Any] = {
        "relative_path": "/".join(path.relative_to(root).parts),
    }
    meta_path = path.with_name(f"{path.name}.meta.json")
    if not meta_path.exists() or not meta_path.is_file():
        return metadata
    try:
        meta_path.resolve().relative_to(root)
    except ValueError:
        return metadata
    try:
        metadata["artifact_meta"] = json.loads(meta_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        metadata["artifact_meta_error"] = "Invalid artifact metadata JSON"
    return metadata


def _build_artifact_response(ref: str, store: GugaArtifactStore | None = None) -> GugaArtifactResponse:
    artifact_store = store or GugaArtifactStore()
    resolved_path, root = _resolve_artifact_path(ref, artifact_store)

    if not resolved_path.exists() or not resolved_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {ref}")

    extension = resolved_path.suffix.lower()
    mime_type = mimetypes.guess_type(str(resolved_path))[0] or "application/octet-stream"
    metadata = _read_artifact_metadata(resolved_path, root)
    size_bytes = resolved_path.stat().st_size
    version = ""
    if extension in WRITABLE_ARTIFACT_EXTENSIONS:
        version = _artifact_version(resolved_path)
    base = {
        "ref": ref,
        "filename": resolved_path.name,
        "extension": extension,
        "mime_type": mime_type,
        "size_bytes": size_bytes,
        "version": version,
        "sha256": version,
        "metadata": metadata,
    }

    if extension == ".json":
        raw_text = resolved_path.read_text(encoding="utf-8")
        try:
            parsed_json = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Artifact is not valid JSON: {ref}",
            ) from exc
        return GugaArtifactResponse(
            **base,
            kind="json",
            raw_text=raw_text,
            parsed_json=parsed_json,
        )

    if extension in TEXT_ARTIFACT_EXTENSIONS:
        return GugaArtifactResponse(
            **base,
            kind=TEXT_ARTIFACT_EXTENSIONS[extension],
            raw_text=resolved_path.read_text(encoding="utf-8"),
        )

    if extension in IMAGE_ARTIFACT_EXTENSIONS:
        return GugaArtifactResponse(
            **base,
            kind="image",
            static_url=_safe_static_url(resolved_path),
        )

    return GugaArtifactResponse(**base, kind="binary")


def _resolve_artifact_path(ref: str, artifact_store: GugaArtifactStore) -> tuple[Path, Path]:
    try:
        path = artifact_store.resolve_ref(ref)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    root = artifact_store.root.resolve()
    resolved_path = path.resolve()
    try:
        resolved_path.relative_to(root)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Artifact ref is outside the configured artifact root",
        ) from exc
    return resolved_path, root


def _artifact_version(path: Path) -> str:
    return _sha256_text(path.read_text(encoding="utf-8"))


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _actor_payload(current_user: Any | None) -> dict[str, str]:
    if current_user is None:
        return {"actor_id": "system", "actor_name": "system"}
    actor_id = str(getattr(current_user, "id", "") or "local-dev")
    actor_name = str(getattr(current_user, "username", "") or actor_id)
    return {"actor_id": actor_id, "actor_name": actor_name}


def _artifact_ref_from_path(path: Path, root: Path) -> str:
    return "artifact://" + "/".join(path.relative_to(root).parts)


def _audit_dir_for(path: Path, root: Path) -> Path:
    audit_dir = (path.parent / AUDIT_DIR_NAME).resolve()
    try:
        audit_dir.relative_to(root)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Artifact audit directory is outside the configured artifact root",
        ) from exc
    return audit_dir


def _audit_log_path_for(path: Path, root: Path) -> Path:
    audit_dir = _audit_dir_for(path, root)
    audit_dir.mkdir(parents=True, exist_ok=True)
    return audit_dir / AUDIT_LOG_FILENAME


def _version_labels_path_for(path: Path, root: Path) -> Path:
    audit_dir = _audit_dir_for(path, root)
    audit_dir.mkdir(parents=True, exist_ok=True)
    return audit_dir / VERSION_LABELS_FILENAME


def _load_version_labels(path: Path, root: Path) -> dict[str, dict[str, str]]:
    labels_path = _version_labels_path_for(path, root)
    if not labels_path.exists():
        return {}
    try:
        labels_path.resolve().relative_to(root)
    except ValueError:
        return {}
    try:
        raw = json.loads(labels_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}
    artifact_labels = raw.get(path.name, {}) if isinstance(raw, dict) else {}
    if not isinstance(artifact_labels, dict):
        return {}
    return {
        str(version): value
        for version, value in artifact_labels.items()
        if isinstance(value, dict)
    }


def _save_version_label(
    path: Path,
    root: Path,
    version: str,
    label: str,
    *,
    note: str = "",
    actor: dict[str, str] | None = None,
) -> None:
    if not label:
        return
    if any(token in version for token in ["/", "\\", ".."]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid version label target")
    labels_path = _version_labels_path_for(path, root)
    try:
        labels = json.loads(labels_path.read_text(encoding="utf-8")) if labels_path.exists() else {}
    except json.JSONDecodeError:
        labels = {}
    if not isinstance(labels, dict):
        labels = {}
    artifact_labels = labels.setdefault(path.name, {})
    if not isinstance(artifact_labels, dict):
        artifact_labels = {}
        labels[path.name] = artifact_labels
    artifact_labels[version] = {
        "label": label,
        "note": note,
        "updated_at": _iso_now(),
        "actor_id": (actor or {}).get("actor_id", ""),
        "actor_name": (actor or {}).get("actor_name", ""),
    }
    labels_path.write_text(json.dumps(labels, ensure_ascii=False, indent=2), encoding="utf-8")


def _append_audit_entry(
    *,
    path: Path,
    root: Path,
    operation_type: str,
    actor: dict[str, str] | None = None,
    reason: str = "",
    version_label: str = "",
    old_version: str = "",
    new_version: str = "",
    rollback_target_version: str = "",
    backup_path: str = "",
    related_refs: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    entry = {
        "id": str(uuid.uuid4()),
        "created_at": _iso_now(),
        **_actor_payload(None),
        **(actor or {}),
        "operation_type": operation_type,
        "target_ref": _artifact_ref_from_path(path, root),
        "target_filename": path.name,
        "target_relative_path": "/".join(path.relative_to(root).parts),
        "reason": reason,
        "version_label": version_label,
        "old_version": old_version,
        "new_version": new_version,
        "rollback_target_version": rollback_target_version,
        "backup_path": backup_path,
        "related_refs": related_refs or [],
        "metadata": metadata or {},
    }
    log_path = _audit_log_path_for(path, root)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return entry


def _read_audit_entries_for_path(path: Path, root: Path, limit: int = 100) -> list[GugaArtifactAuditEntry]:
    log_path = _audit_log_path_for(path, root)
    if not log_path.exists():
        return []
    entries: list[GugaArtifactAuditEntry] = []
    target_ref = _artifact_ref_from_path(path, root)
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            raw = json.loads(line)
        except json.JSONDecodeError:
            continue
        if raw.get("target_ref") == target_ref or target_ref in raw.get("related_refs", []):
            entries.append(GugaArtifactAuditEntry(**raw))
    return sorted(entries, key=lambda item: item.created_at, reverse=True)[:limit]


def _list_artifact_audit(
    ref: str,
    store: GugaArtifactStore | None = None,
    limit: int = 100,
) -> GugaArtifactAuditResponse:
    artifact_store = store or GugaArtifactStore()
    path, root = _resolve_artifact_path(ref, artifact_store)
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {ref}")
    entries = _read_audit_entries_for_path(path, root, limit=limit)
    return GugaArtifactAuditResponse(ref=ref, audit=entries, total=len(entries))


def _load_research_bundle_artifact(
    ref: str,
    store: GugaArtifactStore | None = None,
) -> tuple[dict[str, Any], Path, Path, str]:
    artifact_store = store or GugaArtifactStore()
    path, root = _resolve_artifact_path(ref, artifact_store)
    if path.suffix.lower() != ".json":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Research claim review requires a JSON research bundle artifact")
    if "research_bundle" not in path.name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Claim review is only available for research bundle artifacts")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {ref}")
    raw_text = path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Research bundle is invalid JSON") from exc
    if not isinstance(data, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Research bundle must be a JSON object")
    return normalize_research_bundle(data), path, root, _sha256_text(raw_text)


def _list_research_claims(
    ref: str,
    store: GugaArtifactStore | None = None,
) -> GugaResearchClaimsResponse:
    bundle, _path, _root, version = _load_research_bundle_artifact(ref, store=store)
    claims = [
        GugaClaimReviewItem(**claim)
        for claim in bundle.get("preliminary_claims", [])
        if isinstance(claim, dict)
    ]
    return GugaResearchClaimsResponse(
        ref=ref,
        version=version,
        claims=claims,
        sources=bundle.get("source_catalog", []),
        summary=build_fact_review_summary(bundle),
    )


def _update_research_claim_review(
    request: UpdateGugaClaimReviewRequest,
    store: GugaArtifactStore | None = None,
    current_user: Any | None = None,
) -> UpdateGugaClaimReviewResponse:
    artifact_store = store or GugaArtifactStore()
    bundle, _path, _root, current_version = _load_research_bundle_artifact(request.ref, store=artifact_store)
    if request.expected_version and request.expected_version != current_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Research bundle changed since it was loaded; refresh before saving claim review",
        )

    actor = _actor_payload(current_user)
    try:
        updated_bundle, old_claim, updated_claim = update_claim_review(
            bundle,
            claim_id=request.claim_id,
            review_status=request.review_status,
            reviewer=actor["actor_name"],
            reviewed_at=_iso_now(),
            review_note=request.review_note,
            removed_reason=request.removed_reason,
        )
    except KeyError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    raw_text = json.dumps(updated_bundle, ensure_ascii=False, indent=2)
    reason = request.review_note or request.removed_reason or f"Claim review update: {request.claim_id}"
    update_response = _update_artifact_content(
        UpdateGugaArtifactRequest(
            ref=request.ref,
            raw_text=raw_text,
            expected_version=current_version,
            reason=reason,
            version_label="事实确认状态更新",
        ),
        store=artifact_store,
        current_user=current_user,
        operation_type="claim_review_update",
        audit_metadata={
            "claim_id": request.claim_id,
            "claim": updated_claim.get("claim", ""),
            "old_status": old_claim.get("review_status", "pending"),
            "new_status": updated_claim.get("review_status", "pending"),
            "review_note": request.review_note,
            "removed_reason": request.removed_reason,
        },
    )
    return UpdateGugaClaimReviewResponse(
        ref=request.ref,
        claim=updated_claim,
        old_status=old_claim.get("review_status", "pending"),
        new_status=updated_claim.get("review_status", "pending"),
        summary=build_fact_review_summary(updated_bundle),
        update=update_response,
    )


def _label_artifact_version(
    request: LabelGugaArtifactVersionRequest,
    store: GugaArtifactStore | None = None,
    current_user: Any | None = None,
) -> LabelGugaArtifactVersionResponse:
    artifact_store = store or GugaArtifactStore()
    path, root = _resolve_artifact_path(request.ref, artifact_store)
    if path.suffix.lower() not in WRITABLE_ARTIFACT_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Version labels are only available for text and JSON artifacts")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {request.ref}")

    # Validate the version belongs to this artifact without exposing history filenames.
    _text_for_version(request.ref, request.version, store=artifact_store)
    actor = _actor_payload(current_user)
    _save_version_label(path, root, request.version, request.label, note=request.note, actor=actor)
    audit_entry = _append_audit_entry(
        path=path,
        root=root,
        operation_type="label_version",
        actor=actor,
        reason=request.note,
        version_label=request.label,
        old_version=request.version,
        new_version=request.version,
        metadata={"label_target_version": request.version},
    )
    return LabelGugaArtifactVersionResponse(
        ref=request.ref,
        version=request.version,
        label=request.label,
        note=request.note,
        audit_entry=audit_entry,
    )


def _validate_manifest_json(parsed_json: Any) -> None:
    if not isinstance(parsed_json, dict):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Publish package manifest must be a JSON object")

    required = ["task_id", "selected_topic", "text", "audit", "source", "images", "publish_targets", "status"]
    missing = [key for key in required if key not in parsed_json]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Publish package manifest is missing required keys: {', '.join(missing)}",
        )

    text = parsed_json.get("text")
    if not isinstance(text, dict) or not isinstance(text.get("platform_drafts", {}), dict):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Publish package manifest text.platform_drafts must be an object",
        )


def _validate_quality_report_text(raw_text: str) -> None:
    required_markers = ["# Auto Quality Report", "## Gate Results"]
    missing = [marker for marker in required_markers if marker not in raw_text]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Quality report structure is missing: {', '.join(missing)}",
        )


def _validate_artifact_write(path: Path, raw_text: str) -> Any | None:
    extension = path.suffix.lower()
    if extension not in WRITABLE_ARTIFACT_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Artifact extension is not writable: {extension or '(none)'}",
        )

    size_bytes = len(raw_text.encode("utf-8"))
    if size_bytes > MAX_ARTIFACT_WRITE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"Artifact content exceeds {MAX_ARTIFACT_WRITE_BYTES} bytes",
        )

    if path.name.lower().endswith(".env"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Refusing to write env files")

    if extension == ".json":
        try:
            parsed_json = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid JSON: {exc.msg} at line {exc.lineno}, column {exc.colno}",
            ) from exc
        if "publish_package_manifest" in path.name:
            _validate_manifest_json(parsed_json)
        return parsed_json

    if "quality_report" in path.name and extension in {".md", ".txt"}:
        _validate_quality_report_text(raw_text)
    return None


def _preview_text(text: str, limit: int = 180) -> str:
    compact = " ".join(text.split())
    if len(compact) <= limit:
        return compact
    return compact[:limit].rstrip() + "..."


def _history_dir_for(path: Path, root: Path) -> Path:
    history_dir = (path.parent / ".history").resolve()
    try:
        history_dir.relative_to(root)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Artifact history directory is outside the configured artifact root",
        ) from exc
    return history_dir


def _history_files_for(path: Path, root: Path) -> list[Path]:
    history_dir = _history_dir_for(path, root)
    if not history_dir.exists():
        return []
    if not history_dir.is_dir():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Artifact history path is not a directory")
    files = []
    pattern = f"{path.name}.*.bak"
    for candidate in history_dir.glob(pattern):
        resolved = candidate.resolve()
        try:
            resolved.relative_to(history_dir)
            resolved.relative_to(root)
        except ValueError:
            continue
        if resolved.is_file():
            files.append(resolved)
    return sorted(files, key=lambda item: item.stat().st_mtime, reverse=True)


def _history_item(path: Path, labels: dict[str, dict[str, str]] | None = None) -> GugaArtifactHistoryItem:
    raw_text = path.read_text(encoding="utf-8")
    sha = _sha256_text(raw_text)
    stat = path.stat()
    label_meta = (labels or {}).get(sha, {})
    return GugaArtifactHistoryItem(
        version=sha,
        filename=path.name,
        created_at=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        size_bytes=stat.st_size,
        sha256=sha,
        preview_text=_preview_text(raw_text),
        version_label=label_meta.get("label", ""),
        label_note=label_meta.get("note", ""),
    )


def _list_artifact_history(ref: str, store: GugaArtifactStore | None = None) -> GugaArtifactHistoryResponse:
    artifact_store = store or GugaArtifactStore()
    path, root = _resolve_artifact_path(ref, artifact_store)
    if path.suffix.lower() not in WRITABLE_ARTIFACT_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="History is only available for text and JSON artifacts")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {ref}")

    labels = _load_version_labels(path, root)
    history = [_history_item(history_path, labels) for history_path in _history_files_for(path, root)]
    return GugaArtifactHistoryResponse(ref=ref, history=history, total=len(history))


def _history_path_by_version(ref: str, version: str, store: GugaArtifactStore | None = None) -> tuple[Path, Path, Path]:
    if any(token in version for token in ["/", "\\", ".."]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid history version")
    artifact_store = store or GugaArtifactStore()
    path, root = _resolve_artifact_path(ref, artifact_store)
    if path.suffix.lower() not in WRITABLE_ARTIFACT_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="History is only available for text and JSON artifacts")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {ref}")

    for history_path in _history_files_for(path, root):
        raw_text = history_path.read_text(encoding="utf-8")
        if _sha256_text(raw_text) == version:
            return history_path, path, root
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="History version not found for this artifact")


def _build_history_artifact_response(
    ref: str,
    version: str,
    store: GugaArtifactStore | None = None,
) -> GugaArtifactResponse:
    history_path, current_path, root = _history_path_by_version(ref, version, store=store)
    extension = current_path.suffix.lower()
    raw_text = history_path.read_text(encoding="utf-8")
    sha = _sha256_text(raw_text)
    base = {
        "ref": ref,
        "filename": history_path.name,
        "extension": extension,
        "mime_type": mimetypes.guess_type(str(current_path))[0] or "text/plain",
        "size_bytes": history_path.stat().st_size,
        "version": sha,
        "sha256": sha,
        "metadata": {
            "history_filename": history_path.name,
            "current_filename": current_path.name,
            "relative_path": "/".join(history_path.relative_to(root).parts),
        },
    }
    if extension == ".json":
        try:
            parsed_json = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="History version is invalid JSON") from exc
        return GugaArtifactResponse(**base, kind="json", raw_text=raw_text, parsed_json=parsed_json)
    return GugaArtifactResponse(**base, kind=TEXT_ARTIFACT_EXTENSIONS.get(extension, "text"), raw_text=raw_text)


def _diff_artifact_history(
    ref: str,
    version: str,
    store: GugaArtifactStore | None = None,
) -> GugaArtifactDiffResponse:
    history_path, current_path, _root = _history_path_by_version(ref, version, store=store)
    before_text = history_path.read_text(encoding="utf-8")
    after_text = current_path.read_text(encoding="utf-8")
    diff_lines = list(
        difflib.unified_diff(
            before_text.splitlines(),
            after_text.splitlines(),
            fromfile=f"history/{history_path.name}",
            tofile=f"current/{current_path.name}",
            lineterm="",
        )
    )
    changed_lines_count = sum(
        1
        for line in diff_lines
        if (line.startswith("+") and not line.startswith("+++"))
        or (line.startswith("-") and not line.startswith("---"))
    )
    return GugaArtifactDiffResponse(
        ref=ref,
        version=version,
        unified_diff="\n".join(diff_lines),
        before_text=before_text,
        after_text=after_text,
        changed_lines_count=changed_lines_count,
    )


def _text_for_version(ref: str, version: str, store: GugaArtifactStore | None = None) -> tuple[str, Path, Path, str]:
    artifact_store = store or GugaArtifactStore()
    current_path, root = _resolve_artifact_path(ref, artifact_store)
    if any(token in version for token in ["/", "\\", ".."]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid history version")
    if current_path.suffix.lower() not in WRITABLE_ARTIFACT_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Diff is only available for text and JSON artifacts")
    if not current_path.exists() or not current_path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {ref}")

    current_text = current_path.read_text(encoding="utf-8")
    current_version = _sha256_text(current_text)
    if version == current_version:
        return current_text, current_path, root, f"current/{current_path.name}"

    for history_path in _history_files_for(current_path, root):
        raw_text = history_path.read_text(encoding="utf-8")
        if _sha256_text(raw_text) == version:
            return raw_text, current_path, root, f"history/{history_path.name}"
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Version not found for this artifact")


def _diff_artifact_versions(
    ref: str,
    before_version: str,
    after_version: str,
    store: GugaArtifactStore | None = None,
) -> GugaArtifactPairDiffResponse:
    before_text, current_path, root, before_file = _text_for_version(ref, before_version, store=store)
    after_text, _, _, after_file = _text_for_version(ref, after_version, store=store)
    diff_lines = list(
        difflib.unified_diff(
            before_text.splitlines(),
            after_text.splitlines(),
            fromfile=before_file,
            tofile=after_file,
            lineterm="",
        )
    )
    changed_lines_count = sum(
        1
        for line in diff_lines
        if (line.startswith("+") and not line.startswith("+++"))
        or (line.startswith("-") and not line.startswith("---"))
    )
    labels = _load_version_labels(current_path, root)
    return GugaArtifactPairDiffResponse(
        ref=ref,
        before_version=before_version,
        after_version=after_version,
        before_label=labels.get(before_version, {}).get("label", ""),
        after_label=labels.get(after_version, {}).get("label", ""),
        unified_diff="\n".join(diff_lines),
        before_text=before_text,
        after_text=after_text,
        changed_lines_count=changed_lines_count,
    )


def _rollback_artifact_content(
    request: RollbackGugaArtifactRequest,
    store: GugaArtifactStore | None = None,
    current_user: Any | None = None,
) -> UpdateGugaArtifactResponse:
    history_path, current_path, _root = _history_path_by_version(request.ref, request.version, store=store)
    if current_path.suffix.lower() not in WRITABLE_ARTIFACT_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Artifact extension is not writable")
    raw_text = history_path.read_text(encoding="utf-8")
    _validate_artifact_write(current_path, raw_text)
    return _update_artifact_content(
        UpdateGugaArtifactRequest(
            ref=request.ref,
            raw_text=raw_text,
            reason=request.reason,
            version_label=request.version_label or "回滚版本",
        ),
        store=store,
        current_user=current_user,
        operation_type="rollback",
        rollback_target_version=request.version,
    )


def _update_artifact_content(
    request: UpdateGugaArtifactRequest,
    store: GugaArtifactStore | None = None,
    current_user: Any | None = None,
    operation_type: str = "save",
    rollback_target_version: str = "",
    audit_metadata: dict[str, Any] | None = None,
) -> UpdateGugaArtifactResponse:
    artifact_store = store or GugaArtifactStore()
    path, root = _resolve_artifact_path(request.ref, artifact_store)
    extension = path.suffix.lower()
    if extension not in WRITABLE_ARTIFACT_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Artifact extension is not writable: {extension or '(none)'}",
        )
    if path.name.lower().endswith(".env"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Refusing to write env files")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {request.ref}")

    _validate_artifact_write(path, request.raw_text)
    current_version = _artifact_version(path)
    if request.expected_version and request.expected_version != current_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Artifact changed since it was loaded; refresh before saving",
        )

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    history_dir = path.parent / ".history"
    history_dir.mkdir(parents=True, exist_ok=True)
    backup_path = history_dir / f"{path.name}.{timestamp}.bak"
    shutil.copyfile(path, backup_path)
    backup_relative = "/".join(backup_path.relative_to(root).parts)

    path.write_text(request.raw_text, encoding="utf-8")
    updated_sha = _sha256_text(request.raw_text)
    stat = path.stat()
    actor = _actor_payload(current_user)
    version_label = request.version_label
    if version_label:
        _save_version_label(path, root, updated_sha, version_label, note=request.reason, actor=actor)
    audit_entry = _append_audit_entry(
        path=path,
        root=root,
        operation_type=operation_type,
        actor=actor,
        reason=request.reason,
        version_label=version_label,
        old_version=current_version,
        new_version=updated_sha,
        rollback_target_version=rollback_target_version,
        backup_path=backup_relative,
        metadata={"size_bytes": stat.st_size, **(audit_metadata or {})},
    )
    return UpdateGugaArtifactResponse(
        updated_ref=request.ref,
        mtime=datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
        size_bytes=stat.st_size,
        version=updated_sha,
        sha256=updated_sha,
        backup_path=backup_relative,
        audit_entry=audit_entry,
    )


def _thread_prefix(current_user: User) -> str:
    return f"guga_{current_user.id}_"


def _ensure_thread_owner(thread_id: str, current_user: User) -> None:
    if not thread_id.startswith(_thread_prefix(current_user)):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="无权访问此咕嘎工作流")


def _remember_thread(current_user: User, thread_id: str) -> None:
    _GUGA_THREAD_INDEX.setdefault(str(current_user.id), set()).add(thread_id)


def _remember_demo_thread(current_user: User, thread_id: str) -> None:
    _remember_thread(current_user, thread_id)
    _GUGA_DEMO_LATEST_THREAD[str(current_user.id)] = thread_id


def _task_library_index_path() -> Path:
    root = Path(settings.guga_artifact_root).resolve()
    return root / TASK_LIBRARY_DIR_NAME / TASK_LIBRARY_INDEX_FILENAME


def _read_task_library_index() -> dict[str, Any]:
    path = _task_library_index_path()
    if not path.exists():
        return {"users": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {"users": {}}
    if not isinstance(data, dict):
        return {"users": {}}
    users = data.get("users")
    if not isinstance(users, dict):
        data["users"] = {}
    return data


def _write_task_library_index(data: dict[str, Any]) -> None:
    path = _task_library_index_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        **data,
        "version": 1,
        "updated_at": _iso_now(),
    }
    tmp_path = path.with_suffix(".tmp")
    tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp_path.replace(path)


def _relative_to_artifact_root(path: Path) -> str:
    root = Path(settings.guga_artifact_root).resolve()
    try:
        return str(path.resolve().relative_to(root)).replace("\\", "/")
    except ValueError:
        return path.name


def _task_library_user_entry(data: dict[str, Any], user_id: str) -> dict[str, Any]:
    users = data.setdefault("users", {})
    if not isinstance(users, dict):
        users = {}
        data["users"] = users
    entry = users.setdefault(user_id, {})
    if not isinstance(entry, dict):
        entry = {}
        users[user_id] = entry
    entry.setdefault("threads", {})
    return entry


def _task_library_status(current_user: Any) -> GugaTaskLibraryStatusResponse:
    user_id = str(getattr(current_user, "id", "") or "local-dev")
    path = _task_library_index_path()
    checked_at = _iso_now()
    if not path.exists():
        return GugaTaskLibraryStatusResponse(
            status="missing",
            message="本地任务库索引还没有创建；生成或载入任务后会自动创建。",
            index_path=_relative_to_artifact_root(path),
            index_exists=False,
            checked_at=checked_at,
        )
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text)
        stat = path.stat()
    except (OSError, json.JSONDecodeError) as exc:
        return GugaTaskLibraryStatusResponse(
            status="error",
            message=f"本地任务库索引无法读取，请先备份后检查文件：{exc}",
            index_path=_relative_to_artifact_root(path),
            index_exists=True,
            checked_at=checked_at,
        )

    users = data.get("users") if isinstance(data, dict) else {}
    users = users if isinstance(users, dict) else {}
    total_threads = 0
    active_threads = 0
    archived_threads = 0
    deleted_threads = 0
    current_user_threads = 0
    latest_demo_thread_id = ""
    for uid, entry in users.items():
        if not isinstance(entry, dict):
            continue
        threads = entry.get("threads") if isinstance(entry.get("threads"), dict) else {}
        total_threads += len(threads)
        if uid == user_id:
            current_user_threads = len(threads)
            latest_demo_thread_id = str(entry.get("latest_demo_thread_id") or "")
        for record in threads.values():
            if not isinstance(record, dict):
                continue
            state_values = record.get("state") if isinstance(record.get("state"), dict) else {}
            metadata = state_values.get("metadata") if isinstance(state_values.get("metadata"), dict) else {}
            if metadata.get("deleted"):
                deleted_threads += 1
            elif metadata.get("archived"):
                archived_threads += 1
            else:
                active_threads += 1

    status_value: Literal["ok", "empty", "missing", "error"] = "ok" if total_threads else "empty"
    message = "本地任务库索引正常，后端重启后可以恢复已有任务。" if total_threads else "本地任务库索引存在，但目前没有任务。"
    return GugaTaskLibraryStatusResponse(
        status=status_value,
        message=message,
        index_path=_relative_to_artifact_root(path),
        index_exists=True,
        index_size_bytes=stat.st_size,
        total_threads=total_threads,
        active_threads=active_threads,
        archived_threads=archived_threads,
        deleted_threads=deleted_threads,
        current_user_threads=current_user_threads,
        latest_demo_thread_id=latest_demo_thread_id,
        updated_at=str(data.get("updated_at") or ""),
        checked_at=checked_at,
    )


def _backup_task_library_index() -> GugaTaskLibraryBackupResponse:
    source_path = _task_library_index_path()
    created_at = _iso_now()
    if not source_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task library index does not exist yet.")
    try:
        json.loads(source_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=f"Task library index is not readable JSON: {exc}") from exc
    backup_dir = source_path.parent / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"workflows_{timestamp}.json"
    shutil.copy2(source_path, backup_path)
    return GugaTaskLibraryBackupResponse(
        status="created",
        message="本地任务库备份已创建；这不会调用模型，也不会发布到平台。",
        backup_path=_relative_to_artifact_root(backup_path),
        backup_size_bytes=backup_path.stat().st_size,
        source_path=_relative_to_artifact_root(source_path),
        created_at=created_at,
    )


def _collect_artifact_refs(value: Any) -> list[str]:
    refs: list[str] = []

    def visit(item: Any) -> None:
        if isinstance(item, str):
            if item.startswith("artifact://"):
                refs.append(item)
            return
        if isinstance(item, dict):
            for child in item.values():
                visit(child)
            return
        if isinstance(item, list):
            for child in item:
                visit(child)

    visit(value)
    seen: set[str] = set()
    unique_refs: list[str] = []
    for ref in refs:
        if ref not in seen:
            seen.add(ref)
            unique_refs.append(ref)
    return unique_refs


def _zip_arcname(base: str, path: Path, root: Path) -> str:
    relative = path.resolve().relative_to(root.resolve())
    return "/".join([base, *relative.parts])


def _static_path_from_url(static_url: str) -> Path | None:
    if not static_url.startswith("/static/"):
        return None
    relative = static_url.removeprefix("/static/").replace("\\", "/").lstrip("/")
    if not relative or ".." in Path(relative).parts:
        return None
    static_root = Path("static").resolve()
    candidate = (static_root / relative).resolve()
    try:
        candidate.relative_to(static_root)
    except ValueError:
        return None
    return candidate


def _safe_static_file_path(value: str) -> Path | None:
    if not value:
        return None
    static_root = Path("static").resolve()
    candidate = Path(value)
    if not candidate.is_absolute():
        candidate = Path.cwd() / candidate
    candidate = candidate.resolve()
    try:
        candidate.relative_to(static_root)
    except ValueError:
        return None
    return candidate


def _collect_static_asset_paths(values: dict[str, Any]) -> tuple[list[Path], list[dict[str, Any]]]:
    paths: list[Path] = []
    skipped: list[dict[str, Any]] = []
    assets = values.get("generated_assets") if isinstance(values.get("generated_assets"), list) else []
    for asset in assets:
        if not isinstance(asset, dict):
            continue
        candidates = [
            ("static_url", _static_path_from_url(str(asset.get("static_url") or ""))),
            ("image_url", _static_path_from_url(str(asset.get("image_url") or ""))),
            ("file_path", _safe_static_file_path(str(asset.get("file_path") or ""))),
        ]
        found = False
        for source, path in candidates:
            if path and path.exists() and path.is_file():
                paths.append(path)
                found = True
                break
        if not found and asset.get("status") == "generated":
            skipped.append(
                {
                    "source": "generated_assets",
                    "platform": asset.get("platform", ""),
                    "reason": "image file is outside static root or not found",
                    "static_url": asset.get("static_url", ""),
                }
            )
    unique_paths: list[Path] = []
    seen: set[str] = set()
    for path in paths:
        key = str(path.resolve())
        if key not in seen:
            seen.add(key)
            unique_paths.append(path)
    return unique_paths, skipped


def _create_workflow_export_package(thread_id: str, current_user: Any, values: dict[str, Any]) -> GugaWorkflowExportResponse:
    created_at = _iso_now()
    task_id = str(values.get("task_id") or thread_id)
    export_root = Path(settings.guga_artifact_root).resolve() / ".exports"
    export_root.mkdir(parents=True, exist_ok=True)
    safe_thread = re.sub(r"[^a-zA-Z0-9_.-]+", "_", thread_id).strip("._") or "workflow"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    export_path = export_root / f"{safe_thread}_{timestamp}.zip"

    artifact_store = GugaArtifactStore()
    artifact_root = artifact_store.root.resolve()
    static_root = Path("static").resolve()
    included: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    refs = _collect_artifact_refs(values)
    artifact_files: list[tuple[Path, Path, str]] = []
    for ref in refs:
        try:
            path, root = _resolve_artifact_path(ref, artifact_store)
        except HTTPException as exc:
            skipped.append({"ref": ref, "reason": str(exc.detail)})
            continue
        if not path.exists() or not path.is_file():
            skipped.append({"ref": ref, "reason": "artifact file not found"})
            continue
        artifact_files.append((path, root, ref))
        meta_path = path.with_name(f"{path.name}.meta.json")
        if meta_path.exists() and meta_path.is_file():
            try:
                meta_path.resolve().relative_to(root)
                artifact_files.append((meta_path, root, f"{ref}.meta"))
            except ValueError:
                skipped.append({"ref": ref, "reason": "artifact metadata path escaped root"})

    static_files, static_skipped = _collect_static_asset_paths(values)
    skipped.extend(static_skipped)

    manifest = {
        "schema_version": "guga_workflow_export.v1",
        "created_at": created_at,
        "thread_id": thread_id,
        "task_id": task_id,
        "status": values.get("status", ""),
        "artifact_refs": refs,
        "note": "Local export package only. It is not a real platform publish and does not include API keys.",
    }
    readme = "\n".join(
        [
            "# Guga Local Workflow Export",
            "",
            f"- Thread: {thread_id}",
            f"- Task: {task_id}",
            f"- Created: {created_at}",
            "- Boundary: local archive only; not published to any platform.",
            "- Secrets: API keys and .env files are not included.",
            "",
            "Contents:",
            "- workflow_state.json: workflow state snapshot.",
            "- export_manifest.json: export metadata and artifact refs.",
            "- artifacts/: referenced artifact files and metadata.",
            "- static/: local generated static images when available.",
        ]
    )

    with zipfile.ZipFile(export_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("workflow_state.json", json.dumps(values, ensure_ascii=False, indent=2))
        archive.writestr("export_manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        archive.writestr("README.md", readme)
        for path, root, ref in artifact_files:
            arcname = _zip_arcname("artifacts", path, root)
            archive.write(path, arcname)
            included.append({"kind": "artifact", "ref": ref, "path": arcname, "size_bytes": path.stat().st_size})
        for path in static_files:
            try:
                arcname = _zip_arcname("static", path, static_root)
            except ValueError:
                skipped.append({"path": str(path), "reason": "static asset escaped static root"})
                continue
            archive.write(path, arcname)
            included.append({"kind": "static_asset", "path": arcname, "size_bytes": path.stat().st_size})

    return GugaWorkflowExportResponse(
        status="created",
        message="本地项目导出包已创建；这不会调用模型，也不会发布到平台。",
        thread_id=thread_id,
        task_id=task_id,
        export_path=_relative_to_artifact_root(export_path),
        export_size_bytes=export_path.stat().st_size,
        included_files=included,
        skipped_files=skipped,
        created_at=created_at,
    )


def _persist_task_library_state(
    current_user: Any,
    thread_id: str,
    values: dict[str, Any],
    *,
    latest_demo: bool = False,
    next_nodes: list[str] | None = None,
    interrupt_info: dict[str, Any] | None = None,
) -> None:
    if not values:
        return
    try:
        user_id = str(getattr(current_user, "id", "") or "local-dev")
        data = _read_task_library_index()
        entry = _task_library_user_entry(data, user_id)
        threads = entry.setdefault("threads", {})
        metadata = values.get("metadata") if isinstance(values.get("metadata"), dict) else {}
        threads[thread_id] = {
            "thread_id": thread_id,
            "task_id": values.get("task_id", ""),
            "updated_at": metadata.get("updated_at") or metadata.get("completed_at") or _iso_now(),
            "next_nodes": next_nodes or [],
            "interrupt_info": interrupt_info,
            "state": values,
        }
        if latest_demo:
            entry["latest_demo_thread_id"] = thread_id
        _write_task_library_index(data)
    except Exception:
        # Local task-library persistence must not break generation/review flows.
        return


def _persist_task_library_thread(
    current_user: Any,
    thread_id: str,
    state_snapshot: Any,
    *,
    latest_demo: bool = False,
) -> None:
    if state_snapshot is None or state_snapshot.values is None:
        return
    values = dict(state_snapshot.values)
    if not values:
        return
    _persist_task_library_state(
        current_user,
        thread_id,
        values,
        latest_demo=latest_demo,
        next_nodes=list(state_snapshot.next) if state_snapshot.next else [],
        interrupt_info=getattr(state_snapshot, "interrupt_info", None) or _extract_interrupt_info(state_snapshot),
    )


def _remember_persisted_threads(current_user: Any) -> set[str]:
    user_id = str(getattr(current_user, "id", "") or "local-dev")
    data = _read_task_library_index()
    entry = _task_library_user_entry(data, user_id)
    threads = entry.get("threads") if isinstance(entry.get("threads"), dict) else {}
    valid_threads = {
        thread_id
        for thread_id in threads.keys()
        if isinstance(thread_id, str) and thread_id.startswith(_thread_prefix(current_user))
    }
    if valid_threads:
        _GUGA_THREAD_INDEX.setdefault(user_id, set()).update(valid_threads)
    latest_demo = entry.get("latest_demo_thread_id")
    if isinstance(latest_demo, str) and latest_demo in valid_threads:
        _GUGA_DEMO_LATEST_THREAD[user_id] = latest_demo
    return valid_threads


def _load_persisted_state_values(thread_id: str, current_user: Any) -> dict[str, Any] | None:
    user_id = str(getattr(current_user, "id", "") or "local-dev")
    data = _read_task_library_index()
    entry = _task_library_user_entry(data, user_id)
    threads = entry.get("threads") if isinstance(entry.get("threads"), dict) else {}
    record = threads.get(thread_id)
    if not isinstance(record, dict):
        return None
    values = record.get("state")
    return dict(values) if isinstance(values, dict) else None


def _persisted_state_snapshot(thread_id: str, current_user: Any) -> SimpleNamespace | None:
    user_id = str(getattr(current_user, "id", "") or "local-dev")
    data = _read_task_library_index()
    entry = _task_library_user_entry(data, user_id)
    threads = entry.get("threads") if isinstance(entry.get("threads"), dict) else {}
    record = threads.get(thread_id)
    if not isinstance(record, dict):
        return None
    values = record.get("state")
    if not isinstance(values, dict):
        return None
    return SimpleNamespace(
        values=dict(values),
        next=list(record.get("next_nodes") or []),
        tasks=[],
        metadata={"persisted_task_library": True},
        interrupt_info=record.get("interrupt_info") if isinstance(record.get("interrupt_info"), dict) else None,
    )


def _looks_like_test_stub_workflow(values: dict[str, Any]) -> bool:
    metadata = values.get("metadata") if isinstance(values.get("metadata"), dict) else {}
    if metadata.get("test_mode") or metadata.get("unit_test_stub"):
        return True
    if not metadata.get("real_content_package_entry"):
        return False
    try:
        payload = json.dumps(values.get("generated_assets") or [], ensure_ascii=False)
    except TypeError:
        payload = str(values.get("generated_assets") or "")
    return any(
        marker in payload
        for marker in (
            "img-real-test",
            "cover prompt",
            "\\AppData\\Local\\Temp\\tmp",
            "/AppData/Local/Temp/tmp",
        )
    )


async def _restore_persisted_state_to_graph(
    thread_id: str,
    current_user: Any,
) -> dict[str, Any] | None:
    values = _load_persisted_state_values(thread_id, current_user)
    if not values:
        return None
    graph = await get_compiled_guga_graph()
    config = {"configurable": {"thread_id": thread_id}}
    await graph.aupdate_state(config, values, as_node="build_publish_package")
    _remember_thread(current_user, thread_id)
    return values


def _clean_task_title(title: str | None) -> str:
    return re.sub(r"\s+", " ", str(title or "")).strip()[:160]


def _workflow_project_status(metadata: dict[str, Any], has_publish_package: bool) -> str:
    if metadata.get("deleted"):
        return "deleted"
    if metadata.get("archived"):
        return "archived"
    if has_publish_package:
        return "package-ready"
    return "active"


def _task_library_event(action: str, current_user: Any, **metadata: Any) -> dict[str, Any]:
    actor = _actor_payload(current_user)
    return {
        "action": action,
        "timestamp": _iso_now(),
        "actor_id": actor["actor_id"],
        "actor_name": actor["actor_name"],
        **metadata,
    }


def _append_task_library_event(
    existing_metadata: dict[str, Any],
    event: dict[str, Any],
) -> list[dict[str, Any]]:
    events = existing_metadata.get("task_library_events")
    if not isinstance(events, list):
        events = []
    return [*events, event][-20:]


def _summarize_state(thread_id: str, state_snapshot) -> GugaWorkflowListItem | None:
    if state_snapshot is None or state_snapshot.values is None:
        return None
    values = dict(state_snapshot.values)
    if not values:
        return None
    if _looks_like_test_stub_workflow(values):
        return None
    next_nodes = list(state_snapshot.next) if state_snapshot.next else []
    interrupt_info = getattr(state_snapshot, "interrupt_info", None) or _extract_interrupt_info(state_snapshot)
    metadata = dict(values.get("metadata") or {})
    if str(values.get("task_id") or "").startswith(DEMO_TASK_PREFIX):
        metadata["demo_mode"] = True
    selected_topic = values.get("selected_topic") if isinstance(values.get("selected_topic"), dict) else {}
    topic_candidates = values.get("topic_candidates") if isinstance(values.get("topic_candidates"), list) else []
    fallback_topic = topic_candidates[0] if topic_candidates and isinstance(topic_candidates[0], dict) else {}
    title = (
        metadata.get("display_title")
        or metadata.get("title")
        or selected_topic.get("title")
        or fallback_topic.get("title")
        or metadata.get("topic_title")
        or ("Demo content package" if metadata.get("demo_mode") else "Untitled content task")
    )
    summary = (
        selected_topic.get("angle")
        or metadata.get("summary")
        or metadata.get("topic_direction")
        or values.get("topic_direction")
        or ""
    )
    platform_drafts = values.get("platform_draft_refs") if isinstance(values.get("platform_draft_refs"), dict) else {}
    generated_assets = values.get("generated_assets") if isinstance(values.get("generated_assets"), list) else []
    content_counts = {
        "topics": len(topic_candidates),
        "platforms": len(platform_drafts),
        "assets": len(generated_assets),
    }
    has_publish_package = bool(values.get("publish_package_ref"))
    created_at = str(metadata.get("created_at") or metadata.get("started_at") or "")
    updated_at = str(metadata.get("updated_at") or metadata.get("completed_at") or created_at)
    if not updated_at:
        updated_at = thread_id
    return GugaWorkflowListItem(
        thread_id=thread_id,
        task_id=values.get("task_id", ""),
        status=values.get("status", "unknown"),
        next_nodes=next_nodes,
        is_completed=len(next_nodes) == 0 and not interrupt_info,
        interrupt_info=interrupt_info,
        metadata=metadata,
        title=str(title)[:160],
        summary=str(summary)[:240],
        created_at=created_at,
        updated_at=updated_at,
        content_counts=content_counts,
        has_publish_package=has_publish_package,
        is_archived=bool(metadata.get("archived")),
        is_deleted=bool(metadata.get("deleted")),
        project_status=_workflow_project_status(metadata, has_publish_package),
        source_thread_id=str(metadata.get("source_thread_id") or metadata.get("duplicated_from") or ""),
        research_bundle_ref=str(values.get("research_bundle_ref") or ""),
        article_ref=str(values.get("article_ref") or ""),
        platform_draft_refs=platform_drafts,
        visual_plan_ref=str(values.get("visual_plan_ref") or ""),
        generated_assets_ref=str(values.get("generated_assets_ref") or ""),
        publish_package_ref=str(values.get("publish_package_ref") or ""),
        knowledge_hits=values.get("knowledge_hits") if isinstance(values.get("knowledge_hits"), list) else [],
    )


async def _state_values_for_thread(thread_id: str, current_user: Any) -> dict[str, Any]:
    _ensure_thread_owner(thread_id, current_user)
    graph = await get_compiled_guga_graph()
    config = {"configurable": {"thread_id": thread_id}}
    state_snapshot = await graph.aget_state(config)
    if state_snapshot is None or state_snapshot.values is None or not dict(state_snapshot.values):
        restored = await _restore_persisted_state_to_graph(thread_id, current_user)
        if restored is not None:
            return restored
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Workflow not found: {thread_id}")
    return dict(state_snapshot.values)

async def _update_workflow_metadata(
    thread_id: str,
    current_user: Any,
    patch: dict[str, Any],
    *,
    action: str = "task_metadata_update",
) -> GugaWorkflowStateResponse:
    values = await _state_values_for_thread(thread_id, current_user)
    graph = await get_compiled_guga_graph()
    config = {"configurable": {"thread_id": thread_id}}
    metadata = dict(values.get("metadata") or {})
    now = _iso_now()
    old_status = _workflow_project_status(metadata, bool(values.get("publish_package_ref")))
    metadata.update(patch)
    metadata["updated_at"] = now
    metadata["task_library_events"] = _append_task_library_event(
        metadata,
        _task_library_event(
            action,
            current_user,
            old_status=old_status,
            new_status=_workflow_project_status(metadata, bool(values.get("publish_package_ref"))),
        ),
    )
    await graph.aupdate_state(config, {"metadata": metadata}, as_node="build_publish_package")
    _remember_thread(current_user, thread_id)
    updated_values = {**values, "metadata": metadata}
    _persist_task_library_state(current_user, thread_id, updated_values)
    return await _state_response_for_thread(thread_id, current_user)


async def _duplicate_workflow_state(
    thread_id: str,
    current_user: Any,
    title: str | None = None,
) -> GugaWorkflowStateResponse:
    values = await _state_values_for_thread(thread_id, current_user)
    graph = await get_compiled_guga_graph()
    new_thread_id = f"{_thread_prefix(current_user)}copy_{uuid.uuid4().hex[:12]}"
    now = _iso_now()
    duplicated_values = dict(values)
    old_metadata = dict(values.get("metadata") or {})
    source_title = _clean_task_title(title) or f"{old_metadata.get('display_title') or old_metadata.get('title') or '内容任务'} 副本"
    duplicated_values.update(
        {
            "thread_id": new_thread_id,
            "user_id": str(current_user.id),
            "metadata": {
                **old_metadata,
                "display_title": _clean_task_title(source_title),
                "duplicated_from": thread_id,
                "source_thread_id": thread_id,
                "archived": False,
                "deleted": False,
                "created_at": now,
                "updated_at": now,
            },
        }
    )
    config = {"configurable": {"thread_id": new_thread_id}}
    await graph.aupdate_state(config, duplicated_values, as_node="build_publish_package")
    _remember_thread(current_user, new_thread_id)
    _persist_task_library_state(current_user, new_thread_id, duplicated_values)
    return await _state_response_for_thread(new_thread_id, current_user)


async def _state_response_for_thread(thread_id: str, current_user: Any) -> GugaWorkflowStateResponse:
    graph = await get_compiled_guga_graph()
    config = {"configurable": {"thread_id": thread_id}}
    state_snapshot = await graph.aget_state(config)
    if state_snapshot is None or state_snapshot.values is None or not dict(state_snapshot.values):
        restored = await _restore_persisted_state_to_graph(thread_id, current_user)
        if restored is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Workflow not found: {thread_id}")
        persisted_snapshot = _persisted_state_snapshot(thread_id, current_user)
        state_snapshot = persisted_snapshot or await graph.aget_state(config)
        if state_snapshot is not None and state_snapshot.values is not None and not dict(state_snapshot.values):
            state_snapshot = persisted_snapshot
    if state_snapshot is None or state_snapshot.values is None or not dict(state_snapshot.values):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Workflow not found: {thread_id}")

    next_nodes = list(state_snapshot.next) if state_snapshot.next else []
    interrupt_info = getattr(state_snapshot, "interrupt_info", None) or _extract_interrupt_info(state_snapshot)
    is_completed = len(next_nodes) == 0 and not interrupt_info
    values = dict(state_snapshot.values)
    _remember_thread(current_user, thread_id)
    _persist_task_library_thread(current_user, thread_id, state_snapshot)
    if values.get("metadata", {}).get("demo_mode") or str(values.get("task_id", "")).startswith(DEMO_TASK_PREFIX):
        _remember_demo_thread(current_user, thread_id)
        _persist_task_library_thread(current_user, thread_id, state_snapshot, latest_demo=True)

    return GugaWorkflowStateResponse(
        thread_id=thread_id,
        task_id=values.get("task_id", ""),
        status=values.get("status", "unknown"),
        values=values,
        next_nodes=next_nodes,
        is_completed=is_completed,
        interrupt_info=interrupt_info,
    )

async def _seed_demo_state(current_user: Any) -> GugaWorkflowStateResponse:
    service = GugaDemoSeedService()
    thread_id = f"{_thread_prefix(current_user)}demo_{uuid.uuid4().hex[:12]}"
    seeded = service.create_demo(user_id=str(current_user.id), thread_id=thread_id)
    graph = await get_compiled_guga_graph()
    config = {"configurable": {"thread_id": seeded.thread_id}}
    await graph.aupdate_state(config, seeded.state, as_node="build_publish_package")
    _persist_task_library_state(current_user, seeded.thread_id, seeded.state, latest_demo=True)
    try:
        await graph.ainvoke(None, config)
    except Exception:
        # The state is already usable. If a checkpointer cannot materialize the
        # interrupt, the frontend still receives a stable package state.
        pass
    _remember_demo_thread(current_user, seeded.thread_id)
    state_snapshot = await graph.aget_state(config)
    _persist_task_library_thread(current_user, seeded.thread_id, state_snapshot, latest_demo=True)
    return await _state_response_for_thread(seeded.thread_id, current_user)



def _build_visual_service_with_agent_settings(
    rules: Any,
    store: GugaArtifactStore,
    workspace_id: str | None,
) -> tuple[GugaVisualService, dict[str, Any]]:
    """Create visual service with customer Agent settings, with fake compatibility."""

    agent_config = get_agent_config(DEFAULT_AGENT_ID, workspace_id)
    snapshot = agent_config_snapshot(agent_config)
    try:
        service = GugaVisualService(rules, artifact_store=store, agent_config=agent_config)
    except TypeError as exc:
        message = str(exc)
        if "agent_config" not in message:
            raise
        service = GugaVisualService(rules, artifact_store=store)
    return service, snapshot


def _build_writer_service_with_agent_settings(
    rules: Any,
    store: GugaArtifactStore,
    workspace_id: str | None,
) -> GugaWriterService:
    """Create writer with customer Agent settings and active admin overrides.

    Some tests patch GugaWriterService with lightweight fakes that only accept
    artifact_store. Fall back for those fakes without changing production
    behavior.
    """
    agent_config = get_agent_config(DEFAULT_AGENT_ID, workspace_id)
    optimization_overrides = agent_optimization_for(workspace_id).get_active_overrides_for()
    try:
        return GugaWriterService(
            rules,
            artifact_store=store,
            agent_config=agent_config,
            optimization_overrides=optimization_overrides,
        )
    except TypeError as exc:
        message = str(exc)
        if "agent_config" not in message and "optimization_overrides" not in message:
            raise
        return GugaWriterService(rules, artifact_store=store)

def _select_highest_score_topic(candidates: list[dict[str, Any]]) -> dict[str, Any]:
    if not candidates:
        return {}

    def score_of(candidate: dict[str, Any]) -> float:
        try:
            return float(candidate.get("score", 0))
        except (TypeError, ValueError):
            return 0

    return max(candidates, key=score_of)


def _article_output_is_placeholder(article_text: str, writer_metadata: dict[str, Any]) -> bool:
    provider_mode = str(writer_metadata.get("provider_mode") or "").lower()
    if provider_mode != "real":
        return True
    lowered = article_text.lower()
    placeholder_markers = [
        "placeholder",
        "current workflow provider calls are disabled",
        "当前还没有调用 sonnet",
        "没有调用 sonnet",
        "provider 尚未配置",
    ]
    return any(marker in lowered for marker in placeholder_markers)


def _text_output_is_real(text: str, writer_metadata: dict[str, Any]) -> bool:
    return not _article_output_is_placeholder(text, writer_metadata)


def _writer_metadata_from_artifact(ref: str, store: GugaArtifactStore) -> dict[str, Any]:
    response = _build_artifact_response(ref, store=store)
    artifact_meta = response.metadata.get("artifact_meta", {})
    return artifact_meta if isinstance(artifact_meta, dict) else {}


def _text_metrics_for_platform(platform: str, text: str) -> dict[str, Any]:
    stripped = str(text or "")
    chinese_chars = len([char for char in stripped if "\u3400" <= char <= "\u9fff"])
    lines = [line.strip() for line in stripped.splitlines() if line.strip()]
    thread_items = [
        line
        for line in lines
        if not line.startswith("#")
        and (line[:2].strip("0123456789.-") != line[:2] or line.startswith(("-", "*")))
    ]
    return {
        "platform": platform,
        "chars": len(stripped),
        "chinese_chars": chinese_chars,
        "line_count": len(lines),
        "thread_count": len(thread_items) if platform == "x-twitter" else 0,
    }


def _first_generated_cover(assets: list[dict[str, Any]]) -> dict[str, Any]:
    for asset in assets:
        if asset.get("status") == "generated" and str(asset.get("provider_mode") or "").lower() == "real":
            return asset
    return {}


def _sum_token_usage(*usage_sources: dict[str, Any]) -> dict[str, int]:
    totals = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}
    for source in usage_sources:
        if not isinstance(source, dict):
            continue
        for key, value in source.items():
            if isinstance(value, (int, float)):
                lowered = key.lower()
                if lowered.endswith("prompt_tokens") or lowered in {"prompt_tokens", "input_tokens"}:
                    totals["prompt_tokens"] += int(value)
                elif lowered.endswith("completion_tokens") or lowered in {"completion_tokens", "output_tokens"}:
                    totals["completion_tokens"] += int(value)
                elif lowered.endswith("total_tokens") or lowered == "total_tokens":
                    totals["total_tokens"] += int(value)
    return totals


async def _build_real_article_once(
    request: StartRealGugaArticleRequest,
    *,
    current_user: Any,
) -> StartRealGugaArticleResponse:
    if request.confirm_cost is not True:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="confirm_cost=true is required before calling Sonnet for a real article",
        )

    rules = load_guga_account_rules()
    store = GugaArtifactStore()
    topic_service = GugaTopicService(rules)
    thread_id = f"{_thread_prefix(current_user)}real_article_{uuid.uuid4().hex[:12]}"
    task_id = str(uuid.uuid4())

    topic_candidates = topic_service.generate_candidates(request.topic_direction)
    selected_topic = _select_highest_score_topic(topic_candidates)
    if not selected_topic:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="No topic candidate was generated")

    research_bundle = build_research_bundle(
        request.topic_direction,
        selected_topic=selected_topic,
        knowledge_retrieval=_knowledge_retrieval_for(getattr(request, "workspace_id", None)) or _knowledge_retrieval_singleton,
        use_knowledge=request.use_knowledge,
        selected_knowledge_hits=request.selected_knowledge_hits,
    )
    research_artifact = store.write_json(
        task_id=task_id,
        kind="research_bundle",
        data=research_bundle,
        metadata={
            "selected_topic_id": selected_topic.get("id", ""),
            "real_article_entry": True,
        },
    )

    workspace_id = getattr(request, "workspace_id", None)
    writer = _build_writer_service_with_agent_settings(rules, store, workspace_id)
    writing_result = await writer.run_staged_writing(
        task_id=task_id,
        selected_topic=selected_topic,
        research_bundle_ref=research_artifact.ref,
        platforms=[],
        max_real_writes=1,
        stop_on_article_error=True,
    )
    article_text = store.read_text(writing_result.article_ref)
    writer_metadata = _writer_metadata_from_artifact(writing_result.article_ref, store)

    if _article_output_is_placeholder(article_text, writer_metadata):
        detail = {
            "message": "Sonnet real article generation did not produce a real article",
            "article_ref": writing_result.article_ref,
            "writer_metadata": writer_metadata,
            "provider_status": writing_result.provider_status,
            "errors": writing_result.errors,
        }
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=detail)

    provider_status = {"writer": writing_result.provider_status}
    state_values = {
        "task_id": task_id,
        "thread_id": thread_id,
        "user_id": str(current_user.id),
        "account_id": "guga-ai-lab",
        "topic_direction": request.topic_direction,
        "topic_candidates": topic_candidates,
        "selected_topic": selected_topic,
        "content_pillar": selected_topic.get("pillar_id", ""),
        "research_bundle_ref": research_artifact.ref,
        "article_ref": writing_result.article_ref,
        "platform_draft_refs": writing_result.platform_draft_refs,
        "claims_to_verify": writing_result.claims_to_verify,
        "provider_status": provider_status,
        "token_usage": writing_result.token_usage,
        "errors": writing_result.errors,
        "generated_assets": [],
        "publish_targets": [],
        "publish_results": {},
        "pre_publish_gate": {},
        "metadata": {
            "real_article_entry": True,
            "confirm_cost": True,
            "image_provider_called": False,
            "publish_package_built": False,
        },
        "status": "real_article_ready",
    }
    graph = await get_compiled_guga_graph()
    config = {"configurable": {"thread_id": thread_id}}
    await graph.aupdate_state(config, state_values, as_node="run_staged_writing")
    _remember_thread(current_user, thread_id)
    _persist_task_library_state(current_user, thread_id, state_values)

    return StartRealGugaArticleResponse(
        thread_id=thread_id,
        task_id=task_id,
        status="real_article_ready",
        selected_topic=selected_topic,
        topic_candidates=topic_candidates,
        research_bundle_ref=research_artifact.ref,
        article_ref=writing_result.article_ref,
        article_preview=article_text[:1200],
        writer_metadata=writer_metadata,
        platform_draft_refs=writing_result.platform_draft_refs,
        provider_status=provider_status,
        token_usage=writing_result.token_usage,
        message="真实长文已生成",
    )


async def _build_real_content_package_once(
    request: StartRealGugaContentPackageRequest,
    *,
    current_user: Any,
) -> StartRealGugaContentPackageResponse:
    if request.confirm_cost is not True:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="confirm_cost=true is required before calling Sonnet and GPT Image 2 for a real content package",
        )

    targets: list[str] = []
    for target in request.targets:
        if target not in targets:
            targets.append(target)
    if not targets:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least one target platform is required")

    rules = load_guga_account_rules()
    store = GugaArtifactStore()
    topic_service = GugaTopicService(rules)
    thread_id = f"{_thread_prefix(current_user)}real_package_{uuid.uuid4().hex[:12]}"
    task_id = str(uuid.uuid4())

    topic_candidates = topic_service.generate_candidates(request.topic_direction)
    selected_topic = _select_highest_score_topic(topic_candidates)
    if not selected_topic:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="No topic candidate was generated")

    research_bundle = build_research_bundle(
        request.topic_direction,
        selected_topic=selected_topic,
        knowledge_retrieval=_knowledge_retrieval_for(getattr(request, "workspace_id", None)) or _knowledge_retrieval_singleton,
        use_knowledge=request.use_knowledge,
        selected_knowledge_hits=request.selected_knowledge_hits,
    )
    research_artifact = store.write_json(
        task_id=task_id,
        kind="research_bundle",
        data=research_bundle,
        metadata={
            "selected_topic_id": selected_topic.get("id", ""),
            "real_content_package_entry": True,
            "targets": targets,
        },
    )

    workspace_id = getattr(request, "workspace_id", None)
    writer = _build_writer_service_with_agent_settings(rules, store, workspace_id)
    writing_result = await writer.run_staged_writing(
        task_id=task_id,
        selected_topic=selected_topic,
        research_bundle_ref=research_artifact.ref,
        platforms=targets,
        real_platforms=targets,
        max_real_writes=1,
        stop_on_article_error=True,
    )

    article_text = store.read_text(writing_result.article_ref)
    writer_metadata = _writer_metadata_from_artifact(writing_result.article_ref, store)
    if not _text_output_is_real(article_text, writer_metadata):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": "Sonnet real article generation did not produce a real article",
                "user_message": "Sonnet 上游在生成主稿时断开了连接。本次已经停止后续小红书、公众号、抖音图文、X/Twitter 和封面调用，避免继续消耗额度。",
                "article_ref": writing_result.article_ref,
                "writer_metadata": writer_metadata,
                "provider_status": writing_result.provider_status,
                "errors": writing_result.errors,
                "stopped_before_platforms": True,
                "image_provider_called": False,
            },
        )

    platform_writer_metadata: dict[str, dict[str, Any]] = {}
    platform_metrics: dict[str, dict[str, Any]] = {}
    platform_validation_errors: list[dict[str, Any]] = []
    for platform in targets:
        ref = writing_result.platform_draft_refs.get(platform, "")
        if not ref:
            platform_validation_errors.append({"platform": platform, "error": "missing platform draft ref"})
            continue
        draft_text = store.read_text(ref)
        metadata = _writer_metadata_from_artifact(ref, store)
        platform_writer_metadata[platform] = metadata
        platform_metrics[platform] = _text_metrics_for_platform(platform, draft_text)
        if not _text_output_is_real(draft_text, metadata):
            platform_validation_errors.append(
                {
                    "platform": platform,
                    "error": "platform draft was not produced by the real writer provider",
                    "metadata": metadata,
                }
            )

    if platform_validation_errors:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": "One or more platform drafts were not real Sonnet outputs",
                "platform_errors": platform_validation_errors,
                "provider_status": writing_result.provider_status,
            },
        )

    quality_service = GugaQualityService(rules, artifact_store=store)
    quality_result = quality_service.check_article(
        article=article_text,
        selected_topic=selected_topic,
        claims_to_verify=writing_result.claims_to_verify,
        research_bundle_ref=research_artifact.ref,
    )
    quality_report_ref = quality_service.write_report(
        task_id=task_id,
        result=quality_result,
        selected_topic=selected_topic,
    )

    visual_service, agent_snapshot = _build_visual_service_with_agent_settings(rules, store, workspace_id)
    visual_result = await visual_service.create_visuals(
        task_id=task_id,
        selected_topic=selected_topic,
        platforms=DEFAULT_VISUAL_PLATFORMS,
        generate_images=request.generate_cover,
        max_real_images=len(DEFAULT_VISUAL_PLATFORMS),
        real_image_platforms=DEFAULT_VISUAL_PLATFORMS,
        image_quality="high",
        article_text=article_text,
        source_material=request.topic_direction,
    )
    cover_asset = _first_generated_cover(visual_result.generated_assets)
    if request.generate_cover and not cover_asset:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": "GPT Image 2 / LCONAI did not generate the required single cover image",
                "generated_assets": visual_result.generated_assets,
                "provider_status": visual_result.provider_status,
                "errors": visual_result.errors,
            },
        )

    provider_status = {
        "writer": writing_result.provider_status,
        "image": visual_result.provider_status,
        "publish": {
            "mode": "manual_copy_ready",
            "safety_boundary": "not_published",
            "real_platform_publish_called": False,
            "platform_login_required": False,
        },
    }
    token_usage = _sum_token_usage(
        writing_result.token_usage,
        writer_metadata.get("usage", {}),
        cover_asset.get("usage", {}),
    )

    package_service = GugaPublishPackageService(artifact_store=store)
    package_result = package_service.build_package(
        task_id=task_id,
        selected_topic=selected_topic,
        article_ref=writing_result.article_ref,
        platform_draft_refs=writing_result.platform_draft_refs,
        quality_report_ref=quality_report_ref,
        visual_plan_ref=visual_result.visual_plan_ref,
        generated_assets=visual_result.generated_assets,
        research_bundle_ref=research_artifact.ref,
        provider_status=provider_status,
        token_usage=token_usage,
    )

    state_values = {
        "task_id": task_id,
        "thread_id": thread_id,
        "user_id": str(current_user.id),
        "account_id": "guga-ai-lab",
        "topic_direction": request.topic_direction,
        "topic_candidates": topic_candidates,
        "selected_topic": selected_topic,
        "content_pillar": selected_topic.get("pillar_id", ""),
        "research_bundle_ref": research_artifact.ref,
        "article_ref": writing_result.article_ref,
        "platform_draft_refs": writing_result.platform_draft_refs,
        "claims_to_verify": writing_result.claims_to_verify,
        "quality_report_ref": quality_report_ref,
        "quality_summary": quality_result.summary,
        "visual_plan_ref": visual_result.visual_plan_ref,
        "generated_assets": visual_result.generated_assets,
        "publish_package_ref": package_result.publish_package_ref,
        "publish_targets": targets,
        "publish_results": {},
        "pre_publish_gate": package_result.manifest.get("pre_publish_gate", {}),
        "provider_status": provider_status,
        "token_usage": token_usage,
        "errors": [*writing_result.errors, *visual_result.errors],
        "metadata": {
            "real_content_package_entry": True,
            "confirm_cost": True,
            "image_provider_called": bool(request.generate_cover),
            "publish_package_built": True,
            "publish_mode": "manual_copy_ready",
            "safety_boundary": "not_published",
            "no_platform_login_required": True,
            "real_platform_publish_called": False,
            "platform_metrics": platform_metrics,
            "agent_config": agent_snapshot,
        },
        "status": "real_content_package_ready",
    }
    graph = await get_compiled_guga_graph()
    config = {"configurable": {"thread_id": thread_id}}
    await graph.aupdate_state(config, state_values, as_node="build_publish_package")
    _remember_thread(current_user, thread_id)
    _persist_task_library_state(current_user, thread_id, state_values)

    return StartRealGugaContentPackageResponse(
        thread_id=thread_id,
        task_id=task_id,
        status="real_content_package_ready",
        selected_topic=selected_topic,
        topic_candidates=topic_candidates,
        research_bundle_ref=research_artifact.ref,
        article_ref=writing_result.article_ref,
        article_preview=article_text[:1200],
        platform_draft_refs=writing_result.platform_draft_refs,
        visual_plan_ref=visual_result.visual_plan_ref,
        generated_assets=visual_result.generated_assets,
        cover_asset=cover_asset,
        quality_report_ref=quality_report_ref,
        quality_summary=quality_result.summary,
        publish_package_ref=package_result.publish_package_ref,
        publish_targets=targets,
        writer_metadata=writer_metadata,
        platform_writer_metadata=platform_writer_metadata,
        image_metadata=cover_asset,
        provider_status=provider_status,
        token_usage=token_usage,
        publish_package_summary={
            "publish_mode": package_result.manifest.get("publish_mode"),
            "safety_boundary": package_result.manifest.get("safety_boundary"),
            "manual_copy_ready": package_result.manifest.get("manual_copy_ready"),
            "publish_targets": package_result.manifest.get("publish_targets", []),
            "pre_publish_gate": package_result.manifest.get("pre_publish_gate", {}),
        },
        message="Real content package is ready for manual copy publishing. It has not been published to any platform.",
    )


async def _build_agent_brief_once(
    request: GugaAgentBriefRequest,
    *,
    current_user: Any,
) -> GugaAgentBriefResponse:
    rules = load_guga_account_rules()
    store = GugaArtifactStore()
    topic_service = GugaTopicService(rules)
    task_id = str(uuid.uuid4())
    topic_candidates = topic_service.generate_candidates(request.topic_direction)
    selected_topic = _select_highest_score_topic(topic_candidates)
    service = GugaAgentFeedbackService(rules)
    result = await service.create_brief(
        topic_direction=request.topic_direction,
        selected_topic=selected_topic,
        topic_candidates=topic_candidates,
        confirm_cost=request.confirm_cost,
    )
    brief_artifact = store.write_json(
        task_id=task_id,
        kind="agent_brief",
        data={
            "brief": result.brief,
            "selected_topic": selected_topic,
            "topic_candidates": topic_candidates,
            "provider_metadata": result.provider_metadata,
            "raw_output": result.raw_output[:4000],
        },
        metadata={
            "stage": "agent_brief",
            "provider_metadata": result.provider_metadata,
            "confirm_cost": request.confirm_cost,
        },
    )
    brief_path, root = _resolve_artifact_path(brief_artifact.ref, store)
    audit_entry = _append_audit_entry(
        path=brief_path,
        root=root,
        operation_type="agent_brief_generated",
        actor=_actor_payload(current_user),
        reason="Agent summarized the input before generation.",
        new_version=_artifact_version(brief_path),
        metadata={
            "topic_excerpt": request.topic_direction[:300],
            "provider_metadata": result.provider_metadata,
            "selected_topic_id": selected_topic.get("id", ""),
        },
    )
    return GugaAgentBriefResponse(
        task_id=task_id,
        selected_topic=selected_topic,
        topic_candidates=topic_candidates,
        agent_brief_ref=brief_artifact.ref,
        brief=result.brief,
        provider_metadata={**result.provider_metadata, "audit_id": audit_entry["id"]},
        message="Agent 理解总结已生成",
    )


async def _revise_artifact_with_agent(
    request: ReviseGugaArtifactRequest,
    *,
    store: GugaArtifactStore | None = None,
    current_user: Any | None = None,
) -> ReviseGugaArtifactResponse:
    if request.confirm_cost is not True:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="confirm_cost=true is required before calling Sonnet for artifact revision",
        )
    artifact_store = store or GugaArtifactStore()
    path, _root = _resolve_artifact_path(request.ref, artifact_store)
    extension = path.suffix.lower()
    if extension not in WRITABLE_ARTIFACT_EXTENSIONS:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Artifact revision only supports .md, .txt, and .json")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {request.ref}")

    current_text = path.read_text(encoding="utf-8")
    service = GugaAgentFeedbackService(load_guga_account_rules())
    try:
        revision = await service.revise_text(
            current_text=current_text,
            feedback=request.feedback,
            platform=request.platform,
            extension=extension,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": "Sonnet revision failed; original artifact was not changed",
                "error": _redact_secretish(str(exc)),
            },
        ) from exc

    try:
        update = _update_artifact_content(
            UpdateGugaArtifactRequest(
                ref=request.ref,
                raw_text=revision.revised_text,
                expected_version=request.expected_version,
                reason=request.feedback,
                version_label=request.version_label or "用户反馈修订版",
            ),
            store=artifact_store,
            current_user=current_user,
            operation_type="artifact_revised",
            audit_metadata={
                "platform": request.platform,
                "feedback": request.feedback[:800],
                "writer_metadata": revision.provider_metadata,
                "prompt_context": "current artifact + platform rules + user feedback",
            },
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Revision output could not be saved safely: {_redact_secretish(str(exc))}",
        ) from exc

    return ReviseGugaArtifactResponse(
        updated_ref=update.updated_ref,
        preview_text=_preview_text(revision.revised_text, limit=600),
        version_label=request.version_label,
        writer_metadata=revision.provider_metadata,
        update=update.model_dump(),
        audit_id=str(update.audit_entry.get("id", "")),
    )


async def _revise_cover_with_agent(
    request: ReviseGugaCoverRequest,
    *,
    store: GugaArtifactStore | None = None,
    current_user: Any | None = None,
) -> ReviseGugaCoverResponse:
    artifact_store = store or GugaArtifactStore()
    path, root = _resolve_artifact_path(request.visual_plan_ref, artifact_store)
    if path.suffix.lower() != ".json" or "visual_plan" not in path.name:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cover revision requires a visual_plan JSON artifact")
    if not path.exists() or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Artifact not found: {request.visual_plan_ref}")
    try:
        visual_plan = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="visual_plan artifact is invalid JSON") from exc

    service = GugaAgentFeedbackService(load_guga_account_rules())
    try:
        revision = await service.revise_cover(
            visual_plan=visual_plan,
            platform=request.platform,
            feedback=request.feedback,
            regenerate_image=request.regenerate_image,
            confirm_cost=request.confirm_cost,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except GugaImageProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": "封面图片生成失败，原封面方案没有被覆盖。",
                "error": _redact_secretish(str(exc)),
                "provider_error": exc.to_dict(),
                "suggestion": _image_provider_error_suggestion(exc),
            },
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "message": "Cover revision failed; original visual plan was not changed",
                "error": _redact_secretish(str(exc)),
            },
        ) from exc

    old_version = _artifact_version(path)
    prompt_audit = {
        "platform": request.platform,
        "feedback": request.feedback[:800],
        "old_prompt_sha256": _sha256_text(revision.old_prompt),
        "new_prompt_sha256": _sha256_text(revision.new_prompt),
        "pixel_inspection": False,
        "note": "Prompt/metadata based cover revision; no vision model inspected previous image pixels.",
    }
    if revision.generated_asset:
        prompt_audit["generated_asset"] = revision.generated_asset
    update = _update_artifact_content(
        UpdateGugaArtifactRequest(
            ref=request.visual_plan_ref,
            raw_text=json.dumps(revision.payload, ensure_ascii=False, indent=2),
            reason=request.feedback,
            version_label=request.version_label or "封面反馈修订版",
        ),
        store=artifact_store,
        current_user=current_user,
        operation_type="cover_prompt_revised",
        audit_metadata=prompt_audit,
    )
    if revision.generated_asset:
        _append_audit_entry(
            path=path,
            root=root,
            operation_type="cover_image_regenerated",
            actor=_actor_payload(current_user),
            reason=request.feedback,
            version_label=request.version_label or "封面反馈修订版",
            old_version=old_version,
            new_version=update.version,
            metadata={
                "platform": request.platform,
                "generated_asset": revision.generated_asset,
                "provider_metadata": revision.provider_metadata or {},
            },
        )
    return ReviseGugaCoverResponse(
        updated_ref=update.updated_ref,
        platform=request.platform,
        prompt_preview=_preview_text(revision.new_prompt, limit=800),
        regenerated_image=bool(revision.generated_asset),
        generated_asset=revision.generated_asset or {},
        provider_metadata=revision.provider_metadata or {},
        update=update.model_dump(),
        audit_id=str(update.audit_entry.get("id", "")),
    )


def _redact_secretish(value: str) -> str:
    redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", value)
    redacted = re.sub(r"(api[_-]?key=)[^&\s]+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE)
    return redacted[:1000]


def _image_provider_error_suggestion(exc: GugaImageProviderError) -> str:
    if exc.disconnected:
        return "图片上游在返回前断开连接。可以稍后重试，或先降低图片质量/去掉参考图定位。"
    if exc.status_code in {401, 403}:
        return "图片 Provider 认证失败。请检查本地 key 是否仍有效，但不要在页面或聊天里粘贴完整 key。"
    if exc.status_code == 429:
        return "图片 Provider 可能触发限流。建议稍后重试。"
    if exc.status_code and exc.status_code >= 500:
        return "图片上游服务异常。建议稍后重试。"
    if exc.error_type in {"new_api_error", "UpstreamImageError"}:
        return "图片上游返回了错误，但没有给出更具体原因。当前内容不会丢失，可以稍后再生成封面。"
    return "封面生成没有成功，当前文案和原有封面不会被覆盖。"


@router.post("/start-real-article", response_model=StartRealGugaArticleResponse)
async def start_real_guga_article(
    request: StartRealGugaArticleRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> StartRealGugaArticleResponse:
    try:
        return await _build_real_article_once(request, current_user=current_user)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate real Guga article: {exc}",
        ) from exc


@router.post("/start-real-content-package", response_model=StartRealGugaContentPackageResponse)
async def start_real_guga_content_package(
    request: StartRealGugaContentPackageRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> StartRealGugaContentPackageResponse:
    try:
        return await _build_real_content_package_once(request, current_user=current_user)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to generate real Guga content package: {exc}",
        ) from exc


@router.post("/agent/brief", response_model=GugaAgentBriefResponse)
async def build_guga_agent_brief(
    request: GugaAgentBriefRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> GugaAgentBriefResponse:
    try:
        return await _build_agent_brief_once(request, current_user=current_user)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to build agent brief: {_redact_secretish(str(exc))}",
        ) from exc


@router.post("/artifact/revise", response_model=ReviseGugaArtifactResponse)
async def revise_guga_artifact(
    request: ReviseGugaArtifactRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> ReviseGugaArtifactResponse:
    return await _revise_artifact_with_agent(request, current_user=current_user)


@router.post("/cover/revise", response_model=ReviseGugaCoverResponse)
async def revise_guga_cover(
    request: ReviseGugaCoverRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> ReviseGugaCoverResponse:
    return await _revise_cover_with_agent(request, current_user=current_user)


@router.post("/start", response_model=StartGugaWorkflowResponse)
async def start_guga_workflow(
    request: StartGugaWorkflowRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> StartGugaWorkflowResponse:
    try:
        thread_id = f"{_thread_prefix(current_user)}{uuid.uuid4()}"
        graph = await get_compiled_guga_graph()
        config = {"configurable": {"thread_id": thread_id}}
        initial_state = initial_guga_state(
            topic_direction=request.topic_direction,
            user_id=str(current_user.id),
            thread_id=thread_id,
            use_knowledge=request.use_knowledge,
            selected_knowledge_hits=request.selected_knowledge_hits,
        )

        result = await graph.ainvoke(initial_state, config)
        state_snapshot = await graph.aget_state(config)
        interrupt_info = _extract_interrupt_info(state_snapshot)
        _remember_thread(current_user, thread_id)
        _persist_task_library_thread(current_user, thread_id, state_snapshot)

        return StartGugaWorkflowResponse(
            thread_id=thread_id,
            task_id=result.get("task_id", ""),
            status=result.get("status", "unknown"),
            topic_candidates=result.get("topic_candidates", []),
            message="咕嘎内容任务已启动，请选择一个选题继续",
            interrupt_info=interrupt_info,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"启动咕嘎工作流失败: {exc}",
        ) from exc


@router.get("/state/{thread_id}", response_model=GugaWorkflowStateResponse)
async def get_guga_workflow_state(
    thread_id: str,
    current_user: Any = Depends(get_guga_current_user),
) -> GugaWorkflowStateResponse:
    _ensure_thread_owner(thread_id, current_user)
    try:
        return await _state_response_for_thread(thread_id, current_user)
        graph = await get_compiled_guga_graph()
        config = {"configurable": {"thread_id": thread_id}}
        state_snapshot = await graph.aget_state(config)
        if state_snapshot is None or state_snapshot.values is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"未找到咕嘎工作流: {thread_id}")

        next_nodes = list(state_snapshot.next) if state_snapshot.next else []
        interrupt_info = _extract_interrupt_info(state_snapshot)
        is_completed = len(next_nodes) == 0 and not interrupt_info
        values = dict(state_snapshot.values)
        _remember_thread(current_user, thread_id)

        return GugaWorkflowStateResponse(
            thread_id=thread_id,
            task_id=values.get("task_id", ""),
            status=values.get("status", "unknown"),
            values=values,
            next_nodes=next_nodes,
            is_completed=is_completed,
            interrupt_info=interrupt_info,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"获取咕嘎工作流状态失败: {exc}",
        ) from exc


@router.put("/task/{thread_id}/metadata", response_model=GugaWorkflowStateResponse)
async def update_guga_workflow_metadata(
    thread_id: str,
    request: UpdateGugaWorkflowMetadataRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> GugaWorkflowStateResponse:
    patch: dict[str, Any] = {}
    action = "task_metadata_update"
    if request.title is not None:
        title = _clean_task_title(request.title)
        if not title:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="任务名称不能为空")
        patch["display_title"] = title
        action = "task_renamed"
    if request.archived is not None:
        patch["archived"] = bool(request.archived)
        patch["archived_at"] = _iso_now() if request.archived else ""
        action = "task_archived" if request.archived else "task_unarchived"
    if not patch:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="没有可更新的任务字段")
    return await _update_workflow_metadata(thread_id, current_user, patch, action=action)


@router.post("/task/{thread_id}/duplicate", response_model=GugaWorkflowStateResponse)
async def duplicate_guga_workflow_task(
    thread_id: str,
    request: DuplicateGugaWorkflowRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> GugaWorkflowStateResponse:
    return await _duplicate_workflow_state(thread_id, current_user, request.title)


@router.delete("/task/{thread_id}", response_model=GugaWorkflowStateResponse)
async def delete_guga_workflow_task(
    thread_id: str,
    current_user: Any = Depends(get_guga_current_user),
) -> GugaWorkflowStateResponse:
    return await _update_workflow_metadata(
        thread_id,
        current_user,
        {"deleted": True, "deleted_at": _iso_now()},
        action="task_soft_deleted",
    )


@router.post("/task/{thread_id}/export", response_model=GugaWorkflowExportResponse)
async def export_guga_workflow_task(
    thread_id: str,
    current_user: Any = Depends(get_guga_current_user),
) -> GugaWorkflowExportResponse:
    values = await _state_values_for_thread(thread_id, current_user)
    return _create_workflow_export_package(thread_id, current_user, values)


@router.get("/task-library/status", response_model=GugaTaskLibraryStatusResponse)
async def get_guga_task_library_status(
    current_user: Any = Depends(get_guga_current_user),
) -> GugaTaskLibraryStatusResponse:
    return _task_library_status(current_user)


@router.post("/task-library/backup", response_model=GugaTaskLibraryBackupResponse)
async def backup_guga_task_library(
    current_user: Any = Depends(get_guga_current_user),
) -> GugaTaskLibraryBackupResponse:
    return _backup_task_library_index()


@router.post("/demo/seed", response_model=GugaWorkflowStateResponse)
async def seed_guga_demo_workflow(
    request: SeedGugaDemoRequest | None = None,
    current_user: Any = Depends(get_guga_current_user),
) -> GugaWorkflowStateResponse:
    try:
        seed_request = request or SeedGugaDemoRequest()
        if not seed_request.force_new:
            latest = _GUGA_DEMO_LATEST_THREAD.get(str(current_user.id))
            if latest:
                try:
                    return await _state_response_for_thread(latest, current_user)
                except HTTPException:
                    pass
        return await _seed_demo_state(current_user)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"创建稳定演示任务失败: {exc}",
        ) from exc


@router.get("/demo/latest", response_model=GugaWorkflowStateResponse)
async def get_latest_guga_demo_workflow(
    current_user: Any = Depends(get_guga_current_user),
) -> GugaWorkflowStateResponse:
    _remember_persisted_threads(current_user)
    latest = _GUGA_DEMO_LATEST_THREAD.get(str(current_user.id))
    if latest:
        try:
            return await _state_response_for_thread(latest, current_user)
        except HTTPException:
            pass

    for thread_id in sorted(_GUGA_THREAD_INDEX.get(str(current_user.id), set()), reverse=True):
        if not thread_id.startswith(_thread_prefix(current_user)):
            continue
        try:
            response = await _state_response_for_thread(thread_id, current_user)
        except HTTPException:
            continue
        values = response.values or {}
        metadata = values.get("metadata") if isinstance(values.get("metadata"), dict) else {}
        if metadata.get("demo_mode") or str(values.get("task_id", "")).startswith(DEMO_TASK_PREFIX):
            _remember_demo_thread(current_user, thread_id)
            return response

    return await _seed_demo_state(current_user)


@router.get("/list", response_model=GugaWorkflowListResponse)
async def list_guga_workflows(
    include_deleted: bool = Query(default=False),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaWorkflowListResponse:
    try:
        graph = await get_compiled_guga_graph()
        items: list[GugaWorkflowListItem] = []
        persisted_threads = _remember_persisted_threads(current_user)
        thread_ids = set(_GUGA_THREAD_INDEX.get(str(current_user.id), set())) | persisted_threads
        for thread_id in sorted(thread_ids):
            if not thread_id.startswith(_thread_prefix(current_user)):
                continue
            config = {"configurable": {"thread_id": thread_id}}
            state_snapshot = await graph.aget_state(config)
            if state_snapshot is None or state_snapshot.values is None or not dict(state_snapshot.values):
                state_snapshot = _persisted_state_snapshot(thread_id, current_user)
            item = _summarize_state(thread_id, state_snapshot)
            if item is not None:
                if item.is_deleted and not include_deleted:
                    continue
                items.append(item)
        items.sort(key=lambda item: item.updated_at or item.created_at or item.thread_id, reverse=True)
        return GugaWorkflowListResponse(workflows=items, total=len(items))
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"列出咕嘎工作流失败: {exc}",
        ) from exc


@router.get("/providers/status", response_model=GugaProviderStatusResponse)
async def get_guga_provider_status(
    current_user: Any = Depends(get_guga_current_user),
) -> GugaProviderStatusResponse:
    service = GugaProviderSmokeTestService()
    return GugaProviderStatusResponse(**service.get_status())


@router.get("/providers/smoke-tests", response_model=GugaProviderSmokeTestListResponse)
async def list_guga_provider_smoke_tests(
    limit: int = Query(default=10, ge=1, le=50),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaProviderSmokeTestListResponse:
    service = GugaProviderSmokeTestService()
    results = service.list_results(limit=limit)
    return GugaProviderSmokeTestListResponse(results=results, total=len(results))


@router.post("/providers/smoke-test", response_model=GugaProviderSmokeTestResponse)
async def run_guga_provider_smoke_test(
    request: GugaProviderSmokeTestRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> GugaProviderSmokeTestResponse:
    service = GugaProviderSmokeTestService()
    try:
        result = await service.run_smoke_test(
            request.provider,
            confirm_cost=request.confirm_cost,
            actor=_actor_payload(current_user),
        )
    except ProviderSmokeTestConfirmationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return GugaProviderSmokeTestResponse(**result)


@router.get("/artifact", response_model=GugaArtifactResponse)
async def get_guga_artifact(
    ref: str = Query(..., min_length=1),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaArtifactResponse:
    return _build_artifact_response(ref)


@router.get("/artifact/history", response_model=GugaArtifactHistoryResponse)
async def list_guga_artifact_history(
    ref: str = Query(..., min_length=1),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaArtifactHistoryResponse:
    return _list_artifact_history(ref)


@router.get("/artifact/audit", response_model=GugaArtifactAuditResponse)
async def list_guga_artifact_audit(
    ref: str = Query(..., min_length=1),
    limit: int = Query(default=100, ge=1, le=300),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaArtifactAuditResponse:
    return _list_artifact_audit(ref, limit=limit)


@router.get("/artifact/claims", response_model=GugaResearchClaimsResponse)
async def list_guga_artifact_claims(
    ref: str = Query(..., min_length=1),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaResearchClaimsResponse:
    return _list_research_claims(ref)


@router.get("/artifact/diff-versions", response_model=GugaArtifactPairDiffResponse)
async def get_guga_artifact_version_diff(
    ref: str = Query(..., min_length=1),
    before_version: str = Query(..., min_length=1),
    after_version: str = Query(..., min_length=1),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaArtifactPairDiffResponse:
    return _diff_artifact_versions(ref, before_version, after_version)


@router.put("/artifact/version-label", response_model=LabelGugaArtifactVersionResponse)
async def label_guga_artifact_version(
    request: LabelGugaArtifactVersionRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> LabelGugaArtifactVersionResponse:
    return _label_artifact_version(request, current_user=current_user)


@router.put("/artifact/claim-review", response_model=UpdateGugaClaimReviewResponse)
async def update_guga_artifact_claim_review(
    request: UpdateGugaClaimReviewRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> UpdateGugaClaimReviewResponse:
    response = _update_research_claim_review(request, current_user=current_user)
    if request.thread_id:
        _ensure_thread_owner(request.thread_id, current_user)
        try:
            graph = await get_compiled_guga_graph()
            config = {"configurable": {"thread_id": request.thread_id}}
            state_snapshot = await graph.aget_state(config)
            values = dict(state_snapshot.values) if state_snapshot and state_snapshot.values else {}
            if values.get("research_bundle_ref") == request.ref:
                quality_summary = dict(values.get("quality_summary") or {})
                fact_summary = dict(quality_summary.get("fact_check_summary") or {})
                fact_summary.update(response.summary)
                quality_summary["fact_check_summary"] = fact_summary
                quality_summary["claims_to_verify_count"] = response.summary.get("needs_verification_count", 0)
                await graph.aupdate_state(config, {"quality_summary": quality_summary})
                _remember_thread(current_user, request.thread_id)
        except HTTPException:
            raise
        except Exception:
            # Claim review itself succeeded; state refresh can recover by reading the
            # research bundle artifact if the in-memory checkpointer is stale.
            pass
    return response


@router.get("/artifact/history/{version:path}", response_model=GugaArtifactResponse)
async def get_guga_artifact_history_version(
    version: str,
    ref: str = Query(..., min_length=1),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaArtifactResponse:
    return _build_history_artifact_response(ref, version)


@router.get("/artifact/diff", response_model=GugaArtifactDiffResponse)
async def get_guga_artifact_diff(
    ref: str = Query(..., min_length=1),
    version: str = Query(..., min_length=1),
    current_user: Any = Depends(get_guga_current_user),
) -> GugaArtifactDiffResponse:
    return _diff_artifact_history(ref, version)


@router.put("/artifact", response_model=UpdateGugaArtifactResponse)
async def update_guga_artifact(
    request: UpdateGugaArtifactRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> UpdateGugaArtifactResponse:
    return _update_artifact_content(request, current_user=current_user)


@router.post("/artifact/rollback", response_model=UpdateGugaArtifactResponse)
async def rollback_guga_artifact(
    request: RollbackGugaArtifactRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> UpdateGugaArtifactResponse:
    return _rollback_artifact_content(request, current_user=current_user)


@router.post("/rebuild-package/{thread_id}", response_model=RebuildGugaPackageResponse)
async def rebuild_guga_publish_package(
    thread_id: str,
    request: RebuildGugaPackageRequest | None = None,
    current_user: Any = Depends(get_guga_current_user),
) -> RebuildGugaPackageResponse:
    _ensure_thread_owner(thread_id, current_user)
    try:
        graph = await get_compiled_guga_graph()
        config = {"configurable": {"thread_id": thread_id}}
        state_snapshot = await graph.aget_state(config)
        if state_snapshot is None or state_snapshot.values is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"未找到咕嘎工作流: {thread_id}")

        values = dict(state_snapshot.values)
        required_refs = [
            "task_id",
            "article_ref",
            "quality_report_ref",
            "visual_plan_ref",
            "research_bundle_ref",
        ]
        missing = [key for key in required_refs if not values.get(key)]
        if missing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Cannot rebuild publish package; missing state values: {', '.join(missing)}",
            )

        service = GugaPublishPackageService()
        result = service.build_package(
            task_id=values.get("task_id", ""),
            selected_topic=values.get("selected_topic", {}),
            article_ref=values.get("article_ref", ""),
            platform_draft_refs=values.get("platform_draft_refs", {}),
            quality_report_ref=values.get("quality_report_ref", ""),
            visual_plan_ref=values.get("visual_plan_ref", ""),
            generated_assets=values.get("generated_assets", []),
            research_bundle_ref=values.get("research_bundle_ref", ""),
        )
        publish_targets = result.manifest.get("publish_targets", [])
        package_store = GugaArtifactStore()
        package_path, package_root = _resolve_artifact_path(result.publish_package_ref, package_store)
        package_version = _artifact_version(package_path)
        rebuild_request = request or RebuildGugaPackageRequest()
        actor = _actor_payload(current_user)
        if rebuild_request.version_label:
            _save_version_label(
                package_path,
                package_root,
                package_version,
                rebuild_request.version_label,
                note=rebuild_request.reason,
                actor=actor,
            )
        _append_audit_entry(
            path=package_path,
            root=package_root,
            operation_type="rebuild_package",
            actor=actor,
            reason=rebuild_request.reason,
            version_label=rebuild_request.version_label,
            new_version=package_version,
            related_refs=[
                values.get("article_ref", ""),
                *list((values.get("platform_draft_refs") or {}).values()),
                values.get("quality_report_ref", ""),
                values.get("visual_plan_ref", ""),
                values.get("research_bundle_ref", ""),
            ],
            metadata={"publish_targets": publish_targets},
        )
        update = {
            "publish_package_ref": result.publish_package_ref,
            "publish_targets": publish_targets,
            "pre_publish_gate": result.manifest.get("pre_publish_gate", {}),
            "status": "publish_package_rebuilt",
        }
        await graph.aupdate_state(config, update)
        _remember_thread(current_user, thread_id)
        _persist_task_library_state(current_user, thread_id, {**values, **update})

        return RebuildGugaPackageResponse(
            thread_id=thread_id,
            task_id=values.get("task_id", ""),
            publish_package_ref=result.publish_package_ref,
            publish_targets=publish_targets,
            status="publish_package_rebuilt",
            message="Publish package rebuilt locally without external model or platform calls.",
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"重建发布包失败: {exc}",
        ) from exc


@router.post("/resume/{thread_id}", response_model=ResumeGugaWorkflowResponse)
async def resume_guga_workflow(
    thread_id: str,
    request: ResumeGugaWorkflowRequest,
    current_user: Any = Depends(get_guga_current_user),
) -> ResumeGugaWorkflowResponse:
    _ensure_thread_owner(thread_id, current_user)
    if request.action == "select_topic" and not request.data.get("selected_topic_id"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="选择选题需要提供 selected_topic_id")

    try:
        graph = await get_compiled_guga_graph()
        config = {"configurable": {"thread_id": thread_id}}
        current_state = await graph.aget_state(config)
        if current_state is None or current_state.values is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"未找到咕嘎工作流: {thread_id}")
        current_values = dict(current_state.values)
        current_interrupt = _extract_interrupt_info(current_state)
        _ensure_publish_gate_allows_approve(
            request=request,
            values=current_values,
            interrupt_info=current_interrupt,
            current_user=current_user,
        )
        resume_value = _build_resume_value(request)
        resume_command = Command(resume=resume_value)
        await graph.ainvoke(resume_command, config)

        updated_state = await graph.aget_state(config)
        if updated_state is None or updated_state.values is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"未找到咕嘎工作流: {thread_id}")

        next_nodes = list(updated_state.next) if updated_state.next else []
        interrupt_info = _extract_interrupt_info(updated_state)
        is_completed = len(next_nodes) == 0 and not interrupt_info
        values = dict(updated_state.values)
        _remember_thread(current_user, thread_id)
        _persist_task_library_thread(current_user, thread_id, updated_state)

        return ResumeGugaWorkflowResponse(
            thread_id=thread_id,
            task_id=values.get("task_id", ""),
            status=values.get("status", "unknown"),
            message=_resume_message(request.action, is_completed, interrupt_info),
            next_nodes=next_nodes,
            is_completed=is_completed,
            selected_topic=values.get("selected_topic", {}),
            research_bundle_ref=values.get("research_bundle_ref", ""),
            article_ref=values.get("article_ref", ""),
            platform_draft_refs=values.get("platform_draft_refs", {}),
            quality_report_ref=values.get("quality_report_ref", ""),
            quality_summary=values.get("quality_summary", {}),
            visual_plan_ref=values.get("visual_plan_ref", ""),
            generated_assets=values.get("generated_assets", []),
            publish_package_ref=values.get("publish_package_ref", ""),
            publish_targets=values.get("publish_targets", []),
            pre_publish_gate=values.get("pre_publish_gate", {}),
            review_decision=values.get("review_decision", {}),
            interrupt_info=interrupt_info,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"恢复咕嘎工作流失败: {exc}",
        ) from exc


def _build_resume_value(request: ResumeGugaWorkflowRequest) -> dict[str, Any]:
    if request.action == "select_topic":
        return {"selected_topic_id": request.data["selected_topic_id"]}
    return {
        "action": request.action,
        "feedback": request.data.get("feedback", ""),
    }


def _resume_message(action: str, is_completed: bool, interrupt_info: dict[str, Any] | None) -> str:
    if action == "select_topic" and interrupt_info:
        return "选题已确认，主稿和质量报告已生成，请继续审稿"
    if action == "approve" and interrupt_info:
        return "内容已通过，视觉计划和发布包已生成，请最终审核"
    if action in {"approve", "request_changes", "reject"} and is_completed:
        return "内容审稿决策已保存"
    return "操作成功"
