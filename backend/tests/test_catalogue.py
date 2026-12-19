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
    # image edge, so its scale differs by a couple of source pixels (~9 canvas px).
    for a, b in zip(b_padded, b_tight):
        assert abs(a - b) <= 12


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


def _textured_garment(w: int = 220, h: int = 320) -> Image.Image:
    import random

    rng = random.Random(42)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = img.load()
    for y in range(3, h - 2):
        for x in range(3, w - 2):
            base = 90 + int(50 * ((x // 9 + y // 7) % 2))
            jitter = rng.randint(-25, 25)
            px[x, y] = (
                max(0, min(255, base + jitter)),
                max(0, min(255, base // 2 + jitter)),
                max(0, min(255, 40 + jitter)),
                255,
            )
    return img


def _variance(rgb: Image.Image) -> float:
    grey = rgb.convert("L")
    px = list(grey.getdata())
    mean = sum(px) / len(px)
    return sum((v - mean) ** 2 for v in px) / len(px)


def test_textured_garment_keeps_texture():
    source = _textured_garment()
    rgb = _decode(render_catalogue_image(source))
    assert _variance(rgb) > 100  # texture survives compositing and resize


def test_pure_black_garment_stays_black():
    rgb = _decode(render_catalogue_image(_garment(200, 300, color=(0, 0, 0, 255))))
    center = rgb.getpixel((512, 512))
    assert max(center) <= 8, center


def test_white_garment_not_darkened_or_recoloured():
    rgb = _decode(render_catalogue_image(_garment(200, 300, color=(252, 252, 252, 255))))
    darkest = min(min(px) for px in rgb.getdata())
    assert darkest >= 200  # only the faint shadow may darken anything
    # Placement still happened: the shadow proves the garment was drawn.
    assert darkest < 255


def test_fully_transparent_input_renders_blank_white_canvas():
    data = render_catalogue_image(Image.new("RGBA", (100, 100), (0, 0, 0, 0)))
    rgb = _decode(data)
    assert rgb.size == (CATALOGUE_SIZE, CATALOGUE_SIZE)
    assert set(rgb.getdata()) == {(255, 255, 255)}


def test_thin_strap_survives_rendering():
    img = _garment(120, 300)
    draw = ImageDraw.Draw(img)
    draw.rectangle([58, 0, 61, 10], fill=(180, 30, 30, 255))  # 4px strap above body
    rgb = _decode(render_catalogue_image(img))
    bbox = _strong_bbox(rgb)
    # The 4px strap extends the detected extent above the body-only bbox.
    # It is a few source pixels, so expect a small but strict extension.
    body_only = _strong_bbox(_decode(render_catalogue_image(_garment(120, 300))))
    assert bbox[1] < body_only[1] - 2
    # And the strap pixels themselves are visible (not clipped to white).
    strap = rgb.getpixel((512, bbox[1] + 1))
    assert min(strap) < 230


def test_hard_alpha_edge_is_antialiased():
    rgb = _decode(render_catalogue_image(_garment(300, 300), shadow=False))
    row = [rgb.getpixel((x, 512))[0] for x in range(rgb.width)]
    reds = [v for v in row if v < 255]
    assert reds
    # Intermediate values exist between garment red and white background.
    assert any(30 < v < 200 for v in reds)


def test_quality_gate_flags_flat_silhouette_not_textured():
    from app.services.catalogue import assess_catalogue_source

    flat = assess_catalogue_source(_garment(200, 300))
    textured = assess_catalogue_source(_textured_garment())
    assert flat["suspect_silhouette"] is True
    assert flat["color_diversity"] < 8
    assert textured["suspect_silhouette"] is False
    assert textured["texture_energy"] > flat["texture_energy"]
    assert textured["color_diversity"] > flat["color_diversity"]


def test_quality_gate_plain_black_garment_flagged_but_renderable():
    # A solid black garment flags for review but still renders (never rejected).
    from app.services.catalogue import assess_catalogue_source

    metrics = assess_catalogue_source(_garment(200, 300, color=(0, 0, 0, 255)))
    assert metrics["suspect_silhouette"] is True
    rgb = _decode(render_catalogue_image(_garment(200, 300, color=(0, 0, 0, 255))))
    assert max(rgb.getpixel((512, 512))) <= 8
