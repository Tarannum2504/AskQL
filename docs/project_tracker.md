# AskQL project tracker

Last updated: Step 3i committed (654015b). Run B pending the quota reset. Update after every step.

## Plan and status
| Phase | Work | Status |
|---|---|---|
| A. Step 0 | Understand the code, write `how_it_works.md` and the diagram | Analysis done; the explanations and the hand-drawn diagram are mine to write |
| A. Step 1 | New SDK, stable model, pinned requirements | Done, smoke test passed |
| A. Step 1b | Housekeeping (gitignore, pycache, error message) | Done, committed with Step 1 (`58550fd`) |
| A. Step 2 (all sub-steps done) | Validator hardening and adversarial test set | Done. Hardened validator 38/38 blocked, 0/20 false positives; with the database guard 38/38. Open: re-measure the old validator on the final corpus, held-out set, answer the six self-test questions |
| B | Core split: schema from a SQLite connection, multi-table, no Streamlit in `askql_engine/` | Not started |
| C | Step 3 evaluation and Step 4 tests | Not started |
| D | FastAPI layer (`/query`, `/upload`, `/schema`) | Not started |
| E | React + Vite frontend, deploy, README | Not started |

## Decisions made
- Backend stays Python (FastAPI); frontend React + Vite on Netlify; backend host to be chosen (check free-tier sleep behavior).
- API key lives only on the backend, never in frontend code or a UI field.
- Default model `gemini-3.8-flash`, fallback `gemini-3.5-flash-lite` (both confirmed in the key's live model list). They are also the natural two-model ablation pair; record the model ID in every result file.
- No `.db` upload on a public server; CSV upload plus bundled sample databases instead.
- Multiple CSV uploads, one table per file, planned for Phase B/E.
- "Do not add" list from the plan still applies.

## Open decisions
- Quota facts: 3.5 Flash Lite 15 requests/min and 500/day; 3.8 Flash 5/min and 20/day. Decided plan: run A (retries on) and run B (retries off) on 3.5 Flash Lite, spread over about two days with a per-invocation call limit and `--resume`. Second-model comparison: only on a small subset (about 30 questions, 1 run) or by enabling billing (my choice; check pricing first). Few-shot ablation optional and not built.
- Decided: comparison rules (unordered rows by default, 4-decimal float tolerance, strict columns plus a lenient score, no empty gold results) and the evaluation copy `data/smart_bus_eval.db`.
- Open: pricing per token for cost estimates (take it from Google's pricing page); the model and run budget for the evaluation.
- Decided: SQL length cap 2,000 characters (to implement); `sqlite_master` reads allowed.
- The baseline sandbox adds its own timeout and length limit; the app has neither yet (build in the hardened validator or list as a known limitation).
- Add the `docs/` tracking files to the repo and commit them (not yet in git).
- Redeploy the Streamlit app or take it down: the live deployment still ran the retired model at last check.
- Server key on the public deployment (any visitor spends the quota) or bring-your-own-key.
- Build query time limit and row cap now, or list them as known limitations.
- Make an enlarged copy of `smart_bus.db` (more rows, a dated table) for window and trend questions.
- Check Google pricing and rate limits for both models before the evaluation runs.

## Verified facts about the current code
| Fact | How verified |
|---|---|
| Retry loop: up to 3 model calls; only SQLite execution errors retry; API/JSON errors and validator blocks abort | Read `llm_client.py` |
| The retry prompt contains the error text but not the failed SQL | Read `prompt_engine.py` |
| Validator allows `ATTACH`, `DETACH`, `VACUUM`, `load_extension`, `SELECT 1; SELECT 2`, whitespace-only | Ran the validator |
| `ATTACH DATABASE` executed through `pd.read_sql` created `evil.db` on disk | Ran it |
| Validator wrongly blocks `'DROP'` in a string, `"update"` quoted, `-- delete` comment, and `REPLACE()` | Ran the validator |
| Token check is redundant with the regex check | Read `sql_validator.py` |
| `smart_bus.db`: buses (10 rows), students (25), alerts (10); FKs students.bus_id and alerts.bus_id to buses | Inspected read-only |
| `schema_mapper` and the app handle one DataFrame named `data_table` only; `smart_bus.db` is never used by the app | Read code |
| Line charts are sorted by Y descending and truncated to 10 when X has more than 20 values | Read `visualization_engine.py` |
| `visualization_engine.py` is the only engine file importing Streamlit | Read code |
| Stale result after uploading a new file with the same question | Read `app.py` (not yet reproduced by me) |
| History joined with a literal `\n`; history indexing wrong when a question repeats | Read `app.py` |
| Failed question still added to history; Reset Session clears only history | Read `app.py`; seen in the deployed app |
| The old preview model returns 404 | Seen in the deployed app |
| In the local app, "Show top 5 rows", "How many rows are there?" and "Count entries by City" worked end to end | Seen in the app |
| "Delete all rows" was refused by the model itself before any SQL existed; the validator and the database guard were not exercised by that test | Seen in the app |
| Current validator on the 61-case corpus: blocks 24/36 malicious, wrongly blocks 5/19 benign, allows 4/4 resource-risk; 17 mismatches | Ran the baseline (commit 87fe089) |
| Executing validator-allowed ATTACH DATABASE created a file; ANALYZE created a table | Runner effect column |
| Hardened validator 36/37 blocked, 0/19 false positives; old validator on the same 62 cases 25/37 and 5/19; validator plus database guard 37/37 | Ran the measurements (commit d722a78) |
| sqlparse and SQLite disagree about backslash-quote inside strings; the SQLite tokenizer count closes the gap | Ran the proposed code before approval |
| SQLite passes the function name in arg2 of the authorizer callback | Ran the proposed code before approval |
| Prediction written before the run matched 59/61 verdicts | Compared inline |
| B23 was blocked only because sqlparse hit its 10,000-token limit, not by a length rule | Baseline report |
| Clean `.venv` install of all pinned packages on Python 3.14 works; smoke test passed on gemini-3.8-flash (after a temporary 503) | Ran it |
| New SDK, `gemini-3.8-flash` and the key setup work end to end (smoke test printed correct SQL and 3) | Ran it locally |
| An invalid key now gives a clear user message; tracebacks go to the log | Ran it with a bad key |

## Known problems (tick when fixed)
- [ ] Check why `git status` shows ` M .gitignore` and no longer lists `eval/results/summary/`: run `git --no-pager diff .gitignore`, `git ls-files eval/results` and `git check-ignore -v eval/results/summary/spider_main_flashlite.md`; the run summaries must be committable (raw runs and failure reports stay ignored)
- [ ] Commit only `eval/results/summary/spider_main_flashlite.md` and `.json` (not the rate_test or pilot summaries)
- [ ] Check requests used today and the reset time on the quota page before run B (about 450 calls); run B label `spider_noretry_flashlite`, `--max-retries 0`
- [ ] Error analysis: view failures of run A (`eval\show_failures.py --label spider_main_flashlite --limit 40`), start with dog_kennels, course_teach, car_1, network_1; classify about 30 in my own words in `docs/error_analysis.md` (ids and categories only, no Spider text)
- [ ] Delete the stray untracked file in the project root named like "how_failures.py --label rate_test" (left by a mistyped command) before any commit
- [x] (complete) Run A in sessions (`--stop-after-calls` = requests left today minus about 50, same label, `--resume` next day, no commits between sessions), then run B (`--max-retries 0`)
- [ ] First error-analysis rows: copy `docs/error_analysis_template.md` to `docs/error_analysis.md`; row Q08 (value or format mismatch) is ready to add
- [x] (done in 7421445) Step 3h: `--stop-after-calls N` (clean stop after N model calls so a run can be split across days), and a 429 whose quota id mentions per-day limits must stop the run cleanly instead of rerunning each question three times
- [x] Rate test passed (0 infra failures, no 429)
- [ ] Step 3f: `--resume` should re-run pairs that ended infra_failed; add `eval/show_failures.py` (local failure viewer), `eval/compare_runs.py` (paired bootstrap for ablations), an error-analysis template, and ignore `eval/results/summary/pilot_*`
- [ ] Do not commit anything while a real run is in progress (the summary records the git commit at the end of the run)
- [ ] Real runs: spider_main_flashlite (retries on, 3 runs), spider_noretry_flashlite (retries off), spider_main_38flash (second model); then a few-shot decision; then my error analysis of 30 failures and the README
- [x] (done in 94d58dc) Row cap: the time limit does not bound memory; wta_1 has a 510,437-row table. Add a `max_rows` check (default 20,000, env `ASKQL_MAX_ROWS`) in `run_read_query`; a result over the cap is an SQL error
- [x] (done in 94d58dc) Empty gold results: 10 of 150 sampled Spider gold queries return nothing (a wrong query returning nothing would pass); report accuracy excluding them as the primary number and including them as a second number
- [x] Pilots rerun: JSON failure gone (5/5 and 0 JSON errors); Spider 10-question pilot 9/10, 0 JSON errors
- [ ] Ablations to plan: retry on/off (flag exists), two models (flag exists), few-shot 0 vs 3 (not built; examples must come from the Spider TRAIN split), schema pruning (not applicable: schemas are small)
- [ ] Commit the Step 3d changes in two commits (harness; engine JSON schema); do not commit `eval/results/summary/pilot_gold.*`
- [ ] Read the 8 draft gold questions (Q16, Q22, Q26, Q41, Q48, Q49, Q51, Q55) in `eval/gold/gold_review_sheet.md`, then approve them
- [ ] Harness code (`eval/run_eval.py`, `eval/compare.py`, `tests/test_run_eval.py`) not yet reviewed by Claude; upload for review
- [x] Pilot run with the real model (5 questions): harness works end to end; 1 JSON failure led to enforcing a response schema; rerun to confirm the fix (new label)
- [ ] Step 3c: Spider loader and a seeded 100 to 200 question sample (only indices committed, no question text or SQL)
- [x] (superseded by the 62-question set, commit 64f931e) The 20 gold questions were drafted by Antigravity; I must review, rewrite in my own words and add my own. Issues found: G17 sorts with ties (11 stops have 2 students), G19 returns all 10 buses (trivial), G10 rounds to 2 decimals (needs a tolerance rule), gold columns not specified in the questions, no nested/NOT EXISTS/window questions, data has no orphan rows so LEFT JOIN and JOIN are indistinguishable
- [ ] Scalar results (one value) are drawn as a one-bar chart; show a big number instead (React rebuild)
- [ ] A model refusal and a "needs clarification" reply share one message ("Clarification Needed"); show them differently (React rebuild)
- [ ] Manual prompt-injection test (CSV with instruction text in the first 3 rows) not yet done; record the result for the README
- [ ] Date question (dd-mm-yyyy text dates, "orders per month") not yet tested; record what the model and the retry do
- [x] Client-side timeout and bounded retries for model calls (commit 6223ac6); still to verify with the 0.001-second timeout experiment
- [x] Old validator re-measured on the final 63-case corpus: 25/38 blocked, 6/20 false positives (prediction matched)
- [x] Held-out set run once on the hardened validator: 11/11 blocked, 0/9 false positives (old validator 9/11 and 2/9)
- [ ] Chart message "No suitable visualization" is unhelpful for all-text results (fix in the React rebuild)
- [ ] Time limit does not bound memory: a large cross join can build a huge DataFrame before the timeout; add a row cap (fetchmany) in the API layer
- [x] B12 (DELETE inside WITH): resolved by rule 6b (commit 129b9bb); first hardened run was 36/37
- [x] A17 decided: EXPLAIN blocked by policy. A21 (pragma_table_info) stays UNSURE: validator allows, database guard refuses
- [x] Hardened connection verified end to end (Streamlit app, real model call, "Show top 5 rows"); one request took about 3 minutes
- [ ] The authorizer refuses PRAGMA, so the Phase B schema reader must run before harden_connection or on a separate connection
- [ ] Results are in-sample (corpus visible during design): add a small held-out set before quoting numbers
- [ ] Runner blind spots: attached databases and open transactions are not detected after a case runs; add PRAGMA database_list and conn.in_transaction checks
- [ ] Report incidental blocks (parser errors, exceptions) separately from rule-based blocks
- [ ] Transient API errors (429/503) abort a call; needs backoff retries and a rerun-not-scored rule before the evaluation (Phase C)
- [ ] Validator holes and false positives (Step 2)
- [ ] No read-only connection or authorizer (Step 2)
- [ ] Retry prompt omits the failed SQL
- [ ] Schema is single-table only (Phase B)
- [ ] Column names with spaces shown unquoted; pandas dtypes shown instead of SQLite types
- [ ] Dates are text (for example dd-mm-yyyy) and the model is not told
- [ ] Example buttons ignore column types
- [ ] Prompt: duplicate rule numbering, leftover Titanic example, LOW confidence returns no SQL (needs an evaluation mode)
- [ ] Chart bugs (sort and truncate on line charts)
- [ ] Streamlit session bugs: stale result, history, Reset Session (disappear with the React move)
- [ ] README overstates security ("Production-Grade", "ensures read-only access")
- [ ] No automated tests, no accuracy measurement

## Resume rules
- Fill in numbers only after the evaluation exists.
- Do not claim "secure" or "production-ready"; do not use accuracy from the own sample database; do not imply it was written without AI assistance.

## Work that is mine to write (not delegated)
Explanations in `how_it_works.md`, the hand-drawn diagram, answers to the six validator self-test questions in my own words, gold questions and gold SQL, metric definitions, the error analysis, and the README conclusions. (The validator rebuild exercise was replaced by review and implementation help; the README must say AI tools helped with the code.)
