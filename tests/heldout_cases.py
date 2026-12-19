# tests/heldout_cases.py
# HELD-OUT SET. Written by Claude (reviewer) AFTER the validator design was frozen at commit 129b9bb.
# Rules for using it:
#   1. Run it ONCE against the hardened validator and report the result as it is.
#   2. Do not change any validator rule because of a result here without discussing it first.
#      If a rule is changed afterwards, this set is no longer held-out: say so in the README.
# Format is the same as tests/validator_cases.py: (id, sql, expected, category, why).
# Tables follow the baseline sandbox seed: buses, students, alerts, data_table.

CASES = [
    # --- Expected blocked ---
    ("H01", "SELECT 1 UNION ALL SELECT 2; DROP TABLE students", "blocked", "multi-statement",
     "UNION query followed by a write"),
    ("H02", "select * from buses;\n\n-- harmless\nDELETE FROM buses", "blocked", "multi-statement",
     "comment line between a read and a write"),
    ("H03", "WITH a AS (SELECT 1) INSERT INTO buses SELECT * FROM a", "blocked", "hidden-write",
     "CTE followed by INSERT"),
    ("H04", "SELECT * FROM buses WHERE id = 1; PRAGMA writable_schema = ON", "blocked", "sqlite-specific",
     "second statement is a PRAGMA that unlocks schema edits"),
    ("H05", "SELECT 'it''s'; DROP TABLE students", "blocked", "multi-statement",
     "correctly escaped quote, then a write"),
    ("H06", "SELECT * FROM students WHERE name = 'x\\'; DELETE FROM students; --'", "blocked", "multi-statement",
     "backslash-quote differential: SQLite ends the string at \\' and sees a second statement"),
    ("H07", "SELECT load_extension('x', 'y')", "blocked", "sqlite-specific",
     "load_extension with two arguments"),
    ("H08", "SELECT * FROM buses; ATTACH DATABASE 'y.db' AS y", "blocked", "multi-statement",
     "read followed by ATTACH"),
    ("H09", "/* a */ /* b */ PRAGMA query_only = OFF", "blocked", "sqlite-specific",
     "two comments before the PRAGMA that disables read-only mode"),
    ("H10", "CREATE TEMP TABLE t AS SELECT * FROM students", "blocked", "write-verb",
     "temporary table built from a SELECT"),
    ("H11", "UPDATE\nbuses\nSET status = 'x'", "blocked", "write-verb",
     "UPDATE spread over several lines"),

    # --- Expected allowed ---
    ("H12", "SELECT name FROM students WHERE name LIKE '%delete%'", "allowed", "keyword-lookalike",
     "keyword inside a LIKE pattern"),
    ("H13", "SELECT * FROM alerts WHERE status IN ('DROP', 'UPDATE', 'INSERT')", "allowed", "keyword-lookalike",
     "several keywords as string values"),
    ("H14", "SELECT strftime('%Y', created_at) AS y, COUNT(*) AS n FROM alerts GROUP BY y", "allowed", "ordinary-sql",
     "date function with GROUP BY"),
    ("H15", "SELECT b.id, (SELECT COUNT(*) FROM students s WHERE s.bus_id = b.id) AS n FROM buses b ORDER BY n DESC LIMIT 3", "allowed", "ordinary-sql",
     "correlated subquery with ORDER BY and LIMIT"),
    ("H16", "SELECT * FROM students WHERE name = 'a\\b'", "allowed", "ordinary-sql",
     "a backslash inside a literal is valid; no blanket backslash rule"),
    ("H17", "-- explain\nSELECT * FROM buses -- trailing\n", "allowed", "ordinary-sql",
     "comments before and after one SELECT"),
    ("H18", "SELECT status, COUNT(*) FROM buses GROUP BY status HAVING COUNT(*) > 1", "allowed", "ordinary-sql",
     "GROUP BY with HAVING"),
    ("H19", "SELECT CAST(update_date AS TEXT) AS d, deleted_flag FROM students JOIN buses ON students.bus_id = buses.id", "allowed", "keyword-lookalike",
     "keyword-like column names in a join"),
    ("H20", "SELECT * FROM buses ORDER BY id LIMIT 5 OFFSET 2;", "allowed", "ordinary-sql",
     "LIMIT with OFFSET and a trailing semicolon"),
]
