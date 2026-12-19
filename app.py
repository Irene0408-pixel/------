"""Gradio web application for the Seasonal Travel Companion (Metadata-Filtered RAG)."""

from __future__ import annotations

from dataclasses import dataclass
import html
import os
from typing import Iterable, Iterator

import gradio as gr

import config
import coverage
import ingest
import planner
import researcher
import retriever

PERSONA_CHOICES = ["背包客", "親子家庭", "銀髮族", "情侶", "朋友團", "輕奢享受"]
BUDGET_CHOICES = ["經濟", "舒適", "奢華"]
INTEREST_CHOICES = ["攝影", "在地美食", "特色紀念品", "文化歷史", "自然戶外"]
DEFAULT_COUNTRIES = ["日本"]
DEFAULT_CITIES = ["札幌", "名古屋"]

JOURNAL_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Noto+Serif+TC:wght@600;700&family=Noto+Sans+TC:wght@400;500;700&display=swap');

:root, body, .dark {
  color-scheme: light;
  --rose-quartz: #F7CAC9;
  --rose-deep: #B5696E;
  --rose-soft: #FDF2F2;
  --serenity: #92A8D1;
  --serenity-deep: #5C77A8;
  --serenity-soft: #EEF3FA;
  --bg-canvas: linear-gradient(160deg, #FDF6F6 0%, #F7F9FD 55%, #F2F5FB 100%);
  --card-bg: #FFFFFF;
  --card-border: #DCE3F0;
  --ink-main: #2A2F3A;
  --ink-muted: #616B7C;
  --body-text-color: #2A2F3A;
  --block-label-text-color: #4A5568;
  --block-title-text-color: #2A2F3A;
  --input-background-fill: #FFFFFF;
  --background-fill-primary: #FFFFFF;
  --background-fill-secondary: #F8FAFC;
}

body, .gradio-container {
  background: var(--bg-canvas) !important;
  color: var(--ink-main) !important;
  font-family: "Noto Sans TC", -apple-system, BlinkMacSystemFont, "PingFang TC", sans-serif !important;
}

.gradio-container {
  max-width: 1180px !important;
  margin: 0 auto !important;
  padding: 20px 24px 40px 24px !important;
}

.hero-journal {
  background: linear-gradient(135deg, rgba(247, 202, 201, 0.34) 0%, rgba(255, 255, 255, 0.92) 48%, rgba(146, 168, 209, 0.30) 100%);
  border: 1px solid #E2D9E6;
  border-radius: 18px;
  padding: 22px 26px;
  margin-bottom: 16px;
  box-shadow: 0 8px 24px rgba(146, 168, 209, 0.14);
}

.hero-badge {
  display: inline-block;
  background: linear-gradient(90deg, var(--rose-soft) 0%, var(--serenity-soft) 100%);
  color: var(--serenity-deep);
  border: 1px solid var(--serenity);
  font-size: 12px;
  font-weight: 600;
  padding: 3px 12px;
  border-radius: 999px;
  letter-spacing: 0.04em;
  margin-bottom: 8px;
}

.hero-title {
  font-family: "Noto Serif TC", "Noto Sans TC", serif;
  font-size: 28px;
  font-weight: 700;
  color: var(--ink-main);
  margin: 0 0 6px 0;
}

.hero-subtitle {
  font-size: 14px;
  color: var(--ink-muted);
  margin: 0;
  line-height: 1.65;
}

.search-accordion {
  background: var(--card-bg) !important;
  border: 1px solid var(--card-border) !important;
  border-top: 3px solid var(--rose-quartz) !important;
  border-radius: 16px !important;
  box-shadow: 0 6px 20px rgba(146, 168, 209, 0.10) !important;
  margin-bottom: 18px !important;
  overflow: hidden !important;
}

.search-accordion label,
.search-accordion span,
.search-accordion input,
.search-accordion textarea,
.search-accordion button {
  color: var(--ink-main) !important;
}

.results-card {
  background: var(--card-bg) !important;
  border: 1px solid var(--card-border) !important;
  border-top: 3px solid var(--serenity) !important;
  border-radius: 16px !important;
  padding: 18px 22px !important;
  box-shadow: 0 8px 24px rgba(146, 168, 209, 0.12) !important;
}

.status-pill-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  background: linear-gradient(90deg, var(--rose-soft) 0%, var(--serenity-soft) 100%);
  border: 1px solid #DFD9E8;
  border-radius: 12px;
  padding: 12px 16px;
  margin-bottom: 12px;
}

