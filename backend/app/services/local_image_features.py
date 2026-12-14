"""Deterministic CPU image helpers; these functions never make hosted API calls."""

import hashlib
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError

PALETTE = {
    "black": (25, 25, 25), "white": (245, 245, 240), "gray": (128, 128, 128),
    "navy": (35, 50, 90), "blue": (56, 105, 170), "light blue": (135, 180, 215),
    "brown": (125, 82, 53), "beige": (205, 185, 150), "cream": (235, 225, 200),
    "red": (170, 48, 48), "burgundy": (105, 25, 48), "pink": (220, 150, 170),
    "purple": (120, 75, 140), "green": (60, 115, 80), "olive": (115, 115, 60),
    "yellow": (220, 185, 65), "orange": (220, 120, 45), "multicolor": (125, 115, 115),
}


def canonical_sha256(image_bytes: bytes, *, max_side: int = 1024) -> str:
    with Image.open(BytesIO(image_bytes)) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
        image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="JPEG", quality=88, optimize=True)
        return hashlib.sha256(output.getvalue()).hexdigest()


def dominant_colors(image_bytes: bytes, *, limit: int = 3) -> list[str]:
    """Estimate colors from a small center crop; no model or remote request involved."""
    try:
        with Image.open(BytesIO(image_bytes)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((96, 96), Image.Resampling.BILINEAR)
            w, h = image.size
            crop = image.crop((w // 6, h // 8, w - w // 6, h - h // 8)).quantize(
                colors=8, method=Image.Quantize.FASTOCTREE
            ).convert("RGB")
            samples = crop.getcolors(maxcolors=96 * 96) or []
    except (OSError, ValueError, UnidentifiedImageError):
        return []
    colors: list[str] = []
    for _, rgb in sorted(samples, reverse=True):
        nearest = min(PALETTE, key=lambda name: sum((int(rgb[i]) - PALETTE[name][i]) ** 2 for i in range(3)))
        if nearest not in colors:
            colors.append(nearest)
        if len(colors) >= limit:
            break
    return colors


def cosine_similarity(left: list[float], right: list[float]) -> float:
    if not left or len(left) != len(right):
        return 0.0
    dot = sum(a * b for a, b in zip(left, right))
    left_norm = sum(a * a for a in left) ** 0.5
    right_norm = sum(b * b for b in right) ** 0.5
    return dot / (left_norm * right_norm) if left_norm and right_norm else 0.0
