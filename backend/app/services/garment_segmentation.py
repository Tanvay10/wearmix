"""Cut one garment out of a photo as a transparent product image.

Provider order (each step is optional and failure-tolerant):

1. The vision model's approximate polygon (see ``garment_detector``) — the outline
   of the garment itself, never a rectangle.
2. The configured background-removal provider (local rembg or hosted
   configured background provider) run on the padded crop, constrained to a slightly dilated
   polygon so face, hands, phone and neighbouring garments stay outside the
   garment boundary. Without a polygon the provider alpha is the mask.
3. A feathered rectangular fallback — flagged ``needs_review`` — when neither is
   available, so a split never fails wholesale over one hard garment.

Provider masks are then finished into a product-photo matte: the probability
field is solidified into an opaque garment body with a thin antialiased edge
(``_consolidate_alpha``) and edge colours are un-mixed from the photo
background (``_decontaminate_edges``).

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
METHOD_VERSION = "polygon-provider-v4"

# Alpha cleanup for provider masks (see _consolidate_alpha): values below the
# floor are provider haze, not fabric; the core percentile decides what counts
# as the garment body.
ALPHA_HAZE_FLOOR = 10
ALPHA_CORE_PERCENTILE = 0.95

# A garment occupies only part of its traced outline, so a tight provider mask
# is routinely well under half of the polygon's area. Below this ratio the
# provider really did return a fragment (a hand where a vest was traced) and
# the polygon is the better answer.
PROVIDER_MIN_POLYGON_RATIO = 0.3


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
    overlay_jpeg: bytes = b""  # review aid: original crop with the mask overlaid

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


def _segments_cross(p1, p2, p3, p4) -> bool:
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    d1, d2 = orient(p3, p4, p1), orient(p3, p4, p2)
    d3, d4 = orient(p1, p2, p3), orient(p1, p2, p4)
    return d1 != 0 and d2 != 0 and d3 != 0 and d4 != 0 and (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0)


def _polygon_self_intersects(points) -> bool:
    n = len(points)
    for i in range(n):
        a, b = points[i], points[(i + 1) % n]
        for j in range(i + 1, n):
            if abs(i - j) <= 1 or (i == 0 and j == n - 1):
                continue
            c, d = points[j], points[(j + 1) % n]
            if _segments_cross(a, b, c, d):
                return True
    return False


def _convex_hull(points):
    pts = sorted(set(points))
    if len(pts) <= 1:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower = []
    for pt in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], pt) <= 0:
            lower.pop()
        lower.append(pt)
    upper = []
    for pt in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], pt) <= 0:
            upper.pop()
        upper.append(pt)
    return lower[:-1] + upper[:-1]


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


def _consolidate_alpha(mask: Image.Image) -> Image.Image:
    """Make a probabilistic provider mask decisive like a product-photo matte.

    rembg-style providers return a probability field, not a binary matte:
    solid fabric often lands at 60-90% alpha while the halo around it sits at
    5-25%. Composited on white that reads as a washed-out ghost, and dark
    garments lose their interior entirely. The garment body is reconstructed
    from the mask's own core (high percentile, closed and hole-filled into a
    silhouette) and uplifted to opaque; leftover haze below the floor is
    dropped. Only alpha changes - colour and design are untouched.
    """
    hist = mask.histogram()
    total = sum(hist[1:])
    if total == 0:
        return mask
    accumulated = 0
    core_value = 255
    target = total * ALPHA_CORE_PERCENTILE
    for value in range(1, 256):
        accumulated += hist[value]
        if accumulated >= target:
            core_value = value
            break
    # Half of the core value is robust for soft providers (a mask whose
    # strongest pixels are only 120 still has a body), floored against noise.
    core = mask.point(lambda v: 255 if v >= max(48, core_value // 2) else 0)
    core = _filter_specks(core)
    full = Image.new("L", mask.size, 255)
    core = _close_gaps(core, full)
    # Every enclosed hole belongs to the garment body: fill without the
    # small-hole cap that protects genuine gaps elsewhere.
    solid = _fill_small_holes(core, full, max_hole_frac=1e9)
    solid = solid.filter(ImageFilter.GaussianBlur(1))

    floor = ALPHA_HAZE_FLOOR
    span = max(1, core_value - floor)

    def _curve(value: int) -> int:
        # Quadratic collapse of the band between haze and core: values close to
        # the floor vanish, values close to the core keep their weight. The
        # feather afterwards restores a thin antialiased edge.
        if value < floor:
            return 0
        if value >= core_value:
            return 255
        t = (value - floor) / span
        return int(255 * t * t)

    # Fence to the garment body: the antialiased edge lives within a few
    # pixels of the reconstructed silhouette; anything farther is provider
    # halo (a grey veil over the whole crop), not garment.
    fence = solid.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(2))
    return ImageChops.lighter(ImageChops.multiply(mask.point(_curve), fence), solid)


def _estimate_background(crop_rgb: Image.Image) -> tuple[int, int, int]:
    """Median colour of the crop's border ring: the photo background around the garment."""
    width, height = crop_rgb.size
    if width < 3 or height < 3:
        return PREVIEW_BACKGROUND
    px = crop_rgb.load()
    step = max(1, min(width, height) // 64)
    samples = [px[x, 0] for x in range(0, width, step)]
    samples += [px[x, height - 1] for x in range(0, width, step)]
    samples += [px[0, y] for y in range(0, height, step)]
    samples += [px[width - 1, y] for y in range(0, height, step)]
    channels = list(zip(*samples, strict=False))
    return tuple(sorted(channel)[len(channel) // 2] for channel in channels)


def _decontaminate_edges(rgba: Image.Image, background: tuple[int, int, int]) -> Image.Image:
    """Un-mix the photo background colour from semi-transparent edge pixels.

    An edge pixel is a blend C = a*F + (1-a)*B of fabric F over the original
    background B. Left as-is, the cutout carries B as a grey fringe that is
    obvious on the white product canvas. Solve for F where alpha is partial;
    opaque and transparent pixels are untouched. Without numpy the cutout
    keeps its original colours (the mask cleanup still applies).
    """
    try:
        import numpy as np
    except Exception:  # noqa: BLE001 - numpy is optional in the base image
        return rgba
    arr = np.asarray(rgba, dtype=np.float32)
    alpha = arr[:, :, 3:4] / 255.0
    edge = (alpha > 0.02) & (alpha < 0.98)
    if not edge.any():
        return rgba
    bg = np.array(background, dtype=np.float32)[None, None, :]
    rgb = arr[:, :, :3]
    unmixed = (rgb - (1.0 - alpha) * bg) / np.clip(alpha, 0.02, None)
    rgb = np.where(edge, unmixed, rgb)
    return Image.fromarray(
        np.dstack([np.clip(rgb, 0, 255), arr[:, :, 3]]).astype(np.uint8), mode="RGBA"
    )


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
    """Connected components of alpha>threshold in a <=256px mask.

    OpenCV's connectedComponentsWithStats when available, else the PIL BFS
    below (identical results; cv2 is ~10x faster on large crops).
    """
    try:
        from app.services.image_processing import connected_components

        via_cv2 = connected_components(small, threshold)
        if via_cv2 is not None:
            return via_cv2
    except Exception:  # noqa: BLE001 - fall through to BFS
        pass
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


def _close_gaps(mask: Image.Image.Image, region_mask: Image.Image.Image) -> Image.Image.Image:
    """Morphological closing (dilate then erode) clipped to the region.

    Bridges narrow background-classified seams (zipper lines, shadow creases)
    that split one garment into fragments, without expanding past the
    garment boundary. Wide genuine gaps (between pant legs, arm/torso) are
    far wider than the kernel and stay open.
    """
    kernel = min(31, max(5, (min(mask.size) // 20) | 1))
    closed = None
    try:
        from app.services.image_processing import close_mask

        closed = close_mask(mask, kernel)
    except Exception:  # noqa: BLE001 - PIL fallback below
        closed = None
    if closed is None:
        closed = mask.filter(ImageFilter.MaxFilter(kernel)).filter(ImageFilter.MinFilter(kernel))
    return ImageChops.multiply(ImageChops.lighter(mask, closed), region_mask)


def _subtract_labels(
    mask: Image.Image.Image, *label_specs: tuple[Image.Image.Image | None, int]
) -> Image.Image.Image:
    """Remove semantic label pixels from a garment mask.

    Each spec is (label_mask, grow_px): positive grows the label region (face/
    hair bleed over a collar), zero uses it as-is, negative pulls it in so a
    neighbouring garment is not clipped (a hat brim just above the forehead).
    Only pixels the parser itself assigned to those labels are removed — no
    skin-colour heuristics, so skin-toned fabric survives.
    """
    combined: Image.Image.Image | None = None
    for label_mask, _grow in label_specs:
        if label_mask is None:
            continue
        combined = label_mask if combined is None else ImageChops.lighter(combined, label_mask)
    if combined is None or _coverage(mask) <= 0:
        return mask
    # One grow value per label would need separate passes; take the stricter
    # (non-positive) value when specs disagree, since over-removal is worse.
    grows = [grow for label_mask, grow in label_specs if label_mask is not None]
    grow = min(grows) if grows else 0
    if grow > 0:
        combined = combined.filter(ImageFilter.MaxFilter(2 * grow + 1))
    elif grow < 0:
        combined = combined.filter(ImageFilter.MinFilter(2 * (-grow) + 1))
    return ImageChops.multiply(mask, combined.point(lambda v: 255 - v))


_HAT_TYPES = frozenset({"hat", "cap", "beanie"})
_BOTTOM_TYPES = frozenset({"pants", "trousers", "jeans", "shorts", "skirt"})
_BAG_TYPES = frozenset({"bag", "handbag", "tote", "backpack"})


def _aspect_is_implausible(
    garment_type: str | None,
    bbox: tuple[int, int, int, int],
    polygon_mask: Image.Image.Image | None,
) -> bool:
    """Garment aspect far from both the detector outline and the type's norm.

    A sweater mask that is nearly square (or a hat mask taller than wide)
    usually means unrelated body regions crept in.
    """
    w = max(1, bbox[2] - bbox[0])
    h = max(1, bbox[3] - bbox[1])
    aspect = w / h
    norm: dict[str, tuple[float, float]] = {
        "pants": (0.3, 1.2),
        "trousers": (0.3, 1.2),
        "jeans": (0.3, 1.2),
        "shorts": (0.6, 2.5),
        "skirt": (0.5, 2.5),
        "dress": (0.3, 1.4),
        "shirt": (0.5, 2.2),
        "t-shirt": (0.5, 2.2),
        "sweater": (0.5, 2.2),
        "hoodie": (0.5, 2.2),
        "jacket": (0.4, 2.2),
        "coat": (0.4, 2.2),
        "hat": (0.8, 5.0),
        "cap": (0.8, 5.0),
        "shoes": (0.8, 5.0),
        "sneakers": (0.8, 5.0),
        "tie": (0.1, 1.2),
        "bag": (0.2, 3.0),
    }
    lo, hi = norm.get((garment_type or "").strip().lower(), (0.15, 6.0))
    if not (lo <= aspect <= hi):
        return True
    if polygon_mask is not None:
        poly_bbox = polygon_mask.getbbox()
        if poly_bbox:
            poly_aspect = max(1, poly_bbox[2] - poly_bbox[0]) / max(1, poly_bbox[3] - poly_bbox[1])
            ratio = aspect / poly_aspect if poly_aspect else 1.0
            if ratio < 0.4 or ratio > 2.5:
                return True
    return False


_TORSO_TYPES = frozenset(
    {"shirt", "t-shirt", "sweater", "hoodie", "jacket", "coat", "blazer",
     "cardigan", "vest", "blouse", "top", "dress"}
)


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


def _inpaint_garment_holes(rgba: Image.Image.Image, max_hole_frac: float = 0.15) -> tuple[Image.Image.Image, float]:
    """Fill enclosed interior holes with the surrounding garment's median colour.

    Ghost-mannequin finishing: where a hand or phone occluded the garment,
    the parsing mask has a genuine hole. Each hole up to max_hole_frac of the
    foreground is filled with the median colour of the garment pixels
    immediately surrounding it — deterministic, uses only pixels already in
    the garment, invents no design, print or pattern. Larger voids stay open
    (clean ghost openings) and are reported via the returned remaining-hole
    fraction for the review gate.
    """
    import numpy as np

    alpha = rgba.split()[3]
    small_alpha = _small_copy(alpha)
    width, height = small_alpha.size
    if width == 0 or height == 0:
        return rgba, 0.0
    px = small_alpha.load()
    fg_total = sum(1 for y in range(height) for x in range(width) if px[x, y] > 25)
    if fg_total == 0:
        return rgba, 1.0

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
    kept_comps: list[list[tuple[int, int]]] = []
    total_hole_px = 0
    for comp in _label_components(hole_alpha):
        total_hole_px += len(comp)
        if len(comp) <= max_hole_frac * fg_total:
            kept_comps.append(comp)
            for x, y in comp:
                fpx[x, y] = 255
    remaining_frac = max(0.0, (total_hole_px - sum(len(c) for c in kept_comps)) / fg_total)
    if not kept_comps:
        return rgba, remaining_frac

    small_rgb = np.array(
        rgba.resize((width, height), Image.Resampling.BICUBIC).convert("RGB")
    )
    fill_color = Image.new("RGB", (width, height), (0, 0, 0))
    fcpx = fill_color.load()
    for comp in kept_comps:
        ring = [
            small_rgb[ny, nx]
            for x, y in comp
            for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
            if 0 <= nx < width and 0 <= ny < height and px[nx, ny] > 25
        ]
        if not ring:
            continue
        median = np.median(np.array(ring), axis=0).astype(np.uint8)
        for x, y in comp:
            fcpx[x, y] = (int(median[0]), int(median[1]), int(median[2]))
    fill_color = fill_color.filter(ImageFilter.GaussianBlur(1))
    out = rgba.copy()
    out_arr = np.array(out)
    # Grow past the hole by the feather's reach: the feather leaves a ring of
    # partial-alpha occluder pixels just outside it that would otherwise
    # survive as a pale seam around the patch.
    fill_small = fill_small.filter(ImageFilter.MaxFilter(7))
    hole_full = np.array(fill_small.resize(rgba.size, Image.Resampling.NEAREST)) > 0
    fill_arr = np.array(fill_color.resize(rgba.size, Image.Resampling.BICUBIC))
    out_arr[hole_full, 0] = fill_arr[hole_full, 0]
    out_arr[hole_full, 1] = fill_arr[hole_full, 1]
    out_arr[hole_full, 2] = fill_arr[hole_full, 2]
    out_arr[hole_full, 3] = 255
    return Image.fromarray(out_arr, "RGBA"), remaining_frac


def _grabcut_refine(
    crop_rgb: Image.Image.Image,
    mask: Image.Image.Image,
    region_mask: Image.Image.Image,
    *,
    max_side: int = 640,
    iterations: int = 3,
) -> tuple[Image.Image.Image, bool]:
    """Snap a coarse class mask to real garment edges with GrabCut.

    The parsing mask gives a good trimap (definite garment core, probable
    garment band, probable background inside the detection region) but its
    boundary follows semantic classes, not pixels. GrabCut's colour models
    tighten it to the actual fabric edge and recover garment pixels just
    outside the class boundary.

    Conservative by construction: the result is clipped to an 8px dilation
    of the original mask and discarded entirely when its area leaves the
    0.4x-2.5x band of the original (or cv2 is unavailable). Never makes the
    mask worse in a way the caller can't detect.
    """
    try:
        import cv2
        import numpy as np
    except Exception:  # noqa: BLE001 - OpenCV is optional (PIL-only backend)
        return mask, False

    rgb = crop_rgb
    work_mask = mask
    work_region = region_mask
    scale = 1.0
    if max(rgb.size) > max_side:
        scale = max_side / max(rgb.size)
        size = (max(1, round(rgb.width * scale)), max(1, round(rgb.height * scale)))
        rgb = rgb.resize(size, Image.Resampling.LANCZOS)
        work_mask = mask.resize(size, Image.Resampling.NEAREST)
        work_region = region_mask.resize(size, Image.Resampling.NEAREST)

    arr = np.asarray(rgb).copy()
    m = np.asarray(work_mask)
    region = np.asarray(work_region)

    gc = np.full(m.shape, cv2.GC_BGD, np.uint8)
    gc[region > 128] = cv2.GC_PR_BGD
    gc[m > 128] = cv2.GC_PR_FGD
    core = cv2.erode((m > 200).astype(np.uint8), np.ones((3, 3), np.uint8), iterations=2)
    gc[core > 0] = cv2.GC_FGD
    if (gc == cv2.GC_FGD).sum() < 20 or (gc == cv2.GC_PR_BGD).sum() < 20:
        return mask, False

    bgd_model = np.zeros((1, 65), np.float64)
    fgd_model = np.zeros((1, 65), np.float64)
    try:
        cv2.grabCut(arr, gc, None, bgd_model, fgd_model, iterations, cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return mask, False

    out = np.where((gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    refined = Image.fromarray(out, mode="L")
    if refined.size != mask.size:
        refined = refined.resize(mask.size, Image.Resampling.NEAREST)

    # Conservative guards: only accept boundary-level correction.
    allowed = mask.filter(ImageFilter.MaxFilter(17))
    refined = ImageChops.multiply(refined, allowed)
    original_cov = _coverage(mask)
    refined_cov = _coverage(refined)
    if original_cov <= 0 or not (0.4 * original_cov <= refined_cov <= 2.5 * original_cov):
        return mask, False
    return refined, True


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
    # Bridge narrow seams the provider split apart (zippers, creases) before
    # filling enclosed holes - still fenced by the polygon.
    mask = _close_gaps(mask, dilated)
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


def _render_overlay(crop: Image.Image.Image, mask: Image.Image.Image) -> Image.Image.Image:
    """Review aid: the original crop with the garment mask visualized.

    Garment pixels stay original; everything outside the mask is faded to
    white; the mask boundary is drawn in red so a wrong boundary (face or
    hand included) is obvious at a glance.
    """
    base = Image.composite(crop, Image.new("RGB", crop.size, (255, 255, 255)), mask)
    edge = ImageChops.subtract(mask, mask.filter(ImageFilter.MinFilter(3)))
    red = Image.new("RGB", crop.size, (220, 30, 30))
    return Image.composite(red, base, edge)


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
        self._parsing_face_mask: Image.Image.Image | None = None
        self._parsing_hair_mask: Image.Image.Image | None = None
        self._parsing_arm_mask: Image.Image.Image | None = None
        self._parsing_hand_mask: Image.Image.Image | None = None
        self._parsing_leg_mask: Image.Image.Image | None = None
        self._parsing_bag_mask: Image.Image.Image | None = None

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

    @staticmethod
    def _parsing_context(
        source: Image.Image, box_px: tuple[int, int, int, int], scale: float
    ) -> tuple[Image.Image, tuple[int, int]]:
        """Context window around the garment for the parser, plus crop offset.

        SCHP is a full-person parser: on a tight garment crop a worn cap is an
        unlabeled blob and a torso cut at the elbows turns a phone-holding hand
        into "upper-clothes". Parsing a larger window keeps the body context;
        the labels are mapped back to the garment crop by the caller.
        """
        left, top, right, bottom = box_px
        centre_x, centre_y = (left + right) / 2, (top + bottom) / 2
        half_w = (right - left) * scale / 2
        half_h = (bottom - top) * scale / 2
        x0 = max(0, int(centre_x - half_w))
        y0 = max(0, int(centre_y - half_h))
        x1 = min(source.width, int(centre_x + half_w) + 1)
        y1 = min(source.height, int(centre_y + half_h) + 1)
        return source.crop((x0, y0, x1, y1)), (left - x0, top - y0)

    def _parsed_garment_mask(
        self,
        crop: Image.Image.Image,
        garment_type: str | None,
        *,
        parsing_image: Image.Image.Image | None = None,
        offset: tuple[int, int] = (0, 0),
    ) -> Image.Image.Image | None:
        """Clothing-parsing mask for this garment type, or None to fall back.

        ``parsing_image`` is what the parser sees (a context window around the
        garment, see ``_parsing_context``) and ``offset`` is where ``crop``
        starts inside it, so labels are mapped back to crop coordinates.
        Disabled/unavailable parsing, an unmapped garment type (tie), no
        matching class, or near-empty coverage all return None (recorded in
        last_parsing_error_code) so the caller uses the polygon+provider path.
        """
        from app.services.human_parsing import get_human_parsing_provider, labels_for_garment

        self.last_parsing_error_code = None
        self.last_parsing_face_fraction = 0.0
        self._parsing_face_mask = None
        self._parsing_hair_mask = None
        self._parsing_arm_mask = None
        self._parsing_hand_mask = None
        self._parsing_leg_mask = None
        self._parsing_bag_mask = None
        labels = labels_for_garment(garment_type)
        if labels is None:
            return None
        provider = self._parsing_provider or get_human_parsing_provider()
        if provider is None:
            return None
        parse_source = parsing_image if parsing_image is not None else crop
        try:
            from app.config import get_settings

            max_side = get_settings().human_parsing_max_side
            work = parse_source
            if max(work.size) > max_side:
                work = work.copy()
                work.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
            masks = provider.parse(work)
        except Exception as exc:  # noqa: BLE001 - recorded, caller falls back
            self.last_parsing_error_code = type(exc).__name__
            # Keep the actual message: a bare class name made production
            # failures (missing SCHP weights, blocked model download)
            # impossible to tell apart from logs.
            logger.warning(
                "Human parsing unavailable: %s: %s",
                self.last_parsing_error_code,
                str(exc)[:300],
            )
            return None
        def _to_crop(label_mask, resample):
            """Map a label mask from the parser's input geometry to crop geometry."""
            if label_mask.size != parse_source.size:
                label_mask = label_mask.resize(parse_source.size, resample)
            window = (offset[0], offset[1], offset[0] + crop.width, offset[1] + crop.height)
            if window == (0, 0, parse_source.width, parse_source.height):
                return label_mask
            return label_mask.crop(window)

        selected: Image.Image.Image | None = None
        for label in labels:
            label_mask = masks.get(label)
            if label_mask is None:
                continue
            selected = label_mask if selected is None else ImageChops.lighter(selected, label_mask)
        if selected is None:
            self.last_parsing_error_code = "no_matching_class"
            return None
        # Edge-preserving upscale: the parsing mask is the garment boundary,
        # so no bilinear halo around the outline.
        selected = _to_crop(selected, Image.Resampling.NEAREST)
        face_mask = masks.get("face")
        if face_mask is not None:
            face_mask = _to_crop(face_mask, Image.Resampling.BICUBIC)
            self._parsing_face_mask = face_mask
            selected_cov = _coverage(selected)
            if selected_cov > 0:
                self.last_parsing_face_fraction = (
                    _coverage(ImageChops.multiply(face_mask, selected)) / selected_cov
                )
        def _at_crop_size(label_mask):
            return _to_crop(label_mask, Image.Resampling.BICUBIC)

        hair_mask = masks.get("hair")
        if hair_mask is not None:
            self._parsing_hair_mask = _at_crop_size(hair_mask)
        # Body-region labels: remove them from garment masks when the parser
        # (correctly) separates them, which strips hands/phone-holding arms
        # and bare legs without touching the garment itself.
        arm_parts = [masks.get(name) for name in ("left-arm", "right-arm", "arms")]
        arm_parts = [m for m in arm_parts if m is not None]
        if arm_parts:
            arm_mask = arm_parts[0]
            for extra in arm_parts[1:]:
                arm_mask = ImageChops.lighter(arm_mask, extra)
            self._parsing_arm_mask = _at_crop_size(arm_mask)
        hand_parts = [masks.get(name) for name in ("hands", "left-hand", "right-hand")]
        hand_parts = [m for m in hand_parts if m is not None]
        if hand_parts:
            hand_mask = hand_parts[0]
            for extra in hand_parts[1:]:
                hand_mask = ImageChops.lighter(hand_mask, extra)
            self._parsing_hand_mask = _at_crop_size(hand_mask)
        leg_parts = [masks.get(name) for name in ("left-leg", "right-leg", "legs")]
        leg_parts = [m for m in leg_parts if m is not None]
        if leg_parts:
            leg_mask = leg_parts[0]
            for extra in leg_parts[1:]:
                leg_mask = ImageChops.lighter(leg_mask, extra)
            self._parsing_leg_mask = _at_crop_size(leg_mask)
        bag_mask = masks.get("bag")
        if bag_mask is not None:
            self._parsing_bag_mask = _at_crop_size(bag_mask)
        selected_coverage = _coverage(selected)
        if selected_coverage < 0.02:
            self.last_parsing_error_code = "low_coverage"
        # Per-class coverage is the only way to tell "the parser never saw
        # this garment" (all classes empty) apart from "it labelled it as
        # something else" (e.g. a worn cap parsed as hair). Logged for every
        # parse so a failed extraction is diagnosable from the worker logs.
        found = []
        for name, label_mask in sorted(masks.items()):
            label_coverage = _coverage(label_mask)
            if label_coverage > 0.005:
                found.append(f"{name}={label_coverage:.3f}")
        logger.info(
            "human parsing type=%s selected=%s coverage=%.3f labels: %s",
            garment_type,
            sorted(labels),
            selected_coverage,
            ", ".join(found) or "(none)",
        )
        if self.last_parsing_error_code:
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
            points = [tuple(pt) for pt in polygon]
            if len(points) >= 4 and _polygon_self_intersects(points):
                # A bowtie outline fills with a carved-out centre under the
                # even-odd rule — the garment's convex outline is closer.
                points = _convex_hull(points)
            polygon_mask = _mask_from_polygon(crop.size, box_px, source.size, points)

        from app.config import get_settings

        parsing_image, parsing_offset = crop, (0, 0)
        context_scale = get_settings().human_parsing_context_scale
        if context_scale > 1.0:
            parsing_image, parsing_offset = self._parsing_context(source, box_px, context_scale)
        parsed_mask = self._parsed_garment_mask(
            crop, garment_type, parsing_image=parsing_image, offset=parsing_offset
        )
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
            logger.info(
                "human parsing rejected type=%s parsed=%.3f polygon=%.3f ratio=%.2f",
                garment_type,
                _coverage(parsed_mask),
                _coverage(polygon_mask),
                _coverage(parsed_mask) / max(_coverage(polygon_mask), 1e-9),
            )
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
        body_labels_stripped = False
        provider_name = getattr(self._bg_provider, "provider_name", None) or "provider"
        if parsed_mask is not None:
            if polygon_mask is not None:
                # Parsing classes already exclude neighbours (face, skin,
                # bags); the fence only needs to absorb polygon coarseness,
                # so dilate generously (~8% of the smaller crop side).
                kernel = min(63, max(9, (min(crop.size) // 12) | 1))
                region = polygon_mask.filter(ImageFilter.MaxFilter(kernel))
                _capture = _coverage(ImageChops.multiply(parsed_mask, region)) / max(
                    _coverage(parsed_mask), 1e-9
                )
                if 0.5 <= _capture < 0.8:
                    force_review = True
                    warnings.append("polygon_clipped_garment")
                if _capture < 0.5:
                    # The polygon fences out most of the parsed garment
                    # (e.g. trousers traced as a small waistband quad).
                    # Trust the detection box instead, flagged for review.
                    region = _box_region_mask(
                        crop.size, box_px, source.size, left, top, width, height
                    )
                    force_review = True
                    warnings.append("polygon_low_capture")
            else:
                region = _box_region_mask(
                    crop.size, box_px, source.size, left, top, width, height
                )
            mask = _filter_specks(ImageChops.multiply(parsed_mask, region))
            mask = _close_gaps(mask, region)
            _is_hat = (garment_type or "").strip().lower() in _HAT_TYPES
            # Hats sit ON forehead/hair: pull those labels inward so the mask
            # stops at the brim instead of eating the crown. Other garments
            # grow the labels slightly to clear collar/chin bleed.
            _grow = -3 if _is_hat else 2
            # Legs are the garment itself for bottoms (the parser labels
            # trouser legs as legs) — only strip them from non-bottom items.
            _is_bottom = (garment_type or "").strip().lower() in _BOTTOM_TYPES
            _is_bag = (garment_type or "").strip().lower() in _BAG_TYPES
            mask = _subtract_labels(
                mask,
                (self._parsing_face_mask, _grow),
                (self._parsing_hair_mask, _grow),
                (self._parsing_arm_mask, 0),
                (self._parsing_hand_mask, 0),
                (self._parsing_leg_mask if not _is_bottom else None, 0),
                # A bag worn across a garment (or a phone labelled as one) is
                # not part of it - unless the bag IS the garment.
                (self._parsing_bag_mask if not _is_bag else None, 0),
            )
            mask = _filter_specks(mask)
            method = "human_parsing"
            body_labels_stripped = True
        elif provider_alpha is not None:
            if polygon_mask is not None:
                if (
                    _coverage(provider_alpha) < PROVIDER_MIN_POLYGON_RATIO * _coverage(polygon_mask)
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

        if method == "human_parsing":
            mask, refined = _grabcut_refine(crop, mask, region)
            if refined:
                logger.info("grabcut refined coverage=%.3f", _coverage(mask))
        elif provider_alpha is not None and method != "polygon":
            # Provider alpha is a probability field, not a matte: solidify the
            # garment body and drop the halo so the preview reads as a product
            # photo instead of a ghost. Parsing masks are already decisive, and
            # the raw polygon fallback is a drawn outline, not provider alpha.
            mask = _consolidate_alpha(mask)
            # AFTER consolidation: the parser's body-region labels are useful
            # even when its garment class was rejected (a worn hat's mask
            # includes forehead and hair; a torso crop turns phone-holding
            # hands into fabric). Stripping them before consolidation would let
            # the silhouette reconstruction fill the holes back in with the
            # occluder's own pixels; afterwards they stay holes for the fabric
            # inpainting below.
            _is_hat = (garment_type or "").strip().lower() in _HAT_TYPES
            _is_bottom = (garment_type or "").strip().lower() in _BOTTOM_TYPES
            _is_bag = (garment_type or "").strip().lower() in _BAG_TYPES
            _grow = -3 if _is_hat else 2
            body_labels = (
                (self._parsing_face_mask, _grow),
                (self._parsing_hair_mask, _grow),
                (self._parsing_arm_mask, 0),
                (self._parsing_hand_mask, 0),
                (self._parsing_leg_mask if not _is_bottom else None, 0),
                (self._parsing_bag_mask if not _is_bag else None, 0),
            )
            if any(label is not None for label, _ in body_labels):
                mask = _subtract_labels(mask, *body_labels)
                body_labels_stripped = True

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
        # Edge pixels were blended with the photo's own background; un-mix it
        # so the cutout does not carry a grey fringe onto the white canvas.
        rgba = _decontaminate_edges(rgba, _estimate_background(crop))
        rgba = rgba.crop(bbox)
        remaining_hole_frac = 0.0
        if method == "human_parsing" or body_labels_stripped:
            # Occluders removed above leave holes where the hand, phone or
            # face was; fill them from the surrounding fabric for the
            # ghost-mannequin look. Torso garments tolerate larger occluders
            # than the rest. Inpainting needs numpy, so it is optional.
            torso = (garment_type or "").strip().lower() in _TORSO_TYPES
            try:
                rgba, remaining_hole_frac = _inpaint_garment_holes(
                    rgba, max_hole_frac=0.3 if torso else 0.15
                )
            except Exception:  # noqa: BLE001 - finish is best-effort
                logger.warning("garment hole inpainting skipped", exc_info=True)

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

        _comp_count = _significant_component_count(mask) if method != "crop_fallback" else 0
        _torso_like = (garment_type or "").strip().lower() in _TORSO_TYPES
        if _comp_count > 2 or (_torso_like and _comp_count > 1):
            needs_review = True
            warnings.append("fragmented_mask")

        if remaining_hole_frac > 0.15:
            needs_review = True
            warnings.append("large_interior_hole")

        if self.last_parsing_error_code:
            # Parsing was expected for this garment type but unavailable or
            # empty — the fallback path is lower confidence, so say so.
            needs_review = True

        if method == "human_parsing" and self.last_parsing_face_fraction > 0.01:
            needs_review = True
            warnings.append("face_included")

        if method != "crop_fallback" and _aspect_is_implausible(
            garment_type, bbox, polygon_mask
        ):
            needs_review = True
            warnings.append("implausible_aspect_ratio")

        overlay = BytesIO()
        _render_overlay(crop, mask).save(overlay, format="JPEG", quality=85, optimize=True)
        result = SegmentationResult(
            cutout=rgba,
            overlay_jpeg=overlay.getvalue(),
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
