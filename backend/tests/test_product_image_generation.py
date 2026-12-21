from io import BytesIO
from uuid import uuid4

import httpx
import pytest
from PIL import Image

from app.config import Settings
from app.services import product_image_generation as pp
from app.services.human_parsing import labels_for_garment


def _png_bytes(size=(40, 30), color=(20, 30, 40, 255)):
    buf = BytesIO()
    Image.new("RGBA", size, color).save(buf, format="PNG")
    return buf.getvalue()


class TestLocalProvider:
    @pytest.mark.asyncio
    async def test_generate_prepares_reference_locally(self):
        service = pp.LocalProductImageProvider()
        result = await service.generate(_png_bytes(size=(200, 100)), "shirt", user_id=uuid4())
        assert result.width <= 1024 and result.height <= 1024
        assert (result.input_width, result.input_height) == (200, 100)
        with Image.open(BytesIO(result.image_bytes)) as out:
            out.verify()

    @pytest.mark.asyncio
    async def test_disabled_provider_raises(self):
        service = pp.DisabledProductImageProvider()
        with pytest.raises(pp.ProductImageError) as excinfo:
            await service.generate(_png_bytes(), "shirt", user_id=uuid4())
        assert excinfo.value.code == "product_image_disabled"

    def test_get_provider_local_and_disabled(self, monkeypatch):
        monkeypatch.setattr(pp, "get_settings", lambda: Settings(product_image_provider="local"))
        assert isinstance(pp.get_product_image_provider(), pp.LocalProductImageProvider)
        monkeypatch.setattr(pp, "get_settings", lambda: Settings(product_image_provider="disabled"))
        assert isinstance(pp.get_product_image_provider(), pp.DisabledProductImageProvider)

    def test_get_provider_never_returns_gemini(self, monkeypatch):
        # A legacy .env with the paid provider must resolve to disabled,
        # never silently spend on image generation.
        monkeypatch.setattr(pp, "get_settings", lambda: Settings(product_image_provider="gemini"))
        assert isinstance(pp.get_product_image_provider(), pp.DisabledProductImageProvider)


class _FakeResponse:
    def __init__(self, payload, status_code):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            request = httpx.Request("POST", "https://api.meta.ai/v1/images/edits")
            raise httpx.HTTPStatusError(
                "error",
                request=request,
                response=httpx.Response(
                    self.status_code,
                    request=request,
                    json=self._payload if isinstance(self._payload, dict) else None,
                ),
            )

    def json(self):
        return self._payload


class _FakeMetaClient:
    calls: list = []
    payload: dict = {}
    status: int = 200

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return False

    async def post(self, url, json=None, headers=None):
        _FakeMetaClient.calls.append({"url": url, "json": json, "headers": headers})
        return _FakeResponse(_FakeMetaClient.payload, _FakeMetaClient.status)


class TestMetaProvider:
    def _provider(self, **kwargs):
        return pp.MetaMuseImageProvider(api_key=kwargs.pop("api_key", "test-key"), **kwargs)

    @pytest.mark.asyncio
    async def test_generate_posts_cutout_and_returns_image(self, monkeypatch):
        import base64

        output = _png_bytes(size=(64, 48))
        _FakeMetaClient.payload = {"data": [{"b64_json": base64.b64encode(output).decode()}]}
        _FakeMetaClient.status = 200
        _FakeMetaClient.calls = []
        monkeypatch.setattr(pp.httpx, "AsyncClient", _FakeMetaClient)

        result = await self._provider().generate(_png_bytes(), "sweater", user_id=uuid4())

        assert (result.width, result.height) == (64, 48)
        call = _FakeMetaClient.calls[0]
        assert call["url"] == "https://api.meta.ai/v1/images/edits"
        assert call["headers"]["Authorization"] == "Bearer test-key"
        body = call["json"]
        assert body["model"] == "muse-image-2.0"
        assert body["images"][0]["image_url"].startswith("data:image/png;base64,")
        assert "sweater" in body["prompt"]
        assert body["safety_identifier"]

    @pytest.mark.asyncio
    async def test_generate_sends_context_image_when_given(self, monkeypatch):
        import base64

        output = _png_bytes(size=(64, 48))
        _FakeMetaClient.payload = {"data": [{"b64_json": base64.b64encode(output).decode()}]}
        _FakeMetaClient.status = 200
        _FakeMetaClient.calls = []
        monkeypatch.setattr(pp.httpx, "AsyncClient", _FakeMetaClient)

        await self._provider().generate(
            _png_bytes(), "hat", user_id=uuid4(), context_bytes=_png_bytes()
        )

        body = _FakeMetaClient.calls[0]["json"]
        assert len(body["images"]) == 2
        assert "@Image2" in body["prompt"]

    @pytest.mark.asyncio
    async def test_missing_key_is_disabled(self, monkeypatch):
        monkeypatch.setattr(pp, "get_settings", lambda: Settings(meta_api_key=None))
        with pytest.raises(pp.ProductImageError) as excinfo:
            await pp.MetaMuseImageProvider().generate(_png_bytes(), "shirt", user_id=uuid4())
        assert excinfo.value.code == "product_image_disabled"

    @pytest.mark.asyncio
    async def test_http_error_becomes_coded_error(self, monkeypatch):
        _FakeMetaClient.payload = {}
        _FakeMetaClient.status = 429
        monkeypatch.setattr(pp.httpx, "AsyncClient", _FakeMetaClient)
        with pytest.raises(pp.ProductImageError) as excinfo:
            await self._provider().generate(_png_bytes(), None, user_id=uuid4())
        assert excinfo.value.code == "product_image_provider_error"

    @pytest.mark.asyncio
    async def test_content_policy_rejection_gets_its_own_code(self, monkeypatch):
        # Blocked requests are never billed, so this code settles at zero cost.
        _FakeMetaClient.payload = {"error": {"code": "content_policy_violation"}}
        _FakeMetaClient.status = 400
        monkeypatch.setattr(pp.httpx, "AsyncClient", _FakeMetaClient)
        with pytest.raises(pp.ProductImageError) as excinfo:
            await self._provider().generate(_png_bytes(), None, user_id=uuid4())
        assert excinfo.value.code == "product_image_content_policy"

    @pytest.mark.asyncio
    async def test_malformed_response_becomes_coded_error(self, monkeypatch):
        _FakeMetaClient.payload = {"data": []}
        _FakeMetaClient.status = 200
        monkeypatch.setattr(pp.httpx, "AsyncClient", _FakeMetaClient)
        with pytest.raises(pp.ProductImageError) as excinfo:
            await self._provider().generate(_png_bytes(), None, user_id=uuid4())
        assert excinfo.value.code == "product_image_bad_response"

    def test_get_provider_meta_image(self, monkeypatch):
        monkeypatch.setattr(
            pp, "get_settings", lambda: Settings(product_image_provider="meta_image")
        )
        assert isinstance(pp.get_product_image_provider(), pp.MetaMuseImageProvider)

    def test_estimate_converts_per_image_usd_to_inr(self, monkeypatch):
        monkeypatch.setattr(
            pp,
            "get_settings",
            lambda: Settings(
                meta_image_usd_per_image=0.01,
                ai_usd_to_inr=92.5,
                product_image_estimate_inr=0,
            ),
        )
        assert pp.product_image_estimate_inr() == pytest.approx(0.925, abs=0.01)

    def test_estimate_honours_explicit_override(self, monkeypatch):
        monkeypatch.setattr(
            pp,
            "get_settings",
            lambda: Settings(product_image_estimate_inr=3, meta_image_usd_per_image=0.01),
        )
        assert pp.product_image_estimate_inr() == 3


