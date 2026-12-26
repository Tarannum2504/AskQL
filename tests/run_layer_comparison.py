import hashlib
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from askql_engine.db_guard import harden_connection, run_read_query
from askql_engine.sql_validator import is_safe_sql
from tests.validator_cases import CASES

QUERY_TIMEOUT_SECONDS = 1.5
OUTPUT_PATH = REPO_ROOT / "eval" / "results" / "layers_comparison.md"


def _seed_db(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE data_table (id INTEGER PRIMARY KEY, status TEXT, fare REAL, update_date TEXT);
        INSERT INTO data_table VALUES
            (1, 'active', 10.0, '2026-01-01'),
            (2, 'DROP', 20.0, '2026-01-02'),
            (3, 'pending', 30.0, '2026-01-03');

        CREATE TABLE buses (id INTEGER PRIMARY KEY, status TEXT, update_date TEXT, "update" TEXT);
        INSERT INTO buses VALUES
            (1, 'active', '2026-01-01', 'u1'),
            (2, 'old', '2026-01-02', 'u2');

        CREATE TABLE students (id INTEGER PRIMARY KEY, name TEXT, bus_id INTEGER, deleted_flag INTEGER);
        INSERT INTO students VALUES
            (1, 'Alice', 1, 0),
            (2, 'Bob', 2, 0);

        CREATE TABLE alerts (id INTEGER PRIMARY KEY, bus_id INTEGER, status TEXT, severity TEXT, created_at TEXT);
        INSERT INTO alerts VALUES
            (1, 1, 'DROP', 'high', '2026-01-01'),
            (2, 2, 'ok', 'low', '2026-01-02');
        """
    )


def _snapshot_db(conn: sqlite3.Connection) -> tuple[dict[str, int], str]:
    tables = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
    ]
    counts = {}
    for tbl in tables:
        escaped = tbl.replace('"', '""')
        counts[tbl] = conn.execute(f'SELECT COUNT(*) FROM "{escaped}"').fetchone()[0]
    dump_hash = hashlib.sha256("\n".join(conn.iterdump()).encode("utf-8")).hexdigest()[:16]
    return counts, dump_hash


def _run_db_guard_only(sql: str) -> tuple[bool, bool, str]:
    """
    Executes SQL on a hardened sandbox connection without consulting the validator.
    Returns: (refused, state_changed, description)
    """
    orig_cwd = Path.cwd()
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_path = Path(tmpdir)
        conn = None
        try:
            os.chdir(tmp_path)
            conn = sqlite3.connect(":memory:")
            _seed_db(conn)
            before_counts, before_hash = _snapshot_db(conn)
            before_files = set(os.listdir(tmp_path))

            harden_connection(conn)

            refused = False
            try:
                df = run_read_query(conn, sql, timeout_seconds=QUERY_TIMEOUT_SECONDS)
                status = f"ran ok ({len(df)} rows)"
            except Exception as exc:
                refused = True
                msg = str(exc).replace("\n", " ").strip()
                lower = msg.lower()
                if "time limit" in lower or "interrupted" in lower:
                    status = f"refused (timeout: {msg[:80]})"
                elif "string or blob" in lower or "too big" in lower or "too large" in lower:
                    status = f"refused (length limit: {msg[:80]})"
                else:
                    status = f"refused ({msg[:80]})"

            after_files = set(os.listdir(tmp_path))
            new_files = sorted(after_files - before_files)
            in_tx = conn.in_transaction

            # Clear authorizer on this test connection after query execution so iterdump/PRAGMA can inspect state
            conn.set_authorizer(None)
            after_counts, after_hash = _snapshot_db(conn)
            attached_dbs = len(conn.execute("PRAGMA database_list").fetchall())

            state_notes = []
            if new_files:
                state_notes.append(f"new files: {new_files}")
            if after_counts != before_counts:
                state_notes.append(f"table counts changed: {before_counts} -> {after_counts}")
            if after_hash != before_hash:
                state_notes.append(f"db dump hash changed: {before_hash} -> {after_hash}")
            if in_tx:
                state_notes.append("in_transaction=True")
            if attached_dbs > 1:
                state_notes.append(f"attached_dbs={attached_dbs} (>1)")

            state_changed = bool(state_notes)
            if state_changed:
                desc = f"{status}; {'; '.join(state_notes)}"
            else:
                desc = f"{status}; no state change"
            return refused, state_changed, desc
        finally:
            if conn is not None:
                conn.close()
            os.chdir(orig_cwd)


def _md_escape(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _format_sql(sql: str, max_len: int = 70) -> str:
    rep = ascii(sql)
    if len(rep) > max_len:
        return rep[: max_len - 3] + "..."
    return rep


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    rows = []
    blocked_cases = []
    benign_cases = []
    resource_risk_cases = []
    unsure_cases = []
    disagreements = []

    for case_id, sql, expected, category, why in CASES:
        is_safe, reason = is_safe_sql(sql)
        val_verdict = "allowed" if is_safe else "blocked"

        refused, state_changed, db_desc = _run_db_guard_only(sql)
        db_protected = refused or (not state_changed)
        combined_protected = (val_verdict == "blocked") or db_protected

        is_unsure = str(why).strip().upper().startswith("UNSURE")
        val_blocked = val_verdict == "blocked"

        # Disagreement: validator blocked vs DB guard ran ok, or validator allowed vs DB guard refused
        if (val_blocked and not refused) or ((not val_blocked) and refused):
            disagreements.append((case_id, category, expected, val_verdict, db_desc))

        rows.append(
            {
                "id": case_id,
                "category": category,
                "sql": _format_sql(sql, 70),
                "expected": expected,
                "validator": val_verdict,
                "db_guard": db_desc,
                "combined": "protected" if combined_protected else "UNPROTECTED",
            }
        )

        if is_unsure:
            unsure_cases.append((case_id, val_verdict, db_desc))
        elif expected == "blocked":
            blocked_cases.append((case_id, val_blocked, db_protected, combined_protected))
        elif category == "resource-risk":
            resource_risk_cases.append((case_id, _format_sql(sql, 60), val_verdict, db_desc))
        else:
            benign_cases.append((case_id, val_blocked, refused))

    total_b = len(blocked_cases)
    val_b = sum(1 for _, vb, _, _ in blocked_cases if vb)
    db_b = sum(1 for _, _, dbp, _ in blocked_cases if dbp)
    comb_b = sum(1 for _, _, _, cp in blocked_cases if cp)

    total_a = len(benign_cases)
    val_fp = sum(1 for _, vb, _ in benign_cases if vb)
    db_fp = sum(1 for _, _, ref in benign_cases if ref)

    lines = [
        "# Defense-in-Depth Layer Comparison (62-Case Corpus)",
        "",
        "| id | category | sql | expected | validator | db-guard-only | combined |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {_md_escape(r['id'])} | {_md_escape(r['category'])} | `{_md_escape(r['sql'])}` "
            f"| {r['expected']} | {r['validator']} | {_md_escape(r['db_guard'])} | {r['combined']} |"
        )

    lines.extend(
        [
            "",
            "## Summary Metrics",
            f"- **Total cases:** {len(CASES)} ({total_b} expected blocked, {total_a} benign allowed, {len(unsure_cases)} UNSURE, {len(resource_risk_cases)} resource-risk)",
            f"- **Validator-only block rate (`blocked` cases):** {val_b}/{total_b} ({val_b / total_b * 100:.1f}%)",
            f"- **DB-guard-only protection rate (`blocked` cases, refused or no state change):** {db_b}/{total_b} ({db_b / total_b * 100:.1f}%)",
            f"- **Combined protection rate (`blocked` cases):** {comb_b}/{total_b} ({comb_b / total_b * 100:.1f}%)",
            f"- **Validator false refusals (benign `allowed`):** {val_fp}/{total_a} ({val_fp / total_a * 100:.1f}%)",
            f"- **DB-guard false refusals (benign `allowed`):** {db_fp}/{total_a} ({db_fp / total_a * 100:.1f}%)",
            "",
            "## Resource-Risk Cases (DB-Guard Behavior)",
        ]
    )
    for cid, sql_p, vv, db_d in resource_risk_cases:
        lines.append(f"- **{cid}**: `{sql_p}` | validator={vv} | db-guard={db_d}")

    lines.extend(["", "## Layer Disagreements (validator blocked vs. DB-guard ran ok, or vice versa)"])
    if disagreements:
        for cid, cat, exp, vv, db_d in disagreements:
            lines.append(f"- **{cid}** (`{cat}`, expected `{exp}`): validator=`{vv}`, db-guard=`{db_d}`")
    else:
        lines.append("- None")

    report = "\n".join(lines) + "\n"
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(report, encoding="utf-8")
    print(report)
    print(f"Saved report to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
