import json
import sqlite3
from types import SimpleNamespace

import httpx
import pandas as pd
import pytest
from google.genai import errors as genai_errors

import askql_engine.llm_client as llm_mod
from askql_engine.data_loader import dataframes_to_sqlite, prepare_connection
from askql_engine.llm_client import LLMClient


def _make_response(payload, prompt_tok=None, cand_tok=None, thought_tok=None):
    usage = None
    if prompt_tok is not None or cand_tok is not None or thought_tok is not None:
        usage = SimpleNamespace(
            prompt_token_count=prompt_tok,
            candidates_token_count=cand_tok,
            thoughts_token_count=thought_tok,
        )
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return SimpleNamespace(text=text, usage_metadata=usage)


def _install_fake_client(monkeypatch, responses=None, exc_to_raise=None):
    captured_kwargs = {}
    recorded_prompts = []
    queue = list(responses or [])

    class _FakeModels:
        def generate_content(self, **kwargs):
            recorded_prompts.append(kwargs.get("contents"))
            if exc_to_raise is not None:
                raise exc_to_raise
            if not queue:
                raise AssertionError("No more fake responses queued")
            nxt = queue.pop(0)
            if isinstance(nxt, Exception):
                raise nxt
            return nxt

    class _FakeClient:
        def __init__(self, **kwargs):
            captured_kwargs.update(kwargs)
            self.models = _FakeModels()

    monkeypatch.setattr("askql_engine.llm_client.genai.Client", _FakeClient)
    return captured_kwargs, recorded_prompts


def _make_test_conn():
    df = pd.DataFrame({"id": [1, 2, 3], "val": [10, 20, 30]})
    conn = dataframes_to_sqlite({"data_table": df})
    schema = prepare_connection(conn)
    return conn, schema


def test_execute_with_retry_handles_timeout_cleanly(monkeypatch):
    monkeypatch.delenv("ASKQL_TIMEOUT_S", raising=False)
    monkeypatch.delenv("ASKQL_MAX_ATTEMPTS", raising=False)
    captured, _ = _install_fake_client(monkeypatch, exc_to_raise=httpx.ReadTimeout("request timed out"))

    conn = sqlite3.connect(":memory:")
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash")
        result_df, llm_response, error_msg = client.execute_with_retry(
            conn, "Table Name: data_table", "", "How many rows?"
        )
    finally:
        conn.close()

    assert result_df is None
    assert llm_response is None
    assert error_msg == "The AI service took too long to respond. Please try again."
    assert captured["http_options"].timeout == 30_000
    assert captured["http_options"].retry_options.attempts == 2
    assert client.last_stats["error_kind"] == "api"
    assert client.last_stats["attempts"] == 1


def test_client_uses_configured_timeout_and_attempts(monkeypatch):
    monkeypatch.setenv("ASKQL_TIMEOUT_S", "5")
    monkeypatch.setenv("ASKQL_MAX_ATTEMPTS", "4")
    captured, _ = _install_fake_client(monkeypatch)

    LLMClient("dummy-key", model_name="gemini-3.8-flash")
    assert captured["http_options"].timeout == 5_000
    assert captured["http_options"].retry_options.attempts == 4


def test_client_falls_back_to_defaults_on_invalid_env(monkeypatch):
    monkeypatch.setenv("ASKQL_TIMEOUT_S", "not-a-number")
    monkeypatch.setenv("ASKQL_MAX_ATTEMPTS", "0")
    captured, _ = _install_fake_client(monkeypatch)

    LLMClient("dummy-key", model_name="gemini-3.8-flash")
    assert captured["http_options"].timeout == 30_000
    assert captured["http_options"].retry_options.attempts == 2


def test_invalid_mode_raises_value_error():
    with pytest.raises(ValueError):
        LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="unknown")


def test_eval_mode_ignores_low_confidence_and_runs_sql(monkeypatch):
    resp = _make_response({"confidence": "LOW", "clarification_question": "Which?", "sql": "SELECT COUNT(*) AS n FROM data_table"})
    _install_fake_client(monkeypatch, responses=[resp])
    conn, schema = _make_test_conn()
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
        df, llm_resp, err = client.execute_with_retry(conn, schema, "", "Count rows")
    finally:
        conn.close()

    assert err is None
    assert df.iloc[0]["n"] == 3
    assert client.last_stats["mode"] == "eval"
    assert client.last_stats["error_kind"] is None


def test_app_mode_stops_on_low_confidence(monkeypatch):
    resp = _make_response({"confidence": "LOW", "clarification_question": "Which?", "sql": "SELECT 1"})
    _install_fake_client(monkeypatch, responses=[resp])
    conn, schema = _make_test_conn()
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="app")
        df, llm_resp, err = client.execute_with_retry(conn, schema, "", "Ambiguous")
    finally:
        conn.close()

    assert df is None
    assert err is None
    assert llm_resp["confidence"] == "LOW"
    assert client.last_stats["error_kind"] is None


