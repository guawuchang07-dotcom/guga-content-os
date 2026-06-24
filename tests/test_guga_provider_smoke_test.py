import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException
import httpx

from app.api.v1.guga_workflow import GugaProviderSmokeTestRequest, run_guga_provider_smoke_test
from app.guga.artifacts import GugaArtifactStore
from app.guga.provider_smoke_test import (
    GugaProviderSmokeTestService,
    ProviderSmokeTestConfirmationError,
)
from app.providers.claude_writer import ChatMessage, ClaudeWriterProvider, ClaudeWriterProviderError


class UnconfiguredWriterProvider:
    base_url = ""
    model = "claude-sonnet-test"
    api_key = ""

    def is_configured(self):
        return False

    async def complete(self, *args, **kwargs):  # pragma: no cover - must not be called
        raise AssertionError("unconfigured writer must not be called")


class ConfiguredWriterProvider:
    base_url = "https://writer.example.test"
    model = "claude-sonnet-test"
    api_key = "secret-writer-key"

    def __init__(self):
        self.calls = []

    def is_configured(self):
        return True

    async def complete(self, messages, *, max_tokens=4096, temperature=0.3):
        from app.providers.claude_writer import WriterResult

        self.calls.append({"messages": messages, "max_tokens": max_tokens, "temperature": temperature})
        return WriterResult(
            content="这是一次 provider smoke test 样本文案。",
            model=self.model,
            response_id="writer-smoke-id",
            usage={"prompt_tokens": 3, "completion_tokens": 5, "total_tokens": 8},
        )


class FailingWriterProvider(ConfiguredWriterProvider):
    async def complete(self, messages, *, max_tokens=4096, temperature=0.3):
        self.calls.append({"messages": messages, "max_tokens": max_tokens, "temperature": temperature})
        raise RuntimeError(f"upstream rejected Authorization Bearer {self.api_key}")


class DisconnectingWriterProvider(ConfiguredWriterProvider):
    async def complete(self, messages, *, max_tokens=4096, temperature=0.3):
        self.calls.append({"messages": messages, "max_tokens": max_tokens, "temperature": temperature})
        raise ClaudeWriterProviderError(
            "Claude writer upstream disconnected before sending a full response.",
            error_type="RemoteProtocolError",
            disconnected=True,
            elapsed_ms=321,
        )


class UnconfiguredImageProvider:
    base_url = "https://s.lconai.com/v1"
    model = "gpt-image-2"
    api_key = ""

    def is_configured(self):
        return False

    async def generate(self, *args, **kwargs):  # pragma: no cover - must not be called
        raise AssertionError("unconfigured image provider must not be called")


class ConfiguredImageProvider:
    base_url = "https://s.lconai.com/v1"
    model = "gpt-image-2"
    api_key = "secret-image-key"

    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.calls = []

    def is_configured(self):
        return True

    async def generate(self, *, prompt, size="1024x1024", quality=None, reference_image=None, output_prefix="guga_image"):
        from app.providers.guga_image import ImageGenerationResult

        self.calls.append({"prompt": prompt, "size": size, "output_prefix": output_prefix})
        self.output_dir.mkdir(parents=True, exist_ok=True)
        image_path = self.output_dir / "smoke.png"
        image_path.write_bytes(b"png")
        return ImageGenerationResult(
            image_url="/static/images/guga/smoke.png",
            file_path=image_path,
            model=self.model,
            endpoint="https://s.lconai.com/v1/images/generations",
            source_type="b64_json",
            usage={"total_tokens": 1},
            response_id="image-smoke-id",
        )


