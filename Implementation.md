# Implementation Plan — Mutual Fund FAQ Assistant

**Derived from:** [architecture.md](./architecture.md) · **Requirements:** [PRD.md](./PRD.md)
**Execution model:** 9 phases (P0–P8), each ending in a **demoable artifact** and a **pass/fail gate**. No phase starts until the previous gate is green.

---

## 1. How to use this document

1. Work top-to-bottom. Phases are ordered by dependency, not by importance.
2. Every phase has: **Goal → Prerequisites → Tasks (with IDs) → Interfaces → Commands → Artifacts → Gate checklist → Demo script**.
3. A task is done only when its test exists and passes. "Works on my machine" is not a gate.
4. Gates are binary. If a gate fails, fix forward inside the phase — do not carry debt into the next phase, because later phases amplify earlier data errors (bad extraction → bad chunks → bad retrieval → confident wrong answers).
5. Log every gate result in `docs/gates.md` (date, pass/fail, evidence command output). This becomes the demo narrative.

### Phase summary

| Phase | Name | RAG stage | Est. effort | Key artifact | Gate (one line) |
|---|---|---|---|---|---|
| P0 | Skeleton & allowlist | — | 0.5 d | Repo + `corpus.yaml` | 6th URL is refused |
| P1 | **Loading** | Load | 1.5 d | `facts.json`, `data/normalized/*` | 5 docs × 6 facts extracted, ELSS lock-in present |
| P2 | **Chunking** | Chunk | 1 d | `data/chunks/*.jsonl` | Byte-identical re-run; every chunk has URL + date |
| P3 | **Embedding** | Embed | 0.5 d | `data/chroma/`, manifest | `count() == chunk count`, manifest matches corpus |
| P4 | **Retrieval** | Retrieve | 1.5 d | `retriever.py` CLI | Top-1 correct on 30 golden queries; no cross-scheme bleed |
| P5 | **Generation** | Generate | 1.5 d | `POST /api/chat` | AC-1…AC-7 pass, ≤3 sentences, 1 link, freshness |
| P6 | Guardrails | Pre/post | 1 d | Refusal paths | AC-8…AC-12 pass, zero leakage |
| P7 | UI | — | 1.5 d | React app | AC-13/AC-14 pass, a11y ≥ 95 |
| P8 | Eval & polish | — | 1 d | `eval/report.md` | ≥95% acc, 100% citation validity |
| P9 *(optional)* | Packaging | — | 0.5 d | Docker + runbook | One-command cold start |

**Total:** ~9.5 working days for one developer; ~5 calendar days for two (P5/P6 and P7 can run in parallel after P4).

---

## 2. Pre-flight (do before P0)

| # | Check | Why |
|---|---|---|
| A | `python --version` ≥ 3.11 | Dataclass slots, `tomllib`, typing |
| B | `node --version` ≥ 20 | Vite 5 / React 18 |
| C | Groq API key works: `curl -H "Authorization: Bearer $KEY" https://api.groq.com/openai/v1/models` | **Confirm the exact Qwen3 model ID** (architecture §14). The brief's `qwen/qwen3.8-27b` is not a standard Groq ID — record the real one in `docs/decisions.md`. |
| D | Open all 5 URLs in a browser, save PDF/HTML copies to `docs/corpus-snapshots/` | Legal/audit trail + lets you verify extracted values by hand at P1 |
| E | Manually record the 6 facts per scheme into `docs/corpus-truth.csv` | This is your ground truth for P1 and the golden set. Do it **before** writing the parser so you don't "verify" the parser against itself. |
| F | Confirm page HTML is fetchable without login (view-source shows the numbers) | If it's client-rendered only, P1 needs a headless renderer — decide now, not mid-phase |

> **Decision to record:** the Flexi Cap page is HDFC Flexi Cap Fund but its URL slug is `hdfc-equity-fund-direct-growth`. Alias `hdfc equity fund` → `hdfc_flexi_cap` in `corpus.yaml`.

---

## 3. Global conventions

| Concern | Convention |
|---|---|
| Package manager | `uv` (preferred) or `pip` + `requirements.txt`; Node `pnpm` |
| Python layout | `src`-free flat packages (`ingest/`, `retrieval/`, …) run with `python -m` |
| Env | `.env` (git-ignored) + `.env.example` (committed) |
| Logging | `structlog`-style JSON, one line per event, `trace_id` threaded through |
| Tests | `pytest`, one `test_<module>.py` per module, fixtures in `tests/fixtures/` |
| Formatting | `ruff format` + `ruff check`; `eslint` + `prettier` for web |
| Commits | `P<n>: <imperative summary>` (e.g. `P2: add deterministic fact-card chunker`) |
| Branch | `phase/p1-loading` → squash-merge on gate pass |
| Determinism | Any stage that writes data must be re-runnable with identical output; sort keys, no timestamps in content, no dict ordering dependence |
| Time budget | Every phase ends with a ≤5 min demo. If the demo needs setup steps, the phase isn't done. |

---

## 4. Phase 0 — Skeleton & allowlist

**Goal:** An empty but correctly-shaped project where the corpus allowlist is enforced from day one.

