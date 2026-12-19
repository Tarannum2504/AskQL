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
