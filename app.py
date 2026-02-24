"""
OSAT Network Analysis Dashboard
================================
Interactive analysis of semiconductor OSAT trade networks across
12 Asia-Pacific focus countries using UN Comtrade data.

Entry point: creates the Dash app, runs the data pipeline, and registers callbacks.
"""

import os
import sys
import logging

# Load environment variables before any config imports
from dotenv import load_dotenv
load_dotenv()

import pandas as pd
import dash
from dash import html, dcc

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Data pipeline imports
# ---------------------------------------------------------------------------
from config import (
    COMTRADE_API_KEY,
    PERIOD_LABELS,
    FIRST_PERIOD,
    LAST_PERIOD,
    CACHE_DIR,
)
from data.comtrade_client import load_all_data, standardise_raw_columns
from data.cleaning import run_cleaning_pipeline
from data.edge_builder import build_all_edges
from data.coverage import build_viz_edges
from metrics.network_metrics import compute_all_metrics
from metrics.concentration import compute_all_hhi_enp
from metrics.derived import run_derived_pipeline

from layout.tables_tab import build_tables_layout
from layout.graph_tab import build_graph_layout
from callbacks.tables_callbacks import register_tables_callbacks
from callbacks.graph_callbacks import register_graph_callbacks


# ---------------------------------------------------------------------------
# Data store — holds all computed DataFrames in memory
# ---------------------------------------------------------------------------
data_store = {}


def run_pipeline():
    """
    Execute the full data pipeline:
    1. Fetch/load data from Comtrade API (with caching)
    2. Clean and normalise
    3. Build edges
    4. Compute network metrics
    5. Compute derived statistics

    Populates `data_store` with all DataFrames needed by callbacks.
    """
    logger.info("=" * 60)
    logger.info("Starting OSAT data pipeline...")
    logger.info("=" * 60)

    # Step 1: Load raw data from Comtrade API (or cache)
    logger.info("Step 1/6: Loading data from Comtrade API...")
    raw_df = load_all_data()

    if raw_df.empty:
        logger.warning("No data loaded from API. Attempting to load from cache...")
        # Try loading all cached parquet files directly
        parquet_files = list(CACHE_DIR.glob("*.parquet"))
        if parquet_files:
            frames = [pd.read_parquet(f) for f in parquet_files if f.stat().st_size > 0]
            raw_df = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
            logger.info("Loaded %d rows from %d cache files", len(raw_df), len(frames))

    if raw_df.empty:
        logger.error("No data available. Set COMTRADE_API_KEY and run to fetch data.")
        return

    # Step 2: Standardise columns and clean
    logger.info("Step 2/6: Cleaning and normalising...")
    standardised = standardise_raw_columns(raw_df)
    avg3_edges = run_cleaning_pipeline(standardised)
    data_store["avg3_edges"] = avg3_edges
    logger.info("  Period-averaged edges: %d rows", len(avg3_edges))

    # Step 3: Build oriented edges
    logger.info("Step 3/6: Building oriented edges...")
    edge_sets = build_all_edges(avg3_edges)
    data_store["edge_sets"] = edge_sets
    for key, df in edge_sets.items():
        logger.info("  %s: %d edges", key, len(df))

    # Step 4: Build 12x12 coverage edges for viz
    logger.info("Step 4/6: Computing 90%% coverage edges for visualisation...")
    edges_viz = build_viz_edges(edge_sets)
    data_store["edges_viz"] = edges_viz
    logger.info("  Viz edges: %d", len(edges_viz))

    # Step 5: Compute network metrics
    logger.info("Step 5/6: Computing network metrics...")
    metrics_result = compute_all_metrics(edge_sets)
    metrics_usd = metrics_result["metrics_usd"]
    metrics_int = metrics_result["metrics_int"]

    # Step 5b: HHI/ENP
    logger.info("  Computing HHI/ENP concentration metrics...")
    hhi_enp = compute_all_hhi_enp(avg3_edges)

    # Step 6: Derived statistics
    logger.info("Step 6/6: Computing derived statistics...")
    derived = run_derived_pipeline(metrics_usd, metrics_int, hhi_enp)
    data_store["panel"] = derived["panel"]
    data_store["cross_sectional"] = derived["cross_sectional"]
    data_store["country_longitudinal"] = derived["country_longitudinal"]

    logger.info("  Panel: %d rows", len(derived["panel"]))
    logger.info("  Cross-sectional: %d rows", len(derived["cross_sectional"]))
    logger.info("  Longitudinal: %d rows", len(derived["country_longitudinal"]))

    logger.info("=" * 60)
    logger.info("Pipeline complete!")
    logger.info("=" * 60)


# ---------------------------------------------------------------------------
# Create Dash app
# ---------------------------------------------------------------------------
app = dash.Dash(
    __name__,
    suppress_callback_exceptions=True,
    title="OSAT Network Analysis",
    meta_tags=[
        {"name": "viewport", "content": "width=device-width, initial-scale=1"},
    ],
)

server = app.server  # For gunicorn

# ---------------------------------------------------------------------------
# App layout
# ---------------------------------------------------------------------------
app.layout = html.Div([
    html.H2(
        "OSAT Semiconductor Trade Network Analysis",
        style={"textAlign": "center", "padding": "15px", "borderBottom": "2px solid #333"},
    ),
    html.P(
        "Bilateral trade network analysis of Capital OSAT equipment "
        "across 12 Asia-Pacific focus countries (2013-2024)",
        style={"textAlign": "center", "color": "#666", "marginBottom": "20px"},
    ),
    dcc.Tabs(
        id="main-tabs",
        value="tables",
        children=[
            dcc.Tab(
                label="Tables",
                value="tables",
                children=[
                    dcc.Loading(
                        build_tables_layout(),
                        type="circle",
                    ),
                ],
            ),
            dcc.Tab(
                label="Network Graph",
                value="graph",
                children=[
                    dcc.Loading(
                        build_graph_layout(),
                        type="circle",
                    ),
                ],
            ),
        ],
    ),
    html.Footer(
        html.P(
            "Data source: UN Comtrade | HS codes: 903082, 903141 | "
            "MA Dissertation — King's College London",
            style={"textAlign": "center", "fontSize": "11px", "color": "#999", "padding": "10px"},
        ),
    ),
])

# ---------------------------------------------------------------------------
# Register callbacks
# ---------------------------------------------------------------------------
register_tables_callbacks(app, data_store)
register_graph_callbacks(app, data_store)


# ---------------------------------------------------------------------------
# Run pipeline on startup and launch
# ---------------------------------------------------------------------------
def prefetch_data():
    """
    Pre-populate the Comtrade API cache.
    Run this standalone: python -c "from app import prefetch_data; prefetch_data()"
    """
    from data.comtrade_client import load_all_data
    load_all_data()
    print("Cache populated.")


if __name__ == "__main__":
    run_pipeline()
    app.run(debug=True, port=8050)
else:
    # When run via gunicorn (production), run pipeline on startup
    run_pipeline()
