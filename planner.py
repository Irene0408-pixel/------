"""Itinerary planner module: loads agents.md Block B, builds grounded prompt, calls LLM."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import re
from typing import Any, Iterable

from openai import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    BadRequestError,
    OpenAI,
    RateLimitError,
)

import config
from retriever import RetrievedChunk, normalize_month

_BLOCK_B_HEADER_RE = re.compile(r"^#\s*區塊\s*B[^\n]*", re.MULTILINE)


class PlannerError(RuntimeError):
    """Raised when itinerary generation fails due to configuration or API errors."""


@dataclass(frozen=True)
class PlanResult:
    """Output returned by `plan()`."""

    itinerary_markdown: str
    insufficient_data: bool
    used_auto_collected: bool
    has_unconfirmed_dates: bool
    llm_called: bool
    model_used: str
    sources_summary: list[dict[str, Any]] = field(default_factory=list)


def load_block_b(agents_md_path: Path | None = None) -> str:
    """Extract Block B (general travel knowledge & principles) from `agents.md`."""
    path = agents_md_path or config.AGENTS_MD_PATH
    if not path.exists():
        raise PlannerError(f"找不到系統規範檔案：{path}")

    content = path.read_text(encoding="utf-8")
    match = _BLOCK_B_HEADER_RE.search(content)
    if not match:
        raise PlannerError(f"{path} 中找不到 `# 區塊 B` 區段，無法載入系統提示詞。")
    return content[match.start() :].strip()


def format_source_display(source_url: str, source_type: str = "web") -> str:
    """Format source_url for prompt/UI: `internal` -> `通用原則`."""
    if source_url.strip() == "internal" or source_type.strip() == "general-guidance":
        return "通用原則"
    return source_url.strip()


def _strip_redundant_header(chunk: RetrievedChunk) -> str:
    """Remove duplicated `{title}\\n[country/city ...]\\n` prefix from ingested document_text."""
    text = chunk.content.strip()
    lines = text.splitlines()
    if len(lines) >= 3 and lines[0].strip() == chunk.title.strip() and lines[1].startswith("["):
        return "\n".join(lines[2:]).strip()
    return text


def format_retrieved_context(
    chunks: list[RetrievedChunk],
) -> tuple[str, bool, bool, list[dict[str, Any]]]:
    """Format retrieved chunks with numbered `[1]..[N]` citations for the LLM."""
    lines: list[str] = []
    has_auto_collected = False
    has_unconfirmed_dates = False
    sources_summary: list[dict[str, Any]] = []

    for idx, chunk in enumerate(chunks, start=1):
        is_auto = chunk.auto_collected.lower() == "true"
        is_confirmed = chunk.date_confirmed.lower() == "true"
        if is_auto:
            has_auto_collected = True
        if not is_confirmed:
            has_unconfirmed_dates = True

        source_display = format_source_display(chunk.source_url, chunk.source_type)
        auto_note = "是（auto_collected=true，未經人工審核）" if is_auto else "否"
        date_note = "已查證（true）" if is_confirmed else "未完全確認（false，請提醒以官方公告為準）"
        body_text = _strip_redundant_header(chunk)

        lines.append(
            f"[{idx}] 標題：{chunk.title}\n"
            f"    - scope：{chunk.scope}｜地區：{chunk.country}/{chunk.city}｜區域：{chunk.area}｜月份：{chunk.month}｜類別：{chunk.category}\n"
            f"    - 來源：{source_display}\n"
            f"    - 活動日期查證：{date_note}｜自動蒐集：{auto_note}\n"
            f"    - 內容：{body_text}\n"
        )
        sources_summary.append(
            {
                "index": idx,
                "id": chunk.id,
                "title": chunk.title,
                "scope": chunk.scope,
                "area": chunk.area,
                "month": chunk.month,
                "category": chunk.category,
                "distance": chunk.distance,
                "source_url": chunk.source_url,
                "source_display": source_display,
                "date_confirmed": chunk.date_confirmed,
                "auto_collected": chunk.auto_collected,
            }
        )

    return "\n".join(lines).strip(), has_auto_collected, has_unconfirmed_dates, sources_summary


def build_messages(
    country: str,
    city: str,
    month: int | str,
    days: int,
    persona: str,
    budget: str,
    interests: Iterable[str] | None,
    extra_notes: str,
    chunks: list[RetrievedChunk],
    agents_md_path: Path | None = None,
) -> tuple[list[dict[str, str]], bool, bool, list[dict[str, Any]]]:
    """Construct `(messages, has_auto_collected, has_unconfirmed_dates, sources_summary)`."""
    block_b = load_block_b(agents_md_path)
    context_text, has_auto, has_unconfirmed, sources_summary = format_retrieved_context(chunks)
    norm_month = normalize_month(month)
    interests_text = "、".join(i.strip() for i in (interests or []) if i and i.strip()) or "無特別指定"
    notes_text = extra_notes.strip() if extra_notes and extra_notes.strip() else "無"

    system_prompt = (
        f"{block_b}\n\n"
        "---\n"
        "額外系統要求：請嚴格依照上述區塊 B 的 B1～B6 結構與守則回覆。"
        "不得捏造任何未出現在下方檢索資料中的具體景點名稱、店家名稱、價格或營業時間；"
        "缺乏資料之處請明確標示「知識庫無相關資料」。"
        "請用精簡清晰的條列方式撰寫每日行程，確保完整輸出到第 6 節【資料來源】。"
    )

    notices: list[str] = []
    if has_auto:
        notices.append("- 注意：本批資料包含自動蒐集來源（auto_collected=true），請務必在回覆開頭加入「部分資料為自動蒐集，建議出發前再次查證」。")
    if has_unconfirmed:
        notices.append("- 注意：部分資料之 date_confirmed 為 false，請於該活動處特別提醒「日期尚未確認，以官方公告／現場為準」。")
    notices_block = "\n".join(notices) if notices else "- 無特殊警告標記，仍請依 B1 於活動日期、營業時間、價格加註「以官方公告／現場為準」。"

    user_prompt = f"""請根據以下旅客需求與檢索到的知識庫資料，規劃完整旅遊行程：

