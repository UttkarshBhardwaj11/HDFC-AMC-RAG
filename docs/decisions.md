# Decisions log

| Date | Decision | Why |
|---|---|---|
| 2026-11-29 | Python 3.12.10 installed via winget (`Python.Python.3.12`); project venv at `.venv/` | The pre-existing 3.13.5 install was missing `_socket`, `_ssl`, `_sqlite3` extension modules (broken `DLLs/`), so nothing network-related could run. 3.13 left untouched. |
| 2026-11-29 | `npm.cmd` instead of `pnpm` for the web app | `pnpm` is not installed and PowerShell execution policy blocks `npm.ps1`. `npm.cmd` works and needs no policy change. |
| 2026-11-29 | Groq model pinned to `qwen/qwen3.8-27b` | Confirmed present in `GET https://api.groq.com/openai/v1/models` for this account. The brief's ID was correct. |
| 2026-11-29 | Facts extracted from the page's `__NEXT_DATA__` JSON, prose from rendered DOM | The JSON carries exact `expense_ratio`, `exit_load`, `min_sip_investment`, `benchmark_name`, `lock_in{years}`, and `return_stats[0].risk`; DOM carries the explainer text. Avoids brittle CSS-class selectors and keeps values lossless. |
| 2026-11-29 | `lock_in` is `{years:3}` for ELSS and `{years:null}` for others → rendered as "3 years" / "No lock-in" | Matches the page semantics; non-ELSS schemes have no lock-in. |
| 2026-11-29 | Riskometer is labelled `risk` in the page data (`return_stats[0].risk`), always "Very High" for these 4 schemes | No literal "Riskometer" string exists on the pages. |
| 2026-11-29 | Flexi Cap URL slug is `hdfc-equity-fund-direct-growth`; alias `hdfc equity fund` added | Page is HDFC Flexi Cap Fund; slug is legacy. |
| 2026-11-29 | `capabilities.statement_download: false` (superseded same day) | The original 5 pages had no statement-download steps; the open question was put to the user. |
| 2026-11-29 | Added 6th corpus page `groww_help_capital_gains` (official Groww Help) and set `statement_download: true` | User decision: answer AC-7 with real steps rather than refuse. The page documents "Mutual Fund - Capital Gains" download under Reports. Corpus is now 5 original pages + 1 help page. |
| 2026-11-29 | Help-article answer uses a deterministic three-sentence fact built by merging the page's first two imperative steps; no LLM | Page lists four short steps; the 3-sentence answer cap requires a merge, and templates keep the wording lossless and citation-safe. |
| 2026-11-29 | P8 citation-validity check validates against `assert_allowed` **or** `is_educational`, and skips clarify responses | The SEBI investor-education link is allowlisted but not a Groww URL; clarification questions are not factual answers and correctly emit no source. Both are valid per FR-12/FR-14. |
| 2026-11-29 | Cold-start timing uses `--offline` snapshots (32.1 s) | Raw HTML for all 6 pages is committed; only derived artifacts need rebuilding, so this is the reproducible cold-path metric. |
