import asyncio
from datetime import UTC, datetime, timedelta
from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from PIL import Image
from sqlalchemy import select

from app.models.virtual_tryon import VirtualTryOnJob
from app.services.image_service import ImageService
from app.workers import virtual_tryon as worker


def _jpeg() -> bytes:
    output = BytesIO()
    Image.new("RGB", (64, 96), "navy").save(output, format="JPEG")
    return output.getvalue()


@pytest.mark.asyncio
async def test_interrupted_worker_attempt_is_failed_without_replay(
    session_maker, test_user, monkeypatch
):
    paths = await ImageService().process_and_store(
        test_user.id, _jpeg(), "person.jpg", asset_type="tryons"
    )
    garment = await ImageService().process_and_store(
        test_user.id, _jpeg(), "garment.jpg", asset_type="tryons"
    )
    job_id = uuid4()
    async with session_maker() as db:
        db.add(
            VirtualTryOnJob(
                id=job_id,
                user_id=test_user.id,
                person_image_path=paths["image_path"],
                garment_image_paths=[garment["image_path"]],
                garment_item_ids=[],
                garment_descriptions=["jacket"],
                status="pending",
                consented_at=datetime.now(UTC),
            )
        )
        await db.commit()

    class InterruptedProvider:
        async def generate(self, *_args, **_kwargs):
            raise asyncio.CancelledError()

    monkeypatch.setattr(worker, "OpenAIVirtualTryOnService", InterruptedProvider)
    with pytest.raises(asyncio.CancelledError):
        await worker.process_virtual_tryon({"db_session_factory": session_maker}, str(job_id))

    async with session_maker() as db:
        job = await db.get(VirtualTryOnJob, job_id)
        assert job.status == "failed"
        assert job.error_code == "VIRTUAL_TRYON_INTERRUPTED"
        assert job.processing_started_at is None
        # ARQ redelivery is explicitly non-billable because the job is terminal.
        assert await worker.process_virtual_tryon(
            {"db_session_factory": session_maker}, str(job_id)
        ) == {"status": "skipped"}


@pytest.mark.asyncio
async def test_stale_processing_lease_is_failed_and_not_requeued(
    session_maker, test_user, monkeypatch
):
    job_id = uuid4()
    async with session_maker() as db:
        db.add(
            VirtualTryOnJob(
                id=job_id,
                user_id=test_user.id,
                person_image_path=f"{test_user.id}/person.jpg",
                garment_image_paths=[],
                garment_item_ids=[],
                garment_descriptions=[],
                status="processing",
                processing_started_at=datetime.now(UTC) - timedelta(minutes=10),
                consented_at=datetime.now(UTC),
            )
        )
        await db.commit()

    monkeypatch.setattr(
        worker,
        "get_settings",
        lambda: SimpleNamespace(virtual_tryon_job_timeout=60),
    )
    recovered = await worker.recover_stale_virtual_tryon_jobs(
        {"db_session_factory": session_maker}
    )
    assert recovered == 1

    async with session_maker() as db:
        job = await db.scalar(select(VirtualTryOnJob).where(VirtualTryOnJob.id == job_id))
        assert job.status == "failed"
        assert job.error_code == "VIRTUAL_TRYON_INTERRUPTED"
        assert job.processing_started_at is None


@pytest.mark.asyncio
async def test_legacy_processing_job_without_lease_is_recovered(
    session_maker, test_user, monkeypatch
):
    job_id = uuid4()
    async with session_maker() as db:
        job = VirtualTryOnJob(
            id=job_id,
            user_id=test_user.id,
            person_image_path=f"{test_user.id}/person.jpg",
            garment_image_paths=[],
            garment_item_ids=[],
            garment_descriptions=[],
            status="processing",
            processing_started_at=None,
            consented_at=datetime.now(UTC),
        )
        db.add(job)
        await db.commit()
        job.updated_at = datetime.now(UTC) - timedelta(minutes=10)
        await db.commit()

    monkeypatch.setattr(
        worker,
        "get_settings",
        lambda: SimpleNamespace(virtual_tryon_job_timeout=60),
    )
    assert await worker.recover_stale_virtual_tryon_jobs(
        {"db_session_factory": session_maker}
    ) == 1
    async with session_maker() as db:
        job = await db.get(VirtualTryOnJob, job_id)
        assert job.status == "failed"
        assert job.error_code == "VIRTUAL_TRYON_INTERRUPTED"
