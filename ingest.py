"""Markdown knowledge base ingestion into ChromaDB (idempotent upsert).

Reads all Markdown files under `config.KNOWLEDGE_DIR`, validates YAML front
matter against the A4 schema, embeds via OpenAI embeddings, upserts into a
persistent ChromaDB collection (`./chroma_db`), and prints distribution stats.
"""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass
import hashlib
import math
from pathlib import Path
import re
from typing import Any

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings
from openai import OpenAI
import yaml

import config

_FRONT_MATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n(.*)$", re.DOTALL)


@dataclass(frozen=True)
class KnowledgeDocument:
    """Validated knowledge entry parsed from a Markdown file."""

    doc_id: str
    title: str
    body: str
    document_text: str
    metadata: dict[str, str]
    file_path: Path


class OpenAIEmbedder(EmbeddingFunction[Documents]):
    """ChromaDB-compatible embedding function backed by OpenAI Embeddings API."""

    def __init__(self, api_key: str, model_name: str) -> None:
        if not api_key:
            raise ValueError(
                "未設定 OPENAI_API_KEY。請複製 .env.example 為 .env 並填入有效的 OpenAI API Key。"
            )
        self._client = OpenAI(api_key=api_key)
        self._model = model_name

    def __call__(self, input: Documents) -> Embeddings:
        texts = [text if text.strip() else " " for text in input]
        embeddings: Embeddings = []
        batch_size = 64
        for idx in range(0, len(texts), batch_size):
            batch = texts[idx : idx + batch_size]
            resp = self._client.embeddings.create(model=self._model, input=batch)
            embeddings.extend([item.embedding for item in resp.data])
        return embeddings


class LightweightCJKEmbedder(EmbeddingFunction[Documents]):
    """Zero-dependency hashed CJK/word n-gram embedding for 512MB cloud free tiers."""

    DIM = 384
    _TOKEN_RE = re.compile(r"[a-z0-9]+|[\u4e00-\u9fff\u3040-\u30ff]+")

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.DIM
        lowered = text.lower().strip()
        if not lowered:
            vec[0] = 1.0
            return vec

        tokens = self._TOKEN_RE.findall(lowered)
        for token in tokens:
            if token.isascii():
                self._add_feature(vec, f"w:{token}", 1.5)
                continue
            # CJK character 1-grams, 2-grams, and 3-grams
            length = len(token)
            for i in range(length):
                self._add_feature(vec, f"c1:{token[i]}", 1.0)
                if i + 2 <= length:
                    self._add_feature(vec, f"c2:{token[i:i+2]}", 1.8)
                if i + 3 <= length:
                    self._add_feature(vec, f"c3:{token[i:i+3]}", 1.4)

        norm = math.sqrt(sum(v * v for v in vec))
        if norm > 0:
            vec = [v / norm for v in vec]
        else:
            vec[0] = 1.0
        return vec

    def _add_feature(self, vec: list[float], feat: str, weight: float) -> None:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        idx = int.from_bytes(digest[:4], "little") % self.DIM
        sign = 1.0 if (digest[4] & 1) == 0 else -1.0
        vec[idx] += sign * weight

    def __call__(self, input: Documents) -> Embeddings:
        return [self._embed_one(text) for text in input]


def get_embedding_function() -> EmbeddingFunction[Documents]:
    """Return the configured embedding function (`lightweight`, `local`, or `openai`)."""
    provider = config.EMBEDDING_PROVIDER
    if provider == "lightweight":
        return LightweightCJKEmbedder()
    if provider == "local":
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        return DefaultEmbeddingFunction()
    if provider == "openai":
        return OpenAIEmbedder(
            api_key=config.OPENAI_API_KEY,
            model_name=config.OPENAI_EMBEDDING_MODEL,
        )
    raise ValueError(
        f"不支援的 EMBEDDING_PROVIDER={provider!r}，請設定為 'lightweight'、'local' 或 'openai'。"
    )


