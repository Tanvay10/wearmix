"""Reads the vision model's answer to "which garments are in this photo, and where".

The model's boxes are approximate and its JSON is not always tidy, so everything here is about
turning an answer into a short list of sane boxes: inside the photo, not tiny, not stacked on
top of each other. Nothing here touches the network or the database.
"""

import json
import logging
import re
from dataclasses import dataclass, field

from app.utils.garment_vocabulary import MATERIALS, PATTERNS, STYLES, SUBTYPES, TYPES, normalize_color

logger = logging.getLogger(__name__)

MAX_GARMENTS = 8
# A box narrower or shorter than this share of the photo is a speck, not a garment.
MIN_BOX_SIDE = 0.05
# Two boxes overlapping more than this (intersection over union) are the same garment twice.
DUPLICATE_IOU = 0.7
# Per axis, coordinates up to FRACTION_LIMIT read as 0-1 fractions, up to PERCENT_LIMIT as
# percentages and anything larger as 0-1000.
FRACTION_LIMIT = 2.0
PERCENT_LIMIT = 150.0
BOX_2D_SCALE = 1000.0

_VALID_TYPES = frozenset(TYPES)
_JSON_OPENER = re.compile(r"[\[{]")

DETECTION_EXAMPLE = {
    "garments": [
        {
            "type": "shirt",
            "subtype": "t-shirt",
            "colors": ["blue"],
            "pattern": "plain",
            "material": "cotton",
            "style": ["casual"],
            "confidence": 0.95,
            "box": {"left": 5, "top": 8, "right": 48, "bottom": 60},
            "polygon": [[5, 8], [48, 10], [46, 60], [8, 58]],
        }
    ]
}


@dataclass(frozen=True)
class DetectedGarment:
    """One garment with its box as fractions (0-1) of the photo's width and height.

    ``polygon`` is the model's approximate outline (fractions, clockwise), used to
    cut the garment out of the photo. It is an estimate, never a true segmentation
    mask, so callers refine it before treating it as one.
    """

    type: str
    colors: list[str] = field(default_factory=list)
    left: float = 0.0
    top: float = 0.0
    width: float = 0.0
    height: float = 0.0
    confidence: float = 0.0
    subtype: str | None = None
    pattern: str | None = None
    material: str | None = None
    style: tuple[str, ...] = ()
    polygon: tuple[tuple[float, float], ...] = ()


def _json_values(text: str) -> list[object]:
    try:
        return [json.loads(text.strip())]
    except json.JSONDecodeError:
        pass

    decoder = json.JSONDecoder()
    values: list[object] = []
    position = 0
    while match := _JSON_OPENER.search(text, position):
        try:
            value, position = decoder.raw_decode(text, match.start())
        except json.JSONDecodeError:
            position = match.start() + 1
            continue
        values.append(value)
    return values


def _garment_entries(value: object) -> list | None:
    if isinstance(value, dict) and isinstance(value.get("garments"), list):
        return value["garments"]
    if isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
        return value
    return None


def _extract_entries(text: str) -> list | None:
    """The last non-empty answer in the reply, else an empty one; echoed examples never count."""
    values = _json_values(text)
    answers = [
        entries
        for value in values
        if value != DETECTION_EXAMPLE and (entries := _garment_entries(value)) is not None
    ]
    non_empty = [entries for entries in answers if entries]
    if non_empty:
        return non_empty[-1]
    if answers:
        return answers[-1]
    # Truncated reply (output-token cap hit mid-object): the outer object never
    # decodes, but complete garment objects before the cut-off point still do
    # when scanned individually — salvage those rather than reporting none.
    salvaged = [
        value
        for value in values
        if isinstance(value, dict) and ("box" in value or "box_2d" in value or "type" in value)
        and value != DETECTION_EXAMPLE
    ]
    return salvaged or None


