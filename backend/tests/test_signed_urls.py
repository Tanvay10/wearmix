from app.utils.signed_urls import sign_optional, verify_signature


def _parse(url: str) -> tuple[str, str, str]:
    path, query = url.removeprefix("/api/v1/images/").split("?")
    params = dict(part.split("=") for part in query.split("&"))
    return path, params["expires"], params["sig"]


class TestSignOptional:
    def test_none_returns_none(self):
        assert sign_optional(None) is None

    def test_empty_path_returns_none(self):
        assert sign_optional("") is None

    def test_path_is_signed(self):
        path, expires, sig = _parse(sign_optional("u/a_thumb.jpg"))
        assert path == "u/a_thumb.jpg"
        assert verify_signature(path, expires, sig)

    def test_fallback_used_only_when_path_missing(self):
        assert _parse(sign_optional(None, fallback="u/a.jpg"))[0] == "u/a.jpg"
        assert _parse(sign_optional("u/a_thumb.jpg", fallback="u/a.jpg"))[0] == "u/a_thumb.jpg"


def test_expired_signature_is_rejected(monkeypatch):
    import app.utils.signed_urls as signed_urls

    monkeypatch.setattr(signed_urls.time, "time", lambda: 2_000_000_000)
    assert not verify_signature("u/a.jpg", "1999999999", "0" * 32)


def test_signature_cannot_be_replayed_for_another_path_or_expiry():
    path, expires, signature = _parse(sign_optional("u/private.jpg"))
    assert verify_signature(path, expires, signature)
    assert not verify_signature("other-user/private.jpg", expires, signature)
    assert not verify_signature(path, str(int(expires) + 1), signature)


def test_cloudinary_reference_is_carried_inside_signed_url():
    from uuid import uuid4

    from app.services.storage.cloudinary_provider import CloudinaryStorageProvider

    reference = CloudinaryStorageProvider.make_reference(uuid4(), "originals", "a" * 64)
    path, expires, signature = _parse(sign_optional(reference))
    assert path.startswith("cloudinary/")
    assert verify_signature(path, expires, signature)


def test_access_logging_configuration_never_uses_query_bearing_request_target():
    import re
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    nginx = (root / "nginx" / "nginx.conf").read_text()
    backend_dockerfile = (root / "backend" / "Dockerfile").read_text()
    dev_compose = (root / "docker-compose.dev.yml").read_text()
    log_format = nginx.split("log_format main", 1)[1].split(";", 1)[0]

    assert "$uri" in log_format
    assert "$request_method" in log_format
    assert "$status" in log_format
    assert "$request_time" in log_format
    assert not re.search(r"\$request(?:_uri)?(?:\W|$)", log_format)
    assert "--no-access-log" in backend_dockerfile
    assert "--no-access-log" in dev_compose
