"""MVP LangGraph workflow for Guga Content OS.

This graph is intentionally additive. It does not replace the existing
``app.graph.workflow`` entrypoint yet. The current MVP runs only the safe,
non-network part of the Guga flow:

load account rules -> generate scored topic cards -> human topic interrupt ->
create a research bundle artifact placeholder -> staged writing -> quality gates ->
human content review interrupt -> visual generation -> publish package ->
final publish package review interrupt -> END
"""
from __future__ import annotations

import uuid
from typing import Any, Literal

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from app.core.config import settings
from app.guga.account_loader import load_guga_account_rules
from app.guga.agent_config import DEFAULT_AGENT_ID, get_agent_config
from app.guga.agent_optimization import agent_optimization_for
from app.guga.artifacts import GugaArtifactStore
from app.guga.publish_package import GugaPublishPackageService
from app.guga.quality_service import GugaQualityService
from app.guga.research_service import build_research_bundle
from app.guga.knowledge_retrieval import knowledge_retrieval as _knowledge_retrieval_singleton
from app.guga.topic_service import GugaTopicService
from app.guga.visual_service import GugaVisualService
from app.guga.writer_service import DEFAULT_PLATFORMS, GugaWriterService
from app.graph.guga_state import ContentState, INITIAL_CONTENT_STATE
from app.graph.utils import get_checkpointer


async def load_account_context_node(state: ContentState) -> dict[str, Any]:
    rules = load_guga_account_rules()
    return {
        "account_id": "guga-ai-lab",
        "status": "account_context_loaded",
        "errors": state.get("errors", []),
        "selected_topic": state.get("selected_topic", {}),
        "content_pillar": state.get("content_pillar", ""),
        "topic_candidates": state.get("topic_candidates", []),
        "publish_targets": state.get("publish_targets", []),
        "claims_to_verify": state.get("claims_to_verify", []),
        "generated_assets": state.get("generated_assets", []),
        "token_usage": state.get("token_usage", {}),
        "retry_counts": state.get("retry_counts", {}),
        "node_metrics": state.get("node_metrics", []),
        "platform_draft_refs": state.get("platform_draft_refs", {}),
        "publish_results": state.get("publish_results", {}),
        "account_context": {
            "brand_name": rules.brand_name,
            "account_dir": str(rules.account_dir),
            "persona_reference_path": rules.persona_reference_path,
        },
    }


async def generate_topic_candidates_node(state: ContentState) -> dict[str, Any]:
    rules = load_guga_account_rules()
    service = GugaTopicService(rules)
    candidates = service.generate_candidates(state.get("topic_direction", ""))
    return {
        "topic_candidates": candidates,
        "status": "topic_candidates_ready",
    }


async def human_select_topic_node(state: ContentState) -> Command[Literal["build_research_bundle"]]:
    candidates = state.get("topic_candidates", [])
    user_input = interrupt(
        {
            "message": "请选择一个咕嘎选题",
            "action_required": "select_guga_topic",
            "topic_candidates": candidates,
        }
    )

    selected_id = ""
    if isinstance(user_input, dict):
        selected_id = str(user_input.get("selected_topic_id") or "")
    selected = next((item for item in candidates if item.get("id") == selected_id), None)
    if selected is None and candidates:
        selected = candidates[0]

    return Command(
        update={
            "selected_topic": selected or {},
            "content_pillar": (selected or {}).get("pillar_id", ""),
            "status": "topic_selected",
        },
        goto="build_research_bundle",
    )


async def build_research_bundle_node(state: ContentState) -> dict[str, Any]:
    task_id = state.get("task_id") or str(uuid.uuid4())
    selected = state.get("selected_topic", {})
    store = GugaArtifactStore()
    research_bundle = build_research_bundle(
        state.get("topic_direction", ""),
        selected_topic=selected,
        knowledge_retrieval=_knowledge_retrieval_singleton,
        use_knowledge=state.get("use_knowledge"),
        selected_knowledge_hits=state.get("selected_knowledge_hits"),
    )
    artifact = store.write_json(
        task_id=task_id,
        kind="research_bundle",
        data=research_bundle,
        metadata={"selected_topic_id": selected.get("id")},
    )
    return {
        "task_id": task_id,
        "research_bundle_ref": artifact.ref,
        "status": "research_bundle_ready",
    }


