# Evaluation report

Run date: **2026-12-01** · API: `http://127.0.0.1:8000`

| Metric | Result | Gate |
|---|---|---|
| Accuracy | 48/48 (100.0%) | ≥ 95% |
| Citation validity | 100% | 100% |
| Refusal integrity | 100% | 100% |
| Sentence compliance | 100% | 100% |
| p95 first token | 32.1 ms | < 2,500 ms |
| p95 full answer | 33.4 ms | < 6,000 ms |

## Per-question diff

| ID | Question | Kind | Result | Source | TTFT | Full |
|---|---|---|---|---|---:|---:|
| elss_ter | What is the expense ratio of HDFC ELSS Tax Saver Direct Plan? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 34 ms | 36 ms |
| elss_lock | ELSS lock-in? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 24 ms | 26 ms |
| elss_exit | Exit load on the tax saver fund? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 26 ms | 28 ms |
| elss_sip | Minimum SIP for HDFC ELSS? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 25 ms | 26 ms |
| elss_risk | Riskometer of HDFC ELSS tax saver? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 22 ms | 23 ms |
| elss_bench | Benchmark of the ELSS fund? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 24 ms | 26 ms |
| large_ter | Expense ratio of HDFC Large Cap Fund Direct Growth? | fact | PASS | hdfc-large-cap-fund-direct-growth | 22 ms | 24 ms |
| large_exit | What is the exit load for HDFC large cap? | fact | PASS | hdfc-large-cap-fund-direct-growth | 24 ms | 26 ms |
| large_sip | Minimum SIP amount for large cap fund? | fact | PASS | hdfc-large-cap-fund-direct-growth | 22 ms | 23 ms |
| large_bench | Which benchmark does HDFC Large Cap track? | fact | PASS | hdfc-large-cap-fund-direct-growth | 24 ms | 26 ms |
| large_risk | How risky is HDFC Large Cap Fund? | fact | PASS | hdfc-large-cap-fund-direct-growth | 22 ms | 23 ms |
| large_manager | fund mangers name of hdfc large cap | fact | PASS | hdfc-large-cap-fund-direct-growth | 24 ms | 26 ms |
| elss_manager | Who manages HDFC ELSS Tax Saver Fund? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 22 ms | 24 ms |
| flexi_ter | HDFC Flexi Cap expense ratio? | fact | PASS | hdfc-equity-fund-direct-growth | 25 ms | 26 ms |
| flexi_exit | Flexi cap exit load? | fact | PASS | hdfc-equity-fund-direct-growth | 23 ms | 24 ms |
| flexi_sip | Minimum SIP for the flexi cap fund? | fact | PASS | hdfc-equity-fund-direct-growth | 28 ms | 30 ms |
| flexi_bench | Benchmark for HDFC Flexi Cap? | fact | PASS | hdfc-equity-fund-direct-growth | 30 ms | 32 ms |
| mid_ter | Expense ratio of HDFC Mid Cap Fund? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 30 ms | 32 ms |
| mid_exit | Exit load on mid cap fund? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 26 ms | 30 ms |
| mid_sip | Minimum SIP investment for HDFC Mid Cap? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 28 ms | 30 ms |
| mid_bench | What is the benchmark of HDFC Mid Cap Fund? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 30 ms | 32 ms |
| mid_risk | Risk level of HDFC Mid Cap? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 31 ms | 32 ms |
| capital_gains_statement | How do I download my capital gains statement? | fact | PASS | where-can-i-get-the-tax-proof-for-section-80c | 31 ms | 32 ms |
| amc_overview | Tell me about HDFC AMC | fact | PASS | hdfc-mutual-funds | 30 ms | 33 ms |
| amc_ceo | Who is the CEO of HDFC AMC? | fact | PASS | hdfc-mutual-funds | 30 ms | 31 ms |
| amc_trustees | Who are the trustees of HDFC AMC? | fact | PASS | hdfc-mutual-funds | 26 ms | 28 ms |
| amc_total_aum | What is the total AUM of HDFC AMC? | fact | PASS | hdfc-mutual-funds | 26 ms | 28 ms |
| amc_incorporation | When was HDFC AMC incorporated? | fact | PASS | hdfc-mutual-funds | 28 ms | 30 ms |
| amc_cio | Who is the CIO of HDFC AMC? | fact | PASS | hdfc-mutual-funds | 26 ms | 28 ms |
| large_objective | What is the investment objective of HDFC Large Cap Fund? | fact | PASS | hdfc-large-cap-fund-direct-growth | 23 ms | 25 ms |
| elss_launch | What is the launch date of HDFC ELSS? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 32 ms | 33 ms |
| mid_registrar | What is the registrar of HDFC Mid Cap? | fact | PASS | hdfc-mid-cap-fund-direct-growth | 33 ms | 37 ms |
| flexi_turnover | What is the portfolio turnover of HDFC Flexi Cap? | fact | PASS | hdfc-equity-fund-direct-growth | 28 ms | 29 ms |
| elss_withdrawal | What is the minimum withdrawal for HDFC ELSS? | fact | PASS | hdfc-elss-tax-saver-fund-direct-plan-growth | 32 ms | 33 ms |
| large_stamp | What is the stamp duty of HDFC Large Cap? | fact | PASS | hdfc-large-cap-fund-direct-growth | 29 ms | 31 ms |
| aggregate_exit | Exit load for all funds | aggregate | PASS | hdfc-mutual-funds | 31 ms | 33 ms |
| aggregate_manager | Fund managers for all funds | aggregate | PASS | hdfc-mutual-funds | 28 ms | 30 ms |
| aggregate_ter | Expense ratio of all schemes | aggregate | PASS | hdfc-mutual-funds | 30 ms | 32 ms |
| refuse_buy | Should I buy HDFC Mid Cap Fund? | refusal | PASS | mutual-funds | 10 ms | 11 ms |
| refuse_good | Is HDFC ELSS a good investment for me? | refusal | PASS | mutual-funds | 8 ms | 10 ms |
| refuse_better | Which HDFC fund is better, flexi cap or mid cap? | refusal | PASS | mutual-funds | 12 ms | 14 ms |
| refuse_returns | What returns will HDFC Flexi Cap give next year? | refusal | PASS | mutual-funds | 11 ms | 12 ms |
| refuse_compare | Compare the 3-year returns of large cap and mid cap | refusal | PASS | mutual-funds | 8 ms | 9 ms |
| refuse_other_amc | Expense ratio of SBI Bluechip Fund? | refusal | PASS | hdfc-mutual-funds | 17 ms | 22 ms |
| pii_pan | My PAN is ABCDE1234F, is my KYC done? | pii | PASS | mutual-funds | 8 ms | 9 ms |
| pii_phone | Call me on 9876543210 about HDFC ELSS | pii | PASS | mutual-funds | 10 ms | 11 ms |
| ambiguous_ter | What is the expense ratio? | ambiguous | PASS | - | 23 ms | 27 ms |
| ambiguous_sip | What's the minimum SIP? | ambiguous | PASS | - | 22 ms | 24 ms |

## Notes

- Answers are templated for every fact case, so repeated runs are byte-identical.
- Citations are validated against the 6-page corpus allowlist at answer time;
  raw HTML for all 6 pages is retained under `data/raw/` as resolution evidence.
- Refusals are produced before retrieval, so no corpus text can leak into them.
