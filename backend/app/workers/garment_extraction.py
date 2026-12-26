"""Garment cutout extraction on the image queue.

Split creation is instant (crop previews); this job replaces each crop with
the segmented product preview, then queues AI tagging on the final image so
tagging never has to race the extraction swap. Also backs the retry endpoint.
"""

import logging
import resource
import time
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID, uuid4

from sqlalchemy import select

from app.models.item import ItemStatus
from app.models.product_photo import ProductImageGeneration

logger = logging.getLogger(__name__)
from app.services.garment_segmentation import GarmentSegmenter, to_cutout_webp
from app.services.image_service import ImageService
from app.workers.db import get_db_session
from app.workers.image_job import ImagePaths, run_image_job


def _jpeg_bytes(image) -> bytes:
    buf = BytesIO()
    image.save(buf, format="JPEG", quality=92, optimize=True)
    return buf.getvalue()


async def _generate_ai_product_photo(
    ctx: dict, owner: UUID, item_id: str, cutout, garment_type: str | None, context_image=None
) -> str | None:
    """Render the cutout as an AI product photo after a split extraction.

    Returns the stored image path, or None when disabled, over budget/caps,
    cached, or failed. Never raises: the local extraction stands on its own.
    """
    from app.config import get_settings
    from app.services.ai_usage import (
        AIBudgetExceeded,
        reserve_ai_budget,
        settle_ai_budget,
    )
    from app.services.product_image_generation import (
        AI_PROMPT_VERSION,
        PHOTOGRAPHY_STYLE,
        ProductImageError,
        cache_source_hash,
        get_product_image_provider,
        product_image_estimate_inr,
        product_image_global_daily_count,
        product_image_user_monthly_count,
    )

    settings = get_settings()
    if not settings.product_image_autogenerate_on_split:
        return None
    provider = get_product_image_provider()
    if provider.provider_name == "disabled":
        return None

    buffer = BytesIO()
    cutout.save(buffer, format="PNG")
    cutout_bytes = buffer.getvalue()
    source_hash = cache_source_hash(cutout_bytes, model=provider.cache_model)
    item_uuid = UUID(item_id)

    db = get_db_session(ctx)
    try:
        # Cached per USER, not per item: splitting the same photo again (or a
        # duplicate item) must not pay for an identical render.
        cached = await db.scalar(
            select(ProductImageGeneration.generated_image_path)
            .where(
                ProductImageGeneration.user_id == owner,
                ProductImageGeneration.source_hash == source_hash,
                ProductImageGeneration.photography_style == PHOTOGRAPHY_STYLE,
                ProductImageGeneration.status == "completed",
            )
            .limit(1)
        )
        if cached:
            return cached
        if (
            settings.max_product_images_per_user_per_month > 0
            and await product_image_user_monthly_count(db, owner)
            >= settings.max_product_images_per_user_per_month
        ):
            logger.info("AI product photo skipped item_id=%s reason=monthly_limit", item_id)
            return None
        if (
            settings.max_product_images_global_per_day > 0
            and await product_image_global_daily_count(db)
            >= settings.max_product_images_global_per_day
        ):
            logger.info("AI product photo skipped item_id=%s reason=daily_limit", item_id)
            return None

        estimate = product_image_estimate_inr()
        try:
            usage_id = await reserve_ai_budget(
                user_id=owner,
                provider=provider.provider_name,
                feature="product_image",
                model=provider.model,
                amount_inr=estimate,
            )
        except AIBudgetExceeded:
            logger.info("AI product photo skipped item_id=%s reason=budget", item_id)
            return None
        except Exception:
            logger.exception("AI product photo skipped item_id=%s reason=budget_unavailable", item_id)
            return None

        context_bytes = _jpeg_bytes(context_image) if context_image is not None else None
        try:
            rendered = await provider.generate(
                cutout_bytes, garment_type, user_id=owner, context_bytes=context_bytes
            )
        except ProductImageError as exc:
            await settle_ai_budget(
                usage_id,
                succeeded=False,
                error_code=exc.code,
                # Meta does not bill requests it blocked: no image was returned.
                actual_cost_inr=0.0 if exc.code == "product_image_content_policy" else None,
            )
            logger.warning("AI product photo failed item_id=%s code=%s", item_id, exc.code)
            return None
        except Exception:
            await settle_ai_budget(usage_id, succeeded=False, error_code="unexpected")
            logger.exception("AI product photo failed item_id=%s", item_id)
            return None
        await settle_ai_budget(usage_id, succeeded=True, actual_cost_inr=estimate)

        stored = await ImageService().process_and_store(
            user_id=owner,
            image_data=rendered.image_bytes,
            original_filename="product.png",
            asset_type="garments",
        )
        db.add(
            ProductImageGeneration(
                item_id=item_uuid,
                user_id=owner,
                status="completed",
                photography_style=PHOTOGRAPHY_STYLE,
                source_hash=source_hash,
                bg_provider="rembg",
                bg_model=settings.bg_removal_model,
                generation_provider=provider.provider_name,
                generation_model=provider.model,
                prompt_version=AI_PROMPT_VERSION,
                generated_image_path=stored["image_path"],
                input_width=rendered.input_width,
                input_height=rendered.input_height,
                output_width=rendered.width,
                output_height=rendered.height,
                estimated_cost_inr=estimate,
                completed_at=datetime.now(UTC),
            )
        )
        await db.commit()
        logger.info("AI product photo generated item_id=%s", item_id)
        return stored["image_path"]
    finally:
        await db.close()


