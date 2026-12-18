import threading
import time
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from app.services.background_removal import (
    RembgProvider,
    get_provider,
    initialize_provider,
)


def _settings(**overrides):
    values = dict(bg_removal_model="u2netp")
    values.update(overrides)
    return MagicMock(**values)


class TestGetProvider:
    def setup_method(self):
        import app.services.background_removal as mod

        mod._provider = None

    def test_returns_rembg_with_configured_model(self):
        with patch(
            "app.services.background_removal.get_settings", return_value=_settings()
        ):
            provider = get_provider()
        assert isinstance(provider, RembgProvider)
        assert provider.model == "u2netp"

    def test_provider_is_cached(self):
        with patch(
            "app.services.background_removal.get_settings", return_value=_settings()
        ):
            p1 = get_provider()
            p2 = get_provider()
        assert p1 is p2

    def test_concurrent_first_access_constructs_one_provider(self):
        import app.services.background_removal as mod

        mod._provider = None
        constructions = 0
        constructions_lock = threading.Lock()

        class SlowProvider:
            def __init__(self, model=None):
                nonlocal constructions
                with constructions_lock:
                    constructions += 1
                time.sleep(0.05)
                self.model = model

            def initialize(self):
                pass

        providers = []
        barrier = threading.Barrier(8)

        def fetch():
            barrier.wait()
            providers.append(get_provider())

        with (
            patch(
                "app.services.background_removal.get_settings", return_value=_settings()
            ),
            patch("app.services.background_removal.RembgProvider", SlowProvider),
        ):
            threads = [threading.Thread(target=fetch) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

        assert constructions == 1
        assert all(provider is providers[0] for provider in providers)

    def test_initialize_provider_initializes_the_singleton(self):
        import app.services.background_removal as mod

        provider = MagicMock()
        mod._provider = provider

        assert initialize_provider() is provider
        provider.initialize.assert_called_once_with()


class TestRembgProvider:
    def test_remove_calls_rembg_and_caches_session(self):
        provider = RembgProvider(model="u2netp")
        result_img = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        mock_new_session = MagicMock(return_value="fake-session")
        mock_remove = MagicMock(return_value=result_img)
        with patch.dict(
            "sys.modules",
            {"rembg": MagicMock(new_session=mock_new_session, remove=mock_remove)},
        ):
            provider.remove(Image.new("RGB", (10, 10)))
            provider.remove(Image.new("RGB", (10, 10)))
        mock_new_session.assert_called_once_with("u2netp")
        assert mock_remove.call_count == 2

    def test_initialize_creates_session_once(self):
        provider = RembgProvider(model="u2netp")
        mock_new_session = MagicMock(return_value="fake-session")
        with patch.dict("sys.modules", {"rembg": MagicMock(new_session=mock_new_session)}):
            provider.initialize()
            provider.initialize()
            assert provider._get_session() == "fake-session"
        mock_new_session.assert_called_once_with("u2netp")

    def test_concurrent_initialization_creates_only_one_session(self):
        provider = RembgProvider(model="u2netp")
        calls = 0
        calls_lock = threading.Lock()
        fake_session = object()

        def slow_new_session(model):
            nonlocal calls
            with calls_lock:
                calls += 1
            time.sleep(0.05)
            assert model == "u2netp"
            return fake_session

        sessions = []

        def init():
            provider.initialize()
            sessions.append(provider._get_session())

        with patch.dict("sys.modules", {"rembg": MagicMock(new_session=slow_new_session)}):
            threads = [threading.Thread(target=init) for _ in range(8)]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()

        assert calls == 1
        assert sessions == [fake_session] * 8

    def test_remove_failure_propagates(self):
        provider = RembgProvider(model="u2netp")
        with patch.dict(
            "sys.modules",
            {
                "rembg": MagicMock(
                    new_session=MagicMock(return_value="s"),
                    remove=MagicMock(side_effect=RuntimeError("onnx blew up")),
                )
            },
        ):
            with pytest.raises(RuntimeError, match="onnx blew up"):
                provider.remove(Image.new("RGB", (10, 10)))
