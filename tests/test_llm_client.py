import sqlite3
import httpx

from askql_engine.llm_client import LLMClient


def _install_fake_client(monkeypatch, exc_to_raise=None):
    captured_kwargs = {}

    class _FakeModels:
        def generate_content(self, **kwargs):
            if exc_to_raise is not None:
                raise exc_to_raise
            raise AssertionError("generate_content should not be called in this test")

    class _FakeClient:
        def __init__(self, **kwargs):
            captured_kwargs.update(kwargs)
            self.models = _FakeModels()

    monkeypatch.setattr("askql_engine.llm_client.genai.Client", _FakeClient)
    return captured_kwargs


def test_execute_with_retry_handles_timeout_cleanly(monkeypatch):
    monkeypatch.delenv("ASKQL_TIMEOUT_S", raising=False)
    monkeypatch.delenv("ASKQL_MAX_ATTEMPTS", raising=False)
    captured = _install_fake_client(monkeypatch, exc_to_raise=httpx.ReadTimeout("request timed out"))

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


def test_client_uses_configured_timeout_and_attempts(monkeypatch):
    monkeypatch.setenv("ASKQL_TIMEOUT_S", "5")
    monkeypatch.setenv("ASKQL_MAX_ATTEMPTS", "4")
    captured = _install_fake_client(monkeypatch)

    LLMClient("dummy-key", model_name="gemini-3.8-flash")
    assert captured["http_options"].timeout == 5_000
    assert captured["http_options"].retry_options.attempts == 4


def test_client_falls_back_to_defaults_on_invalid_env(monkeypatch):
    monkeypatch.setenv("ASKQL_TIMEOUT_S", "not-a-number")
    monkeypatch.setenv("ASKQL_MAX_ATTEMPTS", "0")
    captured = _install_fake_client(monkeypatch)

    LLMClient("dummy-key", model_name="gemini-3.8-flash")
    assert captured["http_options"].timeout == 30_000
    assert captured["http_options"].retry_options.attempts == 2