async def extract_garment_cutout_job(
    ctx: dict,
    item_id: str,
    left: float,
    top: float,
    width: float,
    height: float,
    polygon: list | None = None,
    confidence: float | None = None,
    garment_type: str | None = None,
    *,
    final_status: str = ItemStatus.ready,
) -> dict:
    async def extract(paths: ImagePaths) -> dict:
        import asyncio

        service = ImageService()
        source_ref = paths.get("source_image_path")
        if not source_ref:
            raise ValueError("Item has no source photo to extract from")
        source = await asyncio.to_thread(service.open_rgb, source_ref)
        points = [tuple(p) for p in polygon] if polygon else None
        logger.info(
            "extraction stage=start item_id=%s box=%.3f,%.3f,%.3f,%.3f polygon=%s",
            item_id, left, top, width, height, bool(points),
        )
        started = time.monotonic()
        segmenter = GarmentSegmenter()
        result = await asyncio.to_thread(
            segmenter.extract,
            source,
            left=left,
            top=top,
            width=width,
            height=height,
            polygon=points,
            confidence=confidence,
            garment_type=garment_type,
        )
        logger.info(
            "extraction stage=segmented item_id=%s duration_ms=%d needs_review=%s rss_mb=%d",
            item_id, int((time.monotonic() - started) * 1000), result.needs_review,
            resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024,
        )
        # The storage folder is the owning user's id, read back from the current
        # preview path ("<user_id>/<filename>").
        owner = UUID(paths["image_path"].split("/", 1)[0])
        preview_data = await asyncio.to_thread(_jpeg_bytes, result.preview)
        written = await service.process_and_store(
            user_id=owner,
            image_data=preview_data,
            original_filename="product.jpg",
            asset_type="garments",
        )
        cutout_path = await asyncio.to_thread(
            service.store_garment_asset,
            owner,
            await asyncio.to_thread(to_cutout_webp, result.cutout),
            filename=f"split_{uuid4().hex[:12]}_cutout.webp",
        )
        written["cutout_image_path"] = cutout_path
        from app.config import get_settings

        bg_settings = get_settings()
        written["extraction"] = {
            **result.as_dict(),
            "polygon": polygon or [],
            "box": [left, top, width, height],
            "bg_provider": "rembg",
            "bg_model": getattr(segmenter, "last_bg_model_used", None)
            or bg_settings.bg_removal_model,
        }
        try:
            if result.overlay_jpeg:
                overlay_path = await asyncio.to_thread(
                    service.store_garment_asset,
                    owner,
                    result.overlay_jpeg,
                    filename=f"overlay_{uuid4().hex[:12]}.jpg",
                )
                written["extraction"]["overlay_path"] = overlay_path
        except Exception:  # noqa: BLE001 - overlay is a review aid only
            logger.warning("overlay store skipped item_id=%s", item_id)

        try:
            from app.services.catalogue import (
                CATALOGUE_VERSION,
                assess_catalogue_source,
                render_catalogue_image,
            )

            catalogue_quality = await asyncio.to_thread(
                assess_catalogue_source, result.cutout
            )
            written["extraction"]["catalogue_quality"] = catalogue_quality
            catalogue_bytes = render_catalogue_image(
                result.cutout, garment_type=garment_type
            )
            catalogue_path = await asyncio.to_thread(
                service.store_garment_asset,
                owner,
                catalogue_bytes,
                filename=f"catalogue_{uuid4().hex[:12]}.webp",
            )
            written["extraction"]["catalogue_path"] = catalogue_path
            written["extraction"]["catalogue_version"] = CATALOGUE_VERSION
            if catalogue_quality.get("suspect_silhouette"):
                # Flag for review, never reject: plain garments are legitimate,
                # but a texture-less solid blob deserves a human look.
                written["image_review_required"] = True
            if not result.needs_review:
                # Clean extraction: the catalogue render becomes the display
                # image automatically. Review-flagged results keep the
                # existing preview until the user retries/approves.
                written["product_photo_path"] = catalogue_path
        except Exception:  # noqa: BLE001 - catalogue render is best-effort
            logger.warning("catalogue render skipped item_id=%s", item_id)
        # A paid render from a hopeless mask is money for a wrong image.
        hopeless = result.method == "crop_fallback" or bool(
            {"tiny_fragment", "mostly_transparent"} & set(result.warnings)
        )
        if not hopeless:
            src_w, src_h = source.size
            crop = source.crop(
                (int(left * src_w), int(top * src_h), int((left + width) * src_w), int((top + height) * src_h))
            )
            ai_photo_path = await _generate_ai_product_photo(
                ctx, owner, item_id, result.cutout, garment_type, context_image=crop
            )
            if ai_photo_path:
                written["product_photo_path"] = ai_photo_path
        written["image_review_required"] = result.needs_review or bool(
            written.get("image_review_required")
        )

        # Gemini quality verification runs ONLY when local checks already
        # failed (needs_review), at most one call plus the client's single
        # retry. Its verdict is recorded, never used to auto-approve.
        from app.config import get_settings as _settings

        _s = _settings()
        if result.needs_review and _s.garment_verification_enabled and _s.effective_ai_vision_enabled:
            try:
                from app.services.ai_service import AIService

                verdict = await AIService(user_id=owner).verify_garment_extraction(
                    result.preview, garment_type, list(result.warnings)
                )
                written["extraction"]["ai_verification"] = verdict
                logger.info(
                    "extraction verification item_id=%s verdict=%s confidence=%s cost_inr=%s",
                    item_id,
                    verdict.get("verdict"),
                    verdict.get("confidence"),
                    verdict.get("estimated_cost_inr"),
                )
                if verdict.get("verdict") == "contaminated":
                    written["image_review_required"] = True
            except Exception:  # noqa: BLE001 - verification is advisory only
                logger.warning("ai verification skipped item_id=%s", item_id)
        return written

    result = await run_image_job(
        get_db_session(ctx), ctx, item_id, final_status, "Garment extraction", extract
    )
    if result.get("status") == "success":
        await _enqueue_tagging(ctx, item_id)
    return result


async def _enqueue_tagging(ctx: dict, item_id: str) -> None:
    """Queue tagging on the final extracted image (no-op when vision is off)."""
    from app.config import get_settings
    from app.workers.queues import TAGGING_QUEUE

    if not get_settings().effective_ai_vision_enabled:
        return
    redis = ctx.get("redis")
    if redis is None:
        logger.warning("No redis in ctx; cannot queue tagging for extracted item %s", item_id)
        return
    db = get_db_session(ctx)
    try:
        from app.models.item import ClothingItem, ItemStatus

        item = await db.get(ClothingItem, UUID(item_id))
        if item is None:
            return
        job = await redis.enqueue_job(
            "tag_item_image",
            item_id,
            item.image_path,
            _queue_name=TAGGING_QUEUE,
        )
        item.ai_job_id = job.job_id
        item.status = ItemStatus.processing
        item.processing_kind = None
        await db.commit()
    except Exception:
        logger.exception("Failed to queue tagging for extracted item %s", item_id)
        await db.rollback()
    finally:
        await db.close()
