"""
Agent 优化层 API 路由（任务包 17）。
基于员工使用记录自动生成优化建议，管理员审核确认后应用到 prompt 和检索策略。

端点：
  POST   /agent-optimizations/generate          自动生成优化建议
  GET    /agent-optimizations                   列出建议（可过滤）
  GET    /agent-optimizations/stats             统计摘要
  GET    /agent-optimizations/{id}              查询单条建议
  POST   /agent-optimizations/{id}/review       审核建议（approved/rejected）
  POST   /agent-optimizations/{id}/apply        应用已批准的建议（自动生成 override）
  POST   /agent-optimizations/{id}/revert       回滚已应用的建议（停用 override）
  DELETE /agent-optimizations/{id}              删除建议（仅 pending/rejected）
  GET    /agent-optimizations/applied-changes   已应用变更日志
  GET    /agent-optimizations/active-overrides  当前生效的 override 列表
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Path, Query, status
from pydantic import BaseModel, Field

from app.guga.agent_optimization import (
    ALL_STATUSES,
    PRIORITY_LEVELS,
    SUGGESTION_TYPES,
    AgentOptimizationError,
    agent_optimization_for,
)

router = APIRouter(prefix="/agent-optimizations", tags=["AgentOptimization"])


def _resolve_opt(workspace_id: str | None):
    """返回指定 workspace 的优化管理器。"""
    return agent_optimization_for(workspace_id)


# ========== 请求/响应模型 ==========

class ReviewSuggestionRequest(BaseModel):
    decision: str = Field(..., description="审核决定：approved 或 rejected")
    admin_note: Optional[str] = Field(default=None, max_length=500, description="管理员备注")


class ApplySuggestionRequest(BaseModel):
    applied_config: Optional[dict[str, Any]] = Field(
        default=None, description="应用时保存的配置快照（如修改后的 prompt 文本、检索参数等）。"
        "留空则根据建议类型自动构建 override 配置。"
    )


class RevertSuggestionRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500, description="回滚原因")


class SuggestionItem(BaseModel):
    suggestion_id: str
    type: str
    title: str
    description: str
    evidence: dict[str, Any]
    target_employee: Optional[str] = None
    priority: str
    status: str
    admin_note: Optional[str] = None
    created_at: str
    reviewed_at: Optional[str] = None
    applied_at: Optional[str] = None
    applied_config: Optional[dict[str, Any]] = None
    reverted_at: Optional[str] = None
    revert_reason: Optional[str] = None


class AppliedChangeItem(BaseModel):
    change_id: str
    suggestion_id: str
    type: str
    title: Optional[str] = None
    applied_config: Optional[dict[str, Any]] = None
    applied_at: Optional[str] = None
    override_id: Optional[str] = None
    revert_reason: Optional[str] = None
    reverted_at: Optional[str] = None


class OverrideItem(BaseModel):
    override_id: str
    suggestion_id: str
    type: str
    target_employee: Optional[str] = None
    config: dict[str, Any]
    applied_at: str
    active: bool
    reverted_at: Optional[str] = None
    revert_reason: Optional[str] = None


class OptimizationStatsItem(BaseModel):
    total_suggestions: int = 0
    total_applied_changes: int = 0
    by_status: dict[str, int] = Field(default_factory=dict)
    by_type: dict[str, int] = Field(default_factory=dict)
    by_priority: dict[str, int] = Field(default_factory=dict)


class DeleteSuggestionResponse(BaseModel):
    deleted: bool
    suggestion_id: str


class GenerateResponse(BaseModel):
    generated: list[SuggestionItem] = Field(default_factory=list)
    count: int = 0


# ========== 端点 ==========

@router.post(
    "/generate",
    response_model=GenerateResponse,
    summary="分析使用记录，自动生成 Agent 优化建议",
)
async def generate_suggestions(
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> GenerateResponse:
    opt = _resolve_opt(workspace_id)
    try:
        created = opt.generate_suggestions()
    except AgentOptimizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return GenerateResponse(
        generated=[SuggestionItem(**s) for s in created],
        count=len(created),
    )


@router.get(
    "",
    response_model=list[SuggestionItem],
    summary="列出优化建议，可按状态/类型/员工/优先级过滤",
)
async def list_suggestions(
    status_filter: Optional[str] = Query(default=None, alias="status", description="按状态过滤"),
    suggestion_type: Optional[str] = Query(default=None, alias="type", description="按建议类型过滤"),
    target_employee: Optional[str] = Query(default=None, description="按目标员工 ID 过滤"),
    priority: Optional[str] = Query(default=None, description="按优先级过滤"),
    limit: Optional[int] = Query(default=None, ge=1, description="返回条数上限"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> list[SuggestionItem]:
    opt = _resolve_opt(workspace_id)
    suggestions = opt.list_suggestions(
        status=status_filter,
        suggestion_type=suggestion_type,
        target_employee=target_employee,
        priority=priority,
        limit=limit,
    )
    return [SuggestionItem(**s) for s in suggestions]


@router.get(
    "/stats",
    response_model=OptimizationStatsItem,
    summary="优化建议统计摘要",
)
async def get_optimization_stats(
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> OptimizationStatsItem:
    opt = _resolve_opt(workspace_id)
    stats = opt.get_stats()
    return OptimizationStatsItem(**stats)


@router.get(
    "/applied-changes",
    response_model=list[AppliedChangeItem],
    summary="已应用变更日志",
)
async def list_applied_changes(
    limit: Optional[int] = Query(default=None, ge=1, description="返回条数上限"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> list[AppliedChangeItem]:
    opt = _resolve_opt(workspace_id)
    changes = opt.list_applied_changes(limit=limit)
    return [AppliedChangeItem(**c) for c in changes]


@router.get(
    "/active-overrides",
    response_model=list[OverrideItem],
    summary="列出当前生效的 override（可按员工过滤）",
)
async def list_active_overrides(
    target_employee: Optional[str] = Query(default=None, description="按目标员工 ID 过滤"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> list[OverrideItem]:
    opt = _resolve_opt(workspace_id)
    overrides = opt.list_active_overrides(target_employee=target_employee)
    return [OverrideItem(**ov) for ov in overrides]


@router.get(
    "/{suggestion_id}",
    response_model=SuggestionItem,
    summary="查询单条优化建议",
)
async def get_suggestion(
    suggestion_id: str = Path(..., description="建议 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> SuggestionItem:
    opt = _resolve_opt(workspace_id)
    suggestion = opt.get_suggestion(suggestion_id)
    if not suggestion:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"suggestion {suggestion_id} not found",
        )
    return SuggestionItem(**suggestion)


@router.post(
    "/{suggestion_id}/review",
    response_model=SuggestionItem,
    summary="管理员审核建议（approved/rejected）",
)
async def review_suggestion(
    request: ReviewSuggestionRequest,
    suggestion_id: str = Path(..., description="建议 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> SuggestionItem:
    opt = _resolve_opt(workspace_id)
    try:
        suggestion = opt.review_suggestion(
            suggestion_id=suggestion_id,
            decision=request.decision,
            admin_note=request.admin_note,
        )
    except AgentOptimizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return SuggestionItem(**suggestion)


@router.post(
    "/{suggestion_id}/apply",
    response_model=SuggestionItem,
    summary="应用已批准的建议，记录变更日志",
)
async def apply_suggestion(
    request: ApplySuggestionRequest,
    suggestion_id: str = Path(..., description="建议 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> SuggestionItem:
    opt = _resolve_opt(workspace_id)
    try:
        suggestion = opt.apply_suggestion(
            suggestion_id=suggestion_id,
            applied_config=request.applied_config,
        )
    except AgentOptimizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return SuggestionItem(**suggestion)


@router.post(
    "/{suggestion_id}/revert",
    response_model=SuggestionItem,
    summary="回滚已应用的建议，停用对应 override",
)
async def revert_suggestion(
    request: RevertSuggestionRequest,
    suggestion_id: str = Path(..., description="建议 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> SuggestionItem:
    opt = _resolve_opt(workspace_id)
    try:
        suggestion = opt.revert_suggestion(
            suggestion_id=suggestion_id,
            reason=request.reason or "",
        )
    except AgentOptimizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    return SuggestionItem(**suggestion)


@router.delete(
    "/{suggestion_id}",
    response_model=DeleteSuggestionResponse,
    summary="删除建议（仅允许删除 pending 或 rejected 状态）",
)
async def delete_suggestion(
    suggestion_id: str = Path(..., description="建议 ID"),
    workspace_id: Optional[str] = Query(default=None, description="工作空间 ID，不传则使用默认知识库"),
) -> DeleteSuggestionResponse:
    opt = _resolve_opt(workspace_id)
    try:
        deleted = opt.delete_suggestion(suggestion_id)
    except AgentOptimizationError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"suggestion {suggestion_id} not found",
        )
    return DeleteSuggestionResponse(deleted=True, suggestion_id=suggestion_id)
