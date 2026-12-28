import asyncio
import logging
from typing import Annotated
from uuid import UUID, uuid4

import httpx
from arq import create_pool
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from app.config import get_settings
from app.database import DbSession
from app.models.item import ClothingItem, ItemStatus, ProcessingKind
from app.models.preference import UserPreference
from app.models.user import User
from app.schemas.item import ItemCreate
from app.services.ai_service import AIDisabledError, AIService, require_internal_ai
from app.schemas.item import ItemTags
from app.services.image_service import ImageService
from app.services.scan_credits import (
    ScanAllowanceExhausted,
    consume_scan_credit,
    ensure_scan_available,
    process_referral_scan_reward,
)
from app.services.storage_cleanup import discard_or_record
from app.services.item_service import ItemService
from app.utils.auth import get_current_user
from app.utils.errors import Coded, CodedHTTPException, http_error
from app.utils.rate_limit import rate_limit_by_user
from app.workers.queues import IMAGE_QUEUE, TAGGING_QUEUE
from app.workers.garment_detection import detection_key
from app.workers.settings import get_redis_settings

logger = logging.getLogger(__name__)
settings = get_settings()

router = APIRouter(prefix="/items", tags=["Items"])

MAX_SPLIT_BOXES = 8
MIN_BOX_SIDE = 0.02
SPLIT_ARCHIVE_REASON = "split"


class GarmentBox(BaseModel):
    """A box as fractions (0-1) of the photo's width and height.

    ``polygon`` is the model's approximate garment outline (fractions, in order);
    ``confidence`` is None for boxes a user drew by hand in the split dialog.
    """

    type: str = Field(default="unknown", max_length=50)
    subtype: str | None = Field(default=None, max_length=50)
    colors: list[str] = Field(default_factory=list, max_length=8)
    pattern: str | None = Field(default=None, max_length=50)
    material: str | None = Field(default=None, max_length=50)
    style: list[str] = Field(default_factory=list, max_length=3)
    left: float = Field(ge=0, lt=1)
    top: float = Field(ge=0, lt=1)
    width: float = Field(ge=MIN_BOX_SIDE, le=1)
    height: float = Field(ge=MIN_BOX_SIDE, le=1)
    confidence: float | None = Field(default=None, ge=0, le=1)
    polygon: list[list[float]] = Field(default_factory=list, max_length=24)

    @model_validator(mode="after")
    def _inside_the_photo(self) -> "GarmentBox":
        # A hair over 1 is rounding from a drag handle at the photo's edge, not a real overflow.
        if self.left + self.width > 1.001 or self.top + self.height > 1.001:
            raise ValueError("The box extends outside the photo")
        for point in self.polygon:
            if len(point) != 2 or not all(0 <= v <= 1 for v in point):
                raise ValueError("Polygon points must be [x, y] fractions inside the photo")
        return self


class DetectedGarmentResponse(GarmentBox):
    pass


class DetectGarmentsResponse(BaseModel):
    garments: list[DetectedGarmentResponse]


class SplitRequest(BaseModel):
    boxes: list[GarmentBox] = Field(min_length=1, max_length=MAX_SPLIT_BOXES)


class SplitResponse(BaseModel):
    source_id: UUID
    item_ids: list[UUID]


async def _owned_item(item_service: ItemService, item_id: UUID, user: User) -> ClothingItem:
    item = await item_service.get_by_id(item_id, user.id)
    if item is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "ITEM_NOT_FOUND", "Item not found")
    return item


def _image_not_found() -> CodedHTTPException:
    return CodedHTTPException(status.HTTP_404_NOT_FOUND, "IMAGE_NOT_FOUND", "Image not found")


def _allowance_http_error(exc: ScanAllowanceExhausted) -> CodedHTTPException:
    return CodedHTTPException(
        status.HTTP_403_FORBIDDEN,
        exc.code,
        str(exc),
        {"next_free_at": exc.next_free_at.isoformat() if exc.next_free_at else None},
    )


async def _ensure_scan_allowance(db, user: User) -> None:
    try:
        await ensure_scan_available(db, user)
    except ScanAllowanceExhausted as exc:
        raise _allowance_http_error(exc) from exc


