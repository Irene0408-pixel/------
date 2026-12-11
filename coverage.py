"""Knowledge coverage checking for (country, city, month)."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from typing import Any

import config
from ingest import get_chroma_collection
from retriever import normalize_month


@dataclass(frozen=True)
class CoverageResult:
    """Result of checking whether the knowledge base sufficiently covers a city+month."""

    country: str
    city: str
    month: str
    sufficient: bool
    total_count: int
    min_total_required: int
    category_counts: dict[str, int]
    missing_required_categories: list[str]
    auto_collected_count: int
    already_researched: bool
    reason: str


def check(
    country: str,
    city: str,
    month: int | str,
    collection: Any | None = None,
) -> CoverageResult:
    """Check whether ChromaDB has sufficient knowledge for (country, city, month).

    Sufficiency rules (configurable via `config.py` / `.env`):
      - Matches `country`, `city`, and `month in [target_month, "all"]`
      - Total matching records >= `config.COVERAGE_MIN_TOTAL`
      - Each category in `config.COVERAGE_REQUIRED_CATEGORIES` has at least
        `config.COVERAGE_MIN_PER_REQUIRED_CATEGORY` record(s).
    """
    norm_country = country.strip()
    norm_city = city.strip()
    norm_month = normalize_month(month)
    month_values = [norm_month] if norm_month == "all" else [norm_month, "all"]

    col = collection if collection is not None else get_chroma_collection(create_if_missing=True)

    metadatas: list[dict[str, Any]] = []
    if col.count() > 0:
        where: dict[str, Any] = {
            "$and": [
                {"country": {"$eq": norm_country}},
                {"city": {"$eq": norm_city}},
                {"month": {"$in": month_values}},
            ]
        }
        raw = col.get(where=where, include=["metadatas"])
        metadatas = [m for m in (raw.get("metadatas") or []) if isinstance(m, dict)]

    category_counts = Counter(str(m.get("category", "")) for m in metadatas)
    total_count = len(metadatas)

    missing_required: list[str] = []
    for req_cat in config.COVERAGE_REQUIRED_CATEGORIES:
        if category_counts.get(req_cat, 0) < config.COVERAGE_MIN_PER_REQUIRED_CATEGORY:
            missing_required.append(req_cat)

    # Track whether this exact city+month already has auto-collected entries
    # (so we never repeatedly run web research for the same city+month).
    auto_collected_for_month = sum(
        1
        for m in metadatas
        if str(m.get("auto_collected", "false")).lower() == "true"
        and str(m.get("month", "")) == norm_month
    )
    already_researched = auto_collected_for_month > 0

    sufficient = (
        total_count >= config.COVERAGE_MIN_TOTAL and len(missing_required) == 0
    )

    if sufficient:
        reason = (
            f"知識庫已足夠（{norm_country}/{norm_city} {norm_month}月：共 {total_count} 筆，"
            f"必備類別皆已涵蓋）。"
        )
    else:
        reasons: list[str] = []
        if total_count < config.COVERAGE_MIN_TOTAL:
            reasons.append(f"總筆數僅 {total_count} 筆（需 ≥ {config.COVERAGE_MIN_TOTAL} 筆）")
        if missing_required:
            reasons.append(f"缺少必備類別：{', '.join(missing_required)}")
        reason = f"知識庫不足（{norm_country}/{norm_city} {norm_month}月：{'；'.join(reasons)}）。"

    return CoverageResult(
        country=norm_country,
        city=norm_city,
        month=norm_month,
        sufficient=sufficient,
        total_count=total_count,
        min_total_required=config.COVERAGE_MIN_TOTAL,
        category_counts=dict(sorted(category_counts.items())),
        missing_required_categories=missing_required,
        auto_collected_count=auto_collected_for_month,
        already_researched=already_researched,
        reason=reason,
    )
