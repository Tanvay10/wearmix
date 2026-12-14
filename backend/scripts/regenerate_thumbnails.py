#!/usr/bin/env python3
"""
Regenerate thumbnails for all existing items.

Usage:
    docker compose exec backend python scripts/regenerate_thumbnails.py

Or in production:
    docker compose -f docker-compose.prod.yml exec backend python scripts/regenerate_thumbnails.py
"""

import asyncio
import sys
from pathlib import Path

# Add parent to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.models.item import ClothingItem
from app.services.image_service import VARIANTS, ImageService


def regenerate_variants(service: ImageService, original_path: Path) -> None:
    base_name = original_path.stem.replace("_medium", "").replace("_thumb", "")
    with Image.open(original_path) as image:
        image.load()
        for variant in VARIANTS[1:]:
            target = original_path.parent / f"{base_name}{variant.suffix}.jpg"
            target.write_bytes(service.encode_variant(image, variant))


async def regenerate_all():
    """Regenerate thumbnails for all items."""
    settings = get_settings()
    storage_path = Path(settings.storage_path)
    service = ImageService(settings.storage_path)

    # Create async engine
    engine = create_async_engine(str(settings.database_url))
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as db:
        # Get all items with images
        result = await db.execute(select(ClothingItem).where(ClothingItem.image_path.isnot(None)))
        items = result.scalars().all()

        print(f"Found {len(items)} items to process")

        success = 0
        skipped = 0
        failed = 0

        for item in items:
            try:
                # Get original image path
                old = {"medium_path": item.medium_path, "thumbnail_path": item.thumbnail_path}
                with service.local_copy(item.image_path) as original_path:
                    with Image.open(original_path) as image:
                        image.load()
                        base_name = Path(item.image_path.rsplit("/", 1)[-1]).stem
                        base_name = base_name.replace("_medium", "").replace("_thumb", "")
                        updated = {}
                        for variant in VARIANTS[1:]:
                            filename = f"{base_name}{variant.suffix}.jpg"
                            updated[variant.path_field] = service.storage_provider.save_bytes(
                                service.encode_variant(image, variant),
                                user_id=item.user_id,
                                asset_type="thumbnails",
                                filename=filename,
                                local_reference=f"{item.user_id}/{filename}",
                            )
                item.medium_path = updated["medium_path"]
                item.thumbnail_path = updated["thumbnail_path"]
                await db.commit()
                service.delete_images(
                    {
                        field: ref
                        for field, ref in old.items()
                        if ref and ref not in updated.values()
                    }
                )

                print(f"  [{item.id}] Regenerated: {item.name or 'unnamed'}")
                success += 1

            except FileNotFoundError:
                print(f"  [{item.id}] Original not found: {item.image_path}")
                skipped += 1
            except Exception as e:
                await db.rollback()
                print(f"  [{item.id}] Error: {e}")
                failed += 1

        print(f"\nDone! Success: {success}, Skipped: {skipped}, Failed: {failed}")

    await engine.dispose()


if __name__ == "__main__":
    print("Regenerating thumbnails with new sizes...")
    for variant in VARIANTS[1:]:
        print(f"  {variant.path_field}: {variant.box} @ q{variant.quality}")
    print()

    asyncio.run(regenerate_all())
