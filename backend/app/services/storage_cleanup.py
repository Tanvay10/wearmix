import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select, text, update
from sqlalchemy.dialects.postgresql import insert

from app.config import get_settings
from app.models.item import ClothingItem, ItemImage
from app.models.storage_cleanup import StorageCleanupJob
from app.models.virtual_tryon import VirtualTryOnJob
from app.services.image_service import ImageService
from app.services.storage.cloudinary_provider import CLOUDINARY_REFERENCE_PREFIX

logger = logging.getLogger(__name__)


async def record_deferred_cleanup(db, references: list[str | None]) -> None:
    deferred = {
        reference
        for reference in references
        if reference and reference.startswith(CLOUDINARY_REFERENCE_PREFIX)
    }
    if not deferred:
        return
    try:
        await db.rollback()
        await db.execute(
            insert(StorageCleanupJob)
            .values([{"storage_reference": reference} for reference in deferred])
            .on_conflict_do_nothing(index_elements=[StorageCleanupJob.storage_reference])
        )
        await db.commit()
    except Exception:
        await db.rollback()
        logger.exception("Could not persist deferred image cleanup records")


async def discard_or_record(db, image_service: ImageService, references: list[str | None]) -> None:
    """Immediately remove uncommitted outputs; persist failed Cloudinary deletions for later."""
    deferred: set[str] = set()
    for reference in filter(None, references):
        if not reference.startswith(CLOUDINARY_REFERENCE_PREFIX):
            image_service.delete_images({"image_path": reference})
            continue
        try:
            provider = image_service._provider_for(reference)
            if not provider.exists(reference) or provider.delete(reference):
                continue
            if provider.exists(reference):
                deferred.add(reference)
        except Exception as exc:
            logger.warning("Immediate image cleanup failed (%s)", type(exc).__name__)
            deferred.add(reference)

    await record_deferred_cleanup(db, list(deferred))


async def _is_referenced(db, reference: str) -> bool:
    item = await db.scalar(
        select(ClothingItem.id)
        .where(
            or_(
                ClothingItem.image_path == reference,
                ClothingItem.medium_path == reference,
                ClothingItem.thumbnail_path == reference,
                ClothingItem.original_image_path == reference,
            )
        )
        .limit(1)
    )
    if item is not None:
        return True
    additional = await db.scalar(
        select(ItemImage.id)
        .where(
            or_(
                ItemImage.image_path == reference,
                ItemImage.medium_path == reference,
                ItemImage.thumbnail_path == reference,
            )
        )
        .limit(1)
    )
    if additional is not None:
        return True
    job = await db.scalar(
        select(VirtualTryOnJob.id)
        .where(
            or_(
                VirtualTryOnJob.person_image_path == reference,
                VirtualTryOnJob.result_image_path == reference,
                VirtualTryOnJob.garment_image_paths.contains([reference]),
            )
        )
        .limit(1)
    )
    return job is not None


async def cleanup_deferred_storage(ctx: dict) -> int:
    """Delete only old, globally unreferenced assets; keep failures for the next pass."""
    db = ctx["db_session_factory"]()
    cutoff = datetime.now(UTC) - timedelta(hours=get_settings().storage_cleanup_grace_hours)
    image_service = ImageService()
    deleted = 0
    try:
        jobs = await db.scalars(
            select(StorageCleanupJob)
            .where(StorageCleanupJob.created_at < cutoff)
            .order_by(StorageCleanupJob.created_at)
            .limit(100)
        )
        for job in jobs.all():
            reference = job.storage_reference
            try:
                # Serialize reference-check + remote deletion with all writers to
                # these tables. A grace period alone cannot prevent a concurrent
                # transaction from adding a reference between the check and delete.
                if db.bind.dialect.name == "postgresql":
                    await db.execute(text(
                        "LOCK TABLE clothing_items, item_images, virtual_tryon_jobs "
                        "IN SHARE ROW EXCLUSIVE MODE"
                    ))
                if await _is_referenced(db, reference):
                    await db.delete(job)
                    await db.commit()
                    continue
                provider = image_service._provider_for(reference)
                if not provider.exists(reference) or provider.delete(reference):
                    await db.delete(job)
                    deleted += 1
                else:
                    await db.execute(
                        update(StorageCleanupJob)
                        .where(StorageCleanupJob.id == job.id)
                        .values(attempts=StorageCleanupJob.attempts + 1, last_error="DELETE_FAILED")
                    )
                await db.commit()
            except Exception as exc:
                await db.rollback()
                await db.execute(
                    update(StorageCleanupJob)
                    .where(StorageCleanupJob.id == job.id)
                    .values(attempts=StorageCleanupJob.attempts + 1, last_error=type(exc).__name__[:80])
                )
                logger.warning("Deferred image cleanup retry failed (%s)", type(exc).__name__)
        await db.commit()
        return deleted
    except Exception:
        await db.rollback()
        logger.exception("Deferred image cleanup pass failed")
        return deleted
    finally:
        await db.close()
