import sqlite3
from pathlib import Path

import pandas as pd

from askql_engine.data_loader import dataframes_to_sqlite, open_sqlite_readonly
from askql_engine.schema_mapper import extract_schema_from_connection

GOLDEN_PATH = Path(__file__).resolve().parent / "golden" / "smart_bus_schema.txt"
SMART_BUS_DB = Path(__file__).resolve().parent.parent / "data" / "smart_bus.db"


def test_smart_bus_schema_matches_golden():
    conn = open_sqlite_readonly(SMART_BUS_DB)
    try:
        actual = extract_schema_from_connection(conn)
    finally:
        conn.close()

    expected = GOLDEN_PATH.read_text(encoding="utf-8")
    assert actual == expected


def test_dataframe_with_spaces_and_quotes_in_column_names():
    df = pd.DataFrame({'order "id"': [1, 2], "total amount": [10.5, 20.0]})
    conn = dataframes_to_sqlite({"Orders 2024.csv": df})
    try:
        schema = extract_schema_from_connection(conn)
    finally:
        conn.close()

    assert 'Table: "orders_2024" (2 rows)' in schema
    assert '"order ""id"""' in schema
    assert '"total amount"' in schema


def test_no_foreign_keys_note_for_multiple_tables():
    conn = dataframes_to_sqlite(
        {
            "t1": pd.DataFrame({"id": [1]}),
            "t2": pd.DataFrame({"id": [2]}),
        }
    )
    try:
        schema = extract_schema_from_connection(conn)
    finally:
        conn.close()

    assert "Note: no foreign keys are declared; infer joins from column names." in schema


def test_cell_truncation_and_newline_removal():
    long_text = "line1\n" + ("x" * 80)
    conn = dataframes_to_sqlite({"notes": pd.DataFrame({"body": [long_text]})})
    try:
        schema = extract_schema_from_connection(conn, max_cell_chars=20)
    finally:
        conn.close()

    assert "line1 " in schema
    assert "..." in schema
    assert "\n" not in schema.splitlines()[-1]


def test_schema_extraction_is_deterministic():
    conn = open_sqlite_readonly(SMART_BUS_DB)
    try:
        first = extract_schema_from_connection(conn)
        second = extract_schema_from_connection(conn)
    finally:
        conn.close()

    assert first == second


def test_foreign_key_without_target_column():
    conn = sqlite3.connect(":memory:")
    try:
        conn.executescript(
            """
            CREATE TABLE parent (id INTEGER PRIMARY KEY);
            CREATE TABLE child (id INTEGER PRIMARY KEY, parent_id INTEGER REFERENCES parent);
            """
        )
        schema = extract_schema_from_connection(conn)
    finally:
        conn.close()

    assert '- "parent_id" (INTEGER) -> "parent"\n' in schema
    assert '-> "parent"(' not in schema
