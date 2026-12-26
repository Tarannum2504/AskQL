# SQL Safety Design (Defense in Depth)

AskQL uses **defense in depth** across three independent layers, measured on a 62-case adversarial corpus. No single layer is relied upon alone.

---

## The Three Layers

### Layer 1: Allowlist SQL Validator (`askql_engine/sql_validator.py`)
Before any SQL reaches SQLite, `is_safe_sql(sql)` checks the query against an **allowlist** (only single-statement `SELECT` or `WITH ... SELECT` queries are permitted):

1. **Input sanity:** Rejects non-strings, empty/whitespace-only strings, and any query containing a NUL byte (`\x00`).
2. **Length cap (`MAX_SQL_LENGTH = 2000`):** Rejects queries longer than 2,000 characters as a policy limit before parsing.
3. **Parser error handling:** Wraps `sqlparse` in `try/except` and returns `"Failed to parse SQL: ..."` if parsing fails.
4. **Single-statement check (two tokenizers):** Strips comments with `sqlparse.format(..., strip_comments=True)` and splits with `sqlparse.split(...)`, AND counts statements with `_sqlite_statement_count(sql)` using `sqlite3.complete_statement(...)`. Both must equal `1` so parser differentials (such as `\'` inside strings) cannot smuggle a second statement.
5. **Leading-token allowlist:** Walks the flattened tokens to find the first non-whitespace, non-comment token. It must be `SELECT` or `WITH` (case-insensitive). Everything else (`INSERT`, `UPDATE`, `DELETE`, `DROP`, `PRAGMA`, `ATTACH`, `VACUUM`, `BEGIN`, `EXPLAIN`, etc.) is blocked.
6. **CTE check:** If the query starts with `WITH`, `statement.get_type()` must be `"SELECT"`, blocking `WITH ... DELETE/INSERT/UPDATE`.
6b. **DML/DDL token check inside statement:** Walks flattened tokens (skipping strings and comments) and blocks `INSERT`, `UPDATE`, `DELETE` (`Keyword.DML`) or any `Keyword.DDL` token—catching nested writes like `WITH d AS (DELETE ...) SELECT ...`. (`REPLACE` is excluded here because `sqlparse` tokenises `REPLACE (` with whitespace before the parenthesis as `Keyword.DML` even though it is a benign text function; `REPLACE INTO` statements are already blocked by rule 5.)
7. **Forbidden function token check:** Walks flattened tokens (skipping strings and comments) and blocks `load_extension`.
8. **Allow:** Only queries passing all 7 rules are allowed.

### Layer 2: Hardened SQLite Connection (`harden_connection` in `askql_engine/db_guard.py`)
Right after loading the uploaded DataFrame into SQLite, `harden_connection(conn)` locks down the connection itself:
1. `PRAGMA query_only = ON;` — tells SQLite to reject any write operations.
2. `conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 1_000_000)` — caps string/BLOB allocations at 1 MB to block `randomblob(...)` memory abuse.
3. `conn.set_authorizer(_read_only_authorizer)` — inspects every SQLite compile-time action and returns `SQLITE_OK` **only** for `SQLITE_SELECT`, `SQLITE_READ`, `SQLITE_RECURSIVE`, and `SQLITE_FUNCTION` (except `load_extension`, which returns `SQLITE_DENY`). Everything else (`ATTACH`, `DETACH`, `PRAGMA`, `INSERT`, `UPDATE`, `DELETE`, `CREATE`, `DROP`, transactions, `ANALYZE`, `REINDEX`) is denied by SQLite itself.

### Layer 3: Per-Query Time Limit (`run_read_query` in `askql_engine/db_guard.py`)
Every query runs through `run_read_query(conn, sql)`, which attaches a `sqlite3` progress handler (`conn.set_progress_handler`) with a default 5.0-second timeout (`ASKQL_QUERY_TIMEOUT_S`). If a runaway query (like an infinite recursive CTE) exceeds the limit, SQLite interrupts it and raises `sqlite3.OperationalError`, which the retry loop can feed back to the LLM. The progress handler is always cleared in a `finally` block.

---

## Design Decisions
- **2,000-character length cap:** Long enough for complex legitimate queries (~1,700 chars in `A20`) while preventing giant expressions or parser abuse.
- **`sqlite_master` reads allowed:** The schema is already shown to the user and included in the LLM prompt, so read-only `SELECT`s from `sqlite_master` are permitted.
- **`EXPLAIN` blocked:** `EXPLAIN` and `EXPLAIN QUERY PLAN` are blocked by policy (`A17`) because they are not needed to answer user data questions, keeping the allowlist strictly `SELECT`/`WITH`.
- **No row cap in the engine:** `run_read_query` returns full result sets so evaluations and aggregations remain accurate; any display/API row cap belongs in the UI/API layer.

---

## Known Limits (What This Does NOT Protect Against)
- **Prompt injection changing query meaning:** If untrusted data or user input tricks the LLM into writing a *valid* `SELECT` for the wrong columns or filters, all three layers will allow it.
- **Wrong-but-valid SQL:** Semantically incorrect `SELECT` queries (wrong joins, wrong aggregations) are valid read-only SQL and will execute.
- **Expensive queries finishing inside the time limit:** A heavy `CROSS JOIN` or slow query that completes in under 5 seconds is not stopped by the timeout.
- **Memory is not bounded by the time limit:** A query that returns or materializes a very large result set quickly can still exhaust memory; a row cap is needed in the API layer.

---

## How to Run the Measurements

```powershell
# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# 1. Measure the SQL validator alone
python tests\run_validator_baseline.py --out eval/results/validator_hardened.md --label "hardened validator"

# 2. Compare all three layers (validator-only, DB-guard-only, combined)
python tests\run_layer_comparison.py

# 3. Run the pytest suite (validator corpus + DB guard tests)
python -m pytest tests -q
```
