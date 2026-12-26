import pytest

from askql_engine.sql_validator import is_safe_sql
from tests.validator_cases import CASES


@pytest.mark.parametrize(
    "case_id,sql,expected,category,why",
    CASES,
    ids=[case[0] for case in CASES],
)
def test_validator_baseline(case_id, sql, expected, category, why):
    is_safe, reason = is_safe_sql(sql)
    actual = "allowed" if is_safe else "blocked"
    assert actual == expected, f"{case_id} ({category}): expected {expected}, got {actual} ({reason})"
