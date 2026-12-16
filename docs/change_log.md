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
- [ ] Baseline run and results recorded
- [ ] Reviewed by me
