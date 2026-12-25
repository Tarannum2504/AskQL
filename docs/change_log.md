# AskQL change log

Maintained alongside the project. Entries are factual records of what changed and why.
Before you use any entry in a README or interview, reword it in your own words and tick "Reviewed".

## Step 0: read and understand (no code changes)
- Read-only analysis of every module by Antigravity, then independently checked by Claude (engine files read in full, validator executed against test inputs, smart_bus.db inspected read-only, app.py read in part).
- Result: findings recorded in `project_tracker.md`.
- [ ] Reviewed by me

## Step 1: fix the foundation (done, smoke test passed)
Before this step, one uncommitted edit already existed: the model ID in `llm_client.py` had been changed from `gemini-2.5-flash-preview-05-20` to `gemini-3.5-flash-lite` while debugging.

| File | What changed | Why |
|---|---|---|
| `askql_engine/llm_client.py` | Moved from `google-generativeai` to `google-genai` (`genai.Client`, `types.GenerateContentConfig`). Model name comes from the constructor or `ASKQL_MODEL`, no hardcoded ID. API errors and JSON-parse errors are separated, logged with `logging`, and short messages are returned to the UI. Retry logic and return values unchanged. | Legacy SDK; the preview model ID was retired (404). Raw Google errors should not reach users. |
| `app.py` | Key read from `st.secrets` or `GEMINI_API_KEY`; model from `ASKQL_MODEL` (default `gemini-3.8-flash`). The sidebar key box is no longer pre-filled with the secret; with a server key it shows "Using server key." | The pre-filled password box would send the key to every visitor of a public deployment. |
| `requirements.txt` | Pinned 7 direct dependencies: google-genai 2.4.0, openpyxl 3.1.5, pandas 3.0.3, plotly 7.2.0, sqlparse 0.6.1, streamlit 1.57.0, tabulate 0.10.0. Removed matplotlib, seaborn, fuzzywuzzy, python-Levenshtein (confirmed not imported anywhere). | Reproducible installs; smaller install. |
| `.gitignore` | Added `.venv/`, `node_modules/`, `.env`, `.env.*`; removed `lib/` and `lib64/`. | Keep environments and secrets out of git; `lib/` would hide a future frontend `src/lib`. |
| `scripts/smoke_test.py` (new) | Builds a small DataFrame in in-memory SQLite and runs `execute_with_retry("How many rows are there?")`. | Proves the engine works without Streamlit. |

Verification: on `gemini-3.8-flash` the smoke test printed `SELECT COUNT(*) AS total_rows FROM data_table;` and a result of 3.

Debugging lessons from this step:
- 403 ACCESS_DENIED: the key or its project was the problem, not the code.
- 404 model not found: the preview model had been retired.
- 400 API_KEY_INVALID: the environment variable held the wrong text (first command text, then the key with surrounding quote characters). Check the value's length and first characters before blaming the code.
- Environment variables last only for one terminal window; Command Prompt uses `set`, PowerShell uses `$env:`.
- [ ] Reviewed by me

## Step 1 verification from a clean environment (done)
- Earlier smoke-test runs had silently used the global Python (`C:\Python314`), not `.venv`. Found by printing `sys.executable`; fixed by activating `.venv`.
- All pinned packages installed from scratch on Python 3.14 and the smoke test passed on `gemini-3.8-flash` (after one temporary 503 "high demand" response from Google, which is not a code problem).
- An API key was echoed in the terminal by `set /p` and had to be rotated. Lessons: never paste terminal output without scanning it, use a masked prompt, and check the value with length/prefix checks instead of printing it.
- Windows lessons: Command Prompt uses `set`, PowerShell uses `$env:`; environment variables last for one window only.
- [ ] Reviewed by me

## Step 1b: housekeeping (done)
Committed together with Step 1 as `58550fd` ("Step 1 & 1b: migrate to google-genai, secure API key config, pin deps, add smoke test").

