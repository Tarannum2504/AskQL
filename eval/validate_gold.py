import argparse
import json
import re
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from askql_engine.data_loader import open_sqlite_readonly, prepare_connection
from askql_engine.db_guard import run_read_query

DEFAULT_GOLD = REPO_ROOT / "eval" / "gold" / "smart_bus_eval_gold.json"
DEFAULT_DB = REPO_ROOT / "data" / "smart_bus_eval.db"
VALID_STATUSES = {"draft", "approved"}


def _first_from_table(sql: str) -> str | None:
    match = re.search(r'\bFROM\s+("?)([A-Za-z0-9_]+)\1', sql, flags=re.IGNORECASE)
    return match.group(2) if match else None


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate gold SQL queries against an evaluation DB.")
    parser.add_argument("--gold", default=str(DEFAULT_GOLD), help="Path to gold JSON")
    parser.add_argument("--db", default=str(DEFAULT_DB), help="Path to SQLite DB")
    args = parser.parse_args()

    gold_items = json.loads(Path(args.gold).read_text(encoding="utf-8"))
    conn = open_sqlite_readonly(args.db)
    prepare_connection(conn)

    seen_ids: set[str] = set()
    errors: list[str] = []

    try:
        for item in gold_items:
            qid = item.get("id", "<missing>")
            status = item.get("status")
            sql = item.get("gold_sql", "")

            if qid in seen_ids:
                errors.append(f"{qid}: duplicate id")
            seen_ids.add(qid)

            if status not in VALID_STATUSES:
                errors.append(f"{qid}: invalid status {status!r}")

            warnings: list[str] = []
            t0 = time.monotonic()
            try:
                df = run_read_query(conn, sql)
                elapsed_ms = (time.monotonic() - t0) * 1000.0
                row_count = len(df)
                if row_count == 0:
                    warnings.append("empty result")

                first_tbl = _first_from_table(sql)
                if first_tbl:
                    try:
                        tbl_total = run_read_query(conn, f'SELECT COUNT(*) FROM "{first_tbl}"').iloc[0, 0]
                        if row_count == tbl_total and row_count > 1:
                            warnings.append(f"trivial (returns all {tbl_total} rows of {first_tbl})")
                    except Exception:
                        pass

                if re.search(r"\bORDER\s+BY\b", sql, flags=re.IGNORECASE) and re.search(r"\bLIMIT\b", sql, flags=re.IGNORECASE):
                    warnings.append("ORDER BY with LIMIT (check ties manually)")

                warn_str = f" | warnings: {', '.join(warnings)}" if warnings else ""
                print(f"{qid} [{status}]: {row_count} rows, {elapsed_ms:.1f} ms{warn_str}")
            except Exception as exc:
                elapsed_ms = (time.monotonic() - t0) * 1000.0
                errors.append(f"{qid}: runtime error: {exc}")
                print(f"{qid} [{status}]: ERROR ({elapsed_ms:.1f} ms): {exc}")
    finally:
        conn.close()

    if errors:
        print("\nValidation errors:")
        for err in errors:
            print(f"  - {err}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
