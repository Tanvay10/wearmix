"""Optional RF-DETR Small inference using a locally supplied garment checkpoint.

No model download is attempted. A custom apparel checkpoint and its license review
are required because a generic detector's labels will not cover Wearmix categories.
"""

from functools import lru_cache
from pathlib import Path
from io import BytesIO

from PIL import Image

from app.config import get_settings
from app.services.garment_detector import DetectedGarment
from app.services.local_image_features import dominant_colors

_CATEGORY_HINTS = {
    "shirt": ("shirt", "top", "blouse", "tee", "t-shirt"),
    "pants": ("pant", "trouser", "jean", "legging"),
    "dress": ("dress", "gown", "one-piece"),
    "skirt": ("skirt",),
    "jacket": ("jacket", "coat", "blazer", "cardigan"),
    "shoes": ("shoe", "sneaker", "boot", "loafer", "heel", "sandal"),
    "bag": ("bag", "purse", "backpack"),
    "accessory": ("watch", "belt", "hat", "scarf", "accessory"),
}


@lru_cache(maxsize=1)
def _model():
    settings = get_settings()
    checkpoint = settings.rfdetr_checkpoint_path
    class_names = [name.strip() for name in settings.rfdetr_class_names.split(",") if name.strip()]
    if not checkpoint or not Path(checkpoint).is_file():
        raise RuntimeError("RF-DETR requires a local, reviewed garment checkpoint")
    if not class_names:
        raise RuntimeError("RF-DETR class labels are required for apparel detection")
    try:
        from rfdetr import RFDETRSmall
    except ImportError as exc:
        raise RuntimeError("Install the optional RF-DETR local vision dependencies") from exc
    # Inference weights never download implicitly: only the configured checkpoint is loaded.
    return RFDETRSmall(pretrain_weights=checkpoint), class_names


def detect_garments(image_path: str | Path, *, threshold: float = 0.35) -> list[DetectedGarment]:
    model, labels = _model()
    with Image.open(image_path) as source:
        image = source.convert("RGB")
        width, height = image.size
        detections = model.predict(image, threshold=threshold)
    boxes = getattr(detections, "xyxy", None)
    scores = getattr(detections, "confidence", None)
    classes = getattr(detections, "class_id", None)
    if boxes is None or scores is None or classes is None:
        raise RuntimeError("RF-DETR returned an unsupported detections result")
    result = []
    for box, score, class_id in zip(boxes, scores, classes):
        label = labels[int(class_id)].lower() if int(class_id) < len(labels) else ""
        garment_type = next(
            (category for category, hints in _CATEGORY_HINTS.items() if any(hint in label for hint in hints)),
            "unknown",
        )
        x1, y1, x2, y2 = [float(value) for value in box]
        left, top = max(0.0, x1 / width), max(0.0, y1 / height)
        right, bottom = min(1.0, x2 / width), min(1.0, y2 / height)
        if right - left < 0.02 or bottom - top < 0.02:
            continue
        crop = image.crop((int(left * width), int(top * height), int(right * width), int(bottom * height)))
        buffer = BytesIO()
        crop.save(buffer, format="JPEG", quality=85)
        result.append(DetectedGarment(
            garment_type, dominant_colors(buffer.getvalue()), left, top,
            right - left, bottom - top, float(score),
        ))
    return sorted(result, key=lambda value: value.confidence, reverse=True)[:8]
