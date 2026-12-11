"""Metadata-filtered and unfiltered ChromaDB retrieval for Travel Companion."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Iterable

import config
from ingest import get_chroma_collection

PERSONA_CATEGORY_MAP: dict[str, tuple[str, ...]] = {
    "背包客": ("transport", "budget", "lodging", "food"),
    "親子家庭": ("culture", "food", "lodging", "safety"),
    "銀髮族": ("culture", "lodging", "transport", "food"),
    "情侶": ("photo", "food", "culture", "lodging"),
    "朋友團": ("food", "culture", "photo", "budget"),
    "輕奢享受": ("lodging", "food", "culture", "photo"),
}

INTEREST_CATEGORY_MAP: dict[str, tuple[str, ...]] = {
    "攝影": ("photo",),
    "在地美食": ("food",),
    "特色紀念品": ("souvenir",),
    "文化歷史": ("culture",),
    "自然戶外": ("photo", "culture"),
}


@dataclass(frozen=True)
class RetrievedChunk:
    """A single retrieved knowledge chunk with metadata and similarity distance."""

    id: str
    title: str
    content: str
    scope: str
    country: str
    city: str
    area: str
    month: str
    category: str
    distance: float | None
    source_url: str
    source_type: str
    date_confirmed: str
    auto_collected: str
    collected_at: str
    retrieval_channel: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_month(month: int | str) -> str:
    """Normalize month input to string '1'~'12' or 'all'."""
    text = str(month).strip()
    if text == "all":
        return "all"
    if not text.isdigit() or not (1 <= int(text) <= 12):
        raise ValueError(f"月份必須為 1~12 或 'all'，收到：{month!r}")
    return str(int(text))


def infer_categories(
    persona: str | None = None,
    interests: Iterable[str] | None = None,
) -> list[str]:
    """Infer target knowledge categories from persona and selected interests."""
    ordered: list[str] = []
    if persona and persona in PERSONA_CATEGORY_MAP:
        for cat in PERSONA_CATEGORY_MAP[persona]:
            if cat not in ordered:
                ordered.append(cat)
    if interests:
        for interest in interests:
            for cat in INTEREST_CATEGORY_MAP.get(interest, ()):
                if cat not in ordered:
                    ordered.append(cat)
    if not ordered:
        ordered = ["photo", "food", "culture", "souvenir"]
    return ordered


def build_search_query(
    country: str,
    city: str,
    month: int | str,
    persona: str = "",
    budget: str = "",
    interests: Iterable[str] | None = None,
    extra_notes: str = "",
) -> str:
    """Construct a semantic query string from user travel inputs."""
    parts = [country.strip(), city.strip(), f"{normalize_month(month)}月"]
    if persona:
        parts.append(persona.strip())
    if budget:
        parts.append(f"{budget.strip()}預算")
    if interests:
        parts.extend(i.strip() for i in interests if i and i.strip())
    if extra_notes and extra_notes.strip():
        parts.append(extra_notes.strip())
    return " ".join(p for p in parts if p)


def _run_collection_query(
    collection: Any,
    query_text: str,
    n_results: int,
    where: dict[str, Any] | None,
    channel: str,
) -> list[RetrievedChunk]:
    total_count = collection.count()
    if total_count <= 0 or n_results <= 0:
        return []
    kwargs: dict[str, Any] = {
        "query_texts": [query_text],
        "n_results": min(n_results, total_count),
        "include": ["documents", "metadatas", "distances"],
    }
    if where is not None:
        kwargs["where"] = where

    raw = collection.query(**kwargs)
    ids = (raw.get("ids") or [[]])[0]
    docs = (raw.get("documents") or [[]])[0]
    metas = (raw.get("metadatas") or [[]])[0]
    dists = (raw.get("distances") or [[]])[0]

    chunks: list[RetrievedChunk] = []
    for idx, doc_id in enumerate(ids):
        meta = metas[idx] if idx < len(metas) and metas[idx] else {}
        doc_text = docs[idx] if idx < len(docs) and docs[idx] else ""
        dist = float(dists[idx]) if idx < len(dists) and dists[idx] is not None else None
        chunks.append(
            RetrievedChunk(
                id=str(meta.get("id", doc_id)),
                title=str(meta.get("title", doc_id)),
                content=doc_text,
                scope=str(meta.get("scope", "")),
                country=str(meta.get("country", "")),
                city=str(meta.get("city", "")),
                area=str(meta.get("area", "全區")),
                month=str(meta.get("month", "")),
                category=str(meta.get("category", "")),
                distance=dist,
                source_url=str(meta.get("source_url", "")),
                source_type=str(meta.get("source_type", "web")),
                date_confirmed=str(meta.get("date_confirmed", "true")),
                auto_collected=str(meta.get("auto_collected", "false")),
                collected_at=str(meta.get("collected_at", "")),
                retrieval_channel=channel,
            )
        )
    return chunks


def _deduplicate_chunks(chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Deduplicate chunks by id, preserving order and keeping the lowest distance."""
    by_id: dict[str, RetrievedChunk] = {}
    order: list[str] = []
    for chunk in chunks:
        if chunk.id not in by_id:
            by_id[chunk.id] = chunk
            order.append(chunk.id)
        else:
            existing = by_id[chunk.id]
            if (
                chunk.distance is not None
                and (existing.distance is None or chunk.distance < existing.distance)
            ):
                by_id[chunk.id] = chunk
    return [by_id[cid] for cid in order]


