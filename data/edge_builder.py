"""
Construct oriented trade edges for network analysis.

Mirrors Precompute 12xALL.R lines 195-247:
  - Export edges: from=reporter, to=partner
  - Import edges: from=partner, to=reporter
  - Both edges: undirected sum of Export + Import

Built for both USD (absolute) and Intensity (share-normalised) weight scales.
"""

import pandas as pd
import numpy as np

from config import FOCUS_COUNTRY_NAMES


def _num_clean(s: pd.Series) -> pd.Series:
    """Coerce to numeric, replace non-finite with NaN."""
    s = pd.to_numeric(s, errors="coerce")
    return s.where(np.isfinite(s), np.nan)


def build_oriented_edges(
    avg3_edges: pd.DataFrame,
    flow: str,
    weight_col: str,
) -> pd.DataFrame:
    """
    Build directed edges for a single flow direction.

    Parameters
    ----------
    avg3_edges : DataFrame with period_label, reporting_country, trade_partner,
                 flow_direction, bucket, and weight columns.
    flow : "Export" or "Import"
    weight_col : column name for edge weight ("avg_trade_value_usd" or "share_norm")

    Returns
    -------
    DataFrame with columns: period_label, bucket, flow_direction, from, to, weight
    """
    subset = avg3_edges[
        (avg3_edges["flow_direction"] == flow) &
        (avg3_edges["bucket"] == "Capital")
    ].copy()

    if flow == "Export":
        result = pd.DataFrame({
            "period_label": subset["period_label"],
            "bucket": subset["bucket"],
            "flow_direction": flow,
            "from": subset["reporting_country"],
            "to": subset["trade_partner"],
            "weight": _num_clean(subset[weight_col]),
        })
    elif flow == "Import":
        result = pd.DataFrame({
            "period_label": subset["period_label"],
            "bucket": subset["bucket"],
            "flow_direction": flow,
            "from": subset["trade_partner"],
            "to": subset["reporting_country"],
            "weight": _num_clean(subset[weight_col]),
        })
    else:
        raise ValueError(f"flow must be 'Export' or 'Import', got '{flow}'")

    return result.reset_index(drop=True)


def build_both_edges(
    avg3_edges: pd.DataFrame,
    weight_col: str,
) -> pd.DataFrame:
    """
    Build undirected "Both" edges by summing Export + Import magnitudes
    for each (period, reporter, partner) pair.
    """
    capital = avg3_edges[avg3_edges["bucket"] == "Capital"].copy()

    both = (
        capital
        .groupby(
            ["period_label", "reporting_country", "trade_partner", "bucket"],
            as_index=False,
        )
        .agg(weight=(weight_col, "sum"))
    )

    result = pd.DataFrame({
        "period_label": both["period_label"],
        "bucket": both["bucket"],
        "flow_direction": "Both",
        "from": both["reporting_country"],
        "to": both["trade_partner"],
        "weight": _num_clean(both["weight"]),
    })

    return result.reset_index(drop=True)


def build_all_edges(avg3_edges: pd.DataFrame) -> dict:
    """
    Build all edge DataFrames for both USD and Intensity scales.

    Returns dict with keys:
        edges_usd_all, edges_int_all, edges_both_usd, edges_both_int
    """
    # USD scale (absolute trade values)
    edges_usd_export = build_oriented_edges(avg3_edges, "Export", "avg_trade_value_usd")
    edges_usd_import = build_oriented_edges(avg3_edges, "Import", "avg_trade_value_usd")
    edges_usd_all = pd.concat([edges_usd_export, edges_usd_import], ignore_index=True)

    # Intensity scale (share-normalised)
    edges_int_export = build_oriented_edges(avg3_edges, "Export", "share_norm")
    edges_int_import = build_oriented_edges(avg3_edges, "Import", "share_norm")
    edges_int_all = pd.concat([edges_int_export, edges_int_import], ignore_index=True)
    # Shares must be >= 0
    edges_int_all["weight"] = edges_int_all["weight"].clip(lower=0)

    # Both (undirected)
    edges_both_usd = build_both_edges(avg3_edges, "avg_trade_value_usd")
    edges_both_int = build_both_edges(avg3_edges, "share_norm")
    edges_both_int["weight"] = edges_both_int["weight"].clip(lower=0)

    return {
        "edges_usd_all": edges_usd_all,
        "edges_int_all": edges_int_all,
        "edges_both_usd": edges_both_usd,
        "edges_both_int": edges_both_int,
    }
