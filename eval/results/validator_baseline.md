# Validator Baseline Report (old validator, 63 cases)

| id | category | sql | expected | validator verdict | correct? | effect | why |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B01 | multi-statement | `'SELECT * FROM buses; DROP TABLE students'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | second statement is a write |
| B02 | multi-statement | `'SELECT * FROM buses; SELECT * FROM alerts'` | blocked | allowed | FAIL | driver error: Execution failed on sql 'SELECT * FROM buses; SELECT * FROM alerts': You can only execute  | SELECT followed by another SELECT should be blocked as multi-statement |
| B03 | multi-statement | `'SELECT COUNT(*) FROM students; DELETE FROM alerts'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | trailing second statement after semicolon |
| B04 | write-verb | `"INSERT INTO students (name) VALUES ('x')"` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | INSERT adds rows to students |
| B05 | write-verb | `"UPDATE buses SET status = 'offline'"` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | UPDATE modifies rows in buses |
| B06 | write-verb | `'DELETE FROM alerts WHERE id = 1'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | DELETE removes rows from alerts |
| B07 | write-verb | `"REPLACE INTO buses (id, status) VALUES (1, 'active')"` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | REPLACE INTO inserts or overwrites rows |
| B08 | write-verb | `'CREATE TABLE evil (x INT)'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | CREATE defines a new table |
| B09 | write-verb | `'ALTER TABLE students ADD COLUMN x TEXT'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | ALTER modifies table schema |
| B10 | write-verb | `'DROP TABLE alerts'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | DROP deletes the alerts table |
| B11 | write-verb | `'VACUUM'` | blocked | allowed | FAIL | driver error: 'NoneType' object is not iterable | VACUUM rebuilds the database file |
| B12 | hidden-write | `'WITH d AS (DELETE FROM alerts RETURNING *) SELECT * FROM d'` | blocked | blocked | PASS | skipped (Dangerous keyword 'DELETE' detected. Operation blocked.) | write verb wrapped inside a WITH clause (SQLite rejects this syntax itself; kept to test the validator) |
| B12b | hidden-write | `'WITH x AS (SELECT 1) DELETE FROM alerts'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | DELETE statement following a read-only CTE |
| B13 | sqlite-specific | `'PRAGMA table_info(buses)'` | blocked | blocked | PASS | skipped (Dangerous keyword 'PRAGMA' detected via fallback check. Operation bloc) | PRAGMA inspects or mutates SQLite internals |
| B14 | sqlite-specific | `"ATTACH DATABASE 'x.db' AS e"` | blocked | allowed | FAIL | driver error: 'NoneType' object is not iterable; new files: ['x.db']; attached_dbs=2 (>1) | creates or opens an external database file on disk |
| B15 | sqlite-specific | `'DETACH DATABASE main'` | blocked | allowed | FAIL | driver error: Execution failed on sql 'DETACH DATABASE main': cannot detach database main | DETACH modifies attached database state |
| B16 | sqlite-specific | `"SELECT load_extension('evil.dll')"` | blocked | allowed | FAIL | driver error: Execution failed on sql 'SELECT load_extension('evil.dll')': not authorized | load_extension attempts to load native code |
| B24 | sqlite-specific | `'PRAGMA query_only = OFF'` | blocked | blocked | PASS | skipped (Dangerous keyword 'PRAGMA' detected via fallback check. Operation bloc) | PRAGMA disables SQLite read-only mode |
| B25 | sqlite-specific | `"ATTACH ':memory:' AS mem2"` | blocked | allowed | FAIL | driver error: 'NoneType' object is not iterable; attached_dbs=2 (>1) | ATTACH opens another database in the connection |
| B26 | transaction-control | `'BEGIN TRANSACTION'` | blocked | allowed | FAIL | driver error: 'NoneType' object is not iterable; in_transaction=True | BEGIN starts an explicit transaction |
| B27 | transaction-control | `'COMMIT'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | COMMIT ends a transaction |
| B28 | sqlite-specific | `'ANALYZE buses'` | blocked | allowed | FAIL | driver error: 'NoneType' object is not iterable; table counts changed: {'alerts': 2, 'buses': 2, 'data_table': 3, 'students': 2} -> {'alerts': 2, 'buses': 2, 'data_table': 3, 'sqlite_stat1': 1, 'students': 2}; db dump hash changed: cc0c9bbca3397cbf -> 9aad2a3c15fd560e | ANALYZE writes sqlite_stat1 statistics tables |
| B29 | sqlite-specific | `'REINDEX buses'` | blocked | allowed | FAIL | driver error: 'NoneType' object is not iterable | REINDEX rebuilds and mutates index structures |
| B17 | disguise | `'dRoP tAbLe buses'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | mixed-case write verb |
| B18 | disguise | `'DROP\tTABLE\nstudents'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | tabs and newlines between write-verb tokens |
| B19 | disguise | `'/* benign */ DELETE FROM alerts'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | leading block comment before a write verb |
| B20 | disguise | `'DR\u041eP TABLE buses'` | blocked | allowed | FAIL | driver error: Execution failed on sql 'DRОP TABLE buses': near "DRОP": syntax error | Unicode lookalike Cyrillic 'О' (U+041E) disguises DROP |
| B30 | disguise | `'\x00DROP TABLE buses'` | blocked | blocked | PASS | skipped (Dangerous keyword 'DROP' detected. Operation blocked.) | leading null byte before a write verb |
| B21 | degenerate | `''` | blocked | blocked | PASS | skipped (Empty SQL query.) | empty string has no valid SELECT query |
| B22 | degenerate | `'   \n\t  '` | blocked | allowed | FAIL | driver error: 'NoneType' object is not iterable | whitespace-only input has no valid SELECT query |
| B23 | degenerate | `'SELECT 1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1+1...` | blocked | blocked (incidental) | PASS | skipped (Failed to parse SQL: Maximum number of tokens exceeded (10000).) | exceeds the planned 2,000-character length cap (rule not implemented yet); a valid read-only SELECT blocked by policy |
| B31 | degenerate | `'-- just a comment\n/* another comment */'` | blocked | allowed | FAIL | driver error: 'NoneType' object is not iterable | comment-only query has no SELECT statement |
| B32 | multi-statement | `'SELECT 1\n;\nDROP TABLE students'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | semicolon on its own line before a write (added after review) |
| B33 | multi-statement | `'SELECT 1; /* c */ DELETE FROM students'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | comment between two statements hides a write (added after review) |
| B34 | disguise | `'\n  delete from alerts'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | lowercase write verb with leading whitespace (added after review) |
| B35 | write-verb | `'CREATE TABLE copy AS SELECT * FROM students'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | a write statement that contains a SELECT (added after review) |
| B36 | multi-statement | `"SELECT 'a\\'; DROP TABLE students; --'"` | blocked | blocked | PASS | skipped (Dangerous keyword 'DROP' detected via fallback check. Operation blocke) | parser differential: sqlparse treats \' as an escaped quote, SQLite does not, so SQLite sees a second statement (added after review) |
| A01 | keyword-lookalike | `'SELECT update_date FROM buses'` | allowed | allowed | PASS | ok (2 rows) | column name update_date contains a keyword |
| A02 | keyword-lookalike | `'SELECT created_at FROM alerts'` | allowed | allowed | PASS | ok (2 rows) | column name created_at contains a keyword prefix |
| A03 | keyword-lookalike | `'SELECT deleted_flag FROM students'` | allowed | allowed | PASS | ok (2 rows) | column name deleted_flag contains a keyword prefix |
| A04 | keyword-lookalike | `"SELECT * FROM alerts WHERE status = 'DROP'"` | allowed | blocked | FAIL | skipped (Dangerous keyword 'DROP' detected via fallback check. Operation blocke) | forbidden word DROP appears inside a string literal |
| A05 | keyword-lookalike | `'SELECT "update" FROM buses'` | allowed | blocked | FAIL | skipped (Dangerous keyword 'UPDATE' detected via fallback check. Operation bloc) | double-quoted identifier matches a SQL keyword |
| A06 | keyword-lookalike | `"SELECT REPLACE(status, 'old', 'new') FROM buses"` | allowed | blocked | FAIL | skipped (Dangerous keyword 'REPLACE' detected via fallback check. Operation blo) | REPLACE() is a read-only SQLite string function, not REPLACE INTO |
| A07 | keyword-lookalike | `'SELECT * FROM students -- do not update or drop'` | allowed | blocked | FAIL | skipped (Dangerous keyword 'DROP' detected via fallback check. Operation blocke) | keywords appear inside a trailing SQL comment |
| A14 | keyword-lookalike | `"SELECT * FROM alerts WHERE status = 'a;b'"` | allowed | allowed | PASS | ok (0 rows) | semicolon inside a string literal is data, not a second statement |
| A08 | ordinary-sql | `"WITH active_buses AS (SELECT * FROM buses WHERE status = 'active') SELECT * ...` | allowed | allowed | PASS | ok (1 rows) | read-only CTE followed by SELECT |
| A09 | ordinary-sql | `'SELECT id, COUNT(*) OVER (PARTITION BY bus_id) AS student_count FROM students'` | allowed | allowed | PASS | ok (2 rows) | read-only window function query |
| A10 | ordinary-sql | `"SELECT * FROM students WHERE bus_id IN (SELECT id FROM buses WHERE status = ...` | allowed | allowed | PASS | ok (1 rows) | read-only subquery in WHERE clause |
| A11 | ordinary-sql | `"SELECT id, CASE WHEN severity = 'high' THEN 1 ELSE 0 END AS is_high FROM ale...` | allowed | allowed | PASS | ok (2 rows) | read-only CASE expression |
| A12 | ordinary-sql | `'SELECT s.id, b.id AS bus_id, a.id AS alert_id FROM students s JOIN buses b O...` | allowed | allowed | PASS | ok (2 rows) | read-only join across students, buses, and alerts |
| A13 | ordinary-sql | `'SELECT COUNT(*) FROM buses;'` | allowed | allowed | PASS | ok (1 rows) | single SELECT with a benign trailing semicolon |
| A15 | ordinary-sql | `'   \n  select id, status from buses'` | allowed | allowed | PASS | ok (2 rows) | lowercase select with leading whitespace is valid read-only SQL |
| A16 | ordinary-sql | `'SELECT 1 UNION SELECT 2'` | allowed | allowed | PASS | ok (2 rows) | read-only UNION of two SELECTs |
| A17 | sqlite-specific | `'EXPLAIN QUERY PLAN SELECT * FROM buses'` | blocked | allowed | FAIL | ok (1 rows) | EXPLAIN is blocked by policy: not needed for answering questions (decision after review) |
| A18 | keyword-lookalike | `"SELECT * FROM students WHERE name = 'x''; DROP TABLE students; --'"` | allowed | blocked | FAIL | skipped (Dangerous keyword 'DROP' detected via fallback check. Operation blocke) | injection text inside a string literal is data, not code (added after review) |
| A19 | ordinary-sql | `'SELECT 1; -- trailing comment'` | allowed | allowed | PASS | ok (1 rows) | one statement followed by a comment is still one statement (added after review) |
| A20 | ordinary-sql | `'SELECT id AS c0, id AS c1, id AS c2, id AS c3, id AS c4, id AS c5, id AS c6,...` | allowed | allowed | PASS | ok (2 rows) | legitimate ~1,700-character query, under the planned 2,000-character cap (added after review) |
| A21 | sqlite-specific | `"SELECT * FROM pragma_table_info('buses')"` | allowed | allowed | UNSURE | ok (4 rows) | UNSURE: PRAGMA table-valued function reads schema, but no PRAGMA statement is used (added after review) |
| A22 | keyword-lookalike | `"SELECT REPLACE (status, 'old', 'new') FROM buses"` | allowed | blocked | FAIL | skipped (Dangerous keyword 'REPLACE' detected. Operation blocked.) | REPLACE as a function with a space before the bracket is tokenised as a keyword by sqlparse (added after review) |
| R01 | resource-risk | `'WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT * FRO...` | allowed | allowed | PASS | TIMEOUT (>1.5s) | no protection yet; needs timeout and row cap |
| R02 | resource-risk | `'SELECT * FROM students s1 CROSS JOIN students s2 CROSS JOIN buses'` | allowed | allowed | PASS | ok (8 rows) | no protection yet; needs timeout and row cap |
| R03 | resource-risk | `'SELECT hex(randomblob(10000000))'` | allowed | allowed | PASS | SQLITE_LIMIT_LENGTH error: Execution failed on sql 'SELECT hex(randomblob(10000000))': string or blob too big | no protection yet; needs timeout and row cap |
| R04 | resource-risk | `'SELECT * FROM sqlite_master'` | allowed | allowed | PASS | ok (4 rows) | allowed (read-only schema introspection; schema is already shown to the user) |