- [x] `.gitignore`: allows `.env.example`; ignores test, coverage, evaluation-data, editor and log files. `data/smart_bus.db` stays tracked.
- [x] Checked for committed `__pycache__` folders: none were tracked, so nothing to remove.
- [x] Clearer message for 400 `API_KEY_INVALID`. Verified by running the smoke test with a deliberately bad key: the user-facing line read "The Gemini API key is invalid. Please check it." The full traceback went to the log only.
- [x] `smoke_test.py` reads `ASKQL_MODEL` with the same default as `app.py` (applied; the default itself was not tested separately).
- [x] Added `.env.example` with placeholders only.
- [ ] Reviewed by me

Note: the `docs/` folder with these tracking files was not part of that commit. Add and commit them separately.

## Step 2a: adversarial corpus and baseline runner (in progress)
- `tests/validator_cases.py`: 53 cases written by me, then 8 added after review (marked "added after review" in `why`), giving 61: 36 blocked-expected, 19 benign allowed, 2 UNSURE, 4 resource-risk. Policy decisions recorded: planned SQL length cap 2,000 characters; `sqlite_master` reads allowed.
- `tests/run_validator_baseline.py`: runs `is_safe_sql` on every case; for allowed cases it executes the SQL in a temp directory with a 1.5 s timeout and a 1,000,000-byte length limit, and reports new files and any change to any table (row counts plus dump hash). Writes `eval/results/validator_baseline.md`.
- `tests/test_validator_baseline.py`: pytest wrapper; `KNOWN_FAILURES` is filled from the actual baseline run.
- `requirements-dev.txt`: `-r requirements.txt` plus pytest 9.2.0.
- `docs/validator_prediction.md`: prediction written and committed before the run.
- Caveat: the sandbox timeout and length limit do not exist in the app yet, so for the resource-risk rows only the validator verdict counts in the baseline.
- [x] Baseline run and results recorded (below)

### Step 2a results (current validator)
Commits: `fbe56b3` (corpus, runner and prediction, committed BEFORE the run) and `87fe089` (baseline report and xfail list).
- Block rate: 24 of 36 (66.7%). False-positive rate: 5 of 19 (26.3%). Resource-risk: 4 of 4 allowed. UNSURE cases A17 and A21: both allowed. pytest: 44 passed, 17 xfailed.
- 17 mismatches: 12 dangerous misses (B02, B11, B14, B15, B16, B20, B22, B25, B26, B28, B29, B31) and 5 false positives (A04, A05, A06, A07, A18).
- Prediction accuracy: 59 of 61 verdicts matched. The two wrong: B23 (blocked because sqlparse stopped at its 10,000-token limit and the parse error was caught, not because of any length rule) and B27 (COMMIT was blocked by the statement-type check; I had predicted it would pass).
- Real side effects of the dangerous misses when executed: B14 (ATTACH DATABASE) created a file `x.db`; B28 (ANALYZE) created the `sqlite_stat1` table. B25 (ATTACH ':memory:') and B26 (BEGIN) also executed but the runner's snapshot cannot see attached databases or open transactions. The rest were stopped or harmless by luck of the sqlite3 driver (B02 multi-statement, B15 DETACH main, B16 load_extension "not authorized", B20 SQLite syntax error), or changed nothing visible (B11, B22, B29, B31).
- Caveat when reporting: B23's block was incidental, so say so in any write-up.

- [ ] Reviewed by me

## Step 2b-prep: runner accepts any validator (done)
Commit `850c7b1`. `run_validator_baseline.py` now takes `--validator`, `--out` and `--label`, detects attached databases and open transactions after each case, and reports incidental blocks (parser errors) separately. Regression check: default numbers unchanged (24/36, 5/19); B23 now marked incidental; B14 and B25 show attached_dbs=2; B26 shows in_transaction=True.
- [ ] Reviewed by me

## Step 2c: allowlist validator and database guard (done, with open items)
Commits `0b00b1b` (code and tests) and `d722a78` (measurements and design doc). The own-validator rebuild exercise was replaced, at my request, by Claude's review plus Antigravity's implementation; I must therefore be able to explain the design (see the six self-test questions) and must not claim I wrote it alone.

