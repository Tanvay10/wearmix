from app.config import Settings
from app.workers import worker


def test_worker_cron_jobs_disabled(monkeypatch):
    monkeypatch.setattr(
        worker,
        "get_settings",
        lambda: Settings(worker_cron_jobs_enabled=False),
    )

    assert worker.get_cron_jobs() == []


def test_worker_cron_jobs_enabled(monkeypatch):
    monkeypatch.setattr(
        worker,
        "get_settings",
        lambda: Settings(worker_cron_jobs_enabled=True),
    )

    assert len(worker.get_cron_jobs()) == 6
