import asyncio
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from PIL import Image, UnidentifiedImageError

from app.config import get_settings
from app.database import DbSession
from app.models.item import ClothingItem, ItemStatus
from app.models.item_embedding import ItemEmbedding
from app.models.user import User
from app.services.ai_service import AIService
from app.services.local_image_features import cosine_similarity, dominant_colors
from app.utils.auth import get_current_user
from app.utils.clothing import covered_regions
from app.utils.garment_vocabulary import TYPES
from app.utils.signed_urls import sign_optional

router = APIRouter(prefix="/purchase-compatibility", tags=["Purchase compatibility"])
MAX_PHOTO_BYTES = 10 * 1024 * 1024


@router.post("/check")
async def check_purchase_compatibility(
    db: DbSession,
    user: Annotated[User, Depends(get_current_user)],
    product_photo: Annotated[UploadFile, File()],
    category: Annotated[str | None, Form()] = None,
    color: Annotated[str | None, Form()] = None,
    style: Annotated[str | None, Form()] = None,
    occasion: Annotated[str, Form()] = "casual",
) -> dict:
    image = await product_photo.read(MAX_PHOTO_BYTES + 1)
    if not image or len(image) > MAX_PHOTO_BYTES:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="Product photo must be under 10 MB")
    settings = get_settings()
    try:
        def validate_image() -> None:
            with Image.open(BytesIO(image)) as opened:
                if opened.width * opened.height > settings.max_image_megapixels * 1_000_000:
                    raise ValueError("Image dimensions exceed the limit")
                opened.verify()
        await asyncio.to_thread(validate_image)
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Add a valid clothing photo") from exc
    local_colors = await asyncio.to_thread(dominant_colors, image, limit=3)
    resolved_type = (category or "").strip().lower()
    resolved_color = (color or (local_colors[0] if local_colors else "")).strip().lower()
    confidence = None
    if resolved_type not in TYPES:
        suffix = Path(product_photo.filename or "product.jpg").suffix or ".jpg"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temp:
            temp.write(image)
            image_path = Path(temp.name)
        try:
            tags = await AIService(user_id=user.id).analyze_image(image_path, locale=user.locale)
            if resolved_type not in TYPES:
                resolved_type = tags.type
            resolved_color = resolved_color or tags.primary_color or ""
            confidence = tags.confidence
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Could not identify this garment. Select its category and try again.",
            ) from exc
        finally:
            image_path.unlink(missing_ok=True)
    if resolved_type not in TYPES:
        raise HTTPException(status_code=422, detail="Select or identify a supported garment category")

    items = (await db.scalars(select(ClothingItem).where(
        ClothingItem.user_id == user.id,
        ClothingItem.status == ItemStatus.ready,
        ClothingItem.is_archived.is_(False),
    ))).all()
    if not items:
        return {
            "category": resolved_type, "color": resolved_color, "occasion": occasion,
            "matches": [], "preview_type": "wardrobe_compatibility",
            "message": "Add wardrobe pieces to compare a potential purchase.",
        }

    product_vector = None
    visual_scores: dict[str, float] = {}
    if settings.openclip_enabled:
        try:
            from app.services.openclip_service import encode_image
            with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as temp:
                temp.write(image)
                vector_path = Path(temp.name)
            try:
                product_vector, model_id = await asyncio.to_thread(encode_image, vector_path)
            finally:
                vector_path.unlink(missing_ok=True)
            embeddings = (await db.scalars(select(ItemEmbedding).where(
                ItemEmbedding.user_id == user.id, ItemEmbedding.model == model_id
            ))).all()
            visual_scores = {
                str(row.item_id): max(0.0, cosine_similarity(product_vector, row.vector))
                for row in embeddings
            }
        except Exception:
            # Metadata scoring remains useful when optional local weights are unavailable.
            visual_scores = {}

    source_regions = covered_regions([resolved_type], {resolved_type: resolved_type})
    matches = []
    neutral = {"black", "white", "gray", "grey", "navy", "beige", "cream", "brown", "tan"}
    for item in items:
        item_type = (item.type or "").lower()
        item_regions = covered_regions([item.id], {item.id: item_type})
        complementary = bool(item_regions - source_regions) if source_regions else True
        item_color = (item.primary_color or "").lower()
        color_match = 0.8 if not resolved_color or not item_color else (
            1.0 if item_color == resolved_color else
            0.78 if item_color in neutral or resolved_color in neutral else 0.45
        )
        style_match = 0.7 if not style or not item.style else (1.0 if style.lower() in item.style else 0.5)
        formality_match = 0.8 if not item.formality else (
            1.0 if occasion.lower() in item.formality or item.formality in occasion.lower() else 0.6
        )
        visual = visual_scores.get(str(item.id))
        score = 36 * float(complementary) + 24 * color_match + 14 * style_match + 11 * formality_match
        if visual is not None:
            score += 15 * visual
        else:
            score += 15 * (0.65 if complementary else 0.3)
        reasons = []
        reasons.append("Pairs with a different wardrobe role" if complementary else "Shares a wardrobe role")
        if resolved_color and (item_color in neutral or resolved_color in neutral):
            reasons.append("Neutral tones make the colors easy to combine")
        if visual is not None and visual >= 0.7:
            reasons.append("Strong local visual similarity")
        matches.append({
            "item_id": str(item.id),
            "title": item.name or " ".join(value for value in [item.primary_color, item.type] if value),
            "image_url": sign_optional(item.medium_path or item.image_path),
            "thumbnail_url": sign_optional(item.thumbnail_path),
            "score": round(min(100, score)),
            "visual_similarity": round(visual, 4) if visual is not None else None,
            "reasons": reasons,
        })
    matches.sort(key=lambda row: row["score"], reverse=True)
    return {
        "category": resolved_type, "color": resolved_color, "occasion": occasion,
        "analysis_confidence": confidence, "matches": matches[:10],
        "preview_type": "wardrobe_compatibility",
        "message": "Compatibility estimate from your wardrobe; this is not a virtual try-on or fit prediction.",
    }