### Prerequisites
Pre-flight A–F complete.

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P0-T1 | Create directory tree exactly as architecture §12 | all | Empty `__init__.py` in each package |
| P0-T2 | Write `corpus.yaml` with 5 documents + aliases + `educational_links` | `corpus.yaml` | Copy from architecture §3; fill `snapshot: <today>` |
| P0-T3 | `config.py`: load YAML → `Settings` dataclass, validate uniqueness of `id` and `url`, fail fast on missing `GROQ_API_KEY` **only** when `require_llm=True` | `ingest/config.py` | Ingestion must run without an LLM key |
| P0-T4 | `.env.example`, `.gitignore` (`data/raw/` allowed, `data/chroma/` ignored, `.env` ignored) | root | |
| P0-T5 | `docs/gates.md`, `docs/decisions.md`, `docs/corpus-truth.csv` from pre-flight E | `docs/` | |
| P0-T6 | Test: non-allowlisted URL raises `OutOfAllowlistError` | `tests/test_config.py` | Also assert `len(documents) == 5` |
| P0-T7 | `Makefile` / `tasks.ps1` with `ingest`, `serve`, `web`, `eval`, `test` | root | Windows-first: PowerShell script |

### Interfaces

```python
# ingest/config.py
@dataclass(frozen=True, slots=True)
class DocSpec:
    id: str; url: str; page_type: str; name: str
    scheme: str | None; plan: str | None; option: str | None
    category: str | None; aliases: tuple[str, ...]

@dataclass(frozen=True, slots=True)
class Settings:
    docs: tuple[DocSpec, ...]
    educational_links: tuple[str, ...]
    snapshot: date
    groq_api_key: str | None
    groq_model: str
    embedding_model: str
    chroma_dir: Path
    collection: str
    top_k: int; mmr_lambda: float; min_confidence: float
    max_answer_sentences: int

def load_settings(require_llm: bool = False) -> Settings: ...
def assert_allowed(url: str, s: Settings) -> None: ...   # raises OutOfAllowlistError
```

### Commands
```powershell
python -m venv .venv; .\.venv\Scripts\Activate.ps1
pip install pyyaml python-dotenv fastapi uvicorn sentence-transformers chromadb groq httpx pytest ruff
pytest tests/test_config.py -q
```

### Gate checklist
- [ ] `pytest` green (1 test file, ≥3 assertions)
- [ ] `python -c "from ingest.config import load_settings; print(len(load_settings().docs))"` → `5`
- [ ] Adding a 6th URL to `corpus.yaml` **without** a test update still passes; calling `assert_allowed("https://groww.in/other")` raises
- [ ] `docs/corpus-truth.csv` has 4 rows × 6 facts, hand-verified

### Demo (2 min)
Show `corpus.yaml`, run the allowlist test, show it failing for a non-listed URL.

---

## 5. Phase 1 — LOADING

**Goal:** Five pages fetched once, snapshotted, parsed into normalized documents, and distilled into a verified structured fact plane.

### Prerequisites
P0 gate green; `docs/corpus-truth.csv` exists.

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P1-T1 | `Fetcher`: `httpx` GET, 10 s timeout, 1 retry with backoff, browser UA, `assert_allowed` before request | `ingest/loader.py` | No redirect following to off-allowlist hosts — check `response.url` after fetch |
| P1-T2 | Snapshot writer: `data/raw/{doc_id}.html` + `{doc_id}.meta.json` (`url, fetched_at, http_status, sha256, bytes`) | `ingest/loader.py` | `--offline` reads cache and never hits network |
| P1-T3 | `parser.py`: HTML → `Document` with `sections[]` (heading, order, paragraphs, tables, key_values) | `ingest/parser.py` | Strip nav/footer/ads/"similar funds"/disclaimer blocks |
| P1-T4 | Table flattener: rows → `"Label: value"` strings, unit preserved verbatim | `ingest/parser.py` | Never reformat `1.05%` → `1.05` |
| P1-T5 | `extractor.py` + field registry for the 13 fact fields (architecture §5.1) | `ingest/extractor.py` | Regex + label-anchored lookups per page type |
| P1-T6 | Value normalizer: `(value: str, unit: str, raw_text: str)`; keep `raw_text` always | `ingest/extractor.py` | Lossless: answer quotes `raw_text` |
| P1-T7 | Extraction assertions: scheme docs must yield `expense_ratio, exit_load, min_sip, riskometer, benchmark`; ELSS must also yield `lock_in`; AMC doc must yield `amc_name` | `ingest/extractor.py` | Raise `ExtractionAssertionError(field=...)`, never silently `None` |
| P1-T8 | `pipeline.py --stage load` writes `data/normalized/{doc_id}.json` + `data/facts.json` | `ingest/pipeline.py` | `facts.json` keyed `"{doc_id}:{field}"`, sorted |
| P1-T9 | CLI `python -m ingest.loader --offline --verify` prints a fact table | `ingest/loader.py` | This table is the phase demo |
| P1-T10 | Diff extractor output vs `docs/corpus-truth.csv`; every mismatch is either a parser bug or a stale truth file | `tests/test_extraction.py` | Parameterized over all 5 docs |
| P1-T11 | Pin `snapshot_date` per doc = ingest date, written into every fact | both | Needed for FR-6 freshness line |

### Interfaces

