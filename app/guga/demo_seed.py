"""Deterministic demo seed package for Guga Content OS."""
from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from app.guga.artifacts import GugaArtifactStore
from app.guga.pre_publish_gate import summarize_pre_publish_gate
from app.guga.publish_package import GugaPublishPackageService
from app.guga.research_service import build_fact_review_summary, normalize_research_bundle
from app.guga.writer_service import DEFAULT_PLATFORMS


DEMO_TASK_PREFIX = "demo_content_ops"
DEMO_TOPIC_INPUT = """根据以下资料，做一套适合面试演示的 AI 自媒体运营工作台内容包。

来源：团队复盘片段
很多内容团队以为有一个更长的 prompt 就够了，但真正的问题是流程不稳定：资料没有整理，事实点没有人工确认，版本修改没有审计，最后发布前也没有明确闸门。

来源：产品设计备忘
AI 自媒体运营工作台应该先整理资料，再拆出事实点，并把每条事实的人工状态保存下来。系统不应该声称自动判断真假，而应该在发布前提醒哪些事实待确认、哪些有争议、哪些已经移除。

来源：演示约束
本地演示不接真实 Claude/Sonnet，不接图片生成 key，不接小红书、公众号、抖音或 X/Twitter 真实发布。演示只生成本地 publish package。"""


@dataclass
class DemoSeedResult:
    thread_id: str
    state: dict[str, Any]
    message: str


