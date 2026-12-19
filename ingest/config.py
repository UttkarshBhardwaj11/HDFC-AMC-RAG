"""Configuration for the Mutual Fund FAQ assistant.

Single source of truth for: the corpus allowlist, runtime settings, and
filesystem layout. Every other module imports from here; nothing else reads
corpus.yaml or .env directly.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
CORPUS_PATH = ROOT / "corpus.yaml"

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
NORMALIZED_DIR = DATA_DIR / "normalized"
CHUNKS_DIR = DATA_DIR / "chunks"
CHROMA_DIR = DATA_DIR / "chroma"
FACTS_PATH = DATA_DIR / "facts.json"
MANIFEST_PATH = DATA_DIR / "index_manifest.json"


class OutOfAllowlistError(ValueError):
    """Raised when a URL is not one of the approved corpus pages."""


class ConfigError(RuntimeError):
    """Raised when configuration is missing or malformed."""


@dataclass(frozen=True, slots=True)
class DocSpec:
    id: str
    url: str
    page_type: str
    name: str
    scheme: str | None = None
    plan: str | None = None
    option: str | None = None
    category: str | None = None
    aliases: tuple[str, ...] = ()
    source_type: str = "html"
    pdf_file: str | None = None
    doc_kind: str | None = None
    scheme_id: str | None = None
    source_date: date | None = None
    fact_overrides: dict[str, dict[str, str]] = field(default_factory=dict)

    @property
    def is_scheme(self) -> bool:
        return self.page_type == "scheme"

    @property
    def is_pdf(self) -> bool:
        return self.source_type == "pdf"

    @property
    def effective_scheme_id(self) -> str:
        """Scheme bucket for vector retrieval (own id for scheme pages)."""
        if self.is_scheme:
            return self.id
        return self.scheme_id or ""


@dataclass(frozen=True, slots=True)
class Settings:
    docs: tuple[DocSpec, ...]
    educational_links: tuple[str, ...]
    snapshot: date
    capabilities: dict[str, bool]
    groq_api_key: str | None
    groq_model: str
    embedding_model: str
    chroma_dir: Path
    collection: str
    top_k: int
    mmr_lambda: float
    min_confidence: float
    max_answer_sentences: int
    allowed_origins: tuple[str, ...]
    log_level: str
    docs_by_id: dict[str, DocSpec] = field(default_factory=dict)

    @property
    def scheme_docs(self) -> tuple[DocSpec, ...]:
        return tuple(d for d in self.docs if d.is_scheme)

    def doc(self, doc_id: str) -> DocSpec:
        try:
            return self.docs_by_id[doc_id]
        except KeyError as exc:
            raise ConfigError(f"unknown doc_id: {doc_id}") from exc


def _norm_url(url: str) -> str:
    """Normalise for allowlist comparison only (never for display)."""
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    path = parts.path.rstrip("/") or "/"
    return f"{parts.scheme.lower()}://{host}{path}"


def _parse_snapshot(raw: object) -> date:
    if isinstance(raw, date):
        return raw
    try:
        return date.fromisoformat(str(raw))
    except ValueError as exc:
        raise ConfigError(f"corpus.yaml snapshot must be YYYY-MM-DD, got {raw!r}") from exc


def load_settings(require_llm: bool = False, corpus_path: Path | None = None) -> Settings:
    """Load .env + corpus.yaml into an immutable Settings object.

    ``require_llm`` is False by default so the ingestion pipeline runs without
    any API key (P0 gate).
    """
    load_dotenv(ROOT / ".env", override=False)

    path = corpus_path or CORPUS_PATH
    if not path.exists():
        raise ConfigError(f"corpus file not found: {path}")

    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    documents = raw.get("documents") or []
    if not documents:
        raise ConfigError("corpus.yaml has no documents")

    docs: list[DocSpec] = []
    for entry in documents:
        missing = [k for k in ("id", "url", "page_type", "name") if not entry.get(k)]
        if missing:
            raise ConfigError(f"corpus document missing {missing}: {entry!r}")
        source_type = str(entry.get("source_type") or "html")
        pdf_file = entry.get("pdf_file")
        if source_type not in {"html", "pdf"}:
            raise ConfigError(f"{entry['id']}: unsupported source_type {source_type!r}")
        if source_type == "pdf":
            if not pdf_file:
                raise ConfigError(f"{entry['id']}: PDF document missing pdf_file")
            if not (ROOT / str(pdf_file)).exists():
                raise ConfigError(f"{entry['id']}: PDF file not found: {pdf_file}")
        raw_source_date = entry.get("source_date")
        source_date = (
            _parse_snapshot(raw_source_date) if raw_source_date is not None else None
        )
        docs.append(
            DocSpec(
                id=str(entry["id"]),
                url=str(entry["url"]),
                page_type=str(entry["page_type"]),
                name=str(entry["name"]),
                scheme=entry.get("scheme"),
                plan=entry.get("plan"),
                option=entry.get("option"),
                category=entry.get("category"),
                aliases=tuple(entry.get("aliases") or ()),
                source_type=source_type,
                pdf_file=str(pdf_file) if pdf_file else None,
                doc_kind=entry.get("doc_kind"),
                scheme_id=entry.get("scheme_id"),
                source_date=source_date,
                fact_overrides={
                    str(k): {str(ak): str(av) for ak, av in (v or {}).items()}
                    for k, v in (entry.get("fact_overrides") or {}).items()
                },
            )
        )

    ids = [d.id for d in docs]
    if len(set(ids)) != len(ids):
        raise ConfigError(f"duplicate document ids in corpus.yaml: {ids}")
    scheme_ids = [d.scheme_id for d in docs if d.scheme_id]
    if any(sid not in set(ids) for sid in scheme_ids):
        raise ConfigError(f"unknown scheme_id in corpus.yaml: {scheme_ids}")
    # PDFs legitimately share a document-hub URL (e.g. all SIDs cite the SID hub),
    # so URLs do not need to be unique across documents.

    api_key = os.getenv("GROQ_API_KEY", "").strip() or None
    if require_llm and not api_key:
        raise ConfigError("GROQ_API_KEY is not set (required for generation)")

    return Settings(
        docs=tuple(docs),
        educational_links=tuple(raw.get("educational_links") or ()),
        snapshot=_parse_snapshot(raw.get("snapshot")),
        capabilities=dict(raw.get("capabilities") or {}),
        groq_api_key=api_key,
        groq_model=os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b").strip(),
        embedding_model=os.getenv(
            "EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"
        ).strip(),
        chroma_dir=Path(os.getenv("CHROMA_DIR", str(CHROMA_DIR))),
        collection=os.getenv("COLLECTION", "mf_faq").strip(),
        top_k=int(os.getenv("TOP_K", "6")),
        mmr_lambda=float(os.getenv("MMR_LAMBDA", "0.7")),
        min_confidence=float(os.getenv("MIN_CONFIDENCE", "0.35")),
        max_answer_sentences=int(os.getenv("MAX_ANSWER_SENTENCES", "3")),
        allowed_origins=tuple(
            o.strip()
            for o in os.getenv("ALLOWED_ORIGINS", "http://localhost:5173").split(",")
            if o.strip()
        ),
        log_level=os.getenv("LOG_LEVEL", "info").strip(),
        docs_by_id={d.id: d for d in docs},
    )


def assert_allowed(url: str, settings: Settings) -> None:
    """Raise unless ``url`` is exactly one of the approved corpus pages."""
    allowed = {_norm_url(d.url) for d in settings.docs}
    if _norm_url(url) not in allowed:
        raise OutOfAllowlistError(f"URL is not in the corpus allowlist: {url}")


def is_educational(url: str, settings: Settings) -> bool:
    return _norm_url(url) in {_norm_url(u) for u in settings.educational_links}
