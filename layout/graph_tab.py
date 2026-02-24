"""
Dash layout for the Network Graph tab.

Mirrors OSAT.R lines 760-790 (graph_ui).
"""

from dash import html, dcc

from config import PERIOD_LABELS, FOCUS_COUNTRY_NAMES


def build_graph_layout():
    """Return the full Network Graph tab layout."""

    sidebar = html.Div(
        [
            html.H4("Network Graph Controls"),
            html.Label("Flow:"),
            dcc.RadioItems(
                id="graph-flow",
                options=[
                    {"label": "Export", "value": "Export"},
                    {"label": "Import", "value": "Import"},
                ],
                value="Export",
                inline=True,
                className="mb-2",
            ),
            html.Label("Edge weight:"),
            dcc.RadioItems(
                id="graph-edge-mode",
                options=[
                    {"label": "Raw USD", "value": "raw"},
                    {"label": "Intensity", "value": "intensity"},
                ],
                value="raw",
                inline=True,
                className="mb-2",
            ),
            html.Label("Period:"),
            dcc.RadioItems(
                id="graph-period",
                options=[{"label": p, "value": p} for p in PERIOD_LABELS],
                value=PERIOD_LABELS[-1],
                className="mb-2",
            ),
            html.Label("Countries to include:"),
            dcc.Dropdown(
                id="graph-countries",
                options=[{"label": c, "value": c} for c in FOCUS_COUNTRY_NAMES],
                value=FOCUS_COUNTRY_NAMES,
                multi=True,
                className="mb-2",
            ),
            html.Label("When a country is clicked, show:"),
            dcc.RadioItems(
                id="graph-sel-dir",
                options=[
                    {"label": "All incident links", "value": "both"},
                    {"label": "Outgoing links", "value": "out"},
                    {"label": "Incoming links", "value": "in"},
                ],
                value="both",
                className="mb-3",
            ),
            html.Button(
                "Clear selection",
                id="graph-clear-btn",
                n_clicks=0,
                style={
                    "marginTop": "10px",
                    "padding": "6px 16px",
                    "cursor": "pointer",
                },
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
            html.Div(
                [
                    html.Strong("Tip: "),
                    html.Span("Click a country node to highlight its trade links."),
                ],
                style={"marginBottom": "10px"},
            ),
            dcc.Graph(
                id="network-graph",
                config={"displayModeBar": True, "scrollZoom": True},
                style={"height": "700px"},
            ),
            # Hidden store for selected node state
            dcc.Store(id="selected-node-store", data=None),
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