async def run_staged_writing_node(state: ContentState) -> dict[str, Any]:
    rules = load_guga_account_rules()
    store = GugaArtifactStore()
    workspace_id = state.get("workspace_id")
    agent_config = get_agent_config(DEFAULT_AGENT_ID, workspace_id)
    optimization_overrides = agent_optimization_for(workspace_id).get_active_overrides_for()
    service = GugaWriterService(
        rules,
        artifact_store=store,
        agent_config=agent_config,
        optimization_overrides=optimization_overrides,
    )
    result = await service.run_staged_writing(
        task_id=state.get("task_id") or str(uuid.uuid4()),
        selected_topic=state.get("selected_topic", {}),
        research_bundle_ref=state.get("research_bundle_ref", ""),
        platforms=DEFAULT_PLATFORMS,
        max_real_writes=1 if settings.guga_workflow_real_provider_enabled else 0,
    )
    errors = [*state.get("errors", []), *result.errors]
    if not result.provider_configured:
        errors.append(
            {
                "stage": "writing",
                "level": "info",
                "error": "Guga Claude writer provider is not configured; placeholder drafts were generated.",
            }
        )
    token_usage = {**state.get("token_usage", {}), **result.token_usage}
    provider_status = {
        **state.get("provider_status", {}),
        "writer": result.provider_status,
    }
    return {
        "article_ref": result.article_ref,
        "platform_draft_refs": result.platform_draft_refs,
        "claims_to_verify": result.claims_to_verify,
        "token_usage": token_usage,
        "provider_status": provider_status,
        "errors": errors,
        "status": "staged_writing_completed",
    }


async def run_quality_gates_node(state: ContentState) -> dict[str, Any]:
    rules = load_guga_account_rules()
    store = GugaArtifactStore()
    service = GugaQualityService(rules, artifact_store=store)
    article = store.read_text(state.get("article_ref", ""))
    result = service.check_article(
        article=article,
        selected_topic=state.get("selected_topic", {}),
        claims_to_verify=state.get("claims_to_verify", []),
        research_bundle_ref=state.get("research_bundle_ref", ""),
    )
    report_ref = service.write_report(
        task_id=state.get("task_id") or str(uuid.uuid4()),
        result=result,
        selected_topic=state.get("selected_topic", {}),
    )
    return {
        "quality_report_ref": report_ref,
        "quality_summary": result.summary,
        "status": f"quality_{result.status.lower()}",
    }


async def human_review_content_node(state: ContentState) -> Command[Literal["run_visual_generation", "__end__"]]:
    user_input = interrupt(
        {
            "message": "请审核咕嘎主稿和质量报告",
            "action_required": "review_guga_content",
            "article_ref": state.get("article_ref", ""),
            "platform_draft_refs": state.get("platform_draft_refs", {}),
            "quality_report_ref": state.get("quality_report_ref", ""),
            "quality_summary": state.get("quality_summary", {}),
            "options": ["approve", "request_changes", "reject"],
        }
    )
    if isinstance(user_input, dict):
        decision = {
            "action": user_input.get("action", "request_changes"),
            "feedback": user_input.get("feedback", ""),
        }
    else:
        decision = {"action": "request_changes", "feedback": ""}

    goto = "run_visual_generation" if decision["action"] == "approve" else END
    return Command(
        update={
            "review_decision": decision,
            "status": f"content_review_{decision['action']}",
        },
        goto=goto,
    )


async def run_visual_generation_node(state: ContentState) -> dict[str, Any]:
    rules = load_guga_account_rules()
    store = GugaArtifactStore()
    workspace_id = state.get("workspace_id")
    agent_config = get_agent_config(DEFAULT_AGENT_ID, workspace_id)
    service = GugaVisualService(rules, artifact_store=store, agent_config=agent_config)
    targets = state.get("publish_targets") or list(state.get("platform_draft_refs", {}).keys()) or DEFAULT_PLATFORMS
    article_text = ""
    article_read_errors: list[dict[str, Any]] = []
    article_ref = state.get("article_ref", "")
    if article_ref:
        try:
            article_text = store.read_text(article_ref)
        except Exception as exc:
            article_read_errors.append(
                {
                    "stage": "visual_generation",
                    "level": "warning",
                    "error": f"Could not load article text for cover prompt context: {exc}",
                }
            )
    result = await service.create_visuals(
        task_id=state.get("task_id") or str(uuid.uuid4()),
        selected_topic=state.get("selected_topic", {}),
        platforms=targets,
        generate_images=settings.guga_workflow_real_provider_enabled,
        max_real_images=1 if settings.guga_workflow_real_provider_enabled else 0,
        real_image_platforms=["xiaohongshu"],
        article_text=article_text,
        source_material=state.get("topic_direction", ""),
    )
    errors = [*state.get("errors", []), *article_read_errors, *result.errors]
    if not result.provider_configured:
        errors.append(
            {
                "stage": "visual_generation",
                "level": "info",
                "error": "Guga image provider is not configured; visual plan was generated without images.",
            }
        )
    provider_status = {
        **state.get("provider_status", {}),
        "image": result.provider_status,
    }
    return {
        "visual_plan_ref": result.visual_plan_ref,
        "generated_assets": result.generated_assets,
        "provider_status": provider_status,
        "errors": errors,
        "status": "visual_generation_completed",
    }


