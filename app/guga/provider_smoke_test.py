"""Manual provider smoke tests for Guga writer and image adapters.

This module deliberately keeps smoke tests outside the normal workflow. A
caller must explicitly confirm cost before a real provider can be called.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from app.core.config import settings
from app.guga.artifacts import GugaArtifactStore
from app.providers.claude_writer import (
    ClaudeWriterProvider,
    ClaudeWriterProviderError,
    build_guga_writer_messages,
)
from app.providers.guga_image import GugaImageProvider


ProviderName = Literal["writer", "image"]
SMOKE_TEST_TASK_ID = "provider_smoke_tests"


class ProviderSmokeTestConfirmationError(ValueError):
    """Raised when a real smoke test was requested without explicit consent."""


@dataclass(frozen=True)
class ProviderSmokeTestPrompts:
    writer_prompt: str = (
        "写一段 120 字以内的中文样本文案，主题是 AI 内容工作流。"
        "只输出一段文字，不要编造事实。"
    )
    image_prompt: str = (
        "小红书封面样本，标题文字：AI工作流，内容团队审稿台，"
        "清晰排版，明亮但克制，中文标题可读。"
    )


class GugaProviderSmokeTestService:
    """Checks provider configuration and runs one explicitly-confirmed probe."""

    def __init__(
        self,
        *,
        store: GugaArtifactStore | None = None,
        writer_provider: ClaudeWriterProvider | None = None,
        image_provider: GugaImageProvider | None = None,
        prompts: ProviderSmokeTestPrompts | None = None,
        workflow_real_provider_enabled: bool | None = None,
    ):
        self.store = store or GugaArtifactStore()
        self.writer_provider = writer_provider or ClaudeWriterProvider(timeout_seconds=60.0)
        self.image_provider = image_provider or GugaImageProvider(timeout_seconds=120.0)
        self.prompts = prompts or ProviderSmokeTestPrompts()
        self.workflow_real_provider_enabled = (
            bool(settings.guga_workflow_real_provider_enabled)
            if workflow_real_provider_enabled is None
            else bool(workflow_real_provider_enabled)
        )

    def get_status(self) -> dict[str, Any]:
        workflow = self._workflow_status()
        writer = self._writer_status(self.writer_provider, workflow=workflow)
        image = self._image_status(self.image_provider, workflow=workflow)
        search_capability = self._search_capability_status()
        return {
            "writer": writer,
            "image": image,
            **workflow,
            "search_capability": search_capability,
            "summary": {
                "writer_mode": "real_available" if writer["configured"] else "placeholder",
                "image_mode": "real_available" if image["configured"] else "skipped",
                "real_calls_are_manual_only": not workflow["workflow_real_provider_enabled"],
                "workflow_real_provider_enabled": workflow["workflow_real_provider_enabled"],
                "workflow_mode": workflow["workflow_mode"],
                "workflow_mode_label": workflow["workflow_mode_label"],
                "auditable_search_enabled": search_capability["auditable_search_enabled"],
                "citation_metadata_available": search_capability["citation_metadata_available"],
            },
        }

    async def run_smoke_test(
        self,
        provider: ProviderName,
        *,
        confirm_cost: bool,
        actor: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        if not confirm_cost:
            raise ProviderSmokeTestConfirmationError(
                "confirm_cost must be true before running a real provider smoke test"
            )
        if provider == "writer":
            result = await self._run_writer(actor=actor)
        elif provider == "image":
            result = await self._run_image(actor=actor)
        else:
            raise ValueError(f"Unsupported provider: {provider}")
        artifact = self._write_result(result)
        result["artifact_ref"] = artifact.ref
        return result

    def list_results(self, *, limit: int = 10) -> list[dict[str, Any]]:
        task_dir = self.store.task_dir(SMOKE_TEST_TASK_ID)
        if not task_dir.exists():
            return []
        results: list[dict[str, Any]] = []
        for path in task_dir.glob("001_provider_smoke_test_*.json"):
            if not path.is_file():
                continue
            try:
                path.resolve().relative_to(self.store.root.resolve())
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (ValueError, json.JSONDecodeError, OSError):
                continue
            if not isinstance(payload, dict):
                continue
            payload.setdefault("artifact_ref", self._artifact_ref_for(path))
            results.append(payload)
        results.sort(
            key=lambda item: str(item.get("started_at") or item.get("finished_at") or ""),
            reverse=True,
        )
        return results[: max(1, min(limit, 50))]

    async def _run_writer(self, *, actor: dict[str, str] | None) -> dict[str, Any]:
        provider = self.writer_provider
        status_payload = self._writer_status(provider)
        base = self._base_result("writer", status_payload, actor=actor)
        if not status_payload["configured"]:
            return {
                **base,
                "ok": False,
                "mode": "skipped",
                "status": "skipped",
                "external_called": False,
                "reason": "Writer provider is not configured.",
            }

        started = time.perf_counter()
        try:
            response = await provider.complete(
                build_guga_writer_messages(self.prompts.writer_prompt),
                max_tokens=220,
                temperature=0.2,
            )
            return {
                **self._finish_result(base, started),
                "ok": True,
                "mode": "real",
                "status": "success",
                "external_called": True,
                "model": response.model,
                "response_id": response.response_id,
                "usage": response.usage or {},
                "sample_output": response.content[:1200],
                "output_preview": response.content[:1200],
            }
        except Exception as exc:  # pragma: no cover - exercised by real provider failures
            structured_error = _structured_writer_error(exc, provider=provider)
            return {
                **self._finish_result(base, started),
                "ok": False,
                "mode": "failed",
                "status": "failed",
                "external_called": True,
                **structured_error,
            }

    async def _run_image(self, *, actor: dict[str, str] | None) -> dict[str, Any]:
        provider = self.image_provider
        status_payload = self._image_status(provider)
        base = self._base_result("image", status_payload, actor=actor)
        if not status_payload["configured"]:
            return {
                **base,
                "ok": False,
                "mode": "skipped",
                "status": "skipped",
                "external_called": False,
                "reason": "Image provider is not configured.",
            }

        started = time.perf_counter()
        try:
            response = await provider.generate(
                prompt=self.prompts.image_prompt,
                size="1024x1024",
                output_prefix="guga_smoke_xiaohongshu_cover",
            )
            return {
                **self._finish_result(base, started),
                "ok": True,
                "mode": "real",
                "status": "success",
                "external_called": True,
                "model": response.model,
                "response_id": response.response_id,
                "usage": response.usage or {},
                "image_path": str(response.file_path),
                "static_url": response.image_url,
                "image_url": response.image_url,
                "source_type": response.source_type,
                "endpoint": response.endpoint,
                "revised_prompt": response.revised_prompt,
            }
        except Exception as exc:  # pragma: no cover - exercised by real provider failures
            return {
                **self._finish_result(base, started),
                "ok": False,
                "mode": "failed",
                "status": "failed",
                "external_called": True,
                "error_message": _redact_sensitive_text(
                    str(exc),
                    secrets=_provider_secret_values(provider),
                ),
            }

    def _base_result(
        self,
        provider: ProviderName,
        status_payload: dict[str, Any],
        *,
        actor: dict[str, str] | None,
    ) -> dict[str, Any]:
        now = _iso_now()
        return {
            "id": str(uuid.uuid4()),
            "provider": provider,
            "ok": False,
            "mode": "skipped",
            "status": "skipped",
            "configured": bool(status_payload.get("configured")),
            "model": status_payload.get("model", ""),
            "started_at": now,
            "finished_at": now,
            "latency_ms": 0,
            "missing": status_payload.get("missing", []),
            "base_url_configured": bool(status_payload.get("base_url_configured")),
            "external_called": False,
            "actor": actor or {},
        }

    def _finish_result(self, base: dict[str, Any], started: float) -> dict[str, Any]:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return {
            **base,
            "finished_at": _iso_now(),
            "latency_ms": elapsed_ms,
            "elapsed_ms": elapsed_ms,
        }

    def _write_result(self, result: dict[str, Any]):
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        kind = f"provider_smoke_test_{result.get('provider', 'unknown')}_{timestamp}_{str(result.get('id', ''))[:8]}"
        return self.store.write_json(
            task_id=SMOKE_TEST_TASK_ID,
            kind=kind,
            data=_without_empty_secrets(result),
            version=1,
            metadata={
                "provider": result.get("provider"),
                "status": result.get("status"),
                "model": result.get("model"),
                "external_called": result.get("external_called", False),
            },
        )

    def _artifact_ref_for(self, path: Path) -> str:
        return "artifact://" + "/".join(path.resolve().relative_to(self.store.root.resolve()).parts)

    def _workflow_status(self) -> dict[str, Any]:
        enabled = bool(self.workflow_real_provider_enabled)
        mode = "real_provider_allowed" if enabled else "manual_smoke_test_only"
        return {
            "workflow_real_provider_enabled": enabled,
            "workflow_mode": mode,
            "workflow_mode_label": "普通工作流允许调用真实模型" if enabled else "普通工作流不会自动调用真实模型",
            "requires_restart_hint": "如果刚修改 .env，需要重启后端后才会生效",
        }

    def _workflow_note(self, *, configured: bool, workflow: dict[str, Any]) -> str:
        if not configured:
            return "Provider 尚未配置，普通工作流会继续使用 placeholder/skipped。"
        if workflow["workflow_real_provider_enabled"]:
            return "Provider 已配置，普通工作流允许最多真实调用 1 次主稿和 1 张封面样本。"
        return "Provider 已配置，但普通工作流不会自动调用；只有手动 smoke test 会调用真实 provider。"

    def _search_capability_status(self) -> dict[str, Any]:
        return {
            "provider_model_may_have_knowledge": True,
            "provider_declared_web_search": False,
            "auditable_search_enabled": False,
            "citation_metadata_available": False,
            "can_treat_model_answer_as_verified": False,
            "auditable_source_policy": (
                "只有用户输入的 URL、抓取到的网页片段、用户粘贴资料，"
                "或 provider 明确返回的 citation/source metadata，才算可审计来源。"
            ),
            "product_message": (
                "模型回答不等于已完成事实查证；没有来源链接或 citation metadata 时，"
                "事实仍需要人工确认。"
            ),
            "technical_note": (
                "当前 Sonnet writer provider 没有声明启用 web search tool，"
                "也没有把 citation metadata 标准化写入 research bundle。"
            ),
        }

    def _writer_status(self, provider: Any, *, workflow: dict[str, Any] | None = None) -> dict[str, Any]:
        base_url = str(getattr(provider, "base_url", "") or "")
        model = str(getattr(provider, "model", "") or "")
        api_key = str(getattr(provider, "api_key", "") or "")
        missing = []
        if not base_url:
            missing.append("GUGA_CLAUDE_BASE_URL")
        if not model:
            missing.append("GUGA_CLAUDE_MODEL")
        if not api_key:
            missing.append("GUGA_CLAUDE_API_KEY")
        workflow_payload = workflow or self._workflow_status()
        configured = bool(provider.is_configured())
        return {
            "provider": "claude_sonnet_writer",
            "configured": configured,
            "model": model,
            "base_url_configured": bool(base_url),
            "api_key_configured": bool(api_key),
            "missing": missing,
            "manual_smoke_test_only": not workflow_payload["workflow_real_provider_enabled"],
            "workflow_real_provider_enabled": workflow_payload["workflow_real_provider_enabled"],
            "workflow_mode": workflow_payload["workflow_mode"],
            "workflow_note": self._workflow_note(configured=configured, workflow=workflow_payload),
        }

    def _image_status(self, provider: Any, *, workflow: dict[str, Any] | None = None) -> dict[str, Any]:
        base_url = str(getattr(provider, "base_url", "") or "")
        model = str(getattr(provider, "model", "") or "")
        api_key = str(getattr(provider, "api_key", "") or "")
        missing = []
        if not base_url:
            missing.append("LCONAI_BASE_URL")
        if not model:
            missing.append("GUGA_IMAGE_MODEL")
        if not api_key:
            missing.append("LCONAI_API_KEY")
        workflow_payload = workflow or self._workflow_status()
        configured = bool(provider.is_configured())
        return {
            "provider": "gpt_image_2_lconai",
            "configured": configured,
            "model": model,
            "base_url_configured": bool(base_url),
            "api_key_configured": bool(api_key),
            "missing": missing,
            "manual_smoke_test_only": not workflow_payload["workflow_real_provider_enabled"],
            "workflow_real_provider_enabled": workflow_payload["workflow_real_provider_enabled"],
            "workflow_mode": workflow_payload["workflow_mode"],
            "workflow_note": self._workflow_note(configured=configured, workflow=workflow_payload),
        }


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _provider_secret_values(provider: Any) -> list[str]:
    values = []
    for attr in ("api_key", "access_token", "token"):
        raw = str(getattr(provider, attr, "") or "")
        if len(raw) >= 8:
            values.append(raw)
    return values


def _redact_sensitive_text(value: str, *, secrets: list[str] | None = None) -> str:
    redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", value)
    redacted = re.sub(r"(api[_-]?key=)[^&\s]+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE)
    for secret in secrets or []:
        redacted = redacted.replace(secret, "[REDACTED]")
    return redacted[:1000]


def _structured_writer_error(exc: Exception, *, provider: Any) -> dict[str, Any]:
    secrets = _provider_secret_values(provider)
    if isinstance(exc, ClaudeWriterProviderError):
        payload = exc.to_dict()
        message = _redact_sensitive_text(str(payload.get("error_message") or exc), secrets=secrets)
        return {
            "error_message": message,
            "error_type": payload.get("error_type") or type(exc).__name__,
            "http_status": payload.get("http_status"),
            "response_text_preview": _redact_sensitive_text(
                str(payload.get("response_text_preview") or ""),
                secrets=secrets,
            )[:500],
            "disconnected": bool(payload.get("disconnected")),
            "diagnostic_hint": _writer_diagnostic_hint(payload),
            "provider_elapsed_ms": payload.get("elapsed_ms"),
        }
    return {
        "error_message": _redact_sensitive_text(str(exc), secrets=secrets),
        "error_type": type(exc).__name__,
        "http_status": None,
        "response_text_preview": "",
        "disconnected": "disconnect" in str(exc).lower(),
        "diagnostic_hint": "Check GUGA_CLAUDE_BASE_URL, GUGA_CLAUDE_MODEL, GUGA_CLAUDE_API_KEY, and upstream compatibility.",
    }


def _writer_diagnostic_hint(payload: dict[str, Any]) -> str:
    if payload.get("disconnected"):
        return "Upstream disconnected. The provider now sends stream=false and Connection: close; check relay/model compatibility if this repeats."
    if payload.get("http_status"):
        return "Upstream returned an HTTP error. Check base_url, model name, key validity, and relay compatibility."
    return "Check GUGA_CLAUDE_BASE_URL, GUGA_CLAUDE_MODEL, GUGA_CLAUDE_API_KEY, and upstream availability."


def _without_empty_secrets(payload: dict[str, Any]) -> dict[str, Any]:
    sanitized = dict(payload)
    sanitized.pop("api_key", None)
    return sanitized
