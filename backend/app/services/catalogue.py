"""Catalogue image rendering: the deterministic local product-photo output.

Takes an extracted transparent garment cutout and renders the standard
e-commerce presentation: garment trimmed to its true bounds, edge-antialiased,
resized with a white-composited (halo-free) pipeline, centred on a
1024x1024 pure-white canvas at a category-aware consistent scale, with a
subtle contact shadow drawn only on background pixels, as WebP quality 90.

Original garment pixels only — no generative reconstruction, nothing
invented. CATALOGUE_VERSION travels with each render so a configuration
change can trigger an explicit re-render. `assess_catalogue_source` reports
mask/texture metrics so suspicious silhouette-only sources can be flagged
for review (never auto-rejected: plain garments are legitimate).
"""

import logging
from io import BytesIO

from PIL import Image, ImageChops, ImageFilter

logger = logging.getLogger(__name__)

CATALOGUE_SIZE = 1024
CATALOGUE_VERSION = "v4"
CATALOGUE_BACKGROUND = (255, 255, 255)
DEFAULT_FIT = 0.85

# Occupancy per category: long garments use nearly the whole frame; wide or
# short items (headwear, footwear, bags, accessories) get more breathing room.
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

# Vertical optical anchor (fraction of leftover space above the garment).
# Footwear and headwear read better slightly off dead-centre, like real
# product pages; everything else is centred.
_ANCHOR_BY_CATEGORY = {
    "shoes": 0.58,
    "sneakers": 0.58,
    "boots": 0.58,
    "sandals": 0.58,
    "hat": 0.46,
    "cap": 0.46,
    "beanie": 0.46,
}


def fit_for(garment_type: str | None) -> float:
    return _FIT_BY_CATEGORY.get((garment_type or "").strip().lower(), DEFAULT_FIT)


def anchor_for(garment_type: str | None) -> float:
    return _ANCHOR_BY_CATEGORY.get((garment_type or "").strip().lower(), 0.5)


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


def _refine_alpha(alpha: Image.Image) -> Image.Image:
    """Antialias blocky parsing edges (masks are often NEAREST-upscaled).

    A 1px-class blur only softens the step edges; thin straps/cuffs a couple
    of pixels wide remain visible. No thresholding, so no valid pixels are
    discarded.
    """
    return alpha.filter(ImageFilter.GaussianBlur(1.2))


def _composite_on_white(rgb: Image.Image, alpha: Image.Image) -> Image.Image:
    rgba = Image.merge("RGBA", (*rgb.split(), alpha))
    white = Image.new("RGBA", rgb.size, (*CATALOGUE_BACKGROUND, 255))
    return Image.alpha_composite(white, rgba).convert("RGB")


def _draw_contact_shadow(canvas: Image.Image, alpha: Image.Image, offset: tuple[int, int]) -> None:
    """Paint a subtle shadow under the garment onto the canvas, in place.

    Offset + blurred copy of the garment alpha at low opacity, drawn ONLY
    where the garment is not (no garment pixel is ever altered) and feathered
    so canvas corners stay pure white. Deterministic.
    """
    placed = Image.new("L", canvas.size, 0)
    placed.paste(alpha, offset)
    shadow = Image.new("L", canvas.size, 0)
    shadow.paste(alpha, (offset[0] + 4, offset[1] + 9))
    shadow = shadow.filter(ImageFilter.GaussianBlur(16))
    shadow = ImageChops.subtract(shadow, placed)
    # ~9% opacity: a hint of depth, not a fake studio set.
    shadow = shadow.point(lambda v: int(v * 24 / 255))
    canvas.paste(Image.new("RGB", canvas.size, (0, 0, 0)), (0, 0), shadow)


