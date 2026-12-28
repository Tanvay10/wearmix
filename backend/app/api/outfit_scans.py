"""Outfit scan records: one uploaded outfit photo and its split garments.

The scan itself reuses the existing upload → Gemini detection → split
pipeline (source ClothingItem + split children). This resource simply
tracks the source photo and links the resulting garments for history and
discovery flows; garment ids are backfilled from the split children
(source_image_path match) on read.
"""

import json
import logging
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, UploadFile, status
from pydantic import BaseModel, ConfigDict, computed_field
from sqlalchemy import select

from app.config import get_settings
from app.database import DbSession
from app.models.item import ClothingItem, ItemStatus
from app.models.outfit_scan import OutfitScan
from app.models.user import User
from app.services.image_service import ImageService
from app.services.scan_credits import ScanAllowanceExhausted, ensure_scan_available
from app.utils.auth import get_current_user
from app.utils.errors import CodedHTTPException, http_error
from app.schemas.item import ItemResponse
from app.utils.signed_urls import sign_optional
from arq import create_pool
from app.workers.garment_detection import detection_key
from app.workers.queues import TAGGING_QUEUE
from app.workers.settings import get_redis_settings

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/outfit-scans", tags=["outfit-scans"])


class OutfitScanResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    source_item_id: UUID | None = None
    source_image_path: str
    status: str
    garment_item_ids: list[str] = []
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def source_image_url(self) -> str | None:
        return sign_optional(self.source_image_path)


async def _create_scan_source(db: DbSession, user: User, file: UploadFile) -> tuple[ClothingItem, OutfitScan]:
    """Store an uploaded outfit photo as a source item + scan record."""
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
            user_id=user.id,
            image_data=data,
            original_filename=file.filename or "outfit.jpg",
        )
    except Exception as exc:
        raise http_error(status.HTTP_400_BAD_REQUEST, exc, "INVALID_IMAGE") from exc

    source_item = ClothingItem(
        user_id=user.id,
        type="outfit",
        image_path=paths["image_path"],
        medium_path=paths.get("medium_path"),
        thumbnail_path=paths.get("thumbnail_path"),
        status=ItemStatus.ready,
    )
    db.add(source_item)
    await db.flush()
    scan = OutfitScan(
        user_id=user.id,
        source_item_id=source_item.id,
        source_image_path=paths["image_path"],
        status="pending",
        garment_item_ids=[],
    )
    db.add(scan)
    await db.commit()
    await db.refresh(scan)
    return source_item, scan


@router.post("", response_model=OutfitScanResponse, status_code=status.HTTP_201_CREATED)
async def create_outfit_scan(
    file: UploadFile = File(...),
    db: DbSession = None,
    current_user: Annotated[User, Depends(get_current_user)] = None,
) -> OutfitScanResponse:
    _, scan = await _create_scan_source(db, current_user, file)
    return OutfitScanResponse.model_validate(scan)


