from io import BytesIO
from uuid import uuid4

import pytest
from PIL import Image

from app.services.image_service import ImageService
from app.services.storage import cloudinary_provider as cloud_module
from app.services.storage.cloudinary_provider import CloudinaryStorageProvider
from app.services.storage.local_provider import LocalStorageProvider


class MemoryCloudinary:
    name = "cloudinary"

    def __init__(self):
        self.objects: dict[str, bytes] = {}

    def save_bytes(self, data, *, user_id, asset_type, filename, **kwargs):
        ref = CloudinaryStorageProvider.make_reference(user_id, asset_type, uuid4().hex)
        self.objects[ref] = data
        return ref

    def read_bytes(self, reference):
        return self.objects[reference]

    def delete(self, reference):
        return self.objects.pop(reference, None) is not None

    def exists(self, reference):
        return reference in self.objects

    def get_reference(self, reference):
        return reference

    def local_path(self, reference):
        raise ValueError("remote")


def _image_bytes() -> bytes:
    out = BytesIO()
    Image.new("RGB", (160, 240), (120, 60, 40)).save(out, format="JPEG")
    return out.getvalue()


def test_local_provider_round_trip_delete_and_path_traversal(tmp_path):
    provider = LocalStorageProvider(tmp_path)
    user_id = uuid4()
    ref = provider.save_bytes(
        b"image", user_id=user_id, asset_type="originals", filename="coat.jpg"
    )
    assert provider.exists(ref)
    assert provider.read_bytes(ref) == b"image"
    assert provider.delete(ref)
    assert not provider.exists(ref)
    with pytest.raises(ValueError):
        provider.read_bytes("../outside.jpg")


@pytest.mark.asyncio
async def test_local_references_remain_readable_when_cloudinary_is_selected(tmp_path):
    local = LocalStorageProvider(tmp_path)
    user_id = uuid4()
    ref = local.save_bytes(
        _image_bytes(), user_id=user_id, asset_type="originals", filename="legacy.jpg"
    )
    service = ImageService(str(tmp_path), provider=MemoryCloudinary())
    assert service.read_bytes(ref).startswith(b"\xff\xd8")
    async with service.local_copy_async(ref) as local_path:
        assert local_path.exists()


@pytest.mark.asyncio
async def test_image_service_processes_and_cleans_remote_materialization(tmp_path):
    provider = MemoryCloudinary()
    service = ImageService(str(tmp_path), provider=provider)
    user_id = uuid4()
    variants = await service.process_and_store(
        user_id, _image_bytes(), "look.jpg", asset_type="tryons"
    )
    remote = variants["image_path"]
    assert remote.startswith(f"cloudinary://{user_id}/tryons/")
    assert service.read_bytes(remote).startswith(b"\xff\xd8")
    with service.local_copy(remote) as local_path:
        assert local_path.exists()
        assert Image.open(local_path).size == (160, 240)
        temporary_path = local_path
    assert not temporary_path.exists()

    cropped = service.crop_to_jpeg(remote, 0.1, 0.1, 0.7, 0.6)
    assert Image.open(BytesIO(cropped)).width > 0
    rotated = service.rotate_image(remote)
    assert rotated["image_path"].startswith(f"cloudinary://{user_id}/tryons/")
    service.delete_images(variants)
    assert not provider.exists(remote)


def test_remote_temporary_file_is_removed_when_processing_raises(tmp_path):
    provider = MemoryCloudinary()
    service = ImageService(str(tmp_path), provider=provider)
    user_id = uuid4()
    reference = provider.save_bytes(
        _image_bytes(), user_id=user_id, asset_type="originals", filename="photo.jpg"
    )
    with pytest.raises(RuntimeError):
        with service.local_copy(reference) as local_path:
            assert local_path.exists()
            temporary_path = local_path
            raise RuntimeError("simulated image processor failure")
    assert not temporary_path.exists()


def test_background_removal_uploads_new_remote_variants(tmp_path, monkeypatch):
    provider = MemoryCloudinary()
    service = ImageService(str(tmp_path), provider=provider)
    user_id = uuid4()
    source = provider.save_bytes(
        _image_bytes(), user_id=user_id, asset_type="originals", filename="look.jpg"
    )

    class Removal:
        def remove(self, _image):
            return Image.new("RGBA", (160, 240), (20, 30, 40, 128))

    monkeypatch.setattr("app.services.image_service.background_removal.get_provider", lambda: Removal())
    paths = service.remove_background(source)
    assert paths["image_path"].startswith(f"cloudinary://{user_id}/originals/")
    assert provider.exists(paths["image_path"])
    assert paths["original_image_path"] == source


