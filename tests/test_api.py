import datetime
import io
import json
import math
from types import SimpleNamespace

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from api.config import Settings
from api.main import create_app
from askql_engine.llm_client import LLMClient

FAKE_SECRET_KEY = "AIzaFAKE_SECRET_DO_NOT_LEAK_12345"


def _make_settings(**overrides) -> Settings:
    defaults = dict(
        gemini_api_key=FAKE_SECRET_KEY,
        model_name="gemini-3.8-flash",
        allowed_origins=("http://localhost:5173",),
        max_files=5,
        max_file_mb=1,
        max_rows_per_file=50,
        max_question_chars=100,
        session_ttl_min=30,
        max_sessions=50,
        rate_limit_per_min=20,
        daily_call_cap=300,
        result_row_limit=10,
        trust_proxy=False,
    )
    defaults.update(overrides)
    return Settings(**defaults)


def _fake_llm_factory(monkeypatch, payload_or_exc):
    class _FakeModels:
        def generate_content(self, **kwargs):
            if isinstance(payload_or_exc, Exception):
                raise payload_or_exc
            val = payload_or_exc() if callable(payload_or_exc) else payload_or_exc
            return SimpleNamespace(
                text=json.dumps(val),
                usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5, thoughts_token_count=0),
            )

    class _FakeClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    monkeypatch.setattr("askql_engine.llm_client.genai.Client", _FakeClient)
    return lambda model_name: LLMClient(FAKE_SECRET_KEY, model_name=model_name, mode="app")


