"""State schema for the Guga Content OS workflow.

This state is intentionally separate from the existing ``AgentState``. Large
articles, research bundles, raw source dumps, images, and publish packages should
be stored as artifact refs instead of being embedded in LangGraph checkpoints.
"""
from __future__ import annotations

from typing import Any, Literal, TypedDict

from app.graph.state import NodeMetric


class TopicCandidate(TypedDict, total=False):
    id: str
    title: str
    angle: str
    pillar_id: str
    pillar_name: str
    truth_label: str
    score: int
    score_breakdown: dict[str, int]
    decision: str
    reasons: list[str]
    risks: list[str]
    suggested_platforms: list[str]
    content_type: str


class ArtifactRef(TypedDict, total=False):
    ref: str
    path: str
    kind: str
    version: int
    mime_type: str
    metadata: dict[str, Any]


class ContentState(TypedDict, total=False):
    task_id: str
    user_id: str
    account_id: str
    thread_id: str

    topic_direction: str
    topic_candidates: list[TopicCandidate]
    selected_topic: TopicCandidate
    content_pillar: str

    research_bundle_ref: str
    article_ref: str
    platform_draft_refs: dict[str, str]
    quality_report_ref: str
    quality_summary: dict[str, Any]
    claims_to_verify: list[dict[str, Any]]
    review_decision: dict[str, Any]

    visual_plan_ref: str
    generated_assets: list[dict[str, Any]]
    publish_package_ref: str
    publish_targets: list[str]
    publish_results: dict[str, dict[str, Any]]
    pre_publish_gate: dict[str, Any]
    provider_status: dict[str, Any]

    token_usage: dict[str, int]
    retry_counts: dict[str, int]
    errors: list[dict[str, Any]]
    node_metrics: list[NodeMetric]
    metadata: dict[str, Any]
    status: str

    # Task package 10: user-selected knowledge hits
    use_knowledge: bool
    selected_knowledge_hits: list[dict[str, Any]]


INITIAL_CONTENT_STATE: ContentState = {
    "task_id": "",
    "user_id": "",
    "account_id": "guga-ai-lab",
    "thread_id": "",
    "topic_direction": "",
    "topic_candidates": [],
    "platform_draft_refs": {},
    "claims_to_verify": [],
    "generated_assets": [],
    "publish_targets": [],
    "publish_results": {},
    "pre_publish_gate": {},
    "provider_status": {},
    "token_usage": {},
    "retry_counts": {},
    "errors": [],
    "node_metrics": [],
    "metadata": {},
    "status": "initialized",
}


ReviewDecision = Literal["approve", "request_changes", "reject"]
