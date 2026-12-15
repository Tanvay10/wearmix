from io import BytesIO

from PIL import Image

from app.config import Settings
from app.services.local_image_features import cosine_similarity, dominant_colors


def test_private_photo_requires_explicit_paid_tier_confirmation():
    settings = Settings(
        _env_file=None,
        gemini_api_key="configured-in-test",
        gemini_paid_tier_confirmed=False,
    )
    assert not settings.effective_gemini_enabled

    paid = Settings(
        _env_file=None,
        gemini_api_key="configured-in-test",
        gemini_paid_tier_confirmed=True,
    )
    assert paid.effective_gemini_enabled


def test_local_color_extraction_and_similarity_are_deterministic():
    buffer = BytesIO()
    Image.new("RGB", (48, 72), (20, 45, 95)).save(buffer, format="JPEG")
    colors = dominant_colors(buffer.getvalue())
    assert colors and colors[0] in {"navy", "blue"}
    assert cosine_similarity([1.0, 0.0], [0.8, 0.6]) == 0.8
    assert cosine_similarity([1.0], [1.0, 0.0]) == 0.0
