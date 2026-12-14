import re
from base64 import urlsafe_b64decode
from io import BytesIO
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import FileResponse
from PIL import Image

from app.database import DbSession
from app.models import User
from app.services.family_service import FamilyService
from app.services.image_service import IMAGE_MIME_TYPES, ImageService
from app.services.storage.cloudinary_provider import CLOUDINARY_REFERENCE_PREFIX
from app.utils.auth import get_current_user_optional
from app.utils.errors import CodedHTTPException
from app.utils.signed_urls import verify_signature

router = APIRouter(prefix="/images", tags=["Images"])

FILENAME_PATTERN = re.compile(r"^[a-zA-Z0-9_-]+\.(jpg|jpeg|png|webp)$")


@router.get("/cloudinary/{reference_token}")
async def get_cloudinary_image(
    reference_token: str,
    expires: str | None = Query(None),
    sig: str | None = Query(None),
) -> Response:
    signed_path = f"cloudinary/{reference_token}"
    if not expires or not sig or not verify_signature(signed_path, expires, sig):
        raise CodedHTTPException(status.HTTP_401_UNAUTHORIZED, "ACCESS_DENIED", "Access denied")
    try:
        padding = "=" * (-len(reference_token) % 4)
        reference = urlsafe_b64decode(reference_token + padding).decode("utf-8")
    except Exception as exc:
        raise CodedHTTPException(
            status.HTTP_400_BAD_REQUEST, "INVALID_IMAGE_PATH", "Invalid image reference"
        ) from exc
    if not reference.startswith(CLOUDINARY_REFERENCE_PREFIX):
        raise CodedHTTPException(
            status.HTTP_400_BAD_REQUEST, "INVALID_IMAGE_PATH", "Invalid image reference"
        )
    image_data = await ImageService().read_bytes_async(reference)
    try:
        with Image.open(BytesIO(image_data)) as image:
            image_format = (image.format or "JPEG").lower()
    except Exception as exc:
        raise CodedHTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "INVALID_IMAGE", "Stored image is invalid"
        ) from exc
    content_type = {
        "jpeg": "image/jpeg",
        "jpg": "image/jpeg",
        "png": "image/png",
        "webp": "image/webp",
        "gif": "image/gif",
    }.get(image_format, "application/octet-stream")
    return Response(
        content=image_data,
        media_type=content_type,
        headers={"Cache-Control": "private, max-age=300, must-revalidate"},
    )


@router.get("/{user_id}/{filename}")
async def get_image(
    user_id: str,
    filename: str,
    db: DbSession,
    current_user: Annotated[User | None, Depends(get_current_user_optional)] = None,
    expires: str | None = Query(None),
    sig: str | None = Query(None),
) -> FileResponse:
    try:
        UUID(user_id)
    except ValueError as e:
        raise CodedHTTPException(
            status.HTTP_400_BAD_REQUEST, "INVALID_IMAGE_PATH", "Invalid user ID format"
        ) from e

    if not FILENAME_PATTERN.match(filename):
        raise CodedHTTPException(
            status.HTTP_400_BAD_REQUEST, "INVALID_IMAGE_PATH", "Invalid filename format"
        )

    path = f"{user_id}/{filename}"
    can_access = False

    if expires and sig:
        if verify_signature(path, expires, sig):
            can_access = True

    if not can_access and current_user:
        if str(current_user.id) == user_id:
            can_access = True
        elif current_user.family_id:
            family_service = FamilyService(db)
            family = await family_service.get_by_id(current_user.family_id)
            if family:
                family_user_ids = [str(m.id) for m in family.members]
                can_access = user_id in family_user_ids

    if not can_access:
        raise CodedHTTPException(status.HTTP_401_UNAUTHORIZED, "ACCESS_DENIED", "Access denied")

    image_service = ImageService()
    image_path = image_service.get_image_path(path)

    if not image_path.exists():
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "IMAGE_NOT_FOUND", "Image not found")

    ext = filename.rsplit(".", 1)[-1].lower()
    content_type = IMAGE_MIME_TYPES.get(f".{ext}", "image/jpeg")

    return FileResponse(
        path=str(image_path),
        media_type=content_type,
        headers={
            "Cache-Control": "private, max-age=3600, must-revalidate",
        },
    )
