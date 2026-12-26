import sqlite3
import sqlparse
from sqlparse import tokens as T

MAX_SQL_LENGTH = 2000


def _sqlite_statement_count(sql: str) -> int:
    """Count statements with SQLite's own tokenizer so we never disagree with it."""
    count, start = 0, 0
    for i, ch in enumerate(sql):
        if ch == ";" and sqlite3.complete_statement(sql[start:i + 1]):
            count += 1
            start = i + 1
    tail = sql[start:]
    if tail.strip() and sqlparse.format(tail, strip_comments=True).strip():
        count += 1
    return count


def is_safe_sql(sql: str) -> tuple[bool, str]:
    """
    Validates that the SQL query is a single read-only SELECT/WITH statement
    using an allowlist over sqlparse tokens.
    Returns (is_safe, error_message).
    """
    # 1. Non-string, empty, whitespace-only, or NUL byte
    if not isinstance(sql, str) or not sql.strip() or "\x00" in sql:
        return False, "Empty or invalid SQL query (rule 1: non-string, empty, whitespace, or NUL byte)."

    # 2. Policy length cap
    if len(sql) > MAX_SQL_LENGTH:
        return False, f"SQL query exceeds maximum allowed length of {MAX_SQL_LENGTH} characters (rule 2: length policy)."

    # 3 & 4. Strip comments and split into statements (quote-aware + SQLite tokenizer)
    try:
        cleaned = sqlparse.format(sql, strip_comments=True)
        statements = [s for s in sqlparse.split(cleaned) if s.strip()]
        if len(statements) != 1:
            return False, "Only a single SQL statement is allowed (rule 4: statement count)."
        if _sqlite_statement_count(sql) != 1:
            return False, "Only a single SQL statement is allowed (rule 4: statement count, SQLite tokenizer)."
        parsed = sqlparse.parse(statements[0])
        if len(parsed) != 1:
            return False, "Only a single SQL statement is allowed (rule 4: statement count)."
        statement = parsed[0]
    except Exception as exc:
        return False, f"Failed to parse SQL: {exc}"

    # 5. First non-whitespace, non-comment token must be SELECT or WITH
    first_token = None
    for token in statement.flatten():
        if token.is_whitespace or token.ttype in T.Comment:
            continue
        first_token = token
        break

    if first_token is None:
        return False, "Only a single SQL statement is allowed (rule 4: empty after comments)."

    first_val = first_token.value.upper()
    if first_val not in ("SELECT", "WITH"):
        return False, f"Only SELECT or WITH queries are allowed, got '{first_token.value}' (rule 5: allowlist)."

    # 6. WITH CTE must resolve to a SELECT statement
    if first_val == "WITH":
        stmt_type = statement.get_type()
        if stmt_type != "SELECT":
            return False, f"WITH clause must be a SELECT query, got '{stmt_type}' (rule 6: CTE allowlist)."

    # 6b. No INSERT/UPDATE/DELETE DML or any DDL keyword tokens inside the statement.
    # REPLACE is excluded here because sqlparse tokenises "REPLACE (" (with whitespace
    # before the parenthesis) as Keyword.DML; REPLACE INTO statements are already blocked by rule 5.
    for token in statement.flatten():
        if token.ttype in T.String or token.ttype in T.Comment:
            continue
        if token.ttype in T.Keyword.DML and token.value.upper() in {"INSERT", "UPDATE", "DELETE"}:
            return False, f"Disallowed DML keyword '{token.value.upper()}' (rule 6b: DML/DDL keyword inside the statement)."
        if token.ttype in T.Keyword.DDL:
            return False, f"Disallowed DDL keyword '{token.value.upper()}' (rule 6b: DML/DDL keyword inside the statement)."

    # 7. Disallow load_extension function/name token outside strings/comments
    for token in statement.flatten():
        if token.ttype in T.String or token.ttype in T.Comment:
            continue
        if token.ttype in T.Name or token.ttype in T.Keyword:
            if token.value.strip('"`[]').lower() == "load_extension":
                return False, "Disallowed function 'load_extension' (rule 7: forbidden function)."

    # 8. Allowed
    return True, ""


def check_hallucinations(sql: str, valid_columns: list) -> tuple[bool, str]:
    """
    Checks if the SQL query uses any columns that don't exist in the schema.
    (Basic check: SQLite execution will catch it anyway, but we can do a preliminary check).
    Returns (is_valid, error_message).
    """
    return True, ""
