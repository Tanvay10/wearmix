"""Catalogue image rendering: the deterministic local product-photo output.

Takes an extracted transparent garment cutout and renders the standard
e-commerce presentation: garment trimmed to its true bounds, centered on a
1024x1024 pure-white canvas at a consistent ~85% occupancy, aspect ratio
preserved, WebP quality 90. Original garment pixels only — no generative
reconstruction, nothing invented.
"""

import logging
from io import BytesIO

from PIL import Image

logger = logging.getLogger(__name__)

CATALOGUE_SIZE = 1024
CATALOGUE_FIT = 0.85
CATALOGUE_BACKGROUND = (255, 255, 255)


def render_catalogue_image(cutout_rgba: Image.Image) -> bytes:
    """Render one garment cutout as a 1024x1024 white-background WebP."""
    garment = cutout_rgba.copy()
    bbox = garment.split()[3].getbbox()
    if bbox is not None and bbox != (0, 0, garment.width, garment.height):
        pad_x = max(2, int((bbox[2] - bbox[0]) * 0.02))
        pad_y = max(2, int((bbox[3] - bbox[1]) * 0.02))
        box = (
            max(0, bbox[0] - pad_x),
            max(0, bbox[1] - pad_y),
            min(garment.width, bbox[2] + pad_x),
            min(garment.height, bbox[3] + pad_y),
        )
        garment = garment.crop(box)

    target = int(CATALOGUE_SIZE * CATALOGUE_FIT)
    scale = min(target / garment.width, target / garment.height)
    new_size = (max(1, round(garment.width * scale)), max(1, round(garment.height * scale)))
    garment = garment.resize(new_size, Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", (CATALOGUE_SIZE, CATALOGUE_SIZE), CATALOGUE_BACKGROUND)
    offset = ((CATALOGUE_SIZE - garment.width) // 2, (CATALOGUE_SIZE - garment.height) // 2)
    if garment.mode == "RGBA":
        canvas.paste(garment, offset, garment.split()[3])
    else:
        canvas.paste(garment.convert("RGBA"), offset)

    out = BytesIO()
    canvas.save(out, format="WEBP", quality=90, method=6)
    return out.getvalue()
