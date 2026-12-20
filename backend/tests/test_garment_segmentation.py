"""Garment cutout segmentation: polygon + local-model refine, validation, fallback."""

from PIL import Image, ImageDraw, ImageFilter
import pytest

from app.services.garment_detector import parse_detection
from app.services.garment_segmentation import GarmentSegmenter, compose_preview


def _photo() -> Image.Image:
    """A person-ish block on a grey background wearing a red shirt over blue jeans."""
    image = Image.new("RGB", (400, 600), (150, 150, 150))
    draw = ImageDraw.Draw(image)
    draw.rectangle([150, 250, 250, 300], fill=(210, 170, 140))  # neck/skin band
    draw.rectangle([110, 80, 290, 260], fill=(200, 40, 40))  # red shirt
    draw.rectangle([120, 260, 280, 520], fill=(40, 60, 180))  # blue jeans
    return image


class _PersonProvider:
    provider_name = "rembg"

    """Pretend hosted provider: alpha is one garment-shaped block inside the crop."""

    def remove(self, image):
        w, h = image.size
        mask = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(mask)
        draw.rectangle([int(w * 0.18), int(h * 0.12), int(w * 0.82), int(h * 0.9)], fill=255)
        out = image.convert("RGBA")
        out.putalpha(mask)
        return out


class _BrokenProvider:
    def remove(self, image):
        raise RuntimeError("model unavailable")


