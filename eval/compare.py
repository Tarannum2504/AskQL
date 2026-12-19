from collections import Counter
import itertools
import math
import numbers
import pandas as pd

_NULL_SENTINEL = ("__null__", None)


def _normalize_value(value, float_decimals: int):
    if value is None:
        return _NULL_SENTINEL
    try:
        if pd.isna(value):
            return _NULL_SENTINEL
    except (TypeError, ValueError):
        pass

    if isinstance(value, bool):
        return ("bool", value)
    if isinstance(value, (numbers.Real,)):
        fval = float(value)
        if math.isnan(fval):
            return _NULL_SENTINEL
        rounded = round(fval, float_decimals)
        if rounded == 0.0:
            rounded = 0.0
        return ("num", rounded)
    if isinstance(value, str):
        return ("str", value)
    return ("other", str(value))


def _normalize_rows(df: pd.DataFrame, col_indices: tuple[int, ...], float_decimals: int) -> list[tuple]:
    rows = []
    for row in df.itertuples(index=False, name=None):
        rows.append(tuple(_normalize_value(row[idx], float_decimals) for idx in col_indices))
    return rows


def _rows_equal(gold_rows: list[tuple], pred_rows: list[tuple], order_matters: bool) -> bool:
    if order_matters:
        return gold_rows == pred_rows
    return Counter(gold_rows) == Counter(pred_rows)


def compare_results(
    gold_df: pd.DataFrame,
    pred_df: pd.DataFrame,
    order_matters: bool = False,
    float_decimals: int = 4,
    mode: str = "strict",
) -> bool:
    if mode not in ("strict", "lenient"):
        raise ValueError(f"Unsupported mode {mode!r}; expected 'strict' or 'lenient'.")

    if gold_df is None or pred_df is None:
        return False

    g_rows = len(gold_df)
    p_rows = len(pred_df)
    g_cols = len(gold_df.columns)
    p_cols = len(pred_df.columns)

    if g_rows != p_rows:
        return False

    if g_rows == 0 and p_rows == 0:
        if mode == "strict":
            return g_cols == p_cols
        return True

    if mode == "strict" and g_cols != p_cols:
        return False
    if mode == "lenient" and p_cols < g_cols:
        return False

    gold_norm = _normalize_rows(gold_df, tuple(range(g_cols)), float_decimals)

    if mode == "strict":
        if g_cols <= 7:
            mappings = itertools.permutations(range(p_cols))
        else:
            mappings = [tuple(range(g_cols))]
    else:
        if p_cols <= 7:
            mappings = itertools.permutations(range(p_cols), g_cols)
        else:
            mappings = [tuple(range(g_cols))]

    for col_map in mappings:
        pred_norm = _normalize_rows(pred_df, col_map, float_decimals)
        if _rows_equal(gold_norm, pred_norm, order_matters):
            return True
    return False