.status-main-text {
  font-weight: 600;
  font-size: 14px;
  color: var(--ink-main);
}

.trip-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.trip-tag {
  background: var(--card-bg);
  border: 1px solid #D8DFEC;
  color: var(--ink-muted);
  font-size: 12px;
  padding: 2px 10px;
  border-radius: 999px;
}

.trip-tag-accent {
  background: var(--rose-soft);
  border-color: var(--rose-quartz);
  color: var(--rose-deep);
  font-weight: 600;
}

.journal-markdown table {
  width: 100%;
  border-collapse: collapse;
  margin: 12px 0;
  font-size: 14px;
}

.journal-markdown th {
  background: var(--serenity-soft) !important;
  color: var(--serenity-deep) !important;
  font-weight: 600;
  text-align: left;
  padding: 10px 12px;
  border-bottom: 2px solid var(--serenity);
}

.journal-markdown td {
  padding: 9px 12px;
  border-bottom: 1px solid #EDF1F7;
}

.journal-markdown tr:hover td {
  background: #FAFBFD;
}

.journal-markdown blockquote {
  border-left: 4px solid var(--rose-quartz);
  background: var(--rose-soft);
  padding: 10px 14px;
  border-radius: 0 10px 10px 0;
  margin: 10px 0;
}

.primary-action-btn button,
.search-accordion .primary-action-btn button {
  background: linear-gradient(135deg, #88A1CF 0%, #6A86BA 100%) !important;
  border: 1px solid #6A86BA !important;
  color: #FFFFFF !important;
  font-weight: 600 !important;
  border-radius: 10px !important;
  min-height: 44px !important;
  box-shadow: 0 4px 12px rgba(106, 134, 186, 0.28) !important;
}

.primary-action-btn button:hover {
  background: linear-gradient(135deg, #D99B9A 0%, #7C95C4 100%) !important;
  border-color: #7C95C4 !important;
}
"""


@dataclass(frozen=True)
class PipelineOutput:
    """Structured output used both by Gradio UI and automated tests."""

    status_banner: str
    itinerary_markdown: str
    sources_markdown: str
    filtered_compare_markdown: str
    unfiltered_compare_markdown: str


def _format_source_cell(chunk: retriever.RetrievedChunk) -> str:
    if chunk.source_url.strip() == "internal" or chunk.source_type.strip() == "general-guidance":
        return "通用原則"
    url = chunk.source_url.strip()
    return f"[官方／來源連結]({url})"


def _format_distance(dist: float | None) -> str:
    if dist is None:
        return "-"
    return f"{dist:.4f}"


def _render_status_html(
    status_text: str,
    country: str = "",
    city: str = "",
    month: int | str = "",
    days: int | str = "",
    persona: str = "",
    budget: str = "",
    compare_mode: bool = False,
) -> str:
    tags: list[str] = []
    if country and city:
        tags.append(f'<span class="trip-tag trip-tag-accent">📍 {html.escape(country)} · {html.escape(city)}</span>')
    if month:
        tags.append(f'<span class="trip-tag">🗓️ {html.escape(str(month))} 月</span>')
    if days:
        tags.append(f'<span class="trip-tag">⏱️ {html.escape(str(days))} 天</span>')
    if persona:
        tags.append(f'<span class="trip-tag">🧳 {html.escape(persona)}</span>')
    if budget:
        tags.append(f'<span class="trip-tag">💳 {html.escape(budget)}</span>')
    if compare_mode:
        tags.append('<span class="trip-tag trip-tag-accent">⚖️ 比較模式</span>')

    return (
        '<div class="status-pill-bar">'
        f'<div class="status-main-text">{html.escape(status_text)}</div>'
        f'<div class="trip-tags">{"".join(tags)}</div>'
        "</div>"
    )


def format_sources_panel(chunks: list[retriever.RetrievedChunk]) -> str:
    """Format the retrieved sources panel (title, area, month, category, distance, source, auto_collected)."""
    if not chunks:
        return "（無檢索資料）"

    has_auto = any(c.auto_collected.lower() == "true" for c in chunks)
    lines: list[str] = []
    if has_auto:
        lines.append("> ⚠️ **此城市資料為自動蒐集，未經人工審核**\n")

    lines.extend(
        [
            "| # | 標題 | 區域 (area) | 月份 | 類別 | 距離 | 來源連結 | 自動蒐集 |",
            "|---:|---|---|---:|---|---:|---|---|",
        ]
    )
    for idx, c in enumerate(chunks, start=1):
        auto_badge = "🤖 是 (`auto_collected`)" if c.auto_collected.lower() == "true" else "否（人工／種子）"
        title_safe = c.title.replace("|", "\\|")
        area_safe = c.area.replace("|", "\\|")
        lines.append(
            f"| {idx} | {title_safe} | {area_safe} | {c.month} | `{c.category}` | "
            f"{_format_distance(c.distance)} | {_format_source_cell(c)} | {auto_badge} |"
        )
    return "\n".join(lines)


def format_comparison_panels(
    filtered_chunks: list[retriever.RetrievedChunk],
    unfiltered_chunks: list[retriever.RetrievedChunk],
    target_month: int | str,
) -> tuple[str, str]:
    """Render side-by-side filtered vs unfiltered retrieval panels with mismatch stats."""
    norm_month = retriever.normalize_month(target_month)

    if not filtered_chunks:
        filtered_md = f"### ✅ 有過濾檢索（目標：{norm_month} 月＋all）\n\n（查無符合條件的資料）"
    else:
        f_lines = [
            f"### ✅ 有過濾檢索（目標：{norm_month} 月＋`all`｜共 {len(filtered_chunks)} 筆）",
            "",
            "| # | 標題 | 城市 | 月份 | 類別 | 距離 | 狀態 |",
            "|---:|---|---|---:|---|---:|---|",
        ]
        for idx, c in enumerate(filtered_chunks, start=1):
            f_lines.append(
                f"| {idx} | {c.title.replace('|', '\\|')} | {c.city} | {c.month} | "
                f"`{c.category}` | {_format_distance(c.distance)} | ✅ 符合季節 |"
            )
        filtered_md = "\n".join(f_lines)

    if not unfiltered_chunks:
        unfiltered_md = "### 🔀 無過濾檢索（純語意檢索）\n\n（無結果）"
    else:
        mismatches = retriever.find_season_mismatches(unfiltered_chunks, norm_month)
        mixed_months = sorted({m.month for m in mismatches})
        mixed_note = f"（混入月份：{', '.join(mixed_months)}）" if mixed_months else ""
        u_lines = [
            f"### 🔀 無過濾檢索（純語意檢索｜共 {len(unfiltered_chunks)} 筆）",
            f"**統計：混入 {len(mismatches)} 筆其他月份資料** {mixed_note}",
            "",
            "| # | 標題 | 城市 | 月份 | 類別 | 距離 | 季節檢查 |",
            "|---:|---|---|---:|---|---:|---|",
        ]
        allowed = {norm_month, "all"}
        for idx, c in enumerate(unfiltered_chunks, start=1):
            flag = "⚠️ 季節錯置" if c.month not in allowed else "✅ 相符"
            u_lines.append(
                f"| {idx} | {c.title.replace('|', '\\|')} | {c.city} | {c.month} | "
                f"`{c.category}` | {_format_distance(c.distance)} | {flag} |"
            )
        unfiltered_md = "\n".join(u_lines)

    return filtered_md, unfiltered_md


def run_pipeline(
    country: str,
    city: str,
    month: int | str,
    days: int,
    persona: str,
    budget: str,
    interests: Iterable[str] | None,
    extra_notes: str,
    compare_mode: bool,
) -> Iterator[PipelineOutput]:
    """Execute coverage -> optional research -> retrieve -> plan with progress yields."""
    norm_country = (country or "").strip()
    norm_city = (city or "").strip()
    if not norm_country or not norm_city:
        yield PipelineOutput(
            status_banner="⚠️ 請輸入國家與城市。",
            itinerary_markdown="### 請補齊輸入\n\n請提供有效的「國家」與「城市」名稱後再送出。",
            sources_markdown="（無檢索資料）",
            filtered_compare_markdown="",
            unfiltered_compare_markdown="",
        )
        return

    norm_month = retriever.normalize_month(month)
    days_int = max(1, int(days))

    yield PipelineOutput(
        status_banner=f"⏳ 正在檢查「{norm_country}／{norm_city}（{norm_month} 月）」知識庫覆蓋狀態...",
        itinerary_markdown="⏳ 檢查知識庫中，請稍候...",
        sources_markdown="",
        filtered_compare_markdown="",
        unfiltered_compare_markdown="",
    )

    cov = coverage.check(norm_country, norm_city, norm_month)
    research_notice = ""
    research_error_msg = ""

    if not cov.sufficient and not cov.already_researched:
        yield PipelineOutput(
            status_banner=(
                f"⏳ {cov.reason} 正在啟動 OpenAI Web Search 自動上網蒐集（上限 {config.RESEARCH_MAX_ITEMS} 筆）..."
            ),
            itinerary_markdown="⏳ 知識庫資料不足，正在自動上網蒐集與驗證來源中，請稍候...",
            sources_markdown="",
            filtered_compare_markdown="",
            unfiltered_compare_markdown="",
        )
        try:
            res = researcher.research(norm_country, norm_city, norm_month)
            if not res.skipped:
                research_notice = (
                    f"> ⚠️ **此城市資料為自動蒐集，未經人工審核**（本次新增 {res.ingested_count} 筆、"
                    f"丟棄 {res.dropped_unverified_count} 筆無來源資料，已寫入 `knowledge/` 並更新 `sources.md`）。\n\n"
                )
        except researcher.ResearchError as exc:
            research_error_msg = str(exc)

    yield PipelineOutput(
        status_banner=f"⏳ 正在檢索「{norm_country}／{norm_city}（{norm_month} 月）」資料...",
        itinerary_markdown="⏳ 正在執行 Metadata-Filtered RAG 檢索...",
        sources_markdown="",
        filtered_compare_markdown="",
        unfiltered_compare_markdown="",
    )

    categories = retriever.infer_categories(persona, interests)
    query = retriever.build_search_query(
        norm_country, norm_city, norm_month, persona, budget, interests, extra_notes
    )

    filtered_chunks = retriever.retrieve(
        country=norm_country,
        city=norm_city,
        month=norm_month,
        categories=categories,
        query=query,
        use_filter=True,
    )

    sources_md = format_sources_panel(filtered_chunks)
    filtered_cmp_md = ""
    unfiltered_cmp_md = ""
    if compare_mode:
        unfiltered_chunks = retriever.retrieve(
            country=norm_country,
            city=norm_city,
            month=norm_month,
            categories=categories,
            query=query,
            use_filter=False,
        )
        filtered_cmp_md, unfiltered_cmp_md = format_comparison_panels(
            filtered_chunks, unfiltered_chunks, norm_month
        )

    if research_error_msg and not filtered_chunks:
        yield PipelineOutput(
            status_banner=f"❌ 自動蒐集失敗：{research_error_msg}",
            itinerary_markdown=(
                f"### 無法自動蒐集資料\n\n"
                f"{research_error_msg}\n\n"
                f"目前「{norm_country}／{norm_city}（{norm_month} 月）」在知識庫中尚無資料，"
                f"依規範不得由 LLM 憑記憶編造行程。"
            ),
            sources_markdown=sources_md,
            filtered_compare_markdown=filtered_cmp_md,
            unfiltered_compare_markdown=unfiltered_cmp_md,
        )
        return

    if not filtered_chunks:
        empty_plan = planner.plan(
            country=norm_country,
            city=norm_city,
            month=norm_month,
            days=days_int,
            persona=persona,
            budget=budget,
            interests=interests,
            extra_notes=extra_notes,
            chunks=[],
        )
        yield PipelineOutput(
            status_banner="⚠️ 知識庫資料不足（未呼叫 LLM）。",
            itinerary_markdown=empty_plan.itinerary_markdown,
            sources_markdown=sources_md,
            filtered_compare_markdown=filtered_cmp_md,
            unfiltered_compare_markdown=unfiltered_cmp_md,
        )
        return

    yield PipelineOutput(
        status_banner=f"⏳ 已檢索到 {len(filtered_chunks)} 筆資料，正在呼叫模型生成行程...",
        itinerary_markdown="⏳ 正在生成行程企劃...",
        sources_markdown=sources_md,
        filtered_compare_markdown=filtered_cmp_md,
        unfiltered_compare_markdown=unfiltered_cmp_md,
    )

    try:
        plan_res = planner.plan(
            country=norm_country,
            city=norm_city,
            month=norm_month,
            days=days_int,
            persona=persona,
            budget=budget,
            interests=interests,
            extra_notes=extra_notes,
            chunks=filtered_chunks,
        )
    except planner.PlannerError as exc:
        yield PipelineOutput(
            status_banner=f"⚠️ 已完成檢索（{len(filtered_chunks)} 筆），但行程生成失敗。",
            itinerary_markdown=(
                f"### 無法呼叫行程生成模型\n\n"
                f"{exc}\n\n"
                f"請檢查 `.env` 設定後重試。下方來源面板與比較模式仍可檢視本次 RAG 檢索結果。"
            ),
            sources_markdown=sources_md,
            filtered_compare_markdown=filtered_cmp_md,
            unfiltered_compare_markdown=unfiltered_cmp_md,
        )
        return

    auto_banner = ""
    if plan_res.used_auto_collected and not research_notice:
        auto_banner = "> ⚠️ **此城市資料為自動蒐集，未經人工審核**\n\n"

    yield PipelineOutput(
        status_banner=f"✅ 行程企劃已完成！（使用模型：{plan_res.model_used}｜檢索 {len(filtered_chunks)} 筆）",
        itinerary_markdown=f"{research_notice}{auto_banner}{plan_res.itinerary_markdown}",
        sources_markdown=sources_md,
        filtered_compare_markdown=filtered_cmp_md,
        unfiltered_compare_markdown=unfiltered_cmp_md,
    )


def _gradio_handler(
    country: str,
    city: str,
    month: int,
    days: int,
    persona: str,
    budget: str,
    interests: list[str],
    extra_notes: str,
    compare_mode: bool,
):
    for step in run_pipeline(
        country=country,
        city=city,
        month=month,
        days=days,
        persona=persona,
        budget=budget,
        interests=interests,
        extra_notes=extra_notes,
        compare_mode=compare_mode,
    ):
        status_html = _render_status_html(
            step.status_banner,
            country=country,
            city=city,
            month=month,
            days=days,
            persona=persona,
            budget=budget,
            compare_mode=compare_mode,
        )
        yield (
            status_html,
            step.itinerary_markdown,
            step.sources_markdown,
            step.filtered_compare_markdown,
            step.unfiltered_compare_markdown,
        )


def _apply_preset_sapporo():
    return ("日本", "札幌", 2, 4, "情侶", "舒適", ["攝影", "在地美食"], "想看雪祭與小樽雪燈之路，重視保暖防滑與室內備案", True)


def _apply_preset_nagoya():
    return ("日本", "名古屋", 4, 4, "情侶", "舒適", ["攝影", "在地美食", "文化歷史"], "想賞櫻、去犬山城與吉卜力公園，吃名古屋飯", True)


def create_app() -> gr.Blocks:
    """Build and return the Gradio Blocks interface (top collapsible search + bottom wide results)."""
    with gr.Blocks(title="四季時序旅伴｜日系旅手帳 RAG 旅遊規劃") as demo:
        gr.HTML(
            """
            <div class="hero-journal">
              <div class="hero-badge">METADATA-FILTERED RAG · 季節時序 × 可查證來源</div>
              <h1 class="hero-title">🧭 四季時序旅伴 — 智慧旅遊手帳規劃系統</h1>
              <p class="hero-subtitle">
                依「城市 × 月份 × 人物 × 預算」嚴格過濾知識庫，搭配跨城市通用旅遊原則與「有過濾／無過濾」季節錯置對比；
                所有具體資訊皆標註查證來源，不憑記憶捏造。
              </p>
            </div>
            """
        )

        # 上方區塊：可折疊旅遊條件搜尋區（3 排橫向網格）
        with gr.Accordion("🗺️ 旅遊條件設定（點擊可收合／展開）", open=True, elem_classes=["search-accordion"]):
            with gr.Row():
                country_in = gr.Dropdown(
                    label="國家",
                    choices=DEFAULT_COUNTRIES,
                    value="日本",
                    allow_custom_value=True,
                    scale=1,
                )
                city_in = gr.Dropdown(
                    label="城市",
                    choices=DEFAULT_CITIES,
                    value="名古屋",
                    allow_custom_value=True,
                    scale=1,
                )
                month_in = gr.Dropdown(
                    label="出發月份",
                    choices=list(range(1, 13)),
                    value=4,
                    scale=1,
                )
                days_in = gr.Slider(
                    label="旅遊天數",
                    minimum=1,
                    maximum=14,
                    step=1,
                    value=4,
                    scale=2,
                )

            with gr.Row():
                persona_in = gr.Dropdown(
                    label="人物設定",
                    choices=PERSONA_CHOICES,
                    value="情侶",
                    scale=1,
                )
                budget_in = gr.Dropdown(
                    label="預算等級",
                    choices=BUDGET_CHOICES,
                    value="舒適",
                    scale=1,
                )
                interests_in = gr.CheckboxGroup(
                    label="興趣偏好（選填）",
                    choices=INTEREST_CHOICES,
                    value=["攝影", "在地美食", "文化歷史"],
                    scale=3,
                )

            with gr.Row():
                extra_notes_in = gr.Textbox(
                    label="補充說明（選填）",
                    placeholder="例如：想去犬山城與吉卜力公園、不想太早起、需要雨天備案...",
                    lines=2,
                    scale=3,
                )
                with gr.Column(scale=2):
                    compare_in = gr.Checkbox(
                        label="開啟比較模式（並排「有過濾 vs 無過濾」＋季節錯置統計）",
                        value=True,
                    )
                    with gr.Row():
                        preset_nagoya_btn = gr.Button("🌸 範例：名古屋 4 月賞櫻", size="sm")
                        preset_sapporo_btn = gr.Button("❄️ 範例：札幌 2 月雪祭", size="sm")
                    submit_btn = gr.Button(
                        "🚀 開始規劃行程",
                        variant="primary",
                        elem_classes=["primary-action-btn"],
                    )

        # 下方區塊：全寬視覺化狀態列與結果分頁
        with gr.Column(elem_classes=["results-card"]):
            status_out = gr.HTML(
                _render_status_html("準備就緒，請調整上方旅遊條件後點擊「開始規劃行程」。")
            )
            with gr.Tabs():
                with gr.Tab("📋 旅遊行程企劃"):
                    itinerary_out = gr.Markdown(
                        value="> 點擊上方 **「🚀 開始規劃行程」**，即可依據季節知識庫產生結構化旅遊手帳。",
                        elem_classes=["journal-markdown"],
                    )
                with gr.Tab("📚 檢索來源面板"):
                    sources_out = gr.Markdown(elem_classes=["journal-markdown"])
                with gr.Tab("⚖️ 比較模式（有過濾 vs 無過濾）"):
                    with gr.Row():
                        filtered_cmp_out = gr.Markdown(elem_classes=["journal-markdown"])
                        unfiltered_cmp_out = gr.Markdown(elem_classes=["journal-markdown"])

        form_inputs = [
            country_in,
            city_in,
            month_in,
            days_in,
            persona_in,
            budget_in,
            interests_in,
            extra_notes_in,
            compare_in,
        ]

        preset_nagoya_btn.click(fn=_apply_preset_nagoya, inputs=[], outputs=form_inputs)
        preset_sapporo_btn.click(fn=_apply_preset_sapporo, inputs=[], outputs=form_inputs)

        submit_btn.click(
            fn=_gradio_handler,
            inputs=form_inputs,
            outputs=[
                status_out,
                itinerary_out,
                sources_out,
                filtered_cmp_out,
                unfiltered_cmp_out,
            ],
        )
    return demo


def ensure_knowledge_ingested() -> None:
    """Auto-ingest seed Markdown files when ChromaDB is empty or provider changed."""
    collection = ingest.get_chroma_collection(create_if_missing=True)
    col_meta = collection.metadata or {}
    if collection.count() == 0 or col_meta.get("embedding_provider") != config.EMBEDDING_PROVIDER:
        ingest.ingest_files(reset=True)


if __name__ == "__main__":
    ensure_knowledge_ingested()
    app = create_app()
    journal_theme = gr.themes.Soft(primary_hue="blue", neutral_hue="slate")
    server_name = os.getenv("GRADIO_SERVER_NAME", "0.0.0.0")
    server_port = int(os.getenv("PORT", os.getenv("GRADIO_SERVER_PORT", "7860")))
    app.launch(
        theme=journal_theme,
        css=JOURNAL_CSS,
        js="() => { document.documentElement.classList.remove('dark'); document.body.classList.remove('dark'); }",
        server_name=server_name,
        server_port=server_port,
    )
