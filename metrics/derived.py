"""
Derived metrics and summary statistics.

Mirrors Precompute 12xALL.R lines 490-582:
  - closeness_z (z-score normalisation within period)
  - closeness_pct (percentile rank within period)
  - Cross-sectional stats: mean, median, IQR, SD per (scale, flow, period, metric)
  - Country longitudinal: wide format with first/last deltas
"""

import numpy as np
import pandas as pd
from scipy import stats as scipy_stats

from config import PERIOD_LABELS, FIRST_PERIOD, LAST_PERIOD


def build_metrics_panel(
    metrics_usd: pd.DataFrame,
    metrics_int: pd.DataFrame,
    hhi_enp_df: pd.DataFrame,
) -> pd.DataFrame:
    """
    Assemble the full metrics panel in long format.

    Combines per-node network metrics with HHI/ENP and closeness derivations.

    Returns
    -------
    DataFrame with columns:
        scale, country, period_label, flow_direction, bucket, metric, value
    """
    # Pivot network metrics to long format
    id_cols = ["country", "period_label", "flow_direction", "bucket", "scale"]
    metric_cols = [
        "deg_in", "deg_out", "deg_tot",
        "str_in", "str_out", "str_tot",
        "eigen", "closeness", "betweenness", "clustering", "core",
    ]

    combined_metrics = pd.concat([metrics_usd, metrics_int], ignore_index=True)
    panel = combined_metrics.melt(
        id_vars=id_cols,
        value_vars=metric_cols,
        var_name="metric",
        value_name="value",
    )

    # Add HHI/ENP rows
    panel = pd.concat([panel, hhi_enp_df], ignore_index=True)

    # Compute closeness_z (z-score within period)
    clo_base = panel[panel["metric"] == "closeness"].copy()
    if not clo_base.empty:
        group_cols = ["scale", "flow_direction", "period_label"]
        stats = (
            clo_base.groupby(group_cols, as_index=False)
            .agg(mean_clo=("value", "mean"), std_clo=("value", "std"))
        )
        clo_z = clo_base.merge(stats, on=group_cols, how="left")
        clo_z["value"] = np.where(
            (np.isfinite(clo_z["std_clo"])) & (clo_z["std_clo"] > 0),
            (clo_z["value"] - clo_z["mean_clo"]) / clo_z["std_clo"],
            np.nan,
        )
        clo_z["metric"] = "closeness_z"
        clo_z = clo_z.drop(columns=["mean_clo", "std_clo"])

        # Compute closeness_pct (percentile rank within period)
        clo_pct = clo_base.copy()
        clo_pct["value"] = (
            clo_pct.groupby(group_cols)["value"]
            .rank(pct=True, method="average")
        )
        # Adjust to match R's percent_rank (which is (rank - 1) / (n - 1))
        def _percent_rank(series):
            n = len(series)
            if n <= 1:
                return pd.Series(0.0, index=series.index)
            ranks = series.rank(method="average")
            return (ranks - 1) / (n - 1)

        clo_pct["value"] = (
            clo_pct.groupby(group_cols)["value"]
            .transform(lambda x: _percent_rank(x))
        )
        clo_pct["metric"] = "closeness_pct"

        panel = pd.concat([panel, clo_z, clo_pct], ignore_index=True)

    return panel.reset_index(drop=True)


def compute_cross_sectional(panel: pd.DataFrame) -> pd.DataFrame:
    """
    Compute cross-sectional summary statistics per (scale, flow, period, metric).

    Returns
    -------
    DataFrame with columns:
        scale, flow_direction, period_label, metric, mean, median, IQR, SD
    """
    group_cols = ["scale", "flow_direction", "period_label", "metric"]
    rows = []
    for keys, group in panel.groupby(group_cols):
        vals = group["value"].dropna().values
        row = dict(zip(group_cols, keys))
        if len(vals) == 0:
            row.update({"mean": np.nan, "median": np.nan, "IQR": np.nan, "SD": np.nan})
        else:
            row["mean"] = float(np.mean(vals))
            row["median"] = float(np.median(vals))
            row["IQR"] = float(scipy_stats.iqr(vals, rng=(25, 75), nan_policy="omit"))
            row["SD"] = float(np.std(vals, ddof=1)) if len(vals) > 1 else np.nan
        rows.append(row)

    return pd.DataFrame(rows)


def compute_country_longitudinal(panel: pd.DataFrame) -> pd.DataFrame:
    """
    Build wide country-longitudinal table with period columns and deltas.

    Returns
    -------
    DataFrame with columns:
        scale, country, flow_direction, metric,
        {period_label columns}, delta_first_last, delta_pct_first_last,
        mean_across_periods, median_across_periods
    """
    id_cols = ["scale", "country", "flow_direction", "metric"]

    wide = panel.pivot_table(
        index=id_cols,
        columns="period_label",
        values="value",
        aggfunc="first",
    ).reset_index()

    # Ensure period columns exist even if data is sparse
    for p in PERIOD_LABELS:
        if p not in wide.columns:
            wide[p] = np.nan

    # Compute deltas
    first_vals = wide[FIRST_PERIOD]
    last_vals = wide[LAST_PERIOD]

    wide["delta_first_last"] = last_vals - first_vals
    wide["delta_pct_first_last"] = np.where(
        (np.isfinite(first_vals)) & (np.abs(first_vals) > 0),
        (last_vals - first_vals) / np.abs(first_vals),
        np.nan,
    )

    # Compute mean/median across periods
    period_values = wide[PERIOD_LABELS].values
    wide["mean_across_periods"] = np.nanmean(period_values, axis=1)
    wide["median_across_periods"] = np.nanmedian(period_values, axis=1)

    # Reorder columns
    col_order = (
        id_cols + PERIOD_LABELS +
        ["delta_first_last", "delta_pct_first_last",
         "mean_across_periods", "median_across_periods"]
    )
    return wide[col_order].reset_index(drop=True)


def run_derived_pipeline(
    metrics_usd: pd.DataFrame,
    metrics_int: pd.DataFrame,
    hhi_enp_df: pd.DataFrame,
) -> dict:
    """
    Run the full derived metrics pipeline.

    Returns
    -------
    dict with keys:
        "panel" : full long-format panel
        "cross_sectional" : per-period summary stats
        "country_longitudinal" : wide format with deltas
    """
    panel = build_metrics_panel(metrics_usd, metrics_int, hhi_enp_df)
    cross = compute_cross_sectional(panel)
    longitudinal = compute_country_longitudinal(panel)

    return {
        "panel": panel,
        "cross_sectional": cross,
        "country_longitudinal": longitudinal,
    }
