"""Ollama client contract and AIService routing (mock transport, no live model)."""

import asyncio
import json
from unittest.mock import patch

import httpx
import pytest
from PIL import Image

from app.services.ollama_service import (
    OllamaChatResult,
    OllamaClient,
    OllamaError,
    OllamaMessage,
)


def _chat_reply(text='{"garments": []}', *, prompt=100, out=20):
    return httpx.Response(
        200,
        json={
            "model": "qwen3-vl:2b",
            "message": {"role": "assistant", "content": text},
            "prompt_eval_count": prompt,
            "eval_count": out,
            "done_reason": "stop",
        },
    )


def _client(handler) -> OllamaClient:
    return OllamaClient(
        base_url="http://ollama.test:11434",
        model="qwen3-vl:2b",
        timeout=5,
        max_retries=1,
        transport=httpx.MockTransport(handler),
    )


def _handler_factory(records, *, ps_models=None, generate_ok=True, chat=None):
    def handler(request: httpx.Request) -> httpx.Response:
        records.append(request.url.path)
        if request.url.path == "/api/ps":
            return httpx.Response(200, json={"models": ps_models or []})
        if request.url.path == "/api/generate":
            return httpx.Response(200, json={"response": "", "done": True})
        if request.url.path == "/api/chat":
            return chat(request) if chat else _chat_reply()
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "qwen3-vl:2b"}]})
        return httpx.Response(404, json={"error": "not found"})

    return handler


class TestOllamaClient:
    @pytest.mark.asyncio
    async def test_chat_success_records_tokens_and_latency(self):
        records = []
        client = _client(_handler_factory(records))
        result = await client.chat([OllamaMessage(role="user", content="hi")])
        assert result.text == '{"garments": []}'
        assert result.prompt_tokens == 100 and result.output_tokens == 20
        assert result.latency_ms >= 0
        assert result.as_metadata()["estimated_cost_inr"] == 0.0
        assert "/api/chat" in records

    @pytest.mark.asyncio
    async def test_payload_options_and_keep_alive(self):
        captured = {}

        def handler(request):
            if request.url.path == "/api/chat":
                captured.update(json.loads(request.content))
            return _handler_factory([])(request)

        client = _client(handler)
        await client.chat([OllamaMessage(role="user", content="hi")], max_tokens=256)
        assert captured["stream"] is False
        assert captured["keep_alive"]
        assert captured["options"]["num_ctx"]
        assert captured["options"]["num_predict"] == 256
        assert "format" not in captured

    @pytest.mark.asyncio
    async def test_image_message_is_base64_without_data_prefix(self):
        captured = {}

        def handler(request):
            if request.url.path == "/api/chat":
                captured.update(json.loads(request.content))
            return _handler_factory([])(request)

        client = _client(handler)
        await client.chat(
            [OllamaMessage(role="user", content="look", images=("QUJD",))]
        )
        assert captured["messages"][0]["images"] == ["QUJD"]

    @pytest.mark.asyncio
    async def test_json_mode_sets_format_and_validates(self):
        captured = {}

        def handler(request):
            if request.url.path == "/api/chat":
                captured.update(json.loads(request.content))
            return _handler_factory([])(request)

        client = _client(handler)
        parsed, usage = await client.chat_json([OllamaMessage(role="user", content="json")])
        assert captured["format"] == "json"
        assert parsed == {"garments": []}
        assert usage.model == "qwen3-vl:2b"

    @pytest.mark.asyncio
    async def test_invalid_json_reply_is_typed_error(self):
        client = _client(lambda r: _chat_reply("not json at all") if r.url.path == "/api/chat" else _handler_factory([])(r))
        with pytest.raises(OllamaError) as excinfo:
            await client.chat_json([OllamaMessage(role="user", content="json")])
        assert excinfo.value.code == "ollama_invalid_json"

    @pytest.mark.asyncio
    async def test_500_retried_then_succeeds(self):
        calls = {"chat": 0}

        def handler(request):
            if request.url.path == "/api/chat":
                calls["chat"] += 1
                if calls["chat"] == 1:
                    return httpx.Response(500, json={"error": "boom"})
                return _chat_reply()
            return _handler_factory([])(request)

        client = _client(handler)
        result = await client.chat([OllamaMessage(role="user", content="hi")])
        assert result.text
        assert calls["chat"] == 2

    @pytest.mark.asyncio
    async def test_missing_model_not_retried(self):
        calls = {"chat": 0}

        def handler(request):
            if request.url.path == "/api/chat":
                calls["chat"] += 1
                return httpx.Response(404, json={"error": "model not found"})
            return _handler_factory([])(request)

        client = _client(handler)
        with pytest.raises(OllamaError) as excinfo:
            await client.chat([OllamaMessage(role="user", content="hi")])
        assert excinfo.value.code == "ollama_model_missing"
        assert calls["chat"] == 1

    @pytest.mark.asyncio
    async def test_concurrent_first_requests_load_model_once(self):
        records = []

        def handler(request):
            records.append(request.url.path)
            if request.url.path == "/api/ps":
                return httpx.Response(200, json={"models": []})
            if request.url.path == "/api/generate":
                return httpx.Response(200, json={"response": "", "done": True})
            return _chat_reply()

        client = _client(handler)
        await asyncio.gather(
            *(client.chat([OllamaMessage(role="user", content=str(i))]) for i in range(5))
        )
        assert records.count("/api/generate") == 1

    @pytest.mark.asyncio
    async def test_already_running_model_not_reloaded(self):
        records = []
        client = _client(_handler_factory(records, ps_models=[{"name": "qwen3-vl:2b"}]))
        await client.chat([OllamaMessage(role="user", content="hi")])
        assert "/api/generate" not in records

    @pytest.mark.asyncio
    async def test_health_reports_model_presence(self):
        client = _client(_handler_factory([]))
        health = await client.health()
        assert health["status"] == "healthy"
        assert health["endpoints"][0]["name"] == "ollama"

        down = _client(lambda r: httpx.Response(500))
        assert (await down.health())["status"] == "unhealthy"


