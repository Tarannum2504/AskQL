import json
from pathlib import Path


def load_spider_dev(root: str | Path) -> list[dict]:
    """
    Loads Spider dev.json from `root` and validates that each referenced
    database file exists at root/database/<db_id>/<db_id>.sqlite.
    """
    root_path = Path(root)
    dev_path = root_path / "dev.json"
    if not dev_path.exists():
        raise FileNotFoundError(f"Spider dev.json not found at {dev_path}")

    raw_items = json.loads(dev_path.read_text(encoding="utf-8"))
    items: list[dict] = []
    checked_dbs: set[str] = set()

    for idx, entry in enumerate(raw_items):
        db_id = entry["db_id"]
        db_path = root_path / "database" / db_id / f"{db_id}.sqlite"
        if db_id not in checked_dbs:
            if not db_path.exists():
                raise FileNotFoundError(f"Missing Spider database for db_id={db_id!r}: {db_path}")
            checked_dbs.add(db_id)

        items.append(
            {
                "dev_index": idx,
                "db_id": db_id,
                "question": entry["question"],
                "query": entry["query"],
                "db_path": db_path,
            }
        )
    return items
