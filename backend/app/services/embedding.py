"""Local SigLIP2 embeddings for similar-product matching (CPU, lazy).

One lock-guarded lazy model load in the image worker; embeddings are
L2-normalized mean-pooled vision features. Disabled or unavailable
(transformers missing) returns None and callers simply skip embedding —
extraction itself never fails for this.
"""

import logging
import os
import threading

import numpy as np
from PIL import Image

from app.config import get_settings

logger = logging.getLogger(__name__)


class DisabledEmbeddingProvider:
    provider_name = "disabled"

    def embed(self, image: Image.Image) -> list[float] | None:
        return None


class LocalSigLIP2Provider:
    provider_name = "siglip2"

    def __init__(self, model_id: str | None = None):
        self.model_id = model_id or get_settings().embedding_model
        self._processor = None
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            with self._lock:
                if self._model is None:
                    models_dir = os.path.join(os.environ.get("REMBG_HOME", "/opt/rembg"), "models")
                    if os.path.isdir(models_dir) and os.access(models_dir, os.W_OK):
                        os.environ.setdefault("HF_HOME", os.path.join(models_dir, ".hf-cache"))
                    import torch
                    from transformers import AutoProcessor, SiglipVisionModel

                    torch.set_num_threads(1)
                    self._processor = AutoProcessor.from_pretrained(self.model_id)
                    self._model = SiglipVisionModel.from_pretrained(self.model_id)
                    self._model.eval()
                    logger.info("Initialized SigLIP2 embedding model %s", self.model_id)
        return self._processor, self._model

    def embed(self, image: Image.Image) -> list[float] | None:
        try:
            import torch

            processor, model = self._load()
            inputs = processor(images=image.convert("RGB"), return_tensors="pt")
            with torch.no_grad():
                out = model(**inputs)
            pooled = out.last_hidden_state.mean(dim=1)[0].cpu().numpy().astype(np.float32)
            norm = float(np.linalg.norm(pooled))
            if norm == 0:
                return None
            return (pooled / norm).tolist()
        except Exception as exc:  # noqa: BLE001 - embedding is best-effort
            logger.warning("Embedding failed (%s): %s", type(exc).__name__, exc)
            return None


_provider: LocalSigLIP2Provider | None = None
_provider_lock = threading.Lock()


def get_embedding_provider() -> LocalSigLIP2Provider | DisabledEmbeddingProvider:
    """The configured embedding provider (lazy; never loads at import)."""
    global _provider
    if get_settings().embedding_provider != "local":
        return DisabledEmbeddingProvider()
    if _provider is not None:
        return _provider
    with _provider_lock:
        if _provider is None:
            _provider = LocalSigLIP2Provider()
        return _provider
