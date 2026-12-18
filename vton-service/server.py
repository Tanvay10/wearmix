"""Leffa virtual try-on inference service (optional GPU profile only).

Runs the upstream Leffa virtual-try-on pipeline in an isolated container:
the main Wearmix backend never imports torch/diffusers for try-on, it only
calls this service over the private Docker network. Weights (~several GB)
download into LEFFA_CKPTS_DIR on first load and persist there (volume).
Licence note: Leffa code/weights are MIT (HF card) on a Diffusers base
(Apache-2.0); the demo's SCHP/DensePose mask components carry separate
research licences — review those checkpoints before commercial deployment.
"""

import base64
import io
import logging
import os
import threading

from fastapi import FastAPI, HTTPException
from PIL import Image
from pydantic import BaseModel

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vton-service")

CKPTS_DIR = os.environ.get("LEFFA_CKPTS_DIR", "/opt/leffa/ckpts")
DEVICE = os.environ.get("VTON_DEVICE", "cuda")

app = FastAPI(title="wearmix-vton")

_state = {"loaded": False, "error": None, "predictor": None}
_load_lock = threading.Lock()
_generate_lock = threading.Lock()

GARMENT_TYPE_BY_CATEGORY = {
    "tops": "upper_body",
    "bottoms": "lower_body",
    "one-pieces": "dresses",
}


class GenerateRequest(BaseModel):
    person_image: str
    garment_image: str
    category: str = "auto"


def _decode_data_url(value: str) -> Image.Image:
    payload = value.split(",", 1)[1] if value.startswith("data:") else value
    return Image.open(io.BytesIO(base64.b64decode(payload))).convert("RGB")


def _load_predictor():
    if _state["loaded"] or _state["error"]:
        return _state["predictor"]
    with _load_lock:
        if _state["loaded"] or _state["error"]:
            return _state["predictor"]
        try:
            import sys

            sys.path.insert(0, "/opt/leffa")
            if not os.path.isdir(os.path.join(CKPTS_DIR, "stable-diffusion-inpainting")):
                from huggingface_hub import snapshot_download

                snapshot_download(repo_id="franciszzj/Leffa", local_dir=CKPTS_DIR)
            from leffa.inference import LeffaInference
            from leffa.model import LeffaModel
            from leffa.transform import LeffaTransform
            from leffa_utils.densepose_predictor import DensePosePredictor
            from leffa_utils.utils import get_agnostic_mask_hd, resize_and_center
            from preprocess.humanparsing.run_parsing import Parsing
            from preprocess.openpose.run_openpose import OpenPose

            dtype = "bfloat16" if DEVICE == "cuda" else "float32"
            model = LeffaModel(
                pretrained_model_name_or_path=os.path.join(CKPTS_DIR, "stable-diffusion-inpainting"),
                pretrained_model=os.path.join(CKPTS_DIR, "virtual_tryon.pth"),
                dtype=dtype,
            )
            _state["predictor"] = {
                "inference": LeffaInference(model=model),
                "transform": LeffaTransform(),
                "parsing": Parsing(
                    atr_path=os.path.join(CKPTS_DIR, "humanparsing/parsing_atr.onnx"),
                    lip_path=os.path.join(CKPTS_DIR, "humanparsing/parsing_lip.onnx"),
                ),
                "openpose": OpenPose(body_model_path=os.path.join(CKPTS_DIR, "openpose/body_pose_model.pth")),
                "densepose": DensePosePredictor(
                    config_path=os.path.join(CKPTS_DIR, "densepose/densepose_rcnn_R_50_FPN_s1x.yaml"),
                    weights_path=os.path.join(CKPTS_DIR, "densepose/model_final_162be9.pkl"),
                ),
                "resize_and_center": resize_and_center,
                "get_agnostic_mask_hd": get_agnostic_mask_hd,
            }
            _state["loaded"] = True
            logger.info("Leffa pipeline loaded (device=%s)", DEVICE)
        except Exception as exc:  # noqa: BLE001 - reported via /health, never cached as success
            _state["error"] = f"{type(exc).__name__}: {exc}"
            logger.exception("Leffa load failed")
        return _state["predictor"]


@app.on_event("startup")
def _startup() -> None:
    threading.Thread(target=_load_predictor, daemon=True).start()


@app.get("/health")
def health() -> dict:
    return {
        "available": bool(_state["loaded"]),
        "device": DEVICE,
        "model_loaded": bool(_state["loaded"]),
        "detail": _state["error"] or ("ready" if _state["loaded"] else "loading"),
    }


@app.post("/generate")
def generate(request: GenerateRequest) -> dict:
    if request.category not in ("tops", "bottoms", "one-pieces", "auto"):
        raise HTTPException(status_code=422, detail="unsupported category")
    if not _generate_lock.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="try-on service busy")
    try:
        predictor = _load_predictor()
        if predictor is None:
            raise HTTPException(status_code=503, detail=f"model unavailable: {_state['error']}")
        import numpy as np

        resize_and_center = predictor["resize_and_center"]
        get_agnostic_mask_hd = predictor["get_agnostic_mask_hd"]

        src_image = resize_and_center(_decode_data_url(request.person_image), 768, 1024).convert("RGB")
        ref_image = resize_and_center(_decode_data_url(request.garment_image), 768, 1024)

        model_parse, _ = predictor["parsing"](src_image.resize((384, 512)))
        keypoints = predictor["openpose"](src_image.resize((384, 512)))
        garment_type = GARMENT_TYPE_BY_CATEGORY.get(request.category, "upper_body")
        mask = get_agnostic_mask_hd(model_parse, keypoints, garment_type).resize((768, 1024))

        seg_array = predictor["densepose"].predict_seg(np.array(src_image))[:, :, ::-1]
        densepose = Image.fromarray(seg_array)

        data = predictor["transform"](
            {
                "src_image": [src_image],
                "ref_image": [ref_image],
                "mask": [mask],
                "densepose": [densepose],
            }
        )
        output = predictor["inference"](
            data,
            ref_acceleration=False,
            num_inference_steps=30,
            guidance_scale=2.5,
            seed=42,
            repaint=False,
        )
        gen_image = output["generated_image"][0]
        buf = io.BytesIO()
        gen_image.convert("RGB").save(buf, format="JPEG", quality=85)
        return {"image": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")}
    finally:
        _generate_lock.release()
