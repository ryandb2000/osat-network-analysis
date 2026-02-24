"""
Dash layout for the Tables tab.

Mirrors the R Shiny tables_ui (OSAT.R lines 367-409).
"""

from dash import html, dcc, dash_table

from config import (
    CX_OK_METRICS,
    MV_OK_METRICS,
    METRIC_DICTIONARY,
    FOCUS_COUNTRY_NAMES,
)


def _metric_options(metric_keys: list) -> list:
    """Build dropdown options from metric keys."""
    options = []
    for key in sorted(metric_keys, key=lambda k: METRIC_DICTIONARY.get(k, {}).get("label", k)):
        label = METRIC_DICTIONARY.get(key, {}).get("label", key)
        options.append({"label": f"{label} [{key}]", "value": key})
    return options


SCALE_OPTIONS = [
    {"label": "USD", "value": "usd"},
    {"label": "Intensity", "value": "int"},
    {"label": "Both", "value": "both"},
]

SCALE_OPTIONS_NO_BOTH = [
    {"label": "USD", "value": "usd"},
    {"label": "Intensity", "value": "int"},
]

FLOW_OPTIONS = [
    {"label": "Export", "value": "Export"},
    {"label": "Import", "value": "Import"},
    {"label": "Both", "value": "Both"},
]


def build_tables_layout():
    """Return the full Tables tab layout."""
    sidebar = html.Div(
        [
            html.H4("Entire network changes"),
            html.Label("Scale:"),
            dcc.RadioItems(
                id="cx-scale",
                options=SCALE_OPTIONS,
                value="usd",
                inline=True,
                className="mb-2",
            ),
            html.Label("Metric:"),
            dcc.Dropdown(
                id="cx-metric",
                options=_metric_options(CX_OK_METRICS),
                value="str_tot",
                clearable=False,
                className="mb-2",
            ),
            html.Label("Flow(s):"),
            dcc.Checklist(
                id="cx-flow",
                options=FLOW_OPTIONS,
                value=["Export", "Import", "Both"],
                inline=True,
                className="mb-3",
            ),
            html.Hr(),
            html.H4("Movers"),
            html.Label("Scale:"),
            dcc.RadioItems(
                id="mv-scale",
                options=SCALE_OPTIONS_NO_BOTH,
                value="usd",
                inline=True,
                className="mb-2",
            ),
            html.Label("Metric:"),
            dcc.Dropdown(
                id="mv-metric",
                options=_metric_options(MV_OK_METRICS),
                value="str_tot",
                clearable=False,
            ),
        ],
        style={
            "width": "22%",
            "padding": "20px",
            "borderRight": "1px solid #ddd",
            "display": "inline-block",
            "verticalAlign": "top",
        },
    )

    main_panel = html.Div(
        [
            # --- Entire Network ---
            html.H4(id="title-whole"),
            dash_table.DataTable(
                id="tbl-whole",
                style_table={"overflowX": "auto"},
                style_cell={
                    "textAlign": "right",
                    "padding": "4px 8px",
                    "fontFamily": "monospace",
                    "fontSize": "13px",
                    "border": "1px solid #333",
                },
                style_header={
                    "fontWeight": "bold",
                    "textAlign": "center",
                    "border": "1px solid #333",
                },
            ),
            html.P(id="period-caption", style={"fontSize": "12px", "color": "#666"}),
            html.P(id="units-note", style={"fontSize": "12px", "color": "#666"}),

            # --- Entire Network Dispersion ---
            html.Div(
                "Dispersion (IQR / SD / CV): First & Last period with \u0394 / \u0394%",
                style={"fontWeight": "600", "marginTop": "10px"},
            ),
            dash_table.DataTable(
                id="tbl-whole-disp",
                style_table={"overflowX": "auto"},
                style_cell={
                    "textAlign": "right",
                    "padding": "4px 8px",
                    "fontFamily": "monospace",
                    "fontSize": "13px",
                    "border": "1px solid #333",
                },
                style_header={
                    "fontWeight": "bold",
                    "textAlign": "center",
                    "border": "1px solid #333",
                },
                merge_duplicate_headers=True,
            ),
            html.Hr(),

            # --- Exporter Movers ---
            html.H4(id="title-exporters"),
            dash_table.DataTable(
                id="tbl-exporters",
                style_table={"overflowX": "auto"},
                style_cell={
                    "textAlign": "right",
                    "padding": "4px 8px",
                    "fontFamily": "monospace",
                    "fontSize": "13px",
                    "border": "1px solid #333",
                },
                style_header={
                    "fontWeight": "bold",
                    "textAlign": "center",
                    "border": "1px solid #333",
                },
                sort_action="native",
            ),
            html.Div(
                id="exporters-disp-wrapper",
                children=[
                    html.Div(
                        "Exporter dispersion (IQR / SD / CV) — First & Last period with \u0394 / \u0394%",
                        style={"fontWeight": "600", "marginTop": "10px"},
                    ),
                    dash_table.DataTable(
                        id="tbl-exporters-disp",
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "textAlign": "right",
                            "padding": "4px 8px",
                            "fontFamily": "monospace",
                            "fontSize": "13px",
                            "border": "1px solid #333",
                        },
                        style_header={
                            "fontWeight": "bold",
                            "textAlign": "center",
                            "border": "1px solid #333",
                        },
                    ),
                ],
            ),
            html.Br(),

            # --- Importer Movers ---
            html.H4(id="title-importers"),
            dash_table.DataTable(
                id="tbl-importers",
                style_table={"overflowX": "auto"},
                style_cell={
                    "textAlign": "right",
                    "padding": "4px 8px",
                    "fontFamily": "monospace",
                    "fontSize": "13px",
                    "border": "1px solid #333",
                },
                style_header={
                    "fontWeight": "bold",
                    "textAlign": "center",
                    "border": "1px solid #333",
                },
                sort_action="native",
            ),
            html.Div(
                id="importers-disp-wrapper",
                children=[
                    html.Div(
                        "Importer dispersion (IQR / SD / CV) — First & Last period with \u0394 / \u0394%",
                        style={"fontWeight": "600", "marginTop": "10px"},
                    ),
                    dash_table.DataTable(
                        id="tbl-importers-disp",
                        style_table={"overflowX": "auto"},
                        style_cell={
                            "textAlign": "right",
                            "padding": "4px 8px",
                            "fontFamily": "monospace",
                            "fontSize": "13px",
                            "border": "1px solid #333",
                        },
                        style_header={
                            "fontWeight": "bold",
                            "textAlign": "center",
                            "border": "1px solid #333",
                        },
                    ),
                ],
            ),
        ],
        style={
            "width": "75%",
            "padding": "20px",
            "display": "inline-block",
            "verticalAlign": "top",
        },
    )

    return html.Div(
        [sidebar, main_panel],
        style={"display": "flex"},
    )
