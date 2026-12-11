"""Step 5 integration tests for app.py pipeline, Nagoya seed coverage, and Gradio UI."""

from __future__ import annotations

import pytest

import app
import config
import coverage
import planner


def test_create_app_builds_gradio_blocks() -> None:
    """Gradio Blocks UI (with collapsible top search & bottom results) constructs cleanly."""
    demo = app.create_app()
    assert demo is not None
    assert "名古屋" in app.DEFAULT_CITIES
    assert "札幌" in app.DEFAULT_CITIES


def test_nagoya_april_coverage_and_compare_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nagoya April should pass coverage and show Aug/Nov seasonal mismatches in compare mode."""
    cov = coverage.check("日本", "名古屋", 4)
    assert cov.sufficient is True
    assert cov.total_count >= config.COVERAGE_MIN_TOTAL

    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    monkeypatch.setattr(config, "OPENAI_BASE_URL", "")
    steps = list(
        app.run_pipeline(
            country="日本",
            city="名古屋",
            month=4,
            days=4,
            persona="情侶",
            budget="舒適",
            interests=["攝影", "在地美食", "文化歷史"],
            extra_notes="想去犬山城與吉卜力公園",
            compare_mode=True,
        )
    )
    final = steps[-1]
    assert "通用原則" in final.sources_markdown
    assert "nagoya" in final.sources_markdown or "inuyama" in final.sources_markdown or "ghibli" in final.sources_markdown
    assert "符合季節" in final.filtered_compare_markdown
    assert "混入" in final.unfiltered_compare_markdown
    assert "⚠️ 季節錯置" in final.unfiltered_compare_markdown


def test_pipeline_sapporo_feb_with_compare_and_no_openai_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sapporo Feb + compare mode runs retrieval & comparison even without an OpenAI key."""
    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    monkeypatch.setattr(config, "OPENAI_BASE_URL", "")

    steps = list(
        app.run_pipeline(
            country="日本",
            city="札幌",
            month=2,
            days=4,
            persona="情侶",
            budget="舒適",
            interests=["攝影", "在地美食"],
            extra_notes="",
            compare_mode=True,
        )
    )
    final = steps[-1]
    assert "無法呼叫行程生成模型" in final.itinerary_markdown
    assert "通用原則" in final.sources_markdown
    assert "https://www.sapporo.travel/" in final.sources_markdown
    assert "⚠️ 季節錯置" in final.unfiltered_compare_markdown
    assert "混入" in final.unfiltered_compare_markdown
    assert "符合季節" in final.filtered_compare_markdown


def test_pipeline_sapporo_feb_with_mocked_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    """Full pipeline for Sapporo/Feb/Couple/Comfort succeeds when LLM returns an itinerary."""

    def fake_plan(*args, **kwargs):
        return planner.PlanResult(
            itinerary_markdown="### 1. 【旅程概覽】\n札幌二月四日浪漫雪國之旅 [1]",
            insufficient_data=False,
            used_auto_collected=False,
            has_unconfirmed_dates=False,
            llm_called=True,
            model_used="mock-model",
            sources_summary=[],
        )

    monkeypatch.setattr(planner, "plan", fake_plan)
    steps = list(
        app.run_pipeline(
            country="日本",
            city="札幌",
            month=2,
            days=4,
            persona="情侶",
            budget="舒適",
            interests=["攝影", "在地美食"],
            extra_notes="",
            compare_mode=True,
        )
    )
    final = steps[-1]
    assert final.status_banner.startswith("✅ 行程企劃已完成")
    assert "札幌二月四日浪漫雪國之旅" in final.itinerary_markdown
    assert "通用原則" in final.sources_markdown
    assert "⚠️ 季節錯置" in final.unfiltered_compare_markdown


def test_pipeline_uncovered_city_reports_research_error_without_openai_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Uncovered city without OpenAI key reports research error clearly and does not fabricate."""
    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    steps = list(
        app.run_pipeline(
            country="法國",
            city="里昂",
            month=5,
            days=3,
            persona="情侶",
            budget="舒適",
            interests=["在地美食"],
            extra_notes="",
            compare_mode=False,
        )
    )
    final = steps[-1]
    assert "❌ 自動蒐集失敗" in final.status_banner
    assert "無法自動蒐集資料" in final.itinerary_markdown
    assert "OPENAI_API_KEY" in final.itinerary_markdown
