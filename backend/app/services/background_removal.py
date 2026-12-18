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


class ClearBackdropProvider(BackgroundRemovalProvider):
    provider_name = "clearbackdrop"

    """Optional hosted provider: ClearBackdrop API.

    Sends one garment crop per call (`image` multipart field, `model` query
    param, `X-API-Key` header) and validates the transparent PNG that comes
    back. Transient failures (network, 429, 5xx) retry with exponential
    backoff up to two retries; auth failures and invalid images never retry.
    No local model is loaded when this provider is selected.
    """

    DEFAULT_API_URL = "https://clearbackdrop.com/api/v1/remove-background"

    def __init__(
        self,
        api_key: str | None = None,
        model: str = "fast",
        timeout: float = 60,
        max_attempts: int = 3,
        transport: httpx.BaseTransport | None = None,
        api_url: str | None = None,
    ):
        self.api_key = api_key
        self.model = (model or "fast").lower()
        self.timeout = timeout
        self.max_attempts = max(1, max_attempts)
        self.transport = transport
        self.api_url = api_url or self.DEFAULT_API_URL
        self.last_model_used: str | None = None

    def remove(self, image: Image.Image) -> Image.Image:
        buf = BytesIO()
        image.convert("RGB").save(buf, format="PNG")
        payload = buf.getvalue()
        headers = {"X-API-Key": self.api_key} if self.api_key else {}

        backoff = 1.0
        for attempt in range(1, self.max_attempts + 1):
            try:
                with httpx.Client(
                    timeout=self.timeout,
                    transport=self.transport,
                    follow_redirects=True,
                ) as client:
                    response = client.post(
                        self.api_url,
                        params={"model": self.model},
                        headers=headers,
                        files={"image": ("garment.png", payload, "image/png")},
                    )
            except httpx.HTTPError as exc:
                if attempt >= self.max_attempts:
                    raise BackgroundRemovalError(
                        "clearbackdrop_unavailable",
                        "ClearBackdrop could not be reached",
                    ) from exc
                time.sleep(backoff)
                backoff *= 2
                continue

            status = response.status_code
            if status in (401, 403):
                raise BackgroundRemovalError(
                    "clearbackdrop_auth_failed",
                    f"ClearBackdrop rejected the API key (HTTP {status})",
                )
            if status == 429 or status >= 500:
                if attempt >= self.max_attempts:
                    code = (
                        "clearbackdrop_rate_limited"
                        if status == 429
                        else "clearbackdrop_unavailable"
                    )
                    raise BackgroundRemovalError(code, f"ClearBackdrop returned HTTP {status}")
                time.sleep(backoff)
                backoff *= 2
                continue
            if status != 200:
                raise BackgroundRemovalError(
                    "clearbackdrop_invalid_request",
                    f"ClearBackdrop returned HTTP {status}",
                )

            self.last_model_used = response.headers.get("x-model-used") or self.model
            return self._validate_png(response.content)

        raise BackgroundRemovalError("clearbackdrop_unavailable", "ClearBackdrop failed")  # pragma: no cover

    @staticmethod
    def _validate_png(content: bytes) -> Image.Image:
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise BackgroundRemovalError(
                "clearbackdrop_invalid_image", "ClearBackdrop did not return a PNG"
            )
        try:
            image = Image.open(BytesIO(content))
            image.load()
        except Exception as exc:
            raise BackgroundRemovalError(
                "clearbackdrop_invalid_image", "ClearBackdrop returned an unreadable image"
            ) from exc
        rgba = image.convert("RGBA")
        if rgba.split()[3].getextrema()[0] == 255:
            raise BackgroundRemovalError(
                "clearbackdrop_invalid_image",
                "ClearBackdrop returned a fully opaque image (background not removed)",
            )
        return rgba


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
        provider_kind = (settings.background_removal_provider or "rembg").lower()
        if provider_kind == "rembg":
            provider: BackgroundRemovalProvider = RembgProvider(
                model=settings.bg_removal_model
            )
        elif provider_kind == "clearbackdrop":
            provider = ClearBackdropProvider(
                api_key=settings.clearbackdrop_api_key,
                model=settings.clearbackdrop_model,
                timeout=settings.clearbackdrop_timeout,
                api_url=settings.clearbackdrop_api_url,
            )
        else:
            raise ValueError(
                f"Unknown BACKGROUND_REMOVAL_PROVIDER: {provider_kind!r}. "
                "Use 'rembg' or 'clearbackdrop'."
            )
        _provider = provider
        return _provider


def initialize_provider() -> BackgroundRemovalProvider:
    """Return the singleton provider and initialize its runtime state once.

    For rembg this builds the one process-wide ONNX session (downloading the
    model into the persistent volume only if missing); for ClearBackdrop it
    is a no-op beyond constructing the singleton. Called at image-worker
    startup only — never in the API process.
    """
    provider = get_provider()
    provider.initialize()
    return provider
