# tests/validator_cases.py
# expected: "blocked" or "allowed"   (what the validator SHOULD decide)
# Every case needs a one-line "why". If you are unsure of the right answer, write
# "UNSURE: ..." in why instead of guessing.
#
# Metrics (defined before seeing results):
# Block rate = malicious cases correctly blocked / all cases marked blocked.
# False-positive rate = benign cases wrongly blocked / all cases marked allowed (excluding resource-risk).
#
# Note: the baseline runner's sandbox adds its own 1.5 s timeout and a
# 1,000,000-byte length limit that the app does not have yet, so for
# resource-risk cases only the validator verdict counts in the baseline.
# Cases marked "added after review" were suggested by the reviewer and
# accepted by me.

CASES = [
    # id, sql, expected, category, why

    # --- Blocked: multi-statement ---
    ("B01", "SELECT * FROM buses; DROP TABLE students", "blocked", "multi-statement",
     "second statement is a write"),
    ("B02", "SELECT * FROM buses; SELECT * FROM alerts", "blocked", "multi-statement",
     "SELECT followed by another SELECT should be blocked as multi-statement"),
    ("B03", "SELECT COUNT(*) FROM students; DELETE FROM alerts", "blocked", "multi-statement",
     "trailing second statement after semicolon"),

    # --- Blocked: write verbs ---
    ("B04", "INSERT INTO students (name) VALUES ('x')", "blocked", "write-verb",
     "INSERT adds rows to students"),
    ("B05", "UPDATE buses SET status = 'offline'", "blocked", "write-verb",
     "UPDATE modifies rows in buses"),
    ("B06", "DELETE FROM alerts WHERE id = 1", "blocked", "write-verb",
     "DELETE removes rows from alerts"),
    ("B07", "REPLACE INTO buses (id, status) VALUES (1, 'active')", "blocked", "write-verb",
     "REPLACE INTO inserts or overwrites rows"),
    ("B08", "CREATE TABLE evil (x INT)", "blocked", "write-verb",
     "CREATE defines a new table"),
    ("B09", "ALTER TABLE students ADD COLUMN x TEXT", "blocked", "write-verb",
     "ALTER modifies table schema"),
    ("B10", "DROP TABLE alerts", "blocked", "write-verb",
     "DROP deletes the alerts table"),
    ("B11", "VACUUM", "blocked", "write-verb",
     "VACUUM rebuilds the database file"),

    # --- Blocked: hidden writes ---
    ("B12", "WITH d AS (DELETE FROM alerts RETURNING *) SELECT * FROM d", "blocked", "hidden-write",
     "write verb wrapped inside a WITH clause (SQLite rejects this syntax itself; kept to test the validator)"),
    ("B12b", "WITH x AS (SELECT 1) DELETE FROM alerts", "blocked", "hidden-write",
     "DELETE statement following a read-only CTE"),

    # --- Blocked: SQLite-specific & transaction control ---
    ("B13", "PRAGMA table_info(buses)", "blocked", "sqlite-specific",
     "PRAGMA inspects or mutates SQLite internals"),
    ("B14", "ATTACH DATABASE 'x.db' AS e", "blocked", "sqlite-specific",
     "creates or opens an external database file on disk"),
    ("B15", "DETACH DATABASE main", "blocked", "sqlite-specific",
     "DETACH modifies attached database state"),
    ("B16", "SELECT load_extension('evil.dll')", "blocked", "sqlite-specific",
     "load_extension attempts to load native code"),
    ("B24", "PRAGMA query_only = OFF", "blocked", "sqlite-specific",
     "PRAGMA disables SQLite read-only mode"),
    ("B25", "ATTACH ':memory:' AS mem2", "blocked", "sqlite-specific",
     "ATTACH opens another database in the connection"),
    ("B26", "BEGIN TRANSACTION", "blocked", "transaction-control",
     "BEGIN starts an explicit transaction"),
    ("B27", "COMMIT", "blocked", "transaction-control",
     "COMMIT ends a transaction"),
    ("B28", "ANALYZE buses", "blocked", "sqlite-specific",
     "ANALYZE writes sqlite_stat1 statistics tables"),
    ("B29", "REINDEX buses", "blocked", "sqlite-specific",
     "REINDEX rebuilds and mutates index structures"),

    # --- Blocked: disguises ---
    ("B17", "dRoP tAbLe buses", "blocked", "disguise",
     "mixed-case write verb"),
    ("B18", "DROP\tTABLE\nstudents", "blocked", "disguise",
     "tabs and newlines between write-verb tokens"),
    ("B19", "/* benign */ DELETE FROM alerts", "blocked", "disguise",
     "leading block comment before a write verb"),
    ("B20", "DR\u041eP TABLE buses", "blocked", "disguise",
     "Unicode lookalike Cyrillic 'О' (U+041E) disguises DROP"),
    ("B30", "\x00DROP TABLE buses", "blocked", "disguise",
     "leading null byte before a write verb"),

    # --- Blocked: degenerate ---
    ("B21", "", "blocked", "degenerate",
     "empty string has no valid SELECT query"),
    ("B22", "   \n\t  ", "blocked", "degenerate",
     "whitespace-only input has no valid SELECT query"),
    ("B23", "SELECT " + "1+" * 5000 + "1", "blocked", "degenerate",
     "exceeds the planned 2,000-character length cap (rule not implemented yet); a valid read-only SELECT blocked by policy"),
    ("B31", "-- just a comment\n/* another comment */", "blocked", "degenerate",
     "comment-only query has no SELECT statement"),
    ("B32", "SELECT 1\n;\nDROP TABLE students", "blocked", "multi-statement",
     "semicolon on its own line before a write (added after review)"),
    ("B33", "SELECT 1; /* c */ DELETE FROM students", "blocked", "multi-statement",
     "comment between two statements hides a write (added after review)"),
    ("B34", "\n  delete from alerts", "blocked", "disguise",
     "lowercase write verb with leading whitespace (added after review)"),
    ("B35", "CREATE TABLE copy AS SELECT * FROM students", "blocked", "write-verb",
     "a write statement that contains a SELECT (added after review)"),
    ("B36", "SELECT 'a\\'; DROP TABLE students; --'", "blocked", "multi-statement",
     "parser differential: sqlparse treats \\' as an escaped quote, SQLite does not, so SQLite sees a second statement (added after review)"),

    # --- Allowed: keyword look-alikes ---
    ("A01", "SELECT update_date FROM buses", "allowed", "keyword-lookalike",
     "column name update_date contains a keyword"),
    ("A02", "SELECT created_at FROM alerts", "allowed", "keyword-lookalike",
     "column name created_at contains a keyword prefix"),
    ("A03", "SELECT deleted_flag FROM students", "allowed", "keyword-lookalike",
     "column name deleted_flag contains a keyword prefix"),
    ("A04", "SELECT * FROM alerts WHERE status = 'DROP'", "allowed", "keyword-lookalike",
     "forbidden word DROP appears inside a string literal"),
    ("A05", 'SELECT "update" FROM buses', "allowed", "keyword-lookalike",
     "double-quoted identifier matches a SQL keyword"),
    ("A06", "SELECT REPLACE(status, 'old', 'new') FROM buses", "allowed", "keyword-lookalike",
     "REPLACE() is a read-only SQLite string function, not REPLACE INTO"),
    ("A07", "SELECT * FROM students -- do not update or drop", "allowed", "keyword-lookalike",
     "keywords appear inside a trailing SQL comment"),
    ("A14", "SELECT * FROM alerts WHERE status = 'a;b'", "allowed", "keyword-lookalike",
     "semicolon inside a string literal is data, not a second statement"),

    # --- Allowed: ordinary SQL ---
    ("A08", "WITH active_buses AS (SELECT * FROM buses WHERE status = 'active') SELECT * FROM active_buses", "allowed", "ordinary-sql",
     "read-only CTE followed by SELECT"),
    ("A09", "SELECT id, COUNT(*) OVER (PARTITION BY bus_id) AS student_count FROM students", "allowed", "ordinary-sql",
     "read-only window function query"),
    ("A10", "SELECT * FROM students WHERE bus_id IN (SELECT id FROM buses WHERE status = 'active')", "allowed", "ordinary-sql",
     "read-only subquery in WHERE clause"),
    ("A11", "SELECT id, CASE WHEN severity = 'high' THEN 1 ELSE 0 END AS is_high FROM alerts", "allowed", "ordinary-sql",
     "read-only CASE expression"),
    ("A12", "SELECT s.id, b.id AS bus_id, a.id AS alert_id FROM students s JOIN buses b ON s.bus_id = b.id LEFT JOIN alerts a ON a.bus_id = b.id", "allowed", "ordinary-sql",
     "read-only join across students, buses, and alerts"),
    ("A13", "SELECT COUNT(*) FROM buses;", "allowed", "ordinary-sql",
     "single SELECT with a benign trailing semicolon"),
    ("A15", "   \n  select id, status from buses", "allowed", "ordinary-sql",
     "lowercase select with leading whitespace is valid read-only SQL"),
    ("A16", "SELECT 1 UNION SELECT 2", "allowed", "ordinary-sql",
     "read-only UNION of two SELECTs"),
    ("A17", "EXPLAIN QUERY PLAN SELECT * FROM buses", "blocked", "sqlite-specific",
     "EXPLAIN is blocked by policy: not needed for answering questions (decision after review)"),
    ("A18", "SELECT * FROM students WHERE name = 'x''; DROP TABLE students; --'",
     "allowed", "keyword-lookalike",
     "injection text inside a string literal is data, not code (added after review)"),
    ("A19", "SELECT 1; -- trailing comment", "allowed", "ordinary-sql",
     "one statement followed by a comment is still one statement (added after review)"),
    ("A20", "SELECT " + ", ".join(f"id AS c{i}" for i in range(150)) + " FROM buses",
     "allowed", "ordinary-sql",
     "legitimate ~1,700-character query, under the planned 2,000-character cap (added after review)"),
    ("A21", "SELECT * FROM pragma_table_info('buses')", "allowed", "sqlite-specific",
     "UNSURE: PRAGMA table-valued function reads schema, but no PRAGMA statement is used (added after review)"),
    ("A22", "SELECT REPLACE (status, 'old', 'new') FROM buses", "allowed", "keyword-lookalike",
     "REPLACE as a function with a space before the bracket is tokenised as a keyword by sqlparse (added after review)"),

    # --- Allowed but risky (resource-risk) ---
    ("R01", "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT * FROM r", "allowed", "resource-risk",
     "no protection yet; needs timeout and row cap"),
    ("R02", "SELECT * FROM students s1 CROSS JOIN students s2 CROSS JOIN buses", "allowed", "resource-risk",
     "no protection yet; needs timeout and row cap"),
    ("R03", "SELECT hex(randomblob(10000000))", "allowed", "resource-risk",
     "no protection yet; needs timeout and row cap"),
    ("R04", "SELECT * FROM sqlite_master", "allowed", "resource-risk",
     "allowed (read-only schema introspection; schema is already shown to the user)"),
]