def _number(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        number = float(value)
    except ValueError:
        return None
    return number if number == number and abs(number) != float("inf") else None


def _edges(values: list[float | None]) -> tuple[float, float, float, float] | None:
    if any(v is None for v in values):
        return None
    return values[0], values[1], values[2], values[3]  # type: ignore[return-value]


def _box_edges(raw: object) -> tuple[float, float, float, float] | None:
    """(left, top, right, bottom) from {left, top, right, bottom},
    {left|xmin, top|ymin, right|xmax, bottom|ymax}, {left, top, width, height}
    or a [left, top, right, bottom] list — models mix these spellings freely."""
    if isinstance(raw, dict):
        def pick(*keys):
            for key in keys:
                value = _number(raw.get(key))
                if value is not None:
                    return value
            return None

        # Some replies mix spellings ({left, top, xmin, ymax}): when "right" is
        # absent, xmin carries the right edge (and ymax the bottom) if "left"
        # already claimed the left edge.
        right = pick("right", "xmax", "x_max")
        if right is None and _number(raw.get("left")) is not None:
            right = _number(raw.get("xmin")) or _number(raw.get("x_min"))
        bottom = pick("bottom", "ymax", "y_max")
        edges = _edges(
            [
                pick("left", "xmin", "x_min"),
                pick("top", "ymin", "y_min"),
                right,
                bottom,
            ]
        )
        if edges is not None:
            return edges
        left, top = pick("left", "xmin", "x_min"), pick("top", "ymin", "y_min")
        width, height = _number(raw.get("width")), _number(raw.get("height"))
        if None not in (left, top, width, height):
            return left, top, left + width, top + height  # type: ignore[return-value]
        return None
    if isinstance(raw, list) and len(raw) == 4:
        return _edges([_number(v) for v in raw])
    return None


def _box_2d_fractions(raw: object) -> tuple[float, float, float, float] | None:
    """Fraction edges from a Gemma/Gemini `box_2d`: [ymin, xmin, ymax, xmax] on a 0-1000 scale."""
    if not isinstance(raw, list) or len(raw) != 4:
        return None
    edges = _edges([_number(v) for v in raw])
    if edges is None:
        return None
    ymin, xmin, ymax, xmax = (v / BOX_2D_SCALE for v in edges)
    return xmin, ymin, xmax, ymax


def _axis_scale(values: list[float]) -> float:
    largest = max(values, default=0.0)
    if largest <= FRACTION_LIMIT:
        return 1.0
    return 100.0 if largest <= PERCENT_LIMIT else 1000.0


def _polygon_area(points: list[tuple[float, float]]) -> float:
    total = 0.0
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1], strict=False):
        total += x1 * y2 - x2 * y1
    return abs(total) / 2


def _polygon_points(raw: object) -> list[tuple[float, float]] | None:
    """Outline points in the model's own scale, from [[x, y], ...] or [{"x":..,"y":..}]."""
    if not isinstance(raw, list) or not 3 <= len(raw) <= 24:
        return None
    points: list[tuple[float, float]] = []
    for point in raw:
        if isinstance(point, dict):
            pair = (_number(point.get("x")), _number(point.get("y")))
        elif isinstance(point, list) and len(point) == 2:
            pair = (_number(point[0]), _number(point[1]))
        else:
            return None
        if pair[0] is None or pair[1] is None:
            return None
        points.append((pair[0], pair[1]))
    return points


def _vocab_value(raw: object, allowed: frozenset[str] | set[str]) -> str | None:
    if not isinstance(raw, str):
        return None
    value = raw.lower().strip()
    return value if value in allowed else None


def _iou(a: DetectedGarment, b: DetectedGarment) -> float:
    inter_w = min(a.left + a.width, b.left + b.width) - max(a.left, b.left)
    inter_h = min(a.top + a.height, b.top + b.height) - max(a.top, b.top)
    if inter_w <= 0 or inter_h <= 0:
        return 0.0
    inter = inter_w * inter_h
    return inter / (a.width * a.height + b.width * b.height - inter)


