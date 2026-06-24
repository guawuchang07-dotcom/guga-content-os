import base64
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from app.providers.claude_writer import ClaudeWriterProvider, build_guga_writer_messages
from app.providers.guga_image import GugaImageProvider, GugaImageProviderError


class FakeResponse:
    def __init__(self, payload=None, content=b""):
        self._payload = payload if payload is not None else {}
        self.content = content

    def raise_for_status(self):
        return None

    def json(self):
        return self._payload


class FakeAsyncClient:
    def __init__(self, *, post_response, get_response=None):
        self.post_response = post_response
        self.get_response = get_response
        self.post_calls = []
        self.get_calls = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    async def post(self, url, **kwargs):
        self.post_calls.append({"url": url, **kwargs})
        if isinstance(self.post_response, list):
            response = self.post_response.pop(0)
        else:
            response = self.post_response
        if isinstance(response, Exception):
            raise response
        return response

    async def get(self, url, **kwargs):
        self.get_calls.append({"url": url, **kwargs})
        return self.get_response


class ClaudeWriterProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_uses_openai_chat_completions_contract(self):
        client = FakeAsyncClient(
            post_response=FakeResponse(
                {
                    "id": "chatcmpl-test",
                    "model": "claude-sonnet-test",
                    "choices": [{"message": {"content": "成稿"}}],
                    "usage": {"total_tokens": 12},
                }
            )
        )
        provider = ClaudeWriterProvider(
            base_url="https://writer.example.test/v1",
            model="claude-sonnet-test",
            api_key="secret-key",
        )

        with patch("app.providers.claude_writer.httpx.AsyncClient", return_value=client):
            result = await provider.complete(build_guga_writer_messages("写一篇"))

        self.assertEqual(result.content, "成稿")
        self.assertEqual(result.usage["total_tokens"], 12)
        call = client.post_calls[0]
        self.assertEqual(call["url"], "https://writer.example.test/v1/chat/completions")
        self.assertEqual(call["json"]["model"], "claude-sonnet-test")
        self.assertEqual(call["headers"]["Authorization"], "Bearer secret-key")


class GugaImageProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_generate_without_reference_uses_generations_endpoint(self):
        raw_png = b"fake-png"
        client = FakeAsyncClient(
            post_response=FakeResponse(
                {"data": [{"b64_json": base64.b64encode(raw_png).decode("utf-8")}]}
            )
        )

        with tempfile.TemporaryDirectory() as tmp:
            provider = GugaImageProvider(
                base_url="https://image.example.test/v1",
                api_key="image-key",
                model="gpt-image-2",
                output_dir=Path(tmp) / "static" / "images" / "guga",
            )
            with patch("app.providers.guga_image.httpx.AsyncClient", return_value=client):
                result = await provider.generate(prompt="生成封面")

        self.assertEqual(result.source_type, "b64_json")
        self.assertTrue(result.image_url.startswith("/static/images/guga/"))
        call = client.post_calls[0]
        self.assertEqual(call["url"], "https://image.example.test/v1/images/generations")
        self.assertEqual(call["json"]["model"], "gpt-image-2")
        self.assertEqual(call["headers"]["Connection"], "close")
        self.assertEqual(call["headers"]["Accept"], "application/json")

    async def test_generate_with_reference_uses_edits_endpoint(self):
        raw_png = b"fake-png"
        client = FakeAsyncClient(
            post_response=FakeResponse(
                {"data": [{"b64_json": base64.b64encode(raw_png).decode("utf-8")}]}
            )
        )

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reference = root / "persona.png"
            reference.write_bytes(b"reference")
            provider = GugaImageProvider(
                base_url="https://image.example.test/v1",
                api_key="image-key",
                model="gpt-image-2",
                output_dir=root / "static" / "images" / "guga",
            )
            with patch("app.providers.guga_image.httpx.AsyncClient", return_value=client):
                await provider.generate(prompt="生成咕嘎封面", reference_image=reference)

        call = client.post_calls[0]
        self.assertEqual(call["url"], "https://image.example.test/v1/images/edits")
        self.assertEqual(call["data"]["model"], "gpt-image-2")
        self.assertEqual(call["headers"]["Connection"], "close")
        self.assertIn("image", call["files"])

    async def test_generate_retries_once_on_disconnect(self):
        raw_png = b"fake-png"
        client = FakeAsyncClient(
            post_response=[
                httpx.RemoteProtocolError("server disconnected"),
                FakeResponse({"data": [{"b64_json": base64.b64encode(raw_png).decode("utf-8")}]})
            ]
        )

        with tempfile.TemporaryDirectory() as tmp:
            provider = GugaImageProvider(
                base_url="https://image.example.test/v1",
                api_key="image-key",
                model="gpt-image-2",
                output_dir=Path(tmp) / "static" / "images" / "guga",
            )
            with patch("app.providers.guga_image.httpx.AsyncClient", return_value=client):
                result = await provider.generate(prompt="重试封面")

        self.assertEqual(result.response_id, None)
        self.assertEqual(len(client.post_calls), 2)

    async def test_image_provider_raises_structured_error_for_upstream_error_payload(self):
        client = FakeAsyncClient(
            post_response=FakeResponse(
                {
                    "error": {
                        "message": "openai_error (request id: req_test)",
                        "type": "new_api_error",
                        "param": "",
                        "code": "",
                    }
                }
            )
        )

        with tempfile.TemporaryDirectory() as tmp:
            provider = GugaImageProvider(
                base_url="https://image.example.test/v1",
                api_key="image-secret-key",
                model="gpt-image-2",
                output_dir=Path(tmp) / "static" / "images" / "guga",
            )
            with patch("app.providers.guga_image.httpx.AsyncClient", return_value=client):
                with self.assertRaises(GugaImageProviderError) as raised:
                    await provider.generate(prompt="生成封面")

        error = raised.exception
        self.assertEqual(error.error_type, "new_api_error")
        self.assertIn("openai_error", str(error))
        self.assertIn("req_test", error.response_text_preview)
        self.assertNotIn("image-secret-key", error.response_text_preview)
        self.assertNotIn("No image item found", str(error))

    async def test_image_provider_missing_image_data_uses_structured_error(self):
        client = FakeAsyncClient(post_response=FakeResponse({"data": []}))

        with tempfile.TemporaryDirectory() as tmp:
            provider = GugaImageProvider(
                base_url="https://image.example.test/v1",
                api_key="image-secret-key",
                model="gpt-image-2",
                output_dir=Path(tmp) / "static" / "images" / "guga",
            )
            with patch("app.providers.guga_image.httpx.AsyncClient", return_value=client):
                with self.assertRaises(GugaImageProviderError) as raised:
                    await provider.generate(prompt="生成封面")

        self.assertEqual(raised.exception.error_type, "MissingImageData")
        self.assertIn("without image data", str(raised.exception))


if __name__ == "__main__":
    unittest.main()
