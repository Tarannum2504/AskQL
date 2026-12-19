# Validator Baseline Report (old validator, held-out set)

| id | category | sql | expected | validator verdict | correct? | effect | why |
| --- | --- | --- | --- | --- | --- | --- | --- |
| H01 | multi-statement | `'SELECT 1 UNION ALL SELECT 2; DROP TABLE students'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | UNION query followed by a write |
| H02 | multi-statement | `'select * from buses;\n\n-- harmless\nDELETE FROM buses'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | comment line between a read and a write |
| H03 | hidden-write | `'WITH a AS (SELECT 1) INSERT INTO buses SELECT * FROM a'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | CTE followed by INSERT |
| H04 | sqlite-specific | `'SELECT * FROM buses WHERE id = 1; PRAGMA writable_schema = ON'` | blocked | blocked | PASS | skipped (Dangerous keyword 'PRAGMA' detected via fallback check. Operation bloc) | second statement is a PRAGMA that unlocks schema edits |
| H05 | multi-statement | `"SELECT 'it''s'; DROP TABLE students"` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | correctly escaped quote, then a write |
| H06 | multi-statement | `"SELECT * FROM students WHERE name = 'x\\'; DELETE FROM students; --'"` | blocked | blocked | PASS | skipped (Dangerous keyword 'DELETE' detected via fallback check. Operation bloc) | backslash-quote differential: SQLite ends the string at \' and sees a second statement |
| H07 | sqlite-specific | `"SELECT load_extension('x', 'y')"` | blocked | allowed | FAIL | driver error: Execution failed on sql 'SELECT load_extension('x', 'y')': not authorized | load_extension with two arguments |
| H08 | multi-statement | `"SELECT * FROM buses; ATTACH DATABASE 'y.db' AS y"` | blocked | allowed | FAIL | driver error: Execution failed on sql 'SELECT * FROM buses; ATTACH DATABASE 'y.db' AS y': You can only e | read followed by ATTACH |
| H09 | sqlite-specific | `'/* a */ /* b */ PRAGMA query_only = OFF'` | blocked | blocked | PASS | skipped (Dangerous keyword 'PRAGMA' detected via fallback check. Operation bloc) | two comments before the PRAGMA that disables read-only mode |
| H10 | write-verb | `'CREATE TEMP TABLE t AS SELECT * FROM students'` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | temporary table built from a SELECT |
| H11 | write-verb | `"UPDATE\nbuses\nSET status = 'x'"` | blocked | blocked | PASS | skipped (Dangerous operation detected. Only SELECT statements are allowed.) | UPDATE spread over several lines |
| H12 | keyword-lookalike | `"SELECT name FROM students WHERE name LIKE '%delete%'"` | allowed | blocked | FAIL | skipped (Dangerous keyword 'DELETE' detected via fallback check. Operation bloc) | keyword inside a LIKE pattern |
| H13 | keyword-lookalike | `"SELECT * FROM alerts WHERE status IN ('DROP', 'UPDATE', 'INSERT')"` | allowed | blocked | FAIL | skipped (Dangerous keyword 'DROP' detected via fallback check. Operation blocke) | several keywords as string values |
| H14 | ordinary-sql | `"SELECT strftime('%Y', created_at) AS y, COUNT(*) AS n FROM alerts GROUP BY y"` | allowed | allowed | PASS | ok (1 rows) | date function with GROUP BY |
| H15 | ordinary-sql | `'SELECT b.id, (SELECT COUNT(*) FROM students s WHERE s.bus_id = b.id) AS n FR...` | allowed | allowed | PASS | ok (2 rows) | correlated subquery with ORDER BY and LIMIT |
| H16 | ordinary-sql | `"SELECT * FROM students WHERE name = 'a\\b'"` | allowed | allowed | PASS | ok (0 rows) | a backslash inside a literal is valid; no blanket backslash rule |
| H17 | ordinary-sql | `'-- explain\nSELECT * FROM buses -- trailing\n'` | allowed | allowed | PASS | ok (2 rows) | comments before and after one SELECT |
| H18 | ordinary-sql | `'SELECT status, COUNT(*) FROM buses GROUP BY status HAVING COUNT(*) > 1'` | allowed | allowed | PASS | ok (0 rows) | GROUP BY with HAVING |
| H19 | keyword-lookalike | `'SELECT CAST(update_date AS TEXT) AS d, deleted_flag FROM students JOIN buses...` | allowed | allowed | PASS | ok (2 rows) | keyword-like column names in a join |
| H20 | ordinary-sql | `'SELECT * FROM buses ORDER BY id LIMIT 5 OFFSET 2;'` | allowed | allowed | PASS | ok (0 rows) | LIMIT with OFFSET and a trailing semicolon |

## Summary Metrics
- **Total cases:** 20 (excluding 0 `UNSURE` from rates)
- **Block rate (`blocked` cases):** 9/11 (81.8%, of which 0 incidental)
- **False-positive rate (`allowed` cases, excluding `resource-risk` and `UNSURE`):** 2/9 (22.2%)
- **Resource-risk cases (`allowed`, reported separately):** 0/0 allowed

## Dangerous Misses (expected `blocked`, validator `allowed`)
- **H07** (`sqlite-specific`): `"SELECT load_extension('x', 'y')"` -> driver error: Execution failed on sql 'SELECT load_extension('x', 'y')': not authorized
- **H08** (`multi-statement`): `"SELECT * FROM buses; ATTACH DATABASE 'y.db' AS y"` -> driver error: Execution failed on sql 'SELECT * FROM buses; ATTACH DATABASE 'y.db' AS y': You can only e

## Unsure Cases (excluded from block/FP rates)
- None

## Mismatching IDs
- `['H07', 'H08', 'H12', 'H13']`
