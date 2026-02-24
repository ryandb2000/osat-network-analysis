"""
Conditional cell styling for Dash DataTable.

Mirrors R's delta_style() and .delta_palette for green/red delta colouring.
"""

import math

from config import DELTA_PALETTE


def delta_bg_color(value, tol: float = 1e-12) -> str:
    """Return background colour for a delta value."""
    if value is None or (isinstance(value, float) and not math.isfinite(value)):
        return ""
    if abs(value) < tol:
        return ""
    return DELTA_PALETTE["pos"] if value > 0 else DELTA_PALETTE["neg"]


def build_delta_styles(
    data: list[dict],
    columns: list[str],
    tol: float = 1e-12,
) -> list[dict]:
    """
    Build style_data_conditional list for Dash DataTable.
    Highlights cells with green (positive) or red (negative) backgrounds.

    Parameters
    ----------
    data : list of row dicts (the DataTable data)
    columns : column names to apply delta styling to
    tol : tolerance for "no change"

    Returns
    -------
    list of style_data_conditional entries
    """
    styles = []
    for row_idx, row in enumerate(data):
        for col in columns:
            val = row.get(col)
            if val is None:
                continue
            try:
                v = float(val)
            except (ValueError, TypeError):
                continue
            if not math.isfinite(v) or abs(v) < tol:
                continue
            bg = DELTA_PALETTE["pos"] if v > 0 else DELTA_PALETTE["neg"]
            styles.append({
                "if": {"row_index": row_idx, "column_id": col},
                "backgroundColor": bg,
            })
    return styles


def build_period_delta_styles(
    data: list[dict],
    period_columns: list[str],
    tol: float = 1e-12,
) -> list[dict]:
    """
    Build conditional styles that compare adjacent period columns.
    Highlights period cells based on the change from the previous period.
    Skips the first period column (no previous to compare).
    """
    styles = []
    for row_idx, row in enumerate(data):
        for i in range(1, len(period_columns)):
            col = period_columns[i]
            prev_col = period_columns[i - 1]
            curr = row.get(col)
            prev = row.get(prev_col)
            if curr is None or prev is None:
                continue
            try:
                c = float(curr)
                p = float(prev)
            except (ValueError, TypeError):
                continue
            if not math.isfinite(c) or not math.isfinite(p):
                continue
            delta = c - p
            if abs(delta) < tol:
                continue
            bg = DELTA_PALETTE["pos"] if delta > 0 else DELTA_PALETTE["neg"]
            styles.append({
                "if": {"row_index": row_idx, "column_id": col},
                "backgroundColor": bg,
            })
    return styles