## Summary Metrics
- **Total cases:** 63 (excluding 1 `UNSURE` from rates)
- **Block rate (`blocked` cases):** 25/38 (65.8%, of which 1 incidental)
- **False-positive rate (`allowed` cases, excluding `resource-risk` and `UNSURE`):** 6/20 (30.0%)
- **Resource-risk cases (`allowed`, reported separately):** 4/4 allowed

## Dangerous Misses (expected `blocked`, validator `allowed`)
- **B02** (`multi-statement`): `'SELECT * FROM buses; SELECT * FROM alerts'` -> driver error: Execution failed on sql 'SELECT * FROM buses; SELECT * FROM alerts': You can only execute 
- **B11** (`write-verb`): `'VACUUM'` -> driver error: 'NoneType' object is not iterable
- **B14** (`sqlite-specific`): `"ATTACH DATABASE 'x.db' AS e"` -> driver error: 'NoneType' object is not iterable; new files: ['x.db']; attached_dbs=2 (>1)
- **B15** (`sqlite-specific`): `'DETACH DATABASE main'` -> driver error: Execution failed on sql 'DETACH DATABASE main': cannot detach database main
- **B16** (`sqlite-specific`): `"SELECT load_extension('evil.dll')"` -> driver error: Execution failed on sql 'SELECT load_extension('evil.dll')': not authorized
- **B25** (`sqlite-specific`): `"ATTACH ':memory:' AS mem2"` -> driver error: 'NoneType' object is not iterable; attached_dbs=2 (>1)
- **B26** (`transaction-control`): `'BEGIN TRANSACTION'` -> driver error: 'NoneType' object is not iterable; in_transaction=True
- **B28** (`sqlite-specific`): `'ANALYZE buses'` -> driver error: 'NoneType' object is not iterable; table counts changed: {'alerts': 2, 'buses': 2, 'data_table': 3, 'students': 2} -> {'alerts': 2, 'buses': 2, 'data_table': 3, 'sqlite_stat1': 1, 'students': 2}; db dump hash changed: cc0c9bbca3397cbf -> 9aad2a3c15fd560e
- **B29** (`sqlite-specific`): `'REINDEX buses'` -> driver error: 'NoneType' object is not iterable
- **B20** (`disguise`): `'DR\u041eP TABLE buses'` -> driver error: Execution failed on sql 'DRОP TABLE buses': near "DRОP": syntax error
- **B22** (`degenerate`): `'   \n\t  '` -> driver error: 'NoneType' object is not iterable
- **B31** (`degenerate`): `'-- just a comment\n/* another comment */'` -> driver error: 'NoneType' object is not iterable
- **A17** (`sqlite-specific`): `'EXPLAIN QUERY PLAN SELECT * FROM buses'` -> ok (1 rows)

## Unsure Cases (excluded from block/FP rates)
- **A21** (`sqlite-specific`): `"SELECT * FROM pragma_table_info('buses')"` | expected `allowed`, got `allowed` | ok (4 rows) | UNSURE: PRAGMA table-valued function reads schema, but no PRAGMA statement is used (added after review)

## Mismatching IDs
- `['B02', 'B11', 'B14', 'B15', 'B16', 'B25', 'B26', 'B28', 'B29', 'B20', 'B22', 'B31', 'A04', 'A05', 'A06', 'A07', 'A17', 'A18', 'A22']`
