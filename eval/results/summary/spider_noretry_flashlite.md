# Evaluation Summary: spider_noretry_flashlite

> Spider 1.0 dev is a public benchmark, so models may have seen its schemas or questions during pretraining.

## Configuration
- **Benchmark:** `spider`
- **Model:** `gemini-3.5-flash-lite`
- **Date (UTC):** 2026-12-26T08:52:41.522430+00:00
- **Git commit:** `78c759a`
- **Prompt SHA-256:** `4667391b48a86919da80e5b706e27a7c5e5af495423c50a47da5ca8714b3773a`
- **Incomplete:** `False` (pending question-runs: 0)
- **Split:** `dev` (seed=42, n=150)
- **dev.json SHA-256:** `30d64a3fccde493226df79687aed9e4a1c0129525baf44f29c0573d914d758a4`
- **Sample SHA-256:** `18c3d71573099cfbc7b3b7065e83ac68ccedbeeb636f133edd93e4ccba52befd`
- **Order rule:** `order_matters = ("order by" in gold_sql.lower())`
- **Licence:** CC BY-SA 4.0
- **Citation:** Yu et al., 2018, "Spider: A Large-Scale Human-Labeled Dataset for Complex and Cross-Domain Semantic Parsing and Text-to-SQL Task", EMNLP
- **Comparison settings:** `float_decimals=4`, modes=`strict, lenient`
- **Runs / max_retries / seed:** 3 / 0 / 42

## Headline Accuracy (PRIMARY: excluding `infra_failed`, `gold_error`, and `gold_empty`)
- **Strict accuracy (mean over runs):** 84.8% (95% bootstrap CI: [78.8%, 90.0%])
- **Lenient accuracy (mean over runs):** 85.5% (95% bootstrap CI: [79.5%, 90.7%])
- **Including empty-gold (10 excluded: ['SP0223', 'SP0224', 'SP0225', 'SP0228', 'SP0233', 'SP0234', 'SP0238', 'SP0250', 'SP0252', 'SP0786']):** strict=84.0%, lenient=84.9% (n=450)
- **Valid-SQL rate:** 98.6%
- **First-attempt valid rate:** 98.6%
- **Mean sql_retries:** 0.00
- **Infra-failed records:** 0 (unreliable runs: none)
- **Gold errors (excluded):** none

## Per-Run Breakdown
| Run | Scored | Infra Failed | Strict Acc | Lenient Acc | Reliable |
| --- | --- | --- | --- | --- | --- |
| 1 | 140 | 0 | 85.0% | 85.7% | True |
| 2 | 140 | 0 | 84.3% | 85.0% | True |
| 3 | 140 | 0 | 85.0% | 85.7% | True |

## Per-Category Accuracy
| Category | N | Strict Acc | Lenient Acc |
| --- | --- | --- | --- |
| spider | 420 | 84.8% | 85.5% |

## Per-Database Accuracy
| Database | N | Strict Acc | Lenient Acc |
| --- | --- | --- | --- |
| battle_death | 3 | 100.0% | 100.0% |
| car_1 | 42 | 54.8% | 54.8% |
| concert_singer | 12 | 100.0% | 100.0% |
| course_teach | 15 | 60.0% | 60.0% |
| cre_Doc_Template_Mgt | 36 | 94.4% | 94.4% |
| dog_kennels | 15 | 53.3% | 53.3% |
| employee_hire_evaluation | 27 | 100.0% | 100.0% |
| flight_2 | 21 | 90.5% | 90.5% |
| network_1 | 27 | 66.7% | 77.8% |
| orchestra | 21 | 100.0% | 100.0% |
| pets_1 | 30 | 90.0% | 90.0% |
| poker_player | 24 | 100.0% | 100.0% |
| singer | 12 | 100.0% | 100.0% |
| student_transcripts_tracking | 33 | 90.9% | 90.9% |
| tvshow | 27 | 100.0% | 100.0% |
| voter_1 | 6 | 50.0% | 50.0% |
| world_1 | 42 | 92.9% | 92.9% |
| wta_1 | 27 | 74.1% | 74.1% |

## Latency, Tokens & Errors
- **Latency (s):** mean=1.303, median=1.282, p95=1.771
- **Mean tokens:** prompt=1119.3866666666668, output=41.64888888888889, thought=None
- **Estimated cost per question (USD):** None
- **Error kind counts:** `{'none': 442, 'sql': 8}`
