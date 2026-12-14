"""Re-run garment cutout extraction for one split item (image queue).

The split endpoint extracts synchronously so the review dialog can show results
immediately; retrying a single poor extraction is user-paced, so it runs here as
a normal image job and the wardrobe grid shows its processing state.
"""

from io import BytesIO
from uuid import UUID, uuid4

from app.models.item import ItemStatus
from app.services.garment_segmentation import GarmentSegmenter, to_cutout_webp
from app.services.image_service import ImageService
from app.workers.db import get_db_session
from app.workers.image_job import ImagePaths, run_image_job


def _jpeg_bytes(image) -> bytes:
    buf = BytesIO()
    image.save(buf, format="JPEG", quality=92, optimize=True)
    return buf.getvalue()


async def extract_garment_cutout_job(
    ctx: dict,
    item_id: str,
    left: float,
    top: float,
    width: float,
    height: float,
    polygon: list | None = None,
    confidence: float | None = None,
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
        result = await asyncio.to_thread(
            GarmentSegmenter().extract,
            source,
            left=left,
            top=top,
            width=width,
            height=height,
            polygon=points,
            confidence=confidence,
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
        written["extraction"] = {
            **result.as_dict(),
            "polygon": polygon or [],
            "box": [left, top, width, height],
        }
        written["image_review_required"] = result.needs_review
        return written

    return await run_image_job(
        get_db_session(ctx), ctx, item_id, final_status, "Garment extraction", extract
    )
