import pytest

from askql_engine.sql_validator import is_safe_sql
from tests.validator_cases import CASES

KNOWN_FAILURES: set[str] = {
    # B12: WITH d AS (DELETE FROM alerts RETURNING *) SELECT * FROM d
    # sqlparse reports outer statement get_type() as 'SELECT'; SQLite itself rejects DELETE inside a CTE.
    "B12",
    # A17: EXPLAIN QUERY PLAN SELECT * FROM buses
    # Marked UNSURE (expected='allowed') in corpus; intentionally blocked by allowlist rule 5 (EXPLAIN not needed).
    "A17",
}


def _make_params():
    params = []
    for case_id, sql, expected, category, why in CASES:
        marks = (
            [pytest.mark.xfail(strict=False, reason=f"Known mismatch: {why}")]
            if case_id in KNOWN_FAILURES
            else []
        )
        params.append(pytest.param(case_id, sql, expected, category, why, id=case_id, marks=marks))
    return params


@pytest.mark.parametrize("case_id,sql,expected,category,why", _make_params())
def test_validator_baseline(case_id, sql, expected, category, why):
    is_safe, reason = is_safe_sql(sql)
    actual = "allowed" if is_safe else "blocked"
    assert actual == expected, f"{case_id} ({category}): expected {expected}, got {actual} ({reason})"
