import json
import logging
import math
import os
import sqlite3
import httpx
import pandas as pd
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from askql_engine.db_guard import run_read_query
from askql_engine.prompt_engine import SYSTEM_PROMPT, build_prompt
from askql_engine.sql_validator import is_safe_sql

logger = logging.getLogger(__name__)

DEFAULT_TIMEOUT_S = 30.0
DEFAULT_MAX_ATTEMPTS = 2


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


class LLMClient:
    def __init__(self, api_key: str, model_name: str | None = None):
        resolved_model = model_name or os.environ.get("ASKQL_MODEL")
        if not resolved_model:
            raise ValueError("Model name must be provided or set via ASKQL_MODEL.")

        self.model_name = resolved_model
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
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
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

    def _call_model(self, prompt: str) -> tuple[dict | None, str | None]:
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=self.config,
            )
        except Exception as exc:
            logger.exception("Gemini API call failed for model %s", self.model_name)
            return None, self._format_api_error(exc)

        try:
            return json.loads(response.text), None
        except (json.JSONDecodeError, TypeError):
            logger.exception("Failed to parse JSON from Gemini response")
            return None, "Received an invalid JSON response from the AI model. Please try again."

    def generate_query(self, schema_str: str, chat_history_str: str, user_query: str) -> dict:
        """
        Sends the prompt to Gemini and parses the JSON response.
        """
        prompt = build_prompt(schema_str, chat_history_str, user_query)
        parsed, err = self._call_model(prompt)
        if err:
            return {"error": err}
        return parsed

    def execute_with_retry(self, sqlite_conn, schema_str: str, chat_history_str: str, user_query: str, max_retries: int = 2) -> tuple:
        """
        Generates SQL, validates it, and executes it.
        If SQLite execution fails, it feeds the error back to the LLM to self-correct.
        Returns: (result_df, llm_json_response, error_message)
        """
        error_message = None
        current_retry = 0
        
        while current_retry <= max_retries:
            prompt = build_prompt(schema_str, chat_history_str, user_query, error_message)
            llm_response, call_err = self._call_model(prompt)
            if call_err:
                return None, None, call_err
                
            # If confidence is LOW or there's a clarification question
            if llm_response.get("confidence") == "LOW" or llm_response.get("clarification_question"):
                # We return immediately, no SQL to execute
                return None, llm_response, None
                
            sql = llm_response.get("sql")
            
            # If LLM didn't return SQL for some reason
            if not sql:
                return None, llm_response, "LLM did not generate SQL despite high/medium confidence."
                
            # 1. Safety Validation
            is_safe, safety_err = is_safe_sql(sql)
            if not is_safe:
                return None, llm_response, f"SQL Safety Violation: {safety_err}"
                
            # 2. Execute SQL
            try:
                df = run_read_query(sqlite_conn, sql)
                # Success!
                return df, llm_response, None
            except Exception as e:
                # SQLite execution failed (e.g. hallucinated column)
                error_message = str(e)
                current_retry += 1
                
        # If we exhausted retries
        return None, llm_response, f"Failed after {max_retries} retries. Last error: {error_message}"
