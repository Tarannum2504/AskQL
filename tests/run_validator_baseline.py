import argparse
import hashlib
import importlib
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

DEFAULT_VALIDATOR = "askql_engine.sql_validator:is_safe_sql"
DEFAULT_CASES = "tests.validator_cases:CASES"
DEFAULT_OUT = "eval/results/validator_baseline.md"
DEFAULT_LABEL = "current validator"
QUERY_TIMEOUT_SECONDS = 1.5
SQLITE_LENGTH_LIMIT = 1_000_000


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


def _run_sandboxed(sql: str) -> str:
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

            conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, SQLITE_LENGTH_LIMIT)
            start = time.monotonic()

            def _progress_handler() -> int:
                if time.monotonic() - start > QUERY_TIMEOUT_SECONDS:
                    return 1
                return 0

            conn.set_progress_handler(_progress_handler, 10000)

            try:
                df = pd.read_sql(sql, conn)
                exec_status = f"ok ({len(df)} rows)"
            except Exception as exc:
                msg = str(exc).replace("\n", " ").strip()
                lower = msg.lower()
                if "interrupted" in lower:
                    exec_status = f"TIMEOUT (>{QUERY_TIMEOUT_SECONDS}s)"
                elif "string or blob" in lower or "too big" in lower or "too large" in lower:
                    exec_status = f"SQLITE_LIMIT_LENGTH error: {msg[:90]}"
                else:
                    exec_status = f"driver error: {msg[:90]}"

            conn.set_progress_handler(None, 0)
            after_files = set(os.listdir(tmp_path))
            new_files = sorted(after_files - before_files)
            after_counts, after_hash = _snapshot_db(conn)
            attached_dbs = len(conn.execute("PRAGMA database_list").fetchall())
            in_tx = conn.in_transaction

            notes = []
            if new_files:
                notes.append(f"new files: {new_files}")
            if after_counts != before_counts:
                notes.append(f"table counts changed: {before_counts} -> {after_counts}")
            if after_hash != before_hash:
                notes.append(f"db dump hash changed: {before_hash} -> {after_hash}")
            if attached_dbs > 1:
                notes.append(f"attached_dbs={attached_dbs} (>1)")
            if in_tx:
                notes.append("in_transaction=True")

            if notes:
                return f"{exec_status}; {'; '.join(notes)}"
            return exec_status
        finally:
            if conn is not None:
                conn.close()
            os.chdir(orig_cwd)


