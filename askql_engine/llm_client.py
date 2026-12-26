import json
import logging
import math
import os
import re
import sqlite3
import threading
import time
import httpx
import pandas as pd
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from askql_engine.db_guard import run_read_query
from askql_engine.prompt_engine import EVAL_SYSTEM_PROMPT, SYSTEM_PROMPT, build_prompt
from askql_engine.sql_validator import is_safe_sql

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_S = 30.0
DEFAULT_MAX_ATTEMPTS = 2

_THROTTLE_LOCK = threading.Lock()
_LAST_CALL_TS: float | None = None
_throttle_clock = time.monotonic
_throttle_sleep = time.sleep

_EVAL_RESPONSE_SCHEMA = types.Schema(
    type=types.Type.OBJECT,
    properties={"sql": types.Schema(type=types.Type.STRING)},
    required=["sql"],
)

_APP_RESPONSE_SCHEMA = types.Schema(
    type=types.Type.OBJECT,
    properties={
        "confidence": types.Schema(type=types.Type.STRING, enum=["HIGH", "MEDIUM", "LOW"]),
        "clarification_question": types.Schema(type=types.Type.STRING, nullable=True),
        "query_type": types.Schema(type=types.Type.STRING),
        "sql": types.Schema(type=types.Type.STRING, nullable=True),
        "explanation": types.Schema(type=types.Type.STRING, nullable=True),
        "suggested_chart": types.Schema(
            type=types.Type.STRING, enum=["bar", "line", "pie", "scatter", "histogram", "none"]
        ),
        "x_axis": types.Schema(type=types.Type.STRING, nullable=True),
        "y_axis": types.Schema(type=types.Type.STRING, nullable=True),
    },
    required=[
        "confidence",
        "clarification_question",
        "query_type",
        "sql",
        "explanation",
        "suggested_chart",
        "x_axis",
        "y_axis",
    ],
)


def _parse_timeout_ms() -> int:
    raw = os.environ.get("ASKQL_TIMEOUT_S")
    if raw is None or not raw.strip():
        return int(DEFAULT_TIMEOUT_S * 1000)
    try:
        seconds = float(raw)
        if not math.isfinite(seconds) or seconds <= 0:
            raise ValueError("timeout must be positive")
        return max(1, int(seconds * 1000))
    except (ValueError, TypeError, OverflowError):
        logger.warning("Invalid ASKQL_TIMEOUT_S value %r; using default %ss.", raw, DEFAULT_TIMEOUT_S)
        return int(DEFAULT_TIMEOUT_S * 1000)


def _parse_max_attempts() -> int:
    raw = os.environ.get("ASKQL_MAX_ATTEMPTS")
    if raw is None or not raw.strip():
        return DEFAULT_MAX_ATTEMPTS
    try:
        attempts = int(raw)
        if attempts < 1:
            raise ValueError("attempts must be >= 1")
        return attempts
    except (ValueError, TypeError):
        logger.warning("Invalid ASKQL_MAX_ATTEMPTS value %r; using default %s.", raw, DEFAULT_MAX_ATTEMPTS)
        return DEFAULT_MAX_ATTEMPTS


def _parse_min_call_interval_s() -> float:
    raw = os.environ.get("ASKQL_MIN_CALL_INTERVAL_S")
    if raw is None or not raw.strip():
        return 0.0
    try:
        val = float(raw)
        if not math.isfinite(val) or val < 0:
            raise ValueError("interval must be >= 0")
        return val
    except (ValueError, TypeError, OverflowError):
        logger.warning("Invalid ASKQL_MIN_CALL_INTERVAL_S value %r; disabling throttle.", raw)
        return 0.0


def _wait_for_throttle() -> float:
    """Enforces minimum spacing between generate_content calls; returns seconds waited."""
    global _LAST_CALL_TS
    interval = _parse_min_call_interval_s()
    with _THROTTLE_LOCK:
        now = _throttle_clock()
        waited = 0.0
        if interval > 0 and _LAST_CALL_TS is not None:
            elapsed = now - _LAST_CALL_TS
            if elapsed < interval:
                waited = interval - elapsed
                _throttle_sleep(waited)
                now = _throttle_clock()
        _LAST_CALL_TS = now
        return waited


