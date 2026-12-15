import logging
import tempfile
import uuid
from collections.abc import Mapping
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass
from datetime import datetime
from io import BytesIO
from pathlib import Path

import imagehash
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

from app.config import get_settings
from app.services import background_removal
from app.services.storage.cloudinary_provider import (
    CLOUDINARY_REFERENCE_PREFIX,
    CloudinaryStorageProvider,
)
from app.services.storage.factory import get_storage_provider
from app.services.storage.local_provider import LocalStorageProvider
from app.services.storage.protocol import StorageProvider
from app.utils.errors import Coded, CodedValueError

logger = logging.getLogger(__name__)

settings = get_settings()


@dataclass(frozen=True)
class ImageVariant:
    path_field: str
    suffix: str
    max_px: int
    quality: int

    @property
    def box(self) -> tuple[int, int]:
        return (self.max_px, self.max_px)


# Thumbnails are 400px so that ~200px cards stay sharp on retina screens.
VARIANTS = (
    ImageVariant("image_path", "", 2400, 95),
    ImageVariant("medium_path", "_medium", 800, 90),
    ImageVariant("thumbnail_path", "_thumb", 400, 88),
)
ORIGINAL = VARIANTS[0]

# A split crop gets this much room around its box (of its longer side) so a box that clips a
# sleeve or a shoe still includes it.
SPLIT_CROP_PADDING = 0.02

IMAGE_MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".heic": "image/heic",
    ".heif": "image/heif",
}
ALLOWED_EXTENSIONS = frozenset(IMAGE_MIME_TYPES)
ALLOWED_MIME_TYPES = frozenset(IMAGE_MIME_TYPES.values())


def _flatten_to_rgb(image: Image.Image) -> Image.Image:
    if image.mode in ("RGBA", "P", "LA"):
        background = Image.new("RGB", image.size, (255, 255, 255))
        if image.mode == "P":
            image = image.convert("RGBA")
        background.paste(image, mask=image.split()[-1] if image.mode == "RGBA" else None)
        return background
    if image.mode != "RGB":
        return image.convert("RGB")
    return image


def _folder_of(image_path: str) -> str:
    if image_path.startswith(CLOUDINARY_REFERENCE_PREFIX):
        return CloudinaryStorageProvider.owner_id(image_path)
    return image_path.rsplit("/", 1)[0]


def _missing_image(image_path: str) -> CodedValueError:
    logger.error("Image not found: %s", image_path)
    return CodedValueError("Image not found", code="IMAGE_FILE_MISSING")


class ImageTooLargeError(Coded, ValueError):
    code = "IMAGE_TOO_MANY_PIXELS"

    def __init__(self, pixels: int, limit_pixels: int):
        self.pixels = pixels
        self.limit_pixels = limit_pixels
        megapixels = round(pixels / 1_000_000, 1)
        limit = round(limit_pixels / 1_000_000, 1)
        super().__init__(
            f"Image is {megapixels}MP, above the {limit}MP limit",
            megapixels=megapixels,
            limit=limit,
        )


