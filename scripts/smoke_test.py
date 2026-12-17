import os
import sys
from pathlib import Path
import pandas as pd

# Allow running directly via `python scripts/smoke_test.py`
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from askql_engine.data_loader import dataframes_to_sqlite, prepare_connection
from askql_engine.llm_client import LLMClient


def main() -> None:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit("GEMINI_API_KEY environment variable is not set.")

    df = pd.DataFrame({"id": [1, 2, 3], "city": ["A", "B", "C"], "fare": [10.0, 20.0, 30.0]})
    conn = dataframes_to_sqlite({"data_table": df})
    schema_str = prepare_connection(conn)
    model = os.environ.get("ASKQL_MODEL", "gemini-3.8-flash")
    client = LLMClient(api_key, model_name=model)
    result_df, llm_response, error_msg = client.execute_with_retry(
        conn, schema_str, "", "How many rows are there?"
    )

    if error_msg:
        raise SystemExit(f"Smoke test failed: {error_msg}")

    print("SQL:", llm_response.get("sql"))
    print("Result:")
    print(result_df)


if __name__ == "__main__":
    main()
