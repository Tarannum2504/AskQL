import os
import pytest

import askql_engine.llm_client as llm_mod

_ENV_KEYS = (
    "ASKQL_MIN_CALL_INTERVAL_S",
    "ASKQL_QUERY_TIMEOUT_S",
    "ASKQL_MAX_ROWS",
    "ASKQL_TIMEOUT_S",
    "ASKQL_MAX_ATTEMPTS",
)


@pytest.fixture(autouse=True)
def _reset_llm_throttle_and_env(monkeypatch):
    saved = {k: os.environ.get(k) for k in _ENV_KEYS}
    recorded_waits: list[float] = []
    monkeypatch.setattr(llm_mod, "_LAST_CALL_TS", None)
    monkeypatch.setattr(llm_mod, "_throttle_sleep", recorded_waits.append)
    try:
        yield recorded_waits
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
