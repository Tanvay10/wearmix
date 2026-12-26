"""Product-image providers: local registration or hosted AI re-rendering.

The wardrobe product image is normally the locally normalized preview
produced by garment segmentation (human parsing / polygon+provider alpha,
trimmed and framed on a white canvas). "Generating" a product photo locally
therefore means registering that existing preview as a completed generation
— instant, free, and identical pixels.

`PRODUCT_IMAGE_PROVIDER=meta_image` instead re-renders the extracted cutout
as a studio product photo with Meta's Muse Image model (OpenAI-compatible
Images API at https://api.meta.ai/v1). It is paid per image, only runs on an
explicit user request, reserves against the shared AI budget first, and its
output is a presentation asset the user must activate. Any other value
(including a legacy `gemini` in an old .env) resolves to the disabled
provider so no paid call can happen by accident.
"""

from __future__ import annotations

import base64
import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID

import httpx
from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.product_photo import ProductImageGeneration

logger = logging.getLogger(__name__)

PROMPT_VERSION = "local-v1"
AI_PROMPT_VERSION = "meta-edit-v3"
PHOTOGRAPHY_STYLE = "ghost_mannequin"
REFERENCE_MAX_SIDE = 1024
PRODUCT_IMAGE_SIZE = "1024x1024"
OUTFIT_PREVIEW_PROMPT_VERSION = "outfit-v1"

# Written for an image-editing model: one garment image in, one clean product
# photo out. It must preserve the design (no invented logos, no restyling) and
# remove the wearer, which is the part local segmentation cannot do. The model
# happily substitutes a similar-looking item, so identity constraints come
# first and are repeated - a wrong garment is worse than a rough cutout.
PRODUCT_PHOTO_PROMPT = (
    "Create a professional e-commerce product photo from @Image1. "
    "The item in @Image1 is the only product reference: reproduce exactly the same garment - "
    "same silhouette, same shape and proportions, same colour, pattern, material, "
    "seams, trims and details. Do not redesign it, do not change its style or cut, "
    "do not add or remove parts, do not substitute a similar item. "
    "Show it as a flat-lay or invisible ghost-mannequin shot on a pure white background, "
    "centred, front view, natural proportions, soft even studio lighting with a subtle shadow. "
    "Remove the person, hands, phone, hanger and any background. "
    "Where the person hides part of the garment, continue the visible design consistently."
)

# Added only when the caller also sends the original worn photo: it resolves
# the ambiguity a rough cutout leaves (a cap's brim vs a beret's), at the cost
# of asking the model to ignore a person that is fully visible in that input.
PRODUCT_PHOTO_CONTEXT_PROMPT = (
    " @Image2 is the original photo the item was worn in. Use it ONLY to understand the "
    "item's true shape and hidden details - never copy the person, hands, pose or "
    "background from it into the output."
)


def cache_source_hash(reference_bytes: bytes, *, model: str = "local") -> str:
    material = "|".join(
        [
            hashlib.sha256(reference_bytes).hexdigest(),
            model,
            PROMPT_VERSION,
        ]
    )
    return hashlib.sha256(material.encode()).hexdigest()


class ProductImageError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass
class ProductImageResult:
    image_bytes: bytes
    width: int
    height: int
    input_width: int
    input_height: int


def _prepare_reference(image_bytes: bytes) -> tuple[bytes, int, int]:
    """Trim transparent margins, composite onto white, bound the long side."""
    try:
        with Image.open(BytesIO(image_bytes)) as opened:
            image = opened.convert("RGBA")
            input_w, input_h = image.size
            alpha_bbox = image.split()[3].getbbox()
            if alpha_bbox is not None and alpha_bbox != (0, 0, image.width, image.height):
                pad_x = int((alpha_bbox[2] - alpha_bbox[0]) * 0.08)
                pad_y = int((alpha_bbox[3] - alpha_bbox[1]) * 0.08)
                box = (
                    max(0, alpha_bbox[0] - pad_x),
                    max(0, alpha_bbox[1] - pad_y),
                    min(image.width, alpha_bbox[2] + pad_x),
                    min(image.height, alpha_bbox[3] + pad_y),
                )
                image = image.crop(box)
            canvas = Image.new("RGBA", image.size, (255, 255, 255, 255))
            canvas.alpha_composite(image)
            rgb = canvas.convert("RGB")
            if max(rgb.size) > REFERENCE_MAX_SIDE:
                rgb.thumbnail((REFERENCE_MAX_SIDE, REFERENCE_MAX_SIDE), Image.Resampling.LANCZOS)
            out = BytesIO()
            rgb.save(out, format="PNG", optimize=True)
            return out.getvalue(), input_w, input_h
    except (OSError, UnidentifiedImageError, ValueError) as exc:
        raise ProductImageError(
            "product_image_source_invalid", "The reference image could not be prepared"
        ) from exc


