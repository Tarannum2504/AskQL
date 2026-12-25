# AskQL FastAPI Backend Design

## Endpoints (`/api`)
- `GET /api/health` — Returns `{"status": "ok"}`.
- `GET /api/samples` — Lists bundled read-only sample databases (`smart_bus`, `smart_bus_eval`) with table names.
- `POST /api/sessions` — Multipart upload (`files`) of `.csv` / `.xlsx` files (first sheet). Creates a hardened in-memory SQLite session and returns `session_id`, `expires_in_s`, structured `tables`, and deterministic `example_questions`.
- `POST /api/sessions/sample` — Opens a bundled sample database read-only and returns the same session payload.
- `GET /api/sessions/{id}/schema` — Returns the structured `tables` list for an active session.
- `DELETE /api/sessions/{id}` — Closes and removes a session.
- `POST /api/query` — Validates question & rate limits, calls `LLMClient(mode="app")`, and returns `{status, message, sql, explanation, confidence, query_type, columns, rows, row_count, truncated, chart, metrics}`.

## Limits & Environment Variables
- `GEMINI_API_KEY`: Server-side Gemini API key (never returned to clients or logged).
- `ASKQL_MODEL`: Model ID (default `gemini-3.8-flash`).
- `ASKQL_ALLOWED_ORIGINS`: Comma-separated CORS origins (default `http://localhost:5173`).
- `ASKQL_MAX_FILES` (default `5`), `ASKQL_MAX_FILE_MB` (default `5`), `ASKQL_MAX_ROWS_PER_FILE` (default `50000`).
- `ASKQL_MAX_QUESTION_CHARS` (default `500`).
- `ASKQL_SESSION_TTL_MIN` (default `30`), `ASKQL_MAX_SESSIONS` (default `50`; returns `503 server busy` when full).
- `ASKQL_RATE_LIMIT_PER_MIN` (default `20` per IP), `ASKQL_DAILY_CALL_CAP` (default `300` model calls per UTC day; `0` = off).
- `ASKQL_RESULT_ROW_LIMIT` (default `1000`; sets `truncated=true` when exceeded).
- `ASKQL_TRUST_PROXY` (`1` to read the first `X-Forwarded-For` IP; default `0`).

## Security Notes
- Uploaded and sample databases are hardened with `prepare_connection` (`PRAGMA query_only=ON`, `SQLITE_LIMIT_LENGTH`, strict read-only authorizer, per-query timeout, and 20,000-row engine cap) alongside the allowlist `sql_validator`.
- Validator refusals return a short generic policy message without exposing internal rule details.
- Responses include `X-Content-Type-Options: nosniff`; CORS allows only configured origins with `GET, POST, DELETE` and `allow_credentials=False`.
- Logs record session IDs and question/history lengths, never question text or API keys.

## Known Limits
- **In-memory sessions:** All active sessions are stored in process memory and are lost on server restart or worker recycle.
- **Free-tier hosting sleep:** Free hosting tiers may spin down idle instances, clearing in-memory sessions and resetting the in-memory rate-limit/daily counters.
