from io import BytesIO
from uuid import uuid4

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

    def test_shoes_map_includes_left_right_and_feet(self):
        labels = labels_for_garment("sneakers")
        assert labels is not None
        assert {"left-shoe", "right-shoe", "feet"} <= set(labels)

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

    def test_segformer_default(self, monkeypatch):
        from app.services import human_parsing as hp

        hp._provider = None
        monkeypatch.setattr(
            hp,
            "get_settings",
            lambda: Settings(human_parsing_enabled=True, human_parsing_provider="segformer"),
        )
        provider = hp.get_human_parsing_provider()
        assert isinstance(provider, hp.SegFormerHumanParsing)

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

    def test_unknown_provider_falls_back_to_segformer(self, monkeypatch):
        # A stale .env value (e.g. the removed "fashn") must degrade to the
        # default SegFormer provider, never break extraction jobs.
        from app.services import human_parsing as hp

        hp._provider = None
        monkeypatch.setattr(
            hp,
            "get_settings",
            lambda: Settings(human_parsing_enabled=True, human_parsing_provider="fashn"),
        )
        provider = hp.get_human_parsing_provider()
        assert isinstance(provider, hp.SegFormerHumanParsing)
