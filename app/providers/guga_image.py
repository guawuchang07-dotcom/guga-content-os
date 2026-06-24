"""GPT Image 2 / LCONAI adapter for Guga visual generation."""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx

from app.core.config import settings


@dataclass
class ImageGenerationResult:
    image_url: str
    file_path: Path
    model: str
    endpoint: str
    source_type: str
    usage: dict[str, Any] = field(default_factory=dict)
    revised_prompt: str | None = None
    response_id: str | None = None


class GugaImageProviderError(RuntimeError):
    """Structured, key-safe image provider failure."""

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


class GugaImageProvider:
    """OpenAI Images-compatible adapter with reference-image edit support."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        output_dir: str | Path = "static/images/guga",
        timeout_seconds: float = 300.0,
        max_transport_retries: int = 1,
    ):
        self.base_url = (base_url or settings.lconai_base_url).rstrip("/")
        self.api_key = api_key if api_key is not None else settings.lconai_api_key
        legacy_image_model = os.getenv("IMAGE_MODEL", "")
        legacy_guga_model = legacy_image_model if legacy_image_model.startswith("gpt-image") else ""
        self.model = model or os.getenv("GUGA_IMAGE_MODEL") or legacy_guga_model or settings.guga_image_model
        self.output_dir = Path(output_dir)
        self.timeout_seconds = timeout_seconds
        self.max_transport_retries = max(0, int(max_transport_retries))

    def is_configured(self) -> bool:
        return bool(self.base_url and self.api_key and self.model)

    async def generate(
        self,
        *,
        prompt: str,
        size: str = "1024x1024",
        quality: str | None = None,
        reference_image: str | Path | None = None,
        output_prefix: str = "guga_image",
    ) -> ImageGenerationResult:
        if not self.is_configured():
            raise RuntimeError("Guga image provider is not configured. Set LCONAI_BASE_URL, LCONAI_API_KEY, and IMAGE_MODEL.")

        if reference_image:
            endpoint_path = "/images/edits"
            data = await self._post_edit(
                prompt=prompt,
                size=size,
                quality=quality,
                reference_image=Path(reference_image),
            )
        else:
            endpoint_path = "/images/generations"
            data = await self._post_generation(prompt=prompt, size=size, quality=quality)

        self._raise_for_upstream_error_payload(data)
        image_bytes, source_type, revised_prompt = await self._extract_image_bytes(data)
        file_path = self._save_image(image_bytes, output_prefix=output_prefix)

        return ImageGenerationResult(
            image_url=self._to_static_url(file_path),
            file_path=file_path,
            model=str(data.get("model") or self.model),
            endpoint=self._endpoint(endpoint_path),
            source_type=source_type,
            usage=data.get("usage") or {},
            revised_prompt=revised_prompt,
            response_id=data.get("id"),
        )

    async def _post_generation(self, *, prompt: str, size: str, quality: str | None) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "prompt": prompt,
            "n": 1,
            "size": size,
        }
        if quality:
            payload["quality"] = quality

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Connection": "close",
        }
        return await self._post_with_retry(
            endpoint_path="/images/generations",
            headers=headers,
            json=payload,
        )

    async def _post_edit(
        self,
        *,
        prompt: str,
        size: str,
        quality: str | None,
        reference_image: Path,
    ) -> dict[str, Any]:
        if not reference_image.exists():
            raise FileNotFoundError(f"Reference image not found: {reference_image}")

        mime_type = mimetypes.guess_type(str(reference_image))[0] or "image/png"
        files = {
            "image": (reference_image.name, reference_image.read_bytes(), mime_type),
        }
        data = {
            "model": self.model,
            "prompt": prompt,
            "size": size,
            "n": "1",
        }
        if quality:
            data["quality"] = quality

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Connection": "close",
        }
        return await self._post_with_retry(
            endpoint_path="/images/edits",
            headers=headers,
            data=data,
            files=files,
        )

    async def _post_with_retry(self, *, endpoint_path: str, headers: dict[str, str], **kwargs: Any) -> dict[str, Any]:
        url = self._endpoint(endpoint_path)
        attempts = self.max_transport_retries + 1
        started_at = time.perf_counter()
        for attempt in range(1, attempts + 1):
            try:
                async with httpx.AsyncClient(
                    timeout=httpx.Timeout(connect=30.0, read=self.timeout_seconds, write=120.0, pool=30.0),
                    limits=httpx.Limits(max_keepalive_connections=0, max_connections=5),
                ) as client:
                    response = await client.post(url, headers=headers, **kwargs)
                    response.raise_for_status()
                    data = response.json()
                    self._raise_for_upstream_error_payload(data, elapsed_ms=int((time.perf_counter() - started_at) * 1000), attempts=attempt)
                    return data
            except httpx.HTTPStatusError as exc:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                preview = _redact_sensitive_text(exc.response.text[:500], secrets=[self.api_key])
                raise GugaImageProviderError(
                    f"LCONAI image upstream returned HTTP {exc.response.status_code}.",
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
                raise GugaImageProviderError(
                    (
                        "LCONAI image upstream disconnected before sending a full response. "
                        "The request used Connection: close and retried once for transport compatibility."
                    ),
                    error_type=type(exc).__name__,
                    disconnected=True,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc
            except (httpx.ConnectError, httpx.TimeoutException) as exc:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                raise GugaImageProviderError(
                    "LCONAI image connection failed or timed out. Check base_url, network, and upstream availability.",
                    error_type=type(exc).__name__,
                    disconnected=False,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc
            except httpx.HTTPError as exc:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                raise GugaImageProviderError(
                    "LCONAI image HTTP request failed before a valid response was parsed.",
                    error_type=type(exc).__name__,
                    disconnected=False,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc
            except ValueError as exc:
                elapsed_ms = int((time.perf_counter() - started_at) * 1000)
                raise GugaImageProviderError(
                    "LCONAI image upstream returned a non-JSON response.",
                    error_type=type(exc).__name__,
                    disconnected=False,
                    elapsed_ms=elapsed_ms,
                    attempts=attempt,
                ) from exc

        raise GugaImageProviderError(
            "LCONAI image request failed without a response.",
            error_type="UnknownImageProviderError",
            disconnected=True,
            attempts=attempts,
        )

    def _raise_for_upstream_error_payload(
        self,
        response_data: dict[str, Any],
        *,
        elapsed_ms: int | None = None,
        attempts: int = 1,
    ) -> None:
        if not isinstance(response_data, dict) or "error" not in response_data:
            return
        error = response_data.get("error")
        if isinstance(error, dict):
            message = str(error.get("message") or error.get("error_message") or "LCONAI image upstream returned an error.")
            error_type = str(error.get("type") or error.get("code") or "UpstreamImageError")
            status_code = _coerce_int(error.get("status") or error.get("status_code") or error.get("http_status"))
            preview_payload = {
                key: value
                for key, value in {
                    "message": error.get("message"),
                    "type": error.get("type"),
                    "param": error.get("param"),
                    "code": error.get("code"),
                    "request_id": error.get("request_id") or error.get("requestId"),
                }.items()
                if value not in (None, "")
            }
        else:
            message = str(error or "LCONAI image upstream returned an error.")
            error_type = "UpstreamImageError"
            status_code = None
            preview_payload = {"error": message}

        preview = _redact_sensitive_text(
            json.dumps(preview_payload, ensure_ascii=False)[:800],
            secrets=[self.api_key],
        )
        raise GugaImageProviderError(
            f"LCONAI image upstream returned an error: {message}",
            error_type=error_type,
            status_code=status_code,
            response_text_preview=preview,
            disconnected=False,
            elapsed_ms=elapsed_ms,
            attempts=attempts,
        )

    async def _extract_image_bytes(self, response_data: dict[str, Any]) -> tuple[bytes, str, str | None]:
        item = self._first_image_item(response_data)
        if item is None:
            preview = _redact_sensitive_text(str(response_data)[:800], secrets=[self.api_key])
            raise GugaImageProviderError(
                "LCONAI image upstream returned a response without image data.",
                error_type="MissingImageData",
                response_text_preview=preview,
                disconnected=False,
            )

        if isinstance(item, str):
            if item.startswith("data:"):
                header, encoded = item.split(",", 1)
                return base64.b64decode(encoded), "data_url", None
            return base64.b64decode(item), "base64_string", None

        revised_prompt = item.get("revised_prompt") or item.get("prompt")
        if item.get("b64_json"):
            return base64.b64decode(item["b64_json"]), "b64_json", revised_prompt
        if item.get("image_base64"):
            return base64.b64decode(item["image_base64"]), "image_base64", revised_prompt
        if item.get("url"):
            async with httpx.AsyncClient(
                timeout=60.0,
                headers={"Connection": "close"},
                limits=httpx.Limits(max_keepalive_connections=0, max_connections=5),
            ) as client:
                image_response = await client.get(item["url"])
                image_response.raise_for_status()
                return image_response.content, "url", revised_prompt

        raise RuntimeError(f"Unsupported image response item shape: {str(item)[:500]}")

    def _first_image_item(self, response_data: dict[str, Any]) -> Any:
        for key in ("data", "images", "output"):
            value = response_data.get(key)
            if isinstance(value, list) and value:
                return value[0]
        return None

    def _save_image(self, image_bytes: bytes, *, output_prefix: str) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        file_path = self.output_dir / f"{output_prefix}_{timestamp}_{unique_id}.png"
        file_path.write_bytes(image_bytes)
        return file_path

    def _endpoint(self, path: str) -> str:
        normalized_path = path if path.startswith("/") else f"/{path}"
        if self.base_url.endswith("/v1"):
            return f"{self.base_url}{normalized_path}"
        return f"{self.base_url}/v1{normalized_path}"

    def _to_static_url(self, file_path: Path) -> str:
        normalized = file_path.as_posix()
        marker = "static/"
        if marker in normalized:
            return f"/static/{normalized.split(marker, 1)[1]}"
        return str(file_path)


def _redact_sensitive_text(value: str, *, secrets: list[str] | None = None) -> str:
    redacted = re.sub(r"Bearer\s+[A-Za-z0-9._~+/=-]+", "Bearer [REDACTED]", value)
    redacted = re.sub(r"(api[_-]?key=)[^&\s]+", r"\1[REDACTED]", redacted, flags=re.IGNORECASE)
    for secret in secrets or []:
        if secret and len(secret) >= 8:
            redacted = redacted.replace(secret, "[REDACTED]")
    return redacted


def _coerce_int(value: Any) -> int | None:
    try:
        if value in (None, ""):
            return None
        return int(value)
    except (TypeError, ValueError):
        return None
