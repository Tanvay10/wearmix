from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.models.item import ClothingItem, ItemStatus
from app.models.storage_cleanup import StorageCleanupJob
from app.services import storage_cleanup
from app.services.storage_cleanup import cleanup_deferred_storage, discard_or_record


class FakeCloudProvider:
    def __init__(self, *, delete_result=False):
        self.delete_result = delete_result
        self.deleted = []

    def exists(self, _reference):
        return True

    def delete(self, reference):
        self.deleted.append(reference)
        return self.delete_result


class FakeImageService:
    def __init__(self, provider):
        self.provider = provider

    def _provider_for(self, _reference):
        return self.provider

    def delete_images(self, _paths):
        pass


class DeferredRecordSession:
    def __init__(self):
        self.statement = None
        self.rolled_back = False
        self.committed = False

    async def rollback(self):
        self.rolled_back = True

    async def execute(self, statement):
        self.statement = statement

    async def commit(self):
        self.committed = True


@pytest.mark.asyncio
async def test_failed_immediate_cloudinary_delete_is_recorded_for_deferred_cleanup():
    reference = f"cloudinary://{uuid4()}/originals/{'a' * 64}"
    provider = FakeCloudProvider(delete_result=False)
    db = DeferredRecordSession()
    await discard_or_record(db, FakeImageService(provider), [reference])
    assert provider.deleted == [reference]
    assert db.rolled_back and db.committed
    assert db.statement is not None


@pytest.mark.asyncio
async def test_cleanup_never_deletes_referenced_assets(session_maker, test_user, monkeypatch):
    reference = f"cloudinary://{test_user.id}/originals/{'b' * 64}"
    provider = FakeCloudProvider(delete_result=True)
    monkeypatch.setattr(storage_cleanup, "ImageService", lambda: FakeImageService(provider))
    monkeypatch.setattr(
        storage_cleanup,
        "get_settings",
        lambda: type("Settings", (), {"storage_cleanup_grace_hours": 1})(),
    )
    async with session_maker() as db:
        db.add(
            ClothingItem(
                user_id=test_user.id,
                type="shirt",
                status=ItemStatus.ready,
                image_path=reference,
            )
        )
        db.add(
            StorageCleanupJob(
                storage_reference=reference,
                created_at=datetime.now(UTC) - timedelta(days=2),
            )
        )
        await db.commit()

    assert await cleanup_deferred_storage({"db_session_factory": session_maker}) == 0
    assert provider.deleted == []
    async with session_maker() as db:
        assert await db.scalar(
            select(StorageCleanupJob.id).where(StorageCleanupJob.storage_reference == reference)
        ) is None


@pytest.mark.asyncio
async def test_cleanup_deletes_unreferenced_asset_only_after_grace(session_maker, monkeypatch):
    reference = f"cloudinary://{uuid4()}/originals/{'c' * 64}"
    provider = FakeCloudProvider(delete_result=True)
    monkeypatch.setattr(storage_cleanup, "ImageService", lambda: FakeImageService(provider))
    monkeypatch.setattr(
        storage_cleanup,
        "get_settings",
        lambda: type("Settings", (), {"storage_cleanup_grace_hours": 24})(),
    )
    async with session_maker() as db:
        db.add(StorageCleanupJob(storage_reference=reference))
        await db.commit()

    assert await cleanup_deferred_storage({"db_session_factory": session_maker}) == 0
    assert provider.deleted == []

    async with session_maker() as db:
        job = await db.scalar(
            select(StorageCleanupJob).where(StorageCleanupJob.storage_reference == reference)
        )
        job.created_at = datetime.now(UTC) - timedelta(days=2)
        await db.commit()

    assert await cleanup_deferred_storage({"db_session_factory": session_maker}) == 1
    assert provider.deleted == [reference]
