import json
import sqlite3
from pathlib import Path

import pytest

from eval.compare_runs import compare_runs
from eval.show_failures import show_failures


def _make_fake_spider_and_runs(tmp_path: Path):
    root = tmp_path / "spider"
    db_dir = root / "database" / "mini"
    db_dir.mkdir(parents=True)
    conn = sqlite3.connect(db_dir / "mini.sqlite")
    conn.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, name TEXT)")
    conn.executemany("INSERT INTO t VALUES (?, ?)", [(1, "a"), (2, "b")])
    conn.commit()
    conn.close()

    dev = [{"db_id": "mini", "question": "SECRET_SPIDER_QUESTION", "query": "SELECT id, name FROM t"}]
    (root / "dev.json").write_text(json.dumps(dev), encoding="utf-8")
    sample_path = tmp_path / "sample.json"
    sample_path.write_text(json.dumps({"items": [{"dev_index": 0, "db_id": "mini"}]}), encoding="utf-8")

    results_root = tmp_path / "results"
    raw_dir = results_root / "raw" / "sp_run"
    raw_dir.mkdir(parents=True)
    rec = {
        "run": 1,
        "question_id": "SP0000",
        "status": "completed",
        "error_kind": None,
        "final_sql": "SELECT id FROM t",
        "correct_strict": False,
        "correct_lenient": False,
        "gold_empty": False,
    }
    (raw_dir / "runs.jsonl").write_text(json.dumps(rec) + "\n", encoding="utf-8")
    return root, sample_path, results_root


def test_show_failures_writes_under_raw_only(tmp_path):
    root, sample_path, results_root = _make_fake_spider_and_runs(tmp_path)
    out_path = show_failures(
        label="sp_run",
        benchmark="spider",
        spider_root=root,
        sample_path=sample_path,
        results_root=results_root,
    )
    assert out_path == results_root / "raw" / "sp_run" / "failures.md"
    text = out_path.read_text(encoding="utf-8")
    assert "SP0000" in text
    assert "different column count" in text


def test_compare_runs_identical_and_perfect_diff(tmp_path):
    results_root = tmp_path / "results"
    for label, vals in (("run_a", [True, True, True]), ("run_b", [False, False, False])):
        d = results_root / "raw" / label
        d.mkdir(parents=True)
        lines = [
            json.dumps({
                "run": 1,
                "question_id": f"Q{i}",
                "status": "completed",
                "gold_empty": False,
                "correct_strict": v,
                "correct_lenient": v,
            })
            for i, v in enumerate(vals)
        ]
        (d / "runs.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")

    same = compare_runs("run_a", "run_a", seed=42, results_root=results_root)
    assert same["diff_pp"] == pytest.approx(0.0)
    assert same["ci_95_pp"] == [0.0, 0.0]

    diff = compare_runs("run_a", "run_b", seed=42, results_root=results_root)
    assert diff["diff_pp"] == pytest.approx(100.0)
    assert diff["ci_95_pp"] == [100.0, 100.0]
    assert diff["a_better"] == 3 and diff["b_better"] == 0

    md = (results_root / "summary" / "compare_run_a_vs_run_b.md").read_text(encoding="utf-8")
    assert "SELECT" not in md


def test_show_failures_infers_spider_from_summary_and_errors_on_missing(tmp_path):
    root, sample_path, results_root = _make_fake_spider_and_runs(tmp_path)
    summary_dir = results_root / "summary"
    summary_dir.mkdir(parents=True)
    (summary_dir / "sp_run.json").write_text(
        json.dumps(
            {
                "benchmark": "spider",
                "spider": {
                    "spider_root": str(root),
                    "sample_path": str(sample_path),
                    "sample_seed": 42,
                    "sample_n": 1,
                },
            }
        ),
        encoding="utf-8",
    )

    # Infers benchmark, spider_root, and sample_path from summary JSON
    out_path = show_failures(label="sp_run", results_root=results_root)
    assert out_path.exists()
    assert "SECRET_SPIDER_QUESTION" in out_path.read_text(encoding="utf-8")

    # Explicit arguments override summary JSON
    with pytest.raises(SystemExit, match="Spider root not found"):
        show_failures(
            label="sp_run",
            spider_root=tmp_path / "missing_spider_dir",
            sample_path=sample_path,
            results_root=results_root,
        )

    with pytest.raises(SystemExit, match="Spider sample file not found"):
        show_failures(
            label="sp_run",
            spider_root=root,
            sample_path=tmp_path / "missing_sample.json",
            results_root=results_root,
        )

    # Unknown question_id raises SystemExit instead of printing "<unknown>"
    raw_path = results_root / "raw" / "sp_run" / "runs.jsonl"
    raw_path.write_text(
        json.dumps(
            {
                "run": 1,
                "question_id": "SP9999",
                "status": "completed",
                "error_kind": None,
                "final_sql": "SELECT 1",
                "correct_strict": False,
                "correct_lenient": False,
                "gold_empty": False,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit, match="not found in source data"):
        show_failures(label="sp_run", results_root=results_root)


def test_show_failures_empty_gold_label_and_section(tmp_path):
    gold = [
        {"id": "Q1", "question": "Primary fail", "gold_sql": "SELECT 1", "category": "single_table", "order_matters": False, "status": "approved"},
        {"id": "Q2", "question": "Empty gold fail", "gold_sql": "SELECT 1 WHERE 1 = 0", "category": "single_table", "order_matters": False, "status": "approved"},
    ]
    gold_path = tmp_path / "gold.json"
    gold_path.write_text(json.dumps(gold), encoding="utf-8")

    db_path = tmp_path / "mini.db"
    sqlite3.connect(db_path).close()

    results_root = tmp_path / "results"
    raw_dir = results_root / "raw" / "eg_run"
    raw_dir.mkdir(parents=True)
    recs = [
        {"run": 1, "question_id": "Q2", "status": "completed", "error_kind": None, "final_sql": "SELECT 2", "correct_strict": False, "correct_lenient": False, "gold_empty": True},
        {"run": 1, "question_id": "Q1", "status": "completed", "error_kind": None, "final_sql": "SELECT 9", "correct_strict": False, "correct_lenient": False, "gold_empty": False},
    ]
    (raw_dir / "runs.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")

    out_path = show_failures(
        label="eg_run", benchmark="gold", gold_path=gold_path, db_path=db_path, results_root=results_root
    )
    text = out_path.read_text(encoding="utf-8")
    assert "## Empty-Gold Failures (excluded from primary score)" in text
    assert "## Q2 (1/1 failed runs) [gold empty: excluded from the primary score]" in text
    assert text.index("## Q1") < text.index("## Empty-Gold Failures") < text.index("## Q2")
