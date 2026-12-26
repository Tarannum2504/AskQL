# Evaluation Summary: rate_test

> Results on this database are for analysis and demo, not the headline accuracy claim.

## Configuration
- **Benchmark:** `gold`
- **Model:** `gemini-3.5-flash-lite`
- **Date (UTC):** 2026-12-20T11:05:44.564521+00:00
- **Git commit:** `85e556a`
- **Gold SHA-256:** `a94554849dcf7d28f90769cef2120902cf8ae23f0697f2521d9cf455986bb896`
- **DB SHA-256:** `7ad803093907d825fce612187745f4457a6bc94e2b2fb3f1076ad64989421d3c`
- **Questions:** 54 approved, 8 draft (drafts included: `False`)
- **Comparison settings:** `float_decimals=4`, modes=`strict, lenient`
- **Runs / max_retries / seed:** 1 / 0 / 42

## Headline Accuracy (PRIMARY: excluding `infra_failed`, `gold_error`, and `gold_empty`)
- **Strict accuracy (mean over runs):** 93.3% (95% bootstrap CI: [80.0%, 100.0%])
- **Lenient accuracy (mean over runs):** 93.3% (95% bootstrap CI: [80.0%, 100.0%])
- **Including empty-gold (0 excluded: none):** strict=93.3%, lenient=93.3% (n=15)
- **Valid-SQL rate:** 100.0%
- **First-attempt valid rate:** 100.0%
- **Mean sql_retries:** 0.00
- **Infra-failed records:** 0 (unreliable runs: none)
- **Gold errors (excluded):** none

## Per-Run Breakdown
| Run | Scored | Infra Failed | Strict Acc | Lenient Acc | Reliable |
| --- | --- | --- | --- | --- | --- |
| 1 | 15 | 0 | 93.3% | 93.3% | True |

## Per-Category Accuracy
| Category | N | Strict Acc | Lenient Acc |
| --- | --- | --- | --- |
| aggregation | 1 | 100.0% | 100.0% |
| single_table | 14 | 92.9% | 92.9% |

## Latency, Tokens & Errors
- **Latency (s):** mean=2.497, median=2.329, p95=4.485
- **Mean tokens:** prompt=951.6, output=30.933333333333334, thought=None
- **Estimated cost per question (USD):** None
- **Error kind counts:** `{'none': 15}`