def retrieve(
    country: str,
    city: str,
    month: int | str,
    categories: Iterable[str] | None,
    query: str,
    use_filter: bool = True,
    collection: Any | None = None,
) -> list[RetrievedChunk]:
    """Retrieve relevant travel knowledge with or without metadata filtering.

    When `use_filter=True`:
      1. City queries (`country`, `city`, `month in [month, "all"]`) split into:
         (a) required categories: climate, transport, safety
         (b) persona/interest-derived `categories`
      2. Common query (`scope == "common"`)
      3. Merge and deduplicate. If zero city records match, returns `[]` so the
         planner reports insufficient data instead of relying on generic rules alone.

    When `use_filter=False`:
      Performs pure semantic retrieval without month/metadata filtering for
      comparison mode (demonstrating seasonal mismatch).
    """
    target_month = normalize_month(month)
    col = collection if collection is not None else get_chroma_collection(create_if_missing=True)
    if col.count() == 0:
        return []

    search_text = query.strip() or f"{country} {city} {target_month}月 旅遊"

    if not use_filter:
        unfiltered = _run_collection_query(
            collection=col,
            query_text=search_text,
            n_results=config.RETRIEVAL_UNFILTERED_N,
            where=None,
            channel="unfiltered",
        )
        return _deduplicate_chunks(unfiltered)

    month_values = [target_month] if target_month == "all" else [target_month, "all"]
    base_city_filters: list[dict[str, Any]] = [
        {"country": {"$eq": country.strip()}},
        {"city": {"$eq": city.strip()}},
        {"month": {"$in": month_values}},
    ]

    required_where: dict[str, Any] = {
        "$and": [
            *base_city_filters,
            {"category": {"$in": list(config.REQUIRED_CITY_CATEGORIES)}},
        ]
    }
    city_required = _run_collection_query(
        collection=col,
        query_text=search_text,
        n_results=config.RETRIEVAL_CITY_REQUIRED_N,
        where=required_where,
        channel="city_required",
    )

    valid_interest_cats = [
        c.strip()
        for c in (categories or [])
        if c and c.strip() in config.VALID_CATEGORIES
    ]
    city_interest: list[RetrievedChunk] = []
    if valid_interest_cats:
        interest_where: dict[str, Any] = {
            "$and": [
                *base_city_filters,
                {"category": {"$in": valid_interest_cats}},
            ]
        }
        city_interest = _run_collection_query(
            collection=col,
            query_text=search_text,
            n_results=config.RETRIEVAL_CITY_INTEREST_N,
            where=interest_where,
            channel="city_interest",
        )

    city_merged = _deduplicate_chunks(city_required + city_interest)
    if not city_merged:
        return []

    common_chunks = _run_collection_query(
        collection=col,
        query_text=search_text,
        n_results=config.RETRIEVAL_COMMON_N,
        where={"scope": {"$eq": "common"}},
        channel="common",
    )
    return _deduplicate_chunks(city_merged + common_chunks)


def find_season_mismatches(
    chunks: Iterable[RetrievedChunk],
    target_month: int | str,
) -> list[RetrievedChunk]:
    """Return chunks whose month does not match `target_month` or 'all'."""
    norm_month = normalize_month(target_month)
    allowed = {norm_month, "all"}
    return [c for c in chunks if c.month not in allowed]
