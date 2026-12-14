"""OpenAI-only virtual try-on image editing adapter.

The result is a visual styling preview, not a fit or size prediction. The provider may
reinterpret garment details, so the UI must identify it as AI-generated.
"""

import asyncio
import base64
import binascii
import json
from io import BytesIO
from uuid import UUID

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import get_settings
from app.utils.errors import Coded
from app.utils.rate_limit import rate_limit_ai_request

MAX_REFERENCE_SIZE = (768, 1024)


class OpenAIImageEditError(Coded, RuntimeError):
    code = "VIRTUAL_TRYON_FAILED"

    def __init__(self, message: str, *, status: int | None = None):
        super().__init__(message, **({"status": status} if status is not None else {}))
        self.status = status


def _jpeg(data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail(MAX_REFERENCE_SIZE, Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="JPEG", quality=72, optimize=True)
            return output.getvalue()
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        raise OpenAIImageEditError("A try-on reference photo could not be prepared") from exc


def _data_url(data: bytes) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(data).decode("ascii")


class OpenAIVirtualTryOnService:
    """Make one low-quality OpenAI image edit for a user-approved try-on request."""

    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None):
        settings = get_settings()
        if not settings.effective_virtual_tryon_enabled:
            raise OpenAIImageEditError("OpenAI image generation is not configured")
        self.url = f"{settings.ai_base_url.rstrip('/')}/images/edits"
        self.api_key = settings.ai_api_key
        self.model = settings.ai_image_model
        self.quality = "low"
        self.timeout = settings.ai_timeout
        self.transport = transport

    async def generate(
        self,
        person_image: bytes,
        garment_images: list[bytes],
        garment_descriptions: list[str],
        *,
        user_id: UUID | None = None,
    ) -> tuple[bytes, dict[str, int]]:
        if not garment_images or len(garment_images) > 4:
            raise OpenAIImageEditError("Choose between one and four wardrobe garments")
        prepared = await asyncio.gather(
            asyncio.to_thread(_jpeg, person_image),
            *(asyncio.to_thread(_jpeg, data) for data in garment_images),
        )
        item_lines = "\n".join(
            f"Reference {index}: {description or 'Use the garment shown in the matching reference image.'}"
            for index, description in enumerate(garment_descriptions, start=1)
        )
        prompt = (
            "Create one realistic AI virtual try-on preview. The first reference image is the person's "
            "photo: preserve their identity, face, body proportions, pose, and background as closely as "
            "possible. The remaining reference images show the exact selected garments, in this order:\n"
            f"{item_lines}\n"
            "Dress the person in those garments only where they belong. Preserve visible colors, patterns, "
            "silhouettes, and construction details as closely as possible. Do not add extra clothes, text, "
            "or accessories. Keep the result photorealistic and compositionally close to the person photo. "
            "This is an approximate style visualization, not a fit, size, or fabric prediction."
        )
        payload = {
            "model": self.model,
            "images": [{"image_url": _data_url(data)} for data in prepared],
            "prompt": prompt,
            "n": 1,
            "size": "1024x1536",
            "quality": self.quality,
            "output_format": "jpeg",
            "background": "opaque",
        }
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        from app.services.ai_usage import ai_circuit_is_open, reserve_ai_budget, settle_ai_budget, update_ai_circuit
        if await ai_circuit_is_open("openai_compatible"):
            raise OpenAIImageEditError("OpenAI image service is temporarily unavailable")
        await rate_limit_ai_request(user_id, "image")
        try:
            usage_id = await reserve_ai_budget(
                user_id=user_id, provider="openai_compatible", feature="virtual_tryon",
                model=self.model, amount_inr=get_settings().ai_image_estimate_per_request_inr,
            )
        except Exception as exc:
            raise OpenAIImageEditError("Monthly AI budget reached or unavailable") from exc
        started = asyncio.get_running_loop().time()
        # Image edits can incur charges. Do not retry automatically: users explicitly
        # request each generation, and a transport retry could create a duplicate bill.
        try:
            async with httpx.AsyncClient(
                timeout=self.timeout,
                follow_redirects=True,
                transport=self.transport,
            ) as client:
                response = await client.post(self.url, json=payload, headers=headers)
                response.raise_for_status()
                result = response.json()
        except httpx.HTTPStatusError as exc:
            await settle_ai_budget(usage_id, succeeded=False, error_code=f"HTTP_{exc.response.status_code}", latency_ms=round((asyncio.get_running_loop().time() - started) * 1000))
            await update_ai_circuit("openai_compatible", succeeded=False)
            raise OpenAIImageEditError(
                f"OpenAI rejected the try-on request (HTTP {exc.response.status_code})",
                status=exc.response.status_code,
            ) from exc
        except httpx.HTTPError as exc:
            await settle_ai_budget(usage_id, succeeded=False, error_code="NETWORK", latency_ms=round((asyncio.get_running_loop().time() - started) * 1000))
            await update_ai_circuit("openai_compatible", succeeded=False)
            raise OpenAIImageEditError("OpenAI could not complete the try-on request") from exc
        except ValueError as exc:
            await settle_ai_budget(usage_id, succeeded=False, error_code="INVALID_RESPONSE", latency_ms=round((asyncio.get_running_loop().time() - started) * 1000))
            await update_ai_circuit("openai_compatible", succeeded=False)
            raise OpenAIImageEditError("OpenAI returned an unreadable try-on response") from exc

        try:
            encoded = result["data"][0]["b64_json"]
            image = base64.b64decode(encoded, validate=True)
            with Image.open(BytesIO(image)) as check:
                check.verify()
            usage_raw = result.get("usage") or {}
            usage = {
                key: int(value)
                for key, value in usage_raw.items()
                if key in {"total_tokens", "input_tokens", "output_tokens"}
                and isinstance(value, (int, float))
            }
            await settle_ai_budget(
                usage_id, succeeded=True,
                latency_ms=round((asyncio.get_running_loop().time() - started) * 1000),
            )
            await update_ai_circuit("openai_compatible", succeeded=True)
            return image, usage
        except (KeyError, IndexError, TypeError, binascii.Error, OSError, UnidentifiedImageError) as exc:
            await settle_ai_budget(usage_id, succeeded=False, error_code="INVALID_RESPONSE", latency_ms=round((asyncio.get_running_loop().time() - started) * 1000))
            await update_ai_circuit("openai_compatible", succeeded=False)
            raise OpenAIImageEditError("OpenAI returned no valid try-on image") from exc

