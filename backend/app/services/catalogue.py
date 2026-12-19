"""Catalogue image rendering: the deterministic local product-photo output.

Takes an extracted transparent garment cutout and renders the standard
e-commerce presentation: garment trimmed to its true bounds, centred on a
1024x1024 pure-white canvas at a category-aware consistent scale, aspect
ratio preserved, with a subtle contact shadow drawn only on background
pixels, as WebP quality 90. Original garment pixels only — no generative
reconstruction, nothing invented. CATALOGUE_VERSION travels with each render
so a configuration change can trigger an explicit re-render.
"""

import logging
from io import BytesIO

from PIL import Image, ImageChops, ImageFilter

logger = logging.getLogger(__name__)

CATALOGUE_SIZE = 1024
CATALOGUE_VERSION = "v2"
CATALOGUE_BACKGROUND = (255, 255, 255)
DEFAULT_FIT = 0.85

# Occupancy per category: long garments use nearly the whole frame; wide or
# short items (headwear, footwear, bags, accessories) get more breathing room
# so they read as product shots instead of edge-to-edge crops.
_FIT_BY_CATEGORY = {
    "hat": 0.78,
    "cap": 0.78,
    "beanie": 0.78,
    "shoes": 0.78,
    "sneakers": 0.78,
    "boots": 0.78,
    "sandals": 0.78,
    "bag": 0.80,
    "handbag": 0.80,
    "tote": 0.80,
    "backpack": 0.80,
    "tie": 0.80,
    "belt": 0.82,
    "watch": 0.75,
}


def fit_for(garment_type: str | None) -> float:
    return _FIT_BY_CATEGORY.get((garment_type or "").strip().lower(), DEFAULT_FIT)


def _trim_with_pad(garment: Image.Image) -> Image.Image:
    bbox = garment.split()[3].getbbox()
    if bbox is None or bbox == (0, 0, garment.width, garment.height):
        return garment
    pad_x = max(2, int((bbox[2] - bbox[0]) * 0.02))
    pad_y = max(2, int((bbox[3] - bbox[1]) * 0.02))
    return garment.crop(
        (
            max(0, bbox[0] - pad_x),
            max(0, bbox[1] - pad_y),
            min(garment.width, bbox[2] + pad_x),
            min(garment.height, bbox[3] + pad_y),
        )
    )


def _draw_contact_shadow(canvas: Image.Image, garment: Image.Image, offset: tuple[int, int]) -> None:
    """Paint a subtle shadow under the garment onto the canvas, in place.

    Offset + blurred copy of the garment alpha at low opacity, drawn ONLY
    where the garment is not (so no garment pixel is ever altered) and
    feathered so the canvas corners stay pure white. Deterministic.
    """
    alpha = garment.split()[3]
    placed = Image.new("L", canvas.size, 0)
    placed.paste(alpha, offset)
    shadow = Image.new("L", canvas.size, 0)
    shadow.paste(alpha, (offset[0] + 4, offset[1] + 9))
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    shadow = ImageChops.subtract(shadow, placed)
    # ~9% opacity keeps it a hint of depth rather than a fake studio setup.
    shadow = shadow.point(lambda v: int(v * 24 / 255))
    canvas.paste(Image.new("RGB", canvas.size, (0, 0, 0)), (0, 0), shadow)


def render_catalogue_image(
    cutout_rgba: Image.Image,
    *,
    garment_type: str | None = None,
    shadow: bool = True,
) -> bytes:
    """Render one garment cutout as the standard 1024x1024 catalogue WebP."""
    garment = cutout_rgba if cutout_rgba.mode == "RGBA" else cutout_rgba.convert("RGBA")
    garment = _trim_with_pad(garment)

    target = int(CATALOGUE_SIZE * fit_for(garment_type))
    scale = min(target / garment.width, target / garment.height)
    garment = garment.resize(
        (max(1, round(garment.width * scale)), max(1, round(garment.height * scale))),
        Image.Resampling.LANCZOS,
    )

    canvas = Image.new("RGB", (CATALOGUE_SIZE, CATALOGUE_SIZE), CATALOGUE_BACKGROUND)
    offset = ((CATALOGUE_SIZE - garment.width) // 2, (CATALOGUE_SIZE - garment.height) // 2)
    if shadow:
        _draw_contact_shadow(canvas, garment, offset)
    canvas.paste(garment, offset, garment.split()[3])

    out = BytesIO()
    canvas.save(out, format="WEBP", quality=90, method=6)
    return out.getvalue()