def test_cloudinary_reference_is_owner_and_category_scoped():
    user_id = uuid4()
    ref = CloudinaryStorageProvider.make_reference(user_id, "garments", "a" * 64)
    assert CloudinaryStorageProvider.parse_reference(ref) == (
        str(user_id),
        "garments",
        "a" * 64,
    )
    with pytest.raises(ValueError):
        CloudinaryStorageProvider.parse_reference(
            f"cloudinary://{uuid4()}/garments/../../private"
        )


def test_cloudinary_provider_upload_read_verify_and_delete(monkeypatch):
    user_id = uuid4()
    provider = CloudinaryStorageProvider.__new__(CloudinaryStorageProvider)
    provider.cloud_name = "test-cloud"
    provider.api_key = "test-key"
    provider.api_secret = "test-secret"
    provider.max_upload_bytes = provider.max_download_bytes = 1024
    folder = f"wearmix/users/{user_id}/originals"
    uploaded = {}
    destroyed = []
    monkeypatch.setattr(provider, "_configure", lambda: None)

    def upload(data, **kwargs):
        uploaded.update(kwargs)
        return {
            "type": "authenticated",
            "public_id": kwargs["public_id"],
            "asset_folder": folder,
        }

    monkeypatch.setattr(cloud_module.cloudinary.uploader, "upload", upload)
    monkeypatch.setattr(
        cloud_module.cloudinary.api,
        "resource",
        lambda *args, **kwargs: {
            "type": "authenticated",
            "asset_folder": folder,
            "format": "jpg",
        },
    )
    monkeypatch.setattr(
        cloud_module.cloudinary.uploader,
        "destroy",
        lambda *args, **kwargs: destroyed.append(args[0]) or {"result": "ok"},
    )
    monkeypatch.setattr(cloud_module, "private_download_url", lambda *args, **kwargs: "signed")

    class Response:
        headers = {"content-length": "5"}

        def raise_for_status(self):
            pass

        def iter_bytes(self):
            yield b"photo"

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

    class Client:
        def __init__(self, **_kwargs):
            pass

        def stream(self, *_args, **_kwargs):
            return Response()

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            pass

    monkeypatch.setattr(cloud_module.httpx, "Client", Client)
    ref = provider.save_bytes(
        b"photo", user_id=user_id, asset_type="originals", filename="photo.jpg"
    )
    assert uploaded["type"] == "authenticated"
    assert uploaded["asset_folder"] == folder
    assert provider.exists(ref)
    assert provider.read_bytes(ref) == b"photo"
    assert provider.delete(ref)
    assert destroyed == [CloudinaryStorageProvider.parse_reference(ref)[2]]


def test_cloudinary_provider_rejects_wrong_owner_folder_before_delete(monkeypatch):
    user_id = uuid4()
    provider = CloudinaryStorageProvider.__new__(CloudinaryStorageProvider)
    provider.cloud_name = "test-cloud"
    provider.api_key = "test-key"
    provider.api_secret = "test-secret"
    ref = CloudinaryStorageProvider.make_reference(user_id, "originals", "a" * 32)
    destroyed = []
    monkeypatch.setattr(provider, "_configure", lambda: None)
    monkeypatch.setattr(
        cloud_module.cloudinary.api,
        "resource",
        lambda *args, **kwargs: {
            "type": "authenticated",
            "asset_folder": f"wearmix/users/{uuid4()}/originals",
        },
    )
    monkeypatch.setattr(
        cloud_module.cloudinary.uploader,
        "destroy",
        lambda *args, **kwargs: destroyed.append(args[0]) or {"result": "ok"},
    )

    with pytest.raises(PermissionError):
        provider.delete(ref)
    assert destroyed == []


def test_cloudinary_healthcheck_uses_bounded_authenticated_ping(monkeypatch):
    provider = CloudinaryStorageProvider.__new__(CloudinaryStorageProvider)
    provider.cloud_name = "test-cloud"
    provider.api_key = "test-key"
    provider.api_secret = "test-secret"
    captured = {}

    class Response:
        def raise_for_status(self):
            pass

    def get(url, **kwargs):
        captured.update(url=url, **kwargs)
        return Response()

    monkeypatch.setattr(cloud_module.httpx, "get", get)
    provider.healthcheck()
    assert captured["url"].endswith("/test-cloud/ping")
    assert captured["auth"] == ("test-key", "test-secret")
    assert captured["timeout"].connect == 1.5
    assert captured["timeout"].read == 3.0
