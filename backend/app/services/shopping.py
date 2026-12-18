"""Authorized product catalogue search (operator-supplied data only).

Products come only from the JSON catalogue at SHOPPING_CATALOGUE_PATH —
never scraped, never invented. Each entry must carry its own embedding
(computed offline by the operator with the same embedding model) plus real
display fields. Without a configured catalogue the provider reports
unconfigured and search returns an honest empty result.
"""

import json
import logging
import math
import os
import threading
from dataclasses import dataclass

from app.config import get_settings

logger = logging.getLogger(__name__)

# Gemini garment type -> catalogue category groups (for filtering).
CATEGORY_GROUPS: dict[str, frozenset[str]] = {
    "tops": frozenset({"top", "tops", "shirt", "t-shirt", "sweater", "hoodie", "jacket", "coat"}),
    "bottoms": frozenset({"bottoms", "pants", "trousers", "jeans", "shorts", "skirt"}),
    "one-pieces": frozenset({"dress", "dresses", "one-piece", "one-pieces", "jumpsuit"}),
}


def _group_of(garment_type: str | None) -> str | None:
    if not garment_type:
        return None
    normalized = garment_type.strip().lower()
    for group, members in CATEGORY_GROUPS.items():
        if normalized in members or normalized == group:
            return group
    return normalized


@dataclass
class ProductHit:
    name: str
    brand: str | None
    price: float | int | None
    currency: str | None
    url: str
    image_url: str | None
    availability: str | None
    category: str | None
    score: float


def _cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


class DisabledCatalogueProvider:
    provider_name = "disabled"

    def is_configured(self) -> bool:
        return False

    def search(self, embedding, category=None, limit=12) -> list[ProductHit]:
        return []


class JsonCatalogueProvider:
    provider_name = "json-catalogue"

    def __init__(self, path: str | None = None):
        self.path = path or get_settings().shopping_catalogue_path
        self._cache: list[dict] | None = None
        self._mtime: float | None = None
        self._lock = threading.Lock()

    def is_configured(self) -> bool:
        return bool(self.path and os.path.isfile(self.path))

    def _load(self) -> list[dict]:
        if not self.is_configured():
            return []
        mtime = os.path.getmtime(self.path)
        if self._cache is not None and self._mtime == mtime:
            return self._cache
        with self._lock:
            if self._cache is not None and self._mtime == mtime:
                return self._cache
            with open(self.path, encoding="utf-8") as fh:
                data = json.load(fh)
            products = [p for p in data if isinstance(p, dict)] if isinstance(data, list) else []
            self._cache = products
            self._mtime = mtime
            logger.info("Loaded shopping catalogue: %d products from %s", len(products), self.path)
            return products

    def search(self, embedding, category=None, limit=12) -> list[ProductHit]:
        if not embedding:
            return []
        wanted_group = _group_of(category)
        hits: list[ProductHit] = []
        for product in self._load():
            p_emb = product.get("embedding")
            if not isinstance(p_emb, list) or not p_emb:
                continue
            p_category = product.get("category")
            if wanted_group and p_category:
                if _group_of(str(p_category)) != wanted_group and str(p_category).strip().lower() != wanted_group:
                    continue
            score = _cosine(list(embedding), [float(v) for v in p_emb])
            hits.append(
                ProductHit(
                    name=str(product.get("name") or "Product"),
                    brand=product.get("brand"),
                    price=product.get("price"),
                    currency=product.get("currency"),
                    url=str(product.get("url") or ""),
                    image_url=product.get("image_url"),
                    availability=product.get("availability"),
                    category=p_category,
                    score=round(score, 4),
                )
            )
        hits.sort(key=lambda h: h.score, reverse=True)
        return hits[:limit]


def get_shopping_provider() -> JsonCatalogueProvider | DisabledCatalogueProvider:
    path = get_settings().shopping_catalogue_path
    if path and os.path.isfile(path):
        return JsonCatalogueProvider(path)
    return DisabledCatalogueProvider()
