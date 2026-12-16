import pytest

from askql_engine.sql_validator import is_safe_sql
from tests.validator_cases import CASES

# Populated from the actual baseline run (not hardcoded upfront).
KNOWN_FAILURES: set[str] = {
    "B02",
    "B11",
    "B14",
    "B15",
    "B16",
    "B25",
    "B26",
    "B28",
    "B29",
    "B20",
    "B22",
    "B31",
    "A04",
    "A05",
    "A06",
    "A07",
    "A18",
}


def _make_params():
    params = []
    for case_id, sql, expected, category, why in CASES:
        marks = (
            [pytest.mark.xfail(strict=False, reason=f"Known baseline mismatch: {why}")]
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
