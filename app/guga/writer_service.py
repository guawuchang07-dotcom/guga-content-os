"""Staged writing service for Guga AI Lab.

The old project proved that staged writing is more reliable than one giant call.
This service ports that contract into Python while keeping all large outputs as
artifact refs.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from typing import Any

from app.guga.account_loader import GugaAccountRules
from app.guga.agent_config import agent_config_snapshot, build_agent_prompt_section
from app.guga.artifacts import GugaArtifactStore
from app.providers.claude_writer import ClaudeWriterProvider, build_guga_writer_messages


DEFAULT_PLATFORMS = ["xiaohongshu", "wechat", "douyin", "x-twitter"]

PLATFORM_LABELS = {
    "xiaohongshu": "小红书",
    "wechat": "公众号",
    "douyin": "鎶栭煶鍥炬枃",
    "x-twitter": "X/Twitter",
}

PLATFORM_DRAFT_RULES = {
    "xiaohongshu": "Use checklist structure, strong hook, and note-style paragraphs.",
    "wechat": "Use a longer editorial structure with clear section headings and calmer pacing.",
    "douyin": "Use image-text post copy only. Do not generate a short-video script yet.",
    "x-twitter": "Use a concise thread with source-aware caveats.",
}


@dataclass
class StagedWritingResult:
    article_ref: str
    platform_draft_refs: dict[str, str]
    metadata_refs: dict[str, str]
    claims_to_verify: list[dict[str, Any]]
    token_usage: dict[str, int]
    provider_configured: bool
    provider_status: dict[str, Any]
    errors: list[dict[str, Any]]


class GugaWriterService:
    """Runs the three-stage Guga writing contract."""

    def __init__(
        self,
        rules: GugaAccountRules,
        *,
        artifact_store: GugaArtifactStore | None = None,
        provider: ClaudeWriterProvider | None = None,
        agent_config: dict[str, Any] | None = None,
        optimization_overrides: list[dict[str, Any]] | None = None,
    ):
        self.rules = rules
        self.store = artifact_store or GugaArtifactStore()
        self.provider = provider or ClaudeWriterProvider()
        # active optimization overrides (from AgentOptimizationManager.list_active_overrides)
        # Each override has a "config" dict with a "kind" field:
        #   - prompt_append: extra instructions appended to article prompt
        #   - retrieval_weights: weight overrides for KnowledgeRetrieval
        #   - content_gap_flag / coaching_tip / generic: metadata-only, no prompt effect
        self.agent_config: dict[str, Any] = agent_config or {}
        self.agent_config_snapshot = agent_config_snapshot(self.agent_config)
        self.optimization_overrides: list[dict[str, Any]] = optimization_overrides or []

    async def run_staged_writing(
        self,
        *,
        task_id: str,
        selected_topic: dict[str, Any],
        research_bundle_ref: str,
        platforms: list[str] | None = None,
        max_real_writes: int = 1,
        real_platforms: list[str] | None = None,
        stop_on_article_error: bool = False,
    ) -> StagedWritingResult:
        platforms = platforms or DEFAULT_PLATFORMS
        real_platform_set = set(real_platforms or [])
        token_usage: dict[str, int] = {}
        errors: list[dict[str, Any]] = []
        provider_configured = self.provider.is_configured()
        provider_status: dict[str, Any] = {
            "provider": "claude_sonnet_writer",
            "configured": provider_configured,
            "mode": "real" if provider_configured else "placeholder",
            "model": getattr(self.provider, "model", ""),
            "base_url_configured": bool(getattr(self.provider, "base_url", "")),
            "api_key_configured": bool(getattr(self.provider, "api_key", "")),
            "stages": {},
            "errors": [],
        }

        research_bundle = self._safe_read_text(research_bundle_ref)

        try:
            article = await self._write_or_placeholder(
                stage="stage_1_article",
                prompt=self._build_article_prompt(selected_topic, research_bundle),
                fallback=self._placeholder_article(selected_topic, research_bundle_ref),
                token_usage=token_usage,
                provider_status=provider_status,
                allow_real=max_real_writes > 0,
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - provider_status.pop("_active_stage_started_at", time.perf_counter())) * 1000)
            error = self._redact_provider_error(str(exc))
            errors.append({"stage": "stage_1_article", "error": error})
            provider_status["mode"] = "placeholder"
            provider_status["stages"]["stage_1_article"] = {
                "mode": "error",
                "configured": provider_configured,
                "model": provider_status.get("model", ""),
                "elapsed_ms": max(0, elapsed_ms),
                "error": error,
            }
            provider_status["errors"].append({"stage": "stage_1_article", "error": error})
            article = self._placeholder_article(selected_topic, research_bundle_ref)

        article_artifact = self.store.write_markdown(
            task_id=task_id,
            kind="sonnet_final_article",
            content=article,
            version=12,
            metadata={
                "stage": "stage_1_article",
                "provider": "claude_sonnet_writer",
                "provider_configured": provider_configured,
                "provider_mode": provider_status["stages"].get("stage_1_article", {}).get("mode", "placeholder"),
                "model": provider_status["stages"].get("stage_1_article", {}).get("model") or provider_status.get("model"),
                "response_id": provider_status["stages"].get("stage_1_article", {}).get("response_id"),
                "elapsed_ms": provider_status["stages"].get("stage_1_article", {}).get("elapsed_ms"),
                "usage": provider_status["stages"].get("stage_1_article", {}).get("usage", {}),
                "provider_error": provider_status["stages"].get("stage_1_article", {}).get("error", ""),
                "agent_config": self.agent_config_snapshot,
            },
        )

        article_stage = provider_status["stages"].get("stage_1_article", {})
        if stop_on_article_error and article_stage.get("mode") == "error":
            return StagedWritingResult(
                article_ref=article_artifact.ref,
                platform_draft_refs={},
                metadata_refs={},
                claims_to_verify=[],
                token_usage=token_usage,
                provider_configured=provider_configured,
                provider_status=provider_status,
                errors=errors,
            )

        platform_refs: dict[str, str] = {}
        for index, platform in enumerate(platforms, start=13):
            allow_platform_real = platform in real_platform_set and max_real_writes > 0
            try:
                draft = await self._write_or_placeholder(
                    stage=f"stage_2_{platform}",
                    prompt=self._build_platform_prompt(platform, article, selected_topic),
                    fallback=self._placeholder_platform_draft(platform, article),
                    token_usage=token_usage,
                    provider_status=provider_status,
                    allow_real=allow_platform_real,
                )
            except Exception as exc:
                error = self._redact_provider_error(str(exc))
                errors.append({"stage": f"stage_2_{platform}", "error": error})
                provider_status["mode"] = "placeholder"
                provider_status["stages"][f"stage_2_{platform}"] = {
                    "mode": "error",
                    "configured": provider_configured,
                    "model": provider_status.get("model", ""),
                    "error": error,
                }
                provider_status["errors"].append({"stage": f"stage_2_{platform}", "error": error})
                draft = self._placeholder_platform_draft(platform, article)

            artifact = self.store.write_markdown(
                task_id=task_id,
                kind=f"sonnet_{platform}_draft",
                content=draft,
                version=index,
                metadata={
                    "stage": "stage_2_platform_adaptation",
                    "platform": platform,
                    "provider": "claude_sonnet_writer",
                    "provider_configured": provider_configured,
                    "provider_mode": provider_status["stages"].get(f"stage_2_{platform}", {}).get("mode", "placeholder"),
                    "model": provider_status["stages"].get(f"stage_2_{platform}", {}).get("model") or provider_status.get("model"),
                    "response_id": provider_status["stages"].get(f"stage_2_{platform}", {}).get("response_id"),
                    "elapsed_ms": provider_status["stages"].get(f"stage_2_{platform}", {}).get("elapsed_ms"),
                    "usage": provider_status["stages"].get(f"stage_2_{platform}", {}).get("usage", {}),
                    "provider_error": provider_status["stages"].get(f"stage_2_{platform}", {}).get("error", ""),
                    "agent_config": self.agent_config_snapshot,
                },
            )
            platform_refs[platform] = artifact.ref

        metadata = self._metadata_from_topic(selected_topic, article)
        metadata_refs = {
            "title_candidates": self.store.write_json(
                task_id=task_id,
                kind="sonnet_title_candidates",
                data=metadata["title_candidates"],
                version=5,
                metadata={"stage": "stage_3_metadata"},
            ).ref,
            "summary": self.store.write_markdown(
                task_id=task_id,
                kind="sonnet_summary",
                content=metadata["summary"],
                version=5,
                metadata={"stage": "stage_3_metadata"},
            ).ref,
            "claims_to_verify": self.store.write_json(
                task_id=task_id,
                kind="sonnet_claims_to_verify",
                data=metadata["claims_to_verify"],
                version=5,
                metadata={"stage": "stage_3_metadata"},
            ).ref,
            "image_suggestions": self.store.write_json(
                task_id=task_id,
                kind="sonnet_image_suggestions",
                data=metadata["image_suggestions"],
                version=5,
                metadata={"stage": "stage_3_metadata"},
            ).ref,
            "platform_notes": self.store.write_json(
                task_id=task_id,
                kind="sonnet_platform_notes",
                data=metadata["platform_notes"],
                version=5,
                metadata={"stage": "stage_3_metadata"},
            ).ref,
        }

        return StagedWritingResult(
            article_ref=article_artifact.ref,
            platform_draft_refs=platform_refs,
            metadata_refs=metadata_refs,
            claims_to_verify=metadata["claims_to_verify"],
            token_usage=token_usage,
            provider_configured=provider_configured,
            provider_status=provider_status,
            errors=errors,
        )

    async def _write_or_placeholder(
        self,
        *,
        stage: str,
        prompt: str,
        fallback: str,
        token_usage: dict[str, int],
        provider_status: dict[str, Any],
        allow_real: bool = True,
    ) -> str:
        if not allow_real:
            provider_status["mode"] = "placeholder"
            provider_status["reason"] = "Real workflow provider calls are disabled; use the manual provider smoke test for live probes."
            provider_status["stages"][stage] = {
                "mode": "placeholder",
                "configured": self.provider.is_configured(),
                "model": provider_status.get("model", ""),
                "reason": "Real workflow provider calls are disabled; use the manual provider smoke test for live probes.",
            }
            return fallback

        if not self.provider.is_configured():
            provider_status["stages"][stage] = {
                "mode": "placeholder",
                "configured": False,
                "model": provider_status.get("model", ""),
                "reason": "Guga Claude writer provider is not configured.",
            }
            return fallback

        started_at = time.perf_counter()
        provider_status["_active_stage_started_at"] = started_at
        max_tokens = 2600 if stage == "stage_1_article" else 1800
        result = await self.provider.complete(build_guga_writer_messages(prompt), max_tokens=max_tokens)
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)
        provider_status.pop("_active_stage_started_at", None)
        usage = result.usage or {}
        token_usage[f"{stage}_prompt_tokens"] = int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0)
        token_usage[f"{stage}_completion_tokens"] = int(usage.get("completion_tokens") or usage.get("output_tokens") or 0)
        token_usage[f"{stage}_total_tokens"] = int(usage.get("total_tokens") or 0)
        provider_status["stages"][stage] = {
            "mode": "real",
            "configured": True,
            "model": result.model,
            "response_id": result.response_id,
            "elapsed_ms": elapsed_ms,
            "usage": usage,
        }
        return result.content

    def _redact_provider_error(self, value: str) -> str:
        secret = str(getattr(self.provider, "api_key", "") or "")
        redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", value)
        redacted = re.sub(r"(api[_-]?key=)[^&\s]+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE)
        if len(secret) >= 8:
            redacted = redacted.replace(secret, "[REDACTED]")
        return redacted[:1000]

    def _collect_prompt_extras(self) -> list[str]:
        """
        Collect approved prompt_append optimization instructions.

        Returns de-duplicated extra instruction text.
        """
        extras: list[str] = []
        seen: set[str] = set()
        for ov in self.optimization_overrides:
            config = ov.get("config", {}) if isinstance(ov, dict) else {}
            if config.get("kind") != "prompt_append":
                continue
            text = (config.get("extra_instructions") or "").strip()
            if text and text not in seen:
                seen.add(text)
                extras.append(text)
        return extras

    def _build_article_prompt(self, selected_topic: dict[str, Any], research_bundle: str) -> str:
        context = self.rules.to_prompt_context()
        compact_research = self._compact_research_context(research_bundle)
        compact_topic = dict(selected_topic)
        if compact_topic.get("raw"):
            compact_topic["raw"] = "[omitted from writing prompt]"
        parts = [
            "# Stage 1: Long Article",
            "Write the main customer-facing article for the selected business scenario.",
            "Target length: 1200-1800 Chinese characters. Keep it complete but do not over-expand.",
            f"Topic Card:\n{json.dumps(compact_topic, ensure_ascii=False, indent=2)}",
            f"Research Context:\n{compact_research}",
            f"Account Profile:\n{context['account_profile']}",
            f"Voice Profile:\n{json.dumps(context['voice_profile'], ensure_ascii=False, indent=2)}",
            f"Banned Lexicon:\n{json.dumps(context['banned_lexicon'], ensure_ascii=False, indent=2)}",
            "Rules: do not invent facts; mark uncertain claims as 待验证; use short paragraphs and concrete steps.",
        ]
        agent_section = build_agent_prompt_section(self.agent_config, self.optimization_overrides)
        if agent_section:
            parts.append(agent_section)
        # 鍚堝苟 optimization overrides 涓殑 prompt_append 鎸囦护
        prompt_extras = self._collect_prompt_extras()
        if prompt_extras:
            parts.append(
                "# Optimization Overrides (Agent Optimization Layer)\n"
                "Approved administrator optimization instructions; follow them during writing:\n"
                + "\n".join(f"- {extra}" for extra in prompt_extras)
            )
        return "\n\n".join(parts)

    def _compact_research_context(self, research_bundle: str, *, max_chars: int = 4_500) -> str:
        try:
            data = json.loads(research_bundle)
        except Exception:
            return research_bundle[:max_chars]

        summary = data.get("input_summary", {}) if isinstance(data, dict) else {}
        claims = data.get("preliminary_claims", []) if isinstance(data, dict) else []
        sources = data.get("source_summary", {}) if isinstance(data, dict) else {}
        segments = data.get("pasted_source_segments", []) if isinstance(data, dict) else []
        knowledge_hits = data.get("knowledge_hits", []) if isinstance(data, dict) else []

        compact = {
            "input_summary": {
                "char_count": summary.get("char_count"),
                "preview": summary.get("preview", ""),
            },
            "source_summary": sources,
            "key_source_excerpt": "",
            "knowledge_hits": [],
            "claims_to_handle_carefully": [],
        }
        if segments:
            first_segment = segments[0] if isinstance(segments[0], dict) else {}
            compact["key_source_excerpt"] = str(
                first_segment.get("text_excerpt") or first_segment.get("text") or ""
            )[:1600]

        compact["claims_to_handle_carefully"] = [
            {
                "claim": str(claim.get("claim", ""))[:260],
                "evidence_status": claim.get("evidence_status", ""),
                "source_label": claim.get("source_label", ""),
                "review_status": claim.get("review_status", ""),
            }
            for claim in claims[:5]
            if isinstance(claim, dict)
        ]
        compact["knowledge_hits"] = [
            {
                "document_title": str(hit.get("document_title") or "")[:120],
                "document_category": str(hit.get("document_category") or "")[:80],
                "document_tags": [str(tag)[:40] for tag in (hit.get("document_tags") or [])[:8]],
                "matched_terms": [str(term)[:40] for term in (hit.get("matched_terms") or [])[:8]],
                "chunk_text": str(hit.get("chunk_text") or "")[:500],
                "reason": str(hit.get("reason") or "")[:260],
            }
            for hit in knowledge_hits[:5]
            if isinstance(hit, dict)
        ]
        return json.dumps(compact, ensure_ascii=False, indent=2)[:max_chars]

    def _build_platform_prompt(self, platform: str, article: str, selected_topic: dict[str, Any]) -> str:
        platform_rules = {
            "xiaohongshu": (
                "Write a real Xiaohongshu long note, not a placeholder. Use a strong title, short paragraphs, "
                "checklists, personal-observation tone, and 5-8 hashtags. Target at least 800 Chinese characters."
            ),
            "wechat": (
                "Write a real WeChat public-account long article, not a placeholder. Include title, summary, "
                "section headings, calm explanation, and practical closing. Target at least 1200 Chinese characters."
            ),
            "x-twitter": (
                "Write a real X/Twitter thread, not a placeholder. Produce at least 8 numbered posts. "
                "Each post should stand alone and keep the tone concise."
            ),
            "douyin": "Write image-text post copy only. Do not generate a short-video script.",
        }
        parts = [
            f"# Stage 2: Platform Adaptation for {platform}",
            f"Topic Card:\n{json.dumps(selected_topic, ensure_ascii=False, indent=2)}",
            "Rewrite the main article for this platform. Reorganize for platform behavior; do not mechanically shorten.",
            PLATFORM_DRAFT_RULES.get(platform, ""),
            platform_rules.get(platform, ""),
            "Platform rewrite must also follow the saved customer Agent settings: industry, tone/style, forbidden words, output format, and knowledge-reference policy.",
        ]
        agent_section = build_agent_prompt_section(self.agent_config, self.optimization_overrides)
        if agent_section:
            parts.append(agent_section)
        prompt_extras = self._collect_prompt_extras()
        if prompt_extras:
            parts.append(
                "# Optimization Overrides (Agent Optimization Layer)\n"
                "Approved administrator optimization instructions; follow them during platform adaptation:\n"
                + "\n".join(f"- {extra}" for extra in prompt_extras)
            )
        parts.append(f"Main Article:\n{article}")
        return "\n\n".join(parts)

    def _metadata_from_topic(self, selected_topic: dict[str, Any], article: str) -> dict[str, Any]:
        title = str(selected_topic.get("title") or "咕嘎选题")
        truth_label = str(selected_topic.get("truth_label") or "待验证")
        claims = [
            {
                "claim": "Research bundle is currently a placeholder and needs source verification before final publishing.",
                "why_uncertain": "No external sources have been attached yet.",
                "suggested_source": "Add search results, screenshots, or source URLs in the research step.",
            }
        ]
        return {
            "title_candidates": [
                {"title": title[:32], "platform": "default"},
                {"title": f"咕嘎拆解：{title}"[:32], "platform": "xiaohongshu"},
                {"title": f"{title}，完整拆解"[:32], "platform": "wechat"},
                {"title": f"{title}，图文版"[:32], "platform": "douyin"},
                {"title": f"{title}，先别急着照抄"[:32], "platform": "x-twitter"},
            ],
            "summary": article[:240],
            "claims_to_verify": claims,
            "image_suggestions": [
                {"type": "cover", "title_text": title[:12], "truth_label": truth_label},
                {"type": "card", "title_text": "流程拆解", "truth_label": truth_label},
            ],
            "platform_notes": PLATFORM_DRAFT_RULES,
        }

    def _placeholder_article(self, selected_topic: dict[str, Any], research_bundle_ref: str) -> str:
        title = selected_topic.get("title", "未命名选题")
        return "\n\n".join(
            [
                f"# {title}",
                "",
                "先说结论：这是一份本地内容工作流的占位主稿。",
                "",
                f"- 真实性标签：{selected_topic.get('truth_label', '待验证')}",
                f"- Research Bundle：{research_bundle_ref}",
                "- 当前还没有调用 Sonnet，因为写稿 Provider 尚未配置或调用失败。",
                "- 后续接入真实资料检索后，这里会替换为 Stage 1 长文。",
                "",
                "## 待验证",
                "",
                "- 需要补充真实来源、截图、测试过程或公开链接。",
                "",
                "你可以先用这份占位稿检查流程，别把它当成可发布正文。",
            ]
        )

    def _placeholder_platform_draft(self, platform: str, article: str) -> str:
        label = PLATFORM_LABELS.get(platform, platform)
        rule = PLATFORM_DRAFT_RULES.get(platform, "Adapt the main article for this platform.")
        return "\n\n".join(
            [
                f"# {label}版本（占位稿）",
                "",
                "这是平台适配占位稿。",
                "",
                f"- 平台处理方式：{rule}",
                "- 当前还没有调用 Sonnet，因为写稿 Provider 尚未配置或调用失败。",
                "- 短视频脚本暂不生成；抖音当前只生成图文版文案。",
                "",
                article[:800],
            ]
        )

    def _safe_read_text(self, ref: str) -> str:
        try:
            return self.store.read_text(ref)
        except Exception:
            return f"Missing or unreadable research bundle ref: {ref}"