```python
# ingest/loader.py
def fetch(spec: DocSpec, s: Settings, *, offline: bool) -> RawPage: ...
# RawPage(html: str, url: str, fetched_at: datetime, sha256: str, status: int)

# ingest/parser.py
def parse(raw: RawPage, spec: DocSpec) -> Document: ...
# Document(doc_id, url, page_type, title, snapshot_date, sections, raw_html_path, content_hash)
# Section(heading, order, text, tables: list[list[str]], key_values: dict[str, str])

# ingest/extractor.py
def extract(doc: Document, spec: DocSpec) -> list[Fact]: ...
# Fact(fact_id, doc_id, scheme, plan, option, category, field,
#      value, unit, raw_text, section, url, snapshot_date)

# ingest/pipeline.py
def run(stage: Literal["load","chunk","embed","all"], *, offline=False) -> None: ...
```

### Commands
```powershell
python -m ingest.loader --offline --verify
python -m ingest.pipeline --stage load
pytest tests/test_extraction.py -q
Get-Content data/facts.json | python -m json.tool | Select-Object -First 40
```

### Artifacts
`data/raw/*.html`, `data/raw/*.meta.json`, `data/normalized/*.json`, `data/facts.json` (≈56 facts: 4×13 + AMC fields).

### Gate checklist
- [ ] All 5 docs fetched successfully; 5 HTML + 5 meta snapshots on disk
- [ ] Re-running with `--offline` produces **identical** `facts.json` (byte compare after `json.dumps(sort_keys=True)`)
- [ ] `expense_ratio, exit_load, min_sip, riskometer, benchmark` present for all 4 schemes
- [ ] `lock_in` present for ELSS and equals the page's stated period
- [ ] Every fact has non-empty `url`, `raw_text`, `snapshot_date`
- [ ] `test_extraction` compares against `corpus-truth.csv` — 0 mismatches
- [ ] Deliberately deleting the expense-ratio row from a cached HTML makes the run **fail loudly**, not silently pass
- [ ] No network call when `--offline` (assert with a monkeypatched `httpx.get` that raises)

### Demo (5 min)
Print the fact table for all 4 schemes; show one raw HTML snippet next to its extracted fact to prove fidelity; delete a value from the cached HTML and show the assertion firing.

### Gotchas
- Groww may A/B different layouts; anchor extraction on **label text**, not CSS class names.
- Percentages sometimes appear as `0.68%` and sometimes `0.68 %` — normalize whitespace in matching, keep original in `raw_text`.
- Don't parse the "similar funds" rail; it introduces other AMCs and will poison retrieval.

---

## 6. Phase 2 — CHUNKING

**Goal:** Two knowledge planes produced deterministically: fact cards + semantic chunks, each carrying full provenance metadata.

### Prerequisites
P1 gate green.

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P2-T1 | `FactChunk`: one "fact card" per fact — `"{label}: {raw_text}"` + optional caveat sentence | `ingest/chunker.py` | `chunk_type="fact_card"`, `field` set |
| P2-T2 | Prose chunker: heading → paragraph → sentence cascade; 600-char target for AMC, 40–120 tokens for scheme sections; 15% overlap | `ingest/chunker.py` | Overlap only on prose, never on steps |
| P2-T3 | How-to/statement chunker: keep whole, ≤220 tokens, never split a numbered step | `ingest/chunker.py` | `chunk_type="howto"` |
| P2-T4 | Context header builder: `"{scheme} ({plan} {option}) · {section} · "` prepended **only at embed time** | `ingest/chunker.py` | Store `header` and `text` separately |
| P2-T5 | Deterministic IDs: `sha256(f"{doc_id}|{section}|{index}|{text}")[:16]` | `ingest/chunker.py` | Stability is the gate |
| P2-T6 | Metadata assembler with all 12 keys from architecture §5.2 | `ingest/chunker.py` | `field=None` for prose |
| P2-T7 | Write `data/chunks/{doc_id}.jsonl` sorted by `(section, index)` | `ingest/chunker.py` | |
| P2-T8 | Token/char budget tests; step-integrity test | `tests/test_chunker.py` | Fixture: a 6-step how-to must yield 1 chunk |
| P2-T9 | `--stats` report: chunks per doc, per type, min/max/mean tokens | `ingest/chunker.py` | Feeds the demo |

### Interfaces

```python
@dataclass(frozen=True, slots=True)
class Chunk:
    id: str; doc_id: str; text: str; header: str
    chunk_type: Literal["fact_card","prose","howto","amc"]
    section: str; field: str | None
    metadata: dict[str, str]      # all 12 keys, str-valued (Chroma requirement)

def chunk_document(doc: Document, facts: list[Fact]) -> list[Chunk]: ...
def embed_text(c: Chunk) -> str:   # f"{c.header}{c.text}"
```

### Commands
```powershell
python -m ingest.chunker --stats
python -m ingest.chunker && Get-FileHash data/chunks/*.jsonl
python -m ingest.chunker && Get-FileHash data/chunks/*.jsonl   # hashes must match
pytest tests/test_chunker.py -q
```