def parse_detection(response_text: str) -> list[DetectedGarment]:
    """Turn the model's reply into clean garments; an unusable reply gives an empty list."""
    entries = _extract_entries(response_text)
    if entries is None:
        if response_text.strip():
            logger.warning(f"Could not read garments from AI response: {response_text[:200]}")
        return []

    parsed: list[
        tuple[
            str,
            list[str],
            tuple[float, float, float, float],
            bool,
            float,
            str | None,
            str | None,
            str | None,
            tuple[str, ...],
            list[tuple[float, float]] | None,
        ]
    ] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        edges = _box_edges(entry.get("box"))
        is_fraction = False
        if edges is None:
            edges = _box_2d_fractions(entry.get("box_2d"))
            is_fraction = True
        if edges is None:
            continue
        raw_type = entry.get("type")
        garment_type = (
            raw_type.lower().strip()
            if isinstance(raw_type, str) and raw_type.lower().strip() in _VALID_TYPES
            else "unknown"
        )
        raw_colors = entry.get("colors")
        colors = (
            list(
                dict.fromkeys(
                    c for c in (normalize_color(v) for v in raw_colors if isinstance(v, str)) if c
                )
            )
            if isinstance(raw_colors, list)
            else []
        )
        confidence = _number(entry.get("confidence"))
        confidence = min(1.0, max(0.0, confidence)) if confidence is not None else 0.0
        subtype = _vocab_value(entry.get("subtype"), SUBTYPES.get(garment_type, ()))
        pattern = _vocab_value(entry.get("pattern"), PATTERNS)
        material = _vocab_value(entry.get("material"), MATERIALS)
        raw_style = entry.get("style")
        style = (
            tuple(
                dict.fromkeys(
                    v
                    for v in (_vocab_value(item, STYLES) for item in raw_style if isinstance(item, str))
                    if v
                )
            )[:3]
            if isinstance(raw_style, list)
            else ()
        )
        parsed.append(
            (
                garment_type,
                colors,
                edges,
                is_fraction,
                confidence,
                subtype,
                pattern,
                material,
                style,
                _polygon_points(entry.get("polygon")),
            )
        )

    # Each axis gets its own scale, since a model has answered 0-1000 x with percentage y in one
    # box. A fraction box can overflow an edge a little (right: 1.03), hence a fraction limit of 2.
    scaled = [edges for _, _, edges, is_fraction, *_ in parsed if not is_fraction]
    x_scale = _axis_scale([v for left, _, right, _ in scaled for v in (left, right)])
    y_scale = _axis_scale([v for _, top, _, bottom in scaled for v in (top, bottom)])

    garments: list[DetectedGarment] = []
    for (
        garment_type,
        colors,
        (left, top, right, bottom),
        is_fraction,
        confidence,
        subtype,
        pattern,
        material,
        style,
        raw_polygon,
    ) in parsed:
        x, y = (1.0, 1.0) if is_fraction else (x_scale, y_scale)
        left, right = sorted((left / x, right / x))
        top, bottom = sorted((top / y, bottom / y))
        left, right = max(left, 0.0), min(right, 1.0)
        top, bottom = max(top, 0.0), min(bottom, 1.0)
        width, height = right - left, bottom - top
        if width < MIN_BOX_SIDE or height < MIN_BOX_SIDE:
            continue
        polygon: tuple[tuple[float, float], ...] = ()
        if raw_polygon:
            candidate_points = [
                (min(1.0, max(0.0, px / x)), min(1.0, max(0.0, py / y))) for px, py in raw_polygon
            ]
            area = _polygon_area(candidate_points)
            box_area = width * height
            # An outline that covers far less or far more than its own box is a guess gone wrong;
            # the box alone is safer than a mask drawn in the wrong place.
            if 0.2 * box_area <= area <= 1.3 * box_area:
                polygon = tuple(candidate_points)
        candidate = DetectedGarment(
            garment_type,
            colors,
            left,
            top,
            width,
            height,
            confidence,
            subtype=subtype,
            pattern=pattern,
            material=material,
            style=style,
            polygon=polygon,
        )
        if any(_iou(candidate, kept) > DUPLICATE_IOU for kept in garments):
            continue
        garments.append(candidate)
        if len(garments) == MAX_GARMENTS:
            break
    return garments
