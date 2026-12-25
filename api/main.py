import datetime as dt
import io
import logging
import math
import sqlite3
import time
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from askql_engine.chart_spec import choose_chart
from askql_engine.data_loader import (
    dataframes_to_sqlite,
    open_sqlite_readonly,
    prepare_connection,
    sanitize_table_name,
)
from askql_engine.llm_client import LLMClient
from api.config import Settings
from api.ratelimit import RateLimiter
from api.schemas import (
    QueryMetrics,
    QueryRequest,
    QueryResponse,
    SampleInfo,
    SampleSessionRequest,
    SchemaResponse,
    SessionResponse,
)
from api.sessions import SessionBusyError, SessionStore

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
SAMPLES: dict[str, dict[str, Any]] = {
    "smart_bus": {
        "id": "smart_bus",
        "title": "Smart Bus Fleet (Demo)",
        "description": "10 buses, 25 students, and 10 safety/smoke alerts.",
        "path": REPO_ROOT / "data" / "smart_bus.db",
    },
    "smart_bus_eval": {
        "id": "smart_bus_eval",
        "title": "Smart Bus Fleet (Extended)",
        "description": "20 buses, 60 students, 20 alerts, and 120 daily trip records.",
        "path": REPO_ROOT / "data" / "smart_bus_eval.db",
    },
}


def _json_safe_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, bytes):
        return val.decode("utf-8", errors="replace")
    if isinstance(val, (pd.Timestamp, dt.datetime, dt.date)):
        try:
            if pd.isna(val):
                return None
        except (TypeError, ValueError):
            pass
        return val.isoformat()
    try:
        if pd.isna(val):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
        return None
    if hasattr(val, "item"):
        val = val.item()
        if isinstance(val, float) and (math.isnan(val) or math.isinf(val)):
            return None
    return val


def _extract_structured_tables(conn: sqlite3.Connection, sample_rows: int = 3) -> list[dict[str, Any]]:
    tables = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    ]
    result: list[dict[str, Any]] = []
    for tbl in tables:
        q_tbl = '"' + tbl.replace('"', '""') + '"'
        row_count = int(conn.execute(f"SELECT COUNT(*) FROM {q_tbl}").fetchone()[0])
        cols_info = conn.execute(f"PRAGMA table_info({q_tbl})").fetchall()
        fks = conn.execute(f"PRAGMA foreign_key_list({q_tbl})").fetchall()
        fk_map: dict[str, str] = {}
        for fk in fks:
            target = f"{fk[2]}({fk[4]})" if fk[4] is not None else fk[2]
            fk_map[fk[3]] = target

        columns = [
            {
                "name": col[1],
                "type": col[2] or "ANY",
                "primary_key": bool(col[5]),
                "not_null": bool(col[3]),
                "foreign_key": fk_map.get(col[1]),
            }
            for col in cols_info
        ]
        raw_samples = conn.execute(f"SELECT * FROM {q_tbl} LIMIT ?", (sample_rows,)).fetchall()
        safe_samples = [[_json_safe_value(v) for v in row] for row in raw_samples]
        result.append(
            {
                "name": tbl,
                "rows": row_count,
                "columns": columns,
                "sample_rows": safe_samples,
            }
        )
    return result


def _generate_example_questions(tables: list[dict[str, Any]]) -> list[str]:
    if not tables:
        return []
    first = tables[0]
    tname = first["name"]
    questions = [
        f"How many rows are in {tname}?",
        f"Show the first 5 rows from {tname}.",
    ]
    num_cols = [
        c["name"]
        for c in first["columns"]
        if any(k in c["type"].upper() for k in ("INT", "REAL", "FLOAT", "NUM", "DEC", "DOUBLE"))
    ]
    if num_cols:
        questions.append(f"What is the average {num_cols[0]} in {tname}?")
    if len(tables) >= 2:
        questions.append(f"How many rows are in {tables[1]['name']}?")
    return questions[:4]


