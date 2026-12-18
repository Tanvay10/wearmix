"""OpenCV-backed mask utilities with a pure-Pillow fallback.

Segmentation quality work (connected components, morphological closing)
runs through OpenCV when available — it ships with the optional parsing
stack — and falls back to the PIL implementations in garment_segmentation
when cv2 is not installed, so the lean CPU backend image stays functional.
"""

import logging

from PIL import Image

logger = logging.getLogger(__name__)


def _cv2():
    try:
        import cv2

        return cv2
    except Exception:  # noqa: BLE001 - optional dependency, PIL fallback exists
        return None


def connected_components(
    mask_small: Image.Image.Image, threshold: int = 25
) -> list[list[tuple[int, int]]] | None:
    """Components of alpha>threshold via cv2, or None when cv2 is unavailable.

    Returns the same shape as the PIL BFS implementation: a list of
    (x, y) pixel lists per component (background excluded).
    """
    cv2 = _cv2()
    if cv2 is None:
        return None
    import numpy as np

    arr = (np.array(mask_small) > threshold).astype("uint8")
    count, labels = cv2.connectedComponentsWithStats(arr, connectivity=4)
    components: list[list[tuple[int, int]]] = []
    for label in range(1, count):
        ys, xs = np.where(labels == label)
        components.append([(int(x), int(y)) for x, y in zip(xs, ys)])
    return components


def close_mask(mask: Image.Image.Image, kernel_size: int) -> Image.Image.Image | None:
    """Morphological closing via cv2, or None when cv2 is unavailable."""
    cv2 = _cv2()
    if cv2 is None:
        return None
    import numpy as np

    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (kernel_size, kernel_size))
    closed = cv2.morphologyEx(np.array(mask), cv2.MORPH_CLOSE, kernel)
    return Image.fromarray(closed, mode="L")
