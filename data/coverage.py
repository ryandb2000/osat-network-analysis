"""
90% cumulative coverage selection for 12x12 focus country visualisation edges.

Mirrors Precompute 12xALL.R lines 248-334.
For each reporter within the 12x12 subset, keeps edges by descending weight
until cumulative share >= 90%, always keeping at least the top edge.
"""

import pandas as pd
import numpy as np

from config import FOCUS_COUNTRY_NAMES, COVERAGE_PCT


def select_coverage_edges(
    edges_df: pd.DataFrame,
    coverage_pct: float = COVERAGE_PCT,
    focus_countries: list = None,
) -> pd.DataFrame:
    """
    Apply 90% cumulative coverage selection within 12x12 focus countries.

    Parameters
    ----------
    edges_df : Directed edge DataFrame with columns:
               period_label, bucket, flow_direction, from, to, weight
    coverage_pct : Cumulative share threshold (default 0.90)
    focus_countries : List of focus country names (default FOCUS_COUNTRY_NAMES)

    Returns
    -------
    Filtered edge DataFrame containing only the selected edges.
    """
    if focus_countries is None:
        focus_countries = FOCUS_COUNTRY_NAMES

    df = edges_df[edges_df["bucket"] == "Capital"].copy()

    # Determine reporter and partner based on flow direction
    df["reporter"] = np.where(
        df["flow_direction"] == "Import", df["to"], df["from"]
    )
    df["partner"] = np.where(
        df["flow_direction"] == "Import", df["from"], df["to"]
    )

    # Restrict to 12x12 focus countries
    df = df[
        df["reporter"].isin(focus_countries) &
        df["partner"].isin(focus_countries)
    ].copy()

    if df.empty:
        return df.drop(columns=["reporter", "partner"])

    # Sort descending by weight within each group
    df = df.sort_values(
        ["period_label", "flow_direction", "reporter", "weight"],
        ascending=[True, True, True, False],
    )

    # Compute cumulative coverage within each (period, flow, reporter) group
    # Using explicit loop for pandas 3.x compatibility
    kept_indices = []

    for _keys, group in df.groupby(["period_label", "flow_direction", "reporter"]):
        total = group["weight"].sum()
        w_clean = group["weight"].fillna(0)
        cumsum = w_clean.cumsum()
        prev_cumsum = cumsum.shift(1, fill_value=0)

        if total > 0:
            frac = cumsum / total
            prev_frac = prev_cumsum / total
        else:
            frac = pd.Series(0.0, index=group.index)
            prev_frac = pd.Series(0.0, index=group.index)

        for i, idx in enumerate(group.index):
            keep = (
                (i == 0) or
                (not np.isfinite(total) or total <= 0) or
                (frac.loc[idx] <= coverage_pct) or
                (prev_frac.loc[idx] < coverage_pct)
            )
            if keep:
                kept_indices.append(idx)

    result = df.loc[kept_indices].drop(columns=["reporter", "partner"])
    return result.reset_index(drop=True)


def build_viz_edges(edge_sets: dict) -> pd.DataFrame:
    """
    Build the combined 12x12 coverage-selected edges for visualisation.
    Combines USD and Intensity scales.

    Parameters
    ----------
    edge_sets : dict from edge_builder.build_all_edges()

    Returns
    -------
    DataFrame with columns: scale, flow_direction, period_label, from, to, weight
    """
    edges_usd_cov = select_coverage_edges(edge_sets["edges_usd_all"])
    edges_int_cov = select_coverage_edges(edge_sets["edges_int_all"])

    # Safety: ensure only focus countries
    focus = FOCUS_COUNTRY_NAMES
    edges_usd_cov = edges_usd_cov[
        edges_usd_cov["from"].isin(focus) & edges_usd_cov["to"].isin(focus)
    ].copy()
    edges_int_cov = edges_int_cov[
        edges_int_cov["from"].isin(focus) & edges_int_cov["to"].isin(focus)
    ].copy()

    edges_usd_cov["scale"] = "usd"
    edges_int_cov["scale"] = "int"

    combined = pd.concat([edges_usd_cov, edges_int_cov], ignore_index=True)
    return combined[["scale", "flow_direction", "period_label", "from", "to", "weight"]].copy()
