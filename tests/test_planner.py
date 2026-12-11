"""Step 4 unit tests for planner.py (Block B loading & empty-retrieval guard)."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

import config
import planner
from retriever import RetrievedChunk


def _sample_chunks(auto_collected: str = "false", date_confirmed: str = "true") -> list[RetrievedChunk]:
    return [
        RetrievedChunk(
            id="japan-sapporo-02-climate-weather",
            title="札幌 2 月冬季氣候與日照特徵",
            content="二月札幌白天均溫約 0°C，夜間約 -6°C 至 -9°C，下午 17:00 天黑。",
            scope="city",
            country="日本",
            city="札幌",
            area="全區",
            month="2",
            category="climate",
            distance=0.25,
            source_url="https://www.sapporo.travel/",
            source_type="web",
            date_confirmed=date_confirmed,
            auto_collected=auto_collected,
            collected_at="2026-12-09",
            retrieval_channel="city_required",
        ),
        RetrievedChunk(
            id="common-all-all-layering-clothing",
            title="洋蔥式穿搭與鞋款原則",
            content="採排汗、保暖、防風防水三層穿搭，鞋子選防滑好走款。",
            scope="common",
            country="all",
            city="all",
            area="全區",
            month="all",
            category="climate",
            distance=0.35,
            source_url="internal",
            source_type="general-guidance",
            date_confirmed="true",
            auto_collected="false",
            collected_at="2026-12-09",
            retrieval_channel="common",
        ),
    ]


def test_load_block_b_only_loads_section_b() -> None:
    """Block B loader must include B1..B6 and exclude Block A rules."""
    block_b = planner.load_block_b()
    assert block_b.startswith("# 區塊 B")
    for section in ("## B1.", "## B2.", "## B3.", "## B4.", "## B5.", "## B6."):
        assert section in block_b
    assert "# 區塊 A｜開發規則" not in block_b
    assert "## A1." not in block_b


def test_empty_retrieval_does_not_call_llm() -> None:
    """When retrieved chunks list is empty, planner must NOT invoke the LLM."""
    called = {"count": 0}

    class SpyCompletions:
        def create(self, **kwargs):
            called["count"] += 1
            raise AssertionError("檢索為空時不應呼叫 LLM")

    spy_client = SimpleNamespace(chat=SimpleNamespace(completions=SpyCompletions()))

    result = planner.plan(
        country="法國",
        city="里昂",
        month=5,
        days=3,
        persona="情侶",
        budget="舒適",
        interests=["在地美食"],
        extra_notes="",
        chunks=[],
        client=spy_client,
    )

    assert result.insufficient_data is True
    assert result.llm_called is False
    assert called["count"] == 0
    assert "資料不足" in result.itinerary_markdown


def test_plan_builds_grounded_prompt_and_invokes_llm() -> None:
    """Planner passes Block B in system prompt, numbered citations, and general-guidance label."""
    captured: dict = {}

    class FakeCompletions:
        def create(self, **kwargs):
            captured["model"] = kwargs["model"]
            captured["messages"] = kwargs["messages"]
            return SimpleNamespace(
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(content="### 1. 【旅程概覽】\n札幌二月浪漫之旅 [1][2]")
                    )
                ]
            )

    fake_client = SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions()))
    chunks = _sample_chunks(auto_collected="true", date_confirmed="false")

    result = planner.plan(
        country="日本",
        city="札幌",
        month="2",
        days=4,
        persona="情侶",
        budget="舒適",
        interests=["攝影", "在地美食"],
        extra_notes="想看夜景",
        chunks=chunks,
        client=fake_client,
    )

    assert result.insufficient_data is False
    assert result.llm_called is True
    assert result.used_auto_collected is True
    assert result.has_unconfirmed_dates is True
    assert captured["model"] == config.OPENAI_PLANNER_MODEL

    sys_msg = captured["messages"][0]["content"]
    user_msg = captured["messages"][1]["content"]
    assert "## B2. 固定輸出結構" in sys_msg
    assert "[1] 標題：札幌 2 月冬季氣候與日照特徵" in user_msg
    assert "[2] 標題：洋蔥式穿搭與鞋款原則" in user_msg
    assert "來源：通用原則" in user_msg
    assert "auto_collected=true" in user_msg
    assert "date_confirmed 為 false" in user_msg


def test_plan_errors_when_api_key_invalid(monkeypatch: pytest.MonkeyPatch) -> None:
    """Missing/non-OpenAI API key without OPENAI_BASE_URL must raise PlannerError."""
    monkeypatch.setattr(config, "OPENAI_API_KEY", "")
    monkeypatch.setattr(config, "OPENAI_BASE_URL", "")
    with pytest.raises(planner.PlannerError, match="API Key"):
        planner.plan(
            country="日本",
            city="札幌",
            month=2,
            days=3,
            persona="情侶",
            budget="舒適",
            interests=[],
            extra_notes="",
            chunks=_sample_chunks(),
        )