## 旅客需求
- 國家：{country.strip()}
- 城市：{city.strip()}
- 出發月份：{norm_month} 月
- 旅遊天數：{days} 天
- 人物設定：{persona.strip()}
- 預算等級：{budget.strip()}
- 興趣偏好：{interests_text}
- 補充說明：{notes_text}

## 檢索標記提醒
{notices_block}

## 檢索到的知識庫資料（請用 [1]、[2]... 標註引用）
{context_text}
"""

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    return messages, has_auto, has_unconfirmed, sources_summary


def _validate_planner_api_key() -> str:
    api_key = config.OPENAI_API_KEY.strip()
    if not api_key or api_key == "your-openai-api-key-here":
        raise PlannerError(
            "尚未設定有效的 API Key：請在 .env 填入 OPENAI_API_KEY 後再生成行程。"
        )
    if not config.OPENAI_BASE_URL and not api_key.startswith("sk-"):
        raise PlannerError(
            "目前 .env 中的 OPENAI_API_KEY 並非 OpenAI Key（sk-...），且未設定 OPENAI_BASE_URL。"
            "請填入有效 OpenAI API Key，或透過 .env 設定 OPENAI_BASE_URL 與對應模型。"
        )
    return api_key


def plan(
    country: str,
    city: str,
    month: int | str,
    days: int,
    persona: str,
    budget: str,
    interests: Iterable[str] | None,
    extra_notes: str,
    chunks: list[RetrievedChunk],
    *,
    client: OpenAI | None = None,
    agents_md_path: Path | None = None,
) -> PlanResult:
    """Generate an itinerary grounded strictly in `chunks` and Block B principles.

    If `chunks` is empty, immediately returns an insufficient-data notice
    without calling the LLM (per A5 & A8).
    """
    norm_month = normalize_month(month)
    if not chunks:
        msg = (
            f"### 資料不足\n\n"
            f"目前知識庫中沒有足夠的「{country.strip()}／{city.strip()}（{norm_month} 月）」資料，"
            f"依系統規範不得在缺乏資料的情況下由 LLM 自行編造行程。\n\n"
            f"建議先透過自動上網蒐集功能補充該城市與月份的資料，或改選已有資料的月份再試。"
        )
        return PlanResult(
            itinerary_markdown=msg,
            insufficient_data=True,
            used_auto_collected=False,
            has_unconfirmed_dates=False,
            llm_called=False,
            model_used="",
            sources_summary=[],
        )

    messages, has_auto, has_unconfirmed, sources_summary = build_messages(
        country=country,
        city=city,
        month=norm_month,
        days=days,
        persona=persona,
        budget=budget,
        interests=interests,
        extra_notes=extra_notes,
        chunks=chunks,
        agents_md_path=agents_md_path,
    )

    if client is None:
        api_key = _validate_planner_api_key()
        client_kwargs: dict[str, Any] = {"api_key": api_key}
        if config.OPENAI_BASE_URL:
            client_kwargs["base_url"] = config.OPENAI_BASE_URL
        client = OpenAI(**client_kwargs)

    create_kwargs: dict[str, Any] = {
        "model": config.OPENAI_PLANNER_MODEL,
        "messages": messages,
    }
    if config.PLANNER_MAX_TOKENS > 0:
        create_kwargs["max_tokens"] = config.PLANNER_MAX_TOKENS

    try:
        resp = client.chat.completions.create(**create_kwargs)
    except AuthenticationError as exc:
        raise PlannerError("LLM API 驗證失敗（401）：請檢查 .env 中的 API Key 是否正確。") from exc
    except RateLimitError as exc:
        raise PlannerError("LLM API 額度或速率受限（429）：請確認帳戶仍有可用額度。") from exc
    except BadRequestError as exc:
        raise PlannerError(
            f"LLM 請求參數錯誤（模型={config.OPENAI_PLANNER_MODEL}）：{exc}"
        ) from exc
    except APIConnectionError as exc:
        raise PlannerError("無法連線至 LLM API，請確認網路連線後重試。") from exc
    except APIError as exc:
        raise PlannerError(f"LLM API 發生錯誤：{exc}") from exc

    output_text = (resp.choices[0].message.content or "").strip() if resp.choices else ""
    if not output_text:
        raise PlannerError("LLM 未回傳任何行程內容，請稍後重試。")

    return PlanResult(
        itinerary_markdown=output_text,
        insufficient_data=False,
        used_auto_collected=has_auto,
        has_unconfirmed_dates=has_unconfirmed,
        llm_called=True,
        model_used=config.OPENAI_PLANNER_MODEL,
        sources_summary=sources_summary,
    )
