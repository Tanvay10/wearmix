"""MINIMAL thinking config and the bounded garment-extraction verification."""

from unittest.mock import patch

import httpx
import pytest
from PIL import Image

from app.services.ai_service import AIService


def _install_http(monkeypatch, handler):
    captured = {}

    async def fake_request(self, method, url, *args, **kwargs):
        captured["url"] = str(url)
        captured["json"] = kwargs.get("json")
        return handler(str(url), kwargs.get("json"))

    monkeypatch.setattr(httpx.AsyncClient, "request", fake_request)
    return captured


def _ok(text='{"garments": []}'):
    return httpx.Response(
        200,
        json={
            "candidates": [{"content": {"parts": [{"text": text}]}}],
            "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 30},
        },
    )


class TestThinkingConfig:
    @pytest.mark.asyncio
    async def test_minimal_thinking_is_sent_to_gemini(self, monkeypatch):
        captured = _install_http(monkeypatch, lambda url, body: _ok())
        service = AIService()

        content, error, _ = await service._call_with_fallback(
            [{"role": "user", "content": "tag this"}], "tags"
        )

        assert error is None and content
        thinking = captured["json"]["generationConfig"]["thinkingConfig"]
        assert thinking == {"thinkingLevel": "minimal"}
        assert captured["json"]["generationConfig"]["responseMimeType"] == "application/json"

    @pytest.mark.asyncio
    async def test_thinking_config_dropped_once_when_rejected(self, monkeypatch):
        calls = []

        def handler(url, body):
            calls.append(body)
            if "thinkingConfig" in body["generationConfig"]:
                return httpx.Response(400, text='{"error": "thinkingConfig is not supported"}')
            return _ok()

        _install_http(monkeypatch, handler)
        service = AIService()

        content, error, _ = await service._call_with_fallback(
            [{"role": "user", "content": "tag this"}], "tags"
        )

        assert error is None and content
        assert "thinkingConfig" in calls[0]["generationConfig"]
        assert "thinkingConfig" not in calls[-1]["generationConfig"]


class TestGarmentVerification:
    def _image(self):
        return Image.new("RGB", (120, 160), (120, 30, 30))

    @pytest.mark.asyncio
    async def test_verdict_parsed_with_usage_and_cost(self, monkeypatch):
        service = AIService()
        verdict_json = (
            '{"verdict": "incomplete", "issues": ["missing left sleeve"], "confidence": 0.82}'
        )
        call = pytest.importorskip("unittest.mock").AsyncMock(
            return_value=(verdict_json, None, None)
        )

        async def fake_call(messages, task_name, **kwargs):
            service._last_usage_tokens = (2_000, 100)
            return verdict_json, None, None

        with patch.object(service, "_call_with_fallback", side_effect=fake_call) as mocked:
            result = await service.verify_garment_extraction(
                self._image(), "sweater", ["fragmented_mask"]
            )

        mocked.assert_awaited_once()
        args, kwargs = mocked.call_args
        assert args[1] == "garment verification"
        assert kwargs["max_tokens"] == 256
        assert result["verdict"] == "incomplete"
        assert result["issues"] == ["missing left sleeve"]
        assert result["confidence"] == 0.82
        assert result["input_tokens"] == 2_000
        assert result["output_tokens"] == 100
        assert result["latency_ms"] >= 0
        assert result["estimated_cost_inr"] > 0

    @pytest.mark.asyncio
    async def test_unparseable_reply_is_unverified(self):
        service = AIService()

        async def fake_call(messages, task_name, **kwargs):
            return "sorry, I cannot answer that", None, None

        with patch.object(service, "_call_with_fallback", side_effect=fake_call):
            result = await service.verify_garment_extraction(self._image(), "hat", ["face_included"])
        assert result["verdict"] == "unverified"
        assert result["error"] == "UNPARSEABLE_VERDICT"

    @pytest.mark.asyncio
    async def test_failed_call_is_unverified_with_error(self):
        service = AIService()

        class _Boom(RuntimeError):
            code = "AI_UNREACHABLE"

        async def fake_call(messages, task_name, **kwargs):
            return None, _Boom("down"), None

        with patch.object(service, "_call_with_fallback", side_effect=fake_call):
            result = await service.verify_garment_extraction(self._image(), "pants")
        assert result["verdict"] == "unverified"
        assert result["error"] == "AI_UNREACHABLE"
