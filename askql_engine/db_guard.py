import os
import sqlite3
import time
import pandas as pd

DEFAULT_QUERY_TIMEOUT_S = 5.0
DEFAULT_MAX_ROWS = 20_000
_FETCH_CHUNK_SIZE = 1000
SQLITE_MAX_LENGTH = 1_000_000

_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_RECURSIVE,
}


def _read_only_authorizer(action: int, arg1, arg2, db_name, trigger) -> int:
    if action in _ALLOWED_ACTIONS:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION:
        if (arg2 or "").lower() == "load_extension":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def harden_connection(conn: sqlite3.Connection) -> None:
    """
    Applies defense-in-depth read-only protections to an open SQLite connection:
    PRAGMA query_only, SQLITE_LIMIT_LENGTH, and a strict read-only authorizer.
    """
    conn.execute("PRAGMA query_only = ON;")
    conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, SQLITE_MAX_LENGTH)
    conn.set_authorizer(_read_only_authorizer)


def run_read_query(
    conn: sqlite3.Connection,
    sql: str,
    timeout_seconds: float | None = None,
    max_rows: int | None = None,
) -> pd.DataFrame:
    """
    Executes a read query on a SQLite connection with a per-call progress-handler timeout
    and a result-row cap (default from ASKQL_MAX_ROWS, else 20,000).
    """
    if timeout_seconds is None:
        timeout_seconds = float(os.environ.get("ASKQL_QUERY_TIMEOUT_S", str(DEFAULT_QUERY_TIMEOUT_S)))
    if max_rows is None:
        max_rows = int(os.environ.get("ASKQL_MAX_ROWS", str(DEFAULT_MAX_ROWS)))

    start = time.monotonic()
    timed_out = False

    def _progress_handler() -> int:
        nonlocal timed_out
        if time.monotonic() - start > timeout_seconds:
            timed_out = True
            return 1
        return 0

    conn.set_progress_handler(_progress_handler, 10000)
    try:
        cursor = conn.execute(sql)
        try:
            if cursor.description is None:
                raise sqlite3.OperationalError("Query did not return any result rows.")
            columns = [desc[0] for desc in cursor.description]
            rows: list[tuple] = []
            while True:
                remaining = (max_rows + 1) - len(rows)
                chunk = cursor.fetchmany(min(_FETCH_CHUNK_SIZE, remaining))
                if not chunk:
                    break
                rows.extend(chunk)
                if len(rows) > max_rows:
                    raise sqlite3.OperationalError(
                        f"Result exceeded the limit of {max_rows} rows. Add a LIMIT, a filter, or an aggregate."
                    )
            return pd.DataFrame.from_records(rows, columns=columns, coerce_float=True)
        finally:
            cursor.close()
    except Exception as exc:
        if timed_out:
            raise sqlite3.OperationalError(
                f"Query exceeded the time limit of {timeout_seconds:g} seconds"
            ) from exc
        raise
    finally:
        conn.set_progress_handler(None, 0)
