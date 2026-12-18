"""Product-image endpoints: feature gate, source gate, cache, limits, activate, worker job."""

from io import BytesIO
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models.item import ClothingItem, ItemStatus
from app.models.product_photo import ProductImageGeneration
from app.services.image_service import ImageService
from app.services.product_image_generation import ProductImageResult, cache_source_hash


def _jpeg_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (120, 160), (30, 30, 120)).save(buf, format="JPEG")
    return buf.getvalue()


def _cutout_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGBA", (60, 80), (30, 30, 120, 255)).save(buf, format="PNG")
    return buf.getvalue()


async def _make_item(db_session: AsyncSession, user, *, extraction=None, cutout=True):
    svc = ImageService()
    paths = await svc.process_and_store(
        user_id=user.id, image_data=_jpeg_bytes(), original_filename="photo.jpg"
    )
    cutout_bytes = _cutout_bytes()
    cutout_path = (
        svc.store_garment_asset(user.id, cutout_bytes, filename="cutout_test.webp")
        if cutout
        else None
    )
    if extraction is None:
        extraction = {"method": "rembg", "bg_provider": "rembg", "bg_model": "u2net"}
    item = ClothingItem(
        user_id=user.id,
        type="shirt",
        image_path=paths["image_path"],
        medium_path=paths.get("medium_path"),
        thumbnail_path=paths.get("thumbnail_path"),
        status=ItemStatus.ready,
        cutout_image_path=cutout_path,
        extraction=extraction,
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    return item


def _enabled_settings(monkeypatch) -> Settings:
    settings = Settings(
        product_image_provider="local",
        max_product_images_per_user_per_month=5,
        max_product_images_global_per_day=100000,  # shared test DB accumulates rows across runs
    )
    monkeypatch.setattr("app.api.items.get_settings", lambda: settings)
    return settings


@pytest.fixture
def fake_enqueue(monkeypatch):
    pool = AsyncMock()
    pool.enqueue_job = AsyncMock(return_value=MagicMock(job_id="job-1"))
    pool.aclose = AsyncMock()
    monkeypatch.setattr("app.api.items.create_pool", AsyncMock(return_value=pool))
    return pool


def _reference_hash(item) -> str:
    ref = ImageService().get_image_path(item.cutout_image_path or item.image_path).read_bytes()
    return cache_source_hash(ref, model="local")


class TestProductImageApi:
    @pytest.mark.asyncio
    async def test_disabled_when_provider_disabled(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        monkeypatch.setattr(
            "app.api.items.get_settings",
            lambda: Settings(product_image_provider="disabled"),
        )
        item = await _make_item(db_session, test_user)
        response = await client.post(
            f"/api/v1/items/{item.id}/product-image", json={}, headers=auth_headers
        )
        assert response.status_code == 503
        assert response.json()["error_code"] == "PRODUCT_IMAGE_DISABLED"
        fake_enqueue.enqueue_job.assert_not_called()

    @pytest.mark.asyncio
    async def test_creates_completed_local_generation_without_enqueue(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_settings(monkeypatch)
        item = await _make_item(db_session, test_user)
        response = await client.post(
            f"/api/v1/items/{item.id}/product-image", json={}, headers=auth_headers
        )
        assert response.status_code == 202, response.text
        body = response.json()
        assert body["status"] == "completed"
        assert body["generation_provider"] == "local"
        assert body["generation_model"] == "local"
        assert body["estimated_cost_inr"] == 0
        assert body["generated_image_path"] == item.image_path
        assert body["output_width"] == 120 and body["output_height"] == 160
        fake_enqueue.enqueue_job.assert_not_called()

    @pytest.mark.asyncio
    async def test_completed_cache_hit_is_reused_without_enqueue(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_settings(monkeypatch)
        item = await _make_item(db_session, test_user)
        existing = ProductImageGeneration(
            item_id=item.id,
            user_id=test_user.id,
            status="completed",
            source_hash=_reference_hash(item),
            generation_model="local",
            generated_image_path=f"{test_user.id}/product_cached.png",
        )
        db_session.add(existing)
        await db_session.commit()

        response = await client.post(
            f"/api/v1/items/{item.id}/product-image", json={}, headers=auth_headers
        )
        assert response.status_code == 202, response.text
        assert response.json()["id"] == str(existing.id)
        assert response.json()["reused"] is True
        fake_enqueue.enqueue_job.assert_not_called()

    @pytest.mark.asyncio
    async def test_running_generation_dedupes_second_click(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_settings(monkeypatch)
        item = await _make_item(db_session, test_user)
        running = ProductImageGeneration(
            item_id=item.id,
            user_id=test_user.id,
            status="processing",
            source_hash=_reference_hash(item),
            generation_model="local",
        )
        db_session.add(running)
        await db_session.commit()

        response = await client.post(
            f"/api/v1/items/{item.id}/product-image", json={}, headers=auth_headers
        )
        assert response.json()["id"] == str(running.id)
        assert response.json()["reused"] is True
        fake_enqueue.enqueue_job.assert_not_called()

    @pytest.mark.asyncio
    async def test_crop_fallback_source_is_refused(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_settings(monkeypatch)
        item = await _make_item(db_session, test_user, extraction={"method": "crop_fallback"})
        response = await client.post(
            f"/api/v1/items/{item.id}/product-image", json={}, headers=auth_headers
        )
        assert response.status_code == 422
        assert response.json()["error_code"] == "PRODUCT_IMAGE_SOURCE_UNCLEAR"
        fake_enqueue.enqueue_job.assert_not_called()

    @pytest.mark.asyncio
    async def test_monthly_limit_blocks_new_generation(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_settings(monkeypatch)
        item = await _make_item(db_session, test_user)
        db_session.add_all(
            ProductImageGeneration(
                item_id=item.id,
                user_id=test_user.id,
                status="completed",
                source_hash=f"seed-hash-{i}",
                generation_model="local",
            )
            for i in range(5)
        )
        await db_session.commit()

        response = await client.post(
            f"/api/v1/items/{item.id}/product-image", json={}, headers=auth_headers
        )
        assert response.status_code == 429
        assert response.json()["error_code"] == "PRODUCT_IMAGE_MONTHLY_LIMIT"
        fake_enqueue.enqueue_job.assert_not_called()

    @pytest.mark.asyncio
    async def test_activate_completed_generation_sets_display_photo(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, monkeypatch
    ):
        _enabled_settings(monkeypatch)
        item = await _make_item(db_session, test_user)
        generation = ProductImageGeneration(
            item_id=item.id,
            user_id=test_user.id,
            status="completed",
            source_hash="seed-hash-activate",
            generation_model="local",
            generated_image_path=f"{test_user.id}/product_abc.png",
        )
        db_session.add(generation)
        await db_session.commit()

        response = await client.post(
            f"/api/v1/items/{item.id}/product-images/{generation.id}/activate",
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        assert response.json()["product_photo_path"] == f"{test_user.id}/product_abc.png"
        assert response.json()["product_photo_url"]

        item_id = item.id
        row = (
            await db_session.execute(
                select(ClothingItem.product_photo_path, ClothingItem.cutout_image_path).where(
                    ClothingItem.id == item_id
                )
            )
        ).one()
        assert row[0] == f"{test_user.id}/product_abc.png"
        assert row[1]

    @pytest.mark.asyncio
    async def test_list_product_images(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, monkeypatch
    ):
        _enabled_settings(monkeypatch)
        item = await _make_item(db_session, test_user)
        db_session.add(
            ProductImageGeneration(
                item_id=item.id,
                user_id=test_user.id,
                status="failed",
                source_hash="seed-hash-list",
                generation_model="local",
                error_code="gemini_quota",
            )
        )
        await db_session.commit()

        response = await client.get(
            f"/api/v1/items/{item.id}/product-images", headers=auth_headers
        )
        assert response.status_code == 200, response.text
        rows = response.json()
        assert len(rows) == 1
        assert rows[0]["error_code"] == "gemini_quota"
