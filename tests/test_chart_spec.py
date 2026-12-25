import pandas as pd

from askql_engine.chart_spec import choose_chart


def test_empty_dataframe_returns_none_with_reason():
    res = choose_chart(pd.DataFrame({"a": [], "b": []}), "bar", "a", "b")
    assert res["type"] is None
    assert "reason" in res


def test_scalar_1x1_returns_metric():
    df = pd.DataFrame({"total_buses": [10]})
    assert choose_chart(df, "bar") == {"type": "metric", "value": "total_buses"}


def test_case_insensitive_columns_and_pie_limit():
    df_small = pd.DataFrame({"Status": [f"s{i}" for i in range(8)], "Count": list(range(8))})
    res_pie = choose_chart(df_small, "pie", "status", "count")
    assert res_pie == {"type": "pie", "x": "Status", "y": "Count"}

    df_large = pd.DataFrame({"Status": [f"s{i}" for i in range(9)], "Count": list(range(9))})
    res_bar = choose_chart(df_large, "pie", "status", "count")
    assert res_bar["type"] == "bar"
    assert res_bar["x"] == "Status"
    assert res_bar["y"] == "Count"


def test_line_chart_sorts_ascending_by_x_and_caps_at_200():
    df = pd.DataFrame({"trip_date": [f"2026-01-{i:03d}" for i in range(205)], "pax": list(range(205))})
    res = choose_chart(df, "line", "trip_date", "pax")
    assert res["type"] == "line"
    assert res["sort_by"] == "trip_date"
    assert res["sort_order"] == "asc"
    assert res["max_points"] == 200
    assert res["truncated_points"] is True


def test_bar_chart_truncates_categories_over_20():
    df = pd.DataFrame({"cat": [f"c{i}" for i in range(25)], "val": list(range(25))})
    res = choose_chart(df, "bar", "cat", "val")
    assert res["type"] == "bar"
    assert res["max_categories"] == 20
    assert res["truncated_categories"] is True


def test_scatter_and_histogram_and_no_numeric():
    df_two_num = pd.DataFrame({"a": [1, 2, 3], "b": [4.0, 5.0, 6.0]})
    assert choose_chart(df_two_num, "scatter", "a", "b") == {"type": "scatter", "x": "a", "y": "b"}

    df_one_num = pd.DataFrame({"score": [10, 20, 30]})
    df_one_num_multi = pd.DataFrame({"label": ["a", "b"], "score": [10, 20]})
    assert choose_chart(df_one_num_multi, "histogram", "score") == {"type": "histogram", "x": "score"}

    df_text_only = pd.DataFrame({"name": ["Alice", "Bob"], "city": ["NY", "LA"]})
    res_none = choose_chart(df_text_only, "bar", "name", "city")
    assert res_none["type"] is None
    assert "No numeric column" in res_none["reason"]
