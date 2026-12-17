from io import BytesIO

import httpx
import pytest
from PIL import Image

from app.services.background_removal import (
    BackgroundRemovalError,
    ClearBackdropProvider,
)


def _png_bytes(mode="RGBA", color=(10, 20, 30, 128)):
    buf = BytesIO()
    Image.new(mode, (24, 24), color).save(buf, format="PNG")
    return buf.getvalue()


def _provider(handler, **kwargs):
    return ClearBackdropProvider(
        api_key="cb-test-key",
        model="fast",
        transport=httpx.MockTransport(handler),
        **kwargs,
    )


@pytest.fixture(autouse=True)
def _no_sleep(monkeypatch):
    monkeypatch.setattr("app.services.background_removal.time.sleep", lambda seconds: None)


def _rgb():
    return Image.new("RGB", (24, 24), (50, 60, 70))


def test_remove_returns_validated_rgba_and_records_model_used():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["api_key"] = request.headers.get("x-api-key")
        seen["field"] = b'name="image"' in request.content
        return httpx.Response(
            200, content=_png_bytes(), headers={"x-model-used": "fast"}
        )

    provider = _provider(handler)
    result = provider.remove(_rgb())

    assert result.mode == "RGBA"
    assert provider.last_model_used == "fast"
    assert "model=fast" in seen["url"]
    assert seen["api_key"] == "cb-test-key"
    assert seen["field"] is True


def test_auth_failure_is_not_retried():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(401, json={"error": "bad key"})

    provider = _provider(handler)
    with pytest.raises(BackgroundRemovalError) as excinfo:
        provider.remove(_rgb())
    assert excinfo.value.code == "clearbackdrop_auth_failed"
    assert calls == 1


def test_rate_limit_retries_then_succeeds():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(429, json={"error": "slow down"})
        return httpx.Response(200, content=_png_bytes())

    provider = _provider(handler)
    result = provider.remove(_rgb())
    assert result.mode == "RGBA"
    assert calls == 3


def test_server_error_exhausts_retries_as_unavailable():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(503, text="down")

    provider = _provider(handler)
    with pytest.raises(BackgroundRemovalError) as excinfo:
        provider.remove(_rgb())
    assert excinfo.value.code == "clearbackdrop_unavailable"
    assert calls == 3


def test_network_error_exhausts_retries_as_unavailable():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        raise httpx.ConnectError("refused", request=request)

    provider = _provider(handler)
    with pytest.raises(BackgroundRemovalError) as excinfo:
        provider.remove(_rgb())
    assert excinfo.value.code == "clearbackdrop_unavailable"
    assert calls == 3


def test_non_png_response_is_invalid_and_not_retried():
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200, content=b"not an image")

    provider = _provider(handler)
    with pytest.raises(BackgroundRemovalError) as excinfo:
        provider.remove(_rgb())
    assert excinfo.value.code == "clearbackdrop_invalid_image"
    assert calls == 1


def test_fully_opaque_png_is_rejected():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=_png_bytes(mode="RGB", color=(200, 200, 200)))

    provider = _provider(handler)
    with pytest.raises(BackgroundRemovalError) as excinfo:
        provider.remove(_rgb())
    assert excinfo.value.code == "clearbackdrop_invalid_image"
