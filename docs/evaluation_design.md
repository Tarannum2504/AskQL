# AskQL Text-to-SQL Evaluation Design

This evaluation harness measures how accurately AskQL's `eval` mode converts natural-language questions into read-only SQLite queries and executes them against a deterministic database (`data/smart_bus_eval.db`).

---

## What Is Measured
- **Strict & Lenient Execution Accuracy:** Whether the DataFrame returned by the predicted SQL matches the DataFrame returned by the hand-written gold SQL.
- **95% Bootstrap Confidence Interval:** Computed by resampling questions with replacement `10,000` times (using each question's mean score across runs and `np.random.default_rng(seed)`).
- **Execution & Retry Behaviour:** `valid_sql_rate` (executed without error), `first_attempt_valid_rate` (succeeded with `sql_retries == 0`), mean `sql_retries`, and `error_kind` breakdown (`api`, `json`, `validator`, `sql`, `no_sql`).
- **Latency & Token Usage:** Mean/median/p95 wall-clock latency and mean `prompt_tokens`, `output_tokens`, and `thought_tokens` (plus estimated cost per question if `--pricing` is provided).

---

## Result Comparison Rules (`eval/compare.py`)
- **Value normalization:** `int` and `float` compare numerically (`1 == 1.0`), floats are rounded to `float_decimals=4`, `NaN` and `None` are treated as equal, strings compare case-sensitively, and other types compare via `str()`.
- **Row ordering:** Compared as a multiset (duplicates count) when `order_matters=false`, or as an ordered sequence when `order_matters=true`.
- **Column matching (column names ignored):**
  - **`strict`:** Predicted and gold results must have the exact same number of columns, and some permutation of predicted columns must match gold.
  - **`lenient`:** Predicted results may include extra columns as long as some subset/permutation of predicted columns matches gold.

---

## Infrastructure Failure Handling & Rate Limits
- Failures with `error_kind == "api"` (timeouts, `429`, `5xx`, auth/network errors) are retried up to `--infra-reruns` times.
- When `api_status == 429` (rate limit), the runner waits `--rate-limit-wait-s` seconds (default `65s`) before rerunning; other API errors use exponential backoff (`2s`, `5s`, `15s`). Neither wait counts toward `latency_s`.
- Use `--rpm N` to enforce a minimum spacing of `60 / N` seconds between model calls (`ASKQL_MIN_CALL_INTERVAL_S`) across all attempts.
- For free-tier / quota-limited runs (where RPM and RPD caps are tight), set `ASKQL_MAX_ATTEMPTS=1` so the SDK does not immediately burn quota retrying a `429`; let the harness wait `--rate-limit-wait-s` and rerun instead.
- If all reruns fail, the record is marked `infra_failed` and **excluded** from the accuracy denominator (reported separately).
- If more than **5%** of a run's questions fail due to `infra_failed`, that run is marked `unreliable` in the summary.
- `json`, `validator`, `sql`, and `no_sql` errors are **never** treated as infra failures; they count as wrong.

---

## How to Run

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 1. Validate gold SQL queries (no API key needed)
python eval\validate_gold.py

# 2. Run evaluation (example with approved questions; add --include-drafts to include drafts)
$env:GEMINI_API_KEY = Read-Host "Gemini key"
python eval\run_eval.py --model gemini-3.8-flash --label demo_run --runs 3 --max-retries 2

# 3. Run unit tests (mocked, no API key needed)
python -m pytest tests -q
```

---

## Known Limits
- **Small gold set:** 20 questions on one database are for analysis and demo, not a general benchmark claim.
- **Single-database bias:** Schema phrasing and edge cases reflect `smart_bus_eval.db` only.
- **Execution accuracy limitation:** A semantically wrong SQL query that happens to return the same rows on this dataset will still be scored as correct.

---

## Spider 1.0 Dev Benchmark (`--benchmark spider`)
- **Sample manifest (`eval/make_spider_sample.py`):** Generates a deterministic JSON manifest containing only `dev_index` and `db_id` (plus `dev.json` SHA-256 and per-DB counts). No Spider questions or gold SQL are stored in committed files (CC BY-SA 4.0).
- **Per-item database & timeout:** Each item opens its own `database/<db_id>/<db_id>.sqlite` read-only via `open_sqlite_readonly` and `prepare_connection`, with `--query-timeout-s` (recommended `30` for Spider) passed via `ASKQL_QUERY_TIMEOUT_S`.
- **Ordering convention:** `order_matters = ("order by" in gold_sql.lower())`.
- **Gold errors:** If a Spider gold query itself fails on SQLite, the record is marked `gold_error` and excluded from the accuracy denominator.
- **Empty gold results:** When a gold query returns 0 rows (`gold_empty: true`), it is excluded from the primary accuracy denominator (and bootstrap CI) because any empty prediction trivially matches; an `including_empty_gold` figure and `empty_gold_ids` list are also reported.
- **JSON response schema:** `LLMClient` enforces `response_schema` in `GenerateContentConfig` (`{"sql": string}` in `eval` mode, full 8-field schema in `app` mode) so the Gemini API escapes quotes cleanly.
- **Result-row cap (`run_read_query`):** Fetches in chunks up to `ASKQL_MAX_ROWS` (default `20,000`) to bound memory; exceeding the cap raises `sqlite3.OperationalError` so the retry loop can ask the model to add a `LIMIT`, filter, or aggregate.
- **Contamination caveat:** Spider 1.0 dev is a public benchmark, so models may have seen its schemas or questions during pretraining.

---

## Splitting Runs Across Days
When running under daily free-tier RPD limits, use `--stop-after-calls` and `--resume` to split a run across days:

```powershell
# Day 1: stop cleanly after N model calls (e.g. 18)
$env:ASKQL_MAX_ATTEMPTS = "1"
$env:GEMINI_API_KEY = Read-Host "Gemini key"
python eval\run_eval.py --benchmark spider --spider-root eval\data\spider --sample eval\gold\spider_dev_sample_seed42_n150.json --model gemini-3.8-flash --label spider_dev --rpm 10 --stop-after-calls 18 --query-timeout-s 30 --yes

# Day 2+: resume from where it stopped (skips completed, re-runs infra_failed)
python eval\run_eval.py --benchmark spider --spider-root eval\data\spider --sample eval\gold\spider_dev_sample_seed42_n150.json --model gemini-3.8-flash --label spider_dev --rpm 10 --stop-after-calls 18 --query-timeout-s 30 --resume --yes
```

- A `429` with `PerDay` / `per day` quota scope stops immediately without waiting or rerunning, saving the partial summary and leaving the failed pair as `infra_failed` so `--resume` picks it up after quota reset.
- `--max-consecutive-infra-failures` (default `3`) also stops cleanly if 3 questions in a row fail due to infrastructure errors.
