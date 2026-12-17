import threading
import time
from unittest.mock import MagicMock, patch

import pytest

from app.services.background_removal import (
    ClearBackdropProvider,
    get_provider,
    initialize_provider,
)


def _settings(**overrides):
    values = dict(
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

    def test_returns_clearbackdrop_with_configured_settings(self):
        with patch(
            "app.services.background_removal.get_settings", return_value=_settings()
        ):
            provider = get_provider()
        assert isinstance(provider, ClearBackdropProvider)
        assert provider.api_key == "cb-test-key"
        assert provider.model == "fast"
        assert provider.timeout == 60
        assert provider.api_url == "https://clearbackdrop.com/api/v1/remove-background"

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
            patch("app.services.background_removal.ClearBackdropProvider", SlowProvider),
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
        "app.services.background_removal.RembgProvider",
        "app.services.background_removal.HttpProvider",
    ],
)
def test_other_providers_are_gone(module_path):
    import importlib

    module, _, name = module_path.rpartition(".")
    with pytest.raises(AttributeError):
        getattr(importlib.import_module(module), name)
