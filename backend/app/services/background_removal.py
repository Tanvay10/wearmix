import logging
import threading
import time
from abc import ABC, abstractmethod
from io import BytesIO

import httpx
from PIL import Image

from app.config import get_settings

logger = logging.getLogger(__name__)


class BackgroundRemovalProvider(ABC):
    provider_name: str | None = None

    @abstractmethod
    def remove(self, image: Image.Image) -> Image.Image:
        """Remove background from image. Returns RGBA image with transparent background."""

    def initialize(self) -> None:
        """Warm any process-wide runtime state. Hosted providers need nothing."""


class BackgroundRemovalError(RuntimeError):
    """Hosted background-removal failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


# rembg is imported lazily because it is an optional extra (requirements-extras.txt): a
# module-level import would break every install that uses the hosted provider or none.
class RembgProvider(BackgroundRemovalProvider):
    provider_name = "rembg"

    """Local rembg inference (preferred provider). One lazily-built ONNX
    session per worker process, reused for every job; rembg downloads the
    model into REMBG_HOME only when it is missing from the persistent volume.
    """

    def __init__(self, model: str = "u2net"):
        self.model = model
        self._session = None
        self._session_lock = threading.Lock()

    def initialize(self) -> None:
        """Create the singleton session once (image-worker startup)."""
        self._get_session()

    def _get_session(self):
        # Double-checked locking: concurrent first jobs must not race to build
        # multiple ONNX sessions (or trigger duplicate model downloads).
        if self._session is None:
            with self._session_lock:
                if self._session is None:
                    from rembg import new_session

                    self._session = new_session(self.model)
                    logger.info("Initialized rembg session for model %s", self.model)
        return self._session

    def remove(self, image: Image.Image) -> Image.Image:
        from rembg import remove

        return remove(image, session=self._get_session())


_provider: BackgroundRemovalProvider | None = None
_provider_lock = threading.Lock()


def get_provider() -> BackgroundRemovalProvider:
    global _provider
    if _provider is not None:
        return _provider

    # Several jobs can ask for the provider in parallel threads on first use;
    # construct the process-wide singleton exactly once.
    with _provider_lock:
        if _provider is not None:
            return _provider

        settings = get_settings()
        _provider = RembgProvider(model=settings.bg_removal_model)
        return _provider


def initialize_provider() -> BackgroundRemovalProvider:
    """Return the singleton provider and initialize its runtime state once.

    For rembg this builds the one process-wide ONNX session (downloading
    the model into the persistent volume only if missing).
    """
    provider = get_provider()
    provider.initialize()
    return provider