class GugaDemoSeedService:
    """Creates a local deterministic demo without network or provider calls."""

    def __init__(self, *, artifact_store: GugaArtifactStore | None = None):
        self.store = artifact_store or GugaArtifactStore()

    def create_demo(self, *, user_id: str, thread_id: str | None = None) -> DemoSeedResult:
        now = datetime.now(timezone.utc)
        task_id = f"{DEMO_TASK_PREFIX}_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}"
        thread_id = thread_id or f"guga_{user_id}_{uuid.uuid4()}"
        topic_candidates = self._topic_candidates()
        selected_topic = topic_candidates[0]

        research_bundle = self._research_bundle(selected_topic)
        research_ref = self.store.write_json(
            task_id=task_id,
            kind="research_bundle",
            data=research_bundle,
            metadata={"demo_mode": True, "demo_artifact": "research_bundle"},
        ).ref

        article_ref = self.store.write_markdown(
            task_id=task_id,
            kind="sonnet_final_article",
            content=self._article(),
            version=12,
            metadata={"demo_mode": True, "stage": "demo_article", "provider_configured": False},
        ).ref

        platform_draft_refs = {
            platform: self.store.write_markdown(
                task_id=task_id,
                kind=f"sonnet_{platform}_draft",
                content=self._platform_draft(platform),
                version=13 + index,
                metadata={"demo_mode": True, "stage": "demo_platform_draft", "platform": platform},
            ).ref
            for index, platform in enumerate(DEFAULT_PLATFORMS)
        }

        fact_summary = build_fact_review_summary(normalize_research_bundle(research_bundle))
        quality_summary = self._quality_summary(fact_summary)
        quality_ref = self.store.write_markdown(
            task_id=task_id,
            kind="quality_report",
            content=self._quality_report(selected_topic, quality_summary),
            metadata={"demo_mode": True, "status": quality_summary["status"]},
        ).ref

        visual_payload = self._visual_plan(selected_topic)
        visual_ref = self.store.write_json(
            task_id=task_id,
            kind="visual_plan",
            data=visual_payload,
            metadata={"demo_mode": True, "platforms": DEFAULT_PLATFORMS},
        ).ref
        generated_assets = self._generated_assets(visual_ref)
        provider_status = self._provider_status()
        self.store.write_json(
            task_id=task_id,
            kind="generated_assets",
            data=generated_assets,
            metadata={"demo_mode": True, "visual_plan_ref": visual_ref, "provider_status": provider_status["image"]},
        )

        package_result = GugaPublishPackageService(artifact_store=self.store).build_package(
            task_id=task_id,
            selected_topic=selected_topic,
            article_ref=article_ref,
            platform_draft_refs=platform_draft_refs,
            quality_report_ref=quality_ref,
            visual_plan_ref=visual_ref,
            generated_assets=generated_assets,
            research_bundle_ref=research_ref,
        )

        self._write_demo_audit(package_result.publish_package_ref, package_result.manifest)
        self._label_demo_versions(
            [
                research_ref,
                article_ref,
                *platform_draft_refs.values(),
                quality_ref,
                visual_ref,
                package_result.publish_package_ref,
            ]
        )

        state = {
            "task_id": task_id,
            "user_id": user_id,
            "account_id": "guga-ai-lab",
            "thread_id": thread_id,
            "topic_direction": DEMO_TOPIC_INPUT,
            "topic_candidates": topic_candidates,
            "selected_topic": selected_topic,
            "content_pillar": selected_topic.get("pillar_id", ""),
            "research_bundle_ref": research_ref,
            "article_ref": article_ref,
            "platform_draft_refs": platform_draft_refs,
            "quality_report_ref": quality_ref,
            "quality_summary": quality_summary,
            "claims_to_verify": fact_summary.get("needs_verification_claims", []),
            "review_decision": {},
            "visual_plan_ref": visual_ref,
            "generated_assets": generated_assets,
            "publish_package_ref": package_result.publish_package_ref,
            "publish_targets": list(platform_draft_refs.keys()),
            "publish_results": {},
            "pre_publish_gate": package_result.manifest.get("pre_publish_gate", {}),
            "provider_status": provider_status,
            "token_usage": {},
            "retry_counts": {},
            "errors": [
                {
                    "stage": "demo_seed",
                    "level": "info",
                    "error": "Demo mode uses deterministic local artifacts; no external model, image, network, or platform publish call was made.",
                }
            ],
            "node_metrics": [],
            "status": "demo_publish_package_ready_for_review",
            "metadata": {
                "demo_mode": True,
                "demo_seed_version": "guga_demo_seed.v1",
                "created_at": now.isoformat(),
            },
        }
        return DemoSeedResult(
            thread_id=thread_id,
            state=state,
            message="Demo task created locally with deterministic artifacts and no external provider calls.",
        )

    def _topic_candidates(self) -> list[dict[str, Any]]:
        return [
            {
                "id": "demo-topic-workflow-not-prompt",
                "title": "为什么 AI 内容团队不能只靠一个 prompt",
                "angle": "从资料整理、事实确认、人工审核和发布前闸门讲清楚工作流价值。",
                "pillar_id": "content_ops",
                "pillar_name": "AI 内容工作流",
                "truth_label": "需要人工确认",
                "score": 94,
                "score_breakdown": {"清晰度": 25, "平台适配": 24, "事实风险可控": 23, "面试展示": 22},
                "decision": "recommended",
                "reasons": ["能完整展示 research、claim review、audit 和 pre_publish_gate", "不依赖真实外部平台"],
                "risks": ["事实点仍需要人工确认", "图片资产为 skipped 演示状态"],
                "suggested_platforms": DEFAULT_PLATFORMS,
                "content_type": "workflow_teardown",
                "metadata": {"demo_mode": True},
            },
            {
                "id": "demo-topic-version-governance",
                "title": "AI 生成内容为什么要有版本审计",
                "angle": "把修改、diff、回滚和审计日志讲成内容团队的可追责流程。",
                "pillar_id": "governance",
                "pillar_name": "版本治理",
                "truth_label": "项目复盘",
                "score": 88,
                "score_breakdown": {"清晰度": 23, "平台适配": 21, "事实风险可控": 22, "面试展示": 22},
                "decision": "backup",
                "reasons": ["适合技术台展示", "能说明 artifact 不是临时文件"],
                "risks": ["非技术面试官需要先看产品页再看技术页"],
                "suggested_platforms": DEFAULT_PLATFORMS,
                "content_type": "case_review",
                "metadata": {"demo_mode": True},
            },
        ]

    def _research_bundle(self, selected_topic: dict[str, Any]) -> dict[str, Any]:
        bundle = {
            "schema_version": "guga_research_bundle.v1",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "selected_topic": selected_topic,
            "metadata": {"demo_mode": True, "source_policy": "demo_source_only_no_network"},
            "input_summary": {
                "char_count": len(DEMO_TOPIC_INPUT),
                "url_count": 0,
                "pasted_segment_count": 3,
                "preview": "演示资料说明：AI 内容团队需要工作流，而不是只依赖 prompt。",
            },
            "url_sources": [],
            "pasted_source_segments": [
                {
                    "source_ref": "demo:ops-retro",
                    "source_label": "演示来源：团队复盘片段",
                    "source_type": "demo_source",
                    "credibility_level": "medium",
                    "credibility_hint": "演示内置资料，只用于说明流程，不等同真实外部证据。",
                    "text": "很多内容团队以为有一个更长的 prompt 就够了，但真正的问题是流程不稳定：资料没有整理，事实点没有人工确认，版本修改没有审计。",
                    "char_count": 60,
                },
                {
                    "source_ref": "demo:product-note",
                    "source_label": "演示来源：产品设计备忘",
                    "source_type": "demo_source",
                    "credibility_level": "medium",
                    "credibility_hint": "演示内置资料，只用于说明系统设计意图。",
                    "text": "AI 自媒体运营工作台应该先整理资料，再拆出事实点，并把每条事实的人工状态保存下来。",
                    "char_count": 43,
                },
                {
                    "source_ref": "demo:constraints",
                    "source_label": "演示来源：边界说明",
                    "source_type": "demo_source",
                    "credibility_level": "high",
                    "credibility_hint": "来自本地项目演示约束，可作为当前 demo 能力边界说明。",
                    "text": "本地演示不接真实 Claude/Sonnet，不接图片生成 key，不接真实平台发布。演示只生成本地 publish package。",
                    "char_count": 55,
                },
            ],
            "preliminary_claims": [
                {
                    "claim_id": "claim_demo_001",
                    "claim": "AI 内容团队不能只靠一个 prompt，真正的问题是资料、审核和发布前控制没有流程化。",
                    "source_ref": "demo:ops-retro",
                    "source_label": "演示来源：团队复盘片段",
                    "evidence_status": "supported_by_input",
                    "source_type": "demo_source",
                    "credibility_level": "medium",
                    "credibility_hint": "演示内置资料，需要人工结合真实团队经验确认。",
                    "review_status": "confirmed",
                    "reviewer": "debug/local user",
                    "reviewed_at": datetime.now(timezone.utc).isoformat(),
                    "review_note": "作为演示案例的核心观点保留。",
                    "removed_reason": "",
                    "why_needs_verification": "这是经验判断，真实发布前应补充案例或数据。",
                    "risk_tags": ["judgement"],
                },
                {
                    "claim_id": "claim_demo_002",
                    "claim": "发布前至少要确认事实状态、版本修改和人工审核记录。",
                    "source_ref": "demo:product-note",
                    "source_label": "演示来源：产品设计备忘",
                    "evidence_status": "supported_by_input",
                    "source_type": "demo_source",
                    "credibility_level": "medium",
                    "credibility_hint": "演示内置资料，只能说明产品设计假设。",
                    "review_status": "pending",
                    "reviewer": "",
                    "reviewed_at": "",
                    "review_note": "",
                    "removed_reason": "",
                    "why_needs_verification": "发布前需要由内容负责人确认是否作为强规则表达。",
                    "risk_tags": ["judgement"],
                },
                {
                    "claim_id": "claim_demo_003",
                    "claim": "系统已经能自动判断所有事实真假。",
                    "source_ref": "demo:constraints",
                    "source_label": "演示来源：边界说明",
                    "evidence_status": "needs_verification",
                    "source_type": "demo_source",
                    "credibility_level": "high",
                    "credibility_hint": "边界说明明确反对这个说法。",
                    "review_status": "disputed",
                    "reviewer": "debug/local user",
                    "reviewed_at": datetime.now(timezone.utc).isoformat(),
                    "review_note": "这是错误表述，用来演示 disputed claim 会阻止发布。",
                    "removed_reason": "",
                    "why_needs_verification": "当前系统只记录人工确认状态，不自动判断真假。",
                    "risk_tags": ["judgement"],
                },
                {
                    "claim_id": "claim_demo_004",
                    "claim": "本地 publish package 等同于已经真实发布到所有平台。",
                    "source_ref": "demo:constraints",
                    "source_label": "演示来源：边界说明",
                    "evidence_status": "needs_verification",
                    "source_type": "demo_source",
                    "credibility_level": "high",
                    "credibility_hint": "边界说明明确不接真实发布。",
                    "review_status": "removed",
                    "reviewer": "debug/local user",
                    "reviewed_at": datetime.now(timezone.utc).isoformat(),
                    "review_note": "移除夸大表述。",
                    "removed_reason": "不符合当前系统真实能力边界。",
                    "why_needs_verification": "不能把本地包说成真实发布。",
                    "risk_tags": ["judgement"],
                },
            ],
            "needs_verification_claims": [],
            "fetch_failures": [],
            "source_summary": {
                "total_sources": 3,
                "fetched_url_count": 0,
                "failed_url_count": 0,
                "pasted_segment_count": 3,
                "demo_source_count": 3,
            },
            "risk_summary": {
                "claims_total": 4,
                "needs_verification_count": 3,
                "user_supported_count": 4,
                "source_fetched_count": 0,
                "fetch_failed_count": 0,
            },
            "notes": [
                "Demo seed uses built-in demo sources and does not fetch real webpages.",
                "Claim review status is human governance state, not automatic truth judgement.",
            ],
        }
        return normalize_research_bundle(bundle)

    def _article(self) -> str:
        return """# 为什么 AI 内容团队不能只靠一个 prompt

先说结论：AI 内容生产真正难的不是“让模型写一篇稿子”，而是让资料、事实、审稿、版本和发布前确认变成一条稳定流程。

很多团队一开始会把问题理解成 prompt 不够长。于是大家不断加要求：语气要像真人、标题要更爆、平台要适配、不要犯错。但只要流程没有被系统保存下来，结果还是不稳定。

## 只靠 prompt 会漏掉三件事

第一，资料没有被整理。用户贴进来的文章、截图文字、链接和内部判断，如果没有先变成来源清单，后面写稿时就很难知道哪些内容有依据、哪些只是经验判断。

第二，事实没有审核状态。AI 可以帮忙拆出事实点，但不能把“提示风险”说成“已经验证”。真正适合内容团队的做法，是把每条事实标成待确认、已确认、有争议或已移除，并保留备注。

第三，发布前没有闸门。有争议的事实还没处理完，或者已经移除的说法又残留在正文里，系统就应该在最终发布审核前拦一下。

## 工作流系统比脚本多了什么

脚本更像一次性执行。工作流系统会把每一步的状态保存下来：选题、资料包、主稿、平台草稿、质量报告、封面方案、发布包和审计记录都能被重新打开。

这也是为什么我把大正文和 JSON 都落成本地生成物文件（artifact），而不是全部塞进状态里。状态只保存引用，内容本身可以查看、编辑、对比历史版本和回滚。

## 这套 demo 想展示的重点

这不是一个真实发布机器人。当前没有接真实 Claude/Sonnet、图片生成 key，也不会自动发到小红书、公众号、抖音或 X/Twitter。

它展示的是内容团队真正需要的工程骨架：资料先整理，事实可确认，审稿可中断，版本可追踪，发布前有规则，最后只生成本地 publish package 给人审核。

如果要继续往生产化走，下一步不是急着自动发布，而是接真实搜索、跨来源一致性检查、生产级数据库和真实用户权限。

你可以把这套流程理解成：AI 负责起草和整理，人负责判断和拍板，系统负责把每一步留痕。"""

    def _platform_draft(self, platform: str) -> str:
        drafts = {
            "xiaohongshu": """# 别再只调 prompt 了，内容团队缺的是流程

先说一个很真实的坑：
很多 AI 内容项目不是输在模型不够强，而是输在流程太散。

- 资料有没有先整理？
- 事实点有没有人工确认？
- 改稿有没有历史记录？
- 发布前有没有风险闸门？

如果这些都没有，只靠一个越来越长的 prompt，最后还是会变成“这次看起来不错，下次又不稳定”。

我现在做的这个 AI 自媒体运营工作台，核心不是自动发文，而是把内容生产拆成可恢复流程：

1. 先生成选题
2. 再整理 research bundle
3. 拆出 claim
4. 人工标记待确认 / 已确认 / 有争议 / 已移除
5. 生成主稿和多平台版本
6. 发布前跑事实闸门
7. 最后只生成本地 publish package

#AI工作流 #内容运营 #自媒体工具 #LangGraph #人工审核""",
            "wechat": """# 为什么 AI 内容团队不能只靠一个 prompt

很多内容自动化项目，会把核心问题理解成“提示词还不够好”。

但在真实内容团队里，提示词只是其中一环。更关键的是：资料如何整理、事实如何确认、审稿如何留痕、发布前如何避免高风险内容直接流出去。

## 这套系统解决的不是写作，而是流程

AI 自媒体运营工作台把一次内容生产拆成几个可追踪环节：选题、资料研究、事实拆解、主稿生成、平台改写、质量报告、封面方案和发布包。

每个大正文和结构化 JSON 都会落成本地生成物文件。这样做的好处是：内容可以被打开、编辑、保存、查看历史、做 diff，也可以在出问题时回滚。

## 为什么保留人工审核

系统可以拆出事实点，可以提示风险，但不能声称自动判断真假。

所以 claim 会进入人工状态：待确认、已确认、有争议、已移除。最终发布包生成时，发布前事实闸门会检查这些状态。如果还有有争议事实，系统会阻止最终通过。

## 当前边界

这个 demo 不接真实平台发布，也没有接真实 Claude/Sonnet 或图片生成 key。它展示的是可恢复、可审稿、可审计的内容生产骨架。""",
            "douyin": """封面文案：
别再迷信一个万能 prompt

图文页要点：
1. AI 内容生产不只是写稿
2. 先整理资料，再拆事实点
3. 每条事实要能人工确认
4. 有争议事实会卡住发布前审核
5. 本地发布包不等于真实发布

发布说明：
这是一条图文版内容，不是短视频脚本。重点展示 AI 自媒体运营工作台如何把生成内容变成可审稿、可回滚、可审计的流程。""",
            "x-twitter": """1/ A better prompt is not enough for serious content operations.

2/ The hard parts are source organization, claim review, human approval, version history, and pre-publish risk checks.

3/ This demo turns one content task into a recoverable workflow: research bundle -> claims -> article -> platform drafts -> quality report -> visual plan -> local publish package.

4/ Important boundary: the system does not claim to automatically determine truth. It records human review states: pending, confirmed, disputed, removed.

5/ If disputed claims remain, the pre-publish fact gate blocks final package approval.

6/ No real platform publishing happens here. The output is a local package for human review.""",
        }
        return drafts.get(platform, self._article())

    def _quality_summary(self, fact_summary: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": "NEEDS_FIX",
            "strict_hits": [],
            "warn_hits": [],
            "pattern_hits": [],
            "readability": {
                "sentences_checked": 18,
                "hard_max_chinese_chars": 35,
                "long_sentences": [],
                "long_sentence_count": 0,
                "long_sentence_ratio": 0,
                "long_sentence_ratio_limit": 0.1,
                "dense_paragraphs": [],
                "dense_paragraph_count": 0,
            },
            "hook_pass": True,
            "cta_pass": True,
            "has_research_bundle": True,
            "writer_claims_to_verify_count": 0,
            "claims_to_verify_count": fact_summary.get("needs_verification_count", 0),
            "fact_check_summary": {
                **fact_summary,
                "summary_text": "演示任务包含 1 条已确认、1 条待确认、1 条有争议和 1 条已移除事实；发布前闸门会因此进入 blocked。",
                "available": True,
                "can_enter_publish_review": False,
                "note": "人工确认状态不等于系统自动判断事实真假。",
            },
        }

    def _quality_report(self, selected_topic: dict[str, Any], summary: dict[str, Any]) -> str:
        fact = summary.get("fact_check_summary", {})
        return "\n".join(
            [
                "# Demo Quality Report",
                "",
                f"- Topic: {selected_topic.get('title')}",
                f"- Status: {summary.get('status')}",
                "",
                "## 普通人可读摘要",
                "",
                "- AI 腔风险：低。段落短，表达偏解释型。",
                "- 禁用词风险：未命中严格禁用词。",
                "- Hook：合格，开头先给结论。",
                "- CTA：合格，结尾说明下一步生产化方向。",
                f"- 事实待确认：{fact.get('pending_count', 0)} 条待确认，{fact.get('disputed_count', 0)} 条有争议。",
                "- 长句/可读性：当前演示稿没有明显长句堆叠。",
                "",
                "## Fact Review",
                "",
                f"- confirmed: {fact.get('confirmed_count', 0)}",
                f"- pending: {fact.get('pending_count', 0)}",
                f"- disputed: {fact.get('disputed_count', 0)}",
                f"- removed: {fact.get('removed_count', 0)}",
                "",
                "这份报告只展示本地演示状态，不代表事实已被外部来源完全验证。",
            ]
        )

    def _visual_plan(self, selected_topic: dict[str, Any]) -> dict[str, Any]:
        title = "别只靠 prompt"
        return {
            "selected_topic_id": selected_topic.get("id"),
            "metadata": {"demo_mode": True, "image_provider": "skipped"},
            "plans": [
                self._cover("xiaohongshu", title, "3:4", "social_high_click", "红黑白高对比卡片，突出 prompt 不是流程"),
                self._cover("wechat", title, "2.35:1", "premium_infographic", "信息图风格，展示 research -> claim -> gate 的流程"),
                self._cover("douyin", title, "9:16", "social_high_click", "竖版图文封面，强标题加三步流程"),
                self._cover("x-twitter", title, "16:9", "premium_infographic", "简洁 thread 封面，强调 workflow over prompt"),
            ],
        }

    def _cover(self, platform: str, title: str, aspect_ratio: str, cover_style: str, prompt: str) -> dict[str, Any]:
        return {
            "platform": platform,
            "title_text": title,
            "aspect_ratio": aspect_ratio,
            "cover_style": cover_style,
            "style_route": cover_style,
            "prompt": prompt,
            "requires_reference_image": False,
            "skipped_reason": "Demo mode does not call image provider.",
        }

    def _generated_assets(self, visual_ref: str) -> list[dict[str, Any]]:
        return [
            {
                "platform": platform,
                "kind": "cover",
                "status": "skipped",
                "reason": "Demo mode does not call LCONAI/GPT Image 2.",
                "provider": "gpt_image_2_lconai",
                "provider_configured": False,
                "provider_mode": "skipped",
                "model": "gpt-image-2",
                "title_text": "别只靠 prompt",
                "cover_style": "premium_infographic" if platform == "wechat" else "social_high_click",
                "visual_plan_ref": visual_ref,
            }
            for platform in DEFAULT_PLATFORMS
        ]

    def _provider_status(self) -> dict[str, Any]:
        return {
            "writer": {
                "provider": "claude_sonnet_writer",
                "configured": False,
                "mode": "placeholder",
                "model": "claude-sonnet-4-6",
                "reason": "Stable demo uses deterministic local writing artifacts; no real writer model call was made.",
                "stages": {
                    "stage_1_article": {"mode": "placeholder", "configured": False},
                    **{
                        f"stage_2_{platform}": {"mode": "placeholder", "configured": False}
                        for platform in DEFAULT_PLATFORMS
                    },
                },
            },
            "image": {
                "provider": "gpt_image_2_lconai",
                "configured": False,
                "mode": "skipped",
                "model": "gpt-image-2",
                "max_real_images": 0,
                "generated_count": 0,
                "reason": "Stable demo does not call the image provider.",
            },
        }

    def _write_demo_audit(self, publish_package_ref: str, manifest: dict[str, Any]) -> None:
        path = self.store.resolve_ref(publish_package_ref).resolve()
        root = self.store.root.resolve()
        audit_dir = path.parent / ".audit"
        audit_dir.mkdir(parents=True, exist_ok=True)
        entry = {
            "id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "actor_id": "system",
            "actor_name": "system",
            "operation_type": "demo_seed_created",
            "target_ref": publish_package_ref,
            "target_filename": path.name,
            "target_relative_path": "/".join(path.relative_to(root).parts),
            "reason": "Created deterministic demo package without external network, model, image, or publishing calls.",
            "version_label": "稳定演示版本",
            "old_version": "",
            "new_version": "",
            "rollback_target_version": "",
            "backup_path": "",
            "related_refs": [],
            "metadata": {
                "demo_mode": True,
                "pre_publish_gate_status": manifest.get("pre_publish_gate", {}).get("status", "review"),
                "pre_publish_gate_summary": summarize_pre_publish_gate(manifest.get("pre_publish_gate", {})),
            },
        }
        with (audit_dir / "guga_audit_log.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")

    def _label_demo_versions(self, refs: list[str]) -> None:
        for ref in refs:
            try:
                path = self.store.resolve_ref(ref).resolve()
                version = self._sha256(path.read_text(encoding="utf-8"))
                audit_dir = path.parent / ".audit"
                audit_dir.mkdir(parents=True, exist_ok=True)
                labels_path = audit_dir / "version_labels.json"
                labels = json.loads(labels_path.read_text(encoding="utf-8")) if labels_path.exists() else {}
                labels.setdefault(path.name, {})[version] = {
                    "label": "稳定演示版本",
                    "note": "Task Package 11 demo seed artifact.",
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                    "actor_id": "system",
                    "actor_name": "system",
                }
                labels_path.write_text(json.dumps(labels, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                continue

    def _sha256(self, text: str) -> str:
        import hashlib

        return hashlib.sha256(text.encode("utf-8")).hexdigest()
