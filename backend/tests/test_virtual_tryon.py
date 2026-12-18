import asyncio
"""Before You Buy try-on: provider gate, consent, caps, jobs, save, history."""

from io import BytesIO
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import httpx
import pytest
from httpx import AsyncClient
from PIL import Image
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings
from app.models.item import ClothingItem, ItemStatus
from app.models.virtual_tryon import VirtualTryOnJob
from app.services.image_service import ImageService


def _jpeg_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (120, 160), (30, 30, 120)).save(buf, format="JPEG")
    return buf.getvalue()


def _png_bytes() -> bytes:
    buf = BytesIO()
    Image.new("RGB", (32, 32), (10, 10, 10)).save(buf, format="PNG")
    return buf.getvalue()


async def _make_item(db_session: AsyncSession, user, *, type_="shirt", pattern=None, review=False):
    svc = ImageService()
    paths = await svc.process_and_store(
        user_id=user.id, image_data=_jpeg_bytes(), original_filename="photo.jpg"
    )
    item = ClothingItem(
        user_id=user.id,
        type=type_,
        pattern=pattern,
        image_path=paths["image_path"],
        medium_path=paths.get("medium_path"),
        thumbnail_path=paths.get("thumbnail_path"),
        status=ItemStatus.ready,
        image_review_required=review,
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    return item


def _enabled_vton(monkeypatch) -> Settings:
    settings = Settings(
        vton_enabled=True,
        virtual_tryon_provider="leffa",
        vton_service_url="http://vton-gpu:8000",
        virtual_tryon_monthly_limit=20,
        virtual_tryon_daily_limit=3,
        virtual_tryon_job_timeout=300,
    )
    monkeypatch.setattr("app.api.tryon.get_settings", lambda: settings)
    monkeypatch.setattr("app.services.virtual_tryon.get_settings", lambda: settings)
    # The create gate probes service health; stub it available for API tests.
    monkeypatch.setattr(
        "app.services.virtual_tryon.LeffaVirtualTryOnProvider.is_available",
        lambda self: True,
    )
    return settings


@pytest.fixture
def fake_enqueue(monkeypatch):
    pool = AsyncMock()
    pool.enqueue_job = AsyncMock(return_value=MagicMock(job_id="job-1"))
    pool.aclose = AsyncMock()
    monkeypatch.setattr("app.api.tryon.create_pool", AsyncMock(return_value=pool))
    return pool


def _seed_job(db_session, user, **overrides):
    values = dict(
        user_id=user.id,
        person_image_path=f"{user.id}/person.jpg",
        garment_image_paths=[f"{user.id}/garment.jpg"],
        garment_item_ids=[],
        garment_descriptions=["tops"],
        status="pending",
        consented_at=__import__("datetime").datetime.now(__import__("datetime").UTC),
    )
    values.update(overrides)
    job = VirtualTryOnJob(**values)
    db_session.add(job)
    return job


class TestTryOnApi:
    @pytest.mark.asyncio
    async def test_disabled_by_default(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue
    ):
        item = await _make_item(db_session, test_user)
        response = await client.post(
            "/api/v1/try-on",
            json={
                "person_image_path": f"{test_user.id}/person.jpg",
                "garment_item_id": str(item.id),
                "consented": True,
            },
            headers=auth_headers,
        )
        assert response.status_code == 503
        assert response.json()["error_code"] == "VTON_DISABLED"
        fake_enqueue.enqueue_job.assert_not_called()

    @pytest.mark.asyncio
    async def test_consent_required(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_vton(monkeypatch)
        item = await _make_item(db_session, test_user)
        response = await client.post(
            "/api/v1/try-on",
            json={
                "person_image_path": f"{test_user.id}/person.jpg",
                "garment_item_id": str(item.id),
                "consented": False,
            },
            headers=auth_headers,
        )
        assert response.status_code == 422
        assert response.json()["error_code"] == "VTON_CONSENT_REQUIRED"

    @pytest.mark.asyncio
    async def test_foreign_person_path_rejected(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_vton(monkeypatch)
        item = await _make_item(db_session, test_user)
        response = await client.post(
            "/api/v1/try-on",
            json={
                "person_image_path": "someone-else/person.jpg",
                "garment_item_id": str(item.id),
                "consented": True,
            },
            headers=auth_headers,
        )
        assert response.status_code == 422
        assert response.json()["error_code"] == "INVALID_IMAGE_PATH"

    @pytest.mark.asyncio
    async def test_create_enqueues_job(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_vton(monkeypatch)
        item = await _make_item(db_session, test_user)
        response = await client.post(
            "/api/v1/try-on",
            json={
                "person_image_path": f"{test_user.id}/person.jpg",
                "garment_item_id": str(item.id),
                "consented": True,
            },
            headers=auth_headers,
        )
        assert response.status_code == 202, response.text
        body = response.json()
        assert body["status"] == "pending"
        assert body["category"] == "tops"
        fake_enqueue.enqueue_job.assert_awaited_once()
        args, kwargs = fake_enqueue.enqueue_job.await_args
        assert args[0] == "generate_virtual_tryon_job"
        assert kwargs["_queue_name"] == "arq:images"
        assert kwargs["_job_timeout"] == 300

    @pytest.mark.asyncio
    async def test_request_key_is_idempotent(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_vton(monkeypatch)
        item = await _make_item(db_session, test_user)
        job = _seed_job(db_session, test_user, request_key="req-123")
        await db_session.commit()
        response = await client.post(
            "/api/v1/try-on",
            json={
                "person_image_path": f"{test_user.id}/person.jpg",
                "garment_item_id": str(item.id),
                "request_key": "req-123",
                "consented": True,
            },
            headers=auth_headers,
        )
        assert response.json()["id"] == str(job.id)
        assert response.json()["reused"] is True
        fake_enqueue.enqueue_job.assert_not_called()

    @pytest.mark.asyncio
    async def test_daily_cap_blocks_creation(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, fake_enqueue, monkeypatch
    ):
        _enabled_vton(monkeypatch)
        item = await _make_item(db_session, test_user)
        for _ in range(3):
            _seed_job(db_session, test_user, status="completed")
        await db_session.commit()
        response = await client.post(
            "/api/v1/try-on",
            json={
                "person_image_path": f"{test_user.id}/person.jpg",
                "garment_item_id": str(item.id),
                "consented": True,
            },
            headers=auth_headers,
        )
        assert response.status_code == 429
        assert response.json()["error_code"] == "VTON_DAILY_LIMIT"

    @pytest.mark.asyncio
    async def test_history_and_delete(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, monkeypatch
    ):
        _enabled_vton(monkeypatch)
        job = _seed_job(db_session, test_user, status="completed")
        await db_session.commit()
        await db_session.refresh(job)
        job_id = job.id

        history = await client.get("/api/v1/try-on/history", headers=auth_headers)
        assert history.status_code == 200, history.text
        assert any(row["id"] == str(job_id) for row in history.json())

        deleted = await client.delete(f"/api/v1/try-on/{job_id}", headers=auth_headers)
        assert deleted.status_code == 204
        gone = await client.get(f"/api/v1/try-on/{job_id}", headers=auth_headers)
        assert gone.status_code == 404

    @pytest.mark.asyncio
    async def test_save_completed_result_creates_item(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers, monkeypatch
    ):
        _enabled_vton(monkeypatch)
        svc = ImageService()
        result_path = await asyncio.to_thread(
            svc.store_garment_asset, test_user.id, _jpeg_bytes(), filename="tryon_result.jpg"
        )
        job = _seed_job(
            db_session, test_user, status="completed", result_image_path=result_path
        )
        await db_session.commit()
        await db_session.refresh(job)

        response = await client.post(
            f"/api/v1/try-on/{job.id}/save", headers=auth_headers
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["type"] == "shirt"
        assert body["status"] == "ready"

    @pytest.mark.asyncio
    async def test_upload_person_photo_stores_file(
        self, client: AsyncClient, test_user, auth_headers
    ):
        response = await client.post(
            "/api/v1/try-on/person-photo",
            files={"file": ("person.jpg", _jpeg_bytes(), "image/jpeg")},
            headers=auth_headers,
        )
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["path"].startswith(f"{test_user.id}/")
        assert body["url"]


class TestTryOnJob:
    @pytest.mark.asyncio
    async def test_job_completes_and_stores_result(
        self, db_session: AsyncSession, session_maker, test_user, monkeypatch
    ):
        svc = ImageService()
        person_path = await asyncio.to_thread(
            svc.store_garment_asset, test_user.id, _jpeg_bytes(), filename="person.jpg"
        )
        garment_path = await asyncio.to_thread(
            svc.store_garment_asset, test_user.id, _jpeg_bytes(), filename="garment.jpg"
        )
        job = _seed_job(
            db_session,
            test_user,
            person_image_path=person_path,
            garment_image_paths=[garment_path],
        )
        await db_session.commit()
        await db_session.refresh(job)
        job_id = str(job.id)

        class _FakeProvider:
            async def generate(self, person_image, garment_image, *, category="auto", user_id=None):
                assert category == "tops"
                return _jpeg_bytes(), {"provider": "fake", "prediction_id": "p1"}

        monkeypatch.setattr(
            "app.workers.virtual_tryon.get_vton_provider", lambda: _FakeProvider()
        )
        from app.workers.virtual_tryon import generate_virtual_tryon_job

        result = await generate_virtual_tryon_job(
            {"db_session_factory": session_maker}, job_id
        )
        assert result["status"] == "success"

        row = (
            await db_session.execute(
                __import__("sqlalchemy").select(VirtualTryOnJob.result_image_path).where(
                    VirtualTryOnJob.id == job_id
                )
            )
        ).one()
        assert row[0]


class TestLeffaService:
    def _settings(self, **overrides):
        values = dict(
            vton_enabled=True,
            virtual_tryon_provider="leffa",
            vton_service_url="http://vton-gpu:8000",
            virtual_tryon_job_timeout=300,
        )
        values.update(overrides)
        return Settings(**values)

    @pytest.mark.asyncio
    async def test_generate_posts_to_service_and_decodes_result(self, monkeypatch):
        from app.services import virtual_tryon as vt

        seen = {}

        def handler(request: httpx.Request) -> httpx.Response:
            seen["path"] = request.url.path
            seen["body"] = __import__("json").loads(request.content)
            import base64 as _b64

            data_url = "data:image/jpeg;base64," + _b64.b64encode(_jpeg_bytes()).decode()
            return httpx.Response(200, json={"image": data_url})

        monkeypatch.setattr(vt, "get_settings", lambda: self._settings())
        service = vt.LeffaVirtualTryOnProvider(
            transport=httpx.MockTransport(handler), service_url="http://vton-gpu:8000"
        )
        data, usage = await service.generate(_jpeg_bytes(), _jpeg_bytes(), category="tops", user_id=uuid4())
        assert seen["path"] == "/generate"
        assert seen["body"]["category"] == "tops"
        assert seen["body"]["person_image"].startswith("data:image/jpeg;base64,")
        assert data == _jpeg_bytes()
        assert usage["provider"] == "leffa"

    @pytest.mark.asyncio
    async def test_generate_503_maps_to_unavailable(self, monkeypatch):
        from app.services import virtual_tryon as vt

        monkeypatch.setattr(vt, "get_settings", lambda: self._settings())
        service = vt.LeffaVirtualTryOnProvider(
            transport=httpx.MockTransport(lambda r: httpx.Response(503, json={"detail": "loading"})),
            service_url="http://vton-gpu:8000",
        )
        with pytest.raises(vt.VtonError) as excinfo:
            await service.generate(_jpeg_bytes(), _jpeg_bytes(), user_id=uuid4())
        assert excinfo.value.code == "vton_unavailable"

    @pytest.mark.asyncio
    async def test_validate_inputs_rejects_bad_category_before_any_call(self, monkeypatch):
        from app.services import virtual_tryon as vt

        calls = {"n": 0}

        def handler(request: httpx.Request) -> httpx.Response:
            calls["n"] += 1
            return httpx.Response(200, json={"image": "data:image/jpeg;base64,AAAA"})

        monkeypatch.setattr(vt, "get_settings", lambda: self._settings())
        service = vt.LeffaVirtualTryOnProvider(
            transport=httpx.MockTransport(handler), service_url="http://vton-gpu:8000"
        )
        with pytest.raises(vt.VtonError) as excinfo:
            await service.generate(_jpeg_bytes(), _jpeg_bytes(), category="hats", user_id=uuid4())
        assert excinfo.value.code == "vton_invalid_input"
        assert calls["n"] == 0

    def test_is_available_uses_health_endpoint(self, monkeypatch):
        from app.services import virtual_tryon as vt

        monkeypatch.setattr(vt, "get_settings", lambda: self._settings())
        ok = vt.LeffaVirtualTryOnProvider(
            transport=httpx.MockTransport(
                lambda r: httpx.Response(200, json={"available": True, "device": "cuda"})
            ),
            service_url="http://vton-gpu:8000",
        )
        assert ok.is_available() is True
        down = vt.LeffaVirtualTryOnProvider(
            transport=httpx.MockTransport(lambda r: httpx.Response(503, json={})),
            service_url="http://vton-gpu:8000",
        )
        assert down.is_available() is False

    def test_get_provider_selection(self, monkeypatch):
        from app.services import virtual_tryon as vt

        monkeypatch.setattr(vt, "get_settings", lambda: Settings())
        assert isinstance(vt.get_vton_provider(), vt.DisabledVirtualTryOnProvider)
        monkeypatch.setattr(vt, "get_settings", lambda: self._settings())
        assert isinstance(vt.get_vton_provider(), vt.LeffaVirtualTryOnProvider)
        # Legacy paid-provider value must never silently generate.
        monkeypatch.setattr(
            vt, "get_settings", lambda: self._settings(virtual_tryon_provider="fashn")
        )
        assert isinstance(vt.get_vton_provider(), vt.DisabledVirtualTryOnProvider)


class TestQualityStatusAndPattern:
    @pytest.mark.asyncio
    async def test_quality_status_mapping(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers
    ):
        ok = await _make_item(db_session, test_user)
        review = await _make_item(db_session, test_user, review=True)
        failed = await _make_item(db_session, test_user)
        failed.status = ItemStatus.error
        await db_session.commit()

        for item_id, expected in (
            (ok.id, "success"),
            (review.id, "needs_retry"),
            (failed.id, "failed"),
        ):
            resp = await client.get(f"/api/v1/items/{item_id}", headers=auth_headers)
            assert resp.status_code == 200, resp.text
            assert resp.json()["quality_status"] == expected

    @pytest.mark.asyncio
    async def test_pattern_filter(
        self, client: AsyncClient, db_session: AsyncSession, test_user, auth_headers
    ):
        striped = await _make_item(db_session, test_user, type_="shirt", pattern="striped")
        plain = await _make_item(db_session, test_user, type_="shirt", pattern="solid")
        resp = await client.get("/api/v1/items?pattern=striped", headers=auth_headers)
        assert resp.status_code == 200, resp.text
        ids = [row["id"] for row in resp.json()["items"]]
        assert str(striped.id) in ids
        assert str(plain.id) not in ids