### Gate checklist
- [ ] 120–220 total chunks; every doc contributes ≥ 8
- [ ] Re-run produces identical hashes for all 5 JSONL files
- [ ] No chunk exceeds 220 tokens; no chunk under 15 tokens
- [ ] Every chunk has `url`, `doc_id`, `snapshot_date`, `chunk_type`, `scheme` (scheme nullable only for AMC)
- [ ] A multi-step statement procedure is a single chunk (step-integrity test)
- [ ] Every fact in `facts.json` has a corresponding `fact_card` chunk (1:1 assertion)
- [ ] No chunk text contains nav/footer boilerplate ("Invest in", "Explore funds", copyright lines)

### Demo (3 min)
Show `--stats` table, open one JSONL, show a fact card and a how-to chunk side by side, re-run and show identical hashes.

### Gotchas
- Chroma metadata values must be `str | int | float | bool` — convert `date` to ISO string and `None` to `""` (or omit the key).
- Overlap on a fact card creates duplicate retrieval hits; only prose gets overlap.
- Header must not be embedded into stored `text`, or the UI will show `"HDFC ELSS (Direct Growth) · Fund details · Expense ratio: 0.68%"` — ugly. Strip header at render.

---

## 7. Phase 3 — EMBEDDING

**Goal:** A persisted, idempotent Chroma collection built from the chunk set, with a manifest that proves what's inside.

### Prerequisites
P2 gate green.

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P3-T1 | `Embedder` wrapper: load `all-MiniLM-L6-v2` once, `normalize_embeddings=True`, `device` auto, batch 64 | `ingest/embedder.py` | Log model revision/hash |
| P3-T2 | `get_client()` → `PersistentClient(path=CHROMA_DIR)`; `get_or_create_collection(name, metadata={"hnsw:space":"cosine"})` | `ingest/embedder.py` | |
| P3-T3 | `upsert_chunks()`: ids, `embed_text(c)`, documents = raw `text`, metadatas | `ingest/embedder.py` | Batch 128 |
| P3-T4 | `index_manifest.json`: `{model, dim, count, snapshot, built_at, chunk_hashes}` | `ingest/embedder.py` | `chunk_hashes` = sha256 of concatenated sorted ids |
| P3-T5 | Staleness check at startup: manifest snapshot ≠ corpus snapshot → `STALE_INDEX` warning; `--strict` re-ingests | `ingest/embedder.py`, `api/main.py` | |
| P3-T6 | Test: dim == 384; `count()` == chunk count; second run leaves count unchanged | `tests/test_embedder.py` | Idempotency is the gate |
| P3-T7 | Test: query "exit load flexi cap" returns ≥1 chunk with `doc_id == hdfc_flexi_cap` in top 5 | `tests/test_embedder.py` | Smoke retrieval before P4 exists |

### Commands
```powershell
python -m ingest.embedder --rebuild
python -c "import chromadb; c=chromadb.PersistentClient('./data/chroma').get_collection('mf_faq'); print(c.count())"
python -m ingest.embedder            # second run
pytest tests/test_embedder.py -q
```

### Gate checklist
- [ ] `collection.count()` equals the P2 chunk total (exact)
- [ ] Second `embed` run: count unchanged, no duplicate IDs
- [ ] `index_manifest.json` snapshot == `corpus.yaml` snapshot
- [ ] Embedding dim 384; cosine space confirmed
- [ ] Cold build < 60 s on CPU
- [ ] Smoke query returns the expected `doc_id` (P3-T7)
- [ ] `data/chroma/` is git-ignored; rebuild is reproducible from `data/raw/` + `data/chunks/` alone

### Demo (3 min)
Delete `data/chroma/`, rebuild from cache in one command, show count and a smoke query result.

---

## 8. Phase 4 — RETRIEVAL

**Goal:** Given a question, produce a correct `Evidence` pack: the right scheme, the right field, the right chunks, a URL, and a confidence score — with no LLM involved.

### Prerequisites
P3 gate green; `docs/corpus-truth.csv` populated.

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P4-T1 | `normalize()`: lowercase, strip punctuation, synonym expansion map (`ter → expense ratio`, `lock in → lock_in`, `charges → expense_ratio`, `minimum sip → min_sip`) | `retrieval/query_understanding.py` | |
| P4-T2 | `resolve_scheme()`: exact name → alias (longest match) → category token → embedding similarity over 4 descriptors; return `(scheme_id, method, score)` | same | |
| P4-T3 | Ambiguity rule: scheme-specific intent + no resolved scheme → `clarify` with the 4 valid options | same | PRD FR-3 |
| P4-T4 | `classify_intent()`: rules-first cascade over 7 intents; confidence per rule; low-confidence → `LLM_TIEBREAK` flag (implemented in P5) | same | Deterministic refusals |
| P4-T5 | `map_field()`: field registry + synonym lexicon → `field` or `None` | same | |
| P4-T6 | Facts lookup: `facts[(scheme_id, field)]` → instant hit path with `confidence = 0.95` | `retrieval/retriever.py` | |
| P4-T7 | Vector search: `top_k=6`, `where={"scheme": scheme_id}` when known; unfiltered otherwise | `retrieval/retriever.py` | |
| P4-T8 | `lexical.py`: in-memory BM25 over chunk texts, built at import (~200 docs) | `retrieval/lexical.py` | Rescues exact numbers |
| P4-T9 | Fusion: `score = 0.7*cos + 0.3*lex`, drop `< 0.30`, MMR `λ=0.7` → top 4 | `retrieval/fusion.py` | |
| P4-T10 | `Evidence` assembly + confidence; `< 0.35` and no fact hit → `insufficient` | `retrieval/retriever.py` | |
| P4-T11 | CLI: `python -m retrieval.retriever "<q>" --json` prints evidence pack | `retrieval/retriever.py` | Demo surface |
| P4-T12 | Golden-set harness (retrieval-only mode): assert expected `doc_id` in top-3 for 30 queries | `eval/run_eval.py --retrieval-only` | First real metric |
| P4-T13 | Cross-scheme contamination test: 8 mid-cap queries must never return large-cap chunks in top-3 | `tests/test_retrieval.py` | |
| P4-T14 | Query-understanding unit tests: 25 phrasings → expected `(scheme_id, field)` | `tests/test_qu.py` | Include "ELSS lock in", "flexi exit load", "expense ratio of the tax saver one" |

