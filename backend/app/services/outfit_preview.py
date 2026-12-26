"""AI outfit-on-avatar preview generation.

Explicit user action only: the selected avatar reference and the selected
wardrobe garments' cutout images go to the Meta Muse image provider, which
renders the person wearing them. Original wardrobe images are read-only
references and are never overwritten; every attempt (including failures) is
recorded in ``outfit_preview_generations`` with its cost estimate.
"""

import asyncio
import hashlib
import logging
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.item import ClothingItem, ItemStatus
from app.models.outfit_preview import OutfitPreviewGeneration
from app.models.user import User
from app.services.ai_usage import (
    AIBudgetExceeded,
    reserve_ai_budget,
    settle_ai_budget,
)
from app.services.image_service import ImageService
from app.services.product_image_generation import (
    OUTFIT_PREVIEW_PROMPT_VERSION,
    MetaMuseImageProvider,
    ProductImageError,
    get_product_image_provider,
    product_image_estimate_inr,
)

logger = logging.getLogger(__name__)

_AVATAR_DIR = Path(__file__).resolve().parents[1] / "assets" / "avatars"


class ItemsNotFoundError(LookupError):
    """One or more requested garments do not belong to the user (or are gone)."""


async def _load_reference_bytes(item: ClothingItem) -> bytes:
    ref_path = item.cutout_image_path or item.product_photo_path or item.image_path
    image_service = ImageService()
    reference_file = image_service.get_image_path(ref_path)
    try:
        return await asyncio.to_thread(reference_file.read_bytes)
    except OSError as exc:
        raise ProductImageError(
            "product_image_source_missing",
            f"The reference image for one garment is unavailable",
        ) from exc


async def _user_month_count(db: AsyncSession, user_id: UUID) -> int:
    settings = get_settings()
    start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return int(
        await db.scalar(
            select(func.count(OutfitPreviewGeneration.id)).where(
                OutfitPreviewGeneration.user_id == user_id,
                OutfitPreviewGeneration.created_at >= start,
                OutfitPreviewGeneration.status != "failed",
            )
        )
        or 0
    )


async def _global_day_count(db: AsyncSession) -> int:
    start = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    return int(
        await db.scalar(
            select(func.count(OutfitPreviewGeneration.id)).where(
                OutfitPreviewGeneration.created_at >= start,
                OutfitPreviewGeneration.status != "failed",
            )
        )
        or 0
    )


