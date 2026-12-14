import re
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import cloudinary
import cloudinary.api
import cloudinary.uploader
import httpx
from cloudinary.utils import private_download_url

from app.config import get_settings
from app.storage_constants import CLOUDINARY_REFERENCE_PREFIX

_PUBLIC_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
_ASSET_TYPES = {"originals", "garments", "tryons", "thumbnails"}


class CloudinaryStorageProvider:
    """Stores authenticated Cloudinary assets; never falls back to public delivery."""

    name = "cloudinary"

    def __init__(self):
        settings = get_settings()
        if not all(
            (settings.cloudinary_cloud_name, settings.cloudinary_api_key, settings.cloudinary_api_secret)
        ):
            raise RuntimeError("Cloudinary storage requires CLOUDINARY_CLOUD_NAME, API_KEY and API_SECRET")
        self.cloud_name = settings.cloudinary_cloud_name
        self.api_key = settings.cloudinary_api_key
        self.api_secret = settings.cloudinary_api_secret
        self.max_download_bytes = settings.cloudinary_upload_max_bytes
        self.max_upload_bytes = settings.cloudinary_upload_max_bytes

    def _configure(self) -> None:
        cloudinary.config(
            cloud_name=self.cloud_name,
            api_key=self.api_key,
            api_secret=self.api_secret,
            secure=True,
        )

    def healthcheck(self) -> None:
        """Perform a bounded, authenticated Cloudinary ping without uploading an asset."""
        response = httpx.get(
            f"https://api.cloudinary.com/v1_1/{self.cloud_name}/ping",
            auth=(self.api_key, self.api_secret),
            timeout=httpx.Timeout(3.0, connect=1.5),
        )
        response.raise_for_status()

    def _verified_resource(self, reference: str) -> dict:
        user_id, asset_type, public_id = self.parse_reference(reference)
        self._configure()
        try:
            resource = cloudinary.api.resource(
                public_id, resource_type="image", type="authenticated"
            )
        except Exception as exc:
            if getattr(exc, "http_code", None) == 404:
                raise FileNotFoundError(reference) from exc
            raise
        expected_folder = f"wearmix/users/{user_id}/{asset_type}"
        if resource.get("type") != "authenticated" or resource.get("asset_folder") != expected_folder:
            raise PermissionError("Cloudinary asset ownership verification failed")
        return resource

    @staticmethod
    def parse_reference(reference: str) -> tuple[str, str, str]:
        if not reference.startswith(CLOUDINARY_REFERENCE_PREFIX):
            raise ValueError("Not a Cloudinary storage reference")
        parts = reference[len(CLOUDINARY_REFERENCE_PREFIX) :].split("/")
        if len(parts) != 3:
            raise ValueError("Malformed Cloudinary storage reference")
        user_id, asset_type, public_id = parts
        try:
            UUID(user_id)
        except ValueError as exc:
            raise ValueError("Malformed Cloudinary owner reference") from exc
        if asset_type not in _ASSET_TYPES or not _PUBLIC_ID_RE.fullmatch(public_id):
            raise ValueError("Malformed Cloudinary storage reference")
        return user_id, asset_type, public_id

    @classmethod
    def make_reference(cls, user_id: UUID | str, asset_type: str, public_id: str) -> str:
        UUID(str(user_id))
        if asset_type not in _ASSET_TYPES or not _PUBLIC_ID_RE.fullmatch(public_id):
            raise ValueError("Invalid Cloudinary reference metadata")
        return f"{CLOUDINARY_REFERENCE_PREFIX}{user_id}/{asset_type}/{public_id}"

    def save_bytes(
        self,
        data: bytes,
        *,
        user_id: UUID | str,
        asset_type: str,
        filename: str,
        local_reference: str | None = None,
        public_id: str | None = None,
    ) -> str:
        del filename, local_reference
        if asset_type not in _ASSET_TYPES:
            raise ValueError("Unsupported Cloudinary asset type")
        if not data or len(data) > self.max_upload_bytes:
            raise ValueError("Image is empty or exceeds the configured Cloudinary upload limit")
        self._configure()
        identifier = public_id or uuid4().hex
        if not _PUBLIC_ID_RE.fullmatch(identifier):
            raise ValueError("Invalid Cloudinary public ID")
        folder = f"wearmix/users/{user_id}/{asset_type}"
        result = cloudinary.uploader.upload(
            data,
            resource_type="image",
            type="authenticated",
            asset_folder=folder,
            public_id=identifier,
            overwrite=False,
            unique_filename=False,
            use_filename=False,
            tags=["wearmix"],
        )
        if (
            result.get("type") != "authenticated"
            or result.get("public_id") != identifier
            or result.get("asset_folder") != folder
        ):
            raise RuntimeError("Cloudinary did not confirm the authenticated asset upload")
        return self.make_reference(user_id, asset_type, identifier)

    def read_bytes(self, reference: str) -> bytes:
        resource = self._verified_resource(reference)
        _user_id, _asset_type, public_id = self.parse_reference(reference)
        image_format = str(resource.get("format") or "jpg").lower()
        expires_at = int(datetime.now(UTC).timestamp()) + 90
        url = private_download_url(
            public_id,
            image_format,
            resource_type="image",
            type="authenticated",
            expires_at=expires_at,
        )
        with httpx.Client(timeout=httpx.Timeout(30.0, connect=5.0), follow_redirects=True) as client:
            with client.stream("GET", url) as response:
                response.raise_for_status()
                length = response.headers.get("content-length")
                if length and int(length) > self.max_download_bytes:
                    raise ValueError("Cloudinary image exceeds the configured download limit")
                chunks = bytearray()
                for chunk in response.iter_bytes():
                    chunks.extend(chunk)
                    if len(chunks) > self.max_download_bytes:
                        raise ValueError("Cloudinary image exceeds the configured download limit")
                return bytes(chunks)

    def delete(self, reference: str) -> bool:
        self._verified_resource(reference)
        _user_id, _asset_type, public_id = self.parse_reference(reference)
        result = cloudinary.uploader.destroy(
            public_id, resource_type="image", type="authenticated", invalidate=True
        )
        return result.get("result") == "ok"

    def exists(self, reference: str) -> bool:
        try:
            self._verified_resource(reference)
            return True
        except FileNotFoundError:
            return False

    def get_reference(self, reference: str) -> str:
        self.parse_reference(reference)
        return reference

    def local_path(self, reference: str) -> Path:
        raise ValueError("Cloudinary assets must be materialized in a temporary directory")

    @staticmethod
    def owner_id(reference: str) -> str:
        return CloudinaryStorageProvider.parse_reference(reference)[0]

    @staticmethod
    def asset_type(reference: str) -> str:
        return CloudinaryStorageProvider.parse_reference(reference)[1]
