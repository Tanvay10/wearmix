"""Cut one garment out of a photo as a transparent product image.

Provider order (each step is optional and failure-tolerant):

1. The vision model's approximate polygon (see ``garment_detector``) — the outline
   of the garment itself, never a rectangle.
2. The configured background-removal provider (local rembg or hosted
   ClearBackdrop) run on the padded crop, constrained to a slightly dilated
   polygon so face, hands, phone and neighbouring garments stay outside the
   garment boundary. Without a polygon the provider alpha is the mask.
3. A feathered rectangular fallback — flagged ``needs_review`` — when neither is
   available, so a split never fails wholesale over one hard garment.

No SAM2 and no generative replacement: every output pixel comes from the user's
own photo. Results carry extraction metrics; low quality is reported, never hidden.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from io import BytesIO

from collections import deque

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

logger = logging.getLogger(__name__)

CROP_PADDING = 0.10
PREVIEW_SIZE = 1024
PREVIEW_BACKGROUND = (255, 255, 255)
PREVIEW_FIT = 0.85
MIN_GARMENT_SIDE_PX = 24
METHOD_VERSION = "polygon-provider-v2"


@dataclass(frozen=True)
class SegmentationResult:
    cutout: Image.Image  # RGBA, trimmed to the garment
    preview: Image.Image  # RGB, neutral canvas
    crop_jpeg: bytes  # padded rectangular crop (review fallback asset)
    method: str  # polygon | <provider> | polygon_<provider> | crop_fallback
    coverage: float  # share of the padded crop covered by alpha > 25
    fill: float  # alpha area / its own bounding box area
    edge_touch: float  # share of crop border covered by alpha (clipped garment?)
    quality: float  # 0..1
    needs_review: bool
    warnings: tuple[str, ...] = field(default_factory=tuple)
    cache_key: str = ""
    confidence: float | None = None

    def as_dict(self) -> dict:
        return {
            "method": self.method,
            "version": METHOD_VERSION,
            "coverage": round(self.coverage, 4),
            "fill": round(self.fill, 4),
            "edge_touch": round(self.edge_touch, 4),
            "quality": round(self.quality, 3),
            "needs_review": self.needs_review,
            "warnings": list(self.warnings),
            "cache_key": self.cache_key,
            "confidence": self.confidence,
        }


def _padded_box(image_size: tuple[int, int], left: float, top: float, width: float, height: float):
    full_w, full_h = image_size
    x0, y0 = left * full_w, top * full_h
    x1, y1 = x0 + width * full_w, y0 + height * full_h
    pad = CROP_PADDING * max(x1 - x0, y1 - y0)
    return (
        max(int(x0 - pad), 0),
        max(int(y0 - pad), 0),
        min(int(x1 + pad) + 1, full_w),
        min(int(y1 + pad) + 1, full_h),
    )


def _mask_from_polygon(
    size: tuple[int, int],
    crop_box: tuple[int, int, int, int],
    image_size: tuple[int, int],
    polygon: list[tuple[float, float]],
) -> Image.Image.Image:
    full_w, full_h = image_size
    mask = Image.new("L", size, 0)
    draw = ImageDraw.Draw(mask)
    points = [(x * full_w - crop_box[0], y * full_h - crop_box[1]) for x, y in polygon]
    draw.polygon(points, fill=255)
    return mask


def _feather(mask: Image.Image) -> Image.Image.Image:
    radius = max(1.0, min(3.0, min(mask.size) * 0.004))
    return mask.filter(ImageFilter.GaussianBlur(radius))


def _coverage(mask: Image.Image) -> float:
    hist = mask.histogram()
    total = sum(hist) or 1
    return sum(hist[26:]) / total


def _edge_touch(mask: Image.Image) -> float:
    w, h = mask.size
    if w < 3 or h < 3:
        return 0.0
    px = mask.load()
    border = [px[x, 0] for x in range(w)] + [px[x, h - 1] for x in range(w)]
    border += [px[0, y] for y in range(h)] + [px[w - 1, y] for y in range(h)]
    return sum(1 for v in border if v > 25) / len(border)


def normalize_product_image(
    cutout_rgba: Image.Image,
    *,
    size: int = PREVIEW_SIZE,
    fit: float = PREVIEW_FIT,
    background: tuple[int, int, int] = PREVIEW_BACKGROUND,
) -> Image.Image:
    """Deterministic e-commerce framing: garment centred on a clean white
    square canvas at a consistent scale, aspect preserved, never stretched.

    Every wardrobe product preview goes through this one function so all
    garments share the same visual rules (1024x1024, ~94% fit, white).
    """
    canvas = Image.new("RGB", (size, size), background)
    garment = cutout_rgba.copy()
    # Proportional resize toward the target occupancy in BOTH directions:
    # thumbnail() only shrinks, which left small garments (ties, shoes, hats
    # from small crops) as tiny specks on the canvas.
    target = int(size * fit)
    scale = min(target / garment.width, target / garment.height)
    garment = garment.resize(
        (max(1, round(garment.width * scale)), max(1, round(garment.height * scale))),
        Image.Resampling.LANCZOS,
    )
    offset = ((size - garment.width) // 2, (size - garment.height) // 2)
    if garment.mode == "RGBA":
        canvas.paste(garment, offset, garment.split()[3])
    else:
        canvas.paste(garment.convert("RGBA"), offset)
    return canvas


def compose_preview(cutout_rgba: Image.Image) -> Image.Image:
    """Centre the garment on the standard product canvas (see normalize_product_image)."""
    return normalize_product_image(cutout_rgba)


def _robust_bbox(mask: Image.Image.Image, alpha_threshold: int = 128):
    """Garment extent from row/column alpha coverage, ignoring stray specks.

    mask.getbbox() is speck-sensitive: a few stray alpha pixels far from the
    garment inflate the box and shrink the garment in frame. Projection
    coverage (a row/column counts only when >=1% of it is garment) trims
    those outliers while keeping real edges like sleeves and hems.
    """
    true_bbox = mask.getbbox()
    if true_bbox is None:
        return None
    small = mask.copy()
    small.thumbnail((256, 256), Image.Resampling.BOX)
    width, height = small.size
    if width == 0 or height == 0:
        return true_bbox
    px = small.load()
    col_counts = [0] * width
    row_counts = [0] * height
    for y in range(height):
        for x in range(width):
            if px[x, y] > alpha_threshold:
                col_counts[x] += 1
                row_counts[y] += 1
    min_col = max(2, height * 0.01)
    min_row = max(2, width * 0.01)
    cols = [x for x, c in enumerate(col_counts) if c >= min_col]
    rows = [y for y, c in enumerate(row_counts) if c >= min_row]
    if not cols or not rows:
        return true_bbox
    scale_x = mask.width / width
    scale_y = mask.height / height
    left = int(cols[0] * scale_x)
    top = int(rows[0] * scale_y)
    right = int((cols[-1] + 1) * scale_x)
    bottom = int((rows[-1] + 1) * scale_y)
    # Small safety padding, clamped to the true alpha extent.
    pad_x = max(2, int(mask.width * 0.01))
    pad_y = max(2, int(mask.height * 0.01))
    left = max(true_bbox[0], left - pad_x)
    top = max(true_bbox[1], top - pad_y)
    right = min(true_bbox[2], right + pad_x)
    bottom = min(true_bbox[3], bottom + pad_y)
    if right - left < 4 or bottom - top < 4:
        return true_bbox
    return (left, top, right, bottom)


def to_cutout_webp(cutout_rgba: Image.Image) -> bytes:
    out = BytesIO()
    # Lossless so exact garment colours survive; a transparent margin keeps the
    # alpha channel (libwebp drops it for fully opaque images) and gives the
    # garment breathing room wherever it is displayed.
    padded = ImageOps.expand(cutout_rgba.convert("RGBA"), border=16, fill=(0, 0, 0, 0))
    padded.save(out, format="WEBP", lossless=True, method=6)
    return out.getvalue()


def _assess(
    *,
    method: str,
    coverage: float,
    fill: float,
    edge_touch: float,
    confidence: float | None,
    warnings: list[str],
) -> tuple[float, bool]:
    needs_review = False
    if method == "crop_fallback":
        needs_review = True
        warnings.append("mask_unavailable")
    if coverage < 0.03:
        needs_review = True
        warnings.append("mostly_transparent")
    elif coverage > 0.97:
        needs_review = True
        warnings.append("background_not_removed")
    if edge_touch > 0.05:
        needs_review = True
        warnings.append("garment_clipped_at_edge")
    if confidence is not None and confidence < 0.45:
        needs_review = True
        warnings.append("low_detection_confidence")

    if coverage <= 0:
        coverage_score = 0.0
    elif 0.15 <= coverage <= 0.90:
        coverage_score = 1.0
    else:
        coverage_score = 0.4
    fill_score = 1.0 if 0.35 <= fill <= 1.0 else 0.5
    quality = coverage_score * 0.5 + fill_score * 0.3 + (1.0 - min(edge_touch * 4, 1.0)) * 0.2
    if confidence is not None:
        quality = quality * 0.8 + confidence * 0.2
    if needs_review:
        quality = min(quality, 0.49)
    return round(max(0.0, min(1.0, quality)), 3), needs_review


def _label_components(small: Image.Image.Image, threshold: int = 25) -> list[list[tuple[int, int]]]:
    """Connected components of alpha>threshold in a <=256px mask (BFS)."""
    width, height = small.size
    if width == 0 or height == 0:
        return []
    px = small.load()
    visited = bytearray(width * height)
    components: list[list[tuple[int, int]]] = []
    for y in range(height):
        for x in range(width):
            idx = y * width + x
            if visited[idx] or px[x, y] <= threshold:
                continue
            queue = deque([(x, y)])
            visited[idx] = 1
            pixels = [(x, y)]
            while queue:
                cx, cy = queue.popleft()
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < width and 0 <= ny < height:
                        nidx = ny * width + nx
                        if not visited[nidx] and px[nx, ny] > threshold:
                            visited[nidx] = 1
                            queue.append((nx, ny))
                            pixels.append((nx, ny))
            components.append(pixels)
    return components


def _small_copy(mask: Image.Image.Image) -> Image.Image.Image:
    small = mask.copy()
    small.thumbnail((256, 256), Image.Resampling.BOX)
    return small


def _filter_specks(mask: Image.Image.Image) -> Image.Image.Image:
    """Drop mask specks under 1% of the foreground (analysis at <=256px)."""
    small = _small_copy(mask)
    components = _label_components(small)
    total = sum(len(c) for c in components)
    if not components or total == 0:
        return mask
    keep = Image.new("L", small.size, 0)
    kpx = keep.load()
    for comp in components:
        if len(comp) >= max(2, total * 0.01):
            for x, y in comp:
                kpx[x, y] = 255
    return ImageChops.multiply(mask, keep.resize(mask.size, Image.Resampling.NEAREST))


def _significant_component_count(mask: Image.Image.Image) -> int:
    """Components worth noticing: each at least 1% of the foreground area."""
    small = _small_copy(mask)
    components = _label_components(small)
    total = sum(len(c) for c in components)
    if total == 0:
        return 0
    return sum(1 for c in components if len(c) >= max(2, total * 0.01))


def _fill_small_holes(
    mask: Image.Image.Image,
    region_mask: Image.Image.Image,
    max_hole_frac: float = 0.05,
) -> Image.Image.Image:
    """Fill small enclosed holes inside the garment region.

    Providers drop dark fabric interiors (near-black trousers, patterned
    cloth); those holes are fully enclosed by garment alpha. Exterior flood
    from the borders distinguishes real holes from background; only holes
    up to max_hole_frac of the foreground inside the region are filled, so
    genuine gaps (between arm and torso, between pant legs) stay open.
    """
    small = _small_copy(mask)
    region = _small_copy(region_mask)
    width, height = small.size
    if width == 0 or height == 0:
        return mask
    px = small.load()
    rp = region.load()
    fg_total = sum(1 for y in range(height) for x in range(width) if px[x, y] > 25)
    if fg_total == 0:
        return mask
    exterior = bytearray(width * height)
    queue: deque[tuple[int, int]] = deque()

    def seed(x: int, y: int) -> None:
        idx = y * width + x
        if not exterior[idx] and px[x, y] <= 25:
            exterior[idx] = 1
            queue.append((x, y))

    for x in range(width):
        seed(x, 0)
        seed(x, height - 1)
    for y in range(height):
        seed(0, y)
        seed(width - 1, y)
    while queue:
        cx, cy = queue.popleft()
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < width and 0 <= ny < height:
                nidx = ny * width + nx
                if not exterior[nidx] and px[nx, ny] <= 25:
                    exterior[nidx] = 1
                    queue.append((nx, ny))

    # Hole candidates: not exterior, not foreground, inside the garment region.
    hole_alpha = Image.new("L", (width, height), 0)
    hpx = hole_alpha.load()
    for y in range(height):
        for x in range(width):
            if not exterior[y * width + x] and px[x, y] <= 25 and rp[x, y] > 128:
                hpx[x, y] = 255
    fill = Image.new("L", (width, height), 0)
    fpx = fill.load()
    for comp in _label_components(hole_alpha):
        if len(comp) <= max_hole_frac * fg_total:
            for x, y in comp:
                fpx[x, y] = 255
    filled = ImageChops.lighter(
        mask,
        ImageChops.multiply(fill.resize(mask.size, Image.Resampling.NEAREST), region_mask),
    )
    return filled


def _inpaint_garment_holes(rgba: Image.Image.Image, max_hole_frac: float = 0.05) -> Image.Image.Image:
    """Fill enclosed interior holes with surrounding garment colour (diffusion).

    Ghost-mannequin finishing: where a hand or phone occluded the garment,
    the parsing mask has a genuine hole. Filling it by diffusing colour
    inward from the surrounding garment pixels (deterministic, uses only
    pixels already present — invents no design, print or pattern) yields the
    clean standalone presentation. Holes over max_hole_frac of the garment
    stay open and surface via the coverage/review gates instead.
    """
    import numpy as np

    alpha = rgba.split()[3]
    small_alpha = _small_copy(alpha)
    width, height = small_alpha.size
    if width == 0 or height == 0:
        return rgba
    px = small_alpha.load()
    fg_total = sum(1 for y in range(height) for x in range(width) if px[x, y] > 25)
    if fg_total == 0:
        return rgba

    exterior = bytearray(width * height)
    queue: deque[tuple[int, int]] = deque()

    def seed(x: int, y: int) -> None:
        idx = y * width + x
        if not exterior[idx] and px[x, y] <= 25:
            exterior[idx] = 1
            queue.append((x, y))

    for x in range(width):
        seed(x, 0)
        seed(x, height - 1)
    for y in range(height):
        seed(0, y)
        seed(width - 1, y)
    while queue:
        cx, cy = queue.popleft()
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < width and 0 <= ny < height:
                nidx = ny * width + nx
                if not exterior[nidx] and px[nx, ny] <= 25:
                    exterior[nidx] = 1
                    queue.append((nx, ny))

    hole_alpha = Image.new("L", (width, height), 0)
    hpx = hole_alpha.load()
    for y in range(height):
        for x in range(width):
            if not exterior[y * width + x] and px[x, y] <= 25:
                hpx[x, y] = 255
    fill_small = Image.new("L", (width, height), 0)
    fpx = fill_small.load()
    any_hole = False
    for comp in _label_components(hole_alpha):
        if len(comp) <= max_hole_frac * fg_total:
            any_hole = True
            for x, y in comp:
                fpx[x, y] = 255
    if not any_hole:
        return rgba

    work = rgba.resize((width, height), Image.Resampling.BICUBIC).convert("RGB")
    filled = np.array(work).astype(np.float32)
    hole = np.array(fill_small) > 0
    for _ in range(160):
        padded = np.pad(filled, ((1, 1), (1, 1), (0, 0)), mode="edge")
        avg = (
            padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]
        ) / 4.0
        filled[hole] = avg[hole]
    fill_img = Image.fromarray(np.clip(filled, 0, 255).astype("uint8")).resize(
        rgba.size, Image.Resampling.BICUBIC
    )
    out_arr = np.array(rgba)
    hole_full = np.array(fill_small.resize(rgba.size, Image.Resampling.NEAREST)) > 0
    fill_arr = np.array(fill_img)
    out_arr[hole_full, 0] = fill_arr[hole_full, 0]
    out_arr[hole_full, 1] = fill_arr[hole_full, 1]
    out_arr[hole_full, 2] = fill_arr[hole_full, 2]
    out_arr[hole_full, 3] = 255
    return Image.fromarray(out_arr, "RGBA")


def _combine_provider_with_polygon(
    provider_alpha: Image.Image.Image, polygon_mask: Image.Image.Image
) -> Image.Image.Image:
    """Garment mask: provider alpha constrained to a slightly dilated polygon.

    The polygon decides WHAT is the garment — provider alpha outside it
    (face, hands, phone, neighbouring garments, background) is excluded.
    Dilation (~3% of the smaller crop side) absorbs polygon coarseness at
    the edges without admitting much beyond the garment boundary. Specks
    are dropped and small enclosed holes (dark fabric the provider missed)
    are filled within the region. Deliberately NOT kept-whole components:
    a hat touches the head and a sweater touches arms/face in provider
    alpha, so whole-component keeping leaks body parts into the garment.
    """
    kernel = min(31, max(5, (min(provider_alpha.size) // 33) | 1))
    dilated = polygon_mask.filter(ImageFilter.MaxFilter(kernel))
    mask = _filter_specks(ImageChops.multiply(provider_alpha, dilated))
    return _fill_small_holes(mask, dilated)


def _box_region_mask(crop_size, box_px, source_size, left, top, width, height):
    """Detection-box rectangle expressed in padded-crop coordinates."""
    mask = Image.new("L", crop_size, 0)
    x0 = int(left * source_size[0]) - box_px[0]
    y0 = int(top * source_size[1]) - box_px[1]
    x1 = int((left + width) * source_size[0]) - box_px[0]
    y1 = int((top + height) * source_size[1]) - box_px[1]
    ImageDraw.Draw(mask).rectangle([x0, y0, x1, y1], fill=255)
    return mask


class GarmentSegmenter:
    """Segmentation provider seam: the background provider refine step."""

    def __init__(self, bg_provider=None, parsing_provider=None):
        self._bg_provider = bg_provider
        self._parsing_provider = parsing_provider
        self._cache: dict[str, SegmentationResult] = {}
        self.last_bg_model_used: str | None = None
        self.last_bg_error_code: str | None = None
        self.last_parsing_error_code: str | None = None
        self.last_parsing_face_fraction: float = 0.0

    def _provider_alpha(self, crop_rgb: Image.Image) -> Image.Image | None:
        try:
            if self._bg_provider is None:
                from app.services.background_removal import get_provider

                self._bg_provider = get_provider()
            # Provider cost scales with pixels; run it at <=640px and upscale the
            # alpha — segmentation edges are unaffected at garment scale.
            work = crop_rgb
            if max(work.size) > 640:
                work = work.copy()
                work.thumbnail((640, 640), Image.Resampling.LANCZOS)
            elif max(work.size) < 320:
                # Small objects (hats, ties, shoes from distant crops) are
                # missed by the provider at native size; upscale so it sees them.
                scale = 320 / max(work.size)
                work = work.resize(
                    (round(work.width * scale), round(work.height * scale)),
                    Image.Resampling.LANCZOS,
                )
            result = self._bg_provider.remove(work)
            self.last_bg_model_used = (
                getattr(self._bg_provider, "last_model_used", None)
                or getattr(self._bg_provider, "model", None)
            )
            if result.size != crop_rgb.size:
                result = result.resize(crop_rgb.size, Image.Resampling.BICUBIC)
            if result.mode != "RGBA":
                result = result.convert("RGBA")
            self.last_bg_error_code = None
            return result.split()[3]
        except Exception as e:
            from app.services.background_removal import BackgroundRemovalError

            self.last_bg_error_code = (
                e.code if isinstance(e, BackgroundRemovalError) else type(e).__name__
            )
            logger.warning(
                "Garment segmentation refine unavailable: %s", self.last_bg_error_code
            )
            return None

    def _parsed_garment_mask(
        self, crop: Image.Image.Image, garment_type: str | None
    ) -> Image.Image.Image | None:
        """Clothing-parsing mask for this garment type, or None to fall back.

        Disabled/unavailable parsing, an unmapped garment type (tie), no
        matching class, or near-empty coverage all return None (recorded in
        last_parsing_error_code) so the caller uses the polygon+provider path.
        """
        from app.services.human_parsing import get_human_parsing_provider, labels_for_garment

        self.last_parsing_error_code = None
        self.last_parsing_face_fraction = 0.0
        labels = labels_for_garment(garment_type)
        if labels is None:
            return None
        provider = self._parsing_provider or get_human_parsing_provider()
        if provider is None:
            return None
        try:
            from app.config import get_settings

            max_side = get_settings().human_parsing_max_side
            work = crop
            if max(work.size) > max_side:
                work = work.copy()
                work.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            masks = provider.parse(work)
        except Exception as exc:  # noqa: BLE001 - recorded, caller falls back
            self.last_parsing_error_code = type(exc).__name__
            logger.warning("Human parsing unavailable: %s", self.last_parsing_error_code)
            return None
        selected: Image.Image.Image | None = None
        for label in labels:
            label_mask = masks.get(label)
            if label_mask is None:
                continue
            selected = label_mask if selected is None else ImageChops.lighter(selected, label_mask)
        if selected is None:
            self.last_parsing_error_code = "no_matching_class"
            return None
        if selected.size != crop.size:
            selected = selected.resize(crop.size, Image.Resampling.BICUBIC)
        face_mask = masks.get("face")
        if face_mask is not None:
            if face_mask.size != crop.size:
                face_mask = face_mask.resize(crop.size, Image.Resampling.BICUBIC)
            selected_cov = _coverage(selected)
            if selected_cov > 0:
                self.last_parsing_face_fraction = (
                    _coverage(ImageChops.multiply(face_mask, selected)) / selected_cov
                )
        if _coverage(selected) < 0.02:
            self.last_parsing_error_code = "low_coverage"
            return None
        return selected

    def cache_key(
        self,
        source_size: tuple[int, int],
        box: tuple[float, float, float, float],
        polygon: list[tuple[float, float]] | None,
    ) -> str:
        material = f"{METHOD_VERSION}|{source_size}|{[round(v, 4) for v in box]}|"
        material += ",".join(f"{x:.3f}:{y:.3f}" for x, y in (polygon or []))
        return hashlib.sha256(material.encode()).hexdigest()[:24]

    def extract(
        self,
        source: Image.Image,
        *,
        left: float,
        top: float,
        width: float,
        height: float,
        polygon: list[tuple[float, float]] | tuple[tuple[float, float], ...] | None = None,
        confidence: float | None = None,
        garment_type: str | None = None,
    ) -> SegmentationResult:
        """Cut ``box`` out of ``source`` (PIL RGB image already EXIF-transposed)."""
        source = ImageOps.exif_transpose(source).convert("RGB")
        key = self.cache_key(
            source.size, (left, top, width, height), list(polygon) if polygon else None
        )
        if key in self._cache:
            return self._cache[key]

        box_px = _padded_box(source.size, left, top, width, height)
        crop = source.crop(box_px)
        warnings: list[str] = []

        crop_bytes = BytesIO()
        crop.save(crop_bytes, format="JPEG", quality=90, optimize=True)
        crop_jpeg = crop_bytes.getvalue()

        polygon_mask: Image.Image.Image | None = None
        if polygon and len(polygon) >= 3:
            polygon_mask = _mask_from_polygon(crop.size, box_px, source.size, list(polygon))

        parsed_mask = self._parsed_garment_mask(crop, garment_type)
        if self.last_parsing_error_code:
            warnings.append(f"human_parsing_failed:{self.last_parsing_error_code}")
        elif (
            parsed_mask is not None
            and polygon_mask is not None
            and _coverage(parsed_mask) < 0.3 * _coverage(polygon_mask)
        ):
            # The parser barely found the garment where the detector traced
            # it (e.g. trousers labelled upper-clothes by the checkpoint).
            # Trust the polygon+provider path instead of a shard mask.
            warnings.append("human_parsing_failed:low_coverage")
            parsed_mask = None
        # When parsing produced a garment mask, the background provider is
        # not run at all — only one heavy model is resident in the worker.
        provider_alpha = None if parsed_mask is not None else self._provider_alpha(crop)
        if self.last_bg_error_code:
            warnings.append(f"bg_removal_failed:{self.last_bg_error_code}")

        method: str
        mask: Image.Image.Image
        force_review = False
        provider_name = getattr(self._bg_provider, "provider_name", None) or "provider"
        if parsed_mask is not None:
            if polygon_mask is not None:
                kernel = min(31, max(5, (min(crop.size) // 33) | 1))
                region = polygon_mask.filter(ImageFilter.MaxFilter(kernel))
            else:
                region = _box_region_mask(
                    crop.size, box_px, source.size, left, top, width, height
                )
            mask = _filter_specks(ImageChops.multiply(parsed_mask, region))
            method = "human_parsing"
        elif provider_alpha is not None:
            if polygon_mask is not None:
                if (
                    _coverage(provider_alpha) < 0.5 * _coverage(polygon_mask)
                    and _coverage(polygon_mask) > 0.2
                ):
                    # Provider found almost nothing where the detector traced
                    # a garment (e.g. rembg returning only a hand for a vest
                    # crop). Trust the polygon instead and flag for review —
                    # never present a provider fragment as the garment.
                    mask = polygon_mask
                    method = "polygon"
                    force_review = True
                    warnings.append("provider_low_coverage")
                else:
                    mask = _combine_provider_with_polygon(provider_alpha, polygon_mask)
                    method = f"polygon_{provider_name}"
                    # Polygon capture check: if the polygon accounts for only a
                    # minority of the provider foreground in this crop, the
                    # polygon is wrong (e.g. trousers traced as a small
                    # waistband quad, which amputates the legs). Fall back to
                    # the detection box — far more reliable — flagged for review.
                    provider_fg = _coverage(provider_alpha)
                    if provider_fg > 0 and _coverage(mask) / provider_fg < 0.5:
                        box_mask = _box_region_mask(
                            crop.size, box_px, source.size, left, top, width, height
                        )
                        mask = _fill_small_holes(
                            _filter_specks(ImageChops.multiply(provider_alpha, box_mask)),
                            box_mask,
                        )
                        method = f"box_{provider_name}"
                        force_review = True
                        warnings.append("polygon_low_capture")
            else:
                mask = _filter_specks(provider_alpha)
                method = provider_name
        elif polygon_mask is not None:
            mask = polygon_mask
            method = "polygon"
        else:
            mask = Image.new("L", crop.size, 255)
            method = "crop_fallback"

        # No erosion/opening: thin garment structures (hat brims, straps,
        # pant legs, shoe details) must survive intact. A light feather only
        # softens the edge.
        mask = _feather(mask)

        coverage = _coverage(mask)
        edge_touch = _edge_touch(mask)
        bbox = _robust_bbox(mask)
        if bbox is None:
            # Nothing survived: present the crop honestly as a fallback.
            mask = Image.new("L", crop.size, 255)
            method = "crop_fallback"
            coverage, edge_touch = 1.0, 1.0
            bbox = (0, 0, crop.width, crop.height)
        alpha_area = coverage * crop.size[0] * crop.size[1]
        area_w = max(1, bbox[2] - bbox[0])
        area_h = max(1, bbox[3] - bbox[1])
        fill = alpha_area / (area_w * area_h)

        rgba = crop.convert("RGBA")
        rgba.putalpha(mask)
        rgba = rgba.crop(bbox)
        if method == "human_parsing":
            rgba = _inpaint_garment_holes(rgba)

        quality, needs_review = _assess(
            method=method,
            coverage=coverage,
            fill=fill,
            edge_touch=edge_touch,
            confidence=confidence,
            warnings=warnings,
        )

        if method != "crop_fallback" and (area_w * area_h) / (crop.width * crop.height) < 0.02:
            needs_review = True
            warnings.append("tiny_fragment")

        if force_review:
            needs_review = True

        if method != "crop_fallback" and edge_touch > 0.15:
            # Substantial garment alpha on the crop border usually means a
            # neighbouring body part or garment was included.
            needs_review = True
            warnings.append("mask_touches_crop_edge")

        if method != "crop_fallback" and _significant_component_count(mask) > 2:
            needs_review = True
            warnings.append("fragmented_mask")

        if self.last_parsing_error_code:
            # Parsing was expected for this garment type but unavailable or
            # empty — the fallback path is lower confidence, so say so.
            needs_review = True

        if method == "human_parsing" and self.last_parsing_face_fraction > 0.01:
            needs_review = True
            warnings.append("face_included")

        result = SegmentationResult(
            cutout=rgba,
            preview=compose_preview(rgba),
            crop_jpeg=crop_jpeg,
            method=method,
            coverage=coverage,
            fill=fill,
            edge_touch=edge_touch,
            quality=quality,
            needs_review=needs_review,
            warnings=tuple(dict.fromkeys(warnings)),
            cache_key=key,
            confidence=confidence,
        )
        self._cache[key] = result
        return result
