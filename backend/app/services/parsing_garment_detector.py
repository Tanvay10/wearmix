"""Fully local garment detection from SCHP ATR-18 parsing masks.

No paid API and no new model: the SCHP ONNX parser we already run for
segmentation also names the garment classes present in a full-body outfit
photo, so one parse yields one detection per garment class (all connected
regions of a class are kept and merged, never just the largest). Colours come
from the actual garment pixels; attributes the parser cannot know (pattern,
material, style) stay empty instead of being guessed.

Limits, stated honestly: ATR-18 cannot separate a shirt from a jacket
(both "upper-clothes") and has no hands/tie classes, so overlapping layers
may merge into one detection and fine accessories may be missed. Boxes are
class extents, not tight per-instance outlines.
"""

import logging
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageOps

from app.services.garment_detector import DetectedGarment
from app.services.human_parsing import get_human_parsing_provider
from app.services.local_image_features import dominant_colors
from app.utils.errors import CodedValueError

logger = logging.getLogger(__name__)

MAX_DETECTION_SIDE = 1024
MIN_REGION_COVERAGE = 0.01  # of the photo; smaller class regions are noise

# SCHP ATR label -> Wearmix garment type.
LABEL_TO_GARMENT: dict[str, str] = {
    "upper-clothes": "shirt",
    "pants": "pants",
    "dress": "dress",
    "skirt": "skirt",
    "hat": "hat",
    "bag": "bag",
}
SHOE_LABELS = ("left-shoe", "right-shoe")


def _jpeg_bytes(image: Image.Image) -> bytes:
    buf = BytesIO()
    image.save(buf, format="JPEG", quality=80, optimize=True)
    return buf.getvalue()


def detect_from_masks(
    image: Image.Image, masks: dict[str, Image.Image]
) -> list[DetectedGarment]:
    """One detection per garment class present, merged across its regions."""
    width, height = image.size
    groups: dict[str, list[Image.Image]] = {}
    for label, garment_type in LABEL_TO_GARMENT.items():
        mask = masks.get(label)
        if mask is not None:
            groups.setdefault(garment_type, []).append(mask)
    shoe_masks = [masks[label] for label in SHOE_LABELS if masks.get(label) is not None]
    if shoe_masks:
        groups.setdefault("shoes", []).extend(shoe_masks)

    detections: list[DetectedGarment] = []
    for garment_type, label_masks in groups.items():
        bbox = None
        for mask in label_masks:
            part = mask.getbbox()
            if part is None:
                continue
            bbox = part if bbox is None else (
                min(bbox[0], part[0]),
                min(bbox[1], part[1]),
                max(bbox[2], part[2]),
                max(bbox[3], part[3]),
            )
        if bbox is None:
            continue
        left, top, right, bottom = bbox
        box_w, box_h = right - left, bottom - top
        if box_w <= 0 or box_h <= 0:
            continue
        area_frac = (box_w * box_h) / (width * height)
        if area_frac < MIN_REGION_COVERAGE:
            continue
        colors = dominant_colors(_jpeg_bytes(image.crop(bbox)))
        detections.append(
            DetectedGarment(
                type=garment_type,
                colors=colors,
                left=left / width,
                top=top / height,
                width=box_w / width,
                height=box_h / height,
                # Class extent is exact; bigger regions are more reliable.
                confidence=round(min(0.95, 0.55 + min(0.4, area_frac)), 2),
            )
        )
    detections.sort(key=lambda d: d.width * d.height, reverse=True)
    return detections


def detect_garments(image_path: str | Path) -> list[DetectedGarment]:
    """Detect garments locally by parsing the photo with SCHP.

    Raises AI_VISION_DISABLED when parsing is not enabled/configured, so the
    UI can distinguish "no local segmentation available" from "no garments".
    """
    parser = get_human_parsing_provider()
    if parser is None:
        raise CodedValueError(
            "Local garment detection requires human parsing (set HUMAN_PARSING_ENABLED=true)",
            code="AI_VISION_DISABLED",
        )
    with Image.open(image_path) as source:
        image = ImageOps.exif_transpose(source).convert("RGB")
    if max(image.size) > MAX_DETECTION_SIDE:
        image.thumbnail((MAX_DETECTION_SIDE, MAX_DETECTION_SIDE), Image.Resampling.LANCZOS)
    masks = parser.parse(image)
    return detect_from_masks(image, masks)
