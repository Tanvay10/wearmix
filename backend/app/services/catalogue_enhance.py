"""Local CPU enhancement for catalogue product images.

Runs entirely on the operator's machine: no network calls, no paid APIs.
Two stages, both optional and independently degradable:

1. Classical studio finishing (always available, PIL + optional numpy):
   edge-aware alpha matting driven by the garment's own colours (guided
   filter), colour decontamination of semi-transparent edge pixels against
   the white background, and a masked unsharp pass for fabric detail.
   Deterministic and conservative: opaque garment pixels keep their colour.

2. Super-resolution (optional ONNX model, CPU): when
   CATALOGUE_SR_MODEL_PATH points at a small ESRGAN-class ONNX model and
   onnxruntime is installed, a low-resolution cutout is upscaled before the
   final catalogue resize. Missing weights or runtime simply skip the stage
   (recorded in the returned metrics), so the renderer never fails because
   of an optional model.

The module never invents garment design: matting only redistributes alpha,
decontamination only un-mixes known white background from existing edge
pixels, and sharpening amplifies detail already present.
"""

from __future__ import annotations

import logging
import os
import threading
from io import BytesIO

from PIL import Image, ImageFilter

from app.config import get_settings

logger = logging.getLogger(__name__)

ENHANCE_VERSION = "v1"
SR_MAX_INPUT_SIDE = 512
DEFAULT_SHARPEN_AMOUNT = 0.35

_session = None
_session_path: str | None = None
_session_lock = threading.Lock()


def _numpy():
    try:
        import numpy as np

        return np
    except Exception:  # noqa: BLE001 - numpy is optional in the base image
        return None


def _box_filter(values, radius: int):
    np = _numpy()
    k = 2 * radius + 1
    padded = np.pad(values, radius, mode="edge")
    cumulative = padded.cumsum(0).cumsum(1)
    cumulative = np.pad(cumulative, ((1, 0), (1, 0)))
    total = (
        cumulative[k:, k:]
        - cumulative[:-k, k:]
        - cumulative[k:, :-k]
        + cumulative[:-k, :-k]
    )
    return total / float(k * k)


def _guided_alpha(rgb, alpha, radius: int = 6, eps: float = 1e-3):
    """Edge-aware alpha refinement guided by garment luminance."""
    np = _numpy()
    guide = rgb.mean(axis=2) / 255.0
    target = alpha / 255.0
    mean_i = _box_filter(guide, radius)
    mean_p = _box_filter(target, radius)
    var_i = _box_filter(guide * guide, radius) - mean_i * mean_i
    cov_ip = _box_filter(guide * target, radius) - mean_i * mean_p
    a = cov_ip / (var_i + eps)
    b = mean_p - a * mean_i
    refined = _box_filter(a, radius) * guide + _box_filter(b, radius)
    return np.clip(refined, 0.0, 1.0)


def _matte_with_numpy(rgba: Image.Image) -> Image.Image:
    np = _numpy()
    arr = np.asarray(rgba, dtype=np.float32)
    rgb = arr[:, :, :3]
    alpha = arr[:, :, 3]
    if not alpha.any() or alpha.max() == 0:
        return rgba
    soft = _guided_alpha(rgb, alpha)
    # Keep the original silhouette support: never grow beyond a 1px bloom of
    # the original mask, and never erase solid interior pixels.
    original = alpha / 255.0
    soft = np.where(original >= 0.995, 1.0, soft)
    soft = np.where(original <= 0.004, 0.0, soft)
    return Image.fromarray(np.dstack([rgb, np.clip(soft * 255.0, 0, 255)]).astype(np.uint8))


def _matte_fallback(rgba: Image.Image) -> Image.Image:
    """PIL-only edge feather when numpy is unavailable."""
    r, g, b, alpha = rgba.split()
    alpha = alpha.filter(ImageFilter.GaussianBlur(1.0))
    return Image.merge("RGBA", (r, g, b, alpha))


def _decontaminate(rgba: Image.Image) -> Image.Image:
    """Un-mix white background from semi-transparent edge pixels.

    For alpha a in (0, 1), observed C = a*F + (1-a)*W with W=white, so the
    true foreground F = (C - (1-a)*W) / a. Opaque and transparent pixels are
    untouched.
    """
    np = _numpy()
    if np is None:
        return rgba
    arr = np.asarray(rgba, dtype=np.float32)
    alpha = arr[:, :, 3:4] / 255.0
    edge = (alpha > 0.02) & (alpha < 0.98)
    if not edge.any():
        return rgba
    rgb = arr[:, :, :3]
    unmixed = (rgb - (1.0 - alpha) * 255.0) / np.clip(alpha, 0.02, None)
    rgb = np.where(edge, unmixed, rgb)
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), arr[:, :, 3]]).astype(np.uint8))


