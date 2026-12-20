# Evaluation Summary: spider_pilot

> Spider 1.0 dev is a public benchmark, so models may have seen its schemas or questions during pretraining.

## Configuration
- **Benchmark:** `spider`
- **Model:** `gemini-3.5-flash-lite`
- **Date (UTC):** 2026-12-20T05:34:33.278367+00:00
- **Git commit:** `1d49a43`
- **Split:** `dev` (seed=42, n=150)
- **dev.json SHA-256:** `30d64a3fccde493226df79687aed9e4a1c0129525baf44f29c0573d914d758a4`
- **Sample SHA-256:** `18c3d71573099cfbc7b3b7065e83ac68ccedbeeb636f133edd93e4ccba52befd`
- **Order rule:** `order_matters = ("order by" in gold_sql.lower())`
- **Licence:** CC BY-SA 4.0
- **Citation:** Yu et al., 2018, "Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task", EMNLP
- **Comparison settings:** `float_decimals=4`, modes=`strict, lenient`
- **Runs / max_retries / seed:** 1 / 2 / 42

## Headline Accuracy (excluding `infra_failed` and `gold_error`)
- **Strict accuracy (mean over runs):** 90.0% (95% bootstrap CI: [70.0%, 100.0%])
- **Lenient accuracy (mean over runs):** 90.0% (95% bootstrap CI: [70.0%, 100.0%])
- **Valid-SQL rate:** 100.0%
- **First-attempt valid rate:** 100.0%
- **Mean sql_retries:** 0.00
- **Infra-failed records:** 0 (unreliable runs: none)
- **Gold errors (excluded):** none

## Per-Run Breakdown
| Run | Scored | Infra Failed | Strict Acc | Lenient Acc | Reliable |
| --- | --- | --- | --- | --- | --- |
| 1 | 10 | 0 | 90.0% | 90.0% | True |

## Per-Category Accuracy
| Category | N | Strict Acc | Lenient Acc |
| --- | --- | --- | --- |
| spider | 10 | 90.0% | 90.0% |

## Per-Database Accuracy
| Database | N | Strict Acc | Lenient Acc |
| --- | --- | --- | --- |
| concert_singer | 4 | 100.0% | 100.0% |
| pets_1 | 6 | 83.3% | 83.3% |

## Latency, Tokens & Errors
- **Latency (s):** mean=1.156, median=1.141, p95=1.275
- **Mean tokens:** prompt=809.8, output=50.7, thought=None
- **Estimated cost per question (USD):** None
- **Error kind counts:** `{'none': 10}`
