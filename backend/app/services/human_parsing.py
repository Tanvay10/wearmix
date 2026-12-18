"""Clothing-specific human parsing (SegFormer) — garment masks, not person masks.

Background-removal providers segment the salient foreground (the person). Separating a
dress from arms, face, a carried baby or a handbag requires semantic clothing
classes, which is what a human-parsing model provides. This provider is
OPTIONAL and lazy: torch/transformers are imported only when the feature is
enabled, the model session is built once per worker process, and inference is
pinned to one thread. When disabled or unavailable, garment segmentation
falls back to the polygon+provider-alpha path (flagged in extraction
warnings) — the provider is never silently swapped for background removal.
"""

import logging
import os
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
    "shirt": frozenset({"upper-clothes", "top"}),
    "t-shirt": frozenset({"upper-clothes", "top"}),
    "blouse": frozenset({"upper-clothes", "top"}),
    "top": frozenset({"upper-clothes", "top"}),
    "sweater": frozenset({"upper-clothes", "top"}),
    "hoodie": frozenset({"upper-clothes", "top"}),
    "jacket": frozenset({"upper-clothes", "top"}),
    "coat": frozenset({"upper-clothes", "top"}),
    "blazer": frozenset({"upper-clothes", "top"}),
    "cardigan": frozenset({"upper-clothes", "top"}),
    "vest": frozenset({"upper-clothes", "top"}),
    "shoes": frozenset({"shoes", "left-shoe", "right-shoe", "feet"}),
    "sneakers": frozenset({"shoes", "left-shoe", "right-shoe", "feet"}),
    "boots": frozenset({"shoes", "left-shoe", "right-shoe", "feet"}),
    "sandals": frozenset({"shoes", "left-shoe", "right-shoe", "feet"}),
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


def _persist_hf_home() -> None:
    """Point the HF cache at the persistent models volume when available."""
    import os

    models_dir = os.path.join(os.environ.get("REMBG_HOME", "/opt/rembg"), "models")
    if os.path.isdir(models_dir) and os.access(models_dir, os.W_OK):
        os.environ.setdefault("HF_HOME", os.path.join(models_dir, ".hf-cache"))


class LocalSCHPProvider:
    """SCHP ATR-18 via ONNX Runtime (opt-in; weights supplied by the operator).

    Licence: SCHP upstream code is MIT (Peike Li, 2020). The ATR/LIP
    training datasets are academic, and checkpoint terms for commercial
    use must be verified for the exact weights file you deploy — no
    weights are bundled or downloaded by this code. INT8 exports
    (~66MB) run CPU-fast; no torch required.
    """

    provider_name = "schp"

    ATR_LABELS = {
        0: "background", 1: "hat", 2: "hair", 3: "sunglasses",
        4: "upper-clothes", 5: "skirt", 6: "pants", 7: "dress",
        8: "belt", 9: "left-shoe", 10: "right-shoe", 11: "face",
        12: "left-leg", 13: "right-leg", 14: "left-arm", 15: "right-arm",
        16: "bag", 17: "scarf",
    }

    def __init__(self, model_path: str | None = None, session=None):
        self.model_path = model_path or get_settings().human_parser_model_path
        self._session = session
        self._lock = threading.Lock()

    def _load(self):
        if self._session is None:
            with self._lock:
                if self._session is None:
                    if not self.model_path or not os.path.isfile(self.model_path):
                        raise RuntimeError("SCHP model path not configured or missing")
                    import onnxruntime as ort

                    opts = ort.SessionOptions()
                    opts.intra_op_num_threads = 1
                    self._session = ort.InferenceSession(
                        self.model_path, sess_options=opts, providers=["CPUExecutionProvider"]
                    )
                    logger.info("Initialized SCHP human parser from %s", self.model_path)
        return self._session

    def parse(self, image: Image.Image) -> dict[str, Image.Image]:
        """Return label-name -> binary mask at the input image size."""
        import numpy as np

        sess = self._load()
        resized = image.resize((512, 512), Image.Resampling.BICUBIC)
        arr = np.asarray(resized).astype(np.float32) / 255.0
        mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
        std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
        x = ((arr - mean) / std).transpose(2, 0, 1)[None].astype(np.float32)
        input_name = sess.get_inputs()[0].name
        logits = sess.run(None, {input_name: x})[0]
        seg = np.asarray(logits).argmax(axis=1).squeeze()
        masks: dict[str, Image.Image] = {}
        for idx, name in self.ATR_LABELS.items():
            mask = Image.fromarray(((seg == idx).astype("uint8") * 255), mode="L")
            if mask.size != image.size:
                mask = mask.resize(image.size, Image.Resampling.NEAREST)
            masks[normalize_label(name)] = mask
        return masks


_provider: SegFormerHumanParsing | LocalSCHPProvider | None = None
_provider_lock = threading.Lock()


def get_human_parsing_provider() -> SegFormerHumanParsing | LocalSCHPProvider | None:
    """The process-wide parsing provider, or None when the feature is off.

    Disabled-by-default: enabling it pulls torch + model weights into the
    image worker, which must be a deliberate deployment choice. The provider
    kind is fixed by HUMAN_PARSING_PROVIDER ("segformer" | "schp") and
    never switched at runtime.
    """
    global _provider
    settings = get_settings()
    if not settings.human_parsing_enabled:
        return None
    kind = (settings.human_parsing_provider or "segformer").lower()
    if kind == "local":  # spec alias: HUMAN_PARSER_PROVIDER=local
        kind = "segformer"
    if kind not in ("segformer", "schp"):
        # Stale .env values (e.g. the removed "fashn") must not break
        # extraction: fall back to the default provider with a warning.
        logger.warning(
            "Unknown HUMAN_PARSING_PROVIDER=%r; falling back to segformer", kind
        )
        kind = "segformer"
    if _provider is not None:
        return _provider
    with _provider_lock:
        if _provider is None:
            _provider = LocalSCHPProvider() if kind == "schp" else SegFormerHumanParsing()
        return _provider