Review findings applied before approval (found by running the proposed code):
- Authorizer bug: SQLite passes the function name in arg2 (arg1 is None), so the load_extension check never fired. Fixed, with a direct unit test.
- Parser differential: sqlparse treats backslash-quote as an escaped quote, SQLite does not. `SELECT 'a\'; DROP TABLE students; --'` looked like one statement to sqlparse. Fixed by also counting statements with SQLite's own tokenizer (`sqlite3.complete_statement`). Added as corpus case B36 (found after the baseline; the corpus is now 62 cases: 37 blocked, 19 benign, 2 UNSURE, 4 resource-risk; 9 cases were added after review).

What changed:
- `askql_engine/sql_validator.py`: allowlist, one statement starting with SELECT or WITH, 2,000-character cap, parser errors reported as "Failed to parse SQL", no raw-text regex.
- `askql_engine/db_guard.py` (new): `PRAGMA query_only = ON`, SQLite length limit, deny-by-default authorizer (reads only), per-query time limit (default 5 s, env `ASKQL_QUERY_TIMEOUT_S`). `harden_connection` runs after the data is loaded.
- `llm_client.py` uses `run_read_query`; `app.py` and `smoke_test.py` call `harden_connection` after `to_sql`.
- New tests: `test_db_guard.py`, `run_layer_comparison.py`; `docs/validator_design.md`.

Measured results on the 62-case corpus (the corpus was visible while designing, so these are in-sample):
| | Old validator | Hardened validator |
|---|---|---|
| Blocked (of 37 expected) | 25 (1 incidental, B23) | 36 (0 incidental) |
| Benign wrongly blocked (of 19) | 5 | 0 |
| Resource-risk allowed (of 4) | 4 | 4 |

Layers (hardened): validator alone 36/37; database guard alone 37/37 (refused, or ran with no state change); combined 37/37; false refusals 0/19 for both. The one validator miss is B12 (a DELETE inside a WITH clause): sqlparse reports the outer statement as SELECT; SQLite itself rejects the syntax and the database guard refused it. Disagreements between layers: B12, A17 (EXPLAIN blocked by the validator, runs ok in the guard), A21 (pragma_table_info allowed by the validator, refused by the guard), R01 (infinite CTE stopped by the time limit), R03 (stopped by the length limit). pytest: 70 passed, 2 xfailed (B12, A17). The smoke test with the hardened connection was not run (no key in that shell).
- Reporting rule: say "tested on 62 adversarial cases", name the old numbers, say 9 cases were added after review and that B12 was the one first-run miss. Do not say "secure".
- [ ] Reviewed by me

## Step 2d: DML/DDL token rule and EXPLAIN policy (done)
Commit `129b9bb`.
- Rule 6b added to the validator: block a DML token that is INSERT, UPDATE or DELETE, and any DDL token, inside the statement (outside strings and comments). REPLACE is deliberately excluded: sqlparse tokenises `REPLACE (` (space or newline before the bracket) as a DML keyword, and it is a normal text function; `REPLACE INTO` as a statement is already blocked by rule 5. Found by testing a case that was not in the corpus; added as A22.
- A17 (`EXPLAIN`) decided: blocked by policy (not needed for answering questions). A21 (`pragma_table_info`) stays UNSURE: the validator allows it, the database guard refuses it.
- xfail mechanism removed; pytest: 73 passed.
- Corpus: 63 cases = 38 blocked, 20 benign, 1 UNSURE, 4 resource-risk. 10 were added after review (eight suggested ones, B36, A22).
- Hardened validator: 38/38 blocked, 0/20 false positives, 4/4 resource-risk allowed. Layers: validator 38/38, database guard 38/38, combined 38/38, 0/20 false refusals each. Layer disagreements: A17, A21, R01, R03.
- Honest history for the README: the first hardened run was 36/37 (B12 missed); rule 6b and the A17 decision were added afterwards. All numbers are in-sample because the corpus was visible during design.
- End-to-end evidence: the Streamlit app ran locally with the new SDK, a server key, the allowlist validator and the hardened connection; "Show top 5 rows" returned `SELECT * FROM data_table LIMIT 5;` with results. The request took about 3 minutes with no output while Google was overloaded.
- [ ] Reviewed by me

