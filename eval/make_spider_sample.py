import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from eval.spider import load_spider_dev

DEFAULT_OUT = REPO_ROOT / "eval" / "gold" / "spider_dev_sample_seed42_n150.json"


def make_spider_sample(root: Path, n: int, seed: int, out_path: Path) -> dict:
    dev_items = load_spider_dev(root)
    if n > len(dev_items):
        raise ValueError(f"Requested n={n} exceeds dev.json size ({len(dev_items)}).")

    dev_sha256 = hashlib.sha256((Path(root) / "dev.json").read_bytes()).hexdigest()
    indices = sorted(random.Random(seed).sample(range(len(dev_items)), n))

    sample_items = [
        {"dev_index": idx, "db_id": dev_items[idx]["db_id"]}
        for idx in indices
    ]
    db_counts = dict(sorted(Counter(it["db_id"] for it in sample_items).items()))

    payload = {
        "benchmark": "spider",
        "split": "dev",
        "seed": seed,
        "n": n,
        "dev_json_sha256": dev_sha256,
        "db_counts": db_counts,
        "items": sample_items,
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Create a deterministic Spider dev sample manifest (IDs only).")
    parser.add_argument("--root", required=True, help="Path to Spider dataset root")
    parser.add_argument("--n", type=int, default=150)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--out", default=str(DEFAULT_OUT))
    args = parser.parse_args()

    payload = make_spider_sample(Path(args.root), args.n, args.seed, Path(args.out))
    print(f"Wrote {payload['n']} sample items across {len(payload['db_counts'])} DBs to {args.out}")


if __name__ == "__main__":
    main()
