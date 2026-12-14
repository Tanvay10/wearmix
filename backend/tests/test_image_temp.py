from pathlib import Path

from app.services.image_temp import cleanup_stale_image_tempdirs


def test_worker_startup_cleanup_removes_abandoned_wearmix_tempdirs(monkeypatch, tmp_path):
    abandoned = tmp_path / "wearmix-image-abandoned"
    unrelated = tmp_path / "other-app-temp"
    abandoned.mkdir()
    unrelated.mkdir()
    (abandoned / "image.jpg").write_bytes(b"temporary")
    monkeypatch.setattr("app.services.image_temp.tempfile.gettempdir", lambda: str(tmp_path))

    assert cleanup_stale_image_tempdirs() == 1
    assert not abandoned.exists()
    assert unrelated.exists()
