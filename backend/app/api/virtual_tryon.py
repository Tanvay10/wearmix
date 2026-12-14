import asyncio
import json
import logging
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from arq import create_pool
from fastapi import APIRouter, Depends, File, Form, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.config import get_settings
from app.database import DbSession
from app.models.item import ClothingItem, ItemStatus
from app.models.virtual_tryon import VirtualTryOnJob
from app.models.user import User
from app.services.image_service import ImageService
from app.services.storage_cleanup import discard_or_record
from app.utils.auth import get_current_user
from app.utils.errors import CodedHTTPException
from app.utils.rate_limit import rate_limit_by_user
from app.utils.signed_urls import sign_optional
from app.workers.queues import TRYON_QUEUE
from app.workers.settings import get_redis_settings

logger = logging.getLogger(__name__)
settings = get_settings()
router = APIRouter(prefix="/virtual-tryon", tags=["Virtual Try-On"])
MAX_SELECTED_GARMENTS = 4
MAX_JOBS_PAGE = 50


class TryOnJobResponse(BaseModel):
    id: UUID
    status: str
    person_image_url: str | None
    result_image_url: str | None
    garment_item_ids: list[str]
    error_code: str | None
    provider_usage: dict[str, int] | None
    created_at: datetime


def _job_response(job: VirtualTryOnJob) -> TryOnJobResponse:
    return TryOnJobResponse(
        id=job.id,
        status=job.status,
        person_image_url=sign_optional(job.person_image_path),
        result_image_url=sign_optional(job.result_image_path),
        garment_item_ids=[str(value) for value in job.garment_item_ids],
        error_code=job.error_code,
        provider_usage=job.provider_usage,
        created_at=job.created_at,
    )


def _provider_disabled() -> CodedHTTPException:
    return CodedHTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "VIRTUAL_TRYON_UNAVAILABLE",
        "OpenAI image generation is not configured for virtual try-on",
    )


async def _assert_usage_available(db: DbSession, user_id: UUID) -> None:
    now = datetime.now(UTC)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = day_start.replace(day=1)
    day_count = await db.scalar(
        select(func.count(VirtualTryOnJob.id)).where(
            VirtualTryOnJob.user_id == user_id,
            VirtualTryOnJob.created_at >= day_start,
            VirtualTryOnJob.status.in_(["pending", "processing", "completed"]),
        )
    )
    month_count = await db.scalar(
        select(func.count(VirtualTryOnJob.id)).where(
            VirtualTryOnJob.user_id == user_id,
            VirtualTryOnJob.created_at >= month_start,
            VirtualTryOnJob.status.in_(["pending", "processing", "completed"]),
        )
    )
    if settings.virtual_tryon_daily_limit == 0 or (day_count or 0) >= settings.virtual_tryon_daily_limit:
        raise CodedHTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "VIRTUAL_TRYON_DAILY_LIMIT",
            "The daily try-on limit has been reached",
            {"limit": settings.virtual_tryon_daily_limit},
        )
    if settings.virtual_tryon_monthly_limit == 0 or (month_count or 0) >= settings.virtual_tryon_monthly_limit:
        raise CodedHTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "VIRTUAL_TRYON_MONTHLY_LIMIT",
            "The monthly try-on limit has been reached",
            {"limit": settings.virtual_tryon_monthly_limit},
        )
    if settings.virtual_tryon_provider == "fashn" and (
        settings.fashn_monthly_credit_limit == 0
        or (month_count or 0) >= settings.fashn_monthly_credit_limit
    ):
        raise CodedHTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "VIRTUAL_TRYON_CREDIT_LIMIT_REACHED",
            "Try-on credits are unavailable for this month",
            {"limit": settings.fashn_monthly_credit_limit},
        )


async def _enqueue(job_id: UUID) -> None:
    redis = await create_pool(get_redis_settings())
    try:
        await redis.enqueue_job(
            "process_virtual_tryon",
            str(job_id),
            _queue_name=TRYON_QUEUE,
            _job_id=f"virtual-tryon:{job_id}",
        )
    finally:
        await redis.aclose()