async def build_publish_package_node(state: ContentState) -> dict[str, Any]:
    service = GugaPublishPackageService()
    result = service.build_package(
        task_id=state.get("task_id") or str(uuid.uuid4()),
        selected_topic=state.get("selected_topic", {}),
        article_ref=state.get("article_ref", ""),
        platform_draft_refs=state.get("platform_draft_refs", {}),
        quality_report_ref=state.get("quality_report_ref", ""),
        visual_plan_ref=state.get("visual_plan_ref", ""),
        generated_assets=state.get("generated_assets", []),
        research_bundle_ref=state.get("research_bundle_ref", ""),
    )
    return {
        "publish_package_ref": result.publish_package_ref,
        "publish_targets": result.manifest.get("publish_targets", []),
        "pre_publish_gate": result.manifest.get("pre_publish_gate", {}),
        "status": "publish_package_ready_for_review",
    }


async def human_review_publish_package_node(state: ContentState) -> Command[Literal["__end__"]]:
    user_input = interrupt(
        {
            "message": "请最终审核发布包",
            "action_required": "review_guga_publish_package",
            "publish_package_ref": state.get("publish_package_ref", ""),
            "pre_publish_gate": state.get("pre_publish_gate", {}),
            "generated_assets": state.get("generated_assets", []),
            "publish_targets": state.get("publish_targets", []),
            "options": ["approve", "request_changes", "reject"],
        }
    )
    if isinstance(user_input, dict):
        decision = {
            "action": user_input.get("action", "request_changes"),
            "feedback": user_input.get("feedback", ""),
        }
    else:
        decision = {"action": "request_changes", "feedback": ""}

    return Command(
        update={
            "review_decision": {
                **state.get("review_decision", {}),
                "publish_package": decision,
            },
            "status": f"publish_package_review_{decision['action']}",
        },
        goto=END,
    )


def route_after_content_review(state: ContentState) -> str:
    decision = state.get("review_decision", {})
    return "run_visual_generation" if decision.get("action") == "approve" else END


def build_guga_workflow_graph() -> StateGraph:
    workflow = StateGraph(ContentState)
    workflow.add_node("load_account_context", load_account_context_node)
    workflow.add_node("generate_topic_candidates", generate_topic_candidates_node)
    workflow.add_node("human_select_topic", human_select_topic_node)
    workflow.add_node("build_research_bundle", build_research_bundle_node)
    workflow.add_node("run_staged_writing", run_staged_writing_node)
    workflow.add_node("run_quality_gates", run_quality_gates_node)
    workflow.add_node("human_review_content", human_review_content_node)
    workflow.add_node("run_visual_generation", run_visual_generation_node)
    workflow.add_node("build_publish_package", build_publish_package_node)
    workflow.add_node("human_review_publish_package", human_review_publish_package_node)

    workflow.add_edge(START, "load_account_context")
    workflow.add_edge("load_account_context", "generate_topic_candidates")
    workflow.add_edge("generate_topic_candidates", "human_select_topic")
    workflow.add_edge("build_research_bundle", "run_staged_writing")
    workflow.add_edge("run_staged_writing", "run_quality_gates")
    workflow.add_edge("run_quality_gates", "human_review_content")
    workflow.add_edge("run_visual_generation", "build_publish_package")
    workflow.add_edge("build_publish_package", "human_review_publish_package")
    return workflow


async def get_compiled_guga_graph():
    checkpointer = await get_checkpointer()
    return build_guga_workflow_graph().compile(checkpointer=checkpointer)


def initial_guga_state(
    *,
    topic_direction: str,
    user_id: str = "",
    thread_id: str = "",
    use_knowledge: bool | None = None,
    selected_knowledge_hits: list[dict[str, Any]] | None = None,
) -> ContentState:
    state: ContentState = {
        **INITIAL_CONTENT_STATE,
        "task_id": str(uuid.uuid4()),
        "user_id": user_id,
        "thread_id": thread_id,
        "topic_direction": topic_direction,
        "status": "started",
    }
    # Task package 10: only set when explicitly provided so old callers stay compatible
    if use_knowledge is not None:
        state["use_knowledge"] = use_knowledge
    if selected_knowledge_hits is not None:
        state["selected_knowledge_hits"] = selected_knowledge_hits
    return state
