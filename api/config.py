import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    model_name: str
    allowed_origins: tuple[str, ...]
    max_files: int
    max_file_mb: int
    max_rows_per_file: int
    max_question_chars: int
    session_ttl_min: int
    max_sessions: int
    rate_limit_per_min: int
    daily_call_cap: int
    result_row_limit: int
    trust_proxy: bool

    @classmethod
    def from_env(cls) -> "Settings":
        raw_origins = os.environ.get("ASKQL_ALLOWED_ORIGINS", "http://localhost:5173")
        origins = tuple(o.strip() for o in raw_origins.split(",") if o.strip())
        return cls(
            gemini_api_key=os.environ.get("GEMINI_API_KEY", ""),
            model_name=os.environ.get("ASKQL_MODEL", "gemini-3.8-flash"),
            allowed_origins=origins,
            max_files=int(os.environ.get("ASKQL_MAX_FILES", "5")),
            max_file_mb=int(os.environ.get("ASKQL_MAX_FILE_MB", "5")),
            max_rows_per_file=int(os.environ.get("ASKQL_MAX_ROWS_PER_FILE", "50000")),
            max_question_chars=int(os.environ.get("ASKQL_MAX_QUESTION_CHARS", "500")),
            session_ttl_min=int(os.environ.get("ASKQL_SESSION_TTL_MIN", "30")),
            max_sessions=int(os.environ.get("ASKQL_MAX_SESSIONS", "50")),
            rate_limit_per_min=int(os.environ.get("ASKQL_RATE_LIMIT_PER_MIN", "20")),
            daily_call_cap=int(os.environ.get("ASKQL_DAILY_CALL_CAP", "300")),
            result_row_limit=int(os.environ.get("ASKQL_RESULT_ROW_LIMIT", "1000")),
            trust_proxy=os.environ.get("ASKQL_TRUST_PROXY", "0") == "1",
        )
