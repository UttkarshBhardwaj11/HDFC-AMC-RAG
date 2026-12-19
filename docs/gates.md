# Phase gates

Each phase must pass its gate before the next begins. Record the date, result, and
the exact command used.

| Phase | Gate | Date | Result | Evidence |
|---|---|---|---|---|
| P0 | Skeleton & allowlist | 2026-11-29 | PASS | `pytest tests/test_config.py -q` → 11 passed; allowlist enforced |
| P1 | Loading | 2026-11-29 (updated 2026-12-01) | PASS | `pytest tests/test_extraction.py -q` → 41 passed (35 truth rows + 6 extraction checks); expanded AMC facts (overview, CEO, MD, CIO, trustees, sponsors, address, incorporation) and scheme facts (objective, fund house, launch date, registrar, turnover, minimum withdrawal, stamp duty) from `__NEXT_DATA__` |
| P2 | Chunking | 2026-11-29 (updated 2026-12-01) | PASS | `python -m ingest.chunker --stats` → 128 chunks / 87 facts; determinism test still passes |
| P3 | Embedding | 2026-11-29 (updated 2026-12-01) | PASS | `python -m ingest.embedder --rebuild` → 128 chunks, dim 384, `all-MiniLM-L6-v2`; manifest snapshot `2026-11-29` |
| P4 | Retrieval | 2026-11-29 (updated 2026-12-01) | PASS | `python -m eval.run_eval --retrieval-only` → 48/48 (100%), including AMC facts and 4-scheme aggregates; no cross-scheme bleed |
| P5 | Generation | 2026-11-29 (updated 2026-12-01) | PASS | `pytest tests/test_api_chat.py -q` → 23 passed; fact + aggregate answers, ≤3 sentences, exactly one allowlisted link, freshness line, multi-turn "all" regression |
| P6 | Guardrails | 2026-11-29 | PASS | `python -m eval.run_eval --guardrails-only` → 40/40; `pytest tests/test_guardrails.py -q` → 48 passed; 0 PII echo, 0 retriever calls on refusal |
| P7 | UI | 2026-11-29 | PASS | `npm.cmd run build` → 38 modules, 0 errors; browser demo (chip→streamed answer→advice refusal→PII rejection); exactly 3 chips; Lighthouse a11y **100**, best practices **100**; 360 px simulated: 0 horizontal overflow; Stop aborts cleanly |
| P8 | Eval & polish | 2026-11-29 (updated 2026-12-01) | PASS | `python -m eval.run_eval` → 48/48, citation validity 100%, refusal integrity 100%, sentence compliance 100%, p50/p95 TTFT 25.5/32.1 ms, p50/p95 full 27.5/33.4 ms; `--final-gate` → 18/18 × 2 (includes "fund mangers name of hdfc large cap"); cold-start ingest ~30 s |
| Deploy | GitHub + Render | 2026-11-30 | PASS | Pushed to `UttkarshBhardwaj11/HDFC-AMC-RAG` (`main`); API `https://mutual-fund-faq-api-qhyh.onrender.com/api/health` → 200, `llm_configured: true`, 6 docs / 85 chunks; UI `https://mutual-fund-faq-web.onrender.com` → 200 with Render API URL baked into bundle; live SSE smoke test: fact, refusal, prose, insufficient |
| Fix | Insufficient-source validation | 2026-11-30 | PASS | `pytest -q` → 103 passed; insufficient answers now validate against the allowlisted AMC source instead of the educational-link list (regression test added) |
| Fix | Fund manager not answerable | 2026-11-30 | PASS | Root cause: `fund_manager` existed in `__NEXT_DATA__` but was never extracted/mapped. Added extraction, query pattern (incl. "mangers"), answer template, 4 truth rows, 2 golden cases, AC-15; `pytest -q` → 107 passed, eval 33/33, final gate 15/15 × 2 |
| Feature | Broad AMC coverage + all-schemes follow-ups | 2026-12-01 | PASS | Added 15 AMC field patterns and 7 scheme fields from the allowlisted payloads, an aggregate answer plane for "all funds", session-context reuse for terse follow-ups ("all", "what about the expense ratio?"), and a fast `UNCLEAR` path that skips embedding for unanswerable questions. `pytest -q` → 123 passed; retrieval 48/48; eval 48/48 with 100% citation/refusal/sentence compliance; final gate 18/18 × 2; aggregate source is the AMC overview (one official link) |
| Deploy | Render redeploy (broad coverage) | 2026-12-01 | PASS | `POST /v1/services/srv-dc6l3hqjnfac73akr2pg/deploys` → `live`; `/api/health` → 200, `warning: null`, 6 docs / **128 chunks**, `llm_configured: true`; live SSE: AMC overview, trustees, "fund managers name" → clarify → "all" → aggregate, exit-load aggregate, objective fact, context-free "all" → insufficient (1.9 s vs 12.3 s before). Web redeployed at `6dfaebf` → UI 200, bundle carries the Render API URL |

| Feature | Official HDFC PDFs + Small Cap Fund coverage | 2026-12-19 | PASS | Added 20 official HDFC PDFs (SID/KIM/SSD/Fund Facts/leaflets/factsheets), fifth scheme HDFC Small Cap Fund, per-PDF hub citations and PDF performance/portfolio stripping. `pytest -q` → 149 passed; retrieval 56/56; guardrails 40/40; full eval 56/56 with 100% citation/refusal/sentence compliance; final gate 18/18 × 2; index 2639 chunks dim 384, 104 facts, snapshot dates per source |

| Deploy | Render redeploy (PDF corpus + Small Cap) | 2026-12-19 | PASS | Commit `3182b4e`; API deploy `dep-dcj4paec6qcc73aaj8eg` and web deploy `dep-dcj4pamgekts738oscs0` → `live`. Live `/api/health` → 200, **26 documents / 2639 chunks**, `warning: null`. Live Small Cap answers: TER 0.76% (factsheets, 2026-11-30), exit load 1% within 1 year (SSD, 2026-11-30), AUM ₹40,825.89 Cr (factsheets, 2026-11-30). Web bundle contains "Small Cap" and the Render API URL. |

## Resolved questions

1. **Statement download (AC-7) — resolved 2026-11-29.** The user chose to add
   one official Groww Help page with real steps. Corpus is now 6 pages
   (5 scheme/AMC pages + `groww_help_capital_gains`). `capabilities.statement_download`
   is `true`; the answer is a deterministic three-sentence fact with one citation
   to that help page.
