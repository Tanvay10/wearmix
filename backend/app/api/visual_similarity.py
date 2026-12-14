from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.database import DbSession
from app.models.item import ClothingItem, ItemStatus
from app.models.item_embedding import ItemEmbedding
from app.models.user import User
from app.services.local_image_features import cosine_similarity
from app.utils.auth import get_current_user

router = APIRouter(prefix="/items", tags=["Items"])


@router.get("/{item_id}/similar-visual")
async def similar_visual_items(
    item_id: UUID,
    db: DbSession,
    current_user: Annotated[User, Depends(get_current_user)],
) -> dict:
    source = await db.scalar(select(ItemEmbedding).where(
        ItemEmbedding.item_id == item_id,
        ItemEmbedding.user_id == current_user.id,
    ))
    if source is None:
        raise HTTPException(status_code=404, detail="Visual embedding is not available for this item")
    rows = (await db.scalars(select(ItemEmbedding).where(
        ItemEmbedding.user_id == current_user.id,
        ItemEmbedding.model == source.model,
        ItemEmbedding.item_id != item_id,
    ))).all()
    item_ids = [row.item_id for row in rows]
    owned = set((await db.scalars(select(ClothingItem.id).where(
        ClothingItem.id.in_(item_ids or [item_id]),
        ClothingItem.user_id == current_user.id,
        ClothingItem.status == ItemStatus.ready,
        ClothingItem.is_archived.is_(False),
    ))).all())
    matches = [
        {"item_id": str(row.item_id), "similarity": round(cosine_similarity(source.vector, row.vector), 4)}
        for row in rows if row.item_id in owned
    ]
    matches.sort(key=lambda result: result["similarity"], reverse=True)
    return {"item_id": str(item_id), "matches": matches[:20], "model": source.model}
