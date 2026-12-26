import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from askql_engine.data_loader import open_sqlite_readonly, prepare_connection
from askql_engine.db_guard import run_read_query
from eval.spider import load_spider_dev

DEFAULT_GOLD = REPO_ROOT / "eval" / "gold" / "smart_bus_eval_gold.json"
DEFAULT_DB = REPO_ROOT / "data" / "smart_bus_eval.db"
DEFAULT_SPIDER_ROOT = REPO_ROOT / "eval" / "data" / "spider"


def _load_item_lookup(
    benchmark: str,
    gold_path: Path,
    db_path: Path,
    spider_root: Path | None,
    sample_path: Path | None,
) -> dict[str, dict]:
    if benchmark == "spider":
        if spider_root is None or not Path(spider_root).exists():
            raise SystemExit(
                f"Spider root not found ({spider_root}). Pass --spider-root PATH."
            )
        if sample_path is None or not Path(sample_path).exists():
            raise SystemExit(
                f"Spider sample file not found ({sample_path}). Pass --sample PATH."
            )
        dev_items = load_spider_dev(spider_root)
        sample = json.loads(sample_path.read_text(encoding="utf-8"))
        lookup: dict[str, dict] = {}
        for entry in sample["items"]:
            idx = int(entry["dev_index"])
            src = dev_items[idx]
            qid = f"SP{idx:04d}"
            lookup[qid] = {
                "id": qid,
                "question": src["question"],
                "gold_sql": src["query"],
                "db_path": src["db_path"],
            }
        return lookup

    items = json.loads(gold_path.read_text(encoding="utf-8"))
    return {
        it["id"]: {
            "id": it["id"],
            "question": it["question"],
            "gold_sql": it["gold_sql"],
            "db_path": db_path,
        }
        for it in items
    }


def _auto_hint(gold_df, pred_df, pred_err: str | None) -> str:
    if pred_err:
        if "exceeded the limit" in pred_err.lower() and "rows" in pred_err.lower():
            return "row cap hit"
        return "SQL error"
    if pred_df is None or gold_df is None:
        return "missing result"
    if len(pred_df) == 0 and len(gold_df) > 0:
        return "predicted result empty"
    if len(gold_df.columns) != len(pred_df.columns):
        return f"different column count (gold={len(gold_df.columns)}, pred={len(pred_df.columns)})"
    if len(gold_df) != len(pred_df):
        return f"different row count (gold={len(gold_df)}, pred={len(pred_df)})"
    return "value or order mismatch"


