from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from uuid import UUID

from app.api import cloudinary_assets


@pytest.mark.asyncio
async def test_upload_signature_is_scoped_and_authenticated(monkeypatch):
    user_id = "fedcba98-7654-4321-9876-0123456789ab"
    monkeypatch.setattr(cloudinary_assets, "_credentials", lambda: ("wearmix", "public-key", "secret"))
    signed_params = {}

    def sign(params, secret):
        signed_params.update(params)
        return "signed"

    monkeypatch.setattr(cloudinary_assets, "api_sign_request", sign)
    monkeypatch.setattr(cloudinary_assets, "get_settings", lambda: SimpleNamespace(cloudinary_upload_max_bytes=1234))

    response = await cloudinary_assets.create_upload_signature(
        cloudinary_assets.UploadSignature(asset_type="originals"),
        SimpleNamespace(id=user_id),
    )

    assert response.folder == f"wearmix/users/{user_id}/originals"
    assert response.public_id == signed_params["public_id"]
    assert signed_params["asset_folder"] == response.folder
    assert response.delivery_type == "authenticated"
    assert response.api_key == "public-key"
    assert response.signature == "signed"
    assert response.max_bytes == 1234


@pytest.mark.asyncio
async def test_asset_delete_does_not_access_another_users_asset():
    class EmptyDatabase:
        async def scalar(self, _query):
            return None

    with pytest.raises(HTTPException) as error:
        await cloudinary_assets.delete_asset(
            "fedcba98-7654-4321-9876-0123456789ab",
            SimpleNamespace(id="another-user"),
            EmptyDatabase(),
        )
    assert error.value.status_code == 404


@pytest.mark.asyncio
async def test_registration_verifies_user_folder_and_keeps_private_asset(monkeypatch):
    user_id = UUID("fedcba98-7654-4321-9876-0123456789ab")
    asset_id = "c2f0eac68a10435eb9b56eaf"

    class FakeDatabase:
        asset = None

        async def scalar(self, _query):
            return None

        def add(self, value):
            self.asset = value

        async def flush(self):
            pass

    database = FakeDatabase()
    monkeypatch.setattr(cloudinary_assets, "_credentials", lambda: ("wearmix", "public-key", "secret"))
    monkeypatch.setattr(cloudinary_assets.cloudinary, "config", lambda **_kwargs: None)
    monkeypatch.setattr(
        cloudinary_assets.cloudinary.api,
        "resource",
        lambda *_args, **_kwargs: {
            "asset_folder": f"wearmix/users/{user_id}/garments",
            "format": "jpg",
            "bytes": 1024,
            "secure_url": "https://res.cloudinary.com/example/image/authenticated/asset.jpg",
        },
    )
    monkeypatch.setattr(
        cloudinary_assets,
        "get_settings",
        lambda: SimpleNamespace(cloudinary_upload_max_bytes=4096),
    )

    result = await cloudinary_assets.register_uploaded_asset(
        cloudinary_assets.RegisterAsset(public_id=asset_id, asset_type="garments"),
        SimpleNamespace(id=user_id),
        database,
    )

    assert result["status"] == "registered"
    assert database.asset.user_id == user_id
    assert database.asset.delivery_type == "authenticated"
    assert database.asset.format == "jpg"
