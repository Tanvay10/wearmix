import threading
import time
from unittest.mock import MagicMock, patch

import pytest

from app.services.background_removal import (
    ClearBackdropProvider,
    RembgProvider,
    get_provider,
    initialize_provider,
)


def _settings(**overrides):
    values = dict(
        background_removal_provider="rembg",
        bg_removal_model="u2net",
        clearbackdrop_api_key="cb-test-key",
        clearbackdrop_model="fast",
        clearbackdrop_timeout=60,
        clearbackdrop_api_url="https://clearbackdrop.com/api/v1/remove-background",
    )
    values.update(overrides)
    return MagicMock(**values)


class TestGetProvider:
    def setup_method(self):
        import app.services.background_removal as mod

        mod._provider = None

    def test_returns_rembg_by_default(self):
        with patch(
            "app.services.background_removal.get_settings", return_value=_settings()
        ):
            provider = get_provider()
        assert isinstance(provider, RembgProvider)
        assert provider.model == "u2net"

    def test_returns_clearbackdrop_when_configured(self):
        with patch(
            "app.services.background_removal.get_settings",
            return_value=_settings(background_removal_provider="clearbackdrop"),
        ):
            provider = get_provider()
        assert isinstance(provider, ClearBackdropProvider)
        assert provider.api_key == "cb-test-key"
        assert provider.model == "fast"
        assert provider.timeout == 60
        assert provider.api_url == "https://clearbackdrop.com/api/v1/remove-background"

    def test_unknown_provider_raises_instead_of_switching(self):
        with (
            patch(
                "app.services.background_removal.get_settings",
                return_value=_settings(background_removal_provider="magic"),
            ),
            pytest.raises(ValueError, match="BACKGROUND_REMOVAL_PROVIDER"),
        ):
            get_provider()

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
            def __init__(self, **kwargs):
                nonlocal constructions
                with constructions_lock:
                    constructions += 1
                time.sleep(0.05)
                self.kwargs = kwargs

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


@pytest.mark.parametrize(
    "module_path",
    [
        "app.services.background_removal.HttpProvider",
    ],
)
def test_other_providers_are_gone(module_path):
    import importlib

    module, _, name = module_path.rpartition(".")
    with pytest.raises(AttributeError):
        getattr(importlib.import_module(module), name)


class TestRembgProvider:
    def test_remove_calls_rembg_and_caches_session(self):
        from PIL import Image

        provider = RembgProvider(model="u2net")
        result_img = Image.new("RGBA", (10, 10), (0, 0, 0, 0))
        mock_new_session = MagicMock(return_value="fake-session")
        mock_remove = MagicMock(return_value=result_img)
        with patch.dict(
            "sys.modules",
            {"rembg": MagicMock(new_session=mock_new_session, remove=mock_remove)},
        ):
            provider.remove(Image.new("RGB", (10, 10)))
            provider.remove(Image.new("RGB", (10, 10)))
        mock_new_session.assert_called_once_with("u2net")
        assert mock_remove.call_count == 2

    def test_initialize_creates_session_once(self):
        provider = RembgProvider(model="u2net")
        mock_new_session = MagicMock(return_value="fake-session")
        with patch.dict("sys.modules", {"rembg": MagicMock(new_session=mock_new_session)}):
            provider.initialize()
            provider.initialize()
            assert provider._get_session() == "fake-session"
        mock_new_session.assert_called_once_with("u2net")

    def test_concurrent_initialization_creates_only_one_session(self):
        provider = RembgProvider(model="u2net")
        calls = 0
        calls_lock = threading.Lock()
        fake_session = object()

        def slow_new_session(model):
            nonlocal calls
            with calls_lock:
                calls += 1
            time.sleep(0.05)
            assert model == "u2net"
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

    def test_remove_failure_propagates_without_provider_switch(self):
        from PIL import Image

        provider = RembgProvider(model="u2net")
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
