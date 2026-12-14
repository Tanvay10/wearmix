import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import select

from app.models.item import ClothingItem, ItemStatus


def _migration_module():
    path = Path(__file__).resolve().parents[1] / "scripts" / "migrate_images_to_cloudinary.py"
    spec = importlib.util.spec_from_file_location("wearmix_cloudinary_migration", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.asyncio
async def test_migration_compare_and_swap_preserves_concurrent_replacement(
    session_maker, test_user
):
    migration = _migration_module()
    old_reference = f"{test_user.id}/old.jpg"
    replacement_reference = f"{test_user.id}/new-upload.jpg"
    migrated_reference = f"cloudinary://{test_user.id}/originals/{'a' * 64}"

    async with session_maker() as setup:
        item = ClothingItem(
            user_id=test_user.id,
            type="shirt",
            status=ItemStatus.ready,
            image_path=old_reference,
        )
        setup.add(item)
        await setup.commit()
        item_id = item.id

    async with session_maker() as migration_session, session_maker() as user_session:
        # This represents discovery at migration start and leaves the migration
        # session holding the old ORM object while Cloudinary upload is in flight.
        discovered = await migration.find_references(migration_session)
        assert (test_user.id, old_reference) in discovered

        item = await user_session.get(ClothingItem, item_id)
        item.image_path = replacement_reference
        await user_session.commit()

        # Resume migration after the user's replacement committed. The SQL UPDATE
        # must compare against the discovered value, not write by primary key alone.
        changed = await migration.update_database_reference(
            migration_session, test_user.id, old_reference, migrated_reference
        )
        assert changed == 0

    async with session_maker() as verify:
        reference = await verify.scalar(
            select(ClothingItem.image_path).where(ClothingItem.id == item_id)
        )
        assert reference == replacement_reference
