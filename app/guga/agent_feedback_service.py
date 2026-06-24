"""Prompt-driven Agent brief and revision helpers for Guga Content OS."""
from __future__ import annotations

import copy
import json
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.guga.account_loader import GugaAccountRules
from app.guga.visual_service import ASPECT_RATIO_TO_SIZE
from app.guga.visual_planner import PRIMARY_COVER_VISUAL_CONSTRAINT
from app.guga.writer_service import PLATFORM_DRAFT_RULES
from app.providers.claude_writer import ClaudeWriterProvider, build_guga_writer_messages
from app.providers.guga_image import GugaImageProvider


PLATFORM_LABELS = {
    "article": "主稿",
    "xiaohongshu": "小红书",
    "wechat": "公众号",
    "douyin": "抖音图文",
    "x-twitter": "X/Twitter",
}

PLATFORM_STRATEGY = {
    "article": "正式长文，先讲清核心观点，再展开原因、流程和人工审核边界。",
    "xiaohongshu": "笔记感，标题更强，短段落、清单和标签更明显。",
    "wechat": "公众号文章，标题、摘要、分节正文和稳一点的解释节奏。",
    "douyin": "只做图文文案，不做短视频脚本，突出封面文案、图文页要点和发布说明。",
    "x-twitter": "Thread 分条表达，每条独立可读，保留事实不确定性的提示。",
}


@dataclass
class AgentBriefResult:
    brief: dict[str, Any]
    provider_metadata: dict[str, Any]
    raw_output: str = ""


@dataclass
class TextRevisionResult:
    revised_text: str
    provider_metadata: dict[str, Any]


@dataclass
class CoverRevisionResult:
    payload: dict[str, Any]
    plan: dict[str, Any]
    old_prompt: str
    new_prompt: str
    generated_asset: dict[str, Any] | None = None
    provider_metadata: dict[str, Any] | None = None


