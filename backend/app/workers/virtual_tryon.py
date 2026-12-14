import asyncio
import logging
from contextlib import AsyncExitStack
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import or_, select, update

from app.models.virtual_tryon import VirtualTryOnJob
from app.services.image_service import ImageService
from app.services.storage_cleanup import discard_or_record
from app.services.openai_virtual_tryon import OpenAIImageEditError, OpenAIVirtualTryOnService
from app.services.fashn_virtual_tryon import FashnTryOnError, FashnVirtualTryOnService
from app.config import get_settings
from app.utils.errors import CodedHTTPException
from app.workers.db import get_db_session

logger = logging.getLogger(__name__)


async def recover_stale_virtual_tryon_jobs(ctx: dict) -> int:
    """Fail interrupted jobs without replaying a provider call that may have charged."""
    settings = get_settings()
    # Leave a recovery grace beyond ARQ's hard timeout so a slow but live worker
    # is never marked interrupted while it is finishing its timeout handling.
    cutoff = datetime.now(UTC) - timedelta(seconds=settings.virtual_tryon_job_timeout + 120)
    db = get_db_session(ctx)
    try:
        result = await db.execute(
            update(VirtualTryOnJob)
            .where(
                VirtualTryOnJob.status == "processing",
                or_(
                    VirtualTryOnJob.processing_started_at < cutoff,
                    # Recover processing rows created before the lease column was
                    # deployed, using their existing update timestamp as fallback.
                    (VirtualTryOnJob.processing_started_at.is_(None))
                    & (VirtualTryOnJob.updated_at < cutoff),
                ),
            )
            .values(
                status="failed",
                error_code="VIRTUAL_TRYON_INTERRUPTED",
                processing_started_at=None,
            )
        )
        await db.commit()
        recovered = result.rowcount or 0
        if recovered:
            logger.warning("Marked %d stale virtual try-on jobs as interrupted", recovered)
        return recovered
    finally:
        await db.close()


async def process_virtual_tryon(ctx: dict, job_id: str) -> dict:
    db = get_db_session(ctx)
    image_service = ImageService()
    output_paths = None
    try:
        job = await db.get(VirtualTryOnJob, UUID(job_id))
        if job is None or job.status != "pending":
            return {"status": "skipped"}
        job.status = "processing"
        job.processing_started_at = datetime.now(UTC)
        await db.commit()

        async with AsyncExitStack() as image_stack:
            person_path = await image_stack.enter_async_context(
                image_service.local_copy_async(job.person_image_path)
            )
            garment_paths = [
                await image_stack.enter_async_context(image_service.local_copy_async(path))
                for path in job.garment_image_paths
            ]
            person_bytes, *garment_bytes = await asyncio.gather(
                asyncio.to_thread(person_path.read_bytes),
                *(asyncio.to_thread(path.read_bytes) for path in garment_paths),
            )
        if get_settings().virtual_tryon_provider == "fashn":
            if len(garment_bytes) != 1:
                raise FashnTryOnError("FASHN currently accepts one garment per try-on")
            image_bytes, usage = await FashnVirtualTryOnService().generate(
                person_bytes, garment_bytes[0], user_id=job.user_id
            )
        else:
            image_bytes, usage = await OpenAIVirtualTryOnService().generate(
                person_bytes,
                garment_bytes,
                job.garment_descriptions,
                user_id=job.user_id,
            )
        output_paths = await image_service.process_and_store(
            user_id=job.user_id,
            image_data=image_bytes,
            original_filename="virtual-try-on.jpg",
            asset_type="tryons",
        )
        current = await db.get(VirtualTryOnJob, UUID(job_id))
        if current is None:
            await discard_or_record(db, image_service, list(output_paths.values()))
            return {"status": "deleted"}
        current.result_image_path = output_paths["image_path"]
        current.provider_usage = usage
        current.status = "completed"
        current.processing_started_at = None
        current.error_code = None
        await db.commit()
        return {"status": "completed"}
    except (OpenAIImageEditError, FashnTryOnError) as exc:
        await db.rollback()
        if output_paths:
            await discard_or_record(db, image_service, list(output_paths.values()))
        current = await db.get(VirtualTryOnJob, UUID(job_id))
        if current is not None:
            current.status = "failed"
            current.error_code = exc.code
            current.processing_started_at = None
            await db.commit()
        logger.warning("Virtual try-on %s failed: %s", job_id, exc.code)
        return {"status": "failed", "error_code": exc.code}
    except CodedHTTPException as exc:
        await db.rollback()
        if output_paths:
            await discard_or_record(db, image_service, list(output_paths.values()))
        current = await db.get(VirtualTryOnJob, UUID(job_id))
        if current is not None:
            current.status = "failed"
            current.error_code = exc.error_code
            current.processing_started_at = None
            await db.commit()
        return {"status": "failed", "error_code": exc.error_code}
    except Exception as exc:
        await db.rollback()
        if output_paths:
            await discard_or_record(db, image_service, list(output_paths.values()))
        current = await db.get(VirtualTryOnJob, UUID(job_id))
        if current is not None:
            current.status = "failed"
            current.error_code = "VIRTUAL_TRYON_FAILED"
            current.processing_started_at = None
            await db.commit()
        logger.exception("Virtual try-on %s failed: %s", job_id, type(exc).__name__)
        return {"status": "failed", "error_code": "VIRTUAL_TRYON_FAILED"}
    except asyncio.CancelledError:
        await db.rollback()
        if output_paths:
            await discard_or_record(db, image_service, list(output_paths.values()))
        try:
            current = await db.get(VirtualTryOnJob, UUID(job_id))
            if current is not None and current.status == "processing":
                current.status = "failed"
                current.error_code = "VIRTUAL_TRYON_INTERRUPTED"
                current.processing_started_at = None
                await db.commit()
        except Exception:
            await db.rollback()
            logger.exception("Could not persist interruption status for try-on %s", job_id)
        raise
    finally:
        await db.close()