def test_health_samples_and_cors(monkeypatch):
    app = create_app(settings=_make_settings(), llm_factory=_fake_llm_factory(monkeypatch, {}))
    client = TestClient(app)

    r = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["access-control-allow-origin"] == "http://localhost:5173"

    r_bad_cors = client.get("/api/health", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in r_bad_cors.headers

    rs = client.get("/api/samples")
    assert rs.status_code == 200
    ids = {s["id"] for s in rs.json()}
    assert {"smart_bus", "smart_bus_eval"} <= ids


def test_upload_csv_schema_query_nan_and_row_limit(monkeypatch):
    payload = {
        "confidence": "HIGH",
        "clarification_question": None,
        "query_type": "General",
        "sql": 'SELECT id, val FROM "orders"',
        "explanation": "Returns orders.",
        "suggested_chart": "bar",
        "x_axis": "id",
        "y_axis": "val",
    }
    app = create_app(
        settings=_make_settings(result_row_limit=3),
        llm_factory=_fake_llm_factory(monkeypatch, payload),
    )
    client = TestClient(app)

    csv_data = "id,val\n1,10.5\n2,\n3,30.0\n4,40.0\n"
    up = client.post("/api/sessions", files={"files": ("orders.csv", csv_data.encode("utf-8"), "text/csv")})
    assert up.status_code == 200
    body = up.json()
    sid = body["session_id"]
    assert body["tables"][0]["name"] == "orders"
    assert len(body["example_questions"]) >= 1

    sc = client.get(f"/api/sessions/{sid}/schema")
    assert sc.status_code == 200
    assert sc.json()["tables"][0]["rows"] == 4

    q = client.post("/api/query", json={"session_id": sid, "question": "Show orders", "history": []})
    assert q.status_code == 200
    qj = q.json()
    assert qj["status"] == "ok"
    assert qj["row_count"] == 4
    assert qj["truncated"] is True
    assert len(qj["rows"]) == 3
    assert qj["rows"][1][1] is None  # NaN -> null
    assert qj["chart"]["type"] == "bar"
    assert FAKE_SECRET_KEY not in q.text
    assert "Traceback" not in q.text


def test_sample_session_clarification_refused_and_delete(monkeypatch):
    mode_toggle = {"kind": "clarify"}

    def _next_payload():
        if mode_toggle["kind"] == "clarify":
            return {
                "confidence": "LOW",
                "clarification_question": "Which metric?",
                "query_type": "General",
                "sql": None,
                "explanation": None,
                "suggested_chart": "none",
                "x_axis": None,
                "y_axis": None,
            }
        return {
            "confidence": "HIGH",
            "clarification_question": None,
            "query_type": "General",
            "sql": "DROP TABLE buses",
            "explanation": "Drop",
            "suggested_chart": "none",
            "x_axis": None,
            "y_axis": None,
        }

    app = create_app(settings=_make_settings(), llm_factory=_fake_llm_factory(monkeypatch, _next_payload))
    client = TestClient(app)

    s = client.post("/api/sessions/sample", json={"sample_id": "smart_bus"})
    assert s.status_code == 200
    sid = s.json()["session_id"]

    c = client.post("/api/query", json={"session_id": sid, "question": "Best bus?"})
    assert c.status_code == 200
    assert c.json()["status"] == "needs_clarification"
    assert c.json()["message"] == "Which metric?"

    mode_toggle["kind"] = "refuse"
    ref = client.post("/api/query", json={"session_id": sid, "question": "Drop buses"})
    assert ref.status_code == 200
    assert ref.json()["status"] == "refused"
    assert "rule 5" not in (ref.json()["message"] or "").lower()

    assert client.delete(f"/api/sessions/{sid}").status_code == 200
    assert client.get(f"/api/sessions/{sid}/schema").status_code == 404


def test_upload_validation_and_query_input_guards(monkeypatch):
    app = create_app(
        settings=_make_settings(max_files=2, max_file_mb=1, max_question_chars=10),
        llm_factory=_fake_llm_factory(monkeypatch, {}),
    )
    client = TestClient(app)

    # Too many files
    files = [("files", (f"f{i}.csv", b"a\n1\n", "text/csv")) for i in range(3)]
    assert client.post("/api/sessions", files=files).status_code == 400

    # Wrong extension
    assert client.post("/api/sessions", files={"files": ("bad.txt", b"a\n1\n", "text/plain")}).status_code == 400

    # Empty file
    assert client.post("/api/sessions", files={"files": ("empty.csv", b"   ", "text/csv")}).status_code == 400

    # Oversize file (>1MB) -> 413
    big = b"a\n" + (b"1\n" * (600 * 1024))
    assert client.post("/api/sessions", files={"files": ("big.csv", big, "text/csv")}).status_code == 413

    # Unknown session -> 404
    assert client.post("/api/query", json={"session_id": "missing", "question": "hi"}).status_code == 404

    # Over-long question -> 422
    assert client.post("/api/query", json={"session_id": "missing", "question": "x" * 11}).status_code == 422


def test_rate_limit_daily_cap_session_expiry_and_max_sessions(monkeypatch):
    now = [1000.0]
    payload = {
        "confidence": "HIGH",
        "clarification_question": None,
        "query_type": "Aggregation",
        "sql": "SELECT COUNT(*) AS n FROM buses",
        "explanation": "Count",
        "suggested_chart": "none",
        "x_axis": None,
        "y_axis": None,
    }
    app = create_app(
        settings=_make_settings(session_ttl_min=1, max_sessions=1, rate_limit_per_min=2, daily_call_cap=2),
        llm_factory=_fake_llm_factory(monkeypatch, payload),
        clock=lambda: now[0],
        utc_date_fn=lambda: datetime.date(2026, 12, 25),
    )
    client = TestClient(app)

    s1 = client.post("/api/sessions/sample", json={"sample_id": "smart_bus"})
    assert s1.status_code == 200
    sid = s1.json()["session_id"]

    # Max sessions -> 503
    assert client.post("/api/sessions/sample", json={"sample_id": "smart_bus"}).status_code == 503

    # 2 allowed queries, 3rd hits per-min rate limit (429)
    assert client.post("/api/query", json={"session_id": sid, "question": "q1"}).status_code == 200
    assert client.post("/api/query", json={"session_id": sid, "question": "q2"}).status_code == 200
    assert client.post("/api/query", json={"session_id": sid, "question": "q3"}).status_code == 429

    # Advance 61s -> per-min window clears, but session expired (TTL=60s) -> 404
    now[0] += 61.0
    assert client.get(f"/api/sessions/{sid}/schema").status_code == 404

    # New session works now that old one evicted; query hits daily_call_cap=2 -> 429 with friendly message
    s2 = client.post("/api/sessions/sample", json={"sample_id": "smart_bus"})
    assert s2.status_code == 200
    dq = client.post("/api/query", json={"session_id": s2.json()["session_id"], "question": "q4"})
    assert dq.status_code == 429
    assert "demo quota reached" in dq.json()["detail"]