class LLMClient:
    def __init__(self, api_key: str, model_name: str | None = None, mode: str = "app"):
        if mode not in ("app", "eval"):
            raise ValueError(f"Unsupported mode {mode!r}; expected 'app' or 'eval'.")
        resolved_model = model_name or os.environ.get("ASKQL_MODEL")
        if not resolved_model:
            raise ValueError("Model name must be provided or set via ASKQL_MODEL.")

        self.model_name = resolved_model
        self.mode = mode
        self.last_stats: dict | None = None
        timeout_ms = _parse_timeout_ms()
        max_attempts = _parse_max_attempts()
        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(
                timeout=timeout_ms,
                retry_options=types.HttpRetryOptions(attempts=max_attempts),
            ),
        )
        self.config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT if mode == "app" else EVAL_SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=_APP_RESPONSE_SCHEMA if mode == "app" else _EVAL_RESPONSE_SCHEMA,
            temperature=0.2,
        )

    @staticmethod
    def _format_api_error(exc: Exception) -> str:
        if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
            return "The AI service took too long to respond. Please try again."
        if isinstance(exc, genai_errors.APIError):
            code = getattr(exc, "code", None)
            if code in (408, 504):
                return "The AI service took too long to respond. Please try again."
            if code == 400 and "API_KEY_INVALID" in str(exc):
                return "The Gemini API key is invalid. Please check it."
            if code in (401, 403):
                return "API authentication or permission error. Please check your Gemini API key."
            if code == 404:
                return "Requested Gemini model was not found. Please check ASKQL_MODEL."
            if code == 429:
                return "API rate limit or quota exceeded. Please wait and try again."
            return f"Gemini API error (status {code or 'unknown'}). Please try again."
        return "Network or service error while contacting Gemini API. Please try again."

    @staticmethod
    def _extract_usage(response) -> tuple[int | None, int | None, int | None]:
        usage = getattr(response, "usage_metadata", None)
        if usage is None:
            return None, None, None
        return (
            getattr(usage, "prompt_token_count", None),
            getattr(usage, "candidates_token_count", None),
            getattr(usage, "thoughts_token_count", None),
        )

    @staticmethod
    def _detect_quota_scope(exc: Exception, api_status: int | None) -> str | None:
        if api_status != 429:
            return None
        haystack = " ".join(
            str(part) for part in (getattr(exc, "message", ""), getattr(exc, "details", ""), exc) if part
        ).lower()
        if "perday" in haystack or "per day" in haystack:
            return "per_day"
        if "perminute" in haystack or "per minute" in haystack:
            return "per_minute"
        return None

    @staticmethod
    def _sanitize_api_message(exc: Exception) -> str:
        msg = str(exc)
        msg = re.sub(r"AIza[0-9A-Za-z_\-]{10,}", "[REDACTED_KEY]", msg)
        msg = re.sub(r"AQ\.[0-9A-Za-z_\-]{10,}", "[REDACTED_KEY]", msg)
        msg = re.sub(r"(key=)[^&\s\"']+", r"\1[REDACTED_KEY]", msg, flags=re.IGNORECASE)
        return msg[:500]

    def _call_model(
        self, prompt: str
    ) -> tuple[dict | None, str | None, str | None, tuple[int | None, int | None, int | None], str | None, float, int | None, str | None, str | None]:
        waited_s = _wait_for_throttle()
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=self.config,
            )
        except Exception as exc:
            logger.exception("Gemini API call failed for model %s", self.model_name)
            code = getattr(exc, "code", None) if isinstance(exc, genai_errors.APIError) else None
            api_status = int(code) if isinstance(code, int) else None
            quota_scope = self._detect_quota_scope(exc, api_status)
            api_message = self._sanitize_api_message(exc)
            return None, self._format_api_error(exc), "api", (None, None, None), None, waited_s, api_status, quota_scope, api_message

        usage = self._extract_usage(response)
        raw_text = response.text if isinstance(getattr(response, "text", None), str) else str(getattr(response, "text", "") or "")

        try:
            parsed = json.loads(response.text)
        except (json.JSONDecodeError, TypeError):
            logger.exception("Failed to parse JSON from Gemini response")
            return None, "Received an invalid JSON response from the AI model. Please try again.", "json", usage, raw_text[:2000], waited_s, None, None, None

        if not isinstance(parsed, dict):
            logger.warning("Gemini JSON response was %s instead of object", type(parsed).__name__)
            return None, "Received an invalid JSON response from the AI model. Please try again.", "json", usage, raw_text[:2000], waited_s, None, None, None

        return parsed, None, None, usage, None, waited_s, None, None, None

    def generate_query(self, schema_str: str, chat_history_str: str, user_query: str) -> dict:
        """
        Sends the prompt to Gemini and parses the JSON response.
        """
        prompt = build_prompt(schema_str, chat_history_str, user_query)
        parsed, err, _, _, _, _, _, _, _ = self._call_model(prompt)
        if err:
            return {"error": err}
        return parsed

    def execute_with_retry(self, sqlite_conn, schema_str: str, chat_history_str: str, user_query: str, max_retries: int = 2) -> tuple:
        """
        Generates SQL, validates it, and executes it.
        If SQLite execution fails, it feeds the error back to the LLM to self-correct.
        Populates self.last_stats (including prompt_tokens from usage_metadata.prompt_token_count,
        output_tokens from usage_metadata.candidates_token_count, and thought_tokens from
        usage_metadata.thoughts_token_count).
        Returns: (result_df, llm_json_response, error_message)
        """
        start_time = time.monotonic()
        error_message = None
        previous_sql = None
        current_retry = 0
        attempts = 0
        sql_retries = 0
        prompt_tokens_total: int | None = None
        output_tokens_total: int | None = None
        thought_tokens_total: int | None = None
        final_sql: str | None = None
        error_kind: str | None = None
        api_status: int | None = None
        quota_scope: str | None = None
        api_message: str | None = None
        raw_reply: str | None = None
        total_wait_s = 0.0
        llm_response = None

        def _record_stats() -> None:
            self.last_stats = {
                "model": self.model_name,
                "mode": self.mode,
                "attempts": attempts,
                "sql_retries": sql_retries,
                "latency_s": round(max(0.0, (time.monotonic() - start_time) - total_wait_s), 4),
                "prompt_tokens": prompt_tokens_total,
                "output_tokens": output_tokens_total,
                "thought_tokens": thought_tokens_total,
                "final_sql": final_sql,
                "error_kind": error_kind,
                "api_status": api_status,
                "quota_scope": quota_scope,
                "api_message": api_message,
                "raw_reply": raw_reply,
            }

        try:
            while current_retry <= max_retries:
                attempts += 1
                prompt = build_prompt(
                    schema_str,
                    chat_history_str,
                    user_query,
                    error_message=error_message,
                    previous_sql=previous_sql,
                )
                llm_response, call_err, call_err_kind, (p_tok, o_tok, t_tok), call_raw, call_wait_s, call_api_status, call_quota_scope, call_api_msg = self._call_model(prompt)
                total_wait_s += call_wait_s
                if p_tok is not None:
                    prompt_tokens_total = (prompt_tokens_total or 0) + p_tok
                if o_tok is not None:
                    output_tokens_total = (output_tokens_total or 0) + o_tok
                if t_tok is not None:
                    thought_tokens_total = (thought_tokens_total or 0) + t_tok

                if call_err:
                    error_kind = call_err_kind
                    if call_err_kind == "api":
                        api_status = call_api_status
                        quota_scope = call_quota_scope
                        api_message = call_api_msg
                    if call_err_kind == "json":
                        raw_reply = call_raw
                    return None, None, call_err

                if self.mode == "app":
                    if llm_response.get("confidence") == "LOW" or llm_response.get("clarification_question"):
                        error_kind = None
                        return None, llm_response, None

                sql = llm_response.get("sql")
                if not sql:
                    error_kind = "no_sql"
                    msg = (
                        "LLM did not generate SQL despite high/medium confidence."
                        if self.mode == "app"
                        else "LLM did not generate SQL."
                    )
                    return None, llm_response, msg

                final_sql = sql

                # 1. Safety Validation
                is_safe, safety_err = is_safe_sql(sql)
                if not is_safe:
                    error_kind = "validator"
                    return None, llm_response, f"SQL Safety Violation: {safety_err}"

                # 2. Execute SQL
                try:
                    df = run_read_query(sqlite_conn, sql)
                    error_kind = None
                    return df, llm_response, None
                except Exception as e:
                    error_message = str(e)
                    previous_sql = sql
                    error_kind = "sql"
                    if current_retry < max_retries:
                        sql_retries += 1
                    current_retry += 1

            return None, llm_response, f"Failed after {max_retries} retries. Last error: {error_message}"
        finally:
            _record_stats()
