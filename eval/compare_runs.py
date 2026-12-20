import argparse
import json
import sys
from pathlib import Path

import numpy as np

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))


def _load_scored_by_q(jsonl_path: Path) -> dict[str, list[dict]]:
    records = [
        json.loads(line)
        for line in jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_q: dict[str, list[dict]] = {}
    for rec in records:
        if rec.get("status") == "completed" and not rec.get("gold_empty"):
            by_q.setdefault(str(rec["question_id"]), []).append(rec)
    return by_q


def _load_meta(summary_path: Path) -> dict:
    if not summary_path.exists():
        return {"model": "unknown", "max_retries": "unknown", "git_commit": "unknown"}
    data = json.loads(summary_path.read_text(encoding="utf-8"))
    return {
        "model": data.get("model", "unknown"),
        "max_retries": data.get("max_retries", "unknown"),
        "git_commit": data.get("git_commit", "unknown"),
    }


def _paired_bootstrap_ci(diffs: list[float], seed: int, n_boot: int = 10_000) -> tuple[float, float]:
    if not diffs:
        return 0.0, 0.0
    arr = np.asarray(diffs, dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(arr), size=(n_boot, len(arr)))
    means = arr[idx].mean(axis=1)
    lo, hi = np.percentile(means, [2.5, 97.5])
    return float(lo), float(hi)


def compare_runs(
    label_a: str,
    label_b: str,
    seed: int = 42,
    out_path: Path | None = None,
    results_root: Path | None = None,
) -> dict:
    root = results_root or (REPO_ROOT / "eval" / "results")
    raw_a = root / "raw" / label_a / "runs.jsonl"
    raw_b = root / "raw" / label_b / "runs.jsonl"
    if not raw_a.exists():
        raise FileNotFoundError(f"Missing runs.jsonl for {label_a}: {raw_a}")
    if not raw_b.exists():
        raise FileNotFoundError(f"Missing runs.jsonl for {label_b}: {raw_b}")

    by_a = _load_scored_by_q(raw_a)
    by_b = _load_scored_by_q(raw_b)
    common_ids = sorted(set(by_a.keys()) & set(by_b.keys()))

    a_strict_means = [float(np.mean([1.0 if r["correct_strict"] else 0.0 for r in by_a[q]])) for q in common_ids]
    b_strict_means = [float(np.mean([1.0 if r["correct_strict"] else 0.0 for r in by_b[q]])) for q in common_ids]
    a_lenient_means = [float(np.mean([1.0 if r["correct_lenient"] else 0.0 for r in by_a[q]])) for q in common_ids]
    b_lenient_means = [float(np.mean([1.0 if r["correct_lenient"] else 0.0 for r in by_b[q]])) for q in common_ids]

    diffs_pp = [(a - b) * 100.0 for a, b in zip(a_strict_means, b_strict_means)]
    mean_diff_pp = float(np.mean(diffs_pp)) if diffs_pp else 0.0
    ci_lo, ci_hi = _paired_bootstrap_ci(diffs_pp, seed=seed)

    a_better = sum(1 for d in diffs_pp if d > 1e-12)
    b_better = sum(1 for d in diffs_pp if d < -1e-12)
    equal = len(diffs_pp) - a_better - b_better

    meta_a = _load_meta(root / "summary" / f"{label_a}.json")
    meta_b = _load_meta(root / "summary" / f"{label_b}.json")

    result = {
        "label_a": label_a,
        "label_b": label_b,
        "n_questions": len(common_ids),
        "a_strict_acc": float(np.mean(a_strict_means)) if a_strict_means else 0.0,
        "b_strict_acc": float(np.mean(b_strict_means)) if b_strict_means else 0.0,
        "a_lenient_acc": float(np.mean(a_lenient_means)) if a_lenient_means else 0.0,
        "b_lenient_acc": float(np.mean(b_lenient_means)) if b_lenient_means else 0.0,
        "diff_pp": mean_diff_pp,
        "ci_95_pp": [ci_lo, ci_hi],
        "a_better": a_better,
        "b_better": b_better,
        "equal": equal,
    }

    target_out = out_path or (root / "summary" / f"compare_{label_a}_vs_{label_b}.md")
    target_out.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        f"# Paired Comparison: {label_a} vs {label_b}",
        "",
        "## Run Metadata",
        f"- **{label_a}:** model=`{meta_a['model']}`, max_retries=`{meta_a['max_retries']}`, git_commit=`{meta_a['git_commit']}`",
        f"- **{label_b}:** model=`{meta_b['model']}`, max_retries=`{meta_b['max_retries']}`, git_commit=`{meta_b['git_commit']}`",
        f"- **Questions paired (scored & non-empty in both):** {result['n_questions']}",
        "",
        "## Results",
        f"- **{label_a}:** strict={result['a_strict_acc'] * 100:.1f}%, lenient={result['a_lenient_acc'] * 100:.1f}%",
        f"- **{label_b}:** strict={result['b_strict_acc'] * 100:.1f}%, lenient={result['b_lenient_acc'] * 100:.1f}%",
        f"- **Difference ({label_a} - {label_b}, strict):** {mean_diff_pp:+.2f} pp (95% paired bootstrap CI: [{ci_lo:+.2f}, {ci_hi:+.2f}] pp)",
        f"- **Per-question wins:** {label_a} better={a_better}, {label_b} better={b_better}, equal={equal}",
        "",
        "## Paired Question IDs",
        f"- `{common_ids}`",
    ]
    md = "\n".join(lines) + "\n"
    target_out.write_text(md, encoding="utf-8")
    print(md)
    print(f"Saved comparison to: {target_out}")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Paired bootstrap comparison between two eval runs.")
    parser.add_argument("label_a")
    parser.add_argument("label_b")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()

    compare_runs(
        label_a=args.label_a,
        label_b=args.label_b,
        seed=args.seed,
        out_path=Path(args.out) if args.out else None,
    )


if __name__ == "__main__":
    main()