class TestAIServiceRouting:
    @pytest.mark.asyncio
    async def test_call_ollama_converts_messages_and_sets_usage(self):
        from app.services.ai_service import AIService

        service = AIService()
        seen = {}

        class _FakeClient:
            async def chat(self, messages, *, json_mode=False, max_tokens=None):
                seen["messages"] = messages
                seen["json_mode"] = json_mode
                seen["max_tokens"] = max_tokens
                return OllamaChatResult(
                    text='{"garments": []}', model="qwen3-vl:2b", latency_ms=5,
                    prompt_tokens=50, output_tokens=10,
                )

        messages = [
            {"role": "system", "content": "detect garments"},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,QUJD"}},
                    {"type": "text", "text": "find garments"},
                ],
            },
        ]
        with patch("app.services.ollama_service.get_ollama_client", return_value=_FakeClient()):
            content, error, _ = await service._call_ollama(messages, "garment detection", 512)

        assert error is None and content == '{"garments": []}'
        assert seen["json_mode"] is True
        assert seen["max_tokens"] == 512
        assert seen["messages"][0].role == "system"
        assert seen["messages"][1].images == ("QUJD",)
        assert service._last_usage_tokens == (50, 10)

    @pytest.mark.asyncio
    async def test_call_ollama_maps_errors(self):
        from app.services.ai_service import AIService, AIUnusableResponseError

        service = AIService()

        class _FailingClient:
            async def chat(self, messages, *, json_mode=False, max_tokens=None):
                raise OllamaError("ollama_model_missing", "Model not available")

        with patch("app.services.ollama_service.get_ollama_client", return_value=_FailingClient()):
            content, error, _ = await service._call_ollama(
                [{"role": "user", "content": "hi"}], "tags", 128
            )
        assert content is None
        assert isinstance(error, AIUnusableResponseError)
        assert "ollama_model_missing" in str(error)

    def test_config_defaults_to_ollama(self):
        from app.config import Settings

        defaults = Settings.model_fields
        assert defaults["ai_provider"].default == "ollama"
        assert defaults["ollama_model"].default == "qwen3-vl:2b"
        assert defaults["ollama_base_url"].default == "http://ollama:11434"