class GugaProviderSmokeTestTests(unittest.IsolatedAsyncioTestCase):
    async def test_status_reports_missing_env_names_without_key_values(self):
        service = GugaProviderSmokeTestService(
            writer_provider=ConfiguredWriterProvider(),
            image_provider=UnconfiguredImageProvider(),
        )

        status = service.get_status()
        serialized = json.dumps(status, ensure_ascii=False)

        self.assertTrue(status["writer"]["configured"])
        self.assertFalse(status["image"]["configured"])
        self.assertIn("LCONAI_API_KEY", status["image"]["missing"])
        self.assertNotIn("secret-writer-key", serialized)
        self.assertNotIn("secret-image-key", serialized)

    async def test_status_reports_workflow_mode_default_manual_only(self):
        service = GugaProviderSmokeTestService(
            writer_provider=ConfiguredWriterProvider(),
            image_provider=ConfiguredImageProvider(Path(tempfile.gettempdir())),
            workflow_real_provider_enabled=False,
        )

        status = service.get_status()

        self.assertFalse(status["workflow_real_provider_enabled"])
        self.assertEqual(status["workflow_mode"], "manual_smoke_test_only")
        self.assertEqual(status["summary"]["workflow_mode"], "manual_smoke_test_only")
        self.assertTrue(status["summary"]["real_calls_are_manual_only"])
        self.assertTrue(status["writer"]["configured"])
        self.assertTrue(status["writer"]["manual_smoke_test_only"])
        self.assertIn("普通工作流不会自动调用", status["workflow_mode_label"])
        self.assertIn("已配置，但普通工作流不会自动调用", status["writer"]["workflow_note"])

    async def test_status_reports_workflow_mode_when_real_provider_allowed(self):
        service = GugaProviderSmokeTestService(
            writer_provider=ConfiguredWriterProvider(),
            image_provider=ConfiguredImageProvider(Path(tempfile.gettempdir())),
            workflow_real_provider_enabled=True,
        )

        status = service.get_status()

        self.assertTrue(status["workflow_real_provider_enabled"])
        self.assertEqual(status["workflow_mode"], "real_provider_allowed")
        self.assertEqual(status["summary"]["workflow_mode"], "real_provider_allowed")
        self.assertFalse(status["summary"]["real_calls_are_manual_only"])
        self.assertFalse(status["writer"]["manual_smoke_test_only"])
        self.assertIn("普通工作流允许调用真实模型", status["workflow_mode_label"])
        self.assertIn("普通工作流允许最多真实调用", status["image"]["workflow_note"])

    async def test_provider_configured_is_independent_from_workflow_enabled(self):
        service = GugaProviderSmokeTestService(
            writer_provider=ConfiguredWriterProvider(),
            image_provider=UnconfiguredImageProvider(),
            workflow_real_provider_enabled=False,
        )

        status = service.get_status()

        self.assertTrue(status["writer"]["configured"])
        self.assertFalse(status["image"]["configured"])
        self.assertFalse(status["workflow_real_provider_enabled"])
        self.assertEqual(status["writer"]["workflow_mode"], "manual_smoke_test_only")
        self.assertIn("已配置", status["writer"]["workflow_note"])
        self.assertIn("尚未配置", status["image"]["workflow_note"])

    async def test_status_reports_auditable_search_boundary_independent_from_provider_config(self):
        service = GugaProviderSmokeTestService(
            writer_provider=ConfiguredWriterProvider(),
            image_provider=ConfiguredImageProvider(Path(tempfile.gettempdir())),
            workflow_real_provider_enabled=True,
        )

        status = service.get_status()
        serialized = json.dumps(status, ensure_ascii=False)

        self.assertTrue(status["writer"]["configured"])
        self.assertTrue(status["image"]["configured"])
        self.assertFalse(status["search_capability"]["auditable_search_enabled"])
        self.assertFalse(status["search_capability"]["citation_metadata_available"])
        self.assertFalse(status["search_capability"]["can_treat_model_answer_as_verified"])
        self.assertFalse(status["summary"]["auditable_search_enabled"])
        self.assertFalse(status["summary"]["citation_metadata_available"])
        self.assertIn("模型回答不等于已完成事实查证", status["search_capability"]["product_message"])
        self.assertIn("citation/source metadata", status["search_capability"]["auditable_source_policy"])
        self.assertNotIn("secret-writer-key", serialized)
        self.assertNotIn("secret-image-key", serialized)

    async def test_smoke_test_requires_explicit_cost_confirmation(self):
        provider = ConfiguredWriterProvider()
        service = GugaProviderSmokeTestService(writer_provider=provider)

        with self.assertRaises(ProviderSmokeTestConfirmationError):
            await service.run_smoke_test("writer", confirm_cost=False)

        self.assertEqual(provider.calls, [])

    async def test_unconfigured_writer_returns_skipped_and_records_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            service = GugaProviderSmokeTestService(
                store=store,
                writer_provider=UnconfiguredWriterProvider(),
            )

            result = await service.run_smoke_test("writer", confirm_cost=True)
            stored = store.read_json(result["artifact_ref"])

            self.assertEqual(result["status"], "skipped")
            self.assertFalse(result["external_called"])
            self.assertIn("GUGA_CLAUDE_BASE_URL", result["missing"])
            self.assertEqual(stored["status"], "skipped")

    async def test_configured_writer_calls_once_and_records_usage(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = ConfiguredWriterProvider()
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            service = GugaProviderSmokeTestService(store=store, writer_provider=provider)

            result = await service.run_smoke_test("writer", confirm_cost=True)
            records = service.list_results()
            stored_text = store.read_text(result["artifact_ref"])

            self.assertEqual(len(provider.calls), 1)
            self.assertEqual(provider.calls[0]["max_tokens"], 220)
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["response_id"], "writer-smoke-id")
            self.assertEqual(result["usage"]["total_tokens"], 8)
            self.assertEqual(records[0]["artifact_ref"], result["artifact_ref"])
            self.assertNotIn("secret-writer-key", stored_text)

    async def test_provider_failure_redacts_bare_key_from_result_and_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = FailingWriterProvider()
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            service = GugaProviderSmokeTestService(store=store, writer_provider=provider)

            result = await service.run_smoke_test("writer", confirm_cost=True)
            stored_text = store.read_text(result["artifact_ref"])

            self.assertEqual(result["status"], "failed")
            self.assertEqual(len(provider.calls), 1)
            self.assertNotIn("secret-writer-key", result["error_message"])
            self.assertNotIn("secret-writer-key", stored_text)
            self.assertIn("[REDACTED]", result["error_message"])

    async def test_writer_disconnect_returns_structured_error_without_key_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            provider = DisconnectingWriterProvider()
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            service = GugaProviderSmokeTestService(store=store, writer_provider=provider)

            result = await service.run_smoke_test("writer", confirm_cost=True)
            stored_text = store.read_text(result["artifact_ref"])

            self.assertEqual(result["status"], "failed")
            self.assertEqual(result["mode"], "failed")
            self.assertFalse(result["ok"])
            self.assertTrue(result["disconnected"])
            self.assertEqual(result["error_type"], "RemoteProtocolError")
            self.assertIn("Upstream disconnected", result["diagnostic_hint"])
            self.assertNotIn("secret-writer-key", json.dumps(result, ensure_ascii=False))
            self.assertNotIn("secret-writer-key", stored_text)

    async def test_configured_image_calls_once_and_records_static_url(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            provider = ConfiguredImageProvider(root / "static" / "images" / "guga")
            store = GugaArtifactStore(root=root / "artifacts")
            service = GugaProviderSmokeTestService(store=store, image_provider=provider)

            result = await service.run_smoke_test("image", confirm_cost=True)
            stored = store.read_json(result["artifact_ref"])

            self.assertEqual(len(provider.calls), 1)
            self.assertEqual(result["status"], "success")
            self.assertEqual(result["response_id"], "image-smoke-id")
            self.assertEqual(result["static_url"], "/static/images/guga/smoke.png")
            self.assertEqual(stored["usage"]["total_tokens"], 1)

    async def test_unconfigured_image_returns_skipped_and_does_not_call_provider(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = GugaArtifactStore(root=Path(tmp) / "artifacts")
            service = GugaProviderSmokeTestService(
                store=store,
                image_provider=UnconfiguredImageProvider(),
            )

            result = await service.run_smoke_test("image", confirm_cost=True)
            stored = store.read_json(result["artifact_ref"])

            self.assertEqual(result["status"], "skipped")
            self.assertFalse(result["external_called"])
            self.assertIn("LCONAI_API_KEY", result["missing"])
            self.assertEqual(stored["status"], "skipped")

    async def test_api_rejects_smoke_test_without_confirm_cost(self):
        with self.assertRaises(HTTPException) as raised:
            await run_guga_provider_smoke_test(
                GugaProviderSmokeTestRequest(provider="writer", confirm_cost=False),
                current_user=SimpleNamespace(id="local-dev", username="local-dev"),
            )

        self.assertEqual(raised.exception.status_code, 400)


class ClaudeWriterProviderTests(unittest.IsolatedAsyncioTestCase):
    def test_endpoint_normalizes_base_url_with_or_without_v1(self):
        root_provider = ClaudeWriterProvider(
            base_url="https://how88.top",
            model="claude-sonnet-test",
            api_key="secret-provider-key",
        )
        v1_provider = ClaudeWriterProvider(
            base_url="https://how88.top/v1",
            model="claude-sonnet-test",
            api_key="secret-provider-key",
        )

        self.assertEqual(
            root_provider._endpoint("/chat/completions"),
            "https://how88.top/v1/chat/completions",
        )
        self.assertEqual(
            v1_provider._endpoint("/chat/completions"),
            "https://how88.top/v1/chat/completions",
        )

    async def test_complete_sends_non_streaming_payload_and_connection_close_headers(self):
        class FakeResponse:
            status_code = 200
            text = ""

            def raise_for_status(self):
                return None

            def json(self):
                return {
                    "id": "chatcmpl-test",
                    "model": "claude-sonnet-test",
                    "choices": [{"message": {"content": "连接测试成功。"}}],
                    "usage": {"prompt_tokens": 1, "completion_tokens": 2, "total_tokens": 3},
                }

        class FakeAsyncClient:
            calls = []
            init_kwargs = []

            def __init__(self, **kwargs):
                self.init_kwargs.append(kwargs)

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def post(self, url, *, json, headers):
                self.calls.append({"url": url, "json": json, "headers": headers})
                return FakeResponse()

        provider = ClaudeWriterProvider(
            base_url="https://how88.top",
            model="claude-sonnet-test",
            api_key="secret-provider-key",
            timeout_seconds=12,
        )

        with patch("app.providers.claude_writer.httpx.AsyncClient", FakeAsyncClient):
            result = await provider.complete(
                [ChatMessage(role="user", content="ping")],
                max_tokens=64,
                temperature=0.2,
            )

        call = FakeAsyncClient.calls[0]
        self.assertEqual(call["url"], "https://how88.top/v1/chat/completions")
        self.assertIs(call["json"]["stream"], False)
        self.assertEqual(call["json"]["max_tokens"], 64)
        self.assertEqual(call["headers"]["Accept"], "application/json")
        self.assertEqual(call["headers"]["Connection"], "close")
        self.assertEqual(call["headers"]["Authorization"], "Bearer secret-provider-key")
        self.assertEqual(result.response_id, "chatcmpl-test")
        self.assertEqual(result.usage["total_tokens"], 3)
        self.assertIn("timeout", FakeAsyncClient.init_kwargs[0])
        self.assertIn("limits", FakeAsyncClient.init_kwargs[0])

    async def test_remote_protocol_error_is_structured_and_redacted(self):
        class FailingAsyncClient:
            calls = 0

            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def post(self, url, *, json, headers):
                type(self).calls += 1
                raise httpx.RemoteProtocolError(
                    "Server disconnected without sending a response. Authorization Bearer secret-provider-key"
                )

        provider = ClaudeWriterProvider(
            base_url="https://how88.top",
            model="claude-sonnet-test",
            api_key="secret-provider-key",
            timeout_seconds=12,
        )

        with patch("app.providers.claude_writer.httpx.AsyncClient", FailingAsyncClient):
            with self.assertRaises(ClaudeWriterProviderError) as raised:
                await provider.complete([{"role": "user", "content": "ping"}], max_tokens=64)

        error = raised.exception
        self.assertTrue(error.disconnected)
        self.assertEqual(error.error_type, "RemoteProtocolError")
        self.assertEqual(error.attempts, 2)
        self.assertEqual(FailingAsyncClient.calls, 2)
        self.assertNotIn("secret-provider-key", str(error))

    async def test_remote_protocol_error_retries_once_then_succeeds(self):
        class FlakyAsyncClient:
            calls = 0

            def __init__(self, **kwargs):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, exc_type, exc, tb):
                return False

            async def post(self, url, *, json, headers):
                type(self).calls += 1
                if type(self).calls == 1:
                    raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
                return self.FakeResponse()

            class FakeResponse:
                text = ""

                def raise_for_status(self):
                    return None

                def json(self):
                    return {
                        "id": "chatcmpl-retried",
                        "model": "claude-sonnet-test",
                        "choices": [{"message": {"content": "retry success"}}],
                        "usage": {"prompt_tokens": 2, "completion_tokens": 3, "total_tokens": 5},
                    }

        provider = ClaudeWriterProvider(
            base_url="https://how88.top",
            model="claude-sonnet-test",
            api_key="secret-provider-key",
            timeout_seconds=12,
        )

        with patch("app.providers.claude_writer.httpx.AsyncClient", FlakyAsyncClient):
            result = await provider.complete([{"role": "user", "content": "ping"}], max_tokens=64)

        self.assertEqual(FlakyAsyncClient.calls, 2)
        self.assertEqual(result.response_id, "chatcmpl-retried")
        self.assertEqual(result.content, "retry success")
        self.assertEqual(result.usage["total_tokens"], 5)


if __name__ == "__main__":
    unittest.main()