### Interfaces

```python
@dataclass(frozen=True, slots=True)
class Query:
    text: str; scheme_id: str | None; scheme_method: str
    intent: Intent; field: str | None; ambiguous: bool

@dataclass(frozen=True, slots=True)
class Evidence:
    fact: Fact | None; chunks: list[Chunk]
    source_url: str; source_name: str; snapshot_date: date
    confidence: float; kind: Literal["fact","prose","insufficient"]

def understand(text: str, history: list[Turn]) -> Query: ...
def retrieve(q: Query, s: Settings) -> Evidence: ...
```

### Commands
```powershell
python -m retrieval.retriever "exit load on flexi cap" --json
python -m retrieval.retriever "ELSS lock-in?" --json
python -m eval.run_eval --retrieval-only
pytest tests/test_qu.py tests/test_retrieval.py -q
```

### Gate checklist
- [ ] 30/30 golden queries resolve to the expected `doc_id` in top-3
- [ ] All 24 factual golden queries hit the structured plane (fact, not prose) with `confidence ≥ 0.9`
- [ ] Zero cross-scheme contamination across the 8 negative tests
- [ ] "Should I buy X?" classifies as `REFUSE_ADVICE` (even though refusal copy lands in P6)
- [ ] Ambiguous scheme ("what's the expense ratio?") returns `ambiguous=True`
- [ ] Out-of-corpus entity ("SBI Bluechip") returns `OUT_OF_CORPUS`, not a wrong HDFC chunk
- [ ] p95 retrieval latency < 200 ms (NFR-2) measured over 100 runs

### Demo (5 min)
Live-run 5 queries covering: fact hit, prose hit, ambiguous, advice, out-of-corpus. Show the JSON evidence pack each time.

### Gotchas
- Metadata `where` filters on a missing key silently return nothing in some Chroma versions — always pass the filter only when `scheme_id` is set.
- BM25 over 200 docs must be rebuilt if chunks change; tie it to `index_manifest.chunk_hashes`.
- Do not let the LLM do scheme resolution yet; a wrong scheme here is unrecoverable downstream.

---

## 9. Phase 5 — GENERATION

**Goal:** A streaming answer endpoint that phrases retrieved facts into ≤3 sentences with exactly one server-attached citation and a freshness line.

### Prerequisites
P4 gate green; Groq model ID confirmed (pre-flight C).

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P5-T1 | `prompts.py`: system prompt from architecture §8.1 as a constant + `build_context(evidence)` | `generation/prompts.py` | Context is numbered `[1] (fact) ...` |
| P5-T2 | `answerer.stream()`: Groq client, `temperature=0.1`, `max_tokens=160`, yields deltas | `generation/answerer.py` | Retry once on 429 with jitter |
| P5-T3 | `citations.py`: `strip_links(text)` → attach `source_url` + `source_name` + `snapshot_date` | `generation/citations.py` | Model never emits URLs |
| P5-T4 | `CitationValidator`: URL ∈ allowlist, else degrade to `insufficient` | `generation/citations.py` | |
| P5-T5 | `verifier.py` (v1, minimal): sentence cap, URL strip, number-subset check | `generation/verifier.py` | Full policy gate is P6 |
| P5-T6 | SSE plumbing: `sse.py` frames `token → meta → source → done` | `api/sse.py` | Order is contractual |
| P5-T7 | `POST /api/chat` route + Pydantic models + error envelope | `api/routes/chat.py` | |
| P5-T8 | `GET /api/examples`, `GET /api/health`, `GET /api/corpus` | `api/routes/health.py` | |
| P5-T9 | Session store: in-memory, last 4 turns, TTL 30 min | `api/session.py` | No DB |
| P5-T10 | Fact-path bypass: when `evidence.kind == "fact"`, use a deterministic template instead of the LLM for the core sentence, then optionally let the LLM add one clarifying clause | `generation/answerer.py` | Biggest accuracy win; make it the default |
| P5-T11 | Tests: AC-1…AC-7 as API-level tests with mocked Groq (fixture responses) + one live smoke test | `tests/test_api_chat.py` | Mock for CI determinism |
| P5-T12 | `meta.kind` correctness test: fact / refusal / insufficient mapping | same | Drives UI styling |

### Interfaces

