"""Local catalogue enhancement: matting, decontamination, optional ONNX SR."""

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app.config import Settings
from app.services import catalogue_enhance as ce
from app.services.catalogue import CATALOGUE_SIZE, CATALOGUE_VERSION, render_catalogue_image


def _patch_settings(monkeypatch, **kwargs):
    monkeypatch.setattr(ce, "get_settings", lambda: Settings(**kwargs))


def _garment(w: int = 200, h: int = 300, color=(180, 30, 30)) -> Image.Image:
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, w - 21, h - 21], fill=(*color, 255))
    draw.rectangle([19, 19, w - 20, h - 20], outline=(255, 255, 255, 128), width=1)
    return img


def _alpha_values(image: Image.Image) -> set[int]:
    return set(image.split()[3].getdata())


class _FakeInput:
    name = "input"


class _FakeSession:
    """Minimal ESRGAN-like session: returns the input at 2x."""

    def get_inputs(self):
        return [_FakeInput()]

    def run(self, output_names, feed):
        x = feed["input"]
        return [np.repeat(np.repeat(x, 2, axis=2), 2, axis=3)]


def test_off_provider_leaves_image_untouched(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="off")
    source = _garment()
    result, metrics = ce.enhance_cutout(source)
    assert result is source
    assert metrics["provider"] == "off"


def test_classical_matte_softens_hard_edge(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="classical")
    source = _garment()
    result, metrics = ce.enhance_cutout(source)
    assert result.size == source.size
    assert result.mode == "RGBA"
    assert metrics["provider"] == "classical"
    # Guided matting produces a gradient of alphas, not just 0/128/255.
    assert len(_alpha_values(result)) > len(_alpha_values(source))


def test_opaque_core_is_preserved(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="classical", catalogue_sharpen=0)
    source = _garment(color=(60, 90, 140))
    result, _ = ce.enhance_cutout(source)
    core = result.getpixel((100, 150))
    assert core[3] == 255
    assert all(abs(core[i] - (60, 90, 140)[i]) <= 2 for i in range(3))


def test_decontamination_recovers_garment_colour_from_white_blend():
    # A 50% alpha edge pixel observed as the red/white blend unmixes to red.
    red = (180, 30, 30)
    blend = tuple(round(0.5 * r + 0.5 * 255) for r in red)
    img = Image.new("RGBA", (4, 4), (*red, 255))
    img.putpixel((0, 0), (*blend, 128))
    out = ce._decontaminate(img)
    px = out.getpixel((0, 0))
    assert px[3] == 128
    assert all(abs(px[i] - red[i]) <= 6 for i in range(3)), px


def test_enhancement_is_deterministic(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="classical")
    first, _ = ce.enhance_cutout(_garment())
    second, _ = ce.enhance_cutout(_garment())
    assert first.tobytes() == second.tobytes()


def test_onnx_without_model_skips_and_still_renders(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="onnx", catalogue_sr_model_path="")
    source = _garment()
    result, metrics = ce.enhance_cutout(source)
    assert metrics["sr"] == "model_missing"
    assert result.size == source.size  # classical stage still ran


def test_onnx_session_upscales_before_final_resize(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="onnx")
    source = _garment()
    result, metrics = ce.enhance_cutout(source, sr_session=_FakeSession())
    assert metrics["sr"] == "applied_2.0x2.0"
    assert result.size == (source.width * 2, source.height * 2)


def test_onnx_skips_oversized_input(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="onnx", catalogue_sr_max_input=128)
    source = _garment(300, 300)
    result, metrics = ce.enhance_cutout(source, sr_session=_FakeSession())
    assert metrics["sr"] == "input_too_large"
    assert result.size == source.size


def test_fully_transparent_input_survives(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="classical")
    blank = Image.new("RGBA", (50, 50), (0, 0, 0, 0))
    result, _ = ce.enhance_cutout(blank)
    assert set(result.getdata()) == {(0, 0, 0, 0)}


def test_renderer_applies_enhancement_and_stays_square(monkeypatch):
    _patch_settings(monkeypatch, catalogue_enhance_provider="classical")
    data = render_catalogue_image(_garment())
    with Image.open(__import__("io").BytesIO(data)) as out:
        assert out.size == (CATALOGUE_SIZE, CATALOGUE_SIZE)
    assert CATALOGUE_VERSION == "v4"


def test_renderer_can_disable_enhancement():
    data = render_catalogue_image(_garment(), enhance=False)
    with Image.open(__import__("io").BytesIO(data)) as out:
        assert out.size == (CATALOGUE_SIZE, CATALOGUE_SIZE)
