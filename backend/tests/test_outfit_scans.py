"""Outfit scans + similar products (catalogue provider, no invented data)."""

import json
from io import BytesIO
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models.item import ClothingItem, ItemStatus
from app.models.outfit_scan import OutfitScan
from app.services.image_service import ImageService


def _jpeg_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (120, 160), (30, 30, 120)).save(buf, format="JPEG")
    return buf.getvalue()


async def _make_item(db_session: AsyncSession, user, *, type_="shirt", embedding=None):
    svc = ImageService()
    paths = await svc.process_and_store(
        user_id=user.id, image_data=_jpeg_bytes(), original_filename="photo.jpg"
    )
    cutout_path = svc.store_garment_asset(user.id, _jpeg_bytes(), filename="cutout_test.webp")
    item = ClothingItem(
        user_id=user.id,
        type=type_,
        image_path=paths["image_path"],
        medium_path=paths.get("medium_path"),
        thumbnail_path=paths.get("thumbnail_path"),
        status=ItemStatus.ready,
        cutout_image_path=cutout_path,
        embedding=embedding,
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    return item


class TestOutfitScans:
    @pytest.mark.asyncio
    async def test_create_scan_from_upload(
        self, client: AsyncClient, test_user, auth_headers
    ):
        response = await client.post(
            "/api/v1/outfit-scans",
            files={"file": ("outfit.jpg", _jpeg_bytes(), "image/jpeg")},
            headers=auth_headers,
        )
        assert response.status_code == 201, response.text
        body = response.json()
        assert body["status"] == "pending"
        assert body["source_item_id"]
        assert body["source_image_url"]
        assert body["garment_item_ids"] == []

    @pytest.mark.asyncio
    async def test_get_scan_backfills_split_children(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers
    ):
        response = await client.post(
            "/api/v1/outfit-scans",
            files={"file": ("outfit.jpg", _jpeg_bytes(), "image/jpeg")},
            headers=auth_headers,
        )
        scan_id = response.json()["id"]
        scan_row = await db_session.scalar(
            select(OutfitScan).where(OutfitScan.id == scan_id)
        )
        child = ClothingItem(
            user_id=test_user.id,
            type="shirt",
            image_path=f"{test_user.id}/child.jpg",
            source_image_path=scan_row.source_image_path,
            status=ItemStatus.ready,
        )
        db_session.add(child)
        await db_session.commit()

        got = await client.get(f"/api/v1/outfit-scans/{scan_id}", headers=auth_headers)
        assert got.status_code == 200, got.text
        assert str(child.id) in got.json()["garment_item_ids"]
        assert got.json()["status"] == "completed"

    @pytest.mark.asyncio
    async def test_history_lists_own_scans(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers
    ):
        created = await client.post(
            "/api/v1/outfit-scans",
            files={"file": ("outfit.jpg", _jpeg_bytes(), "image/jpeg")},
            headers=auth_headers,
        )
        history = await client.get("/api/v1/outfit-scans/history", headers=auth_headers)
        assert history.status_code == 200
        assert any(row["id"] == created.json()["id"] for row in history.json())

    @pytest.mark.asyncio
    async def test_unknown_scan_is_404(self, client: AsyncClient, auth_headers):
        from uuid import uuid4

        response = await client.get(f"/api/v1/outfit-scans/{uuid4()}", headers=auth_headers)
        assert response.status_code == 404


class TestSimilarProducts:
    @pytest.mark.asyncio
    async def test_unconfigured_catalogue_returns_empty(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, monkeypatch
    ):
        monkeypatch.setattr(
            "app.services.shopping.get_settings",
            lambda: Settings(shopping_catalogue_path=""),
        )
        item = await _make_item(db_session, test_user, embedding=[1.0, 0.0])
        response = await client.get(
            f"/api/v1/items/{item.id}/similar-products", headers=auth_headers
        )
        assert response.status_code == 200, response.text
        assert response.json() == {"configured": False, "products": []}

    @pytest.mark.asyncio
    async def test_catalogue_ranking_and_category_filter(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, monkeypatch, tmp_path
    ):
        catalogue = [
            {
                "name": "Red Oxford Shirt",
                "brand": "Acme",
                "price": 49.99,
                "currency": "EUR",
                "url": "https://shop.example/red-shirt",
                "image_url": "https://shop.example/red.jpg",
                "availability": "in_stock",
                "category": "shirt",
                "embedding": [1.0, 0.0],
            },
            {
                "name": "Blue Sneakers",
                "brand": "Runner",
                "price": 79.0,
                "currency": "EUR",
                "url": "https://shop.example/shoes",
                "image_url": "https://shop.example/shoes.jpg",
                "category": "shoes",
                "embedding": [1.0, 0.0],
            },
            {
                "name": "Green Shirt",
                "brand": "Acme",
                "price": 39.0,
                "currency": "EUR",
                "url": "https://shop.example/green-shirt",
                "image_url": "https://shop.example/green.jpg",
                "category": "shirt",
                "embedding": [0.0, 1.0],
            },
        ]
        path = tmp_path / "catalogue.json"
        path.write_text(json.dumps(catalogue), encoding="utf-8")
        monkeypatch.setattr(
            "app.services.shopping.get_settings",
            lambda: Settings(shopping_catalogue_path=str(path)),
        )
        item = await _make_item(db_session, test_user, type_="shirt", embedding=[1.0, 0.0])
        response = await client.get(
            f"/api/v1/items/{item.id}/similar-products", headers=auth_headers
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["configured"] is True
        names = [p["name"] for p in body["products"]]
        assert names[0] == "Red Oxford Shirt"
        assert "Blue Sneakers" not in names
        assert body["products"][0]["price"] == 49.99
        assert body["products"][0]["url"].startswith("https://shop.example/")


class _FakeRedis:
    def __init__(self):
        self.store = {}

    async def get(self, key):
        return self.store.get(key)

    async def set(self, key, value, ex=None):
        self.store[key] = value


class TestDetectionCache:
    @pytest.mark.asyncio
    async def test_second_detection_of_same_image_hits_cache(
        self, db_session: AsyncSession, session_maker, test_user, monkeypatch
    ):
        from types import SimpleNamespace

        from app.workers.garment_detection import detect_garments_job

        calls = {"n": 0}

        class _FakeAIService:
            def __init__(self, *args, **kwargs):
                pass

            async def detect_garments(self, image_path):
                calls["n"] += 1
                return [
                    SimpleNamespace(
                        type="shirt", subtype=None, colors=["blue"], pattern="solid",
                        material="cotton", style=["casual"], left=0.1, top=0.1,
                        width=0.3, height=0.4, confidence=0.9, polygon=(),
                    )
                ]

        monkeypatch.setattr("app.workers.garment_detection.AIService", _FakeAIService)
        # Cache-hit usage recording writes via the app DB session (not the
        # test DB); stub it so the hit path stays hermetic.
        monkeypatch.setattr("app.services.ai_usage.record_ai_cache_hit", AsyncMock())
        first = await _make_item(db_session, test_user)
        second = await _make_item(db_session, test_user)
        redis = _FakeRedis()
        ctx = {"redis": redis, "db_session_factory": session_maker}

        await detect_garments_job(ctx, str(first.id), str(test_user.id))
        assert calls["n"] == 1
        await detect_garments_job(ctx, str(second.id), str(test_user.id))
        assert calls["n"] == 1  # cache hit: no second Gemini call for identical image


class TestAnalyzeAlias:
    @pytest.mark.asyncio
    async def test_analyze_upload_and_status(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, monkeypatch
    ):
        settings = Settings()  # vision enabled by default in test env
        monkeypatch.setattr("app.api.outfit_scans.get_settings", lambda: settings)
        response = await client.post(
            "/api/v1/wardrobe/analyze",
            files={"file": ("outfit.jpg", _jpeg_bytes(), "image/jpeg")},
            headers=auth_headers,
        )
        assert response.status_code == 202, response.text
        body = response.json()
        assert body["job_id"] == body["item_id"]
        assert body["scan_id"]

        status_resp = await client.get(
            f"/api/v1/wardrobe/analyze/{body['job_id']}", headers=auth_headers
        )
        assert status_resp.status_code == 200, status_resp.text
        assert status_resp.json()["status"] in ("processing", "completed")
        assert status_resp.json()["garments"] == []

    @pytest.mark.asyncio
    async def test_confirm_extraction_clears_review_and_promotes_catalogue(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers
    ):
        item = await _make_item(db_session, test_user)
        item.image_review_required = True
        item.extraction = {"method": "rembg", "catalogue_path": f"{test_user.id}/catalogue_x.webp"}
        await db_session.commit()

        response = await client.post(
            f"/api/v1/items/{item.id}/confirm-extraction", headers=auth_headers
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["image_review_required"] is False
        assert body["product_photo_path"] == f"{test_user.id}/catalogue_x.webp"
        assert body["quality_status"] == "success"


class TestDetectionFailurePayload:
    @pytest.mark.asyncio
    async def test_coded_detection_failure_records_error_instead_of_crashing(
        self, db_session: AsyncSession, session_maker, test_user, monkeypatch
    ):
        # Regression (EC2 log 21:13): `except Coded` raised TypeError and
        # masked the real AI error. The job must RECORD the failure payload.
        import json as _json

        from app.services.ai_service import AIUnusableResponseError
        from app.workers.garment_detection import detect_garments_job, detection_key

        class _FailingAIService:
            def __init__(self, *args, **kwargs):
                pass

            async def detect_garments(self, image_path):
                raise AIUnusableResponseError("Gemini requires an API key and paid-tier confirmation")

        monkeypatch.setattr("app.workers.garment_detection.AIService", _FailingAIService)
        item = await _make_item(db_session, test_user)
        redis = _FakeRedis()
        await detect_garments_job(
            {"redis": redis, "db_session_factory": session_maker},
            str(item.id),
            str(test_user.id),
        )
        payload = _json.loads(redis.store[detection_key(str(item.id))])
        assert payload["status"] == "error"
        assert payload["error_code"] == "AI_RESPONSE_UNUSABLE"
