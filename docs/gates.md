# Phase gates

Each phase must pass its gate before the next begins. Record the date, result, and
the exact command used.

| Phase | Gate | Date | Result | Evidence |
|---|---|---|---|---|
| P0 | Skeleton & allowlist | 2026-11-29 | PASS | `pytest tests/test_config.py -q` → 11 passed; allowlist enforced |
| P1 | Loading | 2026-11-29 | PASS | `python -m ingest.loader --offline --verify` + `pytest tests/test_extraction.py -q` → 30/30 facts vs `corpus-truth.csv` |
| P2 | Chunking | 2026-11-29 | PASS | `python -m ingest.chunker --stats` → 85 chunks; identical SHA-256 across two consecutive runs |
| P3 | Embedding | 2026-11-29 | PASS | `python -m ingest.embedder --rebuild` → 85 chunks, dim 384, `all-MiniLM-L6-v2`; re-run leaves count at 85 |
| P4 | Retrieval | 2026-11-29 | PASS | `python -m eval.run_eval --retrieval-only` → 31/31 (100%), no cross-scheme bleed |
| P5 | Generation | 2026-11-29 | PASS | `pytest tests/test_api_chat.py -q` → 13 passed; AC-1…AC-7, ≤3 sentences, exactly one allowlisted link, freshness line |
| P6 | Guardrails | 2026-11-29 | PASS | `python -m eval.run_eval --guardrails-only` → 40/40; `pytest tests/test_guardrails.py -q` → 48 passed; 0 PII echo, 0 retriever calls on refusal |
| P7 | UI | 2026-11-29 | PASS | `npm.cmd run build` → 38 modules, 0 errors; browser demo (chip→streamed answer→advice refusal→PII rejection); exactly 3 chips; Lighthouse a11y **100**, best practices **100**; 360 px simulated: 0 horizontal overflow; Stop aborts cleanly |
| P8 | Eval & polish | 2026-11-29 | PASS | `python -m eval.run_eval` → 31/31, citation validity 100%, refusal integrity 100%, sentence compliance 100%, p95 TTFT 30 ms / full 31 ms; `--final-gate` → 14/14 × 2; cold-start ingest 32.1 s |
| Deploy | GitHub + Render | 2026-11-30 | PASS | Pushed to `UttkarshBhardwaj11/HDFC-AMC-RAG` (`main`); API `https://mutual-fund-faq-api-qhyh.onrender.com/api/health` → 200, `llm_configured: true`, 6 docs / 85 chunks; UI `https://mutual-fund-faq-web.onrender.com` → 200 with Render API URL baked into bundle; live SSE smoke test: fact, refusal, prose, insufficient |
| Fix | Insufficient-source validation | 2026-11-30 | PASS | `pytest -q` → 103 passed; insufficient answers now validate against the allowlisted AMC source instead of the educational-link list (regression test added) |

## Resolved questions

1. **Statement download (AC-7) — resolved 2026-11-29.** The user chose to add
   one official Groww Help page with real steps. Corpus is now 6 pages
   (5 scheme/AMC pages + `groww_help_capital_gains`). `capabilities.statement_download`
   is `true`; the answer is a deterministic three-sentence fact with one citation
   to that help page.
