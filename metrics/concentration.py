"""
HHI and ENP concentration metrics.

Mirrors Precompute 12xALL.R lines 439-488.
Per-reporter concentration across the 11 other focus country partners
within the 12x12 subset.
"""

import numpy as np
import pandas as pd

from config import FOCUS_COUNTRY_NAMES


def compute_hhi_enp(
    avg3_edges: pd.DataFrame,
    scale: str,
    focus_countries: list = None,
) -> pd.DataFrame:
    """
    Compute HHI and ENP for one weight scale.

    Parameters
    ----------
    avg3_edges : The period-averaged edge DataFrame with columns:
                 period_label, reporting_country, trade_partner,
                 flow_direction, bucket, avg_trade_value_usd, share_norm
    scale : "usd" or "int"
    focus_countries : list of 12 focus country names

    Returns
    -------
    DataFrame (long) with columns:
        scale, country, period_label, flow_direction, bucket, metric, value
    """
    if focus_countries is None:
        focus_countries = FOCUS_COUNTRY_NAMES

    val_col = "avg_trade_value_usd" if scale == "usd" else "share_norm"

    # Filter to 12x12 focus pairs
    edges = avg3_edges[
        (avg3_edges["bucket"] == "Capital") &
        (avg3_edges["reporting_country"].isin(focus_countries)) &
        (avg3_edges["trade_partner"].isin(focus_countries)) &
        (avg3_edges["reporting_country"] != avg3_edges["trade_partner"])
    ].copy()

    if edges.empty:
        return pd.DataFrame(columns=[
            "scale", "country", "period_label", "flow_direction",
            "bucket", "metric", "value",
        ])

    # Compute partner shares within 11 focus partners
    group_cols = ["period_label", "flow_direction", "reporting_country"]
    totals = (
        edges.groupby(group_cols, as_index=False)
        .agg(total_11=(val_col, "sum"))
    )

    edges = edges.merge(totals, on=group_cols, how="left")

    edges["s_ij"] = np.where(
        edges["total_11"] > 0,
        edges[val_col] / edges["total_11"],
        np.nan,
    )

    # HHI = sum(s_ij^2); ENP = 1/HHI
    per_country = (
        edges.groupby(group_cols, as_index=False)
        .agg(hhi=("s_ij", lambda x: np.nansum(x ** 2)))
    )

    per_country["enp"] = np.where(
        (np.isfinite(per_country["hhi"])) & (per_country["hhi"] > 0),
        1.0 / per_country["hhi"],
        np.nan,
    )

    # Pivot to long format
    hhi_rows = per_country[["period_label", "flow_direction", "reporting_country", "hhi"]].copy()
    hhi_rows = hhi_rows.rename(columns={"reporting_country": "country", "hhi": "value"})
    hhi_rows["metric"] = "hhi"

    enp_rows = per_country[["period_label", "flow_direction", "reporting_country", "enp"]].copy()
    enp_rows = enp_rows.rename(columns={"reporting_country": "country", "enp": "value"})
    enp_rows["metric"] = "enp"

    result = pd.concat([hhi_rows, enp_rows], ignore_index=True)
    result["scale"] = scale
    result["bucket"] = "Capital"

    return result[["scale", "country", "period_label", "flow_direction", "bucket", "metric", "value"]]


def compute_all_hhi_enp(avg3_edges: pd.DataFrame) -> pd.DataFrame:
    """Compute HHI/ENP for both USD and Intensity scales."""
    usd = compute_hhi_enp(avg3_edges, "usd")
    intensity = compute_hhi_enp(avg3_edges, "int")
    return pd.concat([usd, intensity], ignore_index=True)