def assess_catalogue_source(cutout_rgba: Image.Image) -> dict:
    """Cheap quality metrics for a garment cutout before rendering.

    foreground_pixels, colour diversity (quantized), texture energy (edge
    response over garment pixels), mask fill ratio and boundary touch.
    `suspect_silhouette` is True only for a nearly-flat single-colour blob
    with no interior texture AND a near-solid mask — a real photographed
    garment (even plain black) has shading and edge detail. It flags for
    review; it never rejects.
    """
    image = cutout_rgba.convert("RGBA")
    alpha = image.split()[3]
    bbox = alpha.getbbox()
    if bbox is None:
        return {
            "foreground_pixels": 0,
            "color_diversity": 0,
            "texture_energy": 0.0,
            "fill_ratio": 0.0,
            "boundary_touch": 0.0,
            "suspect_silhouette": True,
        }
    garment = image.crop(bbox)
    mask = garment.split()[3].point(lambda v: 255 if v > 25 else 0)
    fg = sum(1 for v in mask.getdata() if v)
    area = max(1, (bbox[2] - bbox[0]) * (bbox[3] - bbox[1]))

    rgb = garment.convert("RGB")
    quantized = rgb.quantize(colors=64) if rgb.size[0] * rgb.size[1] <= 262144 else rgb.resize((256, 256)).quantize(colors=64)
    seen: set[int] = set()
    q_rgb = quantized.convert("RGB")
    mpx = mask.load()
    qpx = q_rgb.load()
    for y in range(q_rgb.height):
        for x in range(q_rgb.width):
            if mpx[x, y]:
                seen.add(qpx[x, y])
    diversity = len(seen)

    edges = rgb.convert("L").filter(ImageFilter.FIND_EDGES)
    epx = edges.load()
    total = 0
    count = 0
    for y in range(edges.height):
        for x in range(edges.width):
            if mpx[x, y]:
                total += epx[x, y]
                count += 1
    texture = total / max(1, count)

    boundary = 0.0
    if mask.size[0] and mask.size[1]:
        border = [mpx[x, 0] for x in range(mask.size[0])]
        border += [mpx[x, mask.size[1] - 1] for x in range(mask.size[0])]
        border += [mpx[0, y] for y in range(mask.size[1])]
        border += [mpx[mask.size[0] - 1, y] for y in range(mask.size[1])]
        boundary = sum(1 for v in border if v) / len(border)

    suspect = fg > 0 and diversity < 8 and texture < 2.0 and fg / area > 0.9
    return {
        "foreground_pixels": fg,
        "color_diversity": diversity,
        "texture_energy": round(texture, 2),
        "fill_ratio": round(fg / area, 3),
        "boundary_touch": round(boundary, 3),
        "suspect_silhouette": suspect,
    }


def render_catalogue_image(
    cutout_rgba: Image.Image,
    *,
    garment_type: str | None = None,
    shadow: bool = True,
    enhance: bool = True,
) -> bytes:
    """Render one garment cutout as the standard 1024x1024 catalogue WebP.

    Enhancement (local CPU matting/sharpen, optional ONNX super-resolution)
    runs first when enabled; it never changes garment design, only edge
    quality and detail already present in the source.
    """
    garment = cutout_rgba if cutout_rgba.mode == "RGBA" else cutout_rgba.convert("RGBA")
    if enhance:
        from app.services.catalogue_enhance import enhance_cutout

        garment, _metrics = enhance_cutout(garment, garment_type=garment_type)
    garment = _trim_with_pad(garment)
    alpha = _refine_alpha(garment.split()[3])
    rgb = _composite_on_white(garment.convert("RGB"), alpha)

    target = int(CATALOGUE_SIZE * fit_for(garment_type))
    scale = min(target / garment.width, target / garment.height)
    new_size = (max(1, round(garment.width * scale)), max(1, round(garment.height * scale)))
    # Resize the white-composited RGB (correct edge blending toward the final
    # background) and the alpha separately (for paste mask + shadow).
    rgb = rgb.resize(new_size, Image.Resampling.LANCZOS)
    alpha = alpha.resize(new_size, Image.Resampling.LANCZOS)

    canvas = Image.new("RGB", (CATALOGUE_SIZE, CATALOGUE_SIZE), CATALOGUE_BACKGROUND)
    spare_y = CATALOGUE_SIZE - garment.height * scale
    offset = (
        (CATALOGUE_SIZE - rgb.width) // 2,
        int(spare_y * anchor_for(garment_type)),
    )
    if shadow:
        _draw_contact_shadow(canvas, alpha, offset)
    canvas.paste(rgb, offset, alpha)

    out = BytesIO()
    canvas.save(out, format="WEBP", quality=90, method=6)
    return out.getvalue()