@router.post("/{item_id}/detect-garments", response_model=DetectGarmentsResponse)
async def detect_garments(
    item_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> DetectGarmentsResponse:
    """Find the garments in an item's photo and where they are. Writes nothing."""
    item = await _owned_item(ItemService(db), item_id, current_user)
    if settings.garment_detector_provider not in ("rfdetr", "local"):
        try:
            require_internal_ai("vision")
        except AIDisabledError as e:
            raise CodedHTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "AI_VISION_DISABLED", "AI vision is disabled"
            ) from e
    await _ensure_scan_allowance(db, current_user)
    await rate_limit_by_user(current_user.id, "detect-garments", max_requests=10, window_seconds=60)

    image_service = ImageService()
    if not image_service.exists(item.image_path):
        raise _image_not_found()

    ai_endpoints = (
        await db.execute(
            select(UserPreference.ai_endpoints).where(UserPreference.user_id == current_user.id)
        )
    ).scalar_one_or_none()
    try:
        async with image_service.local_copy_async(item.image_path) as image_path:
            garments = await AIService(
                endpoints=ai_endpoints, user_id=current_user.id
            ).detect_garments(image_path)
    except httpx.HTTPStatusError as e:
        logger.error(
            "Garment detection provider rejected request for item %s: HTTP %s",
            item_id,
            e.response.status_code,
        )
        raise CodedHTTPException(
            status.HTTP_502_BAD_GATEWAY,
            "AI_HTTP_ERROR",
            "The AI provider rejected the garment detection request",
            {"status": e.response.status_code},
        ) from e
    except Exception as e:
        if isinstance(e, Coded):
            logger.error("Garment detection failed for item %s: %s", item_id, e.code)
            raise CodedHTTPException(
                status.HTTP_502_BAD_GATEWAY,
                e.code,
                "The AI provider could not complete garment detection",
                e.params or None,
            ) from e
        logger.error(
            "Garment detection failed for item %s: %s: %s", item_id, type(e).__name__, e, exc_info=True
        )
        raise CodedHTTPException(
            status.HTTP_502_BAD_GATEWAY, "AI_UNREACHABLE", "The AI service could not be reached"
        ) from e

    return DetectGarmentsResponse(
        garments=[
            DetectedGarmentResponse(
                type=g.type,
                subtype=g.subtype,
                colors=g.colors,
                pattern=g.pattern,
                material=g.material,
                style=list(g.style),
                left=g.left,
                top=g.top,
                width=g.width,
                height=g.height,
                confidence=g.confidence,
                polygon=[[x, y] for x, y in g.polygon],
            )
            for g in garments
        ]
    )


@router.post("/{item_id}/detect-garments/async", status_code=status.HTTP_202_ACCEPTED)
async def start_detect_garments(
    item_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    """Start garment detection in the background; poll the result endpoint.

    The synchronous detect call waits on the vision provider longer than the
    Vercel/nginx proxies allow, which surfaced as a gateway timeout in the
    scan/split dialogs.
    """
    import json as _json

    item = await _owned_item(ItemService(db), item_id, current_user)
    if settings.garment_detector_provider not in ("rfdetr", "local"):
        try:
            require_internal_ai("vision")
        except AIDisabledError as e:
            raise CodedHTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "AI_VISION_DISABLED", "AI vision is disabled"
            ) from e
    await _ensure_scan_allowance(db, current_user)
    await rate_limit_by_user(current_user.id, "detect-garments", max_requests=10, window_seconds=60)
    if not ImageService().exists(item.image_path):
        raise _image_not_found()

    redis = await create_pool(get_redis_settings())
    try:
        key = detection_key(str(item_id))
        existing = await redis.get(key)
        if existing:
            try:
                if _json.loads(existing).get("status") == "pending":
                    return {"status": "pending"}
            except (TypeError, ValueError):
                pass
        await redis.set(key, _json.dumps({"status": "pending"}), ex=600)
        await redis.enqueue_job(
            "detect_garments_job",
            str(item.id),
            str(current_user.id),
            _queue_name=TAGGING_QUEUE,
        )
    finally:
        await redis.aclose()
    return {"status": "pending"}


