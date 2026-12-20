from pathlib import Path
import sqlite3
import time
import pandas as pd
import pytest

from askql_engine.data_loader import open_sqlite_readonly, prepare_connection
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
                "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT MAX(n) FROM r",
                timeout_seconds=0.3,
            )
        elapsed = time.monotonic() - start
        assert elapsed < 2.0
    finally:
        conn.close()


@pytest.mark.parametrize(
    "sql",
    [
        "SELECT bus_id, total_seats, occupied_seats FROM buses ORDER BY bus_id",
        "SELECT alert_id, smoke_level, safety_status FROM alerts ORDER BY alert_id",
        "SELECT trip_id, delay_minutes FROM trips WHERE delay_minutes IS NULL ORDER BY trip_id",
        "SELECT bus_id, route FROM buses WHERE bus_id = -1",
    ],
)
def test_run_read_query_matches_pd_read_sql_on_eval_db(sql: str):
    eval_db = Path(__file__).resolve().parent.parent / "data" / "smart_bus_eval.db"
    c1 = open_sqlite_readonly(eval_db)
    c2 = open_sqlite_readonly(eval_db)
    try:
        expected = pd.read_sql(sql, c1)
        prepare_connection(c2)
        actual = run_read_query(c2, sql)
        pd.testing.assert_frame_equal(actual, expected)
    finally:
        c1.close()
        c2.close()


def test_run_read_query_row_cap_exact_and_exceeded():
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE nums (n INTEGER)")
        conn.executemany("INSERT INTO nums VALUES (?)", [(i,) for i in range(6)])
        harden_connection(conn)

        df_exact = run_read_query(conn, "SELECT n FROM nums WHERE n < 5", max_rows=5)
        assert len(df_exact) == 5

        with pytest.raises(sqlite3.OperationalError, match="limit of 5 rows"):
            run_read_query(conn, "SELECT n FROM nums", max_rows=5)
    finally:
        conn.close()


def test_run_read_query_env_max_rows_override(monkeypatch):
    monkeypatch.setenv("ASKQL_MAX_ROWS", "3")
    conn = sqlite3.connect(":memory:")
    try:
        conn.execute("CREATE TABLE nums (n INTEGER)")
        conn.executemany("INSERT INTO nums VALUES (?)", [(i,) for i in range(4)])
        harden_connection(conn)

        with pytest.raises(sqlite3.OperationalError, match="limit of 3 rows"):
            run_read_query(conn, "SELECT n FROM nums")
    finally:
        conn.close()
