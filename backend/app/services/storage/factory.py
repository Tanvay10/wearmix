from app.config import get_settings
from app.services.storage.cloudinary_provider import CloudinaryStorageProvider
from app.services.storage.local_provider import LocalStorageProvider
from app.services.storage.protocol import StorageProvider


def get_storage_provider(storage_path: str | None = None) -> StorageProvider:
    settings = get_settings()
    if settings.image_storage_provider == "cloudinary":
        return CloudinaryStorageProvider()
    if settings.image_storage_provider == "local":
        return LocalStorageProvider(storage_path or settings.storage_path)
    raise ValueError(f"Unsupported IMAGE_STORAGE_PROVIDER: {settings.image_storage_provider}")