def test_retry_includes_previous_sql_and_resets_error_kind_on_success(monkeypatch):
    bad_resp = _make_response({"sql": "SELECT missing_col FROM data_table"}, prompt_tok=10, cand_tok=5, thought_tok=2)
    good_resp = _make_response({"sql": "SELECT COUNT(*) AS cnt FROM data_table"}, prompt_tok=15, cand_tok=6, thought_tok=3)
    _, prompts = _install_fake_client(monkeypatch, responses=[bad_resp, good_resp])
    conn, schema = _make_test_conn()
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
        df, llm_resp, err = client.execute_with_retry(conn, schema, "", "Count rows", max_retries=2)
    finally:
        conn.close()

    assert err is None
    assert df.iloc[0]["cnt"] == 3
    assert len(prompts) == 2
    assert "### PREVIOUS SQL\nSELECT missing_col FROM data_table" in prompts[1]
    assert client.last_stats["error_kind"] is None
    assert client.last_stats["attempts"] == 2
    assert client.last_stats["sql_retries"] == 1
    assert client.last_stats["final_sql"] == "SELECT COUNT(*) AS cnt FROM data_table"
    assert client.last_stats["prompt_tokens"] == 25
    assert client.last_stats["output_tokens"] == 11
    assert client.last_stats["thought_tokens"] == 5


def test_max_retries_zero_makes_single_call_and_records_sql_error(monkeypatch):
    bad_resp = _make_response({"sql": "SELECT missing_col FROM data_table"})
    _, prompts = _install_fake_client(monkeypatch, responses=[bad_resp])
    conn, schema = _make_test_conn()
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
        df, _, err = client.execute_with_retry(conn, schema, "", "Bad query", max_retries=0)
    finally:
        conn.close()

    assert df is None
    assert err is not None
    assert len(prompts) == 1
    assert client.last_stats["attempts"] == 1
    assert client.last_stats["sql_retries"] == 0
    assert client.last_stats["error_kind"] == "sql"


def test_validator_block_sets_error_kind_validator(monkeypatch):
    resp = _make_response({"sql": "DROP TABLE data_table"})
    _install_fake_client(monkeypatch, responses=[resp])
    conn, schema = _make_test_conn()
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
        df, _, err = client.execute_with_retry(conn, schema, "", "Drop it")
    finally:
        conn.close()

    assert df is None
    assert "SQL Safety Violation" in err
    assert client.last_stats["error_kind"] == "validator"


def test_non_dict_json_reply_sets_error_kind_json(monkeypatch):
    resp = _make_response(["SELECT 1"])
    _install_fake_client(monkeypatch, responses=[resp])
    conn, schema = _make_test_conn()
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
        df, llm_resp, err = client.execute_with_retry(conn, schema, "", "List reply")
    finally:
        conn.close()

    assert df is None
    assert llm_resp is None
    assert err == "Received an invalid JSON response from the AI model. Please try again."
    assert client.last_stats["error_kind"] == "json"
    assert client.last_stats["raw_reply"] == '["SELECT 1"]'


def test_response_schema_configured_for_eval_and_app(monkeypatch):
    _install_fake_client(monkeypatch)
    eval_client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
    app_client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="app")

    assert eval_client.config.response_schema.required == ["sql"]
    assert len(app_client.config.response_schema.properties) == 8


def test_invalid_json_truncates_raw_reply_to_2000_chars(monkeypatch):
    bad_text = "{" + ("x" * 2500)
    resp = _make_response(bad_text)
    _install_fake_client(monkeypatch, responses=[resp])
    conn, schema = _make_test_conn()
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
        df, _, err = client.execute_with_retry(conn, schema, "", "Bad json")
    finally:
        conn.close()

    assert df is None
    assert err is not None
    assert client.last_stats["error_kind"] == "json"
    assert len(client.last_stats["raw_reply"]) == 2000


def test_throttle_enforces_spacing_and_excludes_wait_from_latency(monkeypatch):
    monkeypatch.setenv("ASKQL_MIN_CALL_INTERVAL_S", "2.0")
    now = [100.0]
    sleeps = []

    def fake_clock():
        return now[0]

    def fake_sleep(dt):
        sleeps.append(dt)
        now[0] += dt

    monkeypatch.setattr(llm_mod, "_LAST_CALL_TS", None)
    monkeypatch.setattr(llm_mod, "_throttle_clock", fake_clock)
    monkeypatch.setattr(llm_mod, "_throttle_sleep", fake_sleep)

    r1 = _make_response({"sql": "SELECT COUNT(*) AS n FROM data_table"})
    r2 = _make_response({"sql": "SELECT COUNT(*) AS n FROM data_table"})
    _install_fake_client(monkeypatch, responses=[r1, r2])
    conn, schema = _make_test_conn()
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
        client.execute_with_retry(conn, schema, "", "q1", max_retries=0)
        assert sleeps == []
        client.execute_with_retry(conn, schema, "", "q2", max_retries=0)
        assert sleeps == [2.0]
        assert client.last_stats["latency_s"] < 1.0
    finally:
        conn.close()


def test_throttle_default_off_and_invalid_ignored(monkeypatch):
    monkeypatch.delenv("ASKQL_MIN_CALL_INTERVAL_S", raising=False)
    assert llm_mod._parse_min_call_interval_s() == 0.0
    monkeypatch.setenv("ASKQL_MIN_CALL_INTERVAL_S", "bad-val")
    assert llm_mod._parse_min_call_interval_s() == 0.0


def test_api_status_429_recorded_in_last_stats(monkeypatch):
    monkeypatch.delenv("ASKQL_MIN_CALL_INTERVAL_S", raising=False)
    exc = genai_errors.APIError(429, {"error": {"message": "rate limit"}}, None)
    _install_fake_client(monkeypatch, exc_to_raise=exc)
    conn = sqlite3.connect(":memory:")
    try:
        client = LLMClient("dummy-key", model_name="gemini-3.8-flash", mode="eval")
        df, _, err = client.execute_with_retry(conn, "Table: t", "", "q", max_retries=0)
    finally:
        conn.close()

    assert df is None
    assert "quota" in err.lower()
    assert client.last_stats["error_kind"] == "api"
    assert client.last_stats["api_status"] == 429
