"""Step 2 acceptance tests for retriever.py (filtered vs unfiltered)."""

from __future__ import annotations

import pytest

import retriever


def test_filtered_retrieve_respects_month_and_scope() -> None:
    """Filtered mode must only return target month or 'all', and scope city/common."""
    categories = retriever.infer_categories("情侶", ["攝影", "在地美食"])
    query = retriever.build_search_query("日本", "札幌", 2, "情侶", "舒適", ["攝影", "在地美食"])

    results = retriever.retrieve(
        country="日本",
        city="札幌",
        month="2",
        categories=categories,
        query=query,
        use_filter=True,
    )

    assert len(results) > 0, "札幌 2 月檢索結果不應為空"
    for item in results:
        assert item.month in {"2", "all"}, f"出現非 2 月或 all 的資料：{item.id} (month={item.month})"
        assert item.scope in {"city", "common"}, f"非預期 scope：{item.scope}"
        if item.scope == "city":
            assert item.country == "日本"
            assert item.city == "札幌"

    mismatches = retriever.find_season_mismatches(results, "2")
    assert mismatches == [], f"過濾模式不應混入其他月份：{[(m.id, m.month) for m in mismatches]}"


def test_filtered_retrieve_empty_for_unknown_city() -> None:
    """Unknown city must return empty list (never fabricate or return only common)."""
    results = retriever.retrieve(
        country="法國",
        city="不存在的城市XYZ",
        month="5",
        categories=["photo", "food"],
        query="法國 不存在的城市XYZ 5月",
        use_filter=True,
    )
    assert results == []


def test_unfiltered_retrieve_shows_mixed_months() -> None:
    """Unfiltered mode omits month filter and prints which other months leaked in."""
    categories = retriever.infer_categories("情侶", ["攝影", "在地美食"])
    query = retriever.build_search_query("日本", "札幌", 2, "情侶", "舒適", ["攝影", "在地美食"])

    unfiltered = retriever.retrieve(
        country="日本",
        city="札幌",
        month="2",
        categories=categories,
        query=query,
        use_filter=False,
    )
    assert len(unfiltered) > 0

    mismatches = retriever.find_season_mismatches(unfiltered, "2")
    mixed_months = sorted({m.month for m in mismatches})
    print(f"\n[無過濾模式] 總筆數：{len(unfiltered)}，混入其他月份：{mixed_months}（共 {len(mismatches)} 筆）")
    for item in mismatches:
        print(f"  - ⚠️ 季節錯置：{item.id} | month={item.month} | {item.title}")

    assert len(mismatches) > 0, "無過濾模式預期會混入 7 月或 10 月季節干擾資料"


if __name__ == "__main__":
    raise SystemExit(pytest.main(["-s", __file__]))
