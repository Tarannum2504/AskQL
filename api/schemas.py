from typing import Any
from pydantic import BaseModel, Field


class ColumnSchema(BaseModel):
    name: str
    type: str
    primary_key: bool = False
    not_null: bool = False
    foreign_key: str | None = None


class TableSchema(BaseModel):
    name: str
    rows: int
    columns: list[ColumnSchema]
    sample_rows: list[list[Any]]


class SessionResponse(BaseModel):
    session_id: str
    expires_in_s: int
    tables: list[TableSchema]
    example_questions: list[str]


class SchemaResponse(BaseModel):
    tables: list[TableSchema]


class SampleSessionRequest(BaseModel):
    sample_id: str


class SampleInfo(BaseModel):
    id: str
    title: str
    description: str
    tables: list[str]


class QueryRequest(BaseModel):
    session_id: str
    question: str
    history: list[str] = Field(default_factory=list, max_length=5)


class QueryMetrics(BaseModel):
    latency_s: float = 0.0
    attempts: int = 0
    sql_retries: int = 0


class QueryResponse(BaseModel):
    status: str  # "ok" | "needs_clarification" | "refused" | "error"
    message: str | None = None
    sql: str | None = None
    explanation: str | None = None
    confidence: str | None = None
    query_type: str | None = None
    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)
    row_count: int = 0
    truncated: bool = False
    chart: dict[str, Any] | None = None
    metrics: QueryMetrics = Field(default_factory=QueryMetrics)
