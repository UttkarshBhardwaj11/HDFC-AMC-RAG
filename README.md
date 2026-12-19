# Mutual Fund FAQ

Facts-only assistant for **HDFC AMC and its five Direct Growth schemes**, served from **six allowlisted Groww pages and 20 official HDFC PDF documents** (SID, KIM, Scheme Summary Document, Fund Facts, leaflets and factsheets). It answers AMC-level questions (CEO, trustees, AUM, address), per-scheme questions (expense ratio, exit load, manager, launch date, objective), and "all funds" summaries. Every factual answer is ≤3 sentences with exactly one source link and a freshness line. No advice, no performance or portfolio claims, no PII.

## Quickstart (5 lines)

```powershell
winget install Python.Python.3.12; python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
notepad .env   # add GROQ_API_KEY=... (model: qwen/qwen3.8-27b)
.\.venv\Scripts\python.exe -m ingest.pipeline --stage all --offline
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

Then `cd web; npm.cmd install; npm.cmd run dev` → <http://localhost:5173>.

## Deployed

Both services are deployed from `main` on Render (`render.yaml`):

- UI: <https://mutual-fund-faq-web.onrender.com>
- API: <https://mutual-fund-faq-api-qhyh.onrender.com> (`/api/health`, `/api/chat`)
- Source: <https://github.com/UttkarshBhardwaj11/HDFC-AMC-RAG>

`VITE_API_URL` is baked into the UI at build time; the API uses `ALLOWED_ORIGINS`
for CORS. Free-tier services sleep when idle, so the first request after a pause
may take a few seconds.

## Environment variables

| Var | Default | Purpose |
|---|---|---|
| `GROQ_API_KEY` | — | Required only for prose answers; fact answers are templated |
| `GROQ_MODEL` | `qwen/qwen3.8-27b` | pinned generation model |
| `EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | 384-dim embeddings |
| `CHROMA_DIR` | `data/chroma` | persisted vector index |
| `COLLECTION` | `mf_faq` | Chroma collection name |
| `TOP_K` / `MMR_LAMBDA` / `MIN_CONFIDENCE` | `6` / `0.7` / `0.35` | retrieval tuning |
| `MAX_ANSWER_SENTENCES` | `3` | hard cap on answer length |
| `ALLOWED_ORIGINS` | `http://localhost:5173` | CORS allowlist |
| `RATE_LIMIT_PER_MIN` | `300` | per-client `/api/chat` cap (429 over limit) |
| `API_URL` | `http://127.0.0.1:8000` | target for `eval/run_eval.py` |
| `VITE_API_URL` | same-origin | build-time API base for the React app |

`.env` is never committed. The loader needs network once (`--offline` reads snapshots thereafter).

## Phase map

| Phase | What it proves | How to run |
|---|---|---|
| P0 | Allowlist & config | `pytest tests/test_config.py -q` |
| P1 | Loading & extraction | `python -m ingest.pipeline --stage load --offline --verify` |
| P2 | Chunking | `python -m ingest.chunker --stats` |
| P3 | Embedding (ChromaDB) | `python -m ingest.embedder --rebuild` |
| P4 | Retrieval (hybrid BM25 + vector + MMR) | `python -m eval.run_eval --retrieval-only` |
| P5 | Generation & SSE API | `pytest tests/test_api_chat.py -q` |
| P6 | Guardrails | `python -m eval.run_eval --guardrails-only` |
| P7 | Chat UI | `cd web; npm.cmd run build` |
| P8 | End-to-end evaluation | `python -m eval.run_eval`, then `--final-gate` |

Each RAG stage is separately runnable via `python -m ingest.pipeline --stage {load,chunk,embed,all}`.

## API

`POST /api/chat` → SSE frames `token* → meta → source → done`; `GET /api/health`, `/api/examples`, `/api/corpus`.
`meta.kind` is `fact`, `aggregate`, `prose`, `clarify`, or `insufficient`. Aggregate
answers cover all five schemes but cite the AMC overview page so the one-link rule holds.
PDF-sourced facts cite the matching official HDFC document hub page (SID/KIM/SSD/factsheet),
or the scheme's official Fund Facts page for Fund Facts and expense/AUM values.
Terse follow-ups ("all", "what about the expense ratio?") reuse the previous user turn.
Refusals emit `meta.kind = "refusal"` before any retrieval and carry one educational link.

## Known limits

- Corpus is a fixed snapshot (6 HTML pages + 20 official HDFC PDFs); no crawling, no live market data, no cross-AMC answers.
- Performance, returns, NAV, holdings and portfolio-composition content is stripped from ingested PDFs and refused in chat.
- Prose answers need a Groq key; without one, an extractive fallback is used.
- The rate limiter is in-process and per-Python-process (not distributed).
- Fact wording is templated by design — variety is sacrificed for zero hallucination.
- `statement_download` steps come from one official Groww Help page added by user decision (see `docs/decisions.md`).

## Gates & evidence

See `docs/gates.md` for phase results, `docs/decisions.md` for design choices, `eval/report.md` for per-question metrics.
