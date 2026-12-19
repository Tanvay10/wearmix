"""Clothing-specific human parsing via SCHP ATR-18 ONNX (CPU, no torch).

Background removal segments the salient foreground (the person); separating a
dress from arms, face, a carried baby or a handbag requires semantic clothing
classes. SCHP provides them with a small INT8 ONNX model run by onnxruntime:
weights are operator-supplied (HUMAN_PARSER_MODEL_PATH), the session is built
once per worker process, and inference stays single-threaded.

Licence: SCHP upstream code is MIT (Peike Li, 2020). The ATR/LIP training
datasets are academic and the checkpoint packaging does not itself grant
commercial rights — verify the exact weights before commercial deployment.
No weights are bundled or downloaded by this code.
"""

import logging
import os
import re
import threading

from PIL import Image

from app.config import get_settings

logger = logging.getLogger(__name__)

# Gemini garment type -> SCHP ATR-18 label names (normalized below).
GARMENT_CLASS_LABELS: dict[str, frozenset[str]] = {
    "dress": frozenset({"dress"}),
    "jumpsuit": frozenset({"dress"}),
    "skirt": frozenset({"skirt"}),
    "pants": frozenset({"pants"}),
    "trousers": frozenset({"pants"}),
    "jeans": frozenset({"pants"}),
    "shorts": frozenset({"pants"}),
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
    "shoes": frozenset({"left-shoe", "right-shoe"}),
    "sneakers": frozenset({"left-shoe", "right-shoe"}),
    "boots": frozenset({"left-shoe", "right-shoe"}),
    "sandals": frozenset({"left-shoe", "right-shoe"}),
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


class LocalSCHPProvider:
    """SCHP ATR-18 via ONNX Runtime (weights supplied by the operator)."""

    provider_name = "schp"

    ATR_LABELS = {
        0: "background",
        1: "hat",
        2: "hair",
        3: "sunglasses",
        4: "upper-clothes",
        5: "skirt",
        6: "pants",
        7: "dress",
        8: "belt",
        9: "left-shoe",
        10: "right-shoe",
        11: "face",
        12: "left-leg",
        13: "right-leg",
        14: "left-arm",
        15: "right-arm",
        16: "bag",
        17: "scarf",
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
                        self.model_path,
                        sess_options=opts,
                        providers=["CPUExecutionProvider"],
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


_provider: LocalSCHPProvider | None = None
_provider_lock = threading.Lock()


def get_human_parsing_provider() -> LocalSCHPProvider | None:
    """The process-wide SCHP provider, or None when parsing is disabled.

    Enabled deliberately via HUMAN_PARSING_ENABLED; the provider kind is
    SCHP ONNX only (a "local" alias maps here). Unknown legacy values fall
    back to SCHP with a warning instead of breaking extraction jobs.
    """
    global _provider
    settings = get_settings()
    if not settings.human_parsing_enabled:
        return None
    kind = (settings.human_parsing_provider or "schp").lower()
    if kind == "local":
        kind = "schp"
    if kind != "schp":
        logger.warning("Unsupported HUMAN_PARSING_PROVIDER=%r; using SCHP ONNX", kind)
    if _provider is not None:
        return _provider
    with _provider_lock:
        if _provider is None:
            _provider = LocalSCHPProvider()
        return _provider
