"""
Dash callbacks for the Network Graph tab.

Mirrors OSAT.R lines 796-966 (graph_server).
Handles node click-to-highlight, edge filtering, and figure updates.
"""

from dash import Input, Output, State, callback_context, no_update

from config import FOCUS_COUNTRY_NAMES
from utils.graph_viz import build_network_figure


def register_graph_callbacks(app, data_store):
    """Register all Network Graph tab callbacks with the Dash app."""

    @app.callback(
        Output("selected-node-store", "data"),
        [
            Input("network-graph", "clickData"),
            Input("graph-clear-btn", "n_clicks"),
        ],
        State("selected-node-store", "data"),
        prevent_initial_call=True,
    )
    def handle_node_click(click_data, clear_clicks, current_selected):
        """Update selected node on click, or clear on button press."""
        ctx = callback_context
        if not ctx.triggered:
            return no_update

        trigger_id = ctx.triggered[0]["prop_id"].split(".")[0]

        if trigger_id == "graph-clear-btn":
            return None

        if trigger_id == "network-graph" and click_data:
            # Extract node name from click data
            points = click_data.get("points", [])
            if points:
                point = points[0]
                custom = point.get("customdata")
                if custom and custom in FOCUS_COUNTRY_NAMES:
                    # Toggle: click same node again to deselect
                    if custom == current_selected:
                        return None
                    return custom

        return no_update

    @app.callback(
        Output("network-graph", "figure"),
        [
            Input("graph-flow", "value"),
            Input("graph-edge-mode", "value"),
            Input("graph-period", "value"),
            Input("graph-countries", "value"),
            Input("graph-sel-dir", "value"),
            Input("selected-node-store", "data"),
        ],
    )
    def update_network_graph(flow, edge_mode, period, countries, sel_dir, selected_node):
        """Build and return the network figure."""
        edges_viz = data_store.get("edges_viz")

        if edges_viz is None or edges_viz.empty:
            import plotly.graph_objects as go
            fig = go.Figure()
            fig.update_layout(
                title="No edge data available. Check API connection.",
                xaxis=dict(visible=False),
                yaxis=dict(visible=False),
            )
            return fig

        if not countries:
            countries = FOCUS_COUNTRY_NAMES

        return build_network_figure(
            edges_df=edges_viz,
            mode=edge_mode,
            flow=flow,
            period=period,
            selected_node=selected_node,
            sel_dir=sel_dir,
            countries=countries,
        )
