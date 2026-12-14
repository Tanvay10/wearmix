import json
import logging
import re
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.models.item import ClothingItem, ItemStatus
from app.models.outfit import (
    PAIRING_OCCASION,
    PAIRING_SOURCE_CLAUSE,
    FamilyOutfitRating,
    Outfit,
    OutfitItem,
    OutfitSource,
    OutfitStatus,
)
from app.models.user import User
from app.services.ai_service import AIResponseTruncatedError, AIService, require_internal_ai
from app.utils.clothing import covered_regions, deduplicate_by_body_slot, missing_regions
from app.utils.errors import Coded, CodedValueError
from app.utils.garment_vocabulary import render_outfit_prompt
from app.utils.prompts import load_prompt, picked_item_ids
from app.utils.timezone import get_user_today

logger = logging.getLogger(__name__)

PAIRING_PROMPT_TEMPLATE = render_outfit_prompt(load_prompt("item_pairing"))


class PairingService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_source_item(self, user_id: UUID, item_id: UUID) -> ClothingItem | None:
        result = await self.db.execute(
            select(ClothingItem).where(
                and_(
                    ClothingItem.id == item_id,
                    ClothingItem.user_id == user_id,
                    ClothingItem.status == ItemStatus.ready,
                    ClothingItem.is_archived.is_(False),
                )
            )
        )
        return result.scalar_one_or_none()

    async def get_available_items(self, user: User, exclude_item_id: UUID) -> list[ClothingItem]:
        # An excluded source item is still allowed, because choosing it is an explicit action.
        skip_ids = {exclude_item_id}
        if user.preferences and user.preferences.excluded_item_ids:
            skip_ids.update(user.preferences.excluded_item_ids)
        query = select(ClothingItem).where(
            and_(
                ClothingItem.user_id == user.id,
                ClothingItem.status == ItemStatus.ready,
                ClothingItem.is_archived.is_(False),
                ClothingItem.id.notin_(skip_ids),
            )
        ).order_by(ClothingItem.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    def _format_item_description(self, item: ClothingItem) -> str:
        parts = []

        # Type and subtype
        item_type = item.type or "item"
        if item.subtype:
            parts.append(f"{item.subtype} ({item_type})")
        else:
            parts.append(item_type)

        # Colors
        if item.colors and len(item.colors) > 1:
            parts.append(f"colors: {', '.join(item.colors)}")
        elif item.primary_color:
            parts.append(item.primary_color)

        # Pattern
        if item.pattern and item.pattern != "solid":
            parts.append(item.pattern)

        # Material
        if item.material:
            parts.append(item.material)

        # Formality
        if item.formality:
            parts.append(item.formality)

        # Name if set
        if item.name:
            parts.insert(0, f'"{item.name}"')

        return " | ".join(parts)

    def _format_items_for_prompt(
        self, source_item: ClothingItem, items: list[ClothingItem]
    ) -> tuple[str, str, int, dict[int, UUID]]:
        items = items[: get_settings().ai_max_items_in_prompt]
        # Source item is always number 1
        source_number = 1
        source_description = self._format_item_description(source_item)

        number_map: dict[int, UUID] = {source_number: source_item.id}
        lines = []

        for i, item in enumerate(items, 2):
            number_map[i] = item.id
            desc = self._format_item_description(item)
            lines.append(f"[{i}] {desc}")

        items_text = "\n".join(lines)
        return source_description, items_text, source_number, number_map

    def _parse_ai_response(self, content: str) -> list[dict]:
        def strip_comments(json_str: str) -> str:
            json_str = re.sub(r"//[^\n]*", "", json_str)
            json_str = re.sub(r"/\*[\s\S]*?\*/", "", json_str)
            return json_str

        # Try direct JSON parse
        try:
            result = json.loads(content.strip())
            if isinstance(result, list):
                return result
            # If it's a dict with pairings array
            if isinstance(result, dict) and "pairings" in result:
                return result["pairings"]
            return [result]
        except json.JSONDecodeError:
            pass

        # Try with comments stripped
        try:
            result = json.loads(strip_comments(content.strip()))
            if isinstance(result, list):
                return result
            return [result]
        except json.JSONDecodeError:
            pass

        # Try extracting JSON from markdown code block
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", content)
        if json_match:
            extracted = json_match.group(1)
            try:
                result = json.loads(extracted)
                if isinstance(result, list):
                    return result
                return [result]
            except json.JSONDecodeError:
                pass

        # Try finding JSON array with balanced brackets
        start_idx = content.find("[")
        if start_idx != -1:
            bracket_count = 0
            for i, char in enumerate(content[start_idx:], start_idx):
                if char == "[":
                    bracket_count += 1
                elif char == "]":
                    bracket_count -= 1
                    if bracket_count == 0:
                        json_str = content[start_idx : i + 1]
                        try:
                            result = json.loads(json_str)
                            if isinstance(result, list):
                                return result
                        except json.JSONDecodeError:
                            break

        raise ValueError(f"Could not parse AI response as JSON: {content[:200]}")

    async def generate_pairings(
        self,
        user: User,
        source_item_id: UUID,
        num_pairings: int = 3,
    ) -> list[Outfit]:
        local_mode = get_settings().pairing_recommendation_mode == "local"
        if not local_mode:
            require_internal_ai("text")

        num_pairings = max(1, min(5, num_pairings))

        # Get source item
        source_item = await self.get_source_item(user.id, source_item_id)
        if not source_item:
            raise CodedValueError(
                "Source item not found or not available", code="SOURCE_ITEM_UNAVAILABLE"
            )

        # Get available items
        available_items = await self.get_available_items(user, source_item_id)
        if len(available_items) < 1:
            raise InsufficientItemsError(
                "Not enough items in wardrobe for pairing. Add more items."
            )

        # Get user preferences for AI endpoints
        preferences = user.preferences
        ai_endpoints = None
        if preferences and preferences.ai_endpoints:
            ai_endpoints = preferences.ai_endpoints
        ai_service = AIService(endpoints=ai_endpoints, user_id=user.id) if not local_mode else None

        # Format items for prompt
        source_desc, items_text, source_num, number_map = self._format_items_for_prompt(
            source_item, available_items
        )

        # Build prompt
        prompt = PAIRING_PROMPT_TEMPLATE.format(
            source_number=source_num,
            source_description=source_desc,
            items_text=items_text,
            num_pairings=num_pairings,
        )

        logger.info(
            f"Generating {num_pairings} pairings for user {user.id}, "
            f"source item: {source_item_id}, available items: {len(available_items)}"
        )

        if local_mode:
            pairings_data = self._rank_local_pairings(source_item, available_items, number_map, num_pairings)
        else:
            try:
                result = await ai_service.generate_text(prompt, return_metadata=True, max_tokens=650)
                pairings_data = self._parse_ai_response(result.content)
            except HTTPException:
                raise
            except AIResponseTruncatedError as exc:
                raise AIGenerationError(str(exc), code="AI_RESPONSE_EMPTY", max_tokens=exc.max_tokens) from exc
            except Exception as exc:
                logger.error("AI pairing generation failed: %s", type(exc).__name__)
                raise AIGenerationError("AI service is not available. Check your AI endpoint configuration.") from exc

        # Create outfit records for each pairing
        created_outfits = []
        user_today = get_user_today(user)

        # Build type map for body-slot validation
        item_type_map: dict[UUID, str] = {source_item.id: (source_item.type or "").lower()}
        for item in available_items:
            item_type_map[item.id] = (item.type or "").lower()

        for pairing in pairings_data[:num_pairings]:
            valid_ids = picked_item_ids(pairing.get("items"), number_map)

            # Ensure source item is included
            if source_item.id not in valid_ids:
                valid_ids.insert(0, source_item.id)

            # Deduplicate by body slot (e.g. prevent shorts + pants). The source item is
            # mandatory: a full-body garment claims both the top and bottom slots first, so
            # without this the source would be dropped and the pairing persisted without the
            # item it is supposed to feature.
            picked_regions = covered_regions(valid_ids, item_type_map)
            valid_ids = deduplicate_by_body_slot(
                valid_ids, item_type_map, mandatory_item_ids={source_item.id}
            )
            # Dedup must not leave the top or bottom bare where the model had covered it: a
            # dress dropped for a shirt source would leave the outfit with no bottom.
            if covered_regions(valid_ids, item_type_map) != picked_regions:
                logger.warning("Pairing silhouette does not fit the source item, skipping")
                continue

            if len(valid_ids) < 2:
                logger.warning("Pairing has too few valid items, skipping")
                continue

            # Create outfit
            outfit = Outfit(
                user_id=user.id,
                occasion=PAIRING_OCCASION,
                scheduled_for=user_today,
                source=OutfitSource.pairing,
                source_item_id=source_item_id,
                status=OutfitStatus.pending,
                reasoning=pairing.get("headline"),
                style_notes=pairing.get("styling_tip"),
                ai_raw_response=pairing,
            )
            self.db.add(outfit)
            await self.db.flush()

            # Add outfit items
            for position, item_id in enumerate(valid_ids):
                outfit_item = OutfitItem(
                    outfit_id=outfit.id,
                    item_id=item_id,
                    position=position,
                )
                self.db.add(outfit_item)

            created_outfits.append(outfit)

        await self.db.commit()

        # Reload with relationships
        loaded_outfits = []
        for outfit in created_outfits:
            result = await self.db.execute(
                select(Outfit)
                .where(Outfit.id == outfit.id)
                .options(
                    selectinload(Outfit.items).selectinload(OutfitItem.item),
                    selectinload(Outfit.feedback),
                    selectinload(Outfit.source_item),
                    selectinload(Outfit.family_ratings).selectinload(FamilyOutfitRating.user),
                )
            )
            loaded_outfits.append(result.scalar_one())

        logger.info(f"Created {len(loaded_outfits)} pairings for item {source_item_id}")
        return loaded_outfits

    def _rank_local_pairings(
        self, source: ClothingItem, items: list[ClothingItem],
        number_map: dict[int, UUID], count: int,
    ) -> list[dict]:
        item_types = {
            source.id: (source.type or "").lower(),
            **{item.id: (item.type or "").lower() for item in items},
        }
        id_to_number = {item_id: number for number, item_id in number_map.items()}
        source_regions = covered_regions([source.id], item_types)
        needed = missing_regions([source.id], item_types)
        neutrals = {"black", "white", "gray", "grey", "navy", "beige", "cream", "brown", "tan"}

        def score(item: ClothingItem) -> float:
            regions = covered_regions([item.id], item_types)
            gain = len(regions - source_regions)
            colors_a = set(source.colors or ([source.primary_color] if source.primary_color else []))
            colors_b = set(item.colors or ([item.primary_color] if item.primary_color else []))
            color_score = 1.0 if not colors_a or not colors_b else (
                1.2 if colors_a & colors_b else 0.9 if colors_a & neutrals or colors_b & neutrals else 0.25
            )
            styles_a, styles_b = set(source.style or []), set(item.style or [])
            style_score = 1.0 if not styles_a or not styles_b or styles_a & styles_b else 0.55
            formality_score = 1.0 if not source.formality or not item.formality or source.formality == item.formality else 0.45
            seasons_a, seasons_b = set(source.season or []), set(item.season or [])
            season_score = 1.0 if not seasons_a or not seasons_b or "all-season" in seasons_a | seasons_b or seasons_a & seasons_b else 0.4
            fresh_score = 1 / (1 + max(0, item.wear_count or 0) * 0.04)
            return gain * 3 + color_score * 2 + style_score + formality_score + season_score + fresh_score

        ranked = sorted(items, key=score, reverse=True)
        results: list[dict] = []
        previously_used: set[UUID] = set()
        for _ in range(count):
            selected = [source.id]
            for region in needed:
                options = sorted(
                    (item for item in ranked if region in covered_regions([item.id], item_types)),
                    key=lambda item: (item.id in previously_used, -score(item)),
                )
                for item in options:
                    trial = deduplicate_by_body_slot(
                        [*selected, item.id], item_types, mandatory_item_ids={source.id}
                    )
                    if region in covered_regions(trial, item_types):
                        selected = trial
                        break
            selected = deduplicate_by_body_slot(selected, item_types, mandatory_item_ids={source.id})
            if len(selected) < 2:
                fallback = next((item for item in ranked if item.id not in selected), None)
                if fallback:
                    selected.append(fallback.id)
            previously_used.update(selected)
            color = (source.primary_color or "").title()
            garment = (source.subtype or source.type or "piece").replace("-", " ").title()
            results.append({
                "items": [id_to_number[item_id] for item_id in selected if item_id in id_to_number],
                "headline": f"{color} {garment} Pairing".strip() if color else f"{garment} Pairing",
                "styling_tip": "Keep the palette balanced and match the formality of your anchor piece.",
            })
        return results

    async def get_pairings_for_item(
        self,
        user_id: UUID,
        source_item_id: UUID,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[Outfit], int]:
        # Base query
        base_query = select(Outfit).where(
            and_(
                Outfit.user_id == user_id,
                PAIRING_SOURCE_CLAUSE,
                Outfit.source_item_id == source_item_id,
            )
        )

        # Count
        count_result = await self.db.execute(
            select(Outfit.id).where(
                and_(
                    Outfit.user_id == user_id,
                    PAIRING_SOURCE_CLAUSE,
                    Outfit.source_item_id == source_item_id,
                )
            )
        )
        total = len(count_result.all())

        # Fetch with pagination
        query = (
            base_query.options(
                selectinload(Outfit.items).selectinload(OutfitItem.item),
                selectinload(Outfit.feedback),
                selectinload(Outfit.source_item),
                selectinload(Outfit.family_ratings).selectinload(FamilyOutfitRating.user),
            )
            .order_by(Outfit.created_at.desc(), Outfit.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        result = await self.db.execute(query)
        outfits = list(result.scalars().all())

        return outfits, total

    async def get_all_pairings(
        self,
        user_id: UUID,
        page: int = 1,
        page_size: int = 20,
        source_type: str | None = None,
        item_id: UUID | None = None,
    ) -> tuple[list[Outfit], int]:
        # Base conditions
        conditions = [
            Outfit.user_id == user_id,
            PAIRING_SOURCE_CLAUSE,
        ]

        # Filter by source item type if specified
        if source_type:
            conditions.append(Outfit.source_item.has(ClothingItem.type == source_type))

        if item_id is not None:
            conditions.append(Outfit.items.any(OutfitItem.item_id == item_id))

        # Count
        count_query = select(Outfit.id).where(and_(*conditions))
        count_result = await self.db.execute(count_query)
        total = len(count_result.all())

        # Fetch with pagination
        query = (
            select(Outfit)
            .where(and_(*conditions))
            .options(
                selectinload(Outfit.items).selectinload(OutfitItem.item),
                selectinload(Outfit.feedback),
                selectinload(Outfit.source_item),
                selectinload(Outfit.family_ratings).selectinload(FamilyOutfitRating.user),
            )
            .order_by(Outfit.created_at.desc(), Outfit.id.asc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        result = await self.db.execute(query)
        outfits = list(result.scalars().all())

        return outfits, total


class InsufficientItemsError(Coded, Exception):
    code = "INSUFFICIENT_ITEMS_FOR_PAIRING"


class AIGenerationError(Coded, Exception):
    code = "AI_SERVICE_UNAVAILABLE"
