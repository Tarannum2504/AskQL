import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from askql_engine.data_loader import open_sqlite_readonly, prepare_connection
from askql_engine.db_guard import run_read_query
from askql_engine.llm_client import LLMClient
from askql_engine import prompt_engine
from eval.compare import compare_results
from eval.spider import load_spider_dev

DEFAULT_GOLD = REPO_ROOT / "eval" / "gold" / "smart_bus_eval_gold.json"
DEFAULT_DB = REPO_ROOT / "data" / "smart_bus_eval.db"
BACKOFF_SCHEDULE_S = (2.0, 5.0, 15.0)
SPIDER_CITATION = (
    'Yu et al., 2018, "Spider: A Large-Scale Human-Labeled Dataset for Complex '
    'and Cross-Domain Semantic Parsing and Text-to-SQL Task", EMNLP'
)
SPIDER_LICENCE = "CC BY-SA 4.0"
SPIDER_CONTAMINATION_CAVEAT = (
    "Spider 1.0 dev is a public benchmark, so models may have seen its schemas or questions during pretraining."
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _git_commit() -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=REPO_ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return "unknown"


def _bootstrap_ci(per_q_scores: list[float], seed: int, n_boot: int = 10_000) -> tuple[float, float]:
    if not per_q_scores:
        return 0.0, 0.0
    arr = np.asarray(per_q_scores, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = arr[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


def _load_existing_records(jsonl_path: Path) -> dict[tuple[int, str], dict]:
    if not jsonl_path.exists():
        return {}
    latest: dict[tuple[int, str], dict] = {}
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        latest[(int(rec["run"]), str(rec["question_id"]))] = rec
    return latest


def _upsert_jsonl_record(jsonl_path: Path, record: dict) -> None:
    key = (int(record["run"]), str(record["question_id"]))
    existing = []
    if jsonl_path.exists():
        for line in jsonl_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if (int(rec["run"]), str(rec["question_id"])) != key:
                existing.append(rec)
    existing.append(record)
    jsonl_path.write_text("".join(json.dumps(r) + "\n" for r in existing), encoding="utf-8")


def _load_spider_items(spider_root: Path, sample_path: Path) -> tuple[list[dict], dict]:
    dev_items = load_spider_dev(spider_root)
    sample = json.loads(sample_path.read_text(encoding="utf-8"))
    built = []
    for entry in sample["items"]:
        idx = int(entry["dev_index"])
        src = dev_items[idx]
        gold_sql = src["query"]
        built.append(
            {
                "id": f"SP{idx:04d}",
                "db_id": src["db_id"],
                "db_path": src["db_path"],
                "question": src["question"],
                "gold_sql": gold_sql,
                "category": "spider",
                "status": "approved",
                "order_matters": "order by" in gold_sql.lower(),
            }
        )
    meta = {
        "benchmark": sample.get("benchmark", "spider"),
        "split": sample.get("split", "dev"),
        "dev_json_sha256": _sha256(spider_root / "dev.json"),
        "sample_sha256": _sha256(sample_path),
        "sample_seed": sample.get("seed"),
        "sample_n": sample.get("n", len(built)),
    }
    return built, meta


def run_evaluation(
    gold_path: Path = DEFAULT_GOLD,
    db_path: Path = DEFAULT_DB,
    model_name: str = "",
    runs: int = 3,
    max_retries: int = 2,
    label: str = "eval",
    seed: int = 42,
    include_drafts: bool = False,
    question_ids: list[str] | None = None,
    limit: int | None = None,
    sleep_s: float = 0.0,
    resume: bool = False,
    overwrite: bool = False,
    yes: bool = False,
    max_calls: int = 400,
    infra_reruns: int = 3,
    pricing_path: Path | None = None,
    results_root: Path | None = None,
    client_factory=None,
    sleep_fn=time.sleep,
    benchmark: str = "gold",
    spider_root: Path | None = None,
    sample_path: Path | None = None,
    query_timeout_s: float = 5.0,
    rpm: float = 0.0,
    rate_limit_wait_s: float = 65.0,
    stop_after_calls: int = 0,
    max_consecutive_infra_failures: int = 3,
) -> dict:
    if benchmark not in ("gold", "spider"):
        raise ValueError(f"Unsupported benchmark {benchmark!r}; expected 'gold' or 'spider'.")

    os.environ["ASKQL_QUERY_TIMEOUT_S"] = str(query_timeout_s)
    if rpm > 0:
        os.environ["ASKQL_MIN_CALL_INTERVAL_S"] = str(60.0 / rpm)
    if (rpm > 0 or stop_after_calls > 0) and os.environ.get("ASKQL_MAX_ATTEMPTS", "2") != "1":
        print(
            "WARNING: ASKQL_MAX_ATTEMPTS is not '1'; hidden SDK retries also consume quota."
        )

    spider_meta = None
    if benchmark == "spider":
        if spider_root is None or sample_path is None:
            raise SystemExit("--spider-root and --sample are required when --benchmark spider.")
        all_items, spider_meta = _load_spider_items(Path(spider_root), Path(sample_path))
        approved_count = len(all_items)
        draft_count = 0
        selected = list(all_items)
    else:
        all_items = json.loads(Path(gold_path).read_text(encoding="utf-8"))
        approved_count = sum(1 for it in all_items if it.get("status") == "approved")
        draft_count = sum(1 for it in all_items if it.get("status") == "draft")
        selected = [it for it in all_items if include_drafts or it.get("status") == "approved"]

    if question_ids:
        wanted = set(question_ids)
        selected = [it for it in selected if it["id"] in wanted]
    if limit is not None:
        selected = selected[:limit]

    worst_case_calls = len(selected) * runs * (1 + max_retries)
    print(f"Planned worst-case model calls: {worst_case_calls} ({len(selected)} questions x {runs} runs x {1 + max_retries} max attempts)")
    if worst_case_calls > max_calls and not yes:
        raise SystemExit(
            f"Refusing to start: planned {worst_case_calls} calls exceeds --max-calls={max_calls}. Pass --yes to override."
        )

    api_key = os.environ.get("GEMINI_API_KEY", "")
    if client_factory is None and not api_key:
        raise SystemExit("GEMINI_API_KEY environment variable is not set.")

    pricing = json.loads(Path(pricing_path).read_text(encoding="utf-8")) if pricing_path else None
    out_root = results_root or (REPO_ROOT / "eval" / "results")
    raw_path = out_root / "raw" / label / "runs.jsonl"
    raw_path.parent.mkdir(parents=True, exist_ok=True)

    if raw_path.exists() and not resume and not overwrite:
        raise SystemExit(f"Refusing to overwrite existing {raw_path}. Pass --resume or --overwrite.")

    existing_records = _load_existing_records(raw_path) if resume else {}
    done_pairs = {
        k for k, r in existing_records.items() if r.get("status") in ("completed", "gold_error")
    }
    if overwrite and not resume and raw_path.exists():
        raw_path.unlink()

    eval_start = time.monotonic()
    total_pairs = runs * len(selected)
    done_count = 0
    infra_so_far = 0
    calls_made = 0
    consecutive_infra = 0
    stop_reason: str | None = None

    for run_idx in range(1, runs + 1):
        for item in selected:
            qid = item["id"]
            if (run_idx, qid) in done_pairs:
                done_count += 1
                continue

            item_db_path = Path(item.get("db_path") or db_path)
            infra_attempts = 0
            pred_df = None
            err_msg = None
            stats = {}

            while True:
                conn = open_sqlite_readonly(item_db_path)
                try:
                    schema_str = prepare_connection(conn)
                    client = (
                        client_factory(model_name)
                        if client_factory is not None
                        else LLMClient(api_key, model_name=model_name, mode="eval")
                    )
                    pred_df, _, err_msg = client.execute_with_retry(
                        conn, schema_str, "", item["question"], max_retries=max_retries
                    )
                    stats = client.last_stats or {}
                finally:
                    conn.close()

                calls_made += stats.get("attempts", 0)

                if stats.get("error_kind") == "api":
                    if stats.get("quota_scope") == "per_day":
                        stop_reason = "daily_quota"
                        break
                    if infra_attempts < infra_reruns:
                        if stats.get("api_status") == 429:
                            delay = rate_limit_wait_s
                        else:
                            delay = BACKOFF_SCHEDULE_S[min(infra_attempts, len(BACKOFF_SCHEDULE_S) - 1)]
                        sleep_fn(delay)
                        infra_attempts += 1
                        continue
                break

            is_infra_failed = stats.get("error_kind") == "api"
            if is_infra_failed:
                infra_so_far += 1
                consecutive_infra += 1
            else:
                consecutive_infra = 0

            gold_df = None
            gold_failed = False
            gold_conn = open_sqlite_readonly(item_db_path)
            try:
                prepare_connection(gold_conn)
                gold_df = run_read_query(gold_conn, item["gold_sql"])
            except Exception:
                gold_failed = True
            finally:
                gold_conn.close()

            if gold_failed:
                status_val = "gold_error"
            elif is_infra_failed:
                status_val = "infra_failed"
            else:
                status_val = "completed"

            executed_ok = pred_df is not None and err_msg is None and status_val == "completed"
            first_attempt_ok = executed_ok and (stats.get("sql_retries") == 0)
            correct_strict = (
                compare_results(gold_df, pred_df, order_matters=item["order_matters"], mode="strict")
                if executed_ok and gold_df is not None
                else False
            )
            correct_lenient = (
                compare_results(gold_df, pred_df, order_matters=item["order_matters"], mode="lenient")
                if executed_ok and gold_df is not None
                else False
            )

            record = {
                "run": run_idx,
                "question_id": qid,
                "db_id": item.get("db_id"),
                "category": item["category"],
                "order_matters": bool(item["order_matters"]),
                "status": status_val,
                "model": stats.get("model", model_name),
                "mode": stats.get("mode", "eval"),
                "attempts": stats.get("attempts", 0),
                "sql_retries": stats.get("sql_retries", 0),
                "latency_s": stats.get("latency_s", 0.0),
                "prompt_tokens": stats.get("prompt_tokens"),
                "output_tokens": stats.get("output_tokens"),
                "thought_tokens": stats.get("thought_tokens"),
                "final_sql": stats.get("final_sql"),
                "error_kind": stats.get("error_kind"),
                "api_status": stats.get("api_status"),
                "quota_scope": stats.get("quota_scope"),
                "executed_ok": executed_ok,
                "first_attempt_ok": first_attempt_ok,
                "correct_strict": correct_strict,
                "correct_lenient": correct_lenient,
                "pred_rows": len(pred_df) if pred_df is not None else None,
                "gold_rows": len(gold_df) if gold_df is not None else None,
                "gold_empty": (len(gold_df) == 0) if gold_df is not None else False,
                "infra_reruns": infra_attempts,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            if stats.get("error_kind") == "json" and stats.get("raw_reply") is not None:
                record["raw_reply"] = stats["raw_reply"]
            if stats.get("error_kind") == "api" and stats.get("api_message") is not None:
                record["api_message"] = stats["api_message"]
            _upsert_jsonl_record(raw_path, record)

            done_count += 1
            if done_count % 10 == 0 or done_count == total_pairs:
                elapsed_min = (time.monotonic() - eval_start) / 60.0
                rate = done_count / elapsed_min if elapsed_min > 0 else 0.0
                eta_min = ((total_pairs - done_count) / rate) if rate > 0 else 0.0
                print(
                    f"Progress: {done_count}/{total_pairs} | infra_failed={infra_so_far} "
                    f"| elapsed={elapsed_min:.1f}m | eta={eta_min:.1f}m"
                )

            if stop_reason == "daily_quota":
                break
            if max_consecutive_infra_failures > 0 and consecutive_infra >= max_consecutive_infra_failures:
                stop_reason = "consecutive_infra"
                break
            if stop_after_calls > 0 and calls_made >= stop_after_calls:
                stop_reason = "stop_after_calls"
                break

            if sleep_s > 0:
                sleep_fn(sleep_s)
        if stop_reason is not None:
            break

    records = [
        json.loads(line)
        for line in (raw_path.read_text(encoding="utf-8").splitlines() if raw_path.exists() else [])
        if line.strip()
    ]
    latest_by_pair = {
        (int(r["run"]), str(r["question_id"])): r for r in records
    }
    pending_question_runs = sum(
        1
        for r_idx in range(1, runs + 1)
        for item in selected
        if latest_by_pair.get((r_idx, item["id"]), {}).get("status") not in ("completed", "gold_error")
    )
    summary = _build_summary(
        records=records,
        benchmark=benchmark,
        gold_path=Path(gold_path) if benchmark == "gold" else None,
        db_path=Path(db_path) if benchmark == "gold" else None,
        spider_meta=spider_meta,
        model_name=model_name,
        runs=runs,
        max_retries=max_retries,
        label=label,
        seed=seed,
        include_drafts=include_drafts,
        approved_count=approved_count,
        draft_count=draft_count,
        pricing=pricing,
        rpm=rpm,
        pending_question_runs=pending_question_runs,
    )
    summary_dir = out_root / "summary"
    summary_dir.mkdir(parents=True, exist_ok=True)
    (summary_dir / f"{label}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (summary_dir / f"{label}.md").write_text(_render_summary_md(summary), encoding="utf-8")

    if stop_reason == "daily_quota":
        print("Daily quota exhausted. Continue after the quota resets with the same command plus --resume.")
    elif stop_reason == "consecutive_infra":
        print(
            f"Stopped: {max_consecutive_infra_failures} consecutive infrastructure failures. "
            "Check the quota page or service status, then continue with the same command plus --resume."
        )
    elif stop_reason == "stop_after_calls":
        print(f"Stopped after {calls_made} calls. Continue with the same command plus --resume.")

    return summary


def _build_summary(
    records: list[dict],
    benchmark: str,
    gold_path: Path | None,
    db_path: Path | None,
    spider_meta: dict | None,
    model_name: str,
    runs: int,
    max_retries: int,
    label: str,
    seed: int,
    include_drafts: bool,
    approved_count: int,
    draft_count: int,
    pricing: dict | None,
    rpm: float = 0.0,
    pending_question_runs: int = 0,
) -> dict:
    completed = [r for r in records if r["status"] == "completed"]
    empty_gold_ids = sorted({r["question_id"] for r in completed if r.get("gold_empty")})
    scored = [r for r in completed if not r.get("gold_empty")]
    infra_failed = [r for r in records if r["status"] == "infra_failed"]
    gold_errors = sorted({r["question_id"] for r in records if r["status"] == "gold_error"})

    per_run = {}
    unreliable_runs = []
    for r_idx in range(1, runs + 1):
        run_recs = [r for r in records if r["run"] == r_idx]
        run_scored = [r for r in run_recs if r["status"] == "completed" and not r.get("gold_empty")]
        run_infra = [r for r in run_recs if r["status"] == "infra_failed"]
        infra_rate = (len(run_infra) / len(run_recs)) if run_recs else 0.0
        reliable = infra_rate <= 0.05
        if not reliable:
            unreliable_runs.append(r_idx)
        per_run[str(r_idx)] = {
            "scored": len(run_scored),
            "infra_failed": len(run_infra),
            "strict_acc": (sum(1 for r in run_scored if r["correct_strict"]) / len(run_scored)) if run_scored else 0.0,
            "lenient_acc": (sum(1 for r in run_scored if r["correct_lenient"]) / len(run_scored)) if run_scored else 0.0,
            "reliable": reliable,
            "failed_question_ids": [r["question_id"] for r in run_scored if not r["correct_strict"]],
        }

    q_strict: dict[str, list[float]] = {}
    q_lenient: dict[str, list[float]] = {}
    by_cat: dict[str, list[dict]] = {}
    by_db: dict[str, list[dict]] = {}
    for r in scored:
        q_strict.setdefault(r["question_id"], []).append(1.0 if r["correct_strict"] else 0.0)
        q_lenient.setdefault(r["question_id"], []).append(1.0 if r["correct_lenient"] else 0.0)
        by_cat.setdefault(r["category"], []).append(r)
        if r.get("db_id"):
            by_db.setdefault(r["db_id"], []).append(r)

    per_q_strict_means = [float(np.mean(v)) for v in q_strict.values()]
    per_q_lenient_means = [float(np.mean(v)) for v in q_lenient.values()]

    strict_mean = float(np.mean([per_run[str(i)]["strict_acc"] for i in range(1, runs + 1)])) if runs else 0.0
    lenient_mean = float(np.mean([per_run[str(i)]["lenient_acc"] for i in range(1, runs + 1)])) if runs else 0.0
    strict_ci = _bootstrap_ci(per_q_strict_means, seed=seed)
    lenient_ci = _bootstrap_ci(per_q_lenient_means, seed=seed)

    per_category = {
        cat: {
            "n": len(recs),
            "strict_acc": sum(1 for r in recs if r["correct_strict"]) / len(recs),
            "lenient_acc": sum(1 for r in recs if r["correct_lenient"]) / len(recs),
        }
        for cat, recs in sorted(by_cat.items())
    }

    per_db = {
        db: {
            "n": len(recs),
            "strict_acc": sum(1 for r in recs if r["correct_strict"]) / len(recs),
            "lenient_acc": sum(1 for r in recs if r["correct_lenient"]) / len(recs),
        }
        for db, recs in sorted(by_db.items())
    }

    error_kinds: dict[str, int] = {}
    error_status_counts: dict[str, int] = {}
    for r in records:
        k = r.get("error_kind") or "none"
        error_kinds[k] = error_kinds.get(k, 0) + 1
        if r.get("api_status") is not None:
            st_key = str(r["api_status"])
            error_status_counts[st_key] = error_status_counts.get(st_key, 0) + 1

    latencies = [r["latency_s"] for r in records if r.get("latency_s") is not None]
    p_toks = [r["prompt_tokens"] for r in records if r.get("prompt_tokens") is not None]
    o_toks = [r["output_tokens"] for r in records if r.get("output_tokens") is not None]
    t_toks = [r["thought_tokens"] for r in records if r.get("thought_tokens") is not None]

    mean_p = float(np.mean(p_toks)) if p_toks else None
    mean_o = float(np.mean(o_toks)) if o_toks else None
    mean_t = float(np.mean(t_toks)) if t_toks else None

    est_cost_per_q = None
    if pricing and mean_p is not None and (mean_o is not None or mean_t is not None):
        total_out = (mean_o or 0.0) + (mean_t or 0.0)
        est_cost_per_q = (
            (mean_p / 1_000_000.0) * pricing["input_per_1m"]
            + (total_out / 1_000_000.0) * pricing["output_per_1m"]
        )

    questions_evaluated = list(dict.fromkeys(r["question_id"] for r in records))
    environment = {
        "ASKQL_TIMEOUT_S": os.environ.get("ASKQL_TIMEOUT_S", "30.0 (default)"),
        "ASKQL_MAX_ATTEMPTS": os.environ.get("ASKQL_MAX_ATTEMPTS", "2 (default)"),
        "ASKQL_QUERY_TIMEOUT_S": os.environ.get("ASKQL_QUERY_TIMEOUT_S", "5.0 (default)"),
        "ASKQL_MIN_CALL_INTERVAL_S": os.environ.get("ASKQL_MIN_CALL_INTERVAL_S", "0.0 (default)"),
        "rpm": rpm,
        "temperature": 0.2,
        "python_version": platform.python_version(),
        "packages": {
            "google-genai": importlib.metadata.version("google-genai"),
            "pandas": importlib.metadata.version("pandas"),
            "numpy": importlib.metadata.version("numpy"),
            "sqlparse": importlib.metadata.version("sqlparse"),
        },
    }

    summary = {
        "benchmark": benchmark,
        "label": label,
        "model": model_name,
        "date": datetime.now(timezone.utc).isoformat(),
        "git_commit": _git_commit(),
        "prompt_sha256": hashlib.sha256(prompt_engine.EVAL_SYSTEM_PROMPT.encode("utf-8")).hexdigest(),
        "environment": environment,
        "questions_evaluated": questions_evaluated,
        "gold_sha256": _sha256(gold_path) if gold_path else None,
        "db_sha256": _sha256(db_path) if db_path else None,
        "comparison_settings": {"float_decimals": 4, "modes": ["strict", "lenient"]},
        "questions_total": approved_count + draft_count,
        "questions_approved": approved_count,
        "questions_draft": draft_count,
        "drafts_included": include_drafts,
        "runs": runs,
        "max_retries": max_retries,
        "seed": seed,
        "disclaimer": (
            SPIDER_CONTAMINATION_CAVEAT
            if benchmark == "spider"
            else "Results on this database are for analysis and demo, not the headline accuracy claim."
        ),
        "scored_records": len(scored),
        "incomplete": pending_question_runs > 0,
        "pending_question_runs": pending_question_runs,
        "empty_gold_excluded_count": len(empty_gold_ids),
        "empty_gold_ids": empty_gold_ids,
        "including_empty_gold": {
            "scored_records": len(completed),
            "strict_acc": (sum(1 for r in completed if r["correct_strict"]) / len(completed)) if completed else 0.0,
            "lenient_acc": (sum(1 for r in completed if r["correct_lenient"]) / len(completed)) if completed else 0.0,
        },
        "infra_failed_count": len(infra_failed),
        "gold_error_ids": gold_errors,
        "unreliable_runs": unreliable_runs,
        "per_run": per_run,
        "strict": {"mean_acc": strict_mean, "ci_95": list(strict_ci)},
        "lenient": {"mean_acc": lenient_mean, "ci_95": list(lenient_ci)},
        "per_category": per_category,
        "per_db": per_db,
        "valid_sql_rate": (sum(1 for r in scored if r["executed_ok"]) / len(scored)) if scored else 0.0,
        "first_attempt_valid_rate": (sum(1 for r in scored if r["first_attempt_ok"]) / len(scored)) if scored else 0.0,
        "mean_sql_retries": float(np.mean([r["sql_retries"] for r in scored])) if scored else 0.0,
        "error_kind_counts": error_kinds,
        "error_status_counts": error_status_counts,
        "latency_s": {
            "mean": float(np.mean(latencies)) if latencies else 0.0,
            "median": float(np.median(latencies)) if latencies else 0.0,
            "p95": float(np.percentile(latencies, 95)) if latencies else 0.0,
        },
        "tokens_mean": {"prompt": mean_p, "output": mean_o, "thought": mean_t},
        "estimated_cost_per_question_usd": est_cost_per_q,
    }
    if spider_meta:
        summary["spider"] = {
            **spider_meta,
            "order_matters_rule": 'order_matters = ("order by" in gold_sql.lower())',
            "licence": SPIDER_LICENCE,
            "citation": SPIDER_CITATION,
        }
    return summary


def _render_summary_md(s: dict) -> str:
    title_suffix = " (INCOMPLETE - PARTIAL)" if s.get("incomplete") else ""
    partial_tag = " (partial)" if s.get("incomplete") else ""
    lines = [
        f"# Evaluation Summary: {s['label']}{title_suffix}",
        "",
        f"> {s['disclaimer']}",
        "",
        "## Configuration",
        f"- **Benchmark:** `{s['benchmark']}`",
        f"- **Model:** `{s['model']}`",
        f"- **Date (UTC):** {s['date']}",
        f"- **Git commit:** `{s['git_commit']}`",
        f"- **Prompt SHA-256:** `{s['prompt_sha256']}`",
        f"- **Incomplete:** `{s.get('incomplete', False)}` (pending question-runs: {s.get('pending_question_runs', 0)})",
    ]
    if s.get("spider"):
        sp = s["spider"]
        lines.extend(
            [
                f"- **Split:** `{sp['split']}` (seed={sp['sample_seed']}, n={sp['sample_n']})",
                f"- **dev.json SHA-256:** `{sp['dev_json_sha256']}`",
                f"- **Sample SHA-256:** `{sp['sample_sha256']}`",
                f"- **Order rule:** `{sp['order_matters_rule']}`",
                f"- **Licence:** {sp['licence']}",
                f"- **Citation:** {sp['citation']}",
            ]
        )
    else:
        lines.extend(
            [
                f"- **Gold SHA-256:** `{s['gold_sha256']}`",
                f"- **DB SHA-256:** `{s['db_sha256']}`",
                f"- **Questions:** {s['questions_approved']} approved, {s['questions_draft']} draft (drafts included: `{s['drafts_included']}`)",
            ]
        )

    lines.extend(
        [
            f"- **Comparison settings:** `float_decimals=4`, modes=`strict, lenient`",
            f"- **Runs / max_retries / seed:** {s['runs']} / {s['max_retries']} / {s['seed']}",
            "",
            f"## Headline Accuracy{partial_tag} (PRIMARY: excluding `infra_failed`, `gold_error`, and `gold_empty`)",
            f"- **Strict accuracy{partial_tag} (mean over runs):** {s['strict']['mean_acc'] * 100:.1f}% (95% bootstrap CI: [{s['strict']['ci_95'][0] * 100:.1f}%, {s['strict']['ci_95'][1] * 100:.1f}%])",
            f"- **Lenient accuracy{partial_tag} (mean over runs):** {s['lenient']['mean_acc'] * 100:.1f}% (95% bootstrap CI: [{s['lenient']['ci_95'][0] * 100:.1f}%, {s['lenient']['ci_95'][1] * 100:.1f}%])",
            f"- **Including empty-gold ({s['empty_gold_excluded_count']} excluded: {s['empty_gold_ids'] or 'none'}):** strict={s['including_empty_gold']['strict_acc'] * 100:.1f}%, lenient={s['including_empty_gold']['lenient_acc'] * 100:.1f}% (n={s['including_empty_gold']['scored_records']})",
            f"- **Valid-SQL rate:** {s['valid_sql_rate'] * 100:.1f}%",
            f"- **First-attempt valid rate:** {s['first_attempt_valid_rate'] * 100:.1f}%",
            f"- **Mean sql_retries:** {s['mean_sql_retries']:.2f}",
            f"- **Infra-failed records:** {s['infra_failed_count']} (unreliable runs: {s['unreliable_runs'] or 'none'})",
            f"- **Gold errors (excluded):** {s['gold_error_ids'] or 'none'}",
            "",
            "## Per-Run Breakdown",
            "| Run | Scored | Infra Failed | Strict Acc | Lenient Acc | Reliable |",
            "| --- | --- | --- | --- | --- | --- |",
        ]
    )
    for r_id, info in s["per_run"].items():
        lines.append(
            f"| {r_id} | {info['scored']} | {info['infra_failed']} | "
            f"{info['strict_acc'] * 100:.1f}% | {info['lenient_acc'] * 100:.1f}% | {info['reliable']} |"
        )
    lines.extend(
        [
            "",
            "## Per-Category Accuracy",
            "| Category | N | Strict Acc | Lenient Acc |",
            "| --- | --- | --- | --- |",
        ]
    )
    for cat, info in s["per_category"].items():
        lines.append(f"| {cat} | {info['n']} | {info['strict_acc'] * 100:.1f}% | {info['lenient_acc'] * 100:.1f}% |")

    if s.get("per_db"):
        lines.extend(
            [
                "",
                "## Per-Database Accuracy",
                "| Database | N | Strict Acc | Lenient Acc |",
                "| --- | --- | --- | --- |",
            ]
        )
        for db, info in s["per_db"].items():
            lines.append(f"| {db} | {info['n']} | {info['strict_acc'] * 100:.1f}% | {info['lenient_acc'] * 100:.1f}% |")

    lines.extend(
        [
            "",
            "## Latency, Tokens & Errors",
            f"- **Latency (s):** mean={s['latency_s']['mean']:.3f}, median={s['latency_s']['median']:.3f}, p95={s['latency_s']['p95']:.3f}",
            f"- **Mean tokens:** prompt={s['tokens_mean']['prompt']}, output={s['tokens_mean']['output']}, thought={s['tokens_mean']['thought']}",
            f"- **Estimated cost per question (USD):** {s['estimated_cost_per_question_usd']}",
            f"- **Error kind counts:** `{s['error_kind_counts']}`",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Text-to-SQL evaluation.")
    parser.add_argument("--benchmark", choices=["gold", "spider"], default="gold")
    parser.add_argument("--gold", default=str(DEFAULT_GOLD))
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--spider-root", default=None)
    parser.add_argument("--sample", default=None)
    parser.add_argument("--query-timeout-s", type=float, default=5.0)
    parser.add_argument("--model", default=os.environ.get("ASKQL_MODEL", ""))
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--label", required=True)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--include-drafts", action="store_true")
    parser.add_argument("--questions", default=None, help="Comma-separated question IDs")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--sleep-s", type=float, default=0.0)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--max-calls", type=int, default=400)
    parser.add_argument("--infra-reruns", type=int, default=3)
    parser.add_argument("--rpm", type=float, default=0.0)
    parser.add_argument("--rate-limit-wait-s", type=float, default=65.0)
    parser.add_argument("--stop-after-calls", type=int, default=0)
    parser.add_argument("--max-consecutive-infra-failures", type=int, default=3)
    parser.add_argument("--pricing", default=None)
    args = parser.parse_args()

    if not args.model:
        raise SystemExit("Model must be provided via --model or ASKQL_MODEL.")

    q_ids = [q.strip() for q in args.questions.split(",") if q.strip()] if args.questions else None
    summary = run_evaluation(
        gold_path=Path(args.gold),
        db_path=Path(args.db),
        model_name=args.model,
        runs=args.runs,
        max_retries=args.max_retries,
        label=args.label,
        seed=args.seed,
        include_drafts=args.include_drafts,
        question_ids=q_ids,
        limit=args.limit,
        sleep_s=args.sleep_s,
        resume=args.resume,
        overwrite=args.overwrite,
        yes=args.yes,
        max_calls=args.max_calls,
        infra_reruns=args.infra_reruns,
        pricing_path=Path(args.pricing) if args.pricing else None,
        benchmark=args.benchmark,
        spider_root=Path(args.spider_root) if args.spider_root else None,
        sample_path=Path(args.sample) if args.sample else None,
        query_timeout_s=args.query_timeout_s,
        rpm=args.rpm,
        rate_limit_wait_s=args.rate_limit_wait_s,
        stop_after_calls=args.stop_after_calls,
        max_consecutive_infra_failures=args.max_consecutive_infra_failures,
    )
    summary_md = REPO_ROOT / "eval" / "results" / "summary" / f"{args.label}.md"
    print(
        f"Summary written to: {summary_md}\n"
        f"Headline: strict={summary['strict']['mean_acc'] * 100:.1f}%, "
        f"lenient={summary['lenient']['mean_acc'] * 100:.1f}%, "
        f"scored={summary['scored_records']}, "
        f"json_errors={summary['error_kind_counts'].get('json', 0)}, "
        f"infra_failed={summary['infra_failed_count']}"
    )


if __name__ == "__main__":
    main()
