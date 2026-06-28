"""Customer-configurable Agent settings API for Guga Content OS."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Path, Query, status
from pydantic import BaseModel, Field

from app.guga.agent_config import (
    DEFAULT_AGENT_ID,
    AgentConfigError,
    apply_agent_preset,
    get_agent_config,
    list_agent_presets,
    reset_agent_config,
    save_agent_config,
)

router = APIRouter(prefix="/guga-agent-config", tags=["GugaAgentConfig"])


class KnowledgePolicyModel(BaseModel):
    mode: str = Field(default="manual_select")
    min_hits: int = Field(default=1, ge=0)
    preferred_categories: list[str] = Field(default_factory=list)


class VisualRulesModel(BaseModel):
    style_tags: list[str] | str | None = None
    elements: list[str] | str | None = None
    cover_text_rules: list[str] | str | None = None
    negative_rules: list[str] | str | None = None
    prompt_extra: Optional[str] = None


class AgentConfigRequest(BaseModel):
    name: Optional[str] = None
    agent_type: Optional[str] = None
    industry: Optional[str] = None
    preset_id: Optional[str] = None
    preset_name: Optional[str] = None
    role_prompt: Optional[str] = None
    style_tags: list[str] | str | None = None
    output_rules: list[str] | str | None = None
    forbidden_words: list[str] | str | None = None
    output_format: Optional[str] = None
    text_prompt: Optional[str] = None
    cover_prompt: Optional[str] = None
    knowledge_policy: Optional[KnowledgePolicyModel | dict[str, Any]] = None
    visual_rules: Optional[VisualRulesModel | dict[str, Any]] = None


class AgentConfigResponse(BaseModel):
    agent_id: str
    workspace_id: str
    preset_id: str = ""
    preset_name: str = ""
    name: str
    agent_type: str
    industry: str
    role_prompt: str
    style_tags: list[str]
    output_rules: list[str]
    forbidden_words: list[str]
    output_format: str
    text_prompt: str = ""
    cover_prompt: str = ""
    knowledge_policy: dict[str, Any]
    visual_rules: dict[str, Any]
    version: int
    updated_at: str


class AgentPresetSummary(BaseModel):
    preset_id: str
    preset_name: str
    name: str
    agent_type: str
    industry: str
    description: str
    text_prompt: str = ""
    cover_prompt: str = ""


class AgentPresetListResponse(BaseModel):
    presets: list[AgentPresetSummary]


@router.get(
    "/presets",
    response_model=AgentPresetListResponse,
    summary="列出内置 Agent 角色方案",
)
async def get_presets() -> AgentPresetListResponse:
    return AgentPresetListResponse(presets=list_agent_presets())


@router.post(
    "/{agent_id}/apply-preset/{preset_id}",
    response_model=AgentConfigResponse,
    summary="应用内置 Agent 角色方案",
)
async def apply_preset(
    agent_id: str = Path(..., description="Agent ID"),
    preset_id: str = Path(..., description="Preset ID"),
    workspace_id: Optional[str] = Query(default=None, description="workspace ID，默认 default"),
) -> AgentConfigResponse:
    try:
        return AgentConfigResponse(
            **apply_agent_preset(agent_id=agent_id, preset_id=preset_id, workspace_id=workspace_id)
        )
    except AgentConfigError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))


@router.get(
    "/{agent_id}",
    response_model=AgentConfigResponse,
    summary="获取指定 Agent 的客户配置",
)
async def get_config(
    agent_id: str = Path(..., description="Agent ID"),
    workspace_id: Optional[str] = Query(default=None, description="workspace ID，默认 default"),
) -> AgentConfigResponse:
    try:
        return AgentConfigResponse(**get_agent_config(agent_id=agent_id, workspace_id=workspace_id))
    except AgentConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.put(
    "/{agent_id}",
    response_model=AgentConfigResponse,
    summary="保存指定 Agent 的客户配置",
)
async def put_config(
    request: AgentConfigRequest,
    agent_id: str = Path(..., description="Agent ID"),
    workspace_id: Optional[str] = Query(default=None, description="workspace ID，默认 default"),
) -> AgentConfigResponse:
    payload = request.model_dump(exclude_unset=True)
    if isinstance(payload.get("knowledge_policy"), BaseModel):
        payload["knowledge_policy"] = payload["knowledge_policy"].model_dump()
    if isinstance(payload.get("visual_rules"), BaseModel):
        payload["visual_rules"] = payload["visual_rules"].model_dump()
    try:
        return AgentConfigResponse(
            **save_agent_config(agent_id=agent_id, payload=payload, workspace_id=workspace_id)
        )
    except AgentConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


@router.post(
    "/{agent_id}/reset",
    response_model=AgentConfigResponse,
    summary="恢复指定 Agent 的默认配置",
)
async def reset_config(
    agent_id: str = Path(..., description="Agent ID"),
    workspace_id: Optional[str] = Query(default=None, description="workspace ID，默认 default"),
) -> AgentConfigResponse:
    try:
        return AgentConfigResponse(**reset_agent_config(agent_id=agent_id, workspace_id=workspace_id))
    except AgentConfigError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