def get_chroma_collection(create_if_missing: bool = True, reset: bool = False):
    """Open PersistentClient and return the configured knowledge collection."""
    config.CHROMA_DB_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(config.CHROMA_DB_DIR))
    embedder = get_embedding_function()
    if reset:
        try:
            client.delete_collection(name=config.CHROMA_COLLECTION_NAME)
        except Exception:
            pass
    if create_if_missing:
        return client.get_or_create_collection(
            name=config.CHROMA_COLLECTION_NAME,
            embedding_function=embedder,
            metadata={"hnsw:space": "cosine", "embedding_provider": config.EMBEDDING_PROVIDER},
        )
    return client.get_collection(
        name=config.CHROMA_COLLECTION_NAME,
        embedding_function=embedder,
    )


def _normalize_bool_str(val: Any, field_name: str, path: Path) -> str:
    if isinstance(val, bool):
        return "true" if val else "false"
    text = str(val).strip().lower()
    if text not in {"true", "false"}:
        raise ValueError(f"{path}: `{field_name}` 必須為 'true' 或 'false'，實際為 {val!r}")
    return text


def _extract_title_and_body(markdown_body: str, path: Path) -> tuple[str, str]:
    lines = markdown_body.strip().splitlines()
    title = ""
    body_lines: list[str] = []
    for line in lines:
        if not title and line.strip().startswith("# "):
            title = line.strip()[2:].strip()
        else:
            body_lines.append(line)
    if not title:
        raise ValueError(f"{path}: 內文缺少 `# 標題`")
    body = "\n".join(body_lines).strip()
    if not body:
        raise ValueError(f"{path}: 內文不得為空")
    return title, body


def parse_knowledge_file(path: Path) -> KnowledgeDocument:
    """Parse and validate a single Markdown knowledge file."""
    raw = path.read_text(encoding="utf-8")
    match = _FRONT_MATTER_RE.match(raw)
    if not match:
        raise ValueError(f"{path}: 缺少合法的 YAML front matter（--- ... ---）")

    meta_raw = yaml.safe_load(match.group(1))
    if not isinstance(meta_raw, dict):
        raise ValueError(f"{path}: front matter 必須為 key-value 對應")

    required_fields = (
        "id",
        "scope",
        "country",
        "city",
        "area",
        "month",
        "category",
        "source_url",
        "date_confirmed",
        "auto_collected",
        "collected_at",
    )
    for field in required_fields:
        if field not in meta_raw or meta_raw[field] is None or str(meta_raw[field]).strip() == "":
            raise ValueError(f"{path}: front matter 缺少必填欄位 `{field}`")

    scope = str(meta_raw["scope"]).strip()
    if scope not in config.VALID_SCOPES:
        raise ValueError(f"{path}: `scope` 必須為 {config.VALID_SCOPES}，實際為 {scope!r}")

    category = str(meta_raw["category"]).strip()
    if category not in config.VALID_CATEGORIES:
        raise ValueError(
            f"{path}: `category` 必須為 {config.VALID_CATEGORIES} 單一值，實際為 {category!r}"
        )

    month = str(meta_raw["month"]).strip()
    if month != "all":
        if not month.isdigit() or not (1 <= int(month) <= 12):
            raise ValueError(f"{path}: `month` 必須為 '1'~'12' 或 'all'，實際為 {month!r}")
        month = str(int(month))

    country = str(meta_raw["country"]).strip()
    city = str(meta_raw["city"]).strip()
    if scope == "common":
        if country != "all" or city != "all" or month != "all":
            raise ValueError(
                f"{path}: `scope=common` 時 country/city/month 皆須為 'all'"
            )

    source_url = str(meta_raw["source_url"]).strip()
    if scope == "city" and not source_url.startswith(("http://", "https://")):
        raise ValueError(f"{path}: `scope=city` 時 `source_url` 必須為有效網址，實際為 {source_url!r}")

    title, body = _extract_title_and_body(match.group(2), path)
    doc_id = str(meta_raw["id"]).strip()

    try:
        rel_path = str(path.resolve().relative_to(config.BASE_DIR.resolve()))
    except ValueError:
        rel_path = str(path)

    metadata: dict[str, str] = {
        "id": doc_id,
        "title": title,
        "scope": scope,
        "country": country,
        "city": city,
        "area": str(meta_raw["area"]).strip(),
        "month": month,
        "category": category,
        "source_url": source_url,
        "source_type": str(meta_raw.get("source_type", "web")).strip(),
        "date_confirmed": _normalize_bool_str(meta_raw["date_confirmed"], "date_confirmed", path),
        "auto_collected": _normalize_bool_str(meta_raw["auto_collected"], "auto_collected", path),
        "collected_at": str(meta_raw["collected_at"]).strip(),
        "file_path": rel_path,
    }

    document_text = f"{title}\n[{country}/{city} | 區域:{metadata['area']} | 月份:{month} | 類別:{category}]\n{body}"
    return KnowledgeDocument(
        doc_id=doc_id,
        title=title,
        body=body,
        document_text=document_text,
        metadata=metadata,
        file_path=path,
    )


