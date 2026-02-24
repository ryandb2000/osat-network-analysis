"""
Data cleaning: country name normalisation and 3-year period averaging.

Mirrors the logic in R's Precompute 12xALL.R lines 29-98.
"""

import pandas as pd
import numpy as np

from config import (
    COUNTRY_NAME_MAP,
    OSAT_CAPITAL_HS,
    PERIODS,
    PERIOD_LABELS,
    FOCUS_COUNTRY_NAMES,
)


def normalise_country(name: str) -> str:
    """Map Comtrade country name variants to canonical names."""
    if pd.isna(name):
        return name
    cleaned = str(name).strip()
    return COUNTRY_NAME_MAP.get(cleaned, cleaned)


def clean_raw_data(df: pd.DataFrame) -> pd.DataFrame:
    """
    Clean raw Comtrade data:
    - Normalise country names
    - Filter to Capital HS codes only
    - Remove self-loops
    - Standardise flow direction labels
    """
    if df.empty:
        return df

    df = df.copy()
    df["reporting_country"] = df["reporting_country"].apply(normalise_country)
    df["trade_partner"] = df["trade_partner"].apply(normalise_country)

    # Standardise flow direction to Export/Import
    flow_map = {
        "Export": "Export",
        "Exports": "Export",
        "export": "Export",
        "Re-Export": "Export",
        "Re-exports": "Export",
        "Import": "Import",
        "Imports": "Import",
        "import": "Import",
        "Re-Import": "Import",
        "Re-imports": "Import",
    }
    df["flow_direction"] = df["flow_direction"].map(flow_map).fillna(df["flow_direction"])

    # Filter to Capital HS codes
    df = df[df["hs_code"].isin(OSAT_CAPITAL_HS)].copy()

    # Remove self-loops
    df = df[df["reporting_country"] != df["trade_partner"]].copy()

    # Drop rows with missing trade values
    df = df.dropna(subset=["trade_value_usd"])
    df = df[df["trade_value_usd"] > 0].copy()

    return df.reset_index(drop=True)


def assign_periods(df: pd.DataFrame) -> pd.DataFrame:
    """
    Assign each row to a 3-year period based on its year.
    Rows outside any defined period are dropped.
    """
    def _get_period(year):
        for p in PERIODS:
            if p["start"] <= year <= p["end"]:
                return p["label"]
        return None

    df = df.copy()
    df["period_label"] = df["year"].apply(_get_period)
    df = df.dropna(subset=["period_label"])
    return df


def compute_period_averages(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute 3-year averaged trade values per (period, reporter, partner, flow, HS code),
    then collapse across HS codes and compute within-reporter shares.

    Returns DataFrame (avg3_bucket_edges) with columns:
        period_label, reporting_country, trade_partner, flow_direction,
        bucket, avg_trade_value_usd, share_norm
    """
    if df.empty:
        return pd.DataFrame(columns=[
            "period_label", "reporting_country", "trade_partner",
            "flow_direction", "bucket", "avg_trade_value_usd", "share_norm",
        ])

    df = assign_periods(df)

    # Average at HS code granularity within each period
    avg_by_hs = (
        df.groupby(
            ["period_label", "reporting_country", "trade_partner",
             "flow_direction", "hs_code"],
            as_index=False,
        )
        .agg(
            years_in_period=("year", "nunique"),
            sum_value=("trade_value_usd", "sum"),
        )
    )
    avg_by_hs["avg_value_usd"] = np.where(
        avg_by_hs["years_in_period"] > 0,
        avg_by_hs["sum_value"] / avg_by_hs["years_in_period"],
        np.nan,
    )
    avg_by_hs["bucket"] = "Capital"

    # Collapse across HS codes -> edge-level averages
    edges = (
        avg_by_hs.groupby(
            ["period_label", "reporting_country", "trade_partner",
             "flow_direction", "bucket"],
            as_index=False,
        )
        .agg(avg_trade_value_usd=("avg_value_usd", "sum"))
    )

    # Compute within-reporter share normalisation
    reporter_totals = (
        edges.groupby(
            ["period_label", "reporting_country", "flow_direction", "bucket"],
            as_index=False,
        )
        .agg(total_reporter_usd=("avg_trade_value_usd", "sum"))
    )

    edges = edges.merge(
        reporter_totals,
        on=["period_label", "reporting_country", "flow_direction", "bucket"],
        how="left",
    )

    edges["share_norm"] = np.where(
        edges["total_reporter_usd"] > 0,
        edges["avg_trade_value_usd"] / edges["total_reporter_usd"],
        0.0,
    )
    edges = edges.drop(columns=["total_reporter_usd"])

    return edges.reset_index(drop=True)


def run_cleaning_pipeline(raw_df: pd.DataFrame) -> pd.DataFrame:
    """Full pipeline: clean -> period average -> share normalisation."""
    cleaned = clean_raw_data(raw_df)
    return compute_period_averages(cleaned)
