"""Catalogue renderer: framing, category fit, shadow, determinism, WebP."""

from io import BytesIO

import pytest
from PIL import Image, ImageChops, ImageDraw

from app.services.catalogue import (
    CATALOGUE_SIZE,
    CATALOGUE_VERSION,
    fit_for,
    render_catalogue_image,
)

WHITE = Image.new("RGB", (CATALOGUE_SIZE, CATALOGUE_SIZE), (255, 255, 255))


def _garment(w: int, h: int, color=(180, 30, 30, 255)) -> Image.Image:
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([2, 2, w - 3, h - 3], fill=color)
    return img


def _decode(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data)).convert("RGB")


def _strong_bbox(rgb: Image.Image):
    """Bbox of clearly non-white pixels (ignores the faint shadow)."""
    mask = Image.new("L", rgb.size, 0)
    mpx = mask.load()
    px = rgb.load()
    for y in range(rgb.height):
        for x in range(rgb.width):
            r, g, b = px[x, y]
            if min(r, g, b) < 215:
                mpx[x, y] = 255
    return mask.getbbox()


def test_output_is_square_webp():
    data = render_catalogue_image(_garment(200, 300))
    assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    with Image.open(BytesIO(data)) as out:
        assert out.size == (CATALOGUE_SIZE, CATALOGUE_SIZE)


def test_background_white_and_shadow_subtle():
    rgb = _decode(render_catalogue_image(_garment(200, 300)))
    assert rgb.getpixel((0, 0)) == (255, 255, 255)
    bbox = _strong_bbox(rgb)
    # Just below the hem: some shadow, but never darker than a hint.
    below = rgb.getpixel((512, min(1020, bbox[3] + 12)))
    assert 200 <= below[0] < 255


def test_shadow_can_be_disabled():
    rgb = _decode(render_catalogue_image(_garment(200, 300), shadow=False))
    bbox = _strong_bbox(rgb)
    assert rgb.getpixel((512, min(1020, bbox[3] + 12))) == (255, 255, 255)


def test_garment_is_centered():
    bbox = _strong_bbox(_decode(render_catalogue_image(_garment(200, 300))))
    cx = (bbox[0] + bbox[2]) / 2
    cy = (bbox[1] + bbox[3]) / 2
    assert abs(cx - 512) <= 3
    assert abs(cy - 512) <= 3


def test_tall_garment_uses_configured_occupancy():
    bbox = _strong_bbox(_decode(render_catalogue_image(_garment(100, 400))))
    height = bbox[3] - bbox[1]
    assert height / CATALOGUE_SIZE == pytest.approx(0.85, abs=0.02)


def test_wide_garment_preserves_aspect_ratio():
    bbox = _strong_bbox(_decode(render_catalogue_image(_garment(400, 100))))
    width = bbox[2] - bbox[0]
    height = bbox[3] - bbox[1]
    assert width / CATALOGUE_SIZE == pytest.approx(0.85, abs=0.02)
    # The drawn rect is (w-4) x (h-4): 396/96 = 4.125, preserved exactly.
    assert width / height == pytest.approx(396 / 96, abs=0.1)


def test_square_garment_stays_square():
    bbox = _strong_bbox(_decode(render_catalogue_image(_garment(200, 200))))
    w = bbox[2] - bbox[0]
    h = bbox[3] - bbox[1]
    assert abs(w - h) <= 3


def test_category_specific_fit():
    assert fit_for("hat") == pytest.approx(0.78)
    assert fit_for("sneakers") == pytest.approx(0.78)
    assert fit_for("shirt") == pytest.approx(0.85)
    bbox = _strong_garment_hat = _strong_bbox(
        _decode(render_catalogue_image(_garment(300, 150), garment_type="hat"))
    )
    width = bbox[2] - bbox[0]
    assert width / CATALOGUE_SIZE == pytest.approx(0.78, abs=0.02)


def test_transparent_margins_are_trimmed():
    padded = Image.new("RGBA", (800, 800), (0, 0, 0, 0))
    padded.paste(_garment(200, 300), (300, 250))
    tight = _garment(200, 300)
    b_padded = _strong_bbox(_decode(render_catalogue_image(padded)))
    b_tight = _strong_bbox(_decode(render_catalogue_image(tight)))
    # Framing matches within a few px; the tight input clamps its 2% pad at the
    # image edge, so its scale differs by a couple of source pixels (~6 canvas px).
    for a, b in zip(b_padded, b_tight):
        assert abs(a - b) <= 8


def test_render_is_deterministic():
    first = render_catalogue_image(_garment(150, 250))
    second = render_catalogue_image(_garment(150, 250))
    assert first == second


def test_original_colour_preserved_at_center():
    rgb = _decode(render_catalogue_image(_garment(200, 300, color=(20, 20, 20, 255))))
    center = rgb.getpixel((512, 512))
    # Dark garment stays dark (never lightened); WebP tolerance only.
    assert all(abs(c - 20) <= 6 for c in center), center


def test_version_is_recorded_constant():
    assert CATALOGUE_VERSION
