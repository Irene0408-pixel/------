"""Centralized configuration for the Travel Companion RAG system.

All tunable parameters (models, retrieval counts, coverage thresholds,
and auto-research limits) live here and can be overridden via `.env`.
"""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _get_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return int(raw)


def _get_csv(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    return tuple(item.strip() for item in raw.split(",") if item.strip())


# API & Models
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_BASE_URL: str = os.getenv("OPENAI_BASE_URL", "").strip()
OPENAI_PLANNER_MODEL: str = os.getenv("OPENAI_PLANNER_MODEL", "gpt-4o-mini").strip()
PLANNER_MAX_TOKENS: int = _get_int("PLANNER_MAX_TOKENS", 0)
OPENAI_RESEARCH_MODEL: str = os.getenv("OPENAI_RESEARCH_MODEL", "gpt-4o-mini").strip()
OPENAI_WEB_SEARCH_TOOL: str = os.getenv("OPENAI_WEB_SEARCH_TOOL", "web_search").strip()
_default_embed_provider = "local" if OPENAI_BASE_URL else "openai"
EMBEDDING_PROVIDER: str = (
    os.getenv("EMBEDDING_PROVIDER", _default_embed_provider).strip().lower()
)
OPENAI_EMBEDDING_MODEL: str = os.getenv(
    "OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"
).strip()

# Paths & Storage
CHROMA_DB_DIR: Path = Path(os.getenv("CHROMA_DB_DIR", str(BASE_DIR / "chroma_db")))
if not CHROMA_DB_DIR.is_absolute():
    CHROMA_DB_DIR = (BASE_DIR / CHROMA_DB_DIR).resolve()

CHROMA_COLLECTION_NAME: str = os.getenv(
    "CHROMA_COLLECTION_NAME", "travel_knowledge"
).strip()

KNOWLEDGE_DIR: Path = Path(os.getenv("KNOWLEDGE_DIR", str(BASE_DIR / "knowledge")))
if not KNOWLEDGE_DIR.is_absolute():
    KNOWLEDGE_DIR = (BASE_DIR / KNOWLEDGE_DIR).resolve()

SOURCES_FILE: Path = Path(os.getenv("SOURCES_FILE", str(BASE_DIR / "sources.md")))
if not SOURCES_FILE.is_absolute():
    SOURCES_FILE = (BASE_DIR / SOURCES_FILE).resolve()

AGENTS_MD_PATH: Path = Path(
    os.getenv("AGENTS_MD_PATH", str(BASE_DIR / "prompts" / "rag_rules.md"))
)
if not AGENTS_MD_PATH.is_absolute():
    AGENTS_MD_PATH = (BASE_DIR / AGENTS_MD_PATH).resolve()

# Retrieval Counts
RETRIEVAL_CITY_REQUIRED_N: int = _get_int("RETRIEVAL_CITY_REQUIRED_N", 6)
RETRIEVAL_CITY_INTEREST_N: int = _get_int("RETRIEVAL_CITY_INTEREST_N", 8)
RETRIEVAL_COMMON_N: int = _get_int("RETRIEVAL_COMMON_N", 4)
RETRIEVAL_UNFILTERED_N: int = _get_int("RETRIEVAL_UNFILTERED_N", 14)

# Coverage Thresholds
COVERAGE_MIN_TOTAL: int = _get_int("COVERAGE_MIN_TOTAL", 8)
COVERAGE_REQUIRED_CATEGORIES: tuple[str, ...] = _get_csv(
    "COVERAGE_REQUIRED_CATEGORIES", ("climate", "transport")
)
COVERAGE_MIN_PER_REQUIRED_CATEGORY: int = _get_int(
    "COVERAGE_MIN_PER_REQUIRED_CATEGORY", 1
)

# Auto-Research Limits
RESEARCH_TARGET_COUNT: int = _get_int("RESEARCH_TARGET_COUNT", 14)
RESEARCH_MAX_ITEMS: int = _get_int("RESEARCH_MAX_ITEMS", 15)
RESEARCH_MAX_API_CALLS: int = _get_int("RESEARCH_MAX_API_CALLS", 3)

# Domain Constants
VALID_CATEGORIES: tuple[str, ...] = (
    "climate",
    "transport",
    "photo",
    "food",
    "souvenir",
    "culture",
    "lodging",
    "safety",
    "budget",
)
REQUIRED_CITY_CATEGORIES: tuple[str, ...] = ("climate", "transport", "safety")
VALID_SCOPES: tuple[str, ...] = ("city", "common")