@router.get("/history", response_model=list[OutfitScanResponse])
async def outfit_scan_history(
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[OutfitScanResponse]:
    rows = await db.scalars(
        select(OutfitScan)
        .where(OutfitScan.user_id == current_user.id)
        .order_by(OutfitScan.created_at.desc())
        .limit(20)
    )
    return [OutfitScanResponse.model_validate(row) for row in rows]


async def _own_scan(db: DbSession, scan_id: UUID, user_id: UUID) -> OutfitScan:
    scan = await db.scalar(
        select(OutfitScan).where(OutfitScan.id == scan_id, OutfitScan.user_id == user_id)
    )
    if scan is None:
        raise CodedHTTPException(
            status.HTTP_404_NOT_FOUND, "OUTFIT_SCAN_NOT_FOUND", "Outfit scan not found"
        )
    return scan


@router.get("/{scan_id}", response_model=OutfitScanResponse)
async def get_outfit_scan(
    scan_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> OutfitScanResponse:
    scan = await _own_scan(db, scan_id, current_user.id)
    # Backfill split children (they carry the source photo path) once.
    if not scan.garment_item_ids:
        children = await db.scalars(
            select(ClothingItem.id).where(
                ClothingItem.user_id == current_user.id,
                ClothingItem.source_image_path == scan.source_image_path,
                ClothingItem.id != scan.source_item_id,
            )
        )
        ids = [str(i) for i in children.all()]
        if ids:
            scan.garment_item_ids = ids
            scan.status = "completed"
            await db.commit()
            await db.refresh(scan)
    return OutfitScanResponse.model_validate(scan)


wardrobe_router = APIRouter(prefix="/wardrobe", tags=["wardrobe"])


class AnalyzeResponse(BaseModel):
    job_id: str
    item_id: str
    scan_id: str


class AnalyzeStatusResponse(BaseModel):
    job_id: str
    status: str
    garments: list[ItemResponse] = []
    error_code: str | None = None


@wardrobe_router.post("/analyze", status_code=status.HTTP_202_ACCEPTED)
async def analyze_outfit(
    file: UploadFile = File(...),
    db: DbSession = None,
    current_user: Annotated[User, Depends(get_current_user)] = None,
) -> AnalyzeResponse:
    """Upload an outfit photo and start garment detection (async).

    Thin adaptation over the existing pipeline: creates the source item +
    scan record exactly like POST /outfit-scans, then enqueues the standard
    detection job. Poll GET /wardrobe/analyze/{job_id} for progress.
    """
    settings = get_settings()
    if settings.garment_detector_provider not in ("rfdetr", "local") and not settings.effective_ai_vision_enabled:
        raise CodedHTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "AI_VISION_DISABLED",
            "AI vision is disabled",
        )
    try:
        await ensure_scan_available(db, current_user)
    except ScanAllowanceExhausted as exc:
        raise CodedHTTPException(
            status.HTTP_403_FORBIDDEN,
            exc.code,
            str(exc),
            {"next_free_at": exc.next_free_at.isoformat() if exc.next_free_at else None},
        ) from exc
    source_item, scan = await _create_scan_source(db, current_user, file)

    from app.workers.settings import get_redis_settings as _redis_settings

    redis = await create_pool(_redis_settings())
    try:
        key = detection_key(str(source_item.id))
        existing = await redis.get(key)
        already_pending = False
        if existing:
            try:
                already_pending = json.loads(existing).get("status") == "pending"
            except (TypeError, ValueError):
                already_pending = False
        if not already_pending:
            await redis.set(key, json.dumps({"status": "pending"}), ex=600)
            await redis.enqueue_job(
                "detect_garments_job",
                str(source_item.id),
                str(current_user.id),
                _queue_name=TAGGING_QUEUE,
            )
    finally:
        await redis.aclose()
    return AnalyzeResponse(job_id=str(source_item.id), item_id=str(source_item.id), scan_id=str(scan.id))


@wardrobe_router.get("/analyze/{job_id}", response_model=AnalyzeStatusResponse)
async def get_analyze_status(
    job_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> AnalyzeStatusResponse:
    from app.services.item_service import ItemService

    item = await ItemService(db).get_by_id(job_id, current_user.id)
    if item is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "ITEM_NOT_FOUND", "Item not found")

    status_str: str | None = None
    error_code: str | None = None
    redis = await create_pool(get_redis_settings())
    try:
        raw = await redis.get(detection_key(str(job_id)))
    finally:
        await redis.aclose()
    if raw:
        try:
            payload = json.loads(raw)
            if payload.get("status") == "pending":
                status_str = "processing"
            elif payload.get("status") == "done":
                status_str = "completed"
            elif payload.get("status") == "error":
                status_str = "failed"
                error_code = payload.get("error_code")
        except (TypeError, ValueError):
            status_str = None

    children = await db.scalars(
        select(ClothingItem).where(
            ClothingItem.user_id == current_user.id,
            ClothingItem.source_image_path == item.image_path,
            ClothingItem.id != item.id,
        )
    )
    garments = [ItemResponse.model_validate(c) for c in children.all()]
    if status_str is None:
        status_str = "completed" if garments else (
            "failed" if item.status == ItemStatus.error else "processing"
        )
    return AnalyzeStatusResponse(
        job_id=str(item.id), status=status_str, garments=garments, error_code=error_code
    )
