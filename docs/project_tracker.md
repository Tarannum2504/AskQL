# AskQL project tracker

Last updated: Step 1 verified from a clean environment; Step 2a (corpus, runner, prediction) prepared, baseline run pending. Update after every step.

## Plan and status
| Phase | Work | Status |
|---|---|---|
| A. Step 0 | Understand the code, write `how_it_works.md` and the diagram | Analysis done; the explanations and the hand-drawn diagram are mine to write |
| A. Step 1 | New SDK, stable model, pinned requirements | Done, smoke test passed |
| A. Step 1b | Housekeeping (gitignore, pycache, error message) | Done, committed with Step 1 (`58550fd`) |
| A. Step 2 | Validator hardening and adversarial test set | 2a: 61-case corpus, runner and written prediction ready; baseline run pending. 2b: my own validator rebuild, then hardened version: not started |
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
| Clean `.venv` install of all pinned packages on Python 3.14 works; smoke test passed on gemini-3.8-flash (after a temporary 503) | Ran it |
| New SDK, `gemini-3.8-flash` and the key setup work end to end (smoke test printed correct SQL and 3) | Ran it locally |
| An invalid key now gives a clear user message; tracebacks go to the log | Ran it with a bad key |

## Known problems (tick when fixed)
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
Explanations in `how_it_works.md`, the hand-drawn diagram, the adversarial test corpus, gold questions and gold SQL, metric definitions, the error analysis, the README conclusions, and the rebuild of the validator.
