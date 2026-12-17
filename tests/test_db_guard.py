import sqlite3
import time
import pytest

from askql_engine.db_guard import _read_only_authorizer, harden_connection, run_read_query


def _make_hardened_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT)")
    conn.execute("INSERT INTO items VALUES (1, 'alpha'), (2, 'beta')")
    harden_connection(conn)
    return conn


def test_select_and_sqlite_master_allowed():
    conn = _make_hardened_conn()
    try:
        df = run_read_query(conn, "SELECT * FROM items")
        assert len(df) == 2

        schema_df = run_read_query(conn, "SELECT name FROM sqlite_master WHERE type='table'")
        assert "items" in schema_df["name"].tolist()
    finally:
        conn.close()


@pytest.mark.parametrize(
    "sql",
    [
        "ATTACH DATABASE ':memory:' AS extra",
        "DETACH DATABASE main",
        "PRAGMA table_info(items)",
        "INSERT INTO items VALUES (3, 'gamma')",
        "CREATE TABLE evil (x INT)",
        "VACUUM",
        "BEGIN TRANSACTION",
    ],
)
def test_dangerous_operations_blocked_by_guard(sql: str):
    conn = _make_hardened_conn()
    try:
        with pytest.raises(Exception):
            run_read_query(conn, sql)
    finally:
        conn.close()


def test_authorizer_function_callback():
    assert (
        _read_only_authorizer(sqlite3.SQLITE_FUNCTION, None, "load_extension", None, None)
        == sqlite3.SQLITE_DENY
    )
    assert (
        _read_only_authorizer(sqlite3.SQLITE_FUNCTION, None, "upper", None, None)
        == sqlite3.SQLITE_OK
    )


def test_infinite_recursive_cte_times_out():
    conn = _make_hardened_conn()
    try:
        start = time.monotonic()
        with pytest.raises(sqlite3.OperationalError, match="time limit"):
            run_read_query(
                conn,
                "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT * FROM r",
                timeout_seconds=0.3,
            )
        elapsed = time.monotonic() - start
        assert elapsed < 2.0
    finally:
        conn.close()