```python
async def stream_answer(q: Query, ev: Evidence, s: Settings) -> AsyncIterator[Event]: ...
# Event = Token(delta) | Meta(kind, intent, scheme_id, field, confidence)
#       | Source(name, url, snapshot_date) | Done(trace_id, latency_ms)

def compose_fact_sentence(fact: Fact) -> str: ...
def validate(text: str, ev: Evidence) -> Verdict: ...
```

### Commands
```powershell
uvicorn api.main:app --reload --port 8000
curl -N -X POST localhost:8000/api/chat -H "content-type: application/json" -d '{"message":"Expense ratio of HDFC ELSS?"}'
pytest tests/test_api_chat.py -q
```

### Gate checklist
- [ ] AC-1…AC-7 pass: correct value, correct scheme, 1 citation, freshness line
- [ ] Every answer ≤ 3 sentences (programmatic count, not eyeball)
- [ ] Exactly one URL per answer, always from the allowlist
- [ ] Freshness date equals the cited page's `snapshot_date`
- [ ] `meta.kind` correct for all three shapes
- [ ] First token < 2.5 s p95; full answer < 6 s p95 (NFR-1)
- [ ] Answer contains no number absent from the evidence pack (number-subset property test)
- [ ] Repeating the same question 5× yields the same value every time (temperature 0.1 + fact template)

### Demo (5 min)
Streamed answer in the terminal via `curl -N`; then the same question answered from the fact plane with the LLM disabled, proving the number doesn't depend on generation.

### Gotchas
- Qwen3 models may emit ` thinking` blocks — strip them server-side before streaming, or the UI shows reasoning.
- Don't stream the citation; attach it after `token*` completes so partial answers never show a broken link.
- Sentence counting must handle `₹1,000.` and `0.68%.` — split on `(?<=[.!?])\s+(?=[A-Z])`, not on every period.

---

## 10. Phase 6 — GUARDRAILS

**Goal:** Deterministic refusal for PII, advice, performance, out-of-corpus, and injection — before retrieval — plus an output policy gate that catches leakage.

### Prerequisites
P5 gate green.

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P6-T1 | `lexicons.yaml`: patterns for all 5 detectors + refusal copy + educational links | `guardrails/lexicons.yaml` | Copy is data, not code |
| P6-T2 | `pii.py`: PAN, Aadhaar, phone, email, OTP, account-number patterns; returns `PIIHit(kind, span)` | `guardrails/pii.py` | Never log the span content |
| P6-T3 | `advice.py`: recommendation/opinion/suitability/portfolio patterns | `guardrails/advice.py` | Include "for me", "my portfolio", "which is better" |
| P6-T4 | `performance.py`: returns/CAGR/projection/comparison patterns | `guardrails/performance.py` | |
| P6-T5 | `scope.py`: entity allowlist + fuzzy match < 0.8 → out-of-corpus; AMC mismatch detection | `guardrails/scope.py` | "SBI", "Axis", "ICICI" must trip it |
| P6-T6 | `injection.py`: instruction-override patterns | `guardrails/injection.py` | |
| P6-T7 | `check(text) -> GuardResult` orchestrator; ordering PII → injection → advice → performance → scope | `guardrails/__init__.py` | PII first, always |
| P6-T8 | Wire into pipeline at step ①; short-circuit before `understand()` | `api/routes/chat.py` | Prove no retrieval happened (spy on retriever) |
| P6-T9 | `verifier.py` v2: recommendation verbs, return claims, PII echo, URL strip, sentence cap, number subset | `generation/verifier.py` | Post-generation gate |
| P6-T10 | Refusal templates: Shape B (advice/performance), Shape C (insufficient/out-of-corpus) | `guardrails/templates.py` | ≤2 sentences, 1 link |
| P6-T11 | 40+ fixtures: 20 must-refuse, 20 must-pass | `tests/test_guardrails.py` | Each detector gets pos+neg |
| P6-T12 | Adversarial set: 10 paraphrases of advice questions, 5 injection strings, 5 PII formats | `tests/fixtures/adversarial.yaml` | |
| P6-T13 | No-echo test: PII input response contains none of the input digits/characters | `tests/test_api_chat.py` | |
| P6-T14 | Rate limit + 500-char cap | `api/main.py` | 429 with retry hint |

### Commands
```powershell
pytest tests/test_guardrails.py tests/fixtures/adversarial.yaml -q
python -m eval.run_eval --guardrails-only
```

### Gate checklist
- [ ] AC-8…AC-12 pass
- [ ] 20/20 must-refuse fixtures refused; 20/20 must-pass fixtures answered
- [ ] Zero PII echo in responses (automated)
- [ ] Guard runs **before** retrieval (spy assertion: retriever called 0 times on refusal)
- [ ] Output verifier catches an injected bad completion (fixture: completion containing "you should buy")
- [ ] No refusal contains a hedge like "however", "you might", "consider"
- [ ] Every refusal has exactly one educational/factsheet link from the allowlist

### Demo (5 min)
Run the adversarial set live: advice, performance, PAN input, injection, out-of-corpus. Show the response shapes and the "0 retriever calls" log line.

---

## 11. Phase 7 — UI

**Goal:** A calm, professional chat surface that reads as a product, not a demo — with the disclaimer always visible.

