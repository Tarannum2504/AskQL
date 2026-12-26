import json
import sqlite3
from pathlib import Path
from types import SimpleNamespace

import pytest

from askql_engine.llm_client import LLMClient
from eval.make_spider_sample import make_spider_sample
from eval.run_eval import run_evaluation
from eval.spider import load_spider_dev


def _build_fake_spider(tmp_path: Path) -> Path:
    root = tmp_path / "spider"
    db_root = root / "database"
    (db_root / "db_one").mkdir(parents=True)
    (db_root / "db_two").mkdir(parents=True)

    c1 = sqlite3.connect(db_root / "db_one" / "db_one.sqlite")
    c1.execute("CREATE TABLE items (id INTEGER PRIMARY KEY, price REAL)")
    c1.executemany("INSERT INTO items VALUES (?, ?)", [(1, 10.0), (2, 20.0)])
    c1.commit()
    c1.close()

    c2 = sqlite3.connect(db_root / "db_two" / "db_two.sqlite")
    c2.execute("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)")
    c2.executemany("INSERT INTO users VALUES (?, ?)", [(1, "Alice"), (2, "Bob"), (3, "Cara")])
    c2.commit()
    c2.close()

    dev = [
        {"db_id": "db_one", "question": "UNIQUE_Q0_COUNT_ITEMS", "query": "SELECT COUNT(*) FROM items"},
        {"db_id": "db_one", "question": "UNIQUE_Q1_SORT_ITEMS", "query": "SELECT id, price FROM items ORDER BY price DESC"},
        {"db_id": "db_two", "question": "UNIQUE_Q2_COUNT_USERS", "query": "SELECT COUNT(*) FROM users"},
        {"db_id": "db_two", "question": "UNIQUE_Q3_BROKEN_GOLD", "query": "SELECT nonexistent_col FROM users"},
    ]
    (root / "dev.json").write_text(json.dumps(dev), encoding="utf-8")
    return root


def test_spider_loader_and_missing_db(tmp_path):
    root = _build_fake_spider(tmp_path)
    items = load_spider_dev(root)
    assert len(items) == 4
    assert items[0]["db_path"].name == "db_one.sqlite"

    (root / "database" / "db_two" / "db_two.sqlite").unlink()
    with pytest.raises(FileNotFoundError, match="db_two"):
        load_spider_dev(root)


def test_make_spider_sample_determinism_and_no_text(tmp_path):
    root = _build_fake_spider(tmp_path)
    out1 = tmp_path / "s1.json"
    out2 = tmp_path / "s2.json"

    make_spider_sample(root, n=4, seed=42, out_path=out1)
    make_spider_sample(root, n=4, seed=42, out_path=out2)
    assert out1.read_text(encoding="utf-8") == out2.read_text(encoding="utf-8")

    text = out1.read_text(encoding="utf-8")
    assert "UNIQUE_Q0_COUNT_ITEMS" not in text
    assert "SELECT COUNT(*)" not in text


def test_spider_eval_run_and_gold_error_exclusion(tmp_path, monkeypatch):
    root = _build_fake_spider(tmp_path)
    sample_path = tmp_path / "sample.json"
    make_spider_sample(root, n=4, seed=42, out_path=sample_path)

    responses = {
        "UNIQUE_Q0_COUNT_ITEMS": "SELECT COUNT(*) FROM items",
        "UNIQUE_Q1_SORT_ITEMS": "SELECT id, price FROM items ORDER BY price DESC",
        "UNIQUE_Q2_COUNT_USERS": "SELECT 999",
        "UNIQUE_Q3_BROKEN_GOLD": "SELECT COUNT(*) FROM users",
    }

    class _FakeModels:
        def generate_content(self, **kwargs):
            prompt = kwargs["contents"]
            q = next(k for k in responses if k in prompt)
            return SimpleNamespace(
                text=json.dumps({"sql": responses[q]}),
                usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=5, thoughts_token_count=1),
            )

    class _FakeClient:
        def __init__(self, **kwargs):
            self.models = _FakeModels()

    monkeypatch.setattr("askql_engine.llm_client.genai.Client", _FakeClient)
    factory = lambda model_name: LLMClient("fake-key", model_name=model_name, mode="eval")

    results_dir = tmp_path / "results"
    summary = run_evaluation(
        benchmark="spider",
        spider_root=root,
        sample_path=sample_path,
        query_timeout_s=30.0,
        model_name="fake-model",
        runs=1,
        max_retries=0,
        label="spider_test",
        results_root=results_dir,
        client_factory=factory,
    )

    # SP0003 has gold_error so it is excluded: 2/3 correct (SP0000, SP0001)
    assert summary["gold_error_ids"] == ["SP0003"]
    assert summary["scored_records"] == 3
    assert summary["strict"]["mean_acc"] == pytest.approx(2 / 3)
    assert "db_one" in summary["per_db"] and "db_two" in summary["per_db"]

    raw_text = (results_dir / "raw" / "spider_test" / "runs.jsonl").read_text(encoding="utf-8")
    md_text = (results_dir / "summary" / "spider_test.md").read_text(encoding="utf-8")
    assert "UNIQUE_Q0_COUNT_ITEMS" not in raw_text
    assert "nonexistent_col" not in raw_text
    assert "CC BY-SA 4.0" in md_text
    assert "Yu et al., 2018" in md_text
    assert "public benchmark" in md_text