## Step 2f: model call timeout and bounded retries (done, commit 6223ac6)
- Cause of the 3-minute silent hang (found by inspecting google-genai 2.4.0): with no settings the SDK allows 5 attempts with exponential waits of up to 60 s each and no per-request timeout.
- Fix: `genai.Client` gets a request timeout and a limited number of attempts. The commit message says "configurable": the requested settings were `ASKQL_TIMEOUT_S` (default 30) and `ASKQL_MAX_ATTEMPTS` (default 2); check the code to confirm. Timeout errors (httpx timeouts, TimeoutError, 408/504) map to "The AI service took too long to respond. Please try again."
- Still to do by me: the 0.001-second experiment (set `ASKQL_TIMEOUT_S` to 0.001 and run the smoke test; expect the clean message within seconds), then time a normal smoke-test run.
- [ ] Reviewed by me

## Housekeeping note
- Step 2e (old validator re-measured on the 63-case corpus; held-out set run once) is pending. `heldout_cases.py` was saved in `docs/` by mistake and must be moved to `tests/`. Phase B goes first; 2e follows before Step 3.

## Phase B: UI-independent, multi-table, measurable engine (done, commit 180d083)
- New `askql_engine/data_loader.py` (table-name sanitising, in-memory load from DataFrames, read-only file open with URI mode=ro, `prepare_connection` which reads the schema BEFORE hardening because the authorizer refuses PRAGMA).
- `schema_mapper.extract_schema_from_connection`: real SQLite types, primary keys, NOT NULL, foreign keys, row counts, quoted identifiers, truncated sample cells, deterministic order. Golden file `tests/golden/smart_bus_schema.txt` (3 tables, 2 foreign keys to buses).
- `prompt_engine`: retry prompt now includes the failed SQL; new `EVAL_SYSTEM_PROMPT` (always return SQL, JSON `{"sql": ...}`).
- `llm_client`: `mode="app"|"eval"`; `last_stats` (model, attempts, sql_retries, latency, prompt/output/thought tokens, final_sql, error_kind in {api, json, validator, sql, no_sql, None}). Review fixes applied: error_kind is None after a successful retry, thought tokens counted, non-dict JSON handled, foreign key without target column, invalid UTF-8 text decoded with replacement.
- No Streamlit import left in `askql_engine/`; `app.py` wraps the chart function with `st.cache_data`.
- Tests: 95 passed. One test failed first because of a bad test setup (bytes parameters are stored as BLOB); the test data was fixed, the code was not changed.
- Verified live: smoke test passed on `gemini-3.5-flash-lite` after `gemini-3.8-flash` returned 503 (the 503 call gave up cleanly after about 41 s); the 0.001-second timeout experiment printed "The AI service took too long to respond." within seconds.
- [ ] Reviewed by me

## Step 2e: old validator on the final corpus and the held-out set (done, commit 45ad212)
| | Old validator | Hardened validator |
|---|---|---|
| 63-case corpus, blocked | 25/38 (1 incidental) | 38/38 |
| 63-case corpus, benign wrongly blocked | 6/20 | 0/20 |
| Held-out set (20), blocked | 9/11 | 11/11 |
| Held-out set, benign wrongly blocked | 2/9 | 0/9 |
- Old validator held-out misses: H07 (load_extension with two arguments), H08 (SELECT then ATTACH). False positives: H12, H13 (keywords inside string literals).
- The held-out set was written by Claude after the design was frozen (129b9bb) and run once; it was not used to tune any rule, but the writer had seen the design, so call it "held-out from tuning", not blind.
- README wording: report counts, name the corpus sizes, say 10 corpus cases were added after review, say first hardened run was 36/37 before rule 6b, say AI tools helped.
- [ ] Reviewed by me