@router.get("", response_model=list[TryOnJobResponse])
async def list_tryons(
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[TryOnJobResponse]:
    jobs = await db.scalars(
        select(VirtualTryOnJob)
        .where(VirtualTryOnJob.user_id == current_user.id)
        .order_by(VirtualTryOnJob.created_at.desc())
        .limit(MAX_JOBS_PAGE)
    )
    return [_job_response(job) for job in jobs.all()]


@router.post("", response_model=TryOnJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_tryon(
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
    person_photo: Annotated[UploadFile, File()],
    consent: Annotated[bool, Form()],
    garment_item_ids: Annotated[str, Form()] = "[]",
    garment_photo: Annotated[UploadFile | None, File()] = None,
    request_key: Annotated[str, Form(min_length=16, max_length=64)] = "",
) -> TryOnJobResponse:
    if not settings.effective_virtual_tryon_enabled:
        raise _provider_disabled()
    if not consent:
        raise CodedHTTPException(
            status.HTTP_400_BAD_REQUEST,
            "VIRTUAL_TRYON_CONSENT_REQUIRED",
            "Consent is required before processing a personal photograph",
        )
    if request_key:
        existing = await db.scalar(
            select(VirtualTryOnJob).where(
                VirtualTryOnJob.user_id == current_user.id,
                VirtualTryOnJob.request_key == request_key,
            )
        )
        if existing:
            return _job_response(existing)
    try:
        parsed_ids = json.loads(garment_item_ids)
        item_ids = list(dict.fromkeys(UUID(value) for value in parsed_ids))
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise CodedHTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_ERROR",
            "Garment selection is invalid",
        ) from exc
    if len(item_ids) > MAX_SELECTED_GARMENTS or (not item_ids and garment_photo is None):
        raise CodedHTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_ERROR",
            "Choose at least one garment and no more than four",
        )
    if len(item_ids) + int(garment_photo is not None) > MAX_SELECTED_GARMENTS:
        raise CodedHTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_ERROR",
            "Choose no more than four garment references",
        )
    if settings.virtual_tryon_provider == "fashn" and len(item_ids) + int(garment_photo is not None) > 1:
        raise CodedHTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "FASHN_SINGLE_GARMENT_LIMIT",
            "FASHN try-on currently supports one garment per request",
        )
    if not person_photo.filename:
        raise CodedHTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "VALIDATION_ERROR", "Add a person photo")

    items: list[ClothingItem] = []
    if item_ids:
        rows = await db.scalars(
            select(ClothingItem).where(
                ClothingItem.id.in_(item_ids),
                ClothingItem.user_id == current_user.id,
                ClothingItem.is_archived.is_(False),
                ClothingItem.status == ItemStatus.ready,
            )
        )
        by_id = {item.id: item for item in rows.all()}
        if len(by_id) != len(item_ids):
            raise CodedHTTPException(
                status.HTTP_404_NOT_FOUND, "ITEM_NOT_FOUND", "One or more selected garments are unavailable"
            )
        items = [by_id[item_id] for item_id in item_ids]

    await _assert_usage_available(db, current_user.id)
    await rate_limit_by_user(
        current_user.id,
        "virtual-tryon",
        max_requests=max(1, settings.virtual_tryon_daily_limit),
        window_seconds=86400,
    )

    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    person_bytes = await person_photo.read(max_bytes + 1)
    garment_upload_bytes = await garment_photo.read(max_bytes + 1) if garment_photo else None
    if len(person_bytes) > max_bytes or (garment_upload_bytes is not None and len(garment_upload_bytes) > max_bytes):
        raise CodedHTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            "UPLOAD_TOO_LARGE",
            "A try-on photo exceeds the upload size limit",
        )

    # One AI use per new try-on job (idempotent replays returned above never reach here).
    from app.services.ai_quota import AIUsageLimitReached, try_consume_ai_use

    try:
        await try_consume_ai_use(db, current_user.id)
    except AIUsageLimitReached as e:
        raise CodedHTTPException(
            status.HTTP_403_FORBIDDEN,
            "AI_USAGE_LIMIT_REACHED",
            str(e),
            {"used": e.used, "allowance": e.allowance},
        ) from e

    image_service = ImageService()
    stored: list[dict[str, str]] = []
    try:
        person_paths = await image_service.process_and_store(
            current_user.id, person_bytes, person_photo.filename, asset_type="tryons"
        )
        stored.append(person_paths)
        garment_paths: list[str] = []
        garment_descriptions: list[str] = []
        for item in items:
            if not image_service.exists(item.image_path):
                raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "IMAGE_NOT_FOUND", "A garment photo is missing")
            copy = await image_service.process_and_store(
                current_user.id,
                await image_service.read_bytes_async(item.image_path),
                "garment-reference.jpg",
                asset_type="tryons",
            )
            stored.append(copy)
            garment_paths.append(copy["image_path"])
            garment_descriptions.append(
                " ".join(part for part in [item.primary_color, item.type, item.subtype, item.pattern] if part)
            )
        if garment_upload_bytes is not None and garment_photo and garment_photo.filename:
            copy = await image_service.process_and_store(
                current_user.id, garment_upload_bytes, garment_photo.filename, asset_type="tryons"
            )
            stored.append(copy)
            garment_paths.append(copy["image_path"])
            garment_descriptions.append("Use the clothing product shown in this reference image")

        job = VirtualTryOnJob(
            user_id=current_user.id,
            person_image_path=person_paths["image_path"],
            garment_image_paths=garment_paths,
            garment_item_ids=[str(item_id) for item_id in item_ids],
            garment_descriptions=garment_descriptions,
            request_key=request_key or None,
            status="pending",
            consented_at=datetime.now(UTC),
        )
        db.add(job)
        await db.flush()
        await db.commit()
        await db.refresh(job)
    except Exception:
        await db.rollback()
        await discard_or_record(
            db, image_service, [path for paths in stored for path in paths.values()]
        )
        raise

    try:
        await _enqueue(job.id)
    except Exception as exc:
        job.status = "failed"
        job.error_code = "VIRTUAL_TRYON_QUEUE_FAILED"
        await db.commit()
        logger.error("Could not enqueue virtual try-on job %s: %s", job.id, type(exc).__name__)
    return _job_response(job)