def _sharpen(rgba: Image.Image, amount: float = DEFAULT_SHARPEN_AMOUNT) -> Image.Image:
    """Masked unsharp mask: detail on garment pixels only."""
    if amount <= 0:
        return rgba
    sharpened = rgba.convert("RGB").filter(
        ImageFilter.UnsharpMask(radius=1.5, percent=int(amount * 100), threshold=2)
    )
    out = sharpened.convert("RGBA")
    out.putalpha(rgba.split()[3])
    return out


def _get_session(model_path: str):
    global _session, _session_path
    if _session is not None and _session_path == model_path:
        return _session
    with _session_lock:
        if _session is None or _session_path != model_path:
            import onnxruntime as ort

            opts = ort.SessionOptions()
            opts.intra_op_num_threads = 1
            _session = ort.InferenceSession(
                model_path, sess_options=opts, providers=["CPUExecutionProvider"]
            )
            _session_path = model_path
            logger.info("Initialized catalogue super-resolution model from %s", model_path)
    return _session


def _super_resolve(rgba: Image.Image, model_path: str, session=None):
    """Upscale garment RGB with an ONNX ESRGAN-class model, or None to skip."""
    np = _numpy()
    if np is None:
        return None, "numpy_missing"
    if session is None:
        if not model_path or not os.path.isfile(model_path):
            return None, "model_missing"
        try:
            session = _get_session(model_path)
        except Exception:  # noqa: BLE001 - optional stage, never fatal
            logger.warning("Catalogue super-resolution unavailable", exc_info=True)
            return None, "runtime_missing"

    arr = np.asarray(rgba.convert("RGB"), dtype=np.float32) / 255.0
    tensor = np.ascontiguousarray(arr.transpose(2, 0, 1)[None])
    try:
        input_name = session.get_inputs()[0].name
        output = session.run(None, {input_name: tensor})[0]
    except Exception:  # noqa: BLE001 - optional stage, never fatal
        logger.warning("Catalogue super-resolution inference failed", exc_info=True)
        return None, "inference_failed"

    out = np.asarray(output)[0]
    if out.ndim != 3 or out.shape[0] != 3:
        return None, "bad_output"
    out = np.clip(out.transpose(1, 2, 0), 0.0, 1.0)
    upscaled = Image.fromarray((out * 255.0).astype(np.uint8))
    scale_x = upscaled.width / rgba.width
    scale_y = upscaled.height / rgba.height
    alpha = rgba.split()[3].resize(upscaled.size, Image.Resampling.BICUBIC)
    result = upscaled.convert("RGBA")
    result.putalpha(alpha)
    return result, f"applied_{scale_x:.1f}x{scale_y:.1f}"


def enhance_cutout(
    rgba: Image.Image,
    *,
    garment_type: str | None = None,
    sr_session=None,
) -> tuple[Image.Image, dict]:
    """Enhance a garment cutout for catalogue rendering.

    Returns the (possibly) enhanced RGBA image and a metrics dict describing
    what actually ran. `sr_session` is an injection point for tests.
    """
    settings = get_settings()
    provider = (settings.catalogue_enhance_provider or "classical").strip().lower()
    metrics: dict = {"provider": provider, "version": ENHANCE_VERSION, "sr": "off"}
    if provider == "off":
        return rgba, metrics

    image = rgba if rgba.mode == "RGBA" else rgba.convert("RGBA")

    if provider == "onnx":
        max_side = settings.catalogue_sr_max_input or SR_MAX_INPUT_SIDE
        if max(image.size) <= max_side:
            upscaled, sr_status = _super_resolve(
                image, settings.catalogue_sr_model_path, session=sr_session
            )
            metrics["sr"] = sr_status
            if upscaled is not None:
                image = upscaled
        else:
            metrics["sr"] = "input_too_large"

    if _numpy() is not None:
        image = _matte_with_numpy(image)
        image = _decontaminate(image)
    else:
        image = _matte_fallback(image)
    image = _sharpen(image, settings.catalogue_sharpen)

    out = BytesIO()
    image.save(out, format="PNG")
    metrics["output_size"] = list(image.size)
    return image, metrics
