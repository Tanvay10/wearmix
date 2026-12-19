"""Unknown provider env values degrade instead of crashing the app."""

from app.config import Settings


def test_unknown_garment_detector_provider_falls_back():
    assert Settings(garment_detector_provider="ollama").garment_detector_provider == "gemini"


def test_known_garment_detector_providers_kept():
    for value in ("gemini", "local", "rfdetr", "disabled"):
        assert Settings(garment_detector_provider=value).garment_detector_provider == value


def test_case_and_whitespace_normalized():
    assert Settings(garment_detector_provider=" LOCAL ").garment_detector_provider == "local"
