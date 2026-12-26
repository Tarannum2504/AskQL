import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from askql_engine.data_loader import (
    dataframes_to_sqlite,
    open_sqlite_readonly,
    prepare_connection,
    sanitize_table_name,
)

SMART_BUS_DB = Path(__file__).resolve().parent.parent / "data" / "smart_bus.db"


def test_sanitize_table_name():
    assert sanitize_table_name("Orders 2024.csv") == "orders_2024"
    assert sanitize_table_name("2024-sales.xlsx") == "t_2024_sales"
    assert sanitize_table_name("!!!.csv") == "table"
    assert sanitize_table_name("Orders 2024.csv", existing={"orders_2024"}) == "orders_2024_2"
    assert (
        sanitize_table_name("Orders 2024.csv", existing={"orders_2024", "orders_2024_2"})
        == "orders_2024_3"
    )


def test_open_sqlite_readonly_and_rejects_writes():
    conn = open_sqlite_readonly(SMART_BUS_DB)
    try:
        count = conn.execute("SELECT COUNT(*) FROM buses").fetchone()[0]
        assert count == 10
        with pytest.raises(sqlite3.OperationalError):
            conn.execute("CREATE TABLE should_fail (x INT)")
    finally:
        conn.close()


def test_open_sqlite_readonly_handles_invalid_utf8(tmp_path):
    db_path = tmp_path / "bad_utf8.db"
    wconn = sqlite3.connect(db_path)
    try:
        wconn.execute("CREATE TABLE raw_data (val TEXT)")
        wconn.execute("INSERT INTO raw_data VALUES (CAST(X'68656C6C6FFF776F726C64' AS TEXT))")
        wconn.commit()
    finally:
        wconn.close()

    rconn = open_sqlite_readonly(db_path)
    try:
        val = rconn.execute("SELECT val FROM raw_data").fetchone()[0]
        assert val == "hello\ufffdworld"
    finally:
        rconn.close()


def test_prepare_connection_returns_schema_and_hardens():
    conn = dataframes_to_sqlite({"sales": pd.DataFrame({"id": [1, 2], "amount": [10, 20]})})
    try:
        schema = prepare_connection(conn)
        assert 'Table: "sales" (2 rows)' in schema

        # SELECT works after hardening
        rows = conn.execute('SELECT COUNT(*) FROM "sales"').fetchone()[0]
        assert rows == 2

        # PRAGMA and INSERT are refused after hardening
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute('PRAGMA table_info("sales")')
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute('INSERT INTO "sales" VALUES (3, 30)')
    finally:
        conn.close()
