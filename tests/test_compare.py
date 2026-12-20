import math
import time
import pandas as pd

from eval.compare import compare_results


def test_int_vs_float_and_tolerance():
    g = pd.DataFrame({"a": [1, 0.12345]})
    p = pd.DataFrame({"x": [1.0, 0.12349]})
    assert compare_results(g, p, float_decimals=4) is True


def test_nan_equals_none():
    g = pd.DataFrame({"a": [None, 2.0]})
    p = pd.DataFrame({"x": [math.nan, 2]})
    assert compare_results(g, p) is True


def test_column_permutation_and_extra_column():
    g = pd.DataFrame({"a": [1, 2], "b": ["x", "y"]})
    p_perm = pd.DataFrame({"c2": ["y", "x"], "c1": [2, 1]})
    assert compare_results(g, p_perm, mode="strict") is True

    p_extra = pd.DataFrame({"c2": ["y", "x"], "extra": [99, 88], "c1": [2, 1]})
    assert compare_results(g, p_extra, mode="strict") is False
    assert compare_results(g, p_extra, mode="lenient") is True


def test_duplicates_and_order_matters():
    g = pd.DataFrame({"a": [1, 1, 2]})
    p_diff_mult = pd.DataFrame({"a": [1, 2, 2]})
    assert compare_results(g, p_diff_mult, order_matters=False) is False

    p_reordered = pd.DataFrame({"a": [2, 1, 1]})
    assert compare_results(g, p_reordered, order_matters=False) is True
    assert compare_results(g, p_reordered, order_matters=True) is False


def test_empty_results_and_case_sensitive_strings():
    g_empty = pd.DataFrame({"a": [], "b": []})
    p_empty_same = pd.DataFrame({"x": [], "y": []})
    p_empty_extra = pd.DataFrame({"x": [], "y": [], "z": []})
    assert compare_results(g_empty, p_empty_same, mode="strict") is True
    assert compare_results(g_empty, p_empty_extra, mode="strict") is False
    assert compare_results(g_empty, p_empty_extra, mode="lenient") is True

    g_str = pd.DataFrame({"s": ["Safe"]})
    p_str = pd.DataFrame({"s": ["safe"]})
    assert compare_results(g_str, p_str) is False


def test_wide_result_performance():
    n_rows = 2000
    g = pd.DataFrame({f"c{i}": list(range(i * n_rows, (i + 1) * n_rows)) for i in range(9)})
    p_strict = g[[f"c{i}" for i in reversed(range(9))]].copy()
    p_lenient = p_strict.copy()
    p_lenient["extra"] = list(range(n_rows))

    t0 = time.monotonic()
    assert compare_results(g, p_strict, mode="strict") is True
    assert compare_results(g, p_lenient, mode="lenient") is True
    elapsed = time.monotonic() - t0
    assert elapsed < 2.0
