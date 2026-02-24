"""
Number formatting utilities for display in Dash tables.

Mirrors R's fmt_full_usd(), fmt_small(), .fmt_metric_value(), pct_delta().
"""

import math


def fmt_full_usd(x) -> str:
    """Format as full USD with comma separators."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return ""
    return f"{x:,.0f}"


def fmt_small(x, digits: int = 4) -> str:
    """Format small numbers to fixed decimal places."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return ""
    return f"{x:.{digits}f}"


def fmt_percent(x) -> str:
    """Format as percentage with one decimal."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return ""
    return f"{x:.1%}"


def fmt_metric_value(x, metric: str, scale: str) -> str:
    """Route to appropriate formatter based on metric type and scale."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return ""
    if metric in ("str_in", "str_out", "str_tot") and scale == "usd":
        return fmt_full_usd(x)
    if metric == "closeness_pct":
        return fmt_percent(x)
    if metric == "closeness_z":
        return fmt_small(x, digits=3)
    return fmt_small(x, digits=4)


def fmt_millions(x) -> str:
    """Format as millions with 'M' suffix."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return ""
    x_m = round(x / 1e6)
    return f"{x_m:,}M"


def pct_delta(first, last) -> float:
    """Compute percentage change: (last - first) / |first|."""
    if first is None or last is None:
        return float("nan")
    try:
        f = float(first)
        l = float(last)
        if not math.isfinite(f) or abs(f) == 0:
            return float("nan")
        return (l - f) / abs(f)
    except (ValueError, TypeError):
        return float("nan")


def units_label(metric: str, scale: str) -> str:
    """Return a human-readable units string for a metric."""
    from config import METRIC_DICTIONARY
    info = METRIC_DICTIONARY.get(metric, {})
    units = info.get("units", "")
    if metric in ("str_in", "str_out", "str_tot"):
        return "USD (full values)" if scale == "usd" else "share"
    return units


def metric_label(metric: str) -> str:
    """Return the display label for a metric."""
    from config import METRIC_DICTIONARY
    info = METRIC_DICTIONARY.get(metric, {})
    return info.get("label", metric)