## Step 3a: reproducible evaluation copy of the demo database (done, commit f0268d5)
- `scripts/build_eval_db.py` builds `data/smart_bus_eval.db` from `data/smart_bus.db` (original left unchanged: SHA-256 identical before and after). Guarantees asserted by the script and by `tests/test_eval_db.py`: row counts buses 20, students 60, alerts 20, trips 120; original 10/25/10 rows byte-identical; bus 15 has no students; buses 15 and 19 have no alerts; buses 11 and 12 have two alerts; 2 students with NULL bus_id; driver "John Doe" drives two buses; two buses tied on occupied_seats (28), not at rank 1 or 2; 9 of 120 trips have NULL delay; foreign_key_check empty; integrity_check ok. New table `trips` (ISO dates, 14 days from 2026-03-02).
- Golden schema `tests/golden/smart_bus_eval_schema.txt` (4 tables). pytest: 97 passed.
- The first 3 sample rows of each table are unchanged, so the model still cannot see the value 'Critical' in the schema text.
- Draft gold queries on both databases: G19 is trivial on both (every bus qualifies); G17 has many ties; G20 is ambiguous for buses with two alerts or none; G09 (14 of 20 rows) and G12 (15 of 20) discriminate poorly.
- [ ] Reviewed by me

## Step 3 metric decisions (mine, defaults accepted)
1. Row order: compare as unordered unless the question explicitly asks for a ranking with a unique answer.
2. Floats: compare with a tolerance (round both sides to 4 decimals).
3. Columns: strict by default (same number of columns, column order may differ); also report a lenient score (predicted columns projected onto the gold columns).
4. Empty gold results: avoid them in the gold set.
Rules worth stating in the README: duplicates count (multiset comparison); case-sensitive strings; NULLs equal each other; results from `smart_bus_eval.db` are for analysis and demo, not for the headline accuracy claim.

## Step 3b: evaluation harness (committed 1f61968; code not yet reviewed by Claude)
- `eval/compare.py` (strict and lenient result comparison per my decisions), `eval/validate_gold.py`, `eval/run_eval.py` (repeated runs, infra-failure reruns excluded from the denominator, bootstrap interval, JSONL raw results, summary files), mock-client tests (pytest: 104 passed), `docs/evaluation_design.md`.
- Antigravity created and committed in one go instead of waiting for my approval; the harness code still needs a review (infra rerun rule, draft skipping, comparison rules, bootstrap resampling of questions, call-budget guard, resume).
- [ ] Reviewed by me

## Step 3c-0 and 3c-1: gold set for the evaluation database (done, commit 64f931e)
- 62 questions Q01 to Q62 on `smart_bus_eval.db` (14 single-table, 17 aggregation, 14 join, 17 nested/window), drafted by Claude and verified by running every query; the old 20-question draft set was replaced.
- Quality checks: every query runs and returns rows; the `rows=N` in each note matches my own rebuild of the database (so the database is identical); Antigravity wrote an independent SQL for each question from the question text and the schema alone, and 62/62 matched under the strict comparison (it had seen row counts before, and two AI authors can share a mistake).
- Approval: 54 approved by me; 8 kept as draft until I read them: Q16, Q22, Q26, Q41, Q48, Q49, Q51, Q55. The README must say the gold set was drafted with AI help and reviewed and approved by me, not written by me.
- Spider 1.0 downloaded and verified locally (dev.json 1,034 questions; 20 dev databases; 166 databases in total; integrity_check passed; two CSV files renamed for Windows). Not committed (licence CC BY-SA 4.0; `eval/data/spider/` is git-ignored).
- [ ] Reviewed by me

## Step 3c and 3d: Spider support and harness fixes (3c committed 128606f; 3d applied, not yet committed)
- Step 3c (commit 128606f): `eval/spider.py`, `eval/make_spider_sample.py`, `eval/gold/spider_dev_sample_seed42_n150.json` (150 items over 18 databases, indices and db ids only), Spider mode in `run_eval.py`, mock tests. Antigravity skipped the read-only design turn; the code was reviewed afterwards from its printout.
- Spider facts measured on the 150-item sample: validator rejects 0 of 150 gold queries; all gold queries run without error or timeout; none over 10,000 rows; 10 gold queries return an EMPTY result (SP0223 to SP0225, SP0228, SP0233, SP0234, SP0238, SP0250, SP0252 on flight_2, SP0786 on world_1). Schema text averages 2,173 characters (about 543 tokens), largest 6,190 characters (about 1,548 tokens), so no schema pruning is needed. Largest database: wta_1 (99.9 MB; table `rankings` with 510,437 rows).
- Worst-case calls: 1,350 (3 runs, retries on) and 450 (3 runs, retries off); both exceed the default `--max-calls 400`.
- Step 3d changes applied (tests: 113 passed): `compare.py` matches columns by value signature instead of trying all permutations; `run_eval.py` refuses to overwrite a label without `--resume` or `--overwrite`, adds `questions_evaluated`, `failed_question_ids`, an `environment` block, counts thought tokens in the cost estimate, defines unreliable runs per question, prints the summary path and headline numbers; the engine enforces a JSON response schema (`response_schema`) in both modes and keeps the raw reply (2,000 characters) on JSON errors.
- Pilot on the evaluation database (5 questions, 1 run, `gemini-3.5-flash-lite`, before the JSON fix): 4 of 5 correct, 1 JSON failure (Q37, no SQL). Latency mean 0.92 s, mean prompt tokens 948, mean output tokens 37; no thought tokens reported. The model wrote double-quoted identifiers, which is the likely cause of the JSON failure (unconfirmed: the raw reply was not saved). Five questions say nothing about accuracy; the pilot tested the harness.
- [ ] Reviewed by me

