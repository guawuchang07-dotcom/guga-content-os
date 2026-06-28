"""Visual planning and optional image generation for Guga AI Lab."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.guga.account_loader import GugaAccountRules
from app.guga.agent_config import agent_config_snapshot
from app.guga.artifacts import GugaArtifactStore
from app.guga.visual_planner import GugaVisualPlanner, VisualPlan
from app.providers.guga_image import GugaImageProvider


DEFAULT_VISUAL_PLATFORMS = ["xiaohongshu", "wechat", "douyin", "x-twitter"]
ASPECT_RATIO_TO_SIZE = {
    "3:4": "1024x1536",
    "9:16": "1024x1792",
    "2.35:1": "1792x768",
    "16:9": "1536x864",
}


@dataclass
class VisualGenerationResult:
    visual_plan_ref: str
    generated_assets: list[dict[str, Any]]
    provider_configured: bool
    provider_status: dict[str, Any]
    errors: list[dict[str, Any]]


class GugaVisualService:
    """Creates visual plans and generates images only when safe/configured."""

    def __init__(
        self,
        rules: GugaAccountRules,
        *,
        artifact_store: GugaArtifactStore | None = None,
        image_provider: GugaImageProvider | None = None,
        agent_config: dict[str, Any] | None = None,
    ):
        self.rules = rules
        self.store = artifact_store or GugaArtifactStore()
        self.agent_config = agent_config or {}
        self.agent_config_snapshot = agent_config_snapshot(self.agent_config)
        self.planner = GugaVisualPlanner(rules, agent_config=self.agent_config)
        self.image_provider = image_provider or GugaImageProvider()

    async def create_visuals(
        self,
        *,
        task_id: str,
        selected_topic: dict[str, Any],
        platforms: list[str] | None = None,
        generate_images: bool = True,
        max_real_images: int = 1,
        real_image_platforms: list[str] | None = None,
        image_quality: str | None = "high",
        article_text: str = "",
        source_material: str = "",
    ) -> VisualGenerationResult:
        platforms = platforms or DEFAULT_VISUAL_PLATFORMS
        title = self._title_for_cover(selected_topic)
        content_type = str(selected_topic.get("content_type") or "short_note")
        truth_label = str(selected_topic.get("truth_label") or "")
        cover_context = str(source_material or article_text or "").strip()

        plans = [
            self.planner.build_cover_plan(
                title=title,
                platform=platform,
                content_type=content_type,
                truth_label=truth_label,
                article_text=cover_context,
            )
            for platform in platforms
        ]
        plan_payload = {
            "selected_topic_id": selected_topic.get("id"),
            "selected_topic_title": selected_topic.get("title"),
            "prompt_strategy": "source_material_minimal_cn_cover_prompt",
            "cover_context_source": "source_material" if source_material else "article_text",
            "cover_context_chars": len(cover_context),
            "article_context_chars": len(str(article_text or "")),
            "source_material_chars": len(str(source_material or "")),
            "plans": [plan.to_dict() for plan in plans],
            "agent_config": self.agent_config_snapshot,
        }
        plan_artifact = self.store.write_json(
            task_id=task_id,
            kind="visual_plan",
            data=plan_payload,
            version=1,
            metadata={"platforms": platforms, "agent_config": self.agent_config_snapshot},
        )

        assets: list[dict[str, Any]] = []
        errors: list[dict[str, Any]] = []
        provider_configured = self.image_provider.is_configured()
        allowed_real_platforms = self._allowed_real_platforms(
            platforms=platforms,
            real_image_platforms=real_image_platforms,
            max_real_images=max_real_images,
        )
        provider_status: dict[str, Any] = {
            "provider": "gpt_image_2_lconai",
            "configured": provider_configured,
            "mode": "real" if provider_configured and generate_images else "skipped",
            "model": getattr(self.image_provider, "model", ""),
            "base_url_configured": bool(getattr(self.image_provider, "base_url", "")),
            "api_key_configured": bool(getattr(self.image_provider, "api_key", "")),
            "max_real_images": max_real_images,
            "real_image_platforms": allowed_real_platforms,
            "image_quality": image_quality,
            "generated_count": 0,
            "assets": [],
            "errors": [],
        }
        generated_count = 0
        allowed_real_platform_set = set(allowed_real_platforms)

        for plan in plans:
            if not generate_images:
                asset = self._skipped_asset(plan, "image generation disabled", provider_status=provider_status)
                assets.append(asset)
                provider_status["assets"].append(asset)
                continue
            if not provider_configured:
                asset = self._skipped_asset(plan, "Guga image provider is not configured", provider_status=provider_status)
                assets.append(asset)
                provider_status["assets"].append(asset)
                continue
            if plan.platform not in allowed_real_platform_set:
                asset = self._skipped_asset(
                    plan,
                    f"real image generation is limited to configured platforms: {', '.join(allowed_real_platforms)}",
                    provider_status=provider_status,
                )
                assets.append(asset)
                provider_status["assets"].append(asset)
                continue
            if generated_count >= max_real_images:
                asset = self._skipped_asset(
                    plan,
                    f"real image generation reached max_real_images={max_real_images}",
                    provider_status=provider_status,
                )
                assets.append(asset)
                provider_status["assets"].append(asset)
                continue

            reference_image = plan.reference_image if plan.requires_reference_image else None
            if reference_image and not Path(reference_image).exists():
                reason = f"required persona reference image not found: {reference_image}"
                asset = self._skipped_asset(plan, reason, provider_status=provider_status)
                assets.append(asset)
                provider_status["assets"].append(asset)
                errors.append({"stage": "visual_generation", "platform": plan.platform, "error": reason})
                provider_status["errors"].append({"platform": plan.platform, "error": reason})
                continue

            try:
                started_at = time.perf_counter()
                image = await self.image_provider.generate(
                    prompt=plan.prompt,
                    size=ASPECT_RATIO_TO_SIZE.get(plan.aspect_ratio, "1024x1024"),
                    quality=image_quality,
                    reference_image=reference_image,
                    output_prefix=f"guga_{plan.platform}_{plan.cover_style}",
                )
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                assets.append(
                    {
                        "platform": plan.platform,
                        "kind": "cover",
                        "status": "generated",
                        "image_url": image.image_url,
                        "static_url": image.image_url,
                        "file_path": str(image.file_path),
                        "model": image.model,
                        "provider": "gpt_image_2_lconai",
                        "provider_configured": True,
                        "provider_mode": "real",
                        "source_type": image.source_type,
                        "usage": image.usage,
                        "response_id": image.response_id,
                        "elapsed_ms": elapsed_ms,
                        "aspect_ratio": plan.aspect_ratio,
                        "size": ASPECT_RATIO_TO_SIZE.get(plan.aspect_ratio, "1024x1024"),
                        "image_quality": image_quality,
                        "title_text": plan.title_text,
                        "text_pack": plan.text_pack,
                        "prompt": plan.prompt,
                        "revised_prompt": image.revised_prompt,
                        "endpoint": self._redact_provider_error(image.endpoint),
                        "cover_style": plan.cover_style,
                        "visual_plan_ref": plan_artifact.ref,
                        "agent_config": self.agent_config_snapshot,
                    }
                )
                generated_count += 1
            except Exception as exc:
                error = self._redact_provider_error(str(exc))
                errors.append({"stage": "visual_generation", "platform": plan.platform, "error": error})
                provider_status["mode"] = "skipped"
                provider_status["errors"].append({"platform": plan.platform, "error": error})
                asset = self._skipped_asset(plan, error, provider_status=provider_status)
                assets.append(asset)
                provider_status["assets"].append(asset)
                continue

            provider_status["assets"].append(assets[-1])

        provider_status["generated_count"] = generated_count
        if generate_images and provider_configured:
            if errors and generated_count:
                provider_status["mode"] = "partial"
            elif errors:
                provider_status["mode"] = "error"
            elif generated_count:
                provider_status["mode"] = "real"
        assets_artifact = self.store.write_json(
            task_id=task_id,
            kind="generated_assets",
            data=assets,
            version=1,
            metadata={"visual_plan_ref": plan_artifact.ref, "provider_status": provider_status, "agent_config": self.agent_config_snapshot},
        )
        for asset in assets:
            asset.setdefault("assets_ref", assets_artifact.ref)

        return VisualGenerationResult(
            visual_plan_ref=plan_artifact.ref,
            generated_assets=assets,
            provider_configured=provider_configured,
            provider_status=provider_status,
            errors=errors,
        )

    def _title_for_cover(self, selected_topic: dict[str, Any]) -> str:
        title = str(selected_topic.get("title") or "咕嘎实验")
        return re.sub(r"\s+", " ", title).strip()[:120]

    def _skipped_asset(self, plan: VisualPlan, reason: str, *, provider_status: dict[str, Any] | None = None) -> dict[str, Any]:
        return {
            "platform": plan.platform,
            "kind": "cover",
            "status": "skipped",
            "reason": reason,
            "provider": "gpt_image_2_lconai",
            "provider_configured": bool(provider_status.get("configured")) if provider_status else False,
            "provider_mode": "skipped",
            "model": provider_status.get("model", "") if provider_status else "",
            "prompt": plan.prompt,
            "cover_style": plan.cover_style,
            "title_text": plan.title_text,
            "text_pack": plan.text_pack,
            "aspect_ratio": plan.aspect_ratio,
            "requires_reference_image": plan.requires_reference_image,
            "reference_image": plan.reference_image,
            "agent_config": self.agent_config_snapshot,
        }

    def _allowed_real_platforms(
        self,
        *,
        platforms: list[str],
        real_image_platforms: list[str] | None,
        max_real_images: int,
    ) -> list[str]:
        if real_image_platforms is not None:
            return list(real_image_platforms)
        if max_real_images > 1:
            return list(platforms)
        return ["xiaohongshu"]

    def _redact_provider_error(self, value: str) -> str:
        secret = str(getattr(self.image_provider, "api_key", "") or "")
        redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", value)
        redacted = re.sub(r"(api[_-]?key=)[^&\s]+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE)
        if len(secret) >= 8:
            redacted = redacted.replace(secret, "[REDACTED]")
        return redacted[:1000]
