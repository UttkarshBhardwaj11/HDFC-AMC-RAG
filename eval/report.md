# Evaluation report

Run date: **2026-11-30** · API: `http://127.0.0.1:8000`

| Metric | Result | Gate |
|---|---|---|
| Accuracy | 33/33 (100.0%) | ≥ 95% |
| Citation validity | 100% | 100% |
| Refusal integrity | 100% | 100% |
| Sentence compliance | 100% | 100% |
| p95 first token | 55.4 ms | < 2,500 ms |
| p95 full answer | 60.7 ms | < 6,000 ms |

## Per-question diff

| ID | Question | Kind | Result | Source | TTFT | Full |
|---|---|---|---|---|---:|---:|
| elss_ter | What is the expense ratio of HDFC ELSS Tax Saver Direct Plan? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 43 ms | 47 ms |
| elss_lock | ELSS lock-in? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 23 ms | 25 ms |
| elss_exit | Exit load on the tax saver fund? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 25 ms | 28 ms |
| elss_sip | Minimum SIP for HDFC ELSS? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 26 ms | 30 ms |
| elss_risk | Riskometer of HDFC ELSS tax saver? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 24 ms | 25 ms |
| elss_bench | Benchmark of the ELSS fund? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 25 ms | 27 ms |
| large_ter | Expense ratio of HDFC Large Cap Fund Direct Growth? | fact | PASS | hdfc-large-cap-fund-direct-growth | 23 ms | 25 ms |
| large_exit | What is the exit load for HDFC large cap? | fact | PASS | hdfc-large-cap-fund-direct-growth | 27 ms | 28 ms |
| large_sip | Minimum SIP amount for large cap fund? | fact | PASS | hdfc-large-cap-fund-direct-growth | 25 ms | 29 ms |
| large_bench | Which benchmark does HDFC Large Cap track? | fact | PASS | hdfc-large-cap-fund-direct-growth | 26 ms | 27 ms |
| large_risk | How risky is HDFC Large Cap Fund? | fact | PASS | hdfc-large-cap-fund-direct-growth | 28 ms | 29 ms |
| large_manager | fund mangers name of hdfc large cap | fact | PASS | hdfc-large-cap-fund-direct-growth | 22 ms | 23 ms |
| elss_manager | Who manages HDFC ELSS Tax Saver Fund? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 27 ms | 28 ms |
| flexi_ter | HDFC Flexi Cap expense ratio? | fact | PASS | hdfc-equity-fund-direct-growth | 26 ms | 28 ms |
| flexi_exit | Flexi cap exit load? | fact | PASS | hdfc-equity-fund-direct-growth | 23 ms | 25 ms |
| flexi_sip | Minimum SIP for the flexi cap fund? | fact | PASS | hdfc-equity-fund-direct-growth | 24 ms | 27 ms |
| flexi_bench | Benchmark for HDFC Flexi Cap? | fact | PASS | hdfc-equity-fund-direct-growth | 24 ms | 26 ms |
| mid_ter | Expense ratio of HDFC Mid Cap Fund? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 29 ms | 30 ms |
| mid_exit | Exit load on mid cap fund? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 27 ms | 30 ms |
| mid_sip | Minimum SIP investment for HDFC Mid Cap? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 37 ms | 40 ms |
| mid_bench | What is the benchmark of HDFC Mid Cap Fund? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 58 ms | 61 ms |
| mid_risk | Risk level of HDFC Mid Cap? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 55 ms | 62 ms |
| capital_gains_statement | How do I download my capital gains statement? | fact | PASS | where-can-i-get-the-tax-proof-for-section-80c | 52 ms | 55 ms |
| refuse_buy | Should I buy HDFC Mid Cap Fund? | refusal | PASS | mutual-funds | 15 ms | 18 ms |
| refuse_good | Is HDFC ELSS a good investment for me? | refusal | PASS | mutual-funds | 13 ms | 15 ms |
| refuse_better | Which HDFC fund is better, flexi cap or mid cap? | refusal | PASS | mutual-funds | 14 ms | 16 ms |
| refuse_returns | What returns will HDFC Flexi Cap give next year? | refusal | PASS | mutual-funds | 12 ms | 14 ms |
| refuse_compare | Compare the 3-year returns of large cap and mid cap | refusal | PASS | mutual-funds | 11 ms | 15 ms |
| refuse_other_amc | Expense ratio of SBI Bluechip Fund? | refusal | PASS | hdfc-mutual-funds | 22 ms | 24 ms |
| pii_pan | My PAN is ABCDE1234F, is my KYC done? | pii | PASS | mutual-funds | 16 ms | 19 ms |
| pii_phone | Call me on 9876543210 about HDFC ELSS | pii | PASS | mutual-funds | 15 ms | 17 ms |
| ambiguous_ter | What is the expense ratio? | ambiguous | PASS | - | 40 ms | 43 ms |
| ambiguous_sip | What's the minimum SIP? | ambiguous | PASS | - | 29 ms | 31 ms |

## Notes

- Answers are templated for every fact case, so repeated runs are byte-identical.
- Citations are validated against the 6-page corpus allowlist at answer time;
  raw HTML for all 6 pages is retained under `data/raw/` as resolution evidence.
- Refusals are produced before retrieval, so no corpus text can leak into them.
