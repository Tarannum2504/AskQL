import json
from pathlib import Path
from types import SimpleNamespace

import os
import pytest
from google.genai import errors as genai_errors

import askql_engine.llm_client as llm_mod
import askql_engine.prompt_engine as prompt_mod
from askql_engine.llm_client import LLMClient
from eval.run_eval import _bootstrap_ci, run_evaluation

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
    assert summary["per_run"]["1"]["failed_question_ids"] == ["Q2", "Q4"]
    assert summary["questions_evaluated"] == ["Q1", "Q2", "Q3", "Q4", "Q5", "Q6"]
    assert "environment" in summary
    assert summary["environment"]["temperature"] == 0.2
    assert "google-genai" in summary["environment"]["packages"]

    md_text = (results_dir / "summary" / "test_run.md").read_text(encoding="utf-8")
    for required in ("fake-model", summary["git_commit"], summary["gold_sha256"], summary["db_sha256"], "drafts included: `False`", "analysis and demo"):
        assert required in md_text

    # Overwrite guard: refuses without --resume or --overwrite, succeeds with --overwrite
    with pytest.raises(SystemExit, match="overwrite"):
        run_evaluation(
            gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=1,
            label="test_run", seed=42, include_drafts=False,
            results_root=results_dir, client_factory=factory, sleep_fn=lambda _: None,
        )

    summary2 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=1,
        label="test_run", seed=42, include_drafts=False, resume=True,
        results_root=results_dir, client_factory=factory, sleep_fn=lambda _: None,
    )
    assert summary2["strict"]["ci_95"] == summary["strict"]["ci_95"]
    assert len((results_dir / "raw" / "test_run" / "runs.jsonl").read_text(encoding="utf-8").splitlines()) == 6


def test_include_drafts_scores_draft_item(tmp_path, monkeypatch):
    gold_path = _write_gold(tmp_path)
    scripts = {q: ["SELECT COUNT(*) FROM buses"] for q in ("Count buses", "Wrong SQL", "Retry then fix", "Blocked SQL", "API flaky then ok", "API always fails", "Draft question")}
    factory = _make_fake_factory(monkeypatch, scripts)
    summary = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="drafts_on", include_drafts=True, results_root=tmp_path / "r",
        client_factory=factory, sleep_fn=lambda _: None,
    )
    assert "D1" in summary["questions_evaluated"]
    assert summary["scored_records"] == 7


def test_bootstrap_ci_known_values():
    assert _bootstrap_ci([1.0, 1.0, 1.0, 1.0], seed=42) == (1.0, 1.0)
    assert _bootstrap_ci([0.0, 0.0, 0.0, 0.0], seed=42) == (0.0, 0.0)


