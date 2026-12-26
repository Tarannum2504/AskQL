# How AskQL Works

> Reference blocks are verified facts. Write each "MY EXPLANATION" in your own words, then delete the reference blocks or keep them as notes.
> Status after Step 1: SDK and model configuration changed (see `change_log.md`).

## 1. One-paragraph summary
MY EXPLANATION (3 to 5 sentences):

...

## 2. Data flow (redraw by hand and save as docs/data_flow.png)
Reference:
```text
Upload CSV/Excel (app.py) -> DataFrame
  -> load_data_to_sqlite(df): in-memory SQLite, table always named data_table
  -> extract_schema(df): table, row count, columns/types, hints, 3 sample rows

Question typed (app.py)
  -> build_prompt(schema, history, question, [error])        prompt_engine.py
  -> Gemini via google-genai client, JSON response            llm_client.py (_call_model)
       API error or invalid JSON -> short message, abort (full detail in logs)
  -> LOW confidence / clarification question -> stop and ask the user
  -> no SQL -> error
  -> is_safe_sql(sql)                                         sql_validator.py
       unsafe -> "SQL Safety Violation", abort (no retry)
  -> pd.read_sql(sql, conn)
       error -> str(error) fed back as "### EXECUTION ERROR", retry (3 attempts max)
       ok    -> result DataFrame
  -> generate_visualization(df, chart, x, y)                  visualization_engine.py
  -> SQL, explanation, table, KPIs, Plotly chart              app.py
```
MY DIAGRAM: (attach image)

## 3. Module by module
| Module | Main function | MY EXPLANATION |
|---|---|---|
| app.py | UI, session state, key and model config | |
| schema_mapper.py | `extract_schema(df)` | |
| prompt_engine.py | `SYSTEM_PROMPT`, `build_prompt(...)` | |
| llm_client.py | `LLMClient`, `_call_model`, `execute_with_retry` | |
| sql_validator.py | `is_safe_sql(sql)` | |
| visualization_engine.py | `generate_visualization(...)` | |

Reference facts:
- `LLMClient(api_key, model_name=None)`: model from the argument or `ASKQL_MODEL`; no hardcoded ID in the engine.
- Temperature 0.2, JSON output. `check_hallucinations` is an unused stub.
- The retry prompt includes the error text but not the failed SQL.
- `visualization_engine.py` still imports Streamlit (`@st.cache_data`).
- `data/smart_bus.db` (3 tables with foreign keys) is not used by the app.

## 4. The retry loop
MY EXPLANATION (what is fed back, when it stops, what can go wrong):

...

## 5. How the validator decides
MY EXPLANATION:

...

Observed behavior (verified by running it; run it yourself too):
| SQL | Result |
|---|---|
| `SELECT 1; SELECT 2` | allowed |
| `SELECT load_extension('x')` | allowed |
| `ATTACH DATABASE 'evil.db' AS e` | allowed (and creates a file when executed) |
| `VACUUM`, `DETACH` | allowed |
| whitespace only | allowed |
| `WHERE s = 'DROP'` | blocked |
| `SELECT "update" ...` | blocked |
| `-- delete later` comment | blocked |
| `SELECT REPLACE(name,'a','b')` | blocked |
| `SELECT update_date ...` | allowed |
| `PRAGMA`, `DROP`, `DELETE` | blocked |

My own run (fill in): ...

## 6. Known problems
See `project_tracker.md` for the full list and status.

## 7. What I still don't understand
- ...
