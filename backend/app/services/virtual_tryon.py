"""Virtual try-on providers: Leffa (remote service) or disabled.

Leffa (franciszzj/Leffa, MIT code + weights) is a diffusion try-on model
needing ~8GB VRAM-class hardware — it never runs in the CPU backend image.
Instead it runs in the separate, profile-gated `vton-gpu` compose service
(`vton-service/`), and this provider is a thin HTTP client to it. There is
no fallback to any paid API: when the service is unreachable or unloaded,
generation fails loudly as unavailable and the job is recorded failed.
"""

import asyncio
import base64
import logging
import threading
import time
from io import BytesIO

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import get_settings

logger = logging.getLogger(__name__)

# Gemini garment type -> try-on category (remote model supported set).
CATEGORY_BY_GARMENT_TYPE: dict[str, str] = {
    "shirt": "tops",
    "t-shirt": "tops",
    "sweater": "tops",
    "hoodie": "tops",
    "jacket": "tops",
    "coat": "tops",
    "blazer": "tops",
    "cardigan": "tops",
    "vest": "tops",
    "blouse": "tops",
    "top": "tops",
    "pants": "bottoms",
    "trousers": "bottoms",
    "jeans": "bottoms",
    "shorts": "bottoms",
    "skirt": "bottoms",
    "dress": "one-pieces",
    "jumpsuit": "one-pieces",
    "romper": "one-pieces",
}

TRYON_CATEGORIES = frozenset({"tops", "bottoms", "one-pieces"})

MAX_INPUT_BYTES = 25 * 1024 * 1024
MAX_INPUT_SIDE = 2048
_HEALTH_TTL_SECONDS = 30.0


def category_for_garment_type(garment_type: str | None) -> str | None:
    if not garment_type:
        return None
    return CATEGORY_BY_GARMENT_TYPE.get(garment_type.strip().lower())


class VtonError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _prepare(data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((768, 1024), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="JPEG", quality=82, optimize=True)
            return output.getvalue()
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        raise VtonError("vton_invalid_image", "Try-on image could not be prepared") from exc


class DisabledVirtualTryOnProvider:
    provider_name = "disabled"

    def is_available(self) -> bool:
        return False

    def health_check(self) -> dict:
        return {"available": False, "provider": self.provider_name, "detail": "disabled by configuration"}

    def validate_inputs(self, person_image: bytes, garment_image: bytes, category: str = "auto") -> None:
        raise VtonError("vton_disabled", "Virtual try-on is not enabled")

    async def generate(self, person_image: bytes, garment_image: bytes, *, category: str = "auto", user_id=None):
        raise VtonError("vton_disabled", "Virtual try-on is not enabled")


class LeffaVirtualTryOnProvider:
    """HTTP client for the separate Leffa inference service (`vton-gpu`)."""

    provider_name = "leffa"

    def __init__(self, *, transport: httpx.BaseTransport | None = None, service_url: str | None = None):
        settings = get_settings()
        self.service_url = (service_url or settings.vton_service_url or "http://vton-gpu:8000").rstrip("/")
        self.transport = transport
        self._health_cache: tuple[float, bool] = (0.0, False)
        self._health_lock = threading.Lock()

    def health_check(self) -> dict:
        try:
            with httpx.Client(timeout=3, transport=self.transport) as client:
                response = client.get(f"{self.service_url}/health")
            if response.status_code == 200:
                payload = response.json()
                return {
                    "available": bool(payload.get("available")),
                    "provider": self.provider_name,
                    "detail": str(payload.get("detail") or payload.get("device") or "ok"),
                }
        except Exception:  # noqa: BLE001 - health probe must never raise
            pass
        return {"available": False, "provider": self.provider_name, "detail": "service unreachable"}

    def is_available(self) -> bool:
        now = time.monotonic()
        cached_at, cached = self._health_cache
        if now - cached_at < _HEALTH_TTL_SECONDS:
            return cached
        with self._health_lock:
            now = time.monotonic()
            cached_at, cached = self._health_cache
            if now - cached_at < _HEALTH_TTL_SECONDS:
                return cached
            available = bool(self.health_check().get("available"))
            self._health_cache = (now, available)
            return available

    def validate_inputs(self, person_image: bytes, garment_image: bytes, category: str = "auto") -> None:
        if category not in TRYON_CATEGORIES and category != "auto":
            raise VtonError("vton_invalid_input", f"Unsupported try-on category: {category!r}")
        for label, data in (("person", person_image), ("garment", garment_image)):
            if len(data) > MAX_INPUT_BYTES:
                raise VtonError("vton_invalid_input", f"{label} image exceeds the size limit")
            try:
                with Image.open(BytesIO(data)) as img:
                    img.verify()
                    if max(img.size) > MAX_INPUT_SIDE:
                        raise VtonError(
                            "vton_invalid_input", f"{label} image is larger than {MAX_INPUT_SIDE}px"
                        )
            except VtonError:
                raise
            except (OSError, UnidentifiedImageError, ValueError) as exc:
                raise VtonError("vton_invalid_image", f"{label} image is not a valid image") from exc

    async def generate(
        self, person_image: bytes, garment_image: bytes, *, category: str = "auto", user_id=None
    ) -> tuple[bytes, dict]:
        self.validate_inputs(person_image, garment_image, category)
        person_prep, garment_prep = await asyncio.gather(
            asyncio.to_thread(_prepare, person_image), asyncio.to_thread(_prepare, garment_image)
        )
        payload = {
            "person_image": "data:image/jpeg;base64," + base64.b64encode(person_prep).decode("ascii"),
            "garment_image": "data:image/jpeg;base64," + base64.b64encode(garment_prep).decode("ascii"),
            "category": category if category in TRYON_CATEGORIES else "auto",
        }
        timeout = httpx.Timeout(get_settings().virtual_tryon_job_timeout, connect=10)
        try:
            async with httpx.AsyncClient(timeout=timeout, transport=self.transport) as client:
                response = await client.post(f"{self.service_url}/generate", json=payload)
        except httpx.HTTPError as exc:
            raise VtonError("vton_unavailable", "Try-on service could not be reached") from exc

        status = response.status_code
        if status in (401, 403):
            raise VtonError("vton_auth_failed", f"Try-on service rejected the request (HTTP {status})")
        if status == 422:
            raise VtonError("vton_invalid_input", "Try-on service rejected the inputs")
        if status == 429:
            raise VtonError("vton_quota", "Try-on service is busy; retry later")
        if status == 503:
            raise VtonError("vton_unavailable", "Try-on service is unavailable or still loading")
        if status != 200:
            raise VtonError("vton_failed", f"Try-on service returned HTTP {status}")

        try:
            encoded = response.json()["image"]
            if encoded.startswith("data:"):
                encoded = encoded.split(",", 1)[1]
            result_bytes = base64.b64decode(encoded, validate=True)
            with Image.open(BytesIO(result_bytes)) as check:
                check.verify()
        except Exception as exc:
            raise VtonError("vton_no_result", "Try-on service returned no usable image") from exc
        return result_bytes, {"provider": "leffa", "service": self.service_url}


def get_vton_provider(
    *, transport: httpx.BaseTransport | None = None
) -> LeffaVirtualTryOnProvider | DisabledVirtualTryOnProvider:
    """The configured provider. Only an explicitly enabled Leffa service
    URL generates; everything else (including any legacy "fashn" value)
    resolves to disabled — never a silent switch to a paid API."""
    settings = get_settings()
    if settings.vton_enabled and settings.virtual_tryon_provider == "leffa":
        return LeffaVirtualTryOnProvider(transport=transport)
    return DisabledVirtualTryOnProvider()
