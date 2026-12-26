import pandas as pd

MAX_PIE_CATEGORIES = 8
MAX_BAR_CATEGORIES = 20
MAX_LINE_POINTS = 200


def choose_chart(
    df: pd.DataFrame | None,
    suggested_chart: str | None = None,
    x_axis: str | None = None,
    y_axis: str | None = None,
) -> dict | None:
    """
    Pure chart-specification selector (no Streamlit, no Plotly).
    Returns a dict describing the chart type and column names, or a dict with
    type=None and a "reason" when the data cannot be charted.
    """
    if df is None or df.empty:
        return {"type": None, "reason": "No rows to chart"}

    if len(df) == 1 and len(df.columns) == 1:
        return {"type": "metric", "value": str(df.columns[0])}

    cols = [str(c).strip() for c in df.columns]
    cols_lower = {c.lower(): c for c in cols}
    numeric_cols = [str(c).strip() for c in df.select_dtypes(include=["number"]).columns]
    categorical_cols = [c for c in cols if c not in numeric_cols]

    real_x = cols_lower.get(str(x_axis).strip().lower()) if x_axis else None
    real_y = cols_lower.get(str(y_axis).strip().lower()) if y_axis else None

    if not real_x:
        real_x = categorical_cols[0] if categorical_cols else (numeric_cols[0] if numeric_cols else None)

    if not real_y and numeric_cols:
        avail_y = [c for c in numeric_cols if c != real_x]
        if avail_y:
            real_y = avail_y[0]
        elif real_x not in numeric_cols:
            real_y = numeric_cols[0]

    chart_type = (suggested_chart or "").strip().lower()
    if chart_type in ("", "none"):
        if real_x and real_y and real_y in numeric_cols:
            chart_type = "bar"
        elif real_x and real_x in numeric_cols:
            chart_type = "histogram"
        else:
            return {"type": None, "reason": "No numeric column to chart"}

    if chart_type == "scatter":
        if real_x in numeric_cols and real_y in numeric_cols and real_x != real_y:
            return {"type": "scatter", "x": real_x, "y": real_y}
        if real_y in numeric_cols and real_x:
            chart_type = "bar"
        elif real_x in numeric_cols:
            chart_type = "histogram"
        else:
            return {"type": None, "reason": "No numeric column to chart"}

    if chart_type == "histogram":
        num_col = real_x if real_x in numeric_cols else (real_y if real_y in numeric_cols else (numeric_cols[0] if numeric_cols else None))
        if not num_col:
            return {"type": None, "reason": "No numeric column to chart"}
        return {"type": "histogram", "x": num_col}

    if not real_y or real_y not in numeric_cols:
        if real_x in numeric_cols:
            return {"type": "histogram", "x": real_x}
        return {"type": None, "reason": "No numeric column to chart"}

    if not real_x:
        return {"type": None, "reason": "No x-axis column to chart"}

    if chart_type == "pie":
        n_cats = int(df[real_x].nunique(dropna=False))
        if n_cats <= MAX_PIE_CATEGORIES:
            return {"type": "pie", "x": real_x, "y": real_y}
        chart_type = "bar"

    if chart_type == "line":
        return {
            "type": "line",
            "x": real_x,
            "y": real_y,
            "sort_by": real_x,
            "sort_order": "asc",
            "max_points": MAX_LINE_POINTS,
            "truncated_points": len(df) > MAX_LINE_POINTS,
        }

    # Default / bar
    n_cats = int(df[real_x].nunique(dropna=False))
    return {
        "type": "bar",
        "x": real_x,
        "y": real_y,
        "sort_by": real_y,
        "sort_order": "desc",
        "max_categories": MAX_BAR_CATEGORIES,
        "truncated_categories": n_cats > MAX_BAR_CATEGORIES,
    }
