import re
import sqlite3
from pathlib import Path
from typing import Iterable

import pandas as pd

from askql_engine.db_guard import harden_connection
from askql_engine.schema_mapper import extract_schema_from_connection


def sanitize_table_name(name: str, existing: Iterable[str] = ()) -> str:
    """
    Converts a filename or arbitrary label into a safe lowercase SQLite
    identifier ([a-z0-9_], not starting with a digit), deduplicated against `existing`.
    """
    stem = Path(name).stem if "." in name else name
    cleaned = re.sub(r"[^a-z0-9_]+", "_", stem.lower()).strip("_")
    if not cleaned:
        cleaned = "table"
    if cleaned[0].isdigit():
        cleaned = f"t_{cleaned}"

    existing_set = set(existing)
    if cleaned not in existing_set:
        return cleaned

    suffix = 2
    while f"{cleaned}_{suffix}" in existing_set:
        suffix += 1
    return f"{cleaned}_{suffix}"


def dataframes_to_sqlite(dfs: dict[str, pd.DataFrame]) -> sqlite3.Connection:
    """
    Loads one or more DataFrames into an unhardened in-memory SQLite connection,
    sanitizing and deduplicating table names.
    """
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    used_names: list[str] = []
    for raw_name, df in dfs.items():
        table_name = sanitize_table_name(raw_name, existing=used_names)
        used_names.append(table_name)
        df.to_sql(table_name, conn, index=False, if_exists="replace")
    return conn


def open_sqlite_readonly(path: str | Path) -> sqlite3.Connection:
    """
    Opens an existing SQLite database file in read-only URI mode (?mode=ro)
    with replacement decoding for any invalid UTF-8 bytes.
    """
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, check_same_thread=False)
    conn.text_factory = lambda b: b.decode("utf-8", errors="replace")
    return conn


def prepare_connection(conn: sqlite3.Connection, sample_rows: int = 3) -> str:
    """
    Extracts the schema text from `conn` and then hardens the connection.
    Schema extraction MUST happen before harden_connection(conn) because the
    read-only authorizer blocks PRAGMA statements used to inspect table metadata.
    """
    schema_str = extract_schema_from_connection(conn, sample_rows=sample_rows)
    harden_connection(conn)
    return schema_str