async def generate_outfit_preview(
    db: AsyncSession,
    *,
    user: User,
    item_ids: list[UUID],
    avatar_gender: str,
    outfit_id: UUID | None = None,
) -> OutfitPreviewGeneration:
    settings = get_settings()
    provider = get_product_image_provider()
    if not isinstance(provider, MetaMuseImageProvider):
        raise ProductImageError(
            "product_image_disabled",
            "Outfit preview needs the Meta image provider, which is not configured",
        )

    unique_ids = list(dict.fromkeys(item_ids))
    rows = (
        await db.execute(
            select(ClothingItem).where(
                ClothingItem.id.in_(unique_ids),
                ClothingItem.user_id == user.id,
                ClothingItem.status == ItemStatus.ready,
                ClothingItem.is_archived.is_(False),
            )
        )
    ).scalars().all()
    by_id = {row.id: row for row in rows}
    if len(by_id) != len(unique_ids):
        raise ItemsNotFoundError("One or more garments were not found in your wardrobe")
    items = [by_id[item_id] for item_id in unique_ids]

    avatar_path = _AVATAR_DIR / f"{avatar_gender}.png"
    try:
        avatar_bytes = await asyncio.to_thread(avatar_path.read_bytes)
    except OSError as exc:  # pragma: no cover - asset ships with the backend
        raise ProductImageError("product_image_disabled", "Avatar reference is unavailable") from exc

    garment_images: list[tuple[bytes, str | None]] = []
    for item in items:
        garment_images.append((await _load_reference_bytes(item), item.type))

    digest = hashlib.sha256()
    digest.update(avatar_bytes)
    digest.update(avatar_gender.encode())
    digest.update(OUTFIT_PREVIEW_PROMPT_VERSION.encode())
    digest.update(provider.cache_model.encode())
    for ref_bytes, _ in garment_images:
        digest.update(ref_bytes)
    source_hash = digest.hexdigest()

    cached = await db.scalar(
        select(OutfitPreviewGeneration)
        .where(
            OutfitPreviewGeneration.user_id == user.id,
            OutfitPreviewGeneration.source_hash == source_hash,
            OutfitPreviewGeneration.status == "completed",
        )
        .order_by(OutfitPreviewGeneration.created_at.desc())
        .limit(1)
    )
    if cached is not None:
        return cached

    if (
        settings.max_product_images_per_user_per_month > 0
        and await _user_month_count(db, user.id)
        >= settings.max_product_images_per_user_per_month
    ):
        raise ProductImageError(
            "product_image_monthly_limit", "Monthly outfit preview limit reached"
        )
    if (
        settings.max_product_images_global_per_day > 0
        and await _global_day_count(db) >= settings.max_product_images_global_per_day
    ):
        raise ProductImageError(
            "product_image_global_limit", "Daily outfit preview limit reached"
        )

    estimate = product_image_estimate_inr()
    generation = OutfitPreviewGeneration(
        user_id=user.id,
        outfit_id=outfit_id,
        avatar_gender=avatar_gender,
        item_ids=[str(item_id) for item_id in unique_ids],
        status="processing",
        source_hash=source_hash,
        generation_provider=provider.provider_name,
        generation_model=provider.model,
        prompt_version=OUTFIT_PREVIEW_PROMPT_VERSION,
        estimated_cost_inr=estimate,
    )
    db.add(generation)
    await db.commit()
    await db.refresh(generation)

    async def _fail(code: str, message: str, usage_id: int | None = None, actual: float | None = None) -> None:
        if usage_id is not None:
            await settle_ai_budget(
                usage_id,
                succeeded=False,
                error_code=code,
                actual_cost_inr=actual,
            )
        generation.status = "failed"
        generation.error_code = code
        generation.error_message = message
        await db.commit()

    try:
        usage_id = await reserve_ai_budget(
            user_id=user.id,
            provider=provider.provider_name,
            feature="outfit_preview",
            model=provider.model,
            amount_inr=estimate,
        )
    except AIBudgetExceeded as exc:
        await _fail("ai_budget_exceeded", str(exc))
        raise ProductImageError("ai_budget_exceeded", str(exc)) from exc
    except Exception as exc:
        logger.exception("Outfit preview budget reservation unavailable")
        await _fail("ai_budget_unavailable", "AI budget service is unavailable")
        raise ProductImageError(
            "ai_budget_unavailable", "AI budget service is unavailable"
        ) from exc

    try:
        rendered = await provider.generate_outfit_preview(
            avatar_bytes,
            garment_images,
            user_id=user.id,
            gender=avatar_gender,
        )
    except ProductImageError as exc:
        actual = 0.0 if exc.code == "product_image_content_policy" else None
        await _fail(exc.code, exc.message, usage_id=usage_id, actual=actual)
        raise
    except Exception as exc:  # noqa: BLE001 - recorded generically for the client
        logger.exception("Outfit preview generation failed unexpectedly")
        await _fail("product_image_failed", "Outfit preview generation failed", usage_id=usage_id)
        raise ProductImageError(
            "product_image_failed", "Outfit preview generation failed"
        ) from exc

    await settle_ai_budget(usage_id, succeeded=True, actual_cost_inr=estimate)
    stored = await ImageService().process_and_store(
        user_id=user.id,
        image_data=rendered.image_bytes,
        original_filename="outfit-preview.png",
        asset_type="garments",
    )
    generation.status = "completed"
    generation.generated_image_path = stored["image_path"]
    generation.actual_cost_inr = estimate
    generation.completed_at = datetime.now(UTC)
    await db.commit()
    await db.refresh(generation)
    logger.info(
        "Outfit preview generated user_id=%s garments=%d cost_inr=%s",
        user.id,
        len(items),
        estimate,
    )
    return generation
