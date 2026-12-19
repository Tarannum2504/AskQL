import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from askql_engine.llm_client import LLMClient
from eval.run_eval import run_evaluation

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "smart_bus_eval.db"


def _write_gold(tmp_path: Path) -> Path:
    gold = [
        {"id": "Q1", "question": "Count buses", "gold_sql": "SELECT COUNT(*) AS n FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q2", "question": "Wrong SQL", "gold_sql": "SELECT COUNT(*) AS n FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q3", "question": "Retry then fix", "gold_sql": "SELECT COUNT(*) AS n FROM students;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q4", "question": "Blocked SQL", "gold_sql": "SELECT COUNT(*) AS n FROM alerts;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q5", "question": "API flaky then ok", "gold_sql": "SELECT COUNT(*) AS n FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q6", "question": "API always fails", "gold_sql": "SELECT COUNT(*) AS n FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "D1", "question": "Draft question", "gold_sql": "SELECT COUNT(*) AS n FROM buses;", "category": "aggregation", "order_matters": False, "status": "draft", "notes": ""},
    ]
    p = tmp_path / "gold.json"
    p.write_text(json.dumps(gold), encoding="utf-8")
    return p


def _make_fake_factory(monkeypatch, scripts_by_question: dict[str, list]):
    calls: dict[str, int] = {}

    class _FakeModels:
        def generate_content(self, **kwargs):
            prompt = kwargs["contents"]
            matched_q = next(q for q in scripts_by_question if q in prompt)
            idx = calls.get(matched_q, 0)
            calls[matched_q] = idx + 1
            action = scripts_by_question[matched_q][idx]
            if isinstance(action, Exception):
                raise action
            return SimpleNamespace(
                text=json.dumps({"sql": action}),
                usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5, thoughts_token_count=1),
            )

    class _FakeClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    monkeypatch.setattr("askql_engine.llm_client.genai.Client", _FakeClient)
    return lambda model_name: LLMClient("fake-key", model_name=model_name, mode="eval")


def test_run_eval_end_to_end_and_resume(tmp_path, monkeypatch):
    gold_path = _write_gold(tmp_path)
    scripts = {
        "Count buses": ["SELECT COUNT(*) FROM buses"],
        "Wrong SQL": ["SELECT 999"],
        "Retry then fix": ["SELECT missing_col FROM students", "SELECT COUNT(*) FROM students"],
        "Blocked SQL": ["DROP TABLE alerts"],
        "API flaky then ok": [TimeoutError("slow"), "SELECT COUNT(*) FROM buses"],
        "API always fails": [TimeoutError("down"), TimeoutError("down"), TimeoutError("down")],
        "Draft question": ["SELECT COUNT(*) FROM buses"],
    }
    factory = _make_fake_factory(monkeypatch, scripts)
    results_dir = tmp_path / "results"

    summary = run_evaluation(
        gold_path=gold_path,
        db_path=DB_PATH,
        model_name="fake-model",
        runs=1,
        max_retries=1,
        label="test_run",
        seed=42,
        include_drafts=False,
        infra_reruns=2,
        results_root=results_dir,
        client_factory=factory,
        sleep_fn=lambda _: None,
    )

    assert summary["questions_approved"] == 6
    assert summary["questions_draft"] == 1
    assert summary["drafts_included"] is False
    assert summary["infra_failed_count"] == 1
    assert summary["scored_records"] == 5
    assert summary["strict"]["mean_acc"] == pytest.approx(0.6)
    assert summary["per_run"]["1"]["reliable"] is False

    md_text = (results_dir / "summary" / "test_run.md").read_text(encoding="utf-8")
    for required in ("fake-model", summary["git_commit"], summary["gold_sha256"], summary["db_sha256"], "drafts included: `False`", "analysis and demo"):
        assert required in md_text

    summary2 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=1,
        label="test_run", seed=42, include_drafts=False, resume=True,
        results_root=results_dir, client_factory=factory, sleep_fn=lambda _: None,
    )
    assert summary2["strict"]["ci_95"] == summary["strict"]["ci_95"]
    assert len((results_dir / "raw" / "test_run" / "runs.jsonl").read_text(encoding="utf-8").splitlines()) == 6


def test_include_drafts_and_max_calls_guard(tmp_path, monkeypatch):
    gold_path = _write_gold(tmp_path)
    factory = _make_fake_factory(monkeypatch, {q: ["SELECT 1"] for q in ("Count buses", "Wrong SQL", "Retry then fix", "Blocked SQL", "API flaky then ok", "API always fails", "Draft question")})
    with pytest.raises(SystemExit, match="max-calls"):
        run_evaluation(
            gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=2, max_retries=2,
            label="guard_test", include_drafts=True, max_calls=10, yes=False,
            results_root=tmp_path / "r", client_factory=factory, sleep_fn=lambda _: None,
        )
