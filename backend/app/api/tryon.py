"""Before You Buy virtual try-on routes (explicit opt-in provider only).

Jobs run on the existing image queue via the restored FASHN adapter; with
the provider disabled (default) creation is refused with 503 before any
work is queued — there is no silent paid fallback. Results are private:
every read is scoped to the owning user and URLs are signed.
"""

import asyncio
import logging
from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from arq import create_pool
from fastapi import APIRouter, Depends, File, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.database import DbSession
from app.models.item import ClothingItem, ItemStatus
from app.models.user import User
from app.models.virtual_tryon import VirtualTryOnJob
from app.schemas.item import ItemResponse
from app.services.image_service import ImageService
from app.services.item_service import ItemService
from app.services.virtual_tryon import (
    TRYON_CATEGORIES,
    DisabledVirtualTryOnProvider,
    category_for_garment_type,
    get_vton_provider,
)
from app.utils.auth import get_current_user
from app.utils.errors import CodedHTTPException, http_error
from app.utils.signed_urls import sign_optional
from app.workers.queues import IMAGE_QUEUE
from app.workers.settings import get_redis_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/try-on", tags=["try-on"])


class UploadedPhotoResponse(BaseModel):
    path: str
    url: str | None = None


class CreateTryOnRequest(BaseModel):
    person_image_path: str
    garment_item_id: UUID | None = None
    garment_image_path: str | None = None
    category: str | None = None
    request_key: str | None = Field(default=None, max_length=64)
    consented: bool = False


class TryOnJobResponse(BaseModel):
    id: UUID
    status: str
    category: str | None = None
    person_image_url: str | None = None
    garment_image_url: str | None = None
    result_image_url: str | None = None
    error_code: str | None = None
    provider: str | None = None
    created_at: datetime
    updated_at: datetime
    reused: bool = False


def _to_response(job: VirtualTryOnJob) -> TryOnJobResponse:
    usage = job.provider_usage if isinstance(job.provider_usage, dict) else {}
    descriptions = job.garment_descriptions or []
    return TryOnJobResponse(
        id=job.id,
        status=job.status,
        category=descriptions[0] if descriptions else None,
        person_image_url=sign_optional(job.person_image_path),
        garment_image_url=sign_optional((job.garment_image_paths or [None])[0]),
        result_image_url=sign_optional(job.result_image_path),
        error_code=job.error_code,
        provider=usage.get("provider") if usage else None,
        created_at=job.created_at,
        updated_at=job.updated_at,
    )