class LocalProductImageProvider:
    """Registers the already-normalized local preview as the product photo.

    No network calls, no model inference: the segmentation pipeline's
    normalized preview is the product image. Preparation (trim/composite)
    is kept for callers that want a standalone PNG of the reference.
    """

    provider_name = "local"

    async def generate(
        self,
        reference_bytes: bytes,
        garment_type: str | None,
        *,
        user_id: UUID,
    ) -> ProductImageResult:
        prepared, in_w, in_h = _prepare_reference(reference_bytes)
        with Image.open(BytesIO(prepared)) as out:
            width, height = out.size
        return ProductImageResult(
            image_bytes=prepared,
            width=width,
            height=height,
            input_width=in_w,
            input_height=in_h,
        )


class DisabledProductImageProvider:
    provider_name = "disabled"

    async def generate(self, reference_bytes, garment_type, *, user_id):
        raise ProductImageError(
            "product_image_disabled", "AI product photography is not enabled"
        )


class MetaMuseImageProvider:
    """Meta Muse Image re-render of a garment cutout (OpenAI-compatible Images API).

    Sends the prepared cutout to ``POST {base}/images/edits`` as a data URL and
    returns the generated product photo. The key is read from settings only;
    it never reaches the client. One request bills one image at the model's
    per-image price.
    """

    provider_name = "meta_image"

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        model: str | None = None,
        timeout: int | None = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.meta_api_key
        self.base_url = (base_url or settings.meta_api_base_url).rstrip("/")
        self.model = model or settings.meta_image_model
        self.timeout = timeout or settings.meta_image_timeout

    @property
    def cache_model(self) -> str:
        """Model identity for the generation cache: a prompt change must
        invalidate old renders, not silently reuse them."""
        return f"{self.model}:{AI_PROMPT_VERSION}"

    async def generate(
        self,
        reference_bytes: bytes,
        garment_type: str | None,
        *,
        user_id: UUID,
        context_bytes: bytes | None = None,
    ) -> ProductImageResult:
        if not self.api_key:
            raise ProductImageError(
                "product_image_disabled", "The Meta image API key is not configured"
            )
        prepared, in_w, in_h = _prepare_reference(reference_bytes)
        images = [
            {"image_url": "data:image/png;base64," + base64.b64encode(prepared).decode("ascii")}
        ]
        prompt = PRODUCT_PHOTO_PROMPT
        if context_bytes:
            context, _, _ = _prepare_reference(context_bytes)
            images.append(
                {"image_url": "data:image/png;base64," + base64.b64encode(context).decode("ascii")}
            )
            prompt += PRODUCT_PHOTO_CONTEXT_PROMPT
        if garment_type:
            prompt += f" The garment is a {garment_type}."
        payload = {
            "model": self.model,
            "prompt": prompt,
            "images": images,
            "size": PRODUCT_IMAGE_SIZE,
            "output_format": "png",
            # Stable, non-identifying end-user reference (Meta's safety field).
            "safety_identifier": hashlib.sha256(str(user_id).encode()).hexdigest()[:32],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/images/edits",
                    json=payload,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Meta image provider rejected the request: HTTP %s", exc.response.status_code
            )
            # Meta bills only images it generated and returned, so a policy
            # rejection costs nothing - the caller settles it at zero.
            provider_code = None
            try:
                body = exc.response.json()
                if isinstance(body, dict):
                    error = body.get("error")
                    provider_code = body.get("code") or (
                        error.get("code") if isinstance(error, dict) else None
                    )
            except Exception:  # noqa: BLE001 - body is only a hint
                provider_code = None
            code = (
                "product_image_content_policy"
                if provider_code == "content_policy_violation"
                else "product_image_provider_error"
            )
            raise ProductImageError(
                code,
                f"The image provider rejected the request ({exc.response.status_code})",
            ) from exc
        except httpx.HTTPError as exc:
            raise ProductImageError(
                "product_image_unreachable", "The image provider could not be reached"
            ) from exc
        try:
            image_b64 = response.json()["data"][0]["b64_json"]
            image_bytes = base64.b64decode(image_b64)
            with Image.open(BytesIO(image_bytes)) as out:
                width, height = out.size
        except (KeyError, IndexError, TypeError, ValueError, UnidentifiedImageError) as exc:
            raise ProductImageError(
                "product_image_bad_response", "The image provider returned no usable image"
            ) from exc
        return ProductImageResult(
            image_bytes=image_bytes,
            width=width,
            height=height,
            input_width=in_w,
            input_height=in_h,
        )

    async def generate_outfit_preview(
        self,
        avatar_bytes: bytes,
        garment_images: list[tuple[bytes, str | None]],
        *,
        user_id: UUID,
        gender: str,
    ) -> ProductImageResult:
        """Dress the reference avatar in the referenced garments.

        The first reference image is the avatar figure; each following image
        is one wardrobe garment (preferably its cutout). The prompt pins the
        garments' colours, patterns and designs — a preview that restyles a
        garment is worse than no preview.
        """
        if not self.api_key:
            raise ProductImageError(
                "product_image_disabled", "The Meta image provider is not configured"
            )
        avatar_prepared, in_w, in_h = _prepare_reference(avatar_bytes)
        images = [
            {"image_url": "data:image/png;base64," + base64.b64encode(avatar_prepared).decode("ascii")}
        ]
        garment_types: list[str] = []
        for ref_bytes, garment_type in garment_images:
            prepared, _, _ = _prepare_reference(ref_bytes)
            images.append(
                {"image_url": "data:image/png;base64," + base64.b64encode(prepared).decode("ascii")}
            )
            garment_types.append(garment_type or "garment")
        prompt = (
            "Place the garments from the following reference images onto the person in the "
            "first reference image. Full-body front view on a plain light-grey studio "
            "background, natural proportions and relaxed standing pose. Preserve each "
            "garment's exact colours, patterns, fabric and design. Do not change, add or "
            "remove garments, and do not restyle them. The result must look like a "
            "realistic fashion photograph of the same person wearing exactly these clothes."
            f" The person is a {gender}. Garments to wear, in order: {', '.join(garment_types)}."
        )
        payload = {
            "model": self.model,
            "prompt": prompt,
            "images": images,
            "size": PRODUCT_IMAGE_SIZE,
            "output_format": "png",
            "safety_identifier": hashlib.sha256(str(user_id).encode()).hexdigest()[:32],
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(
                    f"{self.base_url}/images/edits",
                    json=payload,
                    headers={"Authorization": f"Bearer {self.api_key}"},
                )
                response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            logger.warning(
                "Meta outfit preview rejected the request: HTTP %s", exc.response.status_code
            )
            provider_code = None
            try:
                body = exc.response.json()
                if isinstance(body, dict):
                    error = body.get("error")
                    provider_code = body.get("code") or (
                        error.get("code") if isinstance(error, dict) else None
                    )
            except Exception:  # noqa: BLE001 - body is only a hint
                provider_code = None
            code = (
                "product_image_content_policy"
                if provider_code == "content_policy_violation"
                else "product_image_provider_error"
            )
            raise ProductImageError(
                code,
                f"The image provider rejected the request ({exc.response.status_code})",
            ) from exc
        except httpx.HTTPError as exc:
            raise ProductImageError(
                "product_image_unreachable", "The image provider could not be reached"
            ) from exc
        try:
            image_b64 = response.json()["data"][0]["b64_json"]
            image_bytes = base64.b64decode(image_b64)
            with Image.open(BytesIO(image_bytes)) as out:
                width, height = out.size
        except (KeyError, IndexError, TypeError, ValueError, UnidentifiedImageError) as exc:
            raise ProductImageError(
                "product_image_bad_response", "The image provider returned no usable image"
            ) from exc
        return ProductImageResult(
            image_bytes=image_bytes,
            width=width,
            height=height,
            input_width=in_w,
            input_height=in_h,
        )


def product_image_estimate_inr() -> float:
    """INR reserved before one hosted generation (invoice totals still differ)."""
    settings = get_settings()
    if settings.product_image_estimate_inr > 0:
        return settings.product_image_estimate_inr
    return round(settings.meta_image_usd_per_image * settings.ai_usd_to_inr, 2)


def get_product_image_provider():
    """The configured provider; unknown values resolve to disabled."""
    kind = (get_settings().product_image_provider or "local").strip().lower()
    if kind == "local":
        return LocalProductImageProvider()
    if kind in ("meta_image", "meta"):
        return MetaMuseImageProvider()
    return DisabledProductImageProvider()


async def _count_generations(db: AsyncSession, since: datetime, user_id: UUID | None) -> int:
    stmt = select(func.count(ProductImageGeneration.id)).where(
        ProductImageGeneration.created_at >= since,
        ProductImageGeneration.status != "failed",
    )
    if user_id is not None:
        stmt = stmt.where(ProductImageGeneration.user_id == user_id)
    return int(await db.scalar(stmt) or 0)


def _month_start(now: datetime) -> datetime:
    return now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def _day_start(now: datetime) -> datetime:
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


async def product_image_user_monthly_count(db: AsyncSession, user_id: UUID) -> int:
    return await _count_generations(db, _month_start(datetime.now(UTC)), user_id)


async def product_image_global_daily_count(db: AsyncSession) -> int:
    return await _count_generations(db, _day_start(datetime.now(UTC)), None)