@router.get("/{item_id}/detect-garments/result")
async def get_detect_garments_result(
    item_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    import json as _json

    await _owned_item(ItemService(db), item_id, current_user)
    redis = await create_pool(get_redis_settings())
    try:
        raw = await redis.get(detection_key(str(item_id)))
    finally:
        await redis.aclose()
    if raw is None:
        raise CodedHTTPException(
            status.HTTP_404_NOT_FOUND, "DETECTION_NOT_FOUND", "No detection result for this item"
        )
    try:
        payload = _json.loads(raw)
    except (TypeError, ValueError):
        raise CodedHTTPException(
            status.HTTP_404_NOT_FOUND, "DETECTION_NOT_FOUND", "No detection result for this item"
        ) from None
    if payload.get("status") == "error":
        raise CodedHTTPException(
            status.HTTP_502_BAD_GATEWAY,
            payload.get("error_code") or "AI_UNREACHABLE",
            payload.get("detail") or "The AI provider could not complete garment detection",
            payload.get("params") or None,
        )
    return payload


@router.post("/{item_id}/split", response_model=SplitResponse, status_code=status.HTTP_201_CREATED)
async def split_item(
    item_id: UUID,
    body: SplitRequest,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> SplitResponse:
    """Make one new item from each box on an item's photo, then archive the original.

    All or nothing: if image generation or processing fails, stored results are removed and
    nothing changes. The original is archived and hidden, never deleted.
    """
    # Held until the split commits, so a second split of the same photo waits here and then
    # sees it archived, and a rotate or background-removal job cannot rewrite it mid-crop.
    locked = (
        await db.execute(
            select(
                ClothingItem.is_archived,
                ClothingItem.status,
                ClothingItem.processing_kind,
                ClothingItem.image_path,
            )
            .where(ClothingItem.id == item_id, ClothingItem.user_id == current_user.id)
            .with_for_update()
        )
    ).one_or_none()
    if locked is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "ITEM_NOT_FOUND", "Item not found")
    if locked.is_archived:
        raise CodedHTTPException(status.HTTP_409_CONFLICT, "SOURCE_ARCHIVED", "Item is archived")
    if locked.status == ItemStatus.processing and locked.processing_kind is not None:
        raise CodedHTTPException(
            status.HTTP_409_CONFLICT, "SOURCE_BUSY", "The photo is still being edited"
        )

    image_service = ImageService()
    if not image_service.exists(locked.image_path):
        raise _image_not_found()

    item_service = ItemService(db)
    source = await _owned_item(item_service, item_id, current_user)
    stored: list[dict[str, str]] = []
    stored_assets: list[str] = []
    created: list[ClothingItem] = []
    try:
        # Fast path only: crop each box, create its item immediately, commit and
        # return. The producer chain can take minutes of CPU segmentation per
        # photo (hosted removal at full resolution, many boxes) — doing it in-request
        # times out every proxy in front (Vercel function limit, nginx 504).
        # Cutout extraction runs afterwards on the image queue
        # (extract_garment_cutout_job) and swaps in the composed preview.
        for box in body.boxes:
            try:
                crop = await asyncio.to_thread(
                    image_service.crop_to_jpeg,
                    locked.image_path,
                    box.left,
                    box.top,
                    box.width,
                    box.height,
                )
                paths = await image_service.process_and_store(
                    user_id=current_user.id,
                    image_data=crop,
                    original_filename="split.jpg",
                    asset_type="garments",
                )
                stem = f"split_{uuid4().hex[:12]}"
                crop_path = await asyncio.to_thread(
                    image_service.store_garment_asset,
                    current_user.id,
                    crop,
                    filename=f"{stem}_crop.jpg",
                )
            except ValueError as e:
                raise http_error(status.HTTP_400_BAD_REQUEST, e, "IMAGE_PROCESSING_FAILED") from e
            stored.append(paths)
            stored_assets.append(crop_path)
            item = await item_service.create(
                user_id=current_user.id,
                item_data=ItemCreate(
                    type=box.type,
                    subtype=box.subtype,
                    colors=box.colors or None,
                    primary_color=box.colors[0] if box.colors else None,
                    tags=ItemTags(
                        colors=box.colors,
                        primary_color=box.colors[0] if box.colors else None,
                        pattern=box.pattern,
                        material=box.material,
                        style=box.style,
                    ),
                ),
                image_paths=paths,
            )
            item.pattern = box.pattern
            item.material = box.material
            item.style = box.style
            item.source_image_path = locked.image_path
            item.crop_image_path = crop_path
            item.extraction = {
                "status": "pending",
                "polygon": box.polygon,
                "box": [box.left, box.top, box.width, box.height],
                "confidence": box.confidence,
            }
            item.image_review_required = True
            item.processing_kind = ProcessingKind.garment_extraction
            created.append(item)
        try:
            await consume_scan_credit(db, current_user.id, reference_id=source.id)
        except ScanAllowanceExhausted as exc:
            raise _allowance_http_error(exc) from exc
        await process_referral_scan_reward(db, current_user)
        await item_service.archive(source, SPLIT_ARCHIVE_REASON)
        await db.commit()
    except Exception:
        await db.rollback()
        await discard_or_record(
            db,
            image_service,
            [path for paths in stored for path in paths.values()] + stored_assets,
        )
        raise

    await _enqueue_extractions(db, item_service, current_user, created)
    return SplitResponse(source_id=source.id, item_ids=[i.id for i in created])


class ReextractResponse(BaseModel):
    job_id: str


@router.post("/{item_id}/reextract", response_model=ReextractResponse)
async def reextract_garment(
    item_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> ReextractResponse:
    """Retry the cutout extraction for one split item, on the image queue.

    Re-runs segmentation from the preserved source photo with the box/polygon
    captured at split time; the wardrobe shows the usual processing state.
    """
    from app.models.item import ProcessingKind
    from app.workers.queues import IMAGE_QUEUE

    item_service = ItemService(db)
    item = await item_service.get_by_id(item_id, current_user.id)
    if item is None:
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "ITEM_NOT_FOUND", "Item not found")
    if item.is_archived:
        raise CodedHTTPException(status.HTTP_409_CONFLICT, "ITEM_ARCHIVED", "Item is archived")
    extraction = item.extraction or {}
    box = extraction.get("box")
    if not item.source_image_path or not box:
        raise CodedHTTPException(
            status.HTTP_409_CONFLICT,
            "EXTRACTION_UNAVAILABLE",
            "This item was not extracted from a photo and cannot be re-extracted",
        )
    claim = await item_service.claim_for_image_job(
        item.id, current_user.id, ProcessingKind.garment_extraction
    )
    if claim is None:
        raise CodedHTTPException(
            status.HTTP_409_CONFLICT, "ITEM_BUSY", "Item has a background job in progress"
        )
    await db.commit()

    redis = None
    try:
        redis = await create_pool(get_redis_settings())
        job = await redis.enqueue_job(
            "extract_garment_cutout_job",
            str(item.id),
            box[0],
            box[1],
            box[2],
            box[3],
            extraction.get("polygon") or None,
            extraction.get("confidence"),
            garment_type=item.type,
            _job_id=claim.job_id,
            _queue_name=IMAGE_QUEUE,
            final_status=claim.final_status.value,
        )
        if job is None:
            raise RuntimeError("enqueue_job returned None")
    except Exception as e:
        logger.error(f"Failed to queue garment re-extraction for {item.id}: {e}")
        await item_service.release_image_job_claim(item.id, claim)
        await db.commit()
        raise CodedHTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "JOB_QUEUE_UNAVAILABLE",
            "Failed to queue garment re-extraction",
        ) from None
    finally:
        if redis:
            await redis.aclose()

    return ReextractResponse(job_id=claim.job_id)


