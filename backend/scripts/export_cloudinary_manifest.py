"""Export database references to authenticated Cloudinary assets as JSON."""

import argparse
import asyncio
import json
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import get_settings
from app.models.item import ClothingItem, ItemImage
from app.models.virtual_tryon import VirtualTryOnJob
from app.services.storage.cloudinary_provider import CLOUDINARY_REFERENCE_PREFIX


async def export_manifest() -> dict:
    settings = get_settings()
    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    records: list[dict[str, str]] = []
    try:
        async with session_factory() as db:
            items = (await db.execute(select(ClothingItem))).scalars().all()
            for item in items:
                for field in ("image_path", "medium_path", "thumbnail_path", "original_image_path"):
                    reference = getattr(item, field)
                    if reference and reference.startswith(CLOUDINARY_REFERENCE_PREFIX):
                        records.append({
                            "owner_id": str(item.user_id), "model": "ClothingItem",
                            "record_id": str(item.id), "field": field, "reference": reference,
                        })

            rows = await db.execute(
                select(ItemImage, ClothingItem.user_id)
                .join(ClothingItem, ClothingItem.id == ItemImage.item_id)
            )
            for image, owner_id in rows.all():
                for field in ("image_path", "medium_path", "thumbnail_path"):
                    reference = getattr(image, field)
                    if reference and reference.startswith(CLOUDINARY_REFERENCE_PREFIX):
                        records.append({
                            "owner_id": str(owner_id), "model": "ItemImage",
                            "record_id": str(image.id), "field": field, "reference": reference,
                        })

            jobs = (await db.execute(select(VirtualTryOnJob))).scalars().all()
            for job in jobs:
                values = [
                    ("person_image_path", job.person_image_path),
                    ("result_image_path", job.result_image_path),
                    *((f"garment_image_paths[{index}]", ref) for index, ref in enumerate(job.garment_image_paths or [])),
                ]
                for field, reference in values:
                    if reference and reference.startswith(CLOUDINARY_REFERENCE_PREFIX):
                        records.append({
                            "owner_id": str(job.user_id), "model": "VirtualTryOnJob",
                            "record_id": str(job.id), "field": field, "reference": reference,
                        })
    finally:
        await engine.dispose()
    return {"format_version": 1, "asset_reference_count": len(records), "assets": records}


async def main(output: str | None) -> None:
    manifest = await export_manifest()
    serialized = json.dumps(manifest, indent=2, sort_keys=True)
    if output:
        Path(output).write_text(serialized + "\n", encoding="utf-8")
    else:
        print(serialized)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="Write JSON to this path instead of stdout")
    args = parser.parse_args()
    asyncio.run(main(args.output))
