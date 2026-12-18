import asyncio
import logging
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.models.virtual_tryon import VirtualTryOnJob
from app.services.image_service import ImageService
from app.services.virtual_tryon import VtonError, get_vton_provider
from app.workers.db import get_db_session

logger = logging.getLogger(__name__)


async def generate_virtual_tryon_job(ctx: dict, job_id: str) -> dict:
    """Run one queued try-on job; failures are recorded, never propagated."""
    db = get_db_session(ctx)
    job = await db.get(VirtualTryOnJob, UUID(job_id))
    if job is None or job.status != "pending":
        return {"status": "skipped", "job_id": job_id}

    user_id = job.user_id
    person_path = job.person_image_path
    garment_paths = list(job.garment_image_paths or [])
    descriptions = list(job.garment_descriptions or [])
    category = descriptions[0] if descriptions and descriptions[0] in ("tops", "bottoms", "one-pieces") else "auto"
    job.status = "processing"
    job.processing_started_at = datetime.now(UTC)
    job.error_code = None
    await db.commit()
    logger.info(
        "tryon stage=start job_id=%s user_id=%s category=%s",
        job_id, user_id, category,
    )

    try:
        if not garment_paths:
            raise VtonError("vton_no_garment", "No garment image on this job")
        service = ImageService()
        person_bytes = await asyncio.to_thread(
            service.get_image_path(person_path).read_bytes
        )
        garment_bytes = await asyncio.to_thread(
            service.get_image_path(garment_paths[0]).read_bytes
        )
        result_bytes, usage = await get_vton_provider().generate(
            person_bytes, garment_bytes, category=category, user_id=user_id
        )
        stored_path = await asyncio.to_thread(
            service.store_garment_asset,
            user_id,
            result_bytes,
            filename=f"tryon_{uuid4().hex[:12]}.jpg",
        )
        job.result_image_path = stored_path
        job.provider_usage = usage
        job.status = "completed"
        await db.commit()
        logger.info("tryon stage=completed job_id=%s", job_id)
        return {"status": "success", "job_id": job_id}
    except VtonError as exc:
        job.status = "failed"
        job.error_code = exc.code
        await db.commit()
        logger.warning("tryon stage=failed job_id=%s code=%s", job_id, exc.code)
        return {"status": "failed", "job_id": job_id, "error_code": exc.code}
    except Exception as exc:  # noqa: BLE001 - persisted, never propagated
        job.status = "failed"
        job.error_code = "vton_failed"
        await db.commit()
        logger.exception("tryon stage=failed job_id=%s unexpected error", job_id)
        return {"status": "failed", "job_id": job_id, "error_code": "vton_failed"}
