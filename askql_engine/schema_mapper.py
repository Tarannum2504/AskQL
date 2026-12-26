import pandas as pd
import sqlite3

def extract_schema(df: pd.DataFrame, table_name: str = "data_table", sample_rows: int = 3) -> str:
    """
    Extracts the schema of a pandas DataFrame and returns a string representation
    suitable for injecting into an LLM prompt. Includes column names, data types,
    and a few sample rows to help the LLM understand semantics.
    """
    schema_lines = [f"Table Name: {table_name}"]
    schema_lines.append(f"Total Rows: {len(df)}")
    schema_lines.append("Columns:")
    
    for col in df.columns:
        dtype = str(df[col].dtype)
        # Identify if it's likely a primary key or categorical
        unique_count = df[col].nunique()
        notes = []
        if unique_count == len(df):
            notes.append("Unique ID")
        elif unique_count < 10:
            notes.append(f"Categorical ({unique_count} distinct values)")
            
        note_str = f" - {', '.join(notes)}" if notes else ""
        schema_lines.append(f"  - {col} ({dtype}){note_str}")
        
    schema_lines.append(f"\nSample Data ({sample_rows} rows):")
    
    # Convert sample data to a structured string representation
    # Replacing newlines to keep it compact
    sample_df = df.head(sample_rows)
    schema_lines.append(sample_df.to_markdown(index=False))
    
    return "\n".join(schema_lines)


def _quote_ident(name: str) -> str:
    return '"' + str(name).replace('"', '""') + '"'


def _format_cell(value, max_cell_chars: int) -> str:
    if value is None:
        text = "NULL"
    else:
        text = str(value).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    text = text.replace("|", "\\|")
    if len(text) > max_cell_chars:
        return text[: max_cell_chars - 3] + "..."
    return text


def extract_schema_from_connection(
    conn: sqlite3.Connection,
    sample_rows: int = 3,
    max_cell_chars: int = 50,
) -> str:
    """
    Deterministically extracts multi-table schema, types, constraints, foreign keys,
    row counts, and truncated sample rows from an open SQLite connection.
    """
    tables = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    ]

    sections: list[str] = []
    any_foreign_keys = False

    for table in tables:
        q_table = _quote_ident(table)
        row_count = conn.execute(f"SELECT COUNT(*) FROM {q_table}").fetchone()[0]
        cols = conn.execute(f"PRAGMA table_info({q_table})").fetchall()
        fks = conn.execute(f"PRAGMA foreign_key_list({q_table})").fetchall()

        fk_by_col: dict[str, list[str]] = {}
        for fk in fks:
            any_foreign_keys = True
            # fk tuple: (id, seq, table, from, to, on_update, on_delete, match)
            target = f"{_quote_ident(fk[2])}({_quote_ident(fk[4])})" if fk[4] is not None else _quote_ident(fk[2])
            fk_by_col.setdefault(fk[3], []).append(f"-> {target}")

        lines = [f"Table: {q_table} ({row_count} rows)", "Columns:"]
        for _, col_name, col_type, notnull, _, pk in cols:
            declared_type = col_type if col_type else "ANY"
            flags = []
            if pk:
                flags.append("PRIMARY KEY")
            if notnull:
                flags.append("NOT NULL")
            flag_str = f" [{', '.join(flags)}]" if flags else ""
            fk_str = f" {' '.join(fk_by_col[col_name])}" if col_name in fk_by_col else ""
            lines.append(f"  - {_quote_ident(col_name)} ({declared_type}){flag_str}{fk_str}")

        if sample_rows > 0:
            cursor = conn.execute(f"SELECT * FROM {q_table} LIMIT ?", (sample_rows,))
            col_headers = [_quote_ident(col[1]) for col in cols]
            sample_data = cursor.fetchall()
            lines.append(f"Sample Data (up to {sample_rows} rows):")
            lines.append("| " + " | ".join(col_headers) + " |")
            lines.append("| " + " | ".join("---" for _ in col_headers) + " |")
            for row in sample_data:
                lines.append("| " + " | ".join(_format_cell(v, max_cell_chars) for v in row) + " |")

        sections.append("\n".join(lines))

    if len(tables) >= 2 and not any_foreign_keys:
        sections.append("Note: no foreign keys are declared; infer joins from column names.")

    return "\n\n".join(sections)