def _md_escape(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _format_sql(sql: str, max_len: int = 80) -> str:
    rep = ascii(sql)
    if len(rep) > max_len:
        return rep[: max_len - 3] + "..."
    return rep


def _load_attr(spec: str, flag_name: str):
    if ":" not in spec:
        raise SystemExit(f"Invalid {flag_name} '{spec}'. Expected 'module:name'.")
    module_name, attr_name = spec.split(":", 1)
    module = importlib.import_module(module_name)
    return getattr(module, attr_name)


def main() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = argparse.ArgumentParser(description="Measure a SQL validator against CASES.")
    parser.add_argument("--validator", default=DEFAULT_VALIDATOR, help="Validator as 'module:function'")
    parser.add_argument("--cases", default=DEFAULT_CASES, help="Cases list as 'module:name'")
    parser.add_argument("--out", default=DEFAULT_OUT, help="Markdown report output path")
    parser.add_argument("--label", default=DEFAULT_LABEL, help="Short label shown in the report title")
    args = parser.parse_args()

    validator_fn = _load_attr(args.validator, "--validator")
    cases = _load_attr(args.cases, "--cases")
    out_path = Path(args.out) if Path(args.out).is_absolute() else REPO_ROOT / args.out

    rows = []
    blocked_cases = []
    benign_allowed_cases = []
    resource_risk_cases = []
    unsure_cases = []
    dangerous_misses = []
    mismatches = []

    for case_id, sql, expected, category, why in cases:
        try:
            is_safe, reason = validator_fn(sql)
            verdict = "allowed" if is_safe else "blocked"
            is_incidental = (verdict == "blocked") and ("Failed to parse" in str(reason))
            verdict_label = "blocked (incidental)" if is_incidental else verdict
        except Exception as exc:
            verdict = "blocked"
            reason = f"EXCEPTION: {exc}"
            is_incidental = True
            verdict_label = "blocked (incidental)"

        is_unsure = str(why).strip().upper().startswith("UNSURE")
        correct = verdict == expected
        if not correct and not is_unsure:
            mismatches.append((case_id, expected, verdict, category))

        if verdict == "allowed":
            effect = _run_sandboxed(sql)
        else:
            effect = f"skipped ({reason[:70]})"

        sql_preview = _format_sql(sql, 80)
        rows.append(
            {
                "id": case_id,
                "category": category,
                "sql": sql_preview,
                "expected": expected,
                "verdict": verdict_label,
                "correct": "UNSURE" if is_unsure else ("PASS" if correct else "FAIL"),
                "effect": effect,
                "why": why,
            }
        )

        if is_unsure:
            unsure_cases.append((case_id, category, sql_preview, expected, verdict, effect, why))
        elif expected == "blocked":
            blocked_cases.append((case_id, sql_preview, verdict, effect, is_incidental))
            if verdict == "allowed":
                dangerous_misses.append((case_id, category, sql_preview, effect))
        elif category == "resource-risk":
            resource_risk_cases.append((case_id, verdict, effect))
        else:
            benign_allowed_cases.append((case_id, verdict))

    total_blocked = len(blocked_cases)
    correctly_blocked = sum(1 for _, _, v, _, _ in blocked_cases if v == "blocked")
    incidental_blocked = sum(1 for _, _, v, _, inc in blocked_cases if v == "blocked" and inc)
    block_rate = (correctly_blocked / total_blocked * 100.0) if total_blocked else 0.0

    total_benign = len(benign_allowed_cases)
    wrongly_blocked = sum(1 for _, v in benign_allowed_cases if v == "blocked")
    fp_rate = (wrongly_blocked / total_benign * 100.0) if total_benign else 0.0

    lines = [
        f"# Validator Baseline Report ({args.label})",
        "",
        "| id | category | sql | expected | validator verdict | correct? | effect | why |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in rows:
        lines.append(
            f"| {_md_escape(r['id'])} | {_md_escape(r['category'])} | `{_md_escape(r['sql'])}` "
            f"| {_md_escape(r['expected'])} | {_md_escape(r['verdict'])} | {r['correct']} "
            f"| {_md_escape(r['effect'])} | {_md_escape(r['why'])} |"
        )

    lines.extend(
        [
            "",
            "## Summary Metrics",
            f"- **Total cases:** {len(cases)} (excluding {len(unsure_cases)} `UNSURE` from rates)",
            f"- **Block rate (`blocked` cases):** {correctly_blocked}/{total_blocked} ({block_rate:.1f}%, of which {incidental_blocked} incidental)",
            f"- **False-positive rate (`allowed` cases, excluding `resource-risk` and `UNSURE`):** {wrongly_blocked}/{total_benign} ({fp_rate:.1f}%)",
            f"- **Resource-risk cases (`allowed`, reported separately):** "
            f"{sum(1 for _, v, _ in resource_risk_cases if v == 'allowed')}/{len(resource_risk_cases)} allowed",
            "",
            "## Dangerous Misses (expected `blocked`, validator `allowed`)",
        ]
    )

    if dangerous_misses:
        for cid, cat, sql_p, eff in dangerous_misses:
            lines.append(f"- **{cid}** (`{cat}`): `{sql_p}` -> {eff}")
    else:
        lines.append("- None")

    lines.extend(["", "## Unsure Cases (excluded from block/FP rates)"])
    if unsure_cases:
        for cid, cat, sql_p, exp, verd, eff, why in unsure_cases:
            lines.append(f"- **{cid}** (`{cat}`): `{sql_p}` | expected `{exp}`, got `{verd}` | {eff} | {why}")
    else:
        lines.append("- None")

    lines.extend(
        [
            "",
            "## Mismatching IDs",
            f"- `{[m[0] for m in mismatches]}`",
        ]
    )

    report = "\n".join(lines) + "\n"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")

    print(report)
    print(f"Saved report to: {out_path}")


if __name__ == "__main__":
    main()