def test_polygon_is_refined_by_provider_and_background_removed():
    segmenter = GarmentSegmenter(bg_provider=_PersonProvider())
    polygon = [(0.28, 0.14), (0.72, 0.14), (0.72, 0.43), (0.28, 0.43)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon, confidence=0.9
    )

    assert result.method == "polygon_rembg"
    assert not result.needs_review
    w, h = result.cutout.size
    assert result.cutout.getpixel((w // 2, h // 2))[3] > 250
    assert result.cutout.getpixel((w // 2, h // 2))[:3] == (200, 40, 40)
    assert result.cutout.getpixel((2, 2))[3] < 200  # garment edge is feathered, not a hard block
    assert result.preview.size == (1024, 1024)
    assert result.preview.convert("RGB").getpixel((0, 0)) == (255, 255, 255)


def test_without_polygon_the_provider_alpha_is_the_mask():
    segmenter = GarmentSegmenter(bg_provider=_PersonProvider())
    result = segmenter.extract(_photo(), left=0.27, top=0.13, width=0.46, height=0.31)

    assert result.method == "rembg"
    w, h = result.cutout.size
    assert result.cutout.getpixel((w // 2, h // 2))[3] > 250


def test_without_polygon_or_model_falls_back_to_flagged_crop():
    segmenter = GarmentSegmenter(bg_provider=_BrokenProvider())
    result = segmenter.extract(_photo(), left=0.27, top=0.13, width=0.46, height=0.31)

    assert result.method == "crop_fallback"
    assert result.needs_review
    assert "mask_unavailable" in result.warnings


def test_low_confidence_is_flagged_for_review():
    segmenter = GarmentSegmenter(bg_provider=_PersonProvider())
    polygon = [(0.28, 0.14), (0.72, 0.14), (0.72, 0.43), (0.28, 0.43)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon, confidence=0.2
    )

    assert result.needs_review
    assert "low_detection_confidence" in result.warnings
    assert result.quality <= 0.49


def test_preview_preserves_aspect_ratio_without_stretching():
    tall = Image.new("RGBA", (100, 400), (40, 60, 180, 255))
    preview = compose_preview(tall)
    assert preview.size == (1024, 1024)
    # Center column is garment blue; corners stay white (no stretching to canvas).
    assert preview.getpixel((512, 512)) == (40, 60, 180)
    assert preview.getpixel((0, 0)) == (255, 255, 255)
    # The garment is centred at full size (thumbnail never upscales small inputs).
    assert preview.getpixel((512, 320)) == (40, 60, 180)


def test_parser_reads_polygon_and_metadata_and_rejects_bogus_outline():
    reply = (
        '{"garments": [{"type": "shirt", "subtype": "button-down", "colors": ["red"],'
        ' "pattern": "solid", "material": "cotton", "style": ["casual"], "confidence": 0.9,'
        ' "box": {"left": 27, "top": 13, "right": 73, "bottom": 44},'
        ' "polygon": [[28, 14], [72, 14], [72, 43], [28, 43]]},'
        ' {"type": "shoes", "colors": ["black"], "confidence": 0.8,'
        ' "box": {"left": 30, "top": 80, "right": 45, "bottom": 95},'
        ' "polygon": [[1, 1], [2, 1], [2, 2], [1, 2]]}]}'
    )
    garments = parse_detection(reply)

    assert len(garments) == 2
    shirt, shoes = garments
    assert shirt.subtype == "button-down"
    assert shirt.pattern == "solid"
    assert shirt.material == "cotton"
    assert shirt.style == ("casual",)
    assert len(shirt.polygon) == 4
    assert shirt.polygon[0] == (0.28, 0.14)
    # The shoe outline covers ~nothing next to its box, so it is discarded.
    assert shoes.polygon == ()


def test_parser_accepts_xmin_ymax_box_spelling():
    reply = (
        '{"garments": [{"type": "shirt", "colors": ["white"], "confidence": 0.9,'
        ' "box": {"left": 10, "top": 20, "xmin": 40, "ymax": 60}}]}'
    )
    garments = parse_detection(reply)
    assert len(garments) == 1
    g = garments[0]
    assert (g.left, g.top, g.width, g.height) == pytest.approx((0.1, 0.2, 0.3, 0.4))


def test_parser_salvages_complete_garments_from_truncated_reply():
    reply = (
        '{"garments": [{"type": "shirt", "colors": ["blue"], "confidence": 0.9,'
        ' "box": {"left": 10, "top": 10, "right": 40, "bottom": 50}},'
        ' {"type": "pants", "colors": ["navy"], "confidence": 0.8,'
        ' "box": {"left": 20, "top": 55, "right": 45, "bottom": 95}},'
        ' {"type": "shoes", "colors": ["black"], "confid'
    )
    garments = parse_detection(reply)
    assert [g.type for g in garments] == ["shirt", "pants"]


def test_robust_bbox_ignores_stray_alpha_specks():
    from app.services.garment_segmentation import _robust_bbox

    mask = Image.new("L", (400, 400), 0)
    # Main garment block.
    for y in range(150, 250):
        for x in range(150, 250):
            mask.putpixel((x, y), 255)
    # Stray specks far away (provider noise) — getbbox would span nearly all.
    mask.putpixel((5, 5), 255)
    mask.putpixel((390, 390), 255)
    mask.putpixel((390, 10), 255)

    bbox = _robust_bbox(mask)
    assert bbox is not None
    left, top, right, bottom = bbox
    # Trimmed to the garment block (+1% safety padding), not the specks.
    assert 130 <= left <= 150
    assert 130 <= top <= 150
    assert 250 <= right <= 270
    assert 250 <= bottom <= 270


def test_normalize_product_image_is_deterministic_square_white():
    from app.services.garment_segmentation import normalize_product_image

    cutout = Image.new("RGBA", (300, 100), (10, 20, 30, 255))
    out = normalize_product_image(cutout)
    assert out.size == (1024, 1024)
    assert out.mode == "RGB"
    assert out.getpixel((0, 0)) == (255, 255, 255)
    # Wide garment: full width at 94% fit, vertically centred.
    assert out.getpixel((512, 512)) == (10, 20, 30)
    again = normalize_product_image(cutout)
    assert list(out.getdata()) == list(again.getdata())


class _RectProvider:
    provider_name = "rembg"

    """Alpha is a fixed inset rectangle of the crop (the garment)."""

    def remove(self, image):
        w, h = image.size
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rectangle([int(w * 0.1), int(h * 0.1), int(w * 0.9), int(h * 0.9)], fill=255)
        out = image.convert("RGBA")
        out.putalpha(mask)
        return out


class _FullProvider:
    provider_name = "rembg"

    """Alpha is the whole crop (foreground everywhere) — worst-case provider."""

    def remove(self, image):
        out = image.convert("RGBA")
        out.putalpha(255)
        return out


class _HoledProvider:
    provider_name = "rembg"

    """Garment rect with a small centre hole (dark fabric the provider missed)."""

    def remove(self, image):
        w, h = image.size
        mask = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(mask)
        draw.rectangle([int(w * 0.1), int(h * 0.1), int(w * 0.9), int(h * 0.9)], fill=255)
        r = int(w * 0.08)
        draw.ellipse([w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r], fill=0)
        out = image.convert("RGBA")
        out.putalpha(mask)
        return out


class _BarsProvider:
    provider_name = "rembg"

    """Three separated bars — a fragmented foreground."""

    def remove(self, image):
        w, h = image.size
        mask = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(mask)
        for frac in (0.12, 0.42, 0.72):
            x0 = int(w * frac)
            draw.rectangle([x0, int(h * 0.15), x0 + int(w * 0.16), int(h * 0.85)], fill=255)
        out = image.convert("RGBA")
        out.putalpha(mask)
        return out


def test_wrong_polygon_falls_back_to_detection_box():
    # Provider marks the whole crop; the polygon band captures only ~40% of
    # that foreground (a traced fragment, like trousers traced as waistband).
    # The box constraint must take over instead of amputating the garment,
    # and the result is flagged for review.
    segmenter = GarmentSegmenter(bg_provider=_FullProvider())
    polygon = [(0.30, 0.20), (0.70, 0.20), (0.70, 0.40), (0.30, 0.40)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon, confidence=0.9
    )
    assert result.method == "box_rembg"
    assert "polygon_low_capture" in result.warnings
    assert result.needs_review
    # Box fallback: coverage is the detection box fraction of the padded crop,
    # and the cutout is shorter than the full crop (padding excluded).
    assert result.coverage > 0.6
    assert result.cutout.size[1] < 210


def test_small_holes_inside_garment_are_filled():
    segmenter = GarmentSegmenter(bg_provider=_HoledProvider())
    polygon = [(0.30, 0.16), (0.66, 0.16), (0.66, 0.40), (0.30, 0.40)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon, confidence=0.9
    )
    w, h = result.cutout.size
    assert result.cutout.getpixel((w // 2, h // 2))[3] > 200


def test_fragmented_mask_is_flagged_for_review():
    segmenter = GarmentSegmenter(bg_provider=_BarsProvider())
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9
    )
    assert result.needs_review
    assert "fragmented_mask" in result.warnings


def test_mask_touching_crop_edge_is_flagged_for_review():
    segmenter = GarmentSegmenter(bg_provider=_FullProvider())
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9
    )
    assert result.needs_review
    assert "mask_touches_crop_edge" in result.warnings


def test_robust_bbox_preserves_thin_protrusion():
    from app.services.garment_segmentation import _robust_bbox

    mask = Image.new("L", (400, 400), 0)
    draw = ImageDraw.Draw(mask)
    draw.rectangle([150, 150, 250, 250], fill=255)
    draw.rectangle([150, 244, 340, 251], fill=255)  # thin bar (hem/brim-like)

    bbox = _robust_bbox(mask)
    assert bbox is not None
    assert bbox[2] >= 335


def test_normalize_upscales_small_garment_to_canvas():
    from app.services.garment_segmentation import normalize_product_image

    cutout = Image.new("RGBA", (60, 120), (180, 30, 30, 255))
    out = normalize_product_image(cutout)
    assert out.size == (1024, 1024)
    # 85% fit on the long side: garment height becomes ~870px, centred.
    center = out.getpixel((512, 512))
    assert all(abs(a - b) <= 3 for a, b in zip(center, (180, 30, 30), strict=True))  # WebP is lossy
    assert out.getpixel((512, 100)) == (180, 30, 30)
    assert out.getpixel((0, 0)) == (255, 255, 255)


class _NearEmptyProvider:
    provider_name = "rembg"

    """Returns foreground over only a tiny patch (provider failure mode)."""

    def remove(self, image):
        w, h = image.size
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rectangle([int(w * 0.4), int(h * 0.4), int(w * 0.5), int(h * 0.5)], fill=255)
        out = image.convert("RGBA")
        out.putalpha(mask)
        return out


def test_provider_low_coverage_falls_back_to_polygon_and_flags_review():
    # rembg returned only a hand-sized patch where the detector traced a
    # vest. The polygon — not the provider fragment — must define the
    # garment, and the result must be flagged for review.
    segmenter = GarmentSegmenter(bg_provider=_NearEmptyProvider())
    polygon = [(0.30, 0.16), (0.66, 0.16), (0.66, 0.40), (0.30, 0.40)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon, confidence=0.9
    )
    assert result.method == "polygon"
    assert "provider_low_coverage" in result.warnings
    assert result.needs_review
    assert result.coverage > 0.2


class _FakeParsing:
    """Human-parsing stand-in: label -> rectangle (fractions of the crop)."""

    provider_name = "fake-parsing"

    def __init__(self, rects):
        self._rects = rects

    def parse(self, image):
        w, h = image.size
        out = {}
        for label, (fx0, fy0, fx1, fy1) in self._rects.items():
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rectangle(
                [int(w * fx0), int(h * fy0), int(w * fx1), int(h * fy1)], fill=255
            )
            out[label] = mask
        return out


def test_parsing_mask_excludes_face_and_keeps_garment():
    # Shirt crop: parsing says upper-clothes is the shirt block, face sits
    # above it. The garment mask must come from parsing classes (face
    # excluded), not from the person-wide provider alpha.
    parsing = _FakeParsing(
        {
            "upper-clothes": (0.09, 0.09, 0.91, 0.90),
            "face": (0.35, 0.0, 0.65, 0.12),
            "skin": (0.35, 0.12, 0.65, 0.20),
        }
    )
    segmenter = GarmentSegmenter(parsing_provider=parsing)
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="shirt",
    )
    assert result.method == "human_parsing"
    w, h = result.cutout.size
    assert result.cutout.getpixel((w // 2, h // 2))[3] > 200
    # Trimmed to the garment block only — the face strip above it is gone.
    assert 150 < h < 200


def test_parsing_low_coverage_falls_back_to_provider_path():
    parsing = _FakeParsing({"upper-clothes": (0.45, 0.45, 0.55, 0.55)})
    segmenter = GarmentSegmenter(bg_provider=_RectProvider(), parsing_provider=parsing)
    polygon = [(0.30, 0.16), (0.66, 0.16), (0.66, 0.40), (0.30, 0.40)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon,
        confidence=0.9, garment_type="shirt",
    )
    assert result.method != "human_parsing"
    assert any(w.startswith("human_parsing_failed:") for w in result.warnings)


def test_parsing_unmapped_garment_type_uses_provider_path():
    parsing = _FakeParsing({"upper-clothes": (0.09, 0.09, 0.91, 0.90)})
    segmenter = GarmentSegmenter(bg_provider=_RectProvider(), parsing_provider=parsing)
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="tie",
    )
    assert result.method == "rembg"


def test_parsing_far_smaller_than_polygon_falls_back():
    # Parsing found only a sliver where the detector traced a full garment:
    # the sliver must not become the product image.
    parsing = _FakeParsing({"upper-clothes": (0.40, 0.40, 0.60, 0.60)})
    segmenter = GarmentSegmenter(bg_provider=_RectProvider(), parsing_provider=parsing)
    polygon = [(0.30, 0.16), (0.66, 0.16), (0.66, 0.40), (0.30, 0.40)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon,
        confidence=0.9, garment_type="shirt",
    )
    assert result.method != "human_parsing"
    assert "human_parsing_failed:low_coverage" in result.warnings
    assert result.coverage > 0.2


class _HoledParsing:
    provider_name = "fake-parsing"

    """Parsing masks: dressed torso with a hand-sized hole in the middle."""

    def parse(self, image):
        w, h = image.size
        garment = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(garment)
        draw.rectangle([int(w * 0.10), int(h * 0.10), int(w * 0.90), int(h * 0.90)], fill=255)
        r = int(w * 0.10)
        draw.ellipse([w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r], fill=0)
        face = Image.new("L", (w, h), 0)
        ImageDraw.Draw(face).rectangle([int(w * 0.4), 0, int(w * 0.6), int(h * 0.08)], fill=255)
        return {"upper-clothes": garment, "face": face}


def test_parsing_dress_excludes_face_bag_and_skin():
    parsing = _FakeParsing(
        {
            "dress": (0.25, 0.20, 0.75, 0.95),
            "face": (0.35, 0.0, 0.65, 0.15),
            "skin": (0.05, 0.30, 0.20, 0.70),
            "bag": (0.80, 0.45, 1.0, 0.75),
        }
    )
    segmenter = GarmentSegmenter(parsing_provider=parsing)
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="dress",
    )
    assert result.method == "human_parsing"
    w, h = result.cutout.size
    # Dress centre kept; bag zone (right edge) excluded from the mask.
    assert result.cutout.getpixel((w // 2, h // 2))[3] > 200
    assert result.cutout.getpixel((w - 2, h // 2))[3] < 128  # feathered dress edge, no bag pixels


def test_inpaint_fills_hand_hole_with_garment_colour():
    segmenter = GarmentSegmenter(parsing_provider=_HoledParsing())
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="shirt",
    )
    assert result.method == "human_parsing"
    w, h = result.cutout.size
    center = result.cutout.getpixel((w // 2, h // 2))
    assert center[3] > 250
    # Filled from the surrounding red shirt, not left as the occluder's pixels.
    assert center[0] > 120 and center[0] > center[1] + 40


def test_face_overlap_from_parsing_is_flagged():
    parsing = _FakeParsing(
        {
            "upper-clothes": (0.09, 0.09, 0.91, 0.90),
            "face": (0.35, 0.09, 0.65, 0.30),
        }
    )
    segmenter = GarmentSegmenter(parsing_provider=parsing)
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="shirt",
    )
    assert result.method == "human_parsing"
    assert "face_included" in result.warnings
    assert result.needs_review


def test_bowtie_polygon_centre_is_filled():
    # A self-intersecting (bowtie) outline fills with a carved-out centre
    # under the even-odd rule; the hull repair must restore the middle.
    segmenter = GarmentSegmenter(bg_provider=_RectProvider())
    polygon = [(0.30, 0.16), (0.66, 0.40), (0.66, 0.16), (0.30, 0.40)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon, confidence=0.9
    )
    w, h = result.cutout.size
    assert result.cutout.getpixel((w // 2, h // 2))[3] > 200


class _BigHoleParsing:
    provider_name = "fake-parsing"

    """Upper-clothes rect with a hand-sized hole (occluder over the torso)."""

    def parse(self, image):
        w, h = image.size
        garment = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(garment)
        draw.rectangle([int(w * 0.10), int(h * 0.10), int(w * 0.90), int(h * 0.90)], fill=255)
        r = int(w * 0.14)
        draw.ellipse([w // 2 - r, h // 2 - r, w // 2 + r, h // 2 + r], fill=0)
        return {"upper-clothes": garment}


def test_hand_sized_hole_filled_with_garment_colour():
    segmenter = GarmentSegmenter(parsing_provider=_BigHoleParsing())
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="shirt",
    )
    assert result.method == "human_parsing"
    w, h = result.cutout.size
    center = result.cutout.getpixel((w // 2, h // 2))
    assert center[3] > 250
    assert center[0] > 120 and center[0] > center[1] + 40


def test_hat_excludes_forehead_and_hair():
    parsing = _FakeParsing(
        {
            "hat": (0.20, 0.02, 0.80, 0.45),
            "face": (0.40, 0.40, 0.60, 0.75),
            "hair": (0.15, 0.35, 0.85, 0.55),
        }
    )
    segmenter = GarmentSegmenter(parsing_provider=parsing)
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="hat",
    )
    assert result.method == "human_parsing"
    # Trimmed at the brim (face/hair subtracted), not down to the face bottom.
    assert result.cutout.size[1] < 80
    assert "face_included" in result.warnings


def test_two_fragment_torso_is_flagged():
    parsing = _FakeParsing(
        {
            "upper-clothes": (0.10, 0.10, 0.42, 0.90),
        }
    )

    class _TwoBars:
        provider_name = "fake-parsing"

        def parse(self, image):
            w, h = image.size
            out = {}
            mask = Image.new("L", (w, h), 0)
            draw = ImageDraw.Draw(mask)
            draw.rectangle([int(w * 0.10), int(h * 0.10), int(w * 0.42), int(h * 0.90)], fill=255)
            draw.rectangle([int(w * 0.58), int(h * 0.10), int(w * 0.90), int(h * 0.90)], fill=255)
            out["upper-clothes"] = mask
            return out

    segmenter = GarmentSegmenter(parsing_provider=_TwoBars())
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="sweater",
    )
    assert result.method == "human_parsing"
    assert result.needs_review
    assert "fragmented_mask" in result.warnings


def test_parsing_polygon_low_capture_falls_back_to_box():
    # Parser found the garment across the crop; the traced polygon is a
    # small quad over one corner. The box must take over as the fence.
    parsing = _FakeParsing({"upper-clothes": (0.10, 0.10, 0.90, 0.90)})
    segmenter = GarmentSegmenter(parsing_provider=parsing)
    polygon = [(0.30, 0.16), (0.45, 0.16), (0.45, 0.30), (0.30, 0.30)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon,
        confidence=0.9, garment_type="shirt",
    )
    assert result.method == "human_parsing"
    assert "polygon_low_capture" in result.warnings
    assert result.needs_review
    assert result.coverage > 0.4


def test_polygon_clipping_parsed_garment_is_flagged():
    # Parser found the garment across the crop; the traced polygon covers
    # only its left portion (slant-cut waistband in real detections). The
    # fence must not silently amputate — flag for review instead.
    parsing = _FakeParsing({"upper-clothes": (0.10, 0.10, 0.90, 0.90)})
    segmenter = GarmentSegmenter(parsing_provider=parsing)
    polygon = [(0.30, 0.16), (0.52, 0.16), (0.52, 0.40), (0.30, 0.40)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon,
        confidence=0.9, garment_type="shirt",
    )
    assert result.method == "human_parsing"
    assert "polygon_clipped_garment" in result.warnings
    assert result.needs_review


def test_catalogue_renderer_webp_white_canvas_occupancy():
    from io import BytesIO

    from app.services.catalogue import render_catalogue_image

    # Wide garment (even if the source cutout is a tiny crop — renderer
    # upscales proportionally to the 85% fit, never stretches).
    cutout = Image.new("RGBA", (200, 50), (0, 0, 0, 0))
    draw = ImageDraw.Draw(cutout)
    draw.rectangle([10, 5, 190, 45], fill=(180, 30, 30, 255))

    data = render_catalogue_image(cutout, shadow=False)
    assert data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    out = Image.open(BytesIO(data)).convert("RGB")
    assert out.size == (1024, 1024)
    assert out.getpixel((0, 0)) == (255, 255, 255)
    center = out.getpixel((512, 512))
    assert all(abs(a - b) <= 3 for a, b in zip(center, (180, 30, 30), strict=True))  # WebP is lossy
    # 85% fit on the long side: garment spans ~870px wide, centred.
    edge = out.getpixel((512 - 300, 512))
    assert all(abs(a - b) <= 3 for a, b in zip(edge, (180, 30, 30), strict=True))
    assert out.getpixel((512 + 450, 512)) == (255, 255, 255)


def test_hat_excludes_forehead_below_brim():
    # Hat fabric ends at the hairline; face/hair start right below it.
    # Realistic parser: the face class includes the forehead, so the
    # forehead band below the brim is face (not hat) and must be removed.
    parsing = _FakeParsing(
        {
            "hat": (0.18, 0.04, 0.82, 0.52),
            "hair": (0.13, 0.36, 0.87, 0.58),
            "face": (0.30, 0.30, 0.70, 0.80),
        }
    )
    segmenter = GarmentSegmenter(parsing_provider=parsing)
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="hat",
    )
    assert result.method == "human_parsing"
    h = result.cutout.size[1]
    # Bottom stops at the brim (face top 0.30 of the crop), nowhere near the
    # face bottom (0.80).
    assert h < 80
    # Label bleed that survives is surfaced, never silently approved.
    assert "face_included" in result.warnings
    assert result.needs_review
    # The forehead zone is mostly cleared: its alpha is a small fraction of
    # the crown's, not a solid face block.
    w = result.cutout.size[0]
    alpha = result.cutout.split()[3]
    brim_zone = sum(sum(alpha.crop((0, y, w, y + 1)).getdata()) for y in range(h - 6, h))
    crown_zone = sum(sum(alpha.crop((0, y, w, y + 1)).getdata()) for y in range(0, 6))
    # Brim rows are markedly dimmer than the crown (GrabCut may retain a few
    # boundary pixels; the face zone must never be a solid block).
    assert brim_zone < 0.75 * crown_zone


def test_hands_are_removed_but_sleeves_kept():
    parsing = _FakeParsing(
        {
            "upper-clothes": (0.10, 0.10, 0.90, 0.85),
            "hands": (0.10, 0.30, 0.32, 0.55),
        }
    )
    segmenter = GarmentSegmenter(parsing_provider=parsing)
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="sweater",
    )
    assert result.method == "human_parsing"
    w, h = result.cutout.size
    # Torso centre stays fully opaque (garment preserved).
    assert result.cutout.getpixel((w // 2, h // 2))[3] > 240
    # Hand region (left side, upper-middle) is transparent.
    assert result.cutout.getpixel((int(w * 0.18), int(h * 0.38)))[3] < 64


def test_grabcut_trims_background_halo_to_garment_boundary():
    pytest.importorskip("cv2")
    from app.services.garment_segmentation import _grabcut_refine, _coverage

    photo = _photo()
    # Coarse class mask: generously larger than the actual red shirt.
    halo = Image.new("L", photo.size, 0)
    ImageDraw.Draw(halo).rectangle([90, 60, 310, 280], fill=255)
    region = halo.filter(ImageFilter.MaxFilter(15))

    refined, changed = _grabcut_refine(photo, halo, region)

    assert changed is True
    # Snapped toward the real shirt block (110..290 x 80..260) instead of
    # keeping the background halo.
    assert _coverage(refined) < _coverage(halo)


def test_grabcut_keeps_mask_when_cv2_unavailable(monkeypatch):
    import sys

    from app.services.garment_segmentation import _grabcut_refine

    monkeypatch.setitem(sys.modules, "cv2", None)
    mask = Image.new("L", (100, 100), 255)
    region = Image.new("L", (100, 100), 255)
    out, changed = _grabcut_refine(_photo(), mask, region)
    assert changed is False
    assert out is mask


def test_grabcut_is_deterministic():
    pytest.importorskip("cv2")
    from app.services.garment_segmentation import _grabcut_refine

    photo = _photo()
    halo = Image.new("L", photo.size, 0)
    ImageDraw.Draw(halo).rectangle([90, 60, 310, 280], fill=255)
    region = halo.filter(ImageFilter.MaxFilter(15))
    first, c1 = _grabcut_refine(photo, halo, region)
    second, c2 = _grabcut_refine(photo, halo, region)
    assert (c1, c2) == (True, True)
    assert list(first.getdata()) == list(second.getdata())


def test_consolidate_alpha_solidifies_body_and_drops_haze():
    from app.services.garment_segmentation import _consolidate_alpha

    mask = Image.new("L", (200, 200), 0)
    draw = ImageDraw.Draw(mask)
    draw.rectangle([20, 20, 180, 180], fill=30)  # wide dim halo
    draw.rectangle([50, 50, 150, 150], fill=90)  # semi-opaque garment body

    out = _consolidate_alpha(mask)
    assert out.getpixel((100, 100)) == 255  # body is decisive, not a 90 ghost
    assert out.getpixel((30, 100)) <= 20  # halo crushed below visibility


def test_consolidate_alpha_reconstructs_outline_only_masks():
    from app.services.garment_segmentation import _consolidate_alpha

    # Dark fabric: the provider only caught the garment outline.
    mask = Image.new("L", (200, 200), 0)
    ImageDraw.Draw(mask).rectangle([30, 30, 170, 170], outline=255, width=6)

    out = _consolidate_alpha(mask)
    assert out.getpixel((100, 100)) == 255  # interior reconstructed
    assert out.getpixel((5, 5)) == 0


def test_estimate_background_reads_the_crop_border():
    from app.services.garment_segmentation import _estimate_background

    crop = Image.new("RGB", (100, 100), (12, 34, 56))
    ImageDraw.Draw(crop).rectangle([30, 30, 70, 70], fill=(250, 250, 250))
    assert _estimate_background(crop) == (12, 34, 56)


def test_decontaminate_edges_unmixes_background_colour():
    pytest.importorskip("numpy")
    from app.services.garment_segmentation import _decontaminate_edges

    background = (0, 150, 0)
    garment = (200, 30, 30)
    alpha = 128 / 255
    blended = tuple(
        round(alpha * g + (1 - alpha) * b) for g, b in zip(garment, background, strict=True)
    )
    rgba = Image.new("RGBA", (4, 4), (*blended, 128))
    rgba.putpixel((1, 1), (*garment, 255))  # opaque pixel is untouched

    out = _decontaminate_edges(rgba, background)
    edge = out.getpixel((0, 0))
    assert abs(edge[0] - garment[0]) < 12
    assert abs(edge[1] - garment[1]) < 12
    assert out.getpixel((1, 1))[:3] == garment


class _HazyProvider:
    provider_name = "rembg"

    """Probability-like alpha: a wide dim halo around a semi-opaque body."""

    def remove(self, image):
        w, h = image.size
        mask = Image.new("L", (w, h), 0)
        draw = ImageDraw.Draw(mask)
        draw.rectangle([int(w * 0.2), int(h * 0.2), int(w * 0.8), int(h * 0.8)], fill=30)
        draw.rectangle([int(w * 0.28), int(h * 0.28), int(w * 0.72), int(h * 0.72)], fill=90)
        out = image.convert("RGBA")
        out.putalpha(mask)
        return out


def test_provider_mask_is_cleaned_by_body_labels_when_garment_parse_fails():
    class _TinyGarmentFaceParsing:
        provider_name = "fake-parsing"

        def parse(self, image):
            w, h = image.size
            tiny = Image.new("L", (w, h), 0)
            ImageDraw.Draw(tiny).rectangle(
                [int(w * 0.45), int(h * 0.45), int(w * 0.55), int(h * 0.55)], fill=255
            )
            face = Image.new("L", (w, h), 0)
            ImageDraw.Draw(face).rectangle([0, 0, w, int(h * 0.2)], fill=255)
            return {"upper-clothes": tiny, "face": face}

    segmenter = GarmentSegmenter(
        bg_provider=_RectProvider(), parsing_provider=_TinyGarmentFaceParsing()
    )
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="sweater",
    )

    # The garment class was too small to trust, so rembg produced the mask...
    assert result.method == "rembg"
    # ...but the parser's face label still cleaned it: the face strip at the
    # top of the crop is stripped, so the cutout starts below it. (The raw
    # provider rectangle spans ~80% of the ~224px crop.)
    assert result.cutout.size[1] < 170


def test_parsing_context_window_maps_labels_back_to_the_crop():
    from app.services.garment_segmentation import GarmentSegmenter

    class _ThirdParsing:
        """Labels a vertical third of the parser input (left or centre)."""

        provider_name = "fake-parsing"

        def __init__(self, start: float, end: float):
            self._start, self._end = start, end

        def parse(self, image):
            w, h = image.size
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rectangle([int(w * self._start), 0, int(w * self._end), h], fill=255)
            return {"upper-clothes": mask}

    crop = Image.new("RGB", (100, 100), (10, 10, 10))
    context = Image.new("RGB", (300, 300), (10, 10, 10))

    # Left third of the context is entirely outside the crop window (offset
    # 100,100): a mapping that ignored the offset would keep it.
    outside = GarmentSegmenter(parsing_provider=_ThirdParsing(0.0, 0.333))
    assert outside._parsed_garment_mask(
        crop, "shirt", parsing_image=context, offset=(100, 100)
    ) is None
    assert outside.last_parsing_error_code == "low_coverage"

    # Centre third maps exactly onto the crop window.
    inside = GarmentSegmenter(parsing_provider=_ThirdParsing(0.333, 0.666))
    mask = inside._parsed_garment_mask(crop, "shirt", parsing_image=context, offset=(100, 100))
    assert mask is not None
    assert mask.size == crop.size
    assert sum(1 for v in mask.getdata() if v) / (mask.width * mask.height) > 0.9


def test_context_scale_feeds_a_wider_window_to_the_parser(monkeypatch):
    from app.config import get_settings
    from app.services.garment_segmentation import GarmentSegmenter

    seen = {}

    class _Recording:
        provider_name = "fake-parsing"

        def parse(self, image):
            seen["size"] = image.size
            w, h = image.size
            mask = Image.new("L", (w, h), 0)
            ImageDraw.Draw(mask).rectangle(
                [int(w * 0.4), int(h * 0.4), int(w * 0.6), int(h * 0.6)], fill=255
            )
            return {"upper-clothes": mask}

    monkeypatch.setattr(get_settings(), "human_parsing_context_scale", 3.0)
    segmenter = GarmentSegmenter(parsing_provider=_Recording())
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, confidence=0.9,
        garment_type="shirt",
    )

    # The padded garment crop is ~222x224; the 3x context is much wider.
    assert max(seen["size"]) > 300
    assert result.method == "human_parsing"


def test_hazy_provider_preview_is_a_solid_product_image():
    segmenter = GarmentSegmenter(bg_provider=_HazyProvider())
    polygon = [(0.30, 0.18), (0.70, 0.18), (0.70, 0.38), (0.30, 0.38)]
    result = segmenter.extract(
        _photo(), left=0.27, top=0.13, width=0.46, height=0.31, polygon=polygon, confidence=0.9
    )

    w, h = result.cutout.size
    assert result.cutout.getpixel((w // 2, h // 2))[3] > 250
    # The wide haze ring no longer counts toward the garment area.
    assert result.coverage < 0.25