def show_failures(
    label: str,
    benchmark: str | None = None,
    gold_path: Path = DEFAULT_GOLD,
    db_path: Path = DEFAULT_DB,
    spider_root: Path | None = None,
    sample_path: Path | None = None,
    ids: list[str] | None = None,
    limit: int | None = None,
    results_root: Path | None = None,
) -> Path:
    out_root = results_root or (REPO_ROOT / "eval" / "results")
    raw_dir = out_root / "raw" / label
    raw_path = raw_dir / "runs.jsonl"
    if not raw_path.exists():
        raise FileNotFoundError(f"Runs file not found: {raw_path}")

    summary_path = out_root / "summary" / f"{label}.json"
    summary_data = (
        json.loads(summary_path.read_text(encoding="utf-8"))
        if summary_path.exists()
        else {}
    )
    resolved_benchmark = benchmark or summary_data.get("benchmark") or "gold"

    if resolved_benchmark == "spider":
        sp_meta = summary_data.get("spider") or {}
        if spider_root is None:
            if sp_meta.get("spider_root"):
                spider_root = Path(sp_meta["spider_root"])
            elif DEFAULT_SPIDER_ROOT.exists():
                spider_root = DEFAULT_SPIDER_ROOT
        if sample_path is None:
            if sp_meta.get("sample_path"):
                sample_path = Path(sp_meta["sample_path"])
            elif sp_meta.get("sample_seed") is not None and sp_meta.get("sample_n") is not None:
                candidate = (
                    REPO_ROOT
                    / "eval"
                    / "gold"
                    / f"spider_dev_sample_seed{sp_meta['sample_seed']}_n{sp_meta['sample_n']}.json"
                )
                if candidate.exists():
                    sample_path = candidate

    records = [
        json.loads(line)
        for line in raw_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    lookup = _load_item_lookup(resolved_benchmark, gold_path, db_path, spider_root, sample_path)

    by_q: dict[str, list[dict]] = {}
    for rec in records:
        by_q.setdefault(rec["question_id"], []).append(rec)

    failing_qids = []
    for qid, recs in by_q.items():
        completed_recs = [r for r in recs if r.get("status") == "completed"]
        if any(not r.get("correct_strict") for r in completed_recs):
            failing_qids.append(qid)

    if ids:
        wanted = set(ids)
        failing_qids = [q for q in failing_qids if q in wanted]
    if limit is not None:
        failing_qids = failing_qids[:limit]

    primary_blocks: list[str] = []
    empty_gold_blocks: list[str] = []

    for qid in failing_qids:
        recs = by_q[qid]
        completed_recs = [r for r in recs if r.get("status") == "completed"]
        failed_recs = [r for r in completed_recs if not r.get("correct_strict")]
        err_kinds = sorted({r.get("error_kind") or "none" for r in failed_recs})
        distinct_sqls = list(dict.fromkeys(r.get("final_sql") for r in failed_recs if r.get("final_sql")))

        if qid not in lookup:
            raise SystemExit(f"Question ID {qid!r} not found in source data.")
        item = lookup[qid]
        conn = open_sqlite_readonly(item["db_path"])
        gold_df = None
        pred_df = None
        pred_err = None
        try:
            prepare_connection(conn)
            if item["gold_sql"]:
                gold_df = run_read_query(conn, item["gold_sql"])
            if distinct_sqls:
                try:
                    pred_df = run_read_query(conn, distinct_sqls[0])
                except Exception as exc:
                    pred_err = str(exc)
            else:
                pred_err = f"no SQL generated (error_kinds={err_kinds})"
        finally:
            conn.close()

        is_empty_gold = any(r.get("gold_empty") for r in completed_recs) or (
            gold_df is not None and len(gold_df) == 0
        )
        empty_tag = " [gold empty: excluded from the primary score]" if is_empty_gold else ""
        hint = _auto_hint(gold_df, pred_df, pred_err)
        block = [
            f"## {qid} ({len(failed_recs)}/{len(completed_recs)} failed runs){empty_tag}",
            f"- **Error kinds:** {err_kinds}",
            f"- **Hint:** {hint}",
            f"- **Question:** {item['question']}",
            f"- **Gold SQL:** `{item['gold_sql']}`",
            "- **Distinct failing predicted SQLs:**",
        ]
        for s in distinct_sqls or ["<none>"]:
            block.append(f"  - `{s}`")
        block.append("- **Gold result (3 rows):**")
        block.append("```text")
        block.append(gold_df.head(3).to_string(index=False) if gold_df is not None else "<none>")
        block.append("```")
        block.append("- **Predicted result (first failing SQL, 3 rows):**")
        block.append("```text")
        if pred_err:
            block.append(f"ERROR: {pred_err}")
        elif pred_df is not None:
            block.append(pred_df.head(3).to_string(index=False))
        else:
            block.append("<none>")
        block.append("```")
        block.append("")

        if is_empty_gold:
            empty_gold_blocks.extend(block)
        else:
            primary_blocks.extend(block)

    lines = [f"# Failures Report: {label}", ""]
    lines.extend(primary_blocks)
    if empty_gold_blocks:
        lines.extend(["## Empty-Gold Failures (excluded from primary score)", ""])
        lines.extend(empty_gold_blocks)

    out_path = raw_dir / "failures.md"
    out_path.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"Saved failures report to: {out_path}")
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Show failing questions from an eval run.")
    parser.add_argument("--label", required=True)
    parser.add_argument("--benchmark", choices=["gold", "spider"], default=None)
    parser.add_argument("--gold", default=str(DEFAULT_GOLD))
    parser.add_argument("--db", default=str(DEFAULT_DB))
    parser.add_argument("--spider-root", default=None)
    parser.add_argument("--sample", default=None)
    parser.add_argument("--ids", default=None, help="Comma-separated question IDs")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    q_ids = [q.strip() for q in args.ids.split(",") if q.strip()] if args.ids else None
    show_failures(
        label=args.label,
        benchmark=args.benchmark,
        gold_path=Path(args.gold),
        db_path=Path(args.db),
        spider_root=Path(args.spider_root) if args.spider_root else None,
        sample_path=Path(args.sample) if args.sample else None,
        ids=q_ids,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