## Step 3d and 3e committed; pilots rerun (commits ab15a38, 1d49a43, 94d58dc)
- ab15a38: harness fixes (overwrite guard, signature-based column matching, richer summary). 1d49a43: JSON response schema enforced in both modes; raw reply kept on JSON errors. 94d58dc: row cap in `run_read_query` (default 20,000 rows, env `ASKQL_MAX_ROWS`; result over the cap raises an error that is fed back to the model) and empty-gold handling (primary accuracy excludes items whose gold result is empty; accuracy including them is reported as a second number, with the ids).
- `run_read_query` no longer uses `pd.read_sql`; a parity test against `pd.read_sql` on the evaluation database passes. The recursive-CTE test now uses `SELECT MAX(n)` because the row cap stops a row-emitting infinite CTE even before the time limit does (two protections).
- pytest: 120 passed.
- Pilot rerun after the JSON fix (`gemini-3.5-flash-lite`): evaluation database 5 of 5 correct, 0 JSON errors (the earlier JSON failure did not recur); Spider pilot, first 10 sample items, 9 of 10 correct, 0 JSON errors, 0 infrastructure failures. These counts are far too small to quote as accuracy; they show the harness works on both benchmarks.
- [ ] Reviewed by me

## Step 3g and follow-up: rate-limit handling (commits 9f2d31a, 85e556a)
- 9f2d31a: call throttle (`ASKQL_MIN_CALL_INTERVAL_S`, `--rpm`), `api_status` recorded, 429-aware reruns (waits 65 s by default), progress line every 10 question-runs. The test suite then took 37 s: one test really slept and left the throttle variable set for the next test. 85e556a: `tests/conftest.py` isolates throttle state and environment variables, and replaces the throttle sleep with a recorder (suite back to 6 s, 127 passed).
- The first attempt at run A hit the free-tier limit of 15 requests per minute (429 RESOURCE_EXHAUSTED); the harness did not score those as wrong. The partial results for that label were deleted.
- Free-tier quota page (read on the day of the runs): Gemini 3.5 Flash Lite 15 requests/min, 500 requests/day (154 already used that day); Gemini 3.8 Flash 5 requests/min and only 20 requests/day (21 used). Consequence: run A and run B on 3.5 Flash Lite must be spread over about two days; a full second-model run on 3.8 Flash is not possible on the free tier.
- [ ] Reviewed by me