async def _enqueue_extractions(
    db: DbSession,
    item_service: ItemService,
    current_user: User,
    items: list[ClothingItem],
) -> None:
    """Queue cutout extraction per new item. Failures leave the crop preview
    in place (flagged for review); the retry endpoint can re-queue later."""
    try:
        redis = await create_pool(get_redis_settings())
    except Exception as e:
        logger.error(f"Failed to connect to Redis to queue garment extraction: {e}")
        return
    try:
        for item in items:
            extraction = item.extraction or {}
            box = extraction.get("box") or [0, 0, 0, 0]
            claim = await item_service.claim_for_image_job(
                item.id, current_user.id, ProcessingKind.garment_extraction
            )
            if claim is None:
                logger.warning(f"Could not claim split item {item.id} for extraction")
                continue
            await db.commit()
            try:
                job = await redis.enqueue_job(
                    "extract_garment_cutout_job",
                    str(item.id),
                    box[0],
                    box[1],
                    box[2],
                    box[3],
                    extraction.get("polygon") or None,
                    extraction.get("confidence"),
                    garment_type=item.type,
                    _job_id=claim.job_id,
                    _queue_name=IMAGE_QUEUE,
                    final_status=claim.final_status.value,
                )
                if job is None:
                    raise RuntimeError("enqueue_job returned None")
            except Exception as e:
                logger.error(f"Failed to queue garment extraction for split item {item.id}: {e}")
                await item_service.release_image_job_claim(item.id, claim)
                await db.commit()
    finally:
        await redis.aclose()