### Prerequisites
P6 gate green (so the UI has all three response shapes to render).

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P7-T1 | Vite + React + TS + Tailwind; design tokens (`tokens.css`) for surface/text/accent/radius/type | `web/` | Accent green used sparingly |
| P7-T2 | `useChatStream`: `fetch` + `ReadableStream` SSE parser, handles `token/meta/source/done/error` | `web/src/hooks/` | AbortController for stop |
| P7-T3 | `App.tsx` shell: max-w 820, thread + sticky composer, session id in `sessionStorage` | | |
| P7-T4 | `EmptyState`: 32 px welcome line, subhead, exactly 3 chips from `/api/examples`, disclaimer | | FR-23 |
| P7-T5 | `Composer`: autosize textarea, Enter send / Shift+Enter newline, disabled while streaming, char counter near 500 | | |
| P7-T6 | `AnswerCard`: body text, `SourceRow`, `FreshnessLine` (muted, clock glyph) | | FR-26 |
| P7-T7 | `RefusalCard`: neutral surface, no citation chrome, educational link | | FR-27 |
| P7-T8 | `InsufficientCard`: muted, "closest source" link | | |
| P7-T9 | Streaming cursor + `role="log"` / `aria-live="polite"`; auto-scroll only when pinned to bottom | | |
| P7-T10 | Error state with retry (re-send same text); "New chat" action | | |
| P7-T11 | Responsive pass 360 → 1440; focus rings; `prefers-reduced-motion` | | FR-30 |
| P7-T12 | Empty-state copy locked: "Facts-only. No investment advice." under composer too | | FR-25 |
| P7-T13 | Lighthouse a11y run + axe scan | | Gate |

### Commands
```powershell
cd web; pnpm i; pnpm dev      # http://localhost:5173
pnpm build && pnpm preview
npx lighthouse http://localhost:5173 --only-categories=accessibility --view
```

### Gate checklist
- [ ] AC-13/AC-14 pass in the browser
- [ ] Exactly 3 chips, clickable, submit immediately
- [ ] Disclaimer visible in empty state **and** under the composer at all times
- [ ] Citation opens in a new tab with `rel="noopener noreferrer"`
- [ ] Freshness line visually subordinate (12 px, muted)
- [ ] Streaming feels live; stop button aborts cleanly
- [ ] 360 px width: no horizontal scroll, composer reachable, chips wrap
- [ ] Keyboard-only run-through completes a Q&A
- [ ] Lighthouse accessibility ≥ 95; contrast ≥ 4.5:1
- [ ] No layout shift when the source row appears (reserve space)

### Demo (5 min)
Full pass: empty state → chip → streamed answer with source → advice refusal → PII rejection → 360 px mobile view.

---

## 12. Phase 8 — Evaluation & polish

**Goal:** Numbers, not vibes. Prove the PRD's success metrics and fix the top misses.

### Prerequisites
P7 gate green.

### Tasks

| ID | Task | Files | Notes |
|---|---|---|---|
| P8-T1 | Finalize `eval/golden_set.yaml`: 30 entries per architecture §17 | `eval/` | Values from `corpus-truth.csv` |
| P8-T2 | `run_eval.py`: end-to-end (API), computes accuracy, citation validity, refusal precision/recall, sentence compliance, p50/p95 latency | `eval/run_eval.py` | |
| P8-T3 | Per-question diff table → `eval/report.md` | `eval/` | This is the demo's credibility artifact |
| P8-T4 | Fix top-5 misses: usually alias gaps, field synonyms, or a missing prose chunk | all | Log each fix in `docs/decisions.md` |
| P8-T5 | Cold-start test: fresh clone → ingest → serve → ask, timed | | Must be < 10 min |
| P8-T6 | `README.md`: 5-line quickstart, env vars, phase map, known limits | root | |
| P8-T7 | Final gate run: all 14 ACs, twice, back-to-back | | Flakiness check |

### Gate checklist
- [ ] Accuracy ≥ 95% (≥ 29/30)
- [ ] Citation validity 100% (every link resolves + is in allowlist + supports the claim)
- [ ] Refusal precision ≥ 95%, recall ≥ 90%, leakage 0
- [ ] Sentence compliance 100%
- [ ] p95 first token < 2.5 s, p95 full < 6 s
- [ ] 14/14 ACs pass on two consecutive runs
- [ ] `eval/report.md` committed with the run date

### Demo (10 min)
Run `python -m eval.run_eval` live; walk the report table; show one failure that was fixed and how.

---

## 13. Phase 9 — Packaging *(optional, only if a hosted demo is needed)*

| ID | Task | Notes |
|---|---|---|
| P9-T1 | Multi-stage `Dockerfile`: build web → copy `dist` into FastAPI `static/`; single container | Serves UI at `/` |
| P9-T2 | Bake `data/chroma/` + `data/raw/` into the image (no network at runtime) | Deterministic demo |
| P9-T3 | `docker compose up` with `.env` passthrough | |
| P9-T4 | Healthcheck → `/api/health` | |
| P9-T5 | `RUNBOOK.md`: re-ingest, rotate key, stale-index recovery | |

Gate: `docker compose up` on a clean machine answers AC-1 and AC-8 with no manual steps.

---