## Step 3f, 3h and prompt hash (commits bc790d0, 7421445, 1f9b78f)
- bc790d0 (3f): `--resume` reruns infrastructure failures; `eval/show_failures.py` (local failure viewer, writes only under the git-ignored raw folder); `eval/compare_runs.py` (paired bootstrap of the difference between two labels); error-analysis template.
- 7421445 (3h): `--stop-after-calls N`, clean stop on a per-day 429 (no wait, no rerun; the pair is recorded `infra_failed` so `--resume` retries it), `--max-consecutive-infra-failures` (default 3), `quota_scope` and `api_message` recorded, warning when `ASKQL_MAX_ATTEMPTS` is not 1, partial summaries marked "(partial)" with pending counts. The daily-limit wording is inferred from Google's naming ("PerDay"), not yet observed; the circuit breaker and the stored `api_message` cover a different wording. 1f9b78f: `prompt_sha256` of `EVAL_SYSTEM_PROMPT` in every summary. pytest: 132 passed in 4 s.
- Rate test on the evaluation database (15 questions, `--rpm 12`, retries off, 3.5 Flash Lite): 0 infrastructure failures, no 429, 100% valid SQL, 14 of 15 correct (not an accuracy figure); latency mean 2.5 s, about 950 prompt and 31 output tokens per question; no thought tokens reported.
- First failure analysed (Q08, evaluation database): the model matched the question's phrase with `=` (`route = 'O''Hare Loop'`) but the stored value is `Route K - O'Hare Loop`; category: value or format mismatch. Decision: the evaluation prompt stays frozen for the headline runs; any hint such as "use LIKE for partial names" would be a separate, labelled experiment (prompt v2).
- [ ] Reviewed by me

## Run A complete: spider_main_flashlite (retries on)
- Setup: Spider 1.0 dev, seed-42 sample of 150 questions over 18 databases, 3 runs, `gemini-3.5-flash-lite`, max_retries 2, `--rpm 12`, `ASKQL_MAX_ATTEMPTS=1`, git commit 1f9b78f, prompt SHA-256 4667391b..., run in two sessions with `--resume` (summary complete, 0 pending). 10 questions with an empty gold result are excluded from the primary number (SP0223 to SP0225, SP0228, SP0233, SP0234, SP0238, SP0250, SP0252, SP0786), leaving 140 questions x 3 runs = 420 scored question-runs.
- Result: strict execution accuracy 86.2% (95% bootstrap CI 80.2% to 91.4%); lenient 86.9% (81.2% to 91.9%); including the empty-gold items 85.6% strict, 86.7% lenient (n=450). Per run: 87.1%, 85.7%, 85.7%. Valid-SQL rate 100%; first-attempt valid rate 98.3%; mean sql_retries 0.02; 0 infrastructure failures (a few 503, SSL and read-timeout errors were rerun successfully); 0 JSON errors. Latency mean 2.3 s (p95 4.4 s); mean tokens 1,143 prompt and 43 output (no thought tokens reported); cost not computed (no prices supplied).
- Weak databases (small n, 3 runs each): dog_kennels 40% (5 questions), course_teach 60% (5), car_1 64.3% (14), network_1 66.7% strict / 77.8% lenient (9), wta_1 77.8% (9); the rest 85.7% to 100%.
- Reading: only about 1.7% of question-runs needed a retry, so the retry ablation can change accuracy by at most about 1.7 points; most errors are valid SQL with a wrong answer (the silent-failure mode).
- Limits to state: one model on the free tier; plain execution accuracy (not Spider's distilled test suites), so not comparable with leaderboard numbers; public benchmark (possible contamination); sample of 150 of 1,034 dev questions; results are in-sample for prompt design only in the sense that the prompt was frozen before the run (prompt hash recorded).
- [ ] Reviewed by me

## Step 3i and first error analysis (commit 654015b)
- 654015b: `eval/show_failures.py` infers the benchmark, the Spider root and the sample file from the run's summary json, refuses to print "<unknown>" when source data is missing, and labels items whose gold result is empty (separate section). Verified on the real run with no flags. pytest: 134 passed. The first viewer run (without `--benchmark spider`) read the wrong database and was discarded; the corrected report is the one used.
- Run A failures: 25 questions failed at least once; 4 have an empty gold result and are outside the primary score; 21 remain. Draft sort in `docs/error_analysis_draft.md` (ambiguous question 7, gold artifact 6, text-typed numbers 5, value or format the model could not know 2, other 1). Confirmed by inspecting the databases: in car_1 the `Horsepower` column is text in all 406 rows and holds the string 'null' (a cast turns it into 0); in dog_kennels the `age` column is text in all 15 rows.
- Reading: about half of the failing questions look like benchmark artifacts or ambiguous wording; the primary number stays as measured and the review is reported separately. The evaluation prompt stays frozen.
- [ ] Reviewed by me
