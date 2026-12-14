"""Authenticated Cloudinary direct-upload signing and asset ownership API."""

import asyncio
import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

import cloudinary
import cloudinary.api
import cloudinary.uploader
from cloudinary.utils import api_sign_request, private_download_url
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.config import get_settings
from app.database import DbSession
from app.models.cloudinary_asset import CloudinaryAsset
from app.models.user import User
from app.utils.auth import get_current_user

router = APIRouter(prefix="/cloudinary", tags=["cloudinary-assets"])
AssetType = Literal["originals", "garments", "tryons", "thumbnails"]
ALLOWED_IMAGE_FORMATS = {"jpg", "jpeg", "png", "webp", "heic", "heif", "avif"}


def _credentials() -> tuple[str, str, str]:
    settings = get_settings()
    if settings.image_storage_provider != "cloudinary":
        raise HTTPException(status_code=503, detail="Cloudinary storage is disabled")
    values = (settings.cloudinary_cloud_name, settings.cloudinary_api_key, settings.cloudinary_api_secret)
    if not all(values):
        raise HTTPException(status_code=503, detail="Cloudinary storage is not configured")
    return values  # type: ignore[return-value]


class UploadSignature(BaseModel):
    asset_type: AssetType = "originals"


class RegisterAsset(BaseModel):
    public_id: str = Field(min_length=8, max_length=500)
    asset_type: AssetType


class UploadSignatureResponse(BaseModel):
    cloud_name: str
    api_key: str
    timestamp: int
    signature: str
    public_id: str
    folder: str
    resource_type: str = "image"
    delivery_type: str = "authenticated"
    max_bytes: int


@router.post("/upload-signature", response_model=UploadSignatureResponse)
async def create_upload_signature(
    request: UploadSignature,
    user: Annotated[User, Depends(get_current_user)],
) -> UploadSignatureResponse:
    cloud_name, api_key, api_secret = _credentials()
    timestamp = int(datetime.now(UTC).timestamp())
    folder = f"wearmix/users/{user.id}/{request.asset_type}"
    params = {
        "timestamp": timestamp,
        "asset_folder": folder,
        "public_id": uuid.uuid4().hex,
        "type": "authenticated",
        "overwrite": False,
    }
    signature = api_sign_request(params, api_secret)
    return UploadSignatureResponse(
        cloud_name=cloud_name,
        api_key=api_key,
        timestamp=timestamp,
        signature=signature,
        public_id=params["public_id"],
        folder=folder,
        max_bytes=get_settings().cloudinary_upload_max_bytes,
    )


@router.post("/assets", status_code=status.HTTP_201_CREATED)
async def register_uploaded_asset(
    request: RegisterAsset,
    user: Annotated[User, Depends(get_current_user)],
    db: DbSession,
) -> dict[str, str]:
    cloud_name, api_key, api_secret = _credentials()
    existing = await db.scalar(select(CloudinaryAsset).where(CloudinaryAsset.public_id == request.public_id))
    if existing:
        if existing.user_id != user.id:
            raise HTTPException(status_code=403, detail="Asset does not belong to this user")
        return {"id": str(existing.id), "public_id": existing.public_id, "status": "registered"}

    def fetch_resource() -> dict:
        cloudinary.config(cloud_name=cloud_name, api_key=api_key, api_secret=api_secret, secure=True)
        return cloudinary.api.resource(request.public_id, resource_type="image", type="authenticated")

    try:
        resource = await asyncio.to_thread(fetch_resource)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="Uploaded Cloudinary asset could not be verified") from exc
    if resource.get("asset_folder") != f"wearmix/users/{user.id}/{request.asset_type}":
        raise HTTPException(status_code=403, detail="Asset does not belong to this user")
    if resource.get("format", "").lower() not in ALLOWED_IMAGE_FORMATS:
        await asyncio.to_thread(
            cloudinary.uploader.destroy,
            request.public_id,
            resource_type="image",
            type="authenticated",
        )
        raise HTTPException(status_code=415, detail="Unsupported Cloudinary image format")
    if int(resource.get("bytes", 0)) > get_settings().cloudinary_upload_max_bytes:
        await asyncio.to_thread(cloudinary.uploader.destroy, request.public_id, resource_type="image", type="authenticated")
        raise HTTPException(status_code=413, detail="Uploaded image exceeds the configured limit")
    asset = CloudinaryAsset(
        user_id=user.id,
        public_id=request.public_id,
        secure_url=resource["secure_url"],
        format=resource["format"].lower(),
        resource_type="image",
        asset_type=request.asset_type,
        delivery_type="authenticated",
    )
    db.add(asset)
    await db.flush()
    return {"id": str(asset.id), "public_id": asset.public_id, "status": "registered"}


@router.delete("/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_asset(
    asset_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: DbSession,
) -> None:
    asset = await db.scalar(
        select(CloudinaryAsset).where(CloudinaryAsset.id == asset_id, CloudinaryAsset.user_id == user.id)
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    cloud_name, api_key, api_secret = _credentials()

    def destroy() -> dict:
        cloudinary.config(cloud_name=cloud_name, api_key=api_key, api_secret=api_secret, secure=True)
        return cloudinary.uploader.destroy(asset.public_id, resource_type=asset.resource_type, type="authenticated")

    result = await asyncio.to_thread(destroy)
    if result.get("result") not in {"ok", "not found"}:
        raise HTTPException(status_code=502, detail="Cloudinary asset deletion failed")
    await db.delete(asset)


@router.get("/assets/{asset_id}/delivery-url")
async def get_asset_delivery_url(
    asset_id: uuid.UUID,
    user: Annotated[User, Depends(get_current_user)],
    db: DbSession,
) -> dict[str, str | int]:
    asset = await db.scalar(
        select(CloudinaryAsset).where(CloudinaryAsset.id == asset_id, CloudinaryAsset.user_id == user.id)
    )
    if not asset:
        raise HTTPException(status_code=404, detail="Asset not found")
    cloud_name, api_key, api_secret = _credentials()
    expires_at = int(datetime.now(UTC).timestamp()) + 300

    def sign_download() -> str:
        cloudinary.config(cloud_name=cloud_name, api_key=api_key, api_secret=api_secret, secure=True)
        return private_download_url(
            asset.public_id,
            asset.format,
            resource_type=asset.resource_type,
            type=asset.delivery_type,
            expires_at=expires_at,
        )

    url = await asyncio.to_thread(sign_download)
    return {"url": url, "expires_at": expires_at}
