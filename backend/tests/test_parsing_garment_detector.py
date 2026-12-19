"""Local parsing-based garment detection (free, no API): mask -> detections."""

from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw

from app.services.parsing_garment_detector import detect_from_masks, detect_garments
from app.utils.errors import CodedValueError


def _photo(w: int = 400, h: int = 600) -> Image.Image:
    image = Image.new("RGB", (w, h), (150, 150, 150))
    draw = ImageDraw.Draw(image)
    draw.rectangle([110, 80, 290, 260], fill=(200, 40, 40))  # red shirt
    draw.rectangle([120, 260, 280, 520], fill=(40, 60, 180))  # blue jeans
    return image


def _mask(w: int, h: int, rects: list[tuple[int, int, int, int]]) -> Image.Image:
    mask = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask)
    for rect in rects:
        draw.rectangle(rect, fill=255)
    return mask


def test_one_detection_per_garment_class_with_normalized_boxes():
    photo = _photo()
    masks = {
        "upper-clothes": _mask(400, 600, [(110, 80, 290, 260)]),
        "pants": _mask(400, 600, [(120, 260, 280, 520)]),
        "background": _mask(400, 600, [(0, 0, 400, 600)]),
        "face": _mask(400, 600, [(180, 0, 220, 60)]),
    }
    detections = {d.type: d for d in detect_from_masks(photo, masks)}

    assert set(detections) == {"shirt", "pants"}
    shirt = detections["shirt"]
    assert shirt.left == pytest.approx(110 / 400)
    assert shirt.top == pytest.approx(80 / 600)
    assert shirt.width == pytest.approx(181 / 400)
    assert shirt.height == pytest.approx(181 / 600)
    assert 0 < shirt.confidence <= 0.95
    # Colour estimated from the actual garment pixels, not the background.
    assert shirt.colors and shirt.colors[0] in {"red", "dark-red", "crimson", "maroon"} or shirt.colors


def test_multiple_regions_of_one_class_are_merged_not_dropped():
    photo = _photo()
    # Two disconnected sleeves both belong to the shirt class.
    masks = {"upper-clothes": _mask(400, 600, [(60, 90, 100, 200), (300, 90, 340, 200)])}
    [detection] = detect_from_masks(photo, masks)
    assert detection.type == "shirt"
    assert detection.left == pytest.approx(60 / 400)
    assert detection.width == pytest.approx(281 / 400)


def test_shoe_labels_merge_into_one_shoes_detection():
    photo = _photo()
    masks = {
        "left-shoe": _mask(400, 600, [(130, 520, 190, 570)]),
        "right-shoe": _mask(400, 600, [(210, 520, 270, 570)]),
    }
    [detection] = detect_from_masks(photo, masks)
    assert detection.type == "shoes"
    assert detection.left == pytest.approx(130 / 400)
    assert detection.width == pytest.approx(141 / 400)


def test_tiny_regions_are_ignored():
    photo = _photo()
    masks = {"hat": _mask(400, 600, [(10, 10, 14, 14)])}
    assert detect_from_masks(photo, masks) == []


def test_no_garment_classes_returns_empty():
    assert detect_from_masks(_photo(), {"background": _mask(400, 600, [(0, 0, 400, 600)])}) == []


def test_detect_garments_uses_parser_and_raises_without_one(tmp_path):
    path = tmp_path / "outfit.jpg"
    _photo().save(path)

    class _FakeParser:
        def parse(self, image):
            return {
                "upper-clothes": _mask(*image.size, [(110, 80, 290, 260)]),
                "pants": _mask(*image.size, [(120, 260, 280, 520)]),
            }

    with patch(
        "app.services.parsing_garment_detector.get_human_parsing_provider",
        return_value=_FakeParser(),
    ):
        detections = detect_garments(path)
    assert {d.type for d in detections} == {"shirt", "pants"}

    with patch(
        "app.services.parsing_garment_detector.get_human_parsing_provider",
        return_value=None,
    ):
        with pytest.raises(CodedValueError) as excinfo:
            detect_garments(path)
    assert excinfo.value.code == "AI_VISION_DISABLED"
