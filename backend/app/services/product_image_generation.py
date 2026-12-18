"""Local product-image registration: no paid generation calls, ever.

The wardrobe product image IS the locally normalized preview produced by
garment segmentation (human parsing / polygon+provider alpha, trimmed and
framed on a white canvas). "Generating" a product photo locally therefore
means registering that existing preview as a completed generation — instant,
free, and identical pixels. The previous Gemini image-editing provider was
removed entirely; `PRODUCT_IMAGE_PROVIDER=local` is the only generating mode,
and any other value (including a legacy `gemini` in an old .env) resolves to
the disabled provider so no paid call can happen by accident.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID

from PIL import Image, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.product_photo import ProductImageGeneration

logger = logging.getLogger(__name__)

PROMPT_VERSION = "local-v1"
PHOTOGRAPHY_STYLE = "ghost_mannequin"
REFERENCE_MAX_SIDE = 1024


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


def get_product_image_provider() -> LocalProductImageProvider | DisabledProductImageProvider:
    """The configured provider. Only "local" generates; everything else
    (including any legacy "gemini" value) resolves to disabled so a stale
    .env can never silently spend on image generation."""
    if get_settings().product_image_provider == "local":
        return LocalProductImageProvider()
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
