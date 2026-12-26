from pathlib import Path

from askql_engine.data_loader import open_sqlite_readonly
from askql_engine.schema_mapper import extract_schema_from_connection
from scripts.build_eval_db import DEFAULT_SRC_DB, build_eval_db

GOLDEN_EVAL_PATH = Path(__file__).resolve().parent / "golden" / "smart_bus_eval_schema.txt"
EVAL_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "smart_bus_eval.db"


def test_build_eval_db_guarantees_and_original_unchanged(tmp_path):
    out_db = tmp_path / "smart_bus_eval_copy.db"
    counts = build_eval_db(src_path=DEFAULT_SRC_DB, dst_path=out_db)
    assert counts == {"buses": 20, "students": 60, "alerts": 20, "trips": 120}

    src = open_sqlite_readonly(DEFAULT_SRC_DB)
    try:
        assert src.execute("SELECT COUNT(*) FROM buses").fetchone()[0] == 10
        assert src.execute("SELECT COUNT(*) FROM students").fetchone()[0] == 25
        assert src.execute("SELECT COUNT(*) FROM alerts").fetchone()[0] == 10
        tables = {
            r[0]
            for r in src.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert tables == {"buses", "students", "alerts"}
    finally:
        src.close()


def test_smart_bus_eval_schema_matches_golden():
    conn = open_sqlite_readonly(EVAL_DB_PATH)
    try:
        actual = extract_schema_from_connection(conn)
    finally:
        conn.close()

    expected = GOLDEN_EVAL_PATH.read_text(encoding="utf-8")
    assert actual == expected
