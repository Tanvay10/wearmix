"""Clothing-specific human parsing (SegFormer) — garment masks, not person masks.

rembg/ClearBackdrop segment the salient foreground (the person). Separating a
dress from arms, face, a carried baby or a handbag requires semantic clothing
classes, which is what a human-parsing model provides. This provider is
OPTIONAL and lazy: torch/transformers are imported only when the feature is
enabled, the model session is built once per worker process, and inference is
pinned to one thread. When disabled or unavailable, garment segmentation
falls back to the polygon+provider-alpha path (flagged in extraction
warnings) — the provider is never silently swapped for background removal.
"""

import logging
import re
import threading

from PIL import Image

from app.config import get_settings

logger = logging.getLogger(__name__)

# Gemini garment type -> acceptable parsing label names (normalized below).
GARMENT_CLASS_LABELS: dict[str, frozenset[str]] = {
    "dress": frozenset({"dress"}),
    "skirt": frozenset({"skirt"}),
    "pants": frozenset({"pants"}),
    "trousers": frozenset({"pants"}),
    "jeans": frozenset({"pants"}),
    "shorts": frozenset({"shorts", "pants"}),
    "shirt": frozenset({"upper-clothes"}),
    "t-shirt": frozenset({"upper-clothes"}),
    "blouse": frozenset({"upper-clothes"}),
    "top": frozenset({"upper-clothes"}),
    "sweater": frozenset({"upper-clothes"}),
    "hoodie": frozenset({"upper-clothes"}),
    "jacket": frozenset({"upper-clothes"}),
    "coat": frozenset({"upper-clothes"}),
    "blazer": frozenset({"upper-clothes"}),
    "cardigan": frozenset({"upper-clothes"}),
    "vest": frozenset({"upper-clothes"}),
    "shoes": frozenset({"shoes", "left-shoe", "right-shoe"}),
    "sneakers": frozenset({"shoes", "left-shoe", "right-shoe"}),
    "boots": frozenset({"shoes", "left-shoe", "right-shoe"}),
    "sandals": frozenset({"shoes", "left-shoe", "right-shoe"}),
    "hat": frozenset({"hat"}),
    "cap": frozenset({"hat"}),
    "bag": frozenset({"bag"}),
    "handbag": frozenset({"bag"}),
    "tote": frozenset({"bag"}),
    "backpack": frozenset({"bag"}),
}


def normalize_label(name: str) -> str:
    return re.sub(r"[\s_]+", "-", name.strip().lower())


def labels_for_garment(garment_type: str | None) -> frozenset[str] | None:
    """Parsing label names for a Gemini garment type, or None when unmapped
    (e.g. tie — no parsing class exists; the polygon path handles it)."""
    if not garment_type:
        return None
    return GARMENT_CLASS_LABELS.get(garment_type.strip().lower())


class SegFormerHumanParsing:
    """SegFormer clothes-parsing inference, lazy singleton per process."""

    provider_name = "segformer-human-parsing"

    def __init__(self, model_id: str | None = None):
        self.model_id = model_id or get_settings().human_parsing_model
        self._model = None
        self._processor = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    # Persist weights in the rembg_models volume when present
                    # so container recreates don't re-download the checkpoint.
                    import os

                    models_dir = os.path.join(os.environ.get("REMBG_HOME", "/opt/rembg"), "models")
                    if os.path.isdir(models_dir) and os.access(models_dir, os.W_OK):
                        os.environ.setdefault("HF_HOME", os.path.join(models_dir, ".hf-cache"))
                    import torch
                    from transformers import AutoImageProcessor, SegformerForSemanticSegmentation

                    torch.set_num_threads(1)
                    self._processor = AutoImageProcessor.from_pretrained(self.model_id)
                    self._model = SegformerForSemanticSegmentation.from_pretrained(self.model_id)
                    self._model.eval()
                    logger.info("Initialized human parsing model %s", self.model_id)
        return self._processor, self._model

    def parse(self, image: Image.Image) -> dict[str, Image.Image]:
        """Return label-name -> binary mask at the input image size."""
        import torch

        processor, model = self._load()
        inputs = processor(images=image, return_tensors="pt")
        with torch.no_grad():
            logits = model(**inputs).logits
        upsampled = torch.nn.functional.interpolate(
            logits,
            size=(image.height, image.width),
            mode="bilinear",
            align_corners=False,
        )
        label_map = upsampled.argmax(dim=1)[0].cpu().numpy()
        masks: dict[str, Image.Image] = {}
        for idx, name in model.config.id2label.items():
            key = normalize_label(str(name))
            arr = (label_map == int(idx)).astype("uint8") * 255
            masks[key] = Image.fromarray(arr, mode="L")
        return masks


_provider: SegFormerHumanParsing | None = None
_provider_lock = threading.Lock()


def get_human_parsing_provider() -> SegFormerHumanParsing | None:
    """The process-wide parsing provider, or None when the feature is off.

    Disabled-by-default: enabling it pulls torch + model weights into the
    image worker, which must be a deliberate deployment choice.
    """
    global _provider
    if not get_settings().human_parsing_enabled:
        return None
    if _provider is not None:
        return _provider
    with _provider_lock:
        if _provider is None:
            _provider = SegFormerHumanParsing()
        return _provider
