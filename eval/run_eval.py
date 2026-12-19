import argparse
import hashlib
import json
import os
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
from eval.compare import compare_results

DEFAULT_GOLD = REPO_ROOT / "eval" / "gold" / "smart_bus_eval_gold.json"
DEFAULT_DB = REPO_ROOT / "data" / "smart_bus_eval.db"
BACKOFF_SCHEDULE_S = (2.0, 5.0, 15.0)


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


def _load_existing_pairs(jsonl_path: Path) -> set[tuple[int, str]]:
    if not jsonl_path.exists():
        return set()
    done: set[tuple[int, str]] = set()
    for line in jsonl_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        done.add((int(rec["run"]), str(rec["question_id"])))
    return done


def run_evaluation(
    gold_path: Path,
    db_path: Path,
    model_name: str,
    runs: int,
    max_retries: int,
    label: str,
    seed: int = 42,
    include_drafts: bool = False,
    question_ids: list[str] | None = None,
    limit: int | None = None,
    sleep_s: float = 0.0,
    resume: bool = False,
    yes: bool = False,
    max_calls: int = 400,
    infra_reruns: int = 3,
    pricing_path: Path | None = None,
    results_root: Path | None = None,
    client_factory=None,
    sleep_fn=time.sleep,
) -> dict:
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

    done_pairs = _load_existing_pairs(raw_path) if resume else set()
    if not resume and raw_path.exists():
        raw_path.unlink()

    for run_idx in range(1, runs + 1):
        for item in selected:
            qid = item["id"]
            if (run_idx, qid) in done_pairs:
                continue

            infra_attempts = 0
            pred_df = None
            err_msg = None
            stats = {}

            while True:
                conn = open_sqlite_readonly(db_path)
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

                if stats.get("error_kind") == "api" and infra_attempts < infra_reruns:
                    delay = BACKOFF_SCHEDULE_S[min(infra_attempts, len(BACKOFF_SCHEDULE_S) - 1)]
                    sleep_fn(delay)
                    infra_attempts += 1
                    continue
                break

            is_infra_failed = stats.get("error_kind") == "api"
            status_val = "infra_failed" if is_infra_failed else "completed"

            gold_conn = open_sqlite_readonly(db_path)
            try:
                prepare_connection(gold_conn)
                gold_df = run_read_query(gold_conn, item["gold_sql"])
            finally:
                gold_conn.close()

            executed_ok = pred_df is not None and err_msg is None and not is_infra_failed
            first_attempt_ok = executed_ok and (stats.get("sql_retries") == 0)
            correct_strict = (
                compare_results(gold_df, pred_df, order_matters=item["order_matters"], mode="strict")
                if executed_ok
                else False
            )
            correct_lenient = (
                compare_results(gold_df, pred_df, order_matters=item["order_matters"], mode="lenient")
                if executed_ok
                else False
            )

            record = {
                "run": run_idx,
                "question_id": qid,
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
                "executed_ok": executed_ok,
                "first_attempt_ok": first_attempt_ok,
                "correct_strict": correct_strict,
                "correct_lenient": correct_lenient,
                "pred_rows": len(pred_df) if pred_df is not None else None,
                "gold_rows": len(gold_df),
                "infra_reruns": infra_attempts,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
            with raw_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(record) + "\n")

            if sleep_s > 0:
                sleep_fn(sleep_s)

    records = [
        json.loads(line)
        for line in (raw_path.read_text(encoding="utf-8").splitlines() if raw_path.exists() else [])
        if line.strip()
    ]
    summary = _build_summary(
        records=records,
        gold_path=Path(gold_path),
        db_path=Path(db_path),
        model_name=model_name,
        runs=runs,
        max_retries=max_retries,
        label=label,
        seed=seed,
        include_drafts=include_drafts,
        approved_count=approved_count,
        draft_count=draft_count,
        pricing=pricing,
    )
    summary_dir = out_root / "summary"
    summary_dir.mkdir(parents=True, exist_ok=True)
    (summary_dir / f"{label}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (summary_dir / f"{label}.md").write_text(_render_summary_md(summary), encoding="utf-8")
    return summary


def _build_summary(
    records: list[dict],
    gold_path: Path,
    db_path: Path,
    model_name: str,
    runs: int,
    max_retries: int,
    label: str,
    seed: int,
    include_drafts: bool,
    approved_count: int,
    draft_count: int,
    pricing: dict | None,
) -> dict:
    scored = [r for r in records if r["status"] != "infra_failed"]
    infra_failed = [r for r in records if r["status"] == "infra_failed"]

    per_run = {}
    unreliable_runs = []
    for r_idx in range(1, runs + 1):
        run_recs = [r for r in records if r["run"] == r_idx]
        run_scored = [r for r in run_recs if r["status"] != "infra_failed"]
        run_infra = [r for r in run_recs if r["status"] == "infra_failed"]
        total_attempts = sum(r.get("attempts", 0) for r in run_recs)
        infra_rate = (len(run_infra) / total_attempts) if total_attempts else 0.0
        reliable = infra_rate <= 0.05
        if not reliable:
            unreliable_runs.append(r_idx)
        per_run[str(r_idx)] = {
            "scored": len(run_scored),
            "infra_failed": len(run_infra),
            "strict_acc": (sum(1 for r in run_scored if r["correct_strict"]) / len(run_scored)) if run_scored else 0.0,
            "lenient_acc": (sum(1 for r in run_scored if r["correct_lenient"]) / len(run_scored)) if run_scored else 0.0,
            "reliable": reliable,
        }

    q_strict: dict[str, list[float]] = {}
    q_lenient: dict[str, list[float]] = {}
    by_cat: dict[str, list[dict]] = {}
    for r in scored:
        q_strict.setdefault(r["question_id"], []).append(1.0 if r["correct_strict"] else 0.0)
        q_lenient.setdefault(r["question_id"], []).append(1.0 if r["correct_lenient"] else 0.0)
        by_cat.setdefault(r["category"], []).append(r)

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

    error_kinds: dict[str, int] = {}
    for r in records:
        k = r.get("error_kind") or "none"
        error_kinds[k] = error_kinds.get(k, 0) + 1

    latencies = [r["latency_s"] for r in records if r.get("latency_s") is not None]
    p_toks = [r["prompt_tokens"] for r in records if r.get("prompt_tokens") is not None]
    o_toks = [r["output_tokens"] for r in records if r.get("output_tokens") is not None]
    t_toks = [r["thought_tokens"] for r in records if r.get("thought_tokens") is not None]

    mean_p = float(np.mean(p_toks)) if p_toks else None
    mean_o = float(np.mean(o_toks)) if o_toks else None
    mean_t = float(np.mean(t_toks)) if t_toks else None

    est_cost_per_q = None
    if pricing and mean_p is not None and mean_o is not None:
        est_cost_per_q = (
            (mean_p / 1_000_000.0) * pricing["input_per_1m"]
            + (mean_o / 1_000_000.0) * pricing["output_per_1m"]
        )

    return {
        "label": label,
        "model": model_name,
        "date": datetime.now(timezone.utc).isoformat(),
        "git_commit": _git_commit(),
        "gold_sha256": _sha256(gold_path),
        "db_sha256": _sha256(db_path),
        "comparison_settings": {"float_decimals": 4, "modes": ["strict", "lenient"]},
        "questions_total": approved_count + draft_count,
        "questions_approved": approved_count,
        "questions_draft": draft_count,
        "drafts_included": include_drafts,
        "runs": runs,
        "max_retries": max_retries,
        "seed": seed,
        "disclaimer": "Results on this database are for analysis and demo, not the headline accuracy claim.",
        "scored_records": len(scored),
        "infra_failed_count": len(infra_failed),
        "unreliable_runs": unreliable_runs,
        "per_run": per_run,
        "strict": {"mean_acc": strict_mean, "ci_95": list(strict_ci)},
        "lenient": {"mean_acc": lenient_mean, "ci_95": list(lenient_ci)},
        "per_category": per_category,
        "valid_sql_rate": (sum(1 for r in scored if r["executed_ok"]) / len(scored)) if scored else 0.0,
        "first_attempt_valid_rate": (sum(1 for r in scored if r["first_attempt_ok"]) / len(scored)) if scored else 0.0,
        "mean_sql_retries": float(np.mean([r["sql_retries"] for r in scored])) if scored else 0.0,
        "error_kind_counts": error_kinds,
        "latency_s": {
            "mean": float(np.mean(latencies)) if latencies else 0.0,
            "median": float(np.median(latencies)) if latencies else 0.0,
            "p95": float(np.percentile(latencies, 95)) if latencies else 0.0,
        },
        "tokens_mean": {"prompt": mean_p, "output": mean_o, "thought": mean_t},
        "estimated_cost_per_question_usd": est_cost_per_q,
    }


def _render_summary_md(s: dict) -> str:
    lines = [
        f"# Evaluation Summary: {s['label']}",
        "",
        f"> {s['disclaimer']}",
        "",
        "## Configuration",
        f"- **Model:** `{s['model']}`",
        f"- **Date (UTC):** {s['date']}",
        f"- **Git commit:** `{s['git_commit']}`",
        f"- **Gold SHA-256:** `{s['gold_sha256']}`",
        f"- **DB SHA-256:** `{s['db_sha256']}`",
        f"- **Comparison settings:** `float_decimals=4`, modes=`strict, lenient`",
        f"- **Questions:** {s['questions_approved']} approved, {s['questions_draft']} draft (drafts included: `{s['drafts_included']}`)",
        f"- **Runs / max_retries / seed:** {s['runs']} / {s['max_retries']} / {s['seed']}",
        "",
        "## Headline Accuracy (excluding `infra_failed`)",
        f"- **Strict accuracy (mean over runs):** {s['strict']['mean_acc'] * 100:.1f}% (95% bootstrap CI: [{s['strict']['ci_95'][0] * 100:.1f}%, {s['strict']['ci_95'][1] * 100:.1f}%])",
        f"- **Lenient accuracy (mean over runs):** {s['lenient']['mean_acc'] * 100:.1f}% (95% bootstrap CI: [{s['lenient']['ci_95'][0] * 100:.1f}%, {s['lenient']['ci_95'][1] * 100:.1f}%])",
        f"- **Valid-SQL rate:** {s['valid_sql_rate'] * 100:.1f}%",
        f"- **First-attempt valid rate:** {s['first_attempt_valid_rate'] * 100:.1f}%",
        f"- **Mean sql_retries:** {s['mean_sql_retries']:.2f}",
        f"- **Infra-failed records:** {s['infra_failed_count']} (unreliable runs: {s['unreliable_runs'] or 'none'})",
        "",
        "## Per-Run Breakdown",
        "| Run | Scored | Infra Failed | Strict Acc | Lenient Acc | Reliable |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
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
    parser.add_argument("--gold", default=str(DEFAULT_GOLD))
    parser.add_argument("--db", default=str(DEFAULT_DB))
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
    parser.add_argument("--yes", action="store_true")
    parser.add_argument("--max-calls", type=int, default=400)
    parser.add_argument("--infra-reruns", type=int, default=3)
    parser.add_argument("--pricing", default=None)
    args = parser.parse_args()

    if not args.model:
        raise SystemExit("Model must be provided via --model or ASKQL_MODEL.")

    q_ids = [q.strip() for q in args.questions.split(",") if q.strip()] if args.questions else None
    run_evaluation(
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
        yes=args.yes,
        max_calls=args.max_calls,
        infra_reruns=args.infra_reruns,
        pricing_path=Path(args.pricing) if args.pricing else None,
    )


if __name__ == "__main__":
    main()