async def _store_upload(user_id: UUID, file: UploadFile) -> UploadedPhotoResponse:
    settings = get_settings()
    data = await file.read(settings.max_upload_size_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_size_mb * 1024 * 1024:
        raise CodedHTTPException(
            status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            "IMAGE_TOO_LARGE",
            "Image exceeds the upload size limit",
        )
    try:
        paths = await ImageService().process_and_store(
            user_id=user_id,
            image_data=data,
            original_filename=file.filename or "photo.jpg",
        )
    except Exception as exc:
        raise http_error(status.HTTP_400_BAD_REQUEST, exc, "INVALID_IMAGE") from exc
    return UploadedPhotoResponse(
        path=paths["image_path"], url=sign_optional(paths["image_path"])
    )


@router.post("/person-photo", response_model=UploadedPhotoResponse)
async def upload_person_photo(
    file: UploadFile = File(...),
    current_user: Annotated[User, Depends(get_current_user)] = None,
) -> UploadedPhotoResponse:
    return await _store_upload(current_user.id, file)


@router.post("/garment-photo", response_model=UploadedPhotoResponse)
async def upload_garment_photo(
    file: UploadFile = File(...),
    current_user: Annotated[User, Depends(get_current_user)] = None,
) -> UploadedPhotoResponse:
    return await _store_upload(current_user.id, file)


async def _vton_available() -> bool:
    provider = get_vton_provider()
    if isinstance(provider, DisabledVirtualTryOnProvider):
        return False
    return await asyncio.to_thread(provider.is_available)


@router.post("", response_model=TryOnJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def create_try_on(
    request: CreateTryOnRequest,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> TryOnJobResponse:
    """Queue one explicit try-on job. Refused (503) unless the Leffa
    inference service is enabled and healthy — never silently substituted."""
    settings = get_settings()
    if not await _vton_available():
        raise CodedHTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "VTON_DISABLED",
            "Virtual try-on is not enabled",
        )
    if request.consented is not True:
        raise CodedHTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VTON_CONSENT_REQUIRED",
            "Consent to process this photograph is required",
        )

    prefix = f"{current_user.id}/"
    if not request.person_image_path.startswith(prefix):
        raise CodedHTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "INVALID_IMAGE_PATH",
            "Person image must be one you uploaded",
        )

    garment_path: str | None = None
    garment_item_ids: list[str] = []
    category: str | None = None
    source_item: ClothingItem | None = None
    if request.garment_item_id is not None:
        source_item = await ItemService(db).get_by_id(request.garment_item_id, current_user.id)
        if source_item is None:
            raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "ITEM_NOT_FOUND", "Item not found")
        category = category_for_garment_type(source_item.type)
        if category is None:
            raise CodedHTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "UNSUPPORTED_VTON_CATEGORY",
                "Virtual try-on does not support this garment category yet",
            )
        garment_path = source_item.image_path
        garment_item_ids = [str(source_item.id)]
    elif request.garment_image_path:
        if not request.garment_image_path.startswith(prefix):
            raise CodedHTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "INVALID_IMAGE_PATH",
                "Garment image must be one you uploaded",
            )
        if request.category not in TRYON_CATEGORIES:
            raise CodedHTTPException(
                status.HTTP_422_UNPROCESSABLE_ENTITY,
                "UNSUPPORTED_VTON_CATEGORY",
                "Choose tops, bottoms or one-pieces",
            )
        category = request.category
        garment_path = request.garment_image_path
    else:
        raise CodedHTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "GARMENT_REQUIRED",
            "Select a wardrobe garment or upload a garment photo",
        )

    if request.request_key:
        existing = await db.scalar(
            select(VirtualTryOnJob).where(
                VirtualTryOnJob.user_id == current_user.id,
                VirtualTryOnJob.request_key == request.request_key,
            )
        )
        if existing is not None:
            response = _to_response(existing)
            response.reused = True
            return response

    now = datetime.now(UTC)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if settings.virtual_tryon_monthly_limit > 0:
        monthly = await db.scalar(
            select(func.count(VirtualTryOnJob.id)).where(
                VirtualTryOnJob.user_id == current_user.id,
                VirtualTryOnJob.created_at >= month_start,
                VirtualTryOnJob.status != "failed",
            )
        )
        if int(monthly or 0) >= settings.virtual_tryon_monthly_limit:
            raise CodedHTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "VTON_MONTHLY_LIMIT",
                "Monthly try-on limit reached",
            )
    if settings.virtual_tryon_daily_limit > 0:
        daily = await db.scalar(
            select(func.count(VirtualTryOnJob.id)).where(
                VirtualTryOnJob.user_id == current_user.id,
                VirtualTryOnJob.created_at >= day_start,
                VirtualTryOnJob.status != "failed",
            )
        )
        if int(daily or 0) >= settings.virtual_tryon_daily_limit:
            raise CodedHTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS,
                "VTON_DAILY_LIMIT",
                "Daily try-on limit reached",
            )

    job = VirtualTryOnJob(
        user_id=current_user.id,
        person_image_path=request.person_image_path,
        garment_image_paths=[garment_path],
        garment_item_ids=garment_item_ids,
        garment_descriptions=[category],
        request_key=request.request_key,
        status="pending",
        consented_at=now,
    )
    db.add(job)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        if request.request_key:
            existing = await db.scalar(
                select(VirtualTryOnJob).where(
                    VirtualTryOnJob.user_id == current_user.id,
                    VirtualTryOnJob.request_key == request.request_key,
                )
            )
            if existing is not None:
                response = _to_response(existing)
                response.reused = True
                return response
        raise
    await db.refresh(job)

    redis = None
    try:
        redis = await create_pool(get_redis_settings())
        enqueued = await redis.enqueue_job(
            "generate_virtual_tryon_job",
            str(job.id),
            _job_id=str(job.id),
            _queue_name=IMAGE_QUEUE,
            _job_timeout=settings.virtual_tryon_job_timeout,
        )
        if enqueued is None:
            raise RuntimeError("enqueue_job returned None")
    except Exception:
        job.status = "failed"
        job.error_code = "QUEUE_UNAVAILABLE"
        await db.commit()
        raise CodedHTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "JOB_QUEUE_UNAVAILABLE",
            "Failed to connect to job queue",
        ) from None
    finally:
        if redis:
            await redis.aclose()

    return _to_response(job)