@router.post("/{job_id}/regenerate", response_model=TryOnJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def regenerate_tryon(
    job_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> TryOnJobResponse:
    """Create a separately billed generation from a prior, consented request."""
    if not settings.effective_virtual_tryon_enabled:
        raise _provider_disabled()
    source = await db.scalar(
        select(VirtualTryOnJob).where(
            VirtualTryOnJob.id == job_id,
            VirtualTryOnJob.user_id == current_user.id,
            VirtualTryOnJob.status.in_(["completed", "failed"]),
        )
    )
    if source is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "VIRTUAL_TRYON_NOT_FOUND", "Try-on is unavailable for retry")
    await _assert_usage_available(db, current_user.id)
    await rate_limit_by_user(
        current_user.id,
        "virtual-tryon",
        max_requests=max(1, settings.virtual_tryon_daily_limit),
        window_seconds=86400,
    )

    image_service = ImageService()
    copied: list[dict[str, str]] = []
    try:
        references = [source.person_image_path, *source.garment_image_paths]
        new_paths: list[str] = []
        for path in references:
            if not image_service.exists(path):
                raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "IMAGE_NOT_FOUND", "A try-on reference photo is missing")
            stored = await image_service.process_and_store(
                current_user.id,
                await image_service.read_bytes_async(path),
                "try-on-reference.jpg",
                asset_type="tryons",
            )
            copied.append(stored)
            new_paths.append(stored["image_path"])

        job = VirtualTryOnJob(
            user_id=current_user.id,
            person_image_path=new_paths[0],
            garment_image_paths=new_paths[1:],
            garment_item_ids=list(source.garment_item_ids or []),
            garment_descriptions=list(source.garment_descriptions or []),
            request_key=None,
            status="pending",
            consented_at=datetime.now(UTC),
        )
        db.add(job)
        await db.flush()
        await db.commit()
        await db.refresh(job)
    except Exception:
        await db.rollback()
        await discard_or_record(
            db, image_service, [path for paths in copied for path in paths.values()]
        )
        raise

    try:
        await _enqueue(job.id)
    except Exception as exc:
        job.status = "failed"
        job.error_code = "VIRTUAL_TRYON_QUEUE_FAILED"
        await db.commit()
        logger.error("Could not enqueue virtual try-on regeneration %s: %s", job.id, type(exc).__name__)
    return _job_response(job)


@router.get("/{job_id}", response_model=TryOnJobResponse)
async def get_tryon(
    job_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> TryOnJobResponse:
    job = await db.scalar(
        select(VirtualTryOnJob).where(
            VirtualTryOnJob.id == job_id, VirtualTryOnJob.user_id == current_user.id
        )
    )
    if job is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "VIRTUAL_TRYON_NOT_FOUND", "Try-on not found")
    return _job_response(job)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_tryon(
    job_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    job = await db.scalar(
        select(VirtualTryOnJob)
        .where(VirtualTryOnJob.id == job_id, VirtualTryOnJob.user_id == current_user.id)
        .with_for_update()
    )
    if job is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "VIRTUAL_TRYON_NOT_FOUND", "Try-on not found")
    if job.status == "processing":
        raise CodedHTTPException(
            status.HTTP_409_CONFLICT,
            "VIRTUAL_TRYON_IN_PROGRESS",
            "Wait for the image request to finish before deleting it",
        )
    image_service = ImageService()
    paths = [job.person_image_path, *job.garment_image_paths]
    if job.result_image_path:
        paths.append(job.result_image_path)
    await db.delete(job)
    await db.commit()
    for path in paths:
        image_service.delete_images({"image_path": path})

