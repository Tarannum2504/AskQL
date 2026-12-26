# Evaluation Summary: spider_main_flashlite

> Spider 1.0 dev is a public benchmark, so models may have seen its schemas or questions during pretraining.

## Configuration
- **Benchmark:** `spider`
- **Model:** `gemini-3.5-flash-lite`
- **Date (UTC):** 2026-12-20T12:06:54.855283+00:00
- **Git commit:** `1f9b78f`
- **Prompt SHA-256:** `4667391b48a86919da80e5b706e27a7c5e5af495423c50a47da5ca8714b3773a`
- **Incomplete:** `False` (pending question-runs: 0)
- **Split:** `dev` (seed=42, n=150)
- **dev.json SHA-256:** `30d64a3fccde493226df79687aed9e4a1c0129525baf44f29c0573d914d758a4`
- **Sample SHA-256:** `18c3d71573099cfbc7b3b7065e83ac68ccedbeeb636f133edd93e4ccba52befd`
- **Order rule:** `order_matters = ("order by" in gold_sql.lower())`
- **Licence:** CC BY-SA 4.0
- **Citation:** Yu et al., 2018, "Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task", EMNLP
- **Comparison settings:** `float_decimals=4`, modes=`strict, lenient`
- **Runs / max_retries / seed:** 3 / 2 / 42

## Headline Accuracy (PRIMARY: excluding `infra_failed`, `gold_error`, and `gold_empty`)
- **Strict accuracy (mean over runs):** 86.2% (95% bootstrap CI: [80.2%, 91.4%])
- **Lenient accuracy (mean over runs):** 86.9% (95% bootstrap CI: [81.2%, 91.9%])
- **Including empty-gold (10 excluded: ['SP0223', 'SP0224', 'SP0225', 'SP0228', 'SP0233', 'SP0234', 'SP0238', 'SP0250', 'SP0252', 'SP0786']):** strict=85.6%, lenient=86.7% (n=450)
- **Valid-SQL rate:** 100.0%
- **First-attempt valid rate:** 98.3%
- **Mean sql_retries:** 0.02
- **Infra-failed records:** 0 (unreliable runs: none)
- **Gold errors (excluded):** none

## Per-Run Breakdown
| Run | Scored | Infra Failed | Strict Acc | Lenient Acc | Reliable |
| --- | --- | --- | --- | --- | --- |
| 1 | 140 | 0 | 87.1% | 87.9% | True |
| 2 | 140 | 0 | 85.7% | 86.4% | True |
| 3 | 140 | 0 | 85.7% | 86.4% | True |

## Per-Category Accuracy
| Category | N | Strict Acc | Lenient Acc |
| --- | --- | --- | --- |
| spider | 420 | 86.2% | 86.9% |

## Per-Database Accuracy
| Database | N | Strict Acc | Lenient Acc |
| --- | --- | --- | --- |
| battle_death | 3 | 100.0% | 100.0% |
| car_1 | 42 | 64.3% | 64.3% |
| concert_singer | 12 | 100.0% | 100.0% |
| course_teach | 15 | 60.0% | 60.0% |
| cre_Doc_Template_Mgt | 36 | 97.2% | 97.2% |
| dog_kennels | 15 | 40.0% | 40.0% |
| employee_hire_evaluation | 27 | 100.0% | 100.0% |
| flight_2 | 21 | 85.7% | 85.7% |
| network_1 | 27 | 66.7% | 77.8% |
| orchestra | 21 | 100.0% | 100.0% |
| pets_1 | 30 | 90.0% | 90.0% |
| poker_player | 24 | 100.0% | 100.0% |
| singer | 12 | 100.0% | 100.0% |
| student_transcripts_tracking | 33 | 90.9% | 90.9% |
| tvshow | 27 | 100.0% | 100.0% |
| voter_1 | 6 | 100.0% | 100.0% |
| world_1 | 42 | 92.9% | 92.9% |
| wta_1 | 27 | 77.8% | 77.8% |

## Latency, Tokens & Errors
- **Latency (s):** mean=2.300, median=1.976, p95=4.361
- **Mean tokens:** prompt=1143.348888888889, output=43.17333333333333, thought=None
- **Estimated cost per question (USD):** None
- **Error kind counts:** `{'none': 450}`