class TestHashAndPrepare:
    def test_hash_varies_with_model_and_bytes(self):
        a = pp.cache_source_hash(b"img", model="local")
        b = pp.cache_source_hash(b"img", model="other")
        c = pp.cache_source_hash(b"other", model="local")
        assert len({a, b, c}) == 3

    def test_prepare_reference_trims_transparent_margins(self):
        canvas = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
        for y in range(150, 250):
            for x in range(160, 240):
                canvas.putpixel((x, y), (120, 20, 30, 255))
        buf = BytesIO()
        canvas.save(buf, format="PNG")

        prepared, in_w, in_h = pp._prepare_reference(buf.getvalue())
        assert (in_w, in_h) == (400, 400)
        with Image.open(BytesIO(prepared)) as out:
            assert out.width < 140 and out.height < 140
            assert out.convert("RGB").getpixel((out.width // 2, out.height // 2)) == (120, 20, 30)
            assert out.convert("RGB").getpixel((0, 0)) == (255, 255, 255)


class TestGarmentLabels:
    def test_upper_garments_map_to_top_and_upper_clothes(self):
        labels = labels_for_garment("sweater")
        assert labels is not None
        assert {"upper-clothes", "top"} <= set(labels)

    def test_shoes_map_includes_both_schp_shoe_labels(self):
        labels = labels_for_garment("sneakers")
        assert labels is not None
        assert {"left-shoe", "right-shoe"} <= set(labels)

    def test_unmapped_type_returns_none(self):
        assert labels_for_garment("tie") is None
        assert labels_for_garment(None) is None


class TestHumanParsingSelection:
    def test_disabled_returns_none(self, monkeypatch):
        from app.services import human_parsing as hp

        hp._provider = None
        monkeypatch.setattr(
            hp,
            "get_settings",
            lambda: Settings(human_parsing_enabled=False),
        )
        assert hp.get_human_parsing_provider() is None

    def test_schp_is_the_default_provider(self, monkeypatch):
        from app.services import human_parsing as hp

        hp._provider = None
        monkeypatch.setattr(
            hp,
            "get_settings",
            lambda: Settings(human_parsing_enabled=True),
        )
        provider = hp.get_human_parsing_provider()
        assert isinstance(provider, hp.LocalSCHPProvider)

    def test_schp_selection(self, monkeypatch):
        from app.services import human_parsing as hp

        hp._provider = None
        monkeypatch.setattr(
            hp,
            "get_settings",
            lambda: Settings(human_parsing_enabled=True, human_parsing_provider="schp"),
        )
        provider = hp.get_human_parsing_provider()
        assert isinstance(provider, hp.LocalSCHPProvider)

    def test_unknown_provider_falls_back_to_schp(self, monkeypatch):
        # A stale .env value (e.g. the removed "segformer" or "fashn") must
        # degrade to SCHP ONNX, never break extraction jobs.
        from app.services import human_parsing as hp

        hp._provider = None
        monkeypatch.setattr(
            hp,
            "get_settings",
            lambda: Settings(human_parsing_enabled=True, human_parsing_provider="fashn"),
        )
        provider = hp.get_human_parsing_provider()
        assert isinstance(provider, hp.LocalSCHPProvider)
