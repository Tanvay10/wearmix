"""Idempotently copy existing local image references to authenticated Cloudinary assets.

Dry-run by default. Pass --apply to upload, verify and update database references.
Original files are deliberately retained after a successful migration.
"""

import argparse
import asyncio
import hashlib
import json
import logging
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import get_settings
from app.models.item import ClothingItem, ItemImage
from app.models.virtual_tryon import VirtualTryOnJob
from app.services.storage.cloudinary_provider import CloudinaryStorageProvider
from app.services.storage.local_provider import LocalStorageProvider
from app.services.storage_cleanup import record_deferred_cleanup

logger = logging.getLogger("wearmix.image_migration")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Upload and transactionally update references (default: dry run)",
    )
    parser.add_argument("--limit", type=int, default=None, help="Process at most this many unique files")
    return parser.parse_args()


async def find_references(session) -> dict[tuple[UUID, str], str]:
    references: dict[tuple[UUID, str], str] = {}
    items = (await session.execute(select(ClothingItem))).scalars().all()
    for item in items:
        for column in ("image_path", "medium_path", "thumbnail_path", "original_image_path"):
            reference = getattr(item, column)
            if reference:
                asset_type = "thumbnails" if column in {"medium_path", "thumbnail_path"} else "originals"
                references.setdefault((item.user_id, reference), asset_type)

    item_images = (
        await session.execute(
            select(ItemImage, ClothingItem.user_id)
            .join(ClothingItem, ClothingItem.id == ItemImage.item_id)
        )
    ).all()
    for item_image, user_id in item_images:
        for column in ("image_path", "medium_path", "thumbnail_path"):
            reference = getattr(item_image, column)
            if reference:
                asset_type = "thumbnails" if column in {"medium_path", "thumbnail_path"} else "garments"
                references.setdefault((user_id, reference), asset_type)

    jobs = (await session.execute(select(VirtualTryOnJob))).scalars().all()
    for job in jobs:
        for reference in [job.person_image_path, job.result_image_path, *(job.garment_image_paths or [])]:
            if reference:
                references.setdefault((job.user_id, reference), "tryons")
    return references


async def update_database_reference(session, user_id: UUID, old: str, new: str) -> int:
    """Compare-and-swap each reference; concurrent replacements are never overwritten."""
    changed = 0
    item_table = ClothingItem.__table__
    for column_name in ("image_path", "medium_path", "thumbnail_path", "original_image_path"):
        column = item_table.c[column_name]
        result = await session.execute(
            update(item_table)
            .where(item_table.c.user_id == user_id, column == old)
            .values({column_name: new})
        )
        changed += result.rowcount or 0

    item_image_table = ItemImage.__table__
    owned_item_ids = select(item_table.c.id).where(item_table.c.user_id == user_id)
    for column_name in ("image_path", "medium_path", "thumbnail_path"):
        column = item_image_table.c[column_name]
        result = await session.execute(
            update(item_image_table)
            .where(item_image_table.c.item_id.in_(owned_item_ids), column == old)
            .values({column_name: new})
        )
        changed += result.rowcount or 0

    job_table = VirtualTryOnJob.__table__
    for column_name in ("person_image_path", "result_image_path"):
        column = job_table.c[column_name]
        result = await session.execute(
            update(job_table)
            .where(job_table.c.user_id == user_id, column == old)
            .values({column_name: new})
        )
        changed += result.rowcount or 0

    jobs = await session.execute(
        select(job_table.c.id, job_table.c.garment_image_paths).where(job_table.c.user_id == user_id)
    )
    for job_id, paths in jobs.all():
        original_paths = list(paths or [])
        occurrences = original_paths.count(old)
        if not occurrences:
            continue
        replaced_paths = [new if path == old else path for path in original_paths]
        result = await session.execute(
            update(job_table)
            .where(
                job_table.c.id == job_id,
                job_table.c.user_id == user_id,
                job_table.c.garment_image_paths == original_paths,
            )
            .values(garment_image_paths=replaced_paths)
        )
        changed += occurrences if result.rowcount else 0

    await session.commit()
    return changed


async def run(apply: bool, limit: int | None) -> dict[str, int]:
    settings = get_settings()
    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    local = LocalStorageProvider(settings.storage_path)
    remote = CloudinaryStorageProvider() if apply else None
    counts = {"successful": 0, "failed": 0, "skipped": 0, "references_updated": 0}
    try:
        async with session_factory() as session:
            references = await find_references(session)
            candidates = list(references)
            if limit is not None:
                candidates = candidates[: max(limit, 0)]
            for (user_id, old_reference), asset_type in candidates:
                if old_reference.startswith("cloudinary://"):
                    counts["skipped"] += 1
                    continue
                try:
                    normalized_reference = local.get_reference(old_reference)
                    image_data = local.read_bytes(normalized_reference)
                except (ValueError, FileNotFoundError, OSError) as exc:
                    logger.error("Skip unreadable local image %s (%s)", old_reference, type(exc).__name__)
                    counts["failed"] += 1
                    continue

                stable_id = hashlib.sha256(
                    f"{user_id}:{asset_type}:{normalized_reference}".encode("utf-8")
                ).hexdigest()
                reference = CloudinaryStorageProvider.make_reference(user_id, asset_type, stable_id)
                if not apply:
                    print(
                        json.dumps(
                            {
                                "status": "would_migrate",
                                "user_id": str(user_id),
                                "local_reference": normalized_reference,
                                "cloudinary_reference": reference,
                            }
                        )
                    )
                    counts["successful"] += 1
                    continue

                assert remote is not None
                try:
                    if not remote.exists(reference):
                        remote.save_bytes(
                            image_data,
                            user_id=user_id,
                            asset_type=asset_type,
                            filename=normalized_reference.rsplit("/", 1)[-1],
                            public_id=stable_id,
                        )
                    # Verify by reading the new authenticated asset before changing DB pointers.
                    remote.read_bytes(reference)
                    changed = await update_database_reference(
                        session, user_id, old_reference, reference
                    )
                    counts["references_updated"] += changed
                    if changed:
                        counts["successful"] += 1
                        status = "migrated"
                    else:
                        counts["skipped"] += 1
                        status = "skipped_concurrent_change"
                        await record_deferred_cleanup(session, [reference])
                    print(
                        json.dumps(
                            {
                                "status": status,
                                "user_id": str(user_id),
                                "references_updated": changed,
                                "cloudinary_reference": reference,
                            }
                        )
                    )
                except Exception as exc:
                    await session.rollback()
                    await record_deferred_cleanup(session, [reference])
                    logger.exception("Cloudinary migration failed for %s", normalized_reference)
                    counts["failed"] += 1
                    print(json.dumps({"status": "failed", "error": type(exc).__name__}))
        return counts
    finally:
        await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = parse_args()
    summary = asyncio.run(run(args.apply, args.limit))
    print(json.dumps({"summary": summary, "mode": "apply" if args.apply else "dry-run"}))
