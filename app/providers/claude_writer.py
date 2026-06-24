"""OpenAI-compatible Claude/Sonnet writer adapter for Guga AI Lab."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from typing import Any, Sequence

import httpx

from app.core.config import settings


@dataclass(frozen=True)
class ChatMessage:
    role: str
    content: str


@dataclass
class WriterResult:
    content: str
    model: str
    response_id: str | None = None
    usage: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)


class ClaudeWriterProviderError(RuntimeError):
    """Structured, key-safe writer provider failure."""

    def __init__(
        self,
        message: str,
        *,
        error_type: str,
        status_code: int | None = None,
        response_text_preview: str = "",
        disconnected: bool = False,
        elapsed_ms: int | None = None,
        attempts: int = 1,
    ):
        super().__init__(message)
        self.error_type = error_type
        self.status_code = status_code
        self.response_text_preview = response_text_preview
        self.disconnected = disconnected
        self.elapsed_ms = elapsed_ms
        self.attempts = attempts

    def to_dict(self) -> dict[str, Any]:
        return {
            "error_type": self.error_type,
            "http_status": self.status_code,
            "response_text_preview": self.response_text_preview,
            "disconnected": self.disconnected,
            "elapsed_ms": self.elapsed_ms,
            "attempts": self.attempts,
            "error_message": str(self),
        }


class ClaudeWriterProvider:
    """Calls the Guga writer endpoint using OpenAI chat completions format."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        api_key: str | None = None,
        timeout_seconds: float = 300.0,
        max_transport_retries: int = 1,
    ):
        self.base_url = (base_url or settings.guga_claude_base_url).rstrip("/")
        self.model = model or settings.guga_claude_model
        self.api_key = api_key if api_key is not None else settings.guga_claude_api_key
        self.timeout_seconds = timeout_seconds
        self.max_transport_retries = max(0, int(max_transport_retries))

    def is_configured(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    async def complete(
        self,
        messages: Sequence[ChatMessage | dict[str, str]],
        *,
        max_tokens: int = 4096,
        temperature: float = 0.3,
    ) -> WriterResult:
        if not self.is_configured():
            raise RuntimeError(
                "Guga Claude writer is not configured. Set GUGA_CLAUDE_BASE_URL, "
                "GUGA_CLAUDE_MODEL, and GUGA_CLAUDE_API_KEY."
            )

        payload = {
            "model": self.model,
            "messages": [self._serialize_message(message) for message in messages],
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Connection": "close",
        }

        data = await self._post_chat_completion(payload=payload, headers=headers)

        content = data.get("choices", [{}])[0].get("message", {}).get("content")
        if not content:
            elapsed_ms = int((time.perf_counter() - started_at) * 1000)
            raise ClaudeWriterProviderError(
                "Guga Claude writer returned no assistant content.",
                error_type="EmptyContent",
                elapsed_ms=elapsed_ms,
            )

        return WriterResult(
            content=content,
            model=str(data.get("model") or self.model),
            response_id=data.get("id"),
            usage=data.get("usage") or {},
            raw=data,
        )

    async def _post_chat_completion(self, *, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
        url = self._endpoint("/chat/completions")
        attempts = self.max_transport_retries + 1
        started_at = time.perf_counter()
        for attempt in range(1, attempts + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(connect=30.0, read=self.timeout_seconds, write=60.0, pool=30.0),
                    limits=httpx.Limits(max_keepalive_connections=0, max_connections=5),
                ) as client:
                    response = await client.post(
                        url,
                        json=payload,
                        headers=headers,
                    )
                    response.raise_for_status()
                    return response.json()
            except httpx.HTTPStatusError as exc:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                preview = _redact_sensitive_text(exc.response.text[:500], secrets=[self.api_key])
                raise ClaudeWriterProviderError(
                    (
                        "Claude writer upstream returned HTTP "
                        f"{exc.response.status_code}. Check GUGA_CLAUDE_BASE_URL, "
                        "GUGA_CLAUDE_MODEL, and provider compatibility."
                    ),
                    error_type=type(exc).__name__,
                    status_code=exc.response.status_code,
                    response_text_preview=preview,
                    disconnected=False,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc
            except (httpx.RemoteProtocolError, httpx.ReadError) as exc:
                if attempt < attempts:
                    continue
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                raise ClaudeWriterProviderError(
                    (
                        "Claude writer upstream disconnected before sending a full response. "
                        "The request used non-streaming chat completions with Connection: close "
                        "and retried once for transport compatibility; check upstream relay "
                        "compatibility or model routing."
                    ),
                    error_type=type(exc).__name__,
                    disconnected=True,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc
            except (httpx.ConnectError, httpx.TimeoutException) as exc:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                raise ClaudeWriterProviderError(
                    "Claude writer connection failed or timed out. Check base_url, network, and upstream availability.",
                    error_type=type(exc).__name__,
                    disconnected=False,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc
            except httpx.HTTPError as exc:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                raise ClaudeWriterProviderError(
                    "Claude writer HTTP request failed before a valid response was parsed.",
                    error_type=type(exc).__name__,
                    disconnected=False,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc
            except ValueError as exc:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                raise ClaudeWriterProviderError(
                    "Claude writer upstream returned a non-JSON response.",
                    error_type=type(exc).__name__,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc

        raise ClaudeWriterProviderError(
            "Claude writer request failed without a response.",
            error_type="UnknownWriterProviderError",
            disconnected=True,
            attempts=attempts,
        )

    def _serialize_message(self, message: ChatMessage | dict[str, str]) -> dict[str, str]:
        if isinstance(message, ChatMessage):
            return {"role": message.role, "content": message.content}
        return {
            "role": str(message.get("role", "user")),
            "content": str(message.get("content", "")),
        }

    def _endpoint(self, path: str) -> str:
        normalized_path = path if path.startswith("/") else f"/{path}"
        if self.base_url.endswith("/v1"):
            return f"{self.base_url}{normalized_path}"
        return f"{self.base_url}/v1{normalized_path}"


def _redact_sensitive_text(value: str, *, secrets: Sequence[str] | None = None) -> str:
    redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", value)
    for secret in secrets or []:
        if secret and len(secret) >= 8:
            redacted = redacted.replace(secret, "[REDACTED]")
    return redacted


def build_guga_writer_messages(prompt: str) -> list[ChatMessage]:
    """Mirror the old writer script's system contract."""

    return [
        ChatMessage(
            role="system",
            content=(
                "You are the writing node for Guga AI Lab. Follow the user prompt, "
                "respect all fact boundaries, and do not invent facts."
            ),
        ),
        ChatMessage(role="user", content=prompt),
    ]