class ImageService:
    def __init__(self, storage_path: str | None = None, provider: StorageProvider | None = None):
        self.storage_path = Path(storage_path or settings.storage_path).expanduser().resolve()
        self.storage_provider = provider or get_storage_provider(storage_path)
        self.local_provider = (
            self.storage_provider
            if isinstance(self.storage_provider, LocalStorageProvider)
            else LocalStorageProvider(self.storage_path)
        )

    def _get_user_path(self, user_id: uuid.UUID) -> Path:
        user_path = self.storage_path / str(user_id)
        user_path.mkdir(parents=True, exist_ok=True)
        return user_path

    def _generate_filename(self, extension: str = ".jpg") -> str:
        """Generate a unique filename."""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        unique_id = uuid.uuid4().hex[:8]
        return f"{timestamp}_{unique_id}{extension}"

    def _convert_heic(self, image_data: bytes) -> Image.Image:
        """Convert HEIC/HEIF to PIL Image."""
        register_heif_opener()
        return Image.open(BytesIO(image_data))

    def _open_bounded(self, image_data: bytes, ext: str) -> Image.Image:
        """Open an upload without ever allocating a full-resolution buffer for it.

        Image.open parses only the header, and draft() picks a JPEG DCT scaling
        factor, so both run before any pixel decode. draft never scales below the
        requested box, so the variants generated afterwards are unaffected. It is
        a no-op for formats that cannot scale during decode, which is why the
        ceiling is checked on the post-draft size.
        """
        if ext in (".heic", ".heif"):
            image = self._convert_heic(image_data)
        else:
            image = Image.open(BytesIO(image_data))

        image.draft("RGB", ORIGINAL.box)

        pixels = image.size[0] * image.size[1]
        limit_pixels = int(settings.max_image_megapixels * 1_000_000)
        if pixels > limit_pixels:
            raise ImageTooLargeError(pixels, limit_pixels)

        return image

    def encode_variant(self, image: Image.Image, variant: ImageVariant) -> bytes:
        image = _flatten_to_rgb(image.copy())
        image.thumbnail(variant.box, Image.Resampling.LANCZOS)
        output = BytesIO()
        image.save(output, format="JPEG", quality=variant.quality, optimize=True)
        return output.getvalue()

    async def process_and_store(
        self,
        user_id: uuid.UUID,
        image_data: bytes,
        original_filename: str,
        *,
        asset_type: str = "originals",
    ) -> dict[str, str]:
        """
        Process an uploaded image and store all sizes.

        Returns the relative path of each variant plus the pHash:
        {
            "image_path": "user_id/20240116_123456_abc123.jpg",
            "medium_path": "user_id/20240116_123456_abc123_medium.jpg",
            "thumbnail_path": "user_id/20240116_123456_abc123_thumb.jpg",
            "image_hash": "c3d4...",
        }
        """
        # Validate file extension
        ext = Path(original_filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise CodedValueError(f"Unsupported file type: {ext}", code="UNSUPPORTED_IMAGE_TYPE")

        image = self._open_bounded(image_data, ext)

        # iPhones (and some Android cameras) store a raw sensor image plus an EXIF
        # orientation tag instead of rotating pixels, so portrait photos must be
        # transposed here or they end up sideways in storage and in AI tagging.
        image = ImageOps.exif_transpose(image)

        if isinstance(self.storage_provider, LocalStorageProvider):
            self._get_user_path(user_id)
        import asyncio

        paths: dict[str, str] = await asyncio.to_thread(
            self._write_variants,
            image,
            str(user_id),
            asset_type=asset_type,
            user_id=user_id,
        )
        paths["image_hash"] = self._phash_of(image)
        return paths

    def crop_to_jpeg(
        self, image_path: str, left: float, top: float, width: float, height: float
    ) -> bytes:
        """Cut a box (fractions 0-1 of the stored photo) out of it as full-quality JPEG bytes.

        Stored photos are already upright, so a box drawn on one lines up with the pixels.
        """
        if not self.exists(image_path):
            raise _missing_image(image_path)
        image = _flatten_to_rgb(Image.open(BytesIO(self.read_bytes(image_path))))
        try:
            full_w, full_h = image.size
            x0, y0 = left * full_w, top * full_h
            x1, y1 = x0 + width * full_w, y0 + height * full_h
            pad = SPLIT_CROP_PADDING * max(x1 - x0, y1 - y0)
            box = (
                max(int(x0 - pad), 0),
                max(int(y0 - pad), 0),
                min(int(x1 + pad) + 1, full_w),
                min(int(y1 + pad) + 1, full_h),
            )
            if box[2] - box[0] < 1 or box[3] - box[1] < 1:
                raise CodedValueError("The box is outside the photo", code="BOX_OUTSIDE_PHOTO")
            output = BytesIO()
            image.crop(box).save(output, format="JPEG", quality=VARIANTS[0].quality, optimize=True)
            return output.getvalue()
        finally:
            image.close()

    def open_rgb(self, image_path: str) -> Image.Image:
        """The stored photo as an upright RGB image (segmentation input)."""
        return ImageOps.exif_transpose(self._open_reference(image_path)).convert("RGB")

    def store_garment_asset(
        self, user_id: uuid.UUID, data: bytes, *, filename: str, asset_type: str = "garments"
    ) -> str:
        """Store one derived garment asset (crop JPEG or transparent cutout WebP)."""
        folder = str(user_id)
        return self.storage_provider.save_bytes(
            data,
            user_id=user_id,
            asset_type=asset_type,
            filename=filename,
            local_reference=f"{folder}/{filename}",
        )

    def get_image_path(self, relative_path: str) -> Path:
        """Resolve an existing local reference; remote refs must use local_copy()."""
        return self.local_provider.local_path(relative_path)

    def read_bytes(self, reference: str) -> bytes:
        return self._provider_for(reference).read_bytes(reference)

    async def read_bytes_async(self, reference: str) -> bytes:
        import asyncio

        return await asyncio.to_thread(self.read_bytes, reference)

    def exists(self, reference: str) -> bool:
        try:
            return self._provider_for(reference).exists(reference)
        except (ValueError, FileNotFoundError):
            return False

    @contextmanager
    def local_copy(self, reference: str):
        """Yield a filesystem path and always remove Cloudinary materialization afterwards."""
        provider = self._provider_for(reference)
        if isinstance(provider, LocalStorageProvider):
            path = provider.local_path(reference)
            if not path.is_file():
                raise FileNotFoundError(path)
            yield path
            return
        ext = Path(reference.rsplit("/", 1)[-1]).suffix.lower() or ".jpg"
        with tempfile.TemporaryDirectory(prefix="wearmix-image-") as temporary_directory:
            path = Path(temporary_directory) / f"image{ext}"
            path.write_bytes(provider.read_bytes(reference))
            yield path

    @asynccontextmanager
    async def local_copy_async(self, reference: str):
        import asyncio

        provider = self._provider_for(reference)
        if isinstance(provider, LocalStorageProvider):
            path = provider.local_path(reference)
            if not path.is_file():
                raise FileNotFoundError(path)
            yield path
            return
        ext = Path(reference.rsplit("/", 1)[-1]).suffix.lower() or ".jpg"
        with tempfile.TemporaryDirectory(prefix="wearmix-image-") as temporary_directory:
            path = Path(temporary_directory) / f"image{ext}"
            image_data = await asyncio.to_thread(provider.read_bytes, reference)
            await asyncio.to_thread(path.write_bytes, image_data)
            yield path

    def _provider_for(self, reference: str) -> StorageProvider:
        if reference.startswith(CLOUDINARY_REFERENCE_PREFIX):
            if getattr(self.storage_provider, "name", None) == "cloudinary":
                return self.storage_provider
            return CloudinaryStorageProvider()
        return self.local_provider

    def delete_superseded(
        self, old: Mapping[str, str | None], new: Mapping[str, str | None]
    ) -> None:
        """Delete the files of the columns `new` rewrites that `new` no longer names.

        Columns `new` leaves out (a rotate keeps the backup) are untouched. Call it
        only after `new` is committed, so a failed commit never leaves a row
        pointing at a deleted file.
        """
        # Written columns may include non-path values (e.g. extraction metadata);
        # only strings can name files to keep/delete.
        kept = {path for path in new.values() if isinstance(path, str) and path}
        self.delete_images(
            {
                key: old[key]
                for key in new
                if key in old and isinstance(old[key], str) and old[key] not in kept
            }
        )

    def delete_images(self, paths: Mapping[str, str | None]) -> None:
        """Delete all image files for an item."""
        for path in paths.values():
            if path:
                try:
                    self._provider_for(path).delete(path)
                except Exception:
                    logger.exception("Failed to delete stored image")

    def validate_image(self, image_data: bytes, content_type: str) -> bool:
        """Validate image data and content type."""
        # Check content type
        if content_type not in ALLOWED_MIME_TYPES:
            return False

        # Check file size (max 20MB)
        if len(image_data) > 20 * 1024 * 1024:
            return False

        # Try to open as image
        try:
            if content_type in ("image/heic", "image/heif"):
                self._convert_heic(image_data)
            else:
                Image.open(BytesIO(image_data))
            return True
        except Exception:
            return False

    def compute_phash(self, image_data: bytes, original_filename: str) -> str:
        """
        Compute perceptual hash (pHash) for an image.

        Returns a 16-character hex string representing the 64-bit hash.
        """
        image = self._open_bounded(image_data, Path(original_filename).suffix.lower())
        return self._phash_of(ImageOps.exif_transpose(image))

    def _phash_of(self, image: Image.Image) -> str:
        if image.mode != "RGB":
            image = image.convert("RGB")
        return str(imagehash.phash(image))

    def compute_phash_from_path(self, image_path: Path) -> str:
        """Compute pHash from a file path."""
        image = Image.open(image_path)
        if image.mode != "RGB":
            image = image.convert("RGB")
        phash = imagehash.phash(image)
        return str(phash)

    @staticmethod
    def hash_distance(hash1: str, hash2: str) -> int:
        """
        Compute Hamming distance between two hashes.

        Lower distance = more similar images.
        Distance 0 = identical/near-identical images.
        Distance < 10 = very similar images.
        """
        h1 = imagehash.hex_to_hash(hash1)
        h2 = imagehash.hex_to_hash(hash2)
        return h1 - h2

    @staticmethod
    def is_duplicate(hash1: str, hash2: str, threshold: int = 8) -> bool:
        """
        Check if two images are duplicates based on hash distance.

        Default threshold of 8 catches near-identical images while allowing
        for minor differences in lighting/compression.
        """
        return ImageService.hash_distance(hash1, hash2) <= threshold

    def _write_variants(
        self,
        image: Image.Image,
        folder: str,
        *,
        asset_type: str = "originals",
        user_id: uuid.UUID | str | None = None,
    ) -> dict[str, str]:
        # Every rewrite gets a fresh base name, because clients cache images by URL.
        base_name = self._generate_filename(".jpg").rsplit(".", 1)[0]
        paths = {}
        try:
            for variant in VARIANTS:
                filename = f"{base_name}{variant.suffix}.jpg"
                local_reference = f"{folder}/{filename}"
                variant_type = asset_type if variant.path_field == "image_path" else "thumbnails"
                paths[variant.path_field] = self.storage_provider.save_bytes(
                    self.encode_variant(image, variant),
                    user_id=user_id or folder,
                    asset_type=variant_type,
                    filename=filename,
                    local_reference=local_reference,
                )
            return paths
        except Exception:
            self.delete_images(paths)
            raise

    def _open_reference(self, image_path: str) -> Image.Image:
        try:
            image = Image.open(BytesIO(self.read_bytes(image_path)))
            image.load()
            return image
        except FileNotFoundError:
            raise _missing_image(image_path)

    def remove_background(
        self,
        image_path: str,
        backup_path: str | None = None,
        bg_color: tuple[int, int, int] = (255, 255, 255),
    ) -> dict[str, str]:
        """Write the cut-out photo under new names and return its columns.

        The first removal keeps the untouched photo as the backup, so a later
        removal never replaces the true original with a processed one.
        """
        image = self._open_reference(image_path).convert("RGB")
        result = background_removal.get_provider().remove(image)

        background = Image.new("RGBA", result.size, (*bg_color, 255))
        background.paste(result, mask=result.split()[3])

        asset_type = (
            CloudinaryStorageProvider.asset_type(image_path)
            if image_path.startswith(CLOUDINARY_REFERENCE_PREFIX)
            else "originals"
        )
        user_id = _folder_of(image_path)
        paths = self._write_variants(
            background.convert("RGB"), user_id, asset_type=asset_type, user_id=user_id
        )
        paths["original_image_path"] = backup_path or image_path
        return paths

    def restore_original(self, backup_path: str) -> dict[str, str]:
        if not self.exists(backup_path):
            raise CodedValueError(f"Backup not found: {backup_path}", code="ORIGINAL_IMAGE_MISSING")

        image = self._open_reference(backup_path).convert("RGB")
        asset_type = (
            CloudinaryStorageProvider.asset_type(backup_path)
            if backup_path.startswith(CLOUDINARY_REFERENCE_PREFIX)
            else "originals"
        )
        folder = _folder_of(backup_path)
        return self._write_variants(image, folder, asset_type=asset_type, user_id=folder)

    def rotate_image(self, image_path: str, direction: str = "cw") -> dict[str, str]:
        """Rotate 90 degrees ("cw" or "ccw") and write every size under new names."""
        angle = -90 if direction == "cw" else 90
        image = _flatten_to_rgb(self._open_reference(image_path))
        asset_type = (
            CloudinaryStorageProvider.asset_type(image_path)
            if image_path.startswith(CLOUDINARY_REFERENCE_PREFIX)
            else "originals"
        )
        folder = _folder_of(image_path)
        return self._write_variants(
            image.rotate(angle, expand=True), folder, asset_type=asset_type, user_id=folder
        )
