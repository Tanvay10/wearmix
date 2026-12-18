"""Stage-by-stage garment extraction diagnostic.

Usage (inside the backend container):
    python3 scripts/diagnostic_extraction.py <image-path> /tmp/diagnostic

Writes contact.png (original with boxes, per-garment crop / provider alpha /
current final preview) and metrics.json, and prints per-garment metrics:
detection box, crop size, polygon/provider/intersect/final mask coverage,
connected-component counts, robust bbox, and preview occupancy. Use it to
see exactly which stage loses garment content.
"""

import asyncio
import json
import sys
from collections import deque
from pathlib import Path

from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, "/app")

from app.services.ai_service import AIService  # noqa: E402
from app.services.background_removal import get_provider  # noqa: E402
from app.services.garment_segmentation import (  # noqa: E402
    GarmentSegmenter,
    _mask_from_polygon,
    _padded_box,
    _robust_bbox,
    compose_preview,
)
from app.services.image_service import ImageService  # noqa: E402


def _components(alpha: Image.Image, threshold: int = 25) -> int:
    small = alpha.copy()
    small.thumbnail((128, 128))
    w, h = small.size
    px = small.load()
    seen = bytearray(w * h)
    count = 0
    for y in range(h):
        for x in range(w):
            idx = y * w + x
            if seen[idx] or px[x, y] <= threshold:
                continue
            count += 1
            queue = deque([(x, y)])
            seen[idx] = 1
            while queue:
                cx, cy = queue.popleft()
                for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
                    if 0 <= nx < w and 0 <= ny < h:
                        nidx = ny * w + nx
                        if not seen[nidx] and px[nx, ny] > threshold:
                            seen[nidx] = 1
                            queue.append((nx, ny))
    return count


def _coverage(mask: Image.Image) -> float:
    hist = mask.histogram()
    total = sum(hist) or 1
    return sum(hist[26:]) / total


def _thumb(img: Image.Image, w: int = 360) -> Image.Image:
    out = img.copy()
    out.thumbnail((w, w))
    return out


async def main() -> None:
    src = Path(sys.argv[1])
    outdir = Path(sys.argv[2] if len(sys.argv) > 2 else "/tmp/diagnostic")
    outdir.mkdir(parents=True, exist_ok=True)
    if not src.is_absolute():
        src = ImageService().storage_path / src

    photo = ImageOps.exif_transpose(Image.open(src)).convert("RGB")
    print(f"photo: {photo.size[0]}x{photo.size[1]}")

    garments = await AIService().detect_garments(src)
    print(f"detected: {len(garments)}")
    provider = get_provider()
    metrics = []

    annotated = photo.copy()
    draw = ImageDraw.Draw(annotated)
    W, H = photo.size
    for g in garments:
        x0, y0 = int(g.left * W), int(g.top * H)
        x1, y1 = int((g.left + g.width) * W), int((g.top + g.height) * H)
        draw.rectangle([x0, y0, x1, y1], outline=(255, 0, 0), width=3)
        if g.polygon:
            draw.line([*g.polygon[0], *g.polygon[-1]], fill=(0, 255, 0), width=2)
            for pt in g.polygon:
                draw.line([(pt[0] * W, pt[1] * H), (pt[0] * W, pt[1] * H)], fill=(0, 255, 0), width=4)

    panels = [_thumb(annotated, 512)]
    for i, g in enumerate(garments[:6]):
        box_px = _padded_box(photo.size, g.left, g.top, g.width, g.height)
        crop = photo.crop(box_px)
        work = crop.copy()
        if max(work.size) > 640:
            work.thumbnail((640, 640), Image.Resampling.LANCZOS)
        try:
            provider_rgba = provider.remove(work)
            provider_alpha = provider_rgba.split()[3].resize(crop.size, Image.Resampling.BICUBIC)
            provider_error = None
        except Exception as exc:  # noqa: BLE001 - diagnostic records it
            provider_alpha = Image.new("L", crop.size, 0)
            provider_error = getattr(exc, "code", type(exc).__name__)
        polygon_mask = (
            _mask_from_polygon(crop.size, box_px, photo.size, [tuple(p) for p in g.polygon])
            if g.polygon
            else None
        )
        segmenter = GarmentSegmenter()
        result = await asyncio.to_thread(
            segmenter.extract,
            photo,
            left=g.left,
            top=g.top,
            width=g.width,
            height=g.height,
            polygon=[tuple(p) for p in g.polygon] if g.polygon else None,
            confidence=g.confidence,
            garment_type=g.type,
        )
        final_alpha = result.cutout.split()[3]
        small = result.preview.convert("RGB").resize((128, 128))
        occupancy = sum(
            1 for px in small.getdata() if not (px[0] > 250 and px[1] > 250 and px[2] > 250)
        ) / (128 * 128)
        m = {
            "index": i,
            "type": g.type,
            "subtype": g.subtype,
            "colors": g.colors,
            "confidence": g.confidence,
            "box_frac": [round(v, 3) for v in (g.left, g.top, g.width, g.height)],
            "crop_px": list(crop.size),
            "polygon_points": len(g.polygon or []),
            "provider_error": provider_error,
            "provider_coverage": round(_coverage(provider_alpha), 3),
            "polygon_coverage": round(_coverage(polygon_mask), 3) if polygon_mask else None,
            "provider_components_128": _components(provider_alpha),
            "final_method": result.method,
            "final_coverage": round(result.coverage, 3),
            "final_components_128": _components(final_alpha),
            "robust_bbox": _robust_bbox(result.cutout.split()[3].point(lambda v: v)) if False else None,
            "cutter_size": list(result.cutout.size),
            "preview_occupancy": round(occupancy, 3),
            "needs_review": result.needs_review,
            "warnings": list(result.warnings),
        }
        metrics.append(m)
        print(json.dumps(m))
        panels.append(_thumb(crop))
        panels.append(_thumb(provider_alpha.convert("L")))
        panels.append(_thumb(result.preview, 360))

    cols = 4
    rows = (len(panels) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 372, rows * 372), (255, 255, 255))
    for idx, panel in enumerate(panels):
        x = (idx % cols) * 372 + 6
        y = (idx // cols) * 372 + 6
        sheet.paste(panel.convert("RGB"), (x, y))
    sheet_path = outdir / "contact.png"
    sheet.save(sheet_path)
    (outdir / "metrics.json").write_text(json.dumps(metrics, indent=2))
    print(f"contact sheet: {sheet_path} ({sheet.size})")


if __name__ == "__main__":
    asyncio.run(main())
