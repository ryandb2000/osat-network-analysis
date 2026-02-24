"""
Dash callbacks for the Tables tab.

Mirrors OSAT.R lines 412-695 (tables_server).
"""

import math

import numpy as np
import pandas as pd
from dash import Input, Output, callback_context

from config import (
    PERIOD_LABELS,
    FIRST_PERIOD,
    LAST_PERIOD,
    CX_INTENSITY_ONLY,
    MV_INTENSITY_ONLY,
    METRIC_DICTIONARY,
)
from utils.formatting import fmt_metric_value, fmt_percent, pct_delta, metric_label, units_label
from utils.styling import build_delta_styles, build_period_delta_styles


def _safe_float(v):
    """Convert to float, return NaN if impossible."""
    try:
        f = float(v)
        return f if math.isfinite(f) else float("nan")
    except (ValueError, TypeError):
        return float("nan")


def register_tables_callbacks(app, data_store):
    """Register all Table tab callbacks with the Dash app."""

    @app.callback(
        Output("title-whole", "children"),
        Input("cx-metric", "value"),
    )
    def update_title_whole(metric):
        label = metric_label(metric)
        return f"Entire Network Changes — {label} — mean by time periods (aggregate across 12 countries)"

    @app.callback(
        Output("period-caption", "children"),
        Input("cx-metric", "value"),  # just a trigger
    )
    def update_period_caption(_):
        return f"Periods: {FIRST_PERIOD} → {LAST_PERIOD}"

    @app.callback(
        Output("units-note", "children"),
        [Input("cx-metric", "value"), Input("cx-scale", "value")],
    )
    def update_units_note(metric, scale):
        is_int_only = metric in CX_INTENSITY_ONLY
        if is_int_only:
            scales = ["int"]
        elif scale == "both":
            scales = ["usd", "int"]
        else:
            scales = [scale]
        labels = set(units_label(metric, s) for s in scales)
        txt = "  •  ".join(labels)
        if is_int_only:
            txt += "  — (Intensity-only metric)"
        return txt

    @app.callback(
        Output("title-exporters", "children"),
        [Input("mv-metric", "value"), Input("mv-scale", "value")],
    )
    def update_title_exporters(metric, scale):
        eff_scale = "int" if metric in MV_INTENSITY_ONLY else scale
        sc_label = "USD" if eff_scale == "usd" else "Intensity"
        return f"Exporter Changes — {metric_label(metric)} ({sc_label})"

    @app.callback(
        Output("title-importers", "children"),
        [Input("mv-metric", "value"), Input("mv-scale", "value")],
    )
    def update_title_importers(metric, scale):
        eff_scale = "int" if metric in MV_INTENSITY_ONLY else scale
        sc_label = "USD" if eff_scale == "usd" else "Intensity"
        return f"Importer Changes — {metric_label(metric)} ({sc_label})"

    # ---- Entire Network Table ----
    @app.callback(
        [
            Output("tbl-whole", "data"),
            Output("tbl-whole", "columns"),
            Output("tbl-whole", "style_data_conditional"),
        ],
        [
            Input("cx-metric", "value"),
            Input("cx-scale", "value"),
            Input("cx-flow", "value"),
        ],
    )
    def update_whole_table(metric, scale, flows):
        cross_df = data_store.get("cross_sectional")
        if cross_df is None or cross_df.empty:
            return [], [], []

        if not flows:
            flows = ["Export", "Import", "Both"]

        # Determine effective scales
        if metric in CX_INTENSITY_ONLY:
            scales = ["int"]
        elif scale == "both":
            scales = ["usd", "int"]
        else:
            scales = [scale]

        rows = []
        for flow in flows:
            for sc in scales:
                sub = cross_df[
                    (cross_df["flow_direction"] == flow) &
                    (cross_df["scale"] == sc) &
                    (cross_df["metric"] == metric)
                ]
                row = {
                    "Flow": flow,
                    "Scale": "USD" if sc == "usd" else "Intensity",
                }
                for p in PERIOD_LABELS:
                    match = sub[sub["period_label"] == p]
                    row[p] = round(match["mean"].iloc[0], 6) if len(match) else None

                first_v = _safe_float(row.get(FIRST_PERIOD))
                last_v = _safe_float(row.get(LAST_PERIOD))
                row["Δ first–last"] = round(last_v - first_v, 6) if math.isfinite(first_v) and math.isfinite(last_v) else None
                row["Δ% first–last"] = round(pct_delta(first_v, last_v), 4) if math.isfinite(first_v) else None
                rows.append(row)

        # Format values for display
        display_rows = []
        for row in rows:
            d = {"Flow": row["Flow"], "Scale": row["Scale"]}
            sc_key = "usd" if row["Scale"] == "USD" else "int"
            for p in PERIOD_LABELS:
                d[p] = fmt_metric_value(row[p], metric, sc_key) if row[p] is not None else ""
            d["Δ first–last"] = fmt_metric_value(row["Δ first–last"], metric, sc_key) if row["Δ first–last"] is not None else ""
            d["Δ% first–last"] = fmt_percent(row["Δ% first–last"]) if row["Δ% first–last"] is not None else ""
            display_rows.append(d)

        columns = (
            [{"name": "Flow", "id": "Flow"}, {"name": "Scale", "id": "Scale"}]
            + [{"name": p, "id": p} for p in PERIOD_LABELS]
            + [{"name": "Δ first–last", "id": "Δ first–last"},
               {"name": "Δ% first–last", "id": "Δ% first–last"}]
        )

        # Conditional styles: period-over-period deltas + final delta columns
        delta_cols = ["Δ first–last", "Δ% first–last"]
        styles = build_delta_styles(rows, delta_cols)
        styles += build_period_delta_styles(rows, PERIOD_LABELS)

        return display_rows, columns, styles

    # ---- Entire Network Dispersion ----
    @app.callback(
        [
            Output("tbl-whole-disp", "data"),
            Output("tbl-whole-disp", "columns"),
            Output("tbl-whole-disp", "style_data_conditional"),
        ],
        [
            Input("cx-metric", "value"),
            Input("cx-scale", "value"),
            Input("cx-flow", "value"),
        ],
    )
    def update_whole_dispersion(metric, scale, flows):
        cross_df = data_store.get("cross_sectional")
        if cross_df is None or cross_df.empty:
            return [], [], []

        if not flows:
            flows = ["Export", "Import", "Both"]

        if metric in CX_INTENSITY_ONLY:
            scales = ["int"]
        elif scale == "both":
            scales = ["usd", "int"]
        else:
            scales = [scale]

        rows = []
        for flow in flows:
            for sc in scales:
                sub = cross_df[
                    (cross_df["flow_direction"] == flow) &
                    (cross_df["scale"] == sc) &
                    (cross_df["metric"] == metric)
                ]
                first_row = sub[sub["period_label"] == FIRST_PERIOD]
                last_row = sub[sub["period_label"] == LAST_PERIOD]

                def _get(df, col):
                    return df[col].iloc[0] if len(df) else float("nan")

                iqr_f = _get(first_row, "IQR")
                iqr_l = _get(last_row, "IQR")
                sd_f = _get(first_row, "SD")
                sd_l = _get(last_row, "SD")

                mean_f = _get(first_row, "mean")
                mean_l = _get(last_row, "mean")
                cv_f = sd_f / abs(mean_f) if math.isfinite(mean_f) and abs(mean_f) > 0 else float("nan")
                cv_l = sd_l / abs(mean_l) if math.isfinite(mean_l) and abs(mean_l) > 0 else float("nan")

                def _delta(f, l):
                    return l - f if math.isfinite(f) and math.isfinite(l) else float("nan")

                def _delta_pct(f, l):
                    d = _delta(f, l)
                    return d / abs(f) if math.isfinite(f) and abs(f) > 0 else float("nan")

                row = {
                    "Flow": flow,
                    "Scale": "USD" if sc == "usd" else "Intensity",
                    ("IQR", "First"): iqr_f, ("IQR", "Last"): iqr_l,
                    ("IQR", "Δ"): _delta(iqr_f, iqr_l), ("IQR", "Δ%"): _delta_pct(iqr_f, iqr_l),
                    ("SD", "First"): sd_f, ("SD", "Last"): sd_l,
                    ("SD", "Δ"): _delta(sd_f, sd_l), ("SD", "Δ%"): _delta_pct(sd_f, sd_l),
                    ("CV", "First"): cv_f, ("CV", "Last"): cv_l,
                    ("CV", "Δ"): _delta(cv_f, cv_l), ("CV", "Δ%"): _delta_pct(cv_f, cv_l),
                }
                rows.append(row)

        # Flatten for DataTable (use pipe-separated column IDs)
        flat_cols = ["Flow", "Scale"]
        stat_groups = ["IQR", "SD", "CV"]
        sub_cols = ["First", "Last", "Δ", "Δ%"]

        display_rows = []
        raw_rows = []
        for row in rows:
            d = {"Flow": row["Flow"], "Scale": row["Scale"]}
            r = {"Flow": row["Flow"], "Scale": row["Scale"]}
            sc_key = "usd" if row["Scale"] == "USD" else "int"
            for stat in stat_groups:
                for sub in sub_cols:
                    col_id = f"{stat}|{sub}"
                    val = row.get((stat, sub), float("nan"))
                    r[col_id] = val
                    if sub == "Δ%":
                        d[col_id] = fmt_percent(val) if math.isfinite(val) else ""
                    elif stat == "CV":
                        d[col_id] = fmt_percent(val) if math.isfinite(val) else ""
                    else:
                        d[col_id] = fmt_metric_value(val, metric, sc_key) if math.isfinite(val) else ""
            display_rows.append(d)
            raw_rows.append(r)

        columns = [
            {"name": ["", "Flow"], "id": "Flow"},
            {"name": ["", "Scale"], "id": "Scale"},
        ]
        for stat in stat_groups:
            for sub in sub_cols:
                col_id = f"{stat}|{sub}"
                columns.append({"name": [stat, sub], "id": col_id})

        # Delta styles on Δ and Δ% columns
        delta_col_ids = [f"{s}|{sub}" for s in stat_groups for sub in ["Δ", "Δ%"]]
        styles = build_delta_styles(raw_rows, delta_col_ids)

        return display_rows, columns, styles

    # ---- Movers (Exporters + Importers) ----
    def _build_movers(flow_dir, metric, scale):
        long_df = data_store.get("country_longitudinal")
        if long_df is None or long_df.empty:
            return [], [], []

        eff_scale = "int" if metric in MV_INTENSITY_ONLY else scale
        K = 6

        sub = long_df[
            (long_df["flow_direction"] == flow_dir) &
            (long_df["scale"] == eff_scale) &
            (long_df["metric"] == metric)
        ].copy()

        if sub.empty:
            return [], [], []

        sub = sub.sort_values("delta_first_last", ascending=False)
        risers = sub.head(K)
        fallers = sub.tail(K)
        combined = pd.concat([risers, fallers])

        display_rows = []
        raw_rows = []
        for _, row in combined.iterrows():
            d = {"Country": row["country"]}
            r = {"Country": row["country"]}
            for p in PERIOD_LABELS:
                val = row.get(p, float("nan"))
                r[p] = val
                d[p] = fmt_metric_value(val, metric, eff_scale) if math.isfinite(val) else ""

            delta = row.get("delta_first_last", float("nan"))
            delta_pct = row.get("delta_pct_first_last", float("nan"))
            r["Δ first–last"] = delta
            r["Δ% first–last"] = delta_pct
            d["Δ first–last"] = fmt_metric_value(delta, metric, eff_scale) if math.isfinite(delta) else ""
            d["Δ% first–last"] = fmt_percent(delta_pct) if math.isfinite(delta_pct) else ""

            display_rows.append(d)
            raw_rows.append(r)

        columns = (
            [{"name": "Country", "id": "Country"}]
            + [{"name": p, "id": p} for p in PERIOD_LABELS]
            + [{"name": "Δ first–last", "id": "Δ first–last"},
               {"name": "Δ% first–last", "id": "Δ% first–last"}]
        )

        styles = build_delta_styles(raw_rows, ["Δ first–last", "Δ% first–last"])
        styles += build_period_delta_styles(raw_rows, PERIOD_LABELS)

        return display_rows, columns, styles

    @app.callback(
        [
            Output("tbl-exporters", "data"),
            Output("tbl-exporters", "columns"),
            Output("tbl-exporters", "style_data_conditional"),
        ],
        [Input("mv-metric", "value"), Input("mv-scale", "value")],
    )
    def update_exporters(metric, scale):
        return _build_movers("Export", metric, scale)

    @app.callback(
        [
            Output("tbl-importers", "data"),
            Output("tbl-importers", "columns"),
            Output("tbl-importers", "style_data_conditional"),
        ],
        [Input("mv-metric", "value"), Input("mv-scale", "value")],
    )
    def update_importers(metric, scale):
        return _build_movers("Import", metric, scale)

    # ---- Movers Dispersion (exporters + importers) ----
    def _build_movers_dispersion(flow_dir, metric, scale):
        """Build dispersion table for a specific flow's movers."""
        panel_df = data_store.get("panel")
        if panel_df is None or panel_df.empty:
            return [], [], []

        eff_scale = "int" if metric in MV_INTENSITY_ONLY else scale

        sub = panel_df[
            (panel_df["flow_direction"] == flow_dir) &
            (panel_df["scale"] == eff_scale) &
            (panel_df["metric"] == metric)
        ]

        rows = []
        for stat_name, stat_func in [
            ("IQR", lambda x: np.subtract(*np.nanpercentile(x, [75, 25])) if len(x) > 0 else np.nan),
            ("SD", lambda x: np.nanstd(x, ddof=1) if len(x) > 1 else np.nan),
            ("CV", None),  # computed from mean and SD
        ]:
            row = {"Statistic": stat_name}
            raw = {"Statistic": stat_name}
            for p in PERIOD_LABELS:
                vals = sub[sub["period_label"] == p]["value"].dropna().values
                if stat_name == "CV":
                    m = np.nanmean(vals) if len(vals) > 0 else np.nan
                    s = np.nanstd(vals, ddof=1) if len(vals) > 1 else np.nan
                    val = s / abs(m) if math.isfinite(m) and abs(m) > 0 else np.nan
                else:
                    val = stat_func(vals)
                raw[p] = val
                if stat_name == "CV":
                    row[p] = fmt_percent(val) if math.isfinite(val) else ""
                else:
                    row[p] = fmt_metric_value(val, metric, eff_scale) if math.isfinite(val) else ""

            first_v = _safe_float(raw.get(FIRST_PERIOD))
            last_v = _safe_float(raw.get(LAST_PERIOD))
            delta = last_v - first_v if math.isfinite(first_v) and math.isfinite(last_v) else float("nan")
            delta_pct = delta / abs(first_v) if math.isfinite(first_v) and abs(first_v) > 0 else float("nan")

            raw["Δ"] = delta
            raw["Δ%"] = delta_pct
            row["Δ"] = (fmt_percent(delta) if stat_name == "CV" else fmt_metric_value(delta, metric, eff_scale)) if math.isfinite(delta) else ""
            row["Δ%"] = fmt_percent(delta_pct) if math.isfinite(delta_pct) else ""

            rows.append(row)

        columns = (
            [{"name": "Statistic", "id": "Statistic"}]
            + [{"name": p, "id": p} for p in PERIOD_LABELS]
            + [{"name": "Δ", "id": "Δ"}, {"name": "Δ%", "id": "Δ%"}]
        )

        # Use raw values for styling
        raw_rows = []
        for stat_name, stat_func in [("IQR", None), ("SD", None), ("CV", None)]:
            r = {"Statistic": stat_name}
            for p in PERIOD_LABELS:
                vals = sub[sub["period_label"] == p]["value"].dropna().values
                if stat_name == "IQR":
                    r[p] = np.subtract(*np.nanpercentile(vals, [75, 25])) if len(vals) > 0 else np.nan
                elif stat_name == "SD":
                    r[p] = np.nanstd(vals, ddof=1) if len(vals) > 1 else np.nan
                else:
                    m = np.nanmean(vals) if len(vals) > 0 else np.nan
                    s = np.nanstd(vals, ddof=1) if len(vals) > 1 else np.nan
                    r[p] = s / abs(m) if math.isfinite(m) and abs(m) > 0 else np.nan
            first_v = _safe_float(r.get(FIRST_PERIOD))
            last_v = _safe_float(r.get(LAST_PERIOD))
            r["Δ"] = last_v - first_v if math.isfinite(first_v) and math.isfinite(last_v) else np.nan
            r["Δ%"] = r["Δ"] / abs(first_v) if math.isfinite(first_v) and abs(first_v) > 0 else np.nan
            raw_rows.append(r)

        styles = build_delta_styles(raw_rows, ["Δ", "Δ%"])
        styles += build_period_delta_styles(raw_rows, PERIOD_LABELS)

        return rows, columns, styles

    @app.callback(
        [
            Output("tbl-exporters-disp", "data"),
            Output("tbl-exporters-disp", "columns"),
            Output("tbl-exporters-disp", "style_data_conditional"),
        ],
        [Input("mv-metric", "value"), Input("mv-scale", "value")],
    )
    def update_exporters_disp(metric, scale):
        if metric == "closeness_z":
            return [], [], []
        return _build_movers_dispersion("Export", metric, scale)

    @app.callback(
        [
            Output("tbl-importers-disp", "data"),
            Output("tbl-importers-disp", "columns"),
            Output("tbl-importers-disp", "style_data_conditional"),
        ],
        [Input("mv-metric", "value"), Input("mv-scale", "value")],
    )
    def update_importers_disp(metric, scale):
        if metric == "closeness_z":
            return [], [], []
        return _build_movers_dispersion("Import", metric, scale)

    # Hide dispersion sections when metric is closeness_z
    @app.callback(
        Output("exporters-disp-wrapper", "style"),
        Input("mv-metric", "value"),
    )
    def toggle_exporters_disp(metric):
        if metric == "closeness_z":
            return {"display": "none"}
        return {}

    @app.callback(
        Output("importers-disp-wrapper", "style"),
        Input("mv-metric", "value"),
    )
    def toggle_importers_disp(metric):
        if metric == "closeness_z":
            return {"display": "none"}
        return {}