def load_all_documents(knowledge_dir: Path | None = None) -> list[KnowledgeDocument]:
    """Load and validate all Markdown files under knowledge_dir."""
    root = knowledge_dir or config.KNOWLEDGE_DIR
    if not root.exists():
        return []
    files = sorted(root.rglob("*.md"))
    docs: list[KnowledgeDocument] = []
    seen_ids: dict[str, Path] = {}
    for file_path in files:
        doc = parse_knowledge_file(file_path)
        if doc.doc_id in seen_ids:
            raise ValueError(
                f"重複的知識 id `{doc.doc_id}`：{seen_ids[doc.doc_id]} 與 {file_path}"
            )
        seen_ids[doc.doc_id] = file_path
        docs.append(doc)
    return docs


def summarize_documents(docs: list[KnowledgeDocument]) -> dict[str, Any]:
    """Compute country/city/month/category statistics for loaded documents."""
    by_country = Counter(d.metadata["country"] for d in docs)
    by_city = Counter(f"{d.metadata['country']}/{d.metadata['city']}" for d in docs)
    by_month = Counter(d.metadata["month"] for d in docs)
    by_category = Counter(d.metadata["category"] for d in docs)
    by_scope = Counter(d.metadata["scope"] for d in docs)
    return {
        "total": len(docs),
        "by_scope": dict(sorted(by_scope.items())),
        "by_country": dict(sorted(by_country.items())),
        "by_city": dict(sorted(by_city.items())),
        "by_month": dict(
            sorted(by_month.items(), key=lambda kv: (kv[0] == "all", int(kv[0]) if kv[0].isdigit() else 99))
        ),
        "by_category": dict(sorted(by_category.items())),
    }


def ingest_files(paths: list[Path] | None = None, reset: bool = False) -> dict[str, Any]:
    """Parse and upsert either specific files or the entire knowledge base."""
    if paths is None:
        docs = load_all_documents()
    else:
        docs = [parse_knowledge_file(p) for p in paths]

    stats = summarize_documents(docs)
    if not docs:
        return {"upserted": 0, "collection_count": 0, "stats": stats}

    collection = get_chroma_collection(create_if_missing=True, reset=reset)
    collection.upsert(
        ids=[d.doc_id for d in docs],
        documents=[d.document_text for d in docs],
        metadatas=[d.metadata for d in docs],
    )
    return {
        "upserted": len(docs),
        "collection_count": collection.count(),
        "stats": stats,
    }


def print_stats(stats: dict[str, Any], collection_count: int | None = None) -> None:
    """Pretty-print ingestion statistics."""
    print(f"=== 知識庫統計（檔案總筆數：{stats['total']}）===")
    if collection_count is not None:
        print(
            f"ChromaDB collection `{config.CHROMA_COLLECTION_NAME}`"
            f"（embedding={config.EMBEDDING_PROVIDER}）總筆數：{collection_count}"
        )
    print(f"- scope 分布：{stats['by_scope']}")
    print(f"- country 分布：{stats['by_country']}")
    print(f"- city 分布：{stats['by_city']}")
    print(f"- month 分布：{stats['by_month']}")
    print(f"- category 分布：{stats['by_category']}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest knowledge Markdown files into ChromaDB.")
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate Markdown front matter and print stats without calling embeddings API.",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate the ChromaDB collection before ingesting.",
    )
    args = parser.parse_args()

    if args.validate_only:
        docs = load_all_documents()
        print_stats(summarize_documents(docs))
        return

    result = ingest_files(reset=args.reset)
    print_stats(result["stats"], collection_count=result["collection_count"])


if __name__ == "__main__":
    main()