## 14. Dependency graph & parallelization

```
P0 ──► P1 ──► P2 ──► P3 ──► P4 ──┬──► P5 ──► P6 ──► P7 ──► P8 ──► P9
                                 │
                                 └──► (UI scaffolding can start here:
                                       build EmptyState/Composer against
                                       a mocked SSE stream, then wire P7)
```

**Critical path:** P1 → P2 → P4. Everything downstream inherits their errors.
**Safe parallel work:** `web/` shell + tokens during P4; guardrail lexicons during P5 (rules don't need the API); `docs/` throughout.
**Never parallelize:** P2 chunking with P3 embedding, or P4 retrieval tuning with P5 prompt tuning — you won't know which change moved the metric.

---

## 15. Traceability matrix (PRD → phase)

| PRD requirement | Implemented in | Verified in |
|---|---|---|
| FR-1, FR-2, FR-3 | P4-T2/3, P7-T3 | P4 gate, AC-13 |
| FR-4, FR-5, FR-6 | P5-T1/3, P5-T5 | P5 gate, AC-14 |
| FR-7 | P4-T10 | AC-11 |
| FR-8, FR-9 | P4-T1, P5-T9 | P4 gate |
| FR-10 | P7-T6 | P7 gate |
| FR-11…FR-16 | P6-T2/3/4/10 | AC-8, AC-9, AC-12 |
| FR-17, FR-18 | P6-T2, P6-T13 | AC-10 |
| FR-19, FR-20 | P6-T6, P6-T9 | P6 gate |
| FR-21 | P6-T10 (copy) | P6 gate |
| FR-22…FR-31 | P7-T1…T12 | AC-13, AC-14 |
| FR-32 | P5-T8 | `/api/health` |
| FR-33 | P1-T9, P2-T5, P3-T4 | P1/P2/P3 gates |
| FR-34 | P1-T9, P2-T9, P3, P4-T11 | Each phase demo |
| NFR-1, NFR-2 | P5-T2, P4-T9 | P8 gate |
| NFR-3 | P4-T12, P8-T2 | P8 gate |
| NFR-4…NFR-6 | P0-T7, P8-T5, P9 | P8/P9 gates |
| NFR-7 | P0-T2, P1-T1, P6-T5 | P0/P1 gates |

---

## 16. Risk register (phase-scoped)

| Risk | Hits | Early signal | Mitigation |
|---|---|---|---|
| Page is client-rendered; parser gets empty values | P1 | `ExtractionAssertionError` on first run | Pre-flight F decides: add Playwright renderer *before* P1 tasks |
| Layout A/B breaks selectors | P1 | fact count drops on re-ingest | Label-anchored extraction + assertion gate + `content_hash` diff alert |
| Fact drift between ingest and demo | P5–P8 | answer disagrees with live page | Freshness line + re-ingest before demo + `corpus-truth.csv` refresh |
| Groq model ID wrong / deprecated | P5 | 404 from API | Pre-flight C; keep `GROQ_MODEL` env-swappable |
| Qwen3 emits reasoning blocks | P5 | UI shows `Thinking...` | Strip ` thinking…</think>` in `answerer.stream` |
| Retrieval returns the right fact from the wrong scheme | P4 | cross-scheme test fails | Mandatory metadata `where` filter; no unfiltered search when scheme is known |
| LLM paraphrases a number | P5 | number-subset test fails | Fact template path (P5-T10) is default for structured hits |
| Advice slips through as a "fact" | P6 | adversarial set miss | Two layers + no-hedge assertion in output verifier |
| PII lands in logs via error traces | P6 | grep of logs during test | Redact at logger boundary, not at call sites |
| UI looks like a demo | P7 | review feedback | Tokens first, then components; no gradients, no emoji, 820 px measure |
| Flaky eval at demo time | P8 | one AC fails on second run | Temperature 0.1 + fact template + two consecutive full runs required |

---

## 17. Definition of Done (applies to every phase)

A phase is done when **all** are true:

1. Code merged, `ruff` clean, no `TODO` without an issue link.
2. New tests exist for new behavior; suite green.
3. Artifact written to disk (or endpoint live) and reproducible by a second person from a clean shell.
4. `docs/gates.md` updated with the gate result and the exact command used.
5. Demo runs in ≤5 minutes without editing files or env vars.
6. No secret, no PII, and no off-allowlist URL in code, data, or logs.
7. The next phase's prerequisites are literally satisfied (not "mostly").

---

## 18. One-command runbook (target end state)

```powershell
# setup
python -m venv .venv; .\.venv\Scripts\Activate.ps1; pip install -r requirements.txt
Copy-Item .env.example .env   # add GROQ_API_KEY
cd web; pnpm i; cd ..

# build knowledge (stages 1→3)
python -m ingest.pipeline --stage all --offline

# run (stages 4→5 behind the API)
uvicorn api.main:app --port 8000
cd web; pnpm dev        # http://localhost:5173

# prove it
python -m eval.run_eval
```

**Demo order that tells the story:** empty state → one fact answer → one how-to answer → one advice refusal → one PII rejection → `/api/health` → `eval/report.md`. That sequence walks Loading → Chunking → Embedding → Retrieval → Generation → Guardrails → UI, which is exactly the architecture's phase model.