def test_json_error_writes_raw_reply_to_jsonl_only_for_json_errors(tmp_path, monkeypatch):
    gold = [
        {"id": "Q1", "question": "Good query", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q2", "question": "Broken json", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")

    class _FakeModels:
        def generate_content(self, **kwargs):
            prompt = kwargs["contents"]
            if "Good query" in prompt:
                return SimpleNamespace(text=json.dumps({"sql": "SELECT COUNT(*) FROM buses"}), usage_metadata=None)
            return SimpleNamespace(text='{"sql": "SELECT "route" FROM buses"}', usage_metadata=None)

    class _FakeClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    monkeypatch.setattr("askql_engine.llm_client.genai.Client", _FakeClient)
    factory = lambda model_name: LLMClient("fake-key", model_name=model_name, mode="eval")
    results_dir = tmp_path / "r"
    summary = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="json_raw", results_root=results_dir, client_factory=factory, sleep_fn=lambda _: None,
    )
    assert summary["error_kind_counts"].get("json") == 1
    lines = [json.loads(l) for l in (results_dir / "raw" / "json_raw" / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert "raw_reply" not in lines[0]
    assert lines[1]["raw_reply"] == '{"sql": "SELECT "route" FROM buses"}'


def test_empty_gold_excluded_from_primary_accuracy(tmp_path, monkeypatch):
    gold = [
        {"id": "Q1", "question": "Count buses", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q2", "question": "Empty gold", "gold_sql": "SELECT bus_id FROM buses WHERE bus_id = -1;", "category": "single_table", "order_matters": False, "status": "approved", "notes": ""},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")

    class _FakeModels:
        def generate_content(self, **kwargs):
            prompt = kwargs["contents"]
            if "Count buses" in prompt:
                return SimpleNamespace(text=json.dumps({"sql": "SELECT 999"}), usage_metadata=None)
            return SimpleNamespace(text=json.dumps({"sql": "SELECT bus_id FROM buses WHERE bus_id = -1"}), usage_metadata=None)

    class _FakeClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    monkeypatch.setattr("askql_engine.llm_client.genai.Client", _FakeClient)
    factory = lambda model_name: LLMClient("fake-key", model_name=model_name, mode="eval")
    results_dir = tmp_path / "r"
    summary = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="empty_gold", results_root=results_dir, client_factory=factory, sleep_fn=lambda _: None,
    )

    # Primary excludes Q2 (empty gold): Q1 is wrong -> 0.0; including empty gold -> 0.5 (1/2)
    assert summary["empty_gold_ids"] == ["Q2"]
    assert summary["empty_gold_excluded_count"] == 1
    assert summary["scored_records"] == 1
    assert summary["strict"]["mean_acc"] == pytest.approx(0.0)
    assert summary["including_empty_gold"]["scored_records"] == 2
    assert summary["including_empty_gold"]["strict_acc"] == pytest.approx(0.5)

    lines = [json.loads(l) for l in (results_dir / "raw" / "empty_gold" / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert lines[0]["gold_empty"] is False
    assert lines[1]["gold_empty"] is True


def test_resume_reruns_infra_failed_without_duplicates(tmp_path, monkeypatch):
    gold = [
        {"id": "Q1", "question": "Count buses", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")

    # First run: always timeout -> infra_failed
    factory_fail = _make_fake_factory(monkeypatch, {"Count buses": [TimeoutError("down"), TimeoutError("down")]})
    results_dir = tmp_path / "r"
    s1 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="resume_infra", infra_reruns=1, results_root=results_dir,
        client_factory=factory_fail, sleep_fn=lambda _: None,
    )
    assert s1["infra_failed_count"] == 1

    # Second run with --resume and working client -> replaces infra_failed with completed, no duplicate
    factory_ok = _make_fake_factory(monkeypatch, {"Count buses": ["SELECT COUNT(*) FROM buses"]})
    s2 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="resume_infra", resume=True, infra_reruns=1, results_root=results_dir,
        client_factory=factory_ok, sleep_fn=lambda _: None,
    )
    assert s2["infra_failed_count"] == 0
    assert s2["scored_records"] == 1
    assert s2["strict"]["mean_acc"] == pytest.approx(1.0)
    lines = (results_dir / "raw" / "resume_infra" / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["status"] == "completed"


def test_rpm_and_429_rate_limit_wait(tmp_path, monkeypatch):
    gold = [
        {"id": "Q1", "question": "Count buses", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")

    err_429 = genai_errors.APIError(429, {"error": {"message": "quota"}}, None)
    factory = _make_fake_factory(monkeypatch, {"Count buses": [err_429, "SELECT COUNT(*) FROM buses"]})
    sleeps = []
    now = [100.0]
    throttle_sleeps = []

    def fake_sleep(dt):
        throttle_sleeps.append(dt)
        now[0] += dt

    monkeypatch.setattr(llm_mod, "_throttle_clock", lambda: now[0])
    monkeypatch.setattr(llm_mod, "_throttle_sleep", fake_sleep)
    results_dir = tmp_path / "r"

    summary = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="rpm_429", infra_reruns=1, rpm=12.0, rate_limit_wait_s=65.0,
        results_root=results_dir, client_factory=factory, sleep_fn=sleeps.append,
    )
    assert float(os.environ["ASKQL_MIN_CALL_INTERVAL_S"]) == pytest.approx(5.0)
    assert sleeps == [65.0]
    assert throttle_sleeps == [5.0]
    assert summary["strict"]["mean_acc"] == pytest.approx(1.0)
    assert summary["environment"]["rpm"] == 12.0


def test_stop_after_calls_and_resume_completes(tmp_path, monkeypatch, capsys):
    gold = [
        {"id": "Q1", "question": "q1_buses", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q2", "question": "q2_students", "gold_sql": "SELECT COUNT(*) FROM students;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q3", "question": "q3_alerts", "gold_sql": "SELECT COUNT(*) FROM alerts;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")
    factory = _make_fake_factory(
        monkeypatch,
        {
            "q1_buses": ["SELECT COUNT(*) FROM buses"],
            "q2_students": ["SELECT COUNT(*) FROM students"],
            "q3_alerts": ["SELECT COUNT(*) FROM alerts"],
        },
    )
    results_dir = tmp_path / "r"
    monkeypatch.setenv("ASKQL_MAX_ATTEMPTS", "2")
    s1 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="split_run", stop_after_calls=2, results_root=results_dir,
        client_factory=factory, sleep_fn=lambda _: None,
    )
    out = capsys.readouterr().out
    assert "ASKQL_MAX_ATTEMPTS is not '1'" in out
    assert "Stopped after 2 calls" in out
    assert s1["incomplete"] is True
    assert s1["pending_question_runs"] == 1
    assert "partial" in (results_dir / "summary" / "split_run.md").read_text(encoding="utf-8").lower()

    s2 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="split_run", resume=True, results_root=results_dir,
        client_factory=factory, sleep_fn=lambda _: None,
    )
    assert s2["incomplete"] is False
    assert s2["pending_question_runs"] == 0
    assert s2["scored_records"] == 3
    assert len((results_dir / "raw" / "split_run" / "runs.jsonl").read_text(encoding="utf-8").splitlines()) == 3


def test_per_day_429_stops_without_sleep_and_resume_completes(tmp_path, monkeypatch, capsys):
    gold = [
        {"id": "Q1", "question": "q1_buses", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
        {"id": "Q2", "question": "q2_students", "gold_sql": "SELECT COUNT(*) FROM students;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")
    err_day = genai_errors.APIError(
        429,
        {"error": {"message": "Daily limit reached", "details": [{"quotaId": "GenerateRequestsPerDay"}]}},
        None,
    )
    factory_fail = _make_fake_factory(monkeypatch, {"q1_buses": [err_day], "q2_students": ["SELECT 1"]})
    sleeps = []
    results_dir = tmp_path / "r"
    s1 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="day_stop", infra_reruns=2, results_root=results_dir,
        client_factory=factory_fail, sleep_fn=sleeps.append,
    )
    assert sleeps == []
    assert "Daily quota exhausted" in capsys.readouterr().out
    assert s1["incomplete"] is True
    assert s1["pending_question_runs"] == 2
    rec1 = json.loads((results_dir / "raw" / "day_stop" / "runs.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert rec1["quota_scope"] == "per_day"

    factory_ok = _make_fake_factory(
        monkeypatch, {"q1_buses": ["SELECT COUNT(*) FROM buses"], "q2_students": ["SELECT COUNT(*) FROM students"]}
    )
    s2 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="day_stop", resume=True, results_root=results_dir,
        client_factory=factory_ok, sleep_fn=sleeps.append,
    )
    assert s2["incomplete"] is False
    assert s2["scored_records"] == 2


def test_per_minute_429_still_waits_and_reruns(tmp_path, monkeypatch):
    gold = [
        {"id": "Q1", "question": "q1_buses", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")
    err_min = genai_errors.APIError(429, {"error": {"message": "PerMinute quota exceeded"}}, None)
    factory = _make_fake_factory(monkeypatch, {"q1_buses": [err_min, "SELECT COUNT(*) FROM buses"]})
    sleeps = []
    s = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="min_wait", infra_reruns=1, rate_limit_wait_s=65.0,
        results_root=tmp_path / "r", client_factory=factory, sleep_fn=sleeps.append,
    )
    assert sleeps == [65.0]
    assert s["strict"]["mean_acc"] == pytest.approx(1.0)


def test_consecutive_infra_failures_stops_and_records_truncated_api_message(tmp_path, monkeypatch, capsys):
    gold = [
        {"id": f"Q{i}", "question": f"q{i}_buses", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""}
        for i in range(1, 5)
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")
    long_msg = "Quota mystery " + ("X" * 600)
    err_unknown = genai_errors.APIError(429, {"error": {"message": long_msg}}, None)
    factory_fail = _make_fake_factory(monkeypatch, {f"q{i}_buses": [err_unknown] for i in range(1, 5)})
    sleeps = []
    results_dir = tmp_path / "r"
    s = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="consec_stop", infra_reruns=0, max_consecutive_infra_failures=3,
        results_root=results_dir, client_factory=factory_fail, sleep_fn=sleeps.append,
    )
    assert sleeps == []
    assert "Stopped: 3 consecutive infrastructure failures" in capsys.readouterr().out
    assert s["incomplete"] is True
    assert s["pending_question_runs"] == 4
    lines = [json.loads(l) for l in (results_dir / "raw" / "consec_stop" / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(lines) == 3
    assert len(lines[0]["api_message"]) == 500


def test_summary_includes_prompt_sha256_and_changes_on_prompt_edit(tmp_path, monkeypatch):
    gold = [
        {"id": "Q1", "question": "q1_buses", "gold_sql": "SELECT COUNT(*) FROM buses;", "category": "aggregation", "order_matters": False, "status": "approved", "notes": ""},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")
    factory = _make_fake_factory(monkeypatch, {"q1_buses": ["SELECT COUNT(*) FROM buses"]})
    r1 = tmp_path / "r1"
    s1 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="p1", results_root=r1, client_factory=factory, sleep_fn=lambda _: None,
    )
    assert len(s1["prompt_sha256"]) == 64
    assert s1["prompt_sha256"] in (r1 / "summary" / "p1.md").read_text(encoding="utf-8")

    monkeypatch.setattr(prompt_mod, "EVAL_SYSTEM_PROMPT", prompt_mod.EVAL_SYSTEM_PROMPT + "\n# modified")
    r2 = tmp_path / "r2"
    s2 = run_evaluation(
        gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=1, max_retries=0,
        label="p2", results_root=r2, client_factory=factory, sleep_fn=lambda _: None,
    )
    assert s2["prompt_sha256"] != s1["prompt_sha256"]


def test_include_drafts_and_max_calls_guard(tmp_path, monkeypatch):
    gold_path = _write_gold(tmp_path)
    factory = _make_fake_factory(monkeypatch, {q: ["SELECT 1"] for q in ("Count buses", "Wrong SQL", "Retry then fix", "Blocked SQL", "API flaky then ok", "API always fails", "Draft question")})
    with pytest.raises(SystemExit, match="max-calls"):
        run_evaluation(
            gold_path=gold_path, db_path=DB_PATH, model_name="fake-model", runs=2, max_retries=2,
            label="guard_test", include_drafts=True, max_calls=10, yes=False,
            results_root=tmp_path / "r", client_factory=factory, sleep_fn=lambda _: None,
        )
