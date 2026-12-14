"""Optional offline OpenCLIP image embeddings; checkpoint download is never implicit."""

from functools import lru_cache
from pathlib import Path

from app.config import get_settings


@lru_cache(maxsize=1)
def _encoder():
    settings = get_settings()
    checkpoint = settings.openclip_checkpoint_path
    if not settings.openclip_enabled or not settings.openclip_weights_license_confirmed:
        raise RuntimeError("OpenCLIP is disabled until local weight licensing is confirmed")
    if not checkpoint or not Path(checkpoint).is_file():
        raise RuntimeError("OpenCLIP requires locally installed model weights")
    try:
        import open_clip
        import torch
    except ImportError as exc:
        raise RuntimeError("Install optional OpenCLIP dependencies") from exc
    model, _, preprocess = open_clip.create_model_and_transforms(settings.openclip_model, pretrained=None)
    weights = torch.load(checkpoint, map_location="cpu", weights_only=True)
    if isinstance(weights, dict) and "state_dict" in weights:
        weights = weights["state_dict"]
    model.load_state_dict(weights, strict=True)
    model.eval().to("cpu")
    return model, preprocess, torch, f"{settings.openclip_model}:local"


def encode_image(image_path: str | Path) -> tuple[list[float], str]:
    from PIL import Image

    model, preprocess, torch, model_id = _encoder()
    with Image.open(image_path) as image:
        tensor = preprocess(image.convert("RGB")).unsqueeze(0)
    with torch.no_grad():
        vector = model.encode_image(tensor).float()
        vector = vector / vector.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    return vector[0].tolist(), model_id