@router.get("/history", response_model=list[TryOnJobResponse])
async def try_on_history(
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[TryOnJobResponse]:
    rows = await db.scalars(
        select(VirtualTryOnJob)
        .where(VirtualTryOnJob.user_id == current_user.id)
        .order_by(VirtualTryOnJob.created_at.desc())
        .limit(20)
    )
    return [_to_response(row) for row in rows]


async def _own_job(db: DbSession, job_id: UUID, user_id: UUID) -> VirtualTryOnJob:
    job = await db.scalar(
        select(VirtualTryOnJob).where(
            VirtualTryOnJob.id == job_id,
            VirtualTryOnJob.user_id == user_id,
        )
    )
    if job is None:
        raise CodedHTTPException(
            status.HTTP_404_NOT_FOUND, "TRYON_JOB_NOT_FOUND", "Try-on job not found"
        )
    return job


@router.get("/jobs/{job_id}", response_model=TryOnJobResponse)
async def get_try_on_job_by_resource(
    job_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> TryOnJobResponse:
    return await get_try_on_job(job_id, db, current_user)


@router.get("/{job_id}", response_model=TryOnJobResponse)
async def get_try_on_job(
    job_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> TryOnJobResponse:
    return _to_response(await _own_job(db, job_id, current_user.id))


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_try_on_job(
    job_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> None:
    job = await _own_job(db, job_id, current_user.id)
    result_path = job.result_image_path
    await db.delete(job)
    await db.commit()
    if result_path:
        ImageService().delete_images({"result": result_path})


@router.post("/{job_id}/save", response_model=ItemResponse)
async def save_try_on_result(
    job_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> ItemResponse:
    job = await _own_job(db, job_id, current_user.id)
    if job.status != "completed" or not job.result_image_path:
        raise CodedHTTPException(
            status.HTTP_409_CONFLICT,
            "VTON_NOT_READY",
            "This try-on result is not ready to save",
        )
    descriptions = job.garment_descriptions or []
    category = descriptions[0] if descriptions else None
    item_type = {"tops": "shirt", "bottoms": "pants", "one-pieces": "dress"}.get(category or "", "shirt")
    if job.garment_item_ids:
        source = await ItemService(db).get_by_id(UUID(job.garment_item_ids[0]), current_user.id)
        if source is not None:
            item_type = source.type
    service = ImageService()
    result_bytes = await asyncio.to_thread(service.get_image_path(job.result_image_path).read_bytes)
    paths = await service.process_and_store(
        user_id=current_user.id,
        image_data=result_bytes,
        original_filename="tryon-result.jpg",
    )
    item = ClothingItem(
        user_id=current_user.id,
        type=item_type,
        image_path=paths["image_path"],
        medium_path=paths.get("medium_path"),
        thumbnail_path=paths.get("thumbnail_path"),
        status=ItemStatus.ready,
        extraction={"method": "virtual_tryon", "source_job_id": str(job.id)},
    )
    db.add(item)
    await db.commit()
    # Re-fetch: bare refresh after commit leaves additional_images expired,
    # which breaks ItemResponse serialization in async context.
    refreshed = await ItemService(db).get_by_id(item.id, current_user.id)
    return ItemResponse.model_validate(refreshed or item)