async def _read_upload_bounded(upload: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(65536)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(status_code=413, detail=f"File exceeds maximum size of {max_bytes // (1024 * 1024)} MB.")
        chunks.append(chunk)
    return b"".join(chunks)


def _client_ip(request: Request, trust_proxy: bool) -> str:
    if trust_proxy:
        xff = request.headers.get("x-forwarded-for", "")
        if xff:
            return xff.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def create_app(
    settings: Settings | None = None,
    llm_factory=None,
    clock=time.monotonic,
    utc_date_fn=None,
) -> FastAPI:
    cfg = settings or Settings.from_env()
    store = SessionStore(
        ttl_seconds=cfg.session_ttl_min * 60.0,
        max_sessions=cfg.max_sessions,
        clock=clock,
    )
    limiter = RateLimiter(
        per_minute_limit=cfg.rate_limit_per_min,
        daily_call_cap=cfg.daily_call_cap,
        clock=clock,
        utc_date_fn=utc_date_fn,
    )

    app = FastAPI(title="AskQL API", version="1.0.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(cfg.allowed_origins),
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
        allow_credentials=False,
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/samples", response_model=list[SampleInfo])
    def list_samples():
        out: list[SampleInfo] = []
        for sid, info in SAMPLES.items():
            conn = open_sqlite_readonly(info["path"])
            try:
                tbls = [
                    r[0]
                    for r in conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
                    ).fetchall()
                ]
            finally:
                conn.close()
            out.append(
                SampleInfo(
                    id=sid,
                    title=info["title"],
                    description=info["description"],
                    tables=tbls,
                )
            )
        return out

    @app.post("/api/sessions", response_model=SessionResponse)
    async def create_session_from_upload(request: Request, files: list[UploadFile] = File(...)):
        max_file_bytes = cfg.max_file_mb * 1024 * 1024
        max_total_bytes = cfg.max_files * max_file_bytes + 1024 * 1024
        content_len = request.headers.get("content-length")
        if content_len:
            try:
                if int(content_len) > max_total_bytes:
                    raise HTTPException(status_code=413, detail="Total upload size exceeds limit.")
            except ValueError:
                pass

        if not files or len(files) > cfg.max_files:
            raise HTTPException(
                status_code=400,
                detail=f"Upload between 1 and {cfg.max_files} files.",
            )

        dfs: dict[str, pd.DataFrame] = {}
        used_names: list[str] = []
        for upload in files:
            filename = upload.filename or ""
            ext = Path(filename).suffix.lower()
            if ext not in ALLOWED_EXTENSIONS:
                raise HTTPException(
                    status_code=400,
                    detail=f"Unsupported file type {ext!r}. Only .csv and .xlsx are allowed.",
                )

            raw_bytes = await _read_upload_bounded(upload, max_file_bytes)
            if not raw_bytes.strip():
                raise HTTPException(status_code=400, detail=f"File {filename!r} is empty.")

            try:
                if ext == ".csv":
                    df = pd.read_csv(io.BytesIO(raw_bytes))
                else:
                    df = pd.read_excel(io.BytesIO(raw_bytes), sheet_name=0)
            except Exception as exc:
                raise HTTPException(status_code=400, detail=f"Failed to parse {filename!r}: {exc}") from exc

            if df.empty or len(df.columns) == 0:
                raise HTTPException(status_code=400, detail=f"File {filename!r} contains no rows.")
            if len(df) > cfg.max_rows_per_file:
                raise HTTPException(
                    status_code=400,
                    detail=f"File {filename!r} exceeds {cfg.max_rows_per_file} rows.",
                )

            tname = sanitize_table_name(filename, existing=used_names)
            used_names.append(tname)
            dfs[tname] = df

        conn = dataframes_to_sqlite(dfs)
        try:
            tables = _extract_structured_tables(conn)
            schema_text = prepare_connection(conn)
            sess = store.create(conn=conn, schema_text=schema_text, tables=tables)
        except SessionBusyError as exc:
            conn.close()
            raise HTTPException(status_code=503, detail="server busy") from exc
        except Exception:
            conn.close()
            raise

        logger.info("Created upload session %s with %d table(s)", sess.session_id, len(tables))
        return SessionResponse(
            session_id=sess.session_id,
            expires_in_s=cfg.session_ttl_min * 60,
            tables=tables,
            example_questions=_generate_example_questions(tables),
        )

    @app.post("/api/sessions/sample", response_model=SessionResponse)
    def create_session_from_sample(req: SampleSessionRequest):
        sample = SAMPLES.get(req.sample_id)
        if not sample:
            raise HTTPException(status_code=404, detail=f"Unknown sample_id {req.sample_id!r}.")

        conn = open_sqlite_readonly(sample["path"])
        try:
            tables = _extract_structured_tables(conn)
            schema_text = prepare_connection(conn)
            sess = store.create(conn=conn, schema_text=schema_text, tables=tables)
        except SessionBusyError as exc:
            conn.close()
            raise HTTPException(status_code=503, detail="server busy") from exc
        except Exception:
            conn.close()
            raise

        logger.info("Created sample session %s (%s)", sess.session_id, req.sample_id)
        return SessionResponse(
            session_id=sess.session_id,
            expires_in_s=cfg.session_ttl_min * 60,
            tables=tables,
            example_questions=_generate_example_questions(tables),
        )

    @app.get("/api/sessions/{session_id}/schema", response_model=SchemaResponse)
    def get_session_schema(session_id: str):
        sess = store.get(session_id)
        if sess is None:
            raise HTTPException(status_code=404, detail="Session not found or expired.")
        return SchemaResponse(tables=sess.tables)

    @app.delete("/api/sessions/{session_id}")
    def delete_session(session_id: str):
        deleted = store.delete(session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Session not found or expired.")
        return {"status": "deleted", "session_id": session_id}

    @app.post("/api/query", response_model=QueryResponse)
    def query_session(request: Request, req: QueryRequest):
        q = (req.question or "").strip()
        if not q:
            raise HTTPException(status_code=422, detail="Question must not be empty.")
        if len(q) > cfg.max_question_chars:
            raise HTTPException(
                status_code=422,
                detail=f"Question exceeds maximum length of {cfg.max_question_chars} characters.",
            )

        sess = store.get(req.session_id)
        if sess is None:
            raise HTTPException(status_code=404, detail="Session not found or expired.")

        client_ip = _client_ip(request, cfg.trust_proxy)
        if not limiter.check_ip(client_ip):
            raise HTTPException(status_code=429, detail="Rate limit exceeded. Please slow down.")
        if not limiter.check_daily_cap():
            raise HTTPException(status_code=429, detail="demo quota reached, try again tomorrow")

        if llm_factory is not None:
            client = llm_factory(cfg.model_name)
        else:
            if not cfg.gemini_api_key:
                raise HTTPException(status_code=502, detail="AI service is not configured on the server.")
            client = LLMClient(cfg.gemini_api_key, model_name=cfg.model_name, mode="app")

        logger.info("Querying session %s (question_len=%d, history_len=%d)", sess.session_id, len(q), len(req.history))
        history_str = "\n".join(req.history[-5:])
        result_df, llm_response, error_msg = client.execute_with_retry(
            sess.conn, sess.schema_text, history_str, q, max_retries=2
        )
        stats = client.last_stats or {}
        limiter.record_calls(int(stats.get("attempts", 0) or 0))

        metrics = QueryMetrics(
            latency_s=float(stats.get("latency_s", 0.0) or 0.0),
            attempts=int(stats.get("attempts", 0) or 0),
            sql_retries=int(stats.get("sql_retries", 0) or 0),
        )

        # Clarification
        if llm_response and (llm_response.get("confidence") == "LOW" or llm_response.get("clarification_question")):
            return QueryResponse(
                status="needs_clarification",
                message=llm_response.get("clarification_question") or "Please clarify your question.",
                confidence=llm_response.get("confidence"),
                query_type=llm_response.get("query_type"),
                metrics=metrics,
            )

        # Validator block
        if error_msg and "SQL Safety Violation" in error_msg:
            return QueryResponse(
                status="refused",
                message="Query blocked by safety policy. Only read-only SELECT queries are permitted.",
                metrics=metrics,
            )

        # Service / API / JSON / SQL failure
        if error_msg:
            err_kind = stats.get("error_kind")
            if err_kind in ("api", "json"):
                return JSONResponse(
                    status_code=502,
                    content=QueryResponse(
                        status="error",
                        message=error_msg,
                        metrics=metrics,
                    ).model_dump(),
                )
            return QueryResponse(
                status="error",
                message=error_msg,
                sql=stats.get("final_sql"),
                metrics=metrics,
            )

        assert result_df is not None
        total_rows = len(result_df)
        truncated = total_rows > cfg.result_row_limit
        capped_df = result_df.head(cfg.result_row_limit) if truncated else result_df

        columns = [str(c) for c in capped_df.columns]
        rows = [[_json_safe_value(v) for v in row] for row in capped_df.itertuples(index=False, name=None)]
        chart = choose_chart(
            capped_df,
            suggested_chart=(llm_response or {}).get("suggested_chart"),
            x_axis=(llm_response or {}).get("x_axis"),
            y_axis=(llm_response or {}).get("y_axis"),
        )

        return QueryResponse(
            status="ok",
            sql=(llm_response or {}).get("sql"),
            explanation=(llm_response or {}).get("explanation"),
            confidence=(llm_response or {}).get("confidence"),
            query_type=(llm_response or {}).get("query_type"),
            columns=columns,
            rows=rows,
            row_count=total_rows,
            truncated=truncated,
            chart=chart,
            metrics=metrics,
        )

    return app


app = create_app()