class GugaAgentFeedbackService:
    """Builds bounded prompts around current artifacts and human feedback."""

    def __init__(
        self,
        rules: GugaAccountRules | Any,
        *,
        writer_provider: ClaudeWriterProvider | None = None,
        image_provider: GugaImageProvider | None = None,
    ) -> None:
        self.rules = rules
        self.writer_provider = writer_provider or ClaudeWriterProvider(timeout_seconds=180.0)
        self.image_provider = image_provider or GugaImageProvider(timeout_seconds=240.0)

    async def create_brief(
        self,
        *,
        topic_direction: str,
        selected_topic: dict[str, Any],
        topic_candidates: list[dict[str, Any]],
        confirm_cost: bool = False,
    ) -> AgentBriefResult:
        deterministic = self._deterministic_brief(
            topic_direction=topic_direction,
            selected_topic=selected_topic,
            topic_candidates=topic_candidates,
        )
        if not confirm_cost:
            return AgentBriefResult(
                brief=deterministic,
                provider_metadata={"mode": "deterministic", "provider": "local_prompt_contract"},
            )
        if not self.writer_provider.is_configured():
            return AgentBriefResult(
                brief=deterministic,
                provider_metadata={
                    "mode": "deterministic",
                    "provider": "local_prompt_contract",
                    "reason": "writer provider is not configured",
                },
            )

        started_at = time.perf_counter()
        try:
            result = await self.writer_provider.complete(
                build_guga_writer_messages(self._analysis_prompt(topic_direction, selected_topic, topic_candidates)),
                max_tokens=1600,
                temperature=0.2,
            )
            elapsed_ms = int((time.perf_counter() - started_at) * 1000)
            parsed = self._parse_json_object(result.content) or deterministic
            brief = self._normalize_brief(parsed, fallback=deterministic)
            return AgentBriefResult(
                brief=brief,
                raw_output=result.content,
                provider_metadata={
                    "mode": "real",
                    "provider": "claude_sonnet_writer",
                    "model": result.model,
                    "response_id": result.response_id,
                    "usage": result.usage or {},
                    "elapsed_ms": elapsed_ms,
                },
            )
        except Exception as exc:
            elapsed_ms = int((time.perf_counter() - started_at) * 1000)
            return AgentBriefResult(
                brief=deterministic,
                provider_metadata={
                    "mode": "deterministic",
                    "provider": "local_prompt_contract",
                    "provider_error": self._redact_writer_error(str(exc)),
                    "elapsed_ms": elapsed_ms,
                    "fallback_used": True,
                },
            )

    async def revise_text(
        self,
        *,
        current_text: str,
        feedback: str,
        platform: str,
        extension: str,
    ) -> TextRevisionResult:
        if not self.writer_provider.is_configured():
            raise RuntimeError("Writer provider is not configured; cannot revise with Sonnet.")

        started_at = time.perf_counter()
        result = await self.writer_provider.complete(
            build_guga_writer_messages(
                self._revision_prompt(
                    current_text=current_text,
                    feedback=feedback,
                    platform=platform,
                    extension=extension,
                )
            ),
            max_tokens=4096,
            temperature=0.25,
        )
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)
        revised = result.content.strip()
        return TextRevisionResult(
            revised_text=revised,
            provider_metadata={
                "provider": "claude_sonnet_writer",
                "provider_mode": "real",
                "mode": "real",
                "model": result.model,
                "response_id": result.response_id,
                "usage": result.usage or {},
                "elapsed_ms": elapsed_ms,
            },
        )

    async def revise_cover(
        self,
        *,
        visual_plan: dict[str, Any],
        platform: str,
        feedback: str,
        regenerate_image: bool = False,
        confirm_cost: bool = False,
    ) -> CoverRevisionResult:
        payload = copy.deepcopy(visual_plan)
        plans = payload.get("plans")
        if not isinstance(plans, list):
            raise ValueError("visual_plan artifact must contain a plans list")
        plan = self._find_plan(plans, platform)
        old_prompt = str(plan.get("prompt") or "")
        if not old_prompt:
            raise ValueError(f"visual plan for {platform} has no prompt")
        new_prompt = self._revise_cover_prompt(old_prompt=old_prompt, plan=plan, feedback=feedback)
        plan["prompt"] = new_prompt
        plan["last_feedback"] = feedback
        plan["last_revised_at"] = _iso_now()
        plan.setdefault("revision_history", []).append(
            {
                "type": "prompt_revision",
                "feedback": feedback,
                "old_prompt_sha256": _sha256_text(old_prompt),
                "new_prompt_sha256": _sha256_text(new_prompt),
                "created_at": _iso_now(),
                "note": "Prompt/metadata based revision; no image pixels were inspected.",
            }
        )
        payload.setdefault("revision_history", []).append(
            {
                "platform": platform,
                "action": "cover_prompt_revised",
                "feedback": feedback,
                "created_at": _iso_now(),
            }
        )

        generated_asset: dict[str, Any] | None = None
        provider_metadata: dict[str, Any] | None = None
        if regenerate_image:
            if confirm_cost is not True:
                raise ValueError("confirm_cost=true is required before regenerating a cover image")
            generated_asset, provider_metadata = await self._generate_cover_asset(plan)
            plan.setdefault("generated_assets", []).append(generated_asset)
            payload.setdefault("generated_assets", []).append(generated_asset)

        return CoverRevisionResult(
            payload=payload,
            plan=plan,
            old_prompt=old_prompt,
            new_prompt=new_prompt,
            generated_asset=generated_asset,
            provider_metadata=provider_metadata,
        )

    async def _generate_cover_asset(self, plan: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
        if not self.image_provider.is_configured():
            raise RuntimeError("Image provider is not configured; cannot regenerate cover image.")
        reference_image = str(plan.get("reference_image") or "")
        requires_reference = bool(plan.get("requires_reference_image"))
        if requires_reference and reference_image and not Path(reference_image).exists():
            raise FileNotFoundError(f"required persona reference image not found: {reference_image}")

        platform = str(plan.get("platform") or "cover")
        started_at = time.perf_counter()
        image = await self.image_provider.generate(
            prompt=str(plan.get("prompt") or ""),
            size=ASPECT_RATIO_TO_SIZE.get(str(plan.get("aspect_ratio") or ""), "1024x1024"),
            quality="high",
            reference_image=reference_image if requires_reference and reference_image else None,
            output_prefix=f"guga_revision_{platform}_{str(plan.get('cover_style') or 'cover')}",
        )
        elapsed_ms = int((time.perf_counter() - started_at) * 1000)
        asset = {
            "platform": platform,
            "kind": "cover",
            "status": "generated",
            "image_url": image.image_url,
            "static_url": image.image_url,
            "file_path": str(image.file_path),
            "provider": "gpt_image_2_lconai",
            "provider_mode": "real",
            "provider_configured": True,
            "model": image.model,
            "response_id": image.response_id,
            "usage": image.usage or {},
            "elapsed_ms": elapsed_ms,
            "source_type": image.source_type,
            "prompt": str(plan.get("prompt") or ""),
            "revised_prompt": image.revised_prompt,
            "cover_style": plan.get("cover_style", ""),
            "aspect_ratio": plan.get("aspect_ratio", ""),
            "text_pack": plan.get("text_pack") or {},
            "note": "Regenerated from prompt/metadata and human feedback; no vision model inspected the previous image pixels.",
        }
        metadata = {
            "provider": "gpt_image_2_lconai",
            "provider_mode": "real",
            "model": image.model,
            "response_id": image.response_id,
            "usage": image.usage or {},
            "elapsed_ms": elapsed_ms,
            "image_path": str(image.file_path),
            "static_url": image.image_url,
        }
        return asset, metadata

    def _deterministic_brief(
        self,
        *,
        topic_direction: str,
        selected_topic: dict[str, Any],
        topic_candidates: list[dict[str, Any]],
    ) -> dict[str, Any]:
        source = re.sub(r"\s+", " ", topic_direction).strip()
        recommended_title = str(selected_topic.get("title") or "") or self._first_sentence(source, 42)
        recommended_angle = str(selected_topic.get("angle") or selected_topic.get("hook") or "")
        if not recommended_angle:
            recommended_angle = "把素材拆成选题、资料、主稿、人工审稿、封面、多平台适配和发布前检查。"
        fact_risks = self._fact_risks(source)
        return {
            "core_point": self._core_point(source, recommended_title),
            "target_reader": "想把 AI 内容生产做成稳定流程的自媒体作者、内容运营或面试官。",
            "recommended_angle": recommended_angle,
            "selected_topic_title": recommended_title,
            "topic_candidates": [
                {
                    "id": item.get("id", ""),
                    "title": item.get("title", ""),
                    "score": item.get("score", ""),
                }
                for item in topic_candidates[:5]
            ],
            "platform_strategy": dict(PLATFORM_STRATEGY),
            "cover_direction": {
                "xiaohongshu": "3:4，标题强，像高点击笔记封面，信息一眼看懂。",
                "wechat": "2.35:1，像正式公众号头图，偏编辑部和信息图质感。",
                "douyin": "9:16，只做图文封面，强调封面文案和图文页要点。",
                "x_twitter": "16:9，像 thread card，强调观点和流程图。",
            },
            "fact_risks": fact_risks,
            "questions_for_user": [
                "有没有必须保留的案例、数据或原话？",
                "哪些结论属于个人观点，哪些必须按事实核查处理？",
                "整体语气更偏专业拆解，还是更偏小红书经验分享？",
            ],
        }

    def _brief_prompt(
        self,
        topic_direction: str,
        selected_topic: dict[str, Any],
        topic_candidates: list[dict[str, Any]],
    ) -> str:
        return "\n\n".join(
            [
                "你是 AI 自媒体运营工作台的生成前 Agent。",
                "任务：先理解用户素材，不要写正式正文。",
                "请只输出一个 JSON object，不要 Markdown，不要解释。",
                "JSON 字段必须包含：core_point, target_reader, recommended_angle, platform_strategy, cover_direction, fact_risks, questions_for_user。",
                "platform_strategy 必须包含 article, xiaohongshu, wechat, douyin, x_twitter。",
                "cover_direction 必须包含 xiaohongshu, wechat, douyin, x_twitter。",
                "fact_risks 是数组，每项包含 claim, reason, suggestion。不能说事实已经验证。",
                f"用户素材：\n{topic_direction}",
                f"推荐选题：\n{json.dumps(selected_topic, ensure_ascii=False, indent=2)}",
                f"候选选题：\n{json.dumps(topic_candidates[:5], ensure_ascii=False, indent=2)}",
            ]
        )

    def _analysis_prompt(
        self,
        topic_direction: str,
        selected_topic: dict[str, Any],
        topic_candidates: list[dict[str, Any]],
    ) -> str:
        return "\n\n".join(
            [
                "You are the pre-writing analysis Agent for an AI content operations workspace.",
                "Your job is to understand the user's source material and plan how to write it.",
                "Hard boundary: do NOT write the article. Do NOT write platform drafts. Do NOT produce publish-ready copy.",
                "Do NOT output a finished title, intro, body paragraphs, Xiaohongshu note, WeChat article, Douyin copy, or X/Twitter thread.",
                "Only analyze: what the input is saying, what angle should be used, how each platform should adapt it, what facts need checking, and what questions remain.",
                "Return exactly one JSON object. Do not return Markdown. Do not add explanations outside JSON.",
                "Required JSON fields: core_point, target_reader, recommended_angle, platform_strategy, cover_direction, fact_risks, questions_for_user.",
                "platform_strategy must include article, xiaohongshu, wechat, douyin, x_twitter. Each value should be a writing plan, not draft copy.",
                "cover_direction must include xiaohongshu, wechat, douyin, x_twitter. Each value should describe the visual direction, not an image prompt.",
                "fact_risks must be an array. Each item must include claim, reason, suggestion. Never say a fact has been fully verified.",
                "questions_for_user should list only questions that would materially improve the final article.",
                f"User source material:\n{topic_direction}",
                f"Recommended topic:\n{json.dumps(selected_topic, ensure_ascii=False, indent=2)}",
                f"Topic candidates:\n{json.dumps(topic_candidates[:5], ensure_ascii=False, indent=2)}",
            ]
        )

    def _revision_prompt(self, *, current_text: str, feedback: str, platform: str, extension: str) -> str:
        label = PLATFORM_LABELS.get(platform, platform or "artifact")
        platform_rule = PLATFORM_DRAFT_RULES.get(platform, PLATFORM_STRATEGY.get(platform, "保持平台适配。"))
        json_rule = (
            "当前 artifact 是 JSON。你必须只输出合法 JSON，保持原有结构含义，不要输出 Markdown。"
            if extension.lower() == ".json"
            else "你必须输出完整修订后的正文 Markdown，不要输出解释。"
        )
        return "\n\n".join(
            [
                "你是 AI 自媒体运营工作台的反馈修订 Agent。",
                "你会读取当前 artifact 内容和用户反馈，输出完整修订版。",
                "边界：不要新增未经确认的事实；不确定内容要保留人工核查提醒；不要说已经真实发布。",
                f"目标平台：{label}",
                f"平台规则：{platform_rule}",
                json_rule,
                f"用户反馈：\n{feedback}",
                f"当前内容：\n{current_text}",
            ]
        )

    def _revise_cover_prompt(self, *, old_prompt: str, plan: dict[str, Any], feedback: str) -> str:
        platform = str(plan.get("platform") or "cover")
        aspect_ratio = str(plan.get("aspect_ratio") or "")
        text_pack = plan.get("text_pack") or {}
        revision = "\n".join(
            [
                "",
                "Human revision instructions:",
                f"- Platform: {platform}; keep the requested aspect ratio {aspect_ratio}.",
                f"- Feedback to apply: {feedback}",
                "- Keep pure prompt generation. Do not rely on local text overlay or post-composition.",
                "- Preserve exact text pack unless the feedback explicitly asks to change wording.",
                f"- {PRIMARY_COVER_VISUAL_CONSTRAINT}",
                f"- Current text pack: {json.dumps(text_pack, ensure_ascii=False)}",
                "- Improve the image prompt based on metadata and feedback only; do not claim pixel-level inspection of the previous image.",
            ]
        )
        return old_prompt.rstrip() + "\n\n" + revision

    def _find_plan(self, plans: list[Any], platform: str) -> dict[str, Any]:
        normalized = platform.lower()
        for item in plans:
            if isinstance(item, dict) and str(item.get("platform") or "").lower() == normalized:
                return item
        raise ValueError(f"visual plan does not contain platform: {platform}")

    def _normalize_brief(self, value: dict[str, Any], *, fallback: dict[str, Any]) -> dict[str, Any]:
        brief = dict(fallback)
        if isinstance(value, dict):
            brief.update({key: val for key, val in value.items() if val not in (None, "")})
        platform_strategy = brief.get("platform_strategy")
        if not isinstance(platform_strategy, dict):
            platform_strategy = {}
        normalized_strategy = dict(PLATFORM_STRATEGY)
        normalized_strategy.update(platform_strategy)
        if "x_twitter" not in normalized_strategy and "x-twitter" in normalized_strategy:
            normalized_strategy["x_twitter"] = normalized_strategy["x-twitter"]
        brief["platform_strategy"] = normalized_strategy
        cover_direction = brief.get("cover_direction")
        if not isinstance(cover_direction, dict):
            cover_direction = fallback["cover_direction"]
        brief["cover_direction"] = cover_direction
        if not isinstance(brief.get("fact_risks"), list):
            brief["fact_risks"] = fallback["fact_risks"]
        if not isinstance(brief.get("questions_for_user"), list):
            brief["questions_for_user"] = fallback["questions_for_user"]
        return brief

    def _parse_json_object(self, raw: str) -> dict[str, Any] | None:
        text = raw.strip()
        fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
        if fenced:
            text = fenced.group(1)
        else:
            start = text.find("{")
            end = text.rfind("}")
            if start >= 0 and end > start:
                text = text[start : end + 1]
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            return None
        return parsed if isinstance(parsed, dict) else None

    def _core_point(self, source: str, fallback_title: str) -> str:
        for marker in ["核心观点是", "观点是", "结论是", "我想写"]:
            if marker in source:
                tail = source.split(marker, 1)[1].strip(" ：:，。")
                return self._first_sentence(tail, 120)
        return self._first_sentence(source, 120) or fallback_title

    def _fact_risks(self, source: str) -> list[dict[str, str]]:
        risks: list[dict[str, str]] = []
        patterns = [
            r"[^。！？\n]*(?:\d+(?:\.\d+)?%|\d+(?:\.\d+)?倍|20\d{2}年|价格|成本|第一|最好|最便宜|提升|下降)[^。！？\n]*",
            r"[^。！？\n]*(?:官方|发布|模型|公司|产品|平台)[^。！？\n]*",
        ]
        seen = set()
        for pattern in patterns:
            for match in re.findall(pattern, source):
                claim = match.strip(" ，。；;")
                if len(claim) < 8 or claim in seen:
                    continue
                seen.add(claim)
                risks.append(
                    {
                        "claim": claim[:180],
                        "reason": "这类说法包含数字、日期、产品/公司名或强判断，发布前需要人工确认。",
                        "suggestion": "发布前建议人工确认来源，不要只依赖模型判断。",
                    }
                )
                if len(risks) >= 5:
                    return risks
        if not risks:
            risks.append(
                {
                    "claim": self._first_sentence(source, 100) or "用户输入里的核心结论",
                    "reason": "当前主要来自用户输入，还没有外部来源完全证明。",
                    "suggestion": "发布前建议人工确认关键事实和案例。",
                }
            )
        return risks

    def _first_sentence(self, text: str, limit: int) -> str:
        parts = re.split(r"[。！？\n.!?]", str(text or ""))
        for part in parts:
            cleaned = part.strip(" ：:，,;；")
            if cleaned:
                return cleaned[:limit]
        return str(text or "").strip()[:limit]

    def _redact_writer_error(self, value: str) -> str:
        secret = str(getattr(self.writer_provider, "api_key", "") or "")
        redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", value)
        redacted = re.sub(r"(api[_-]?key=)[^&\s]+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE)
        if len(secret) >= 8:
            redacted = redacted.replace(secret, "[REDACTED]")
        return redacted[:1000]


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256_text(text: str) -> str:
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()
