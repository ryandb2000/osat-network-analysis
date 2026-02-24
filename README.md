# OSAT Semiconductor Trade Network Analysis

Interactive dashboard for analysing bilateral trade networks in the **Outsourced Semiconductor Assembly and Test (OSAT)** sector across 12 Asia-Pacific focus countries, using UN Comtrade data (2013-2024).

Built as part of an MA Dissertation at King's College London.

## Overview

This project constructs and analyses directed trade networks for Capital OSAT equipment (HS codes 903082, 903141) to understand:
- **Structural centrality**: Which countries are most central to OSAT trade flows?
- **Concentration dynamics**: How diversified are countries' trade partner portfolios?
- **Temporal evolution**: How has the network structure changed across four 3-year periods?

### Focus Countries
USA, China, Taiwan, Hong Kong, Japan, South Korea, Singapore, Malaysia, Vietnam, Thailand, Philippines, Indonesia

## Architecture

```
Comtrade API  -->  Parquet Cache  -->  Cleaning Pipeline  -->  Edge Construction
                                                                      |
                          +-------------------------------------------+
                          |                                           |
                   Network Metrics                          90% Coverage
                   (NetworkX)                               Selection
                          |                                           |
                   Derived Stats                             Network Graph
                   (panel, cross-sectional,                  (Plotly interactive)
                    longitudinal)
                          |
                   Interactive Tables
                   (Dash DataTable)
```

### Tech Stack
- **Python 3.10+** with Dash, Plotly, NetworkX, Pandas, NumPy, SciPy
- **Data source**: UN Comtrade API (`comtradeapicall`) with disk-based Parquet caching
- **Deployment**: Render.com (gunicorn)

## Network Metrics Computed

| Metric | Description |
|--------|-------------|
| Degree (in/out/total) | Number of trade connections |
| Strength (in/out/total) | Weighted sum of trade flows |
| Eigenvector centrality | Influence via connections to influential partners |
| Closeness centrality | Average network distance to all other nodes |
| Betweenness centrality | Share of shortest paths passing through a node |
| Clustering coefficient | Local density of triangular trade relationships |
| K-core level | Membership in the most densely connected subgraph |
| HHI | Herfindahl-Hirschman partner concentration index |
| ENP | Effective Number of Partners (1/HHI) |

All metrics are computed in two scales:
- **USD**: Absolute trade values
- **Intensity**: Share-normalised (removes country-size effects)

## Setup

### Prerequisites
- Python 3.10+
- UN Comtrade API subscription key ([get one free](https://comtradedeveloper.un.org/))

### Installation

```bash
git clone https://github.com/YOUR_USERNAME/osat-network-analysis.git
cd osat-network-analysis
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Configuration

```bash
cp .env.example .env
# Edit .env and add your Comtrade API key
```

### Running

```bash
python app.py
```

The app will:
1. Fetch trade data from the Comtrade API (first run only; subsequent runs use the Parquet cache)
2. Run the full computation pipeline (cleaning, edge construction, network metrics)
3. Launch the dashboard at `http://localhost:8050`

The initial data fetch takes ~5-10 minutes (288 API calls). Subsequent startups use cached data and complete in seconds.

## Dashboard Features

### Tables Tab
- **Entire Network Changes**: Cross-sectional mean values per metric across all 4 periods with period-over-period delta highlighting
- **Dispersion Analysis**: IQR, Standard Deviation, and Coefficient of Variation tracking spread changes
- **Movers**: Top 6 risers and fallers by metric change, separately for exporters and importers

### Network Graph Tab
- Interactive Plotly network visualisation with zoom, pan, and hover
- Toggle between Export and Import flow directions
- Switch between raw USD and intensity-normalised edge weights
- Click any country node to highlight its trade links
- Filter countries and select time periods

## Project Structure

```
osat-network-analysis/
├── app.py                   # Dash app entry point + pipeline orchestration
├── config.py                # Constants, country codes, metric definitions
├── data/
│   ├── comtrade_client.py   # API fetch + Parquet caching layer
│   ├── cleaning.py          # Country normalisation, period averaging
│   ├── edge_builder.py      # Directed edge construction (Export/Import/Both)
│   └── coverage.py          # 90% cumulative coverage selection
├── metrics/
│   ├── network_metrics.py   # NetworkX graph construction + metric computation
│   ├── concentration.py     # HHI / ENP concentration metrics
│   └── derived.py           # Z-scores, percentiles, summary statistics
├── layout/
│   ├── tables_tab.py        # Dash layout for Tables tab
│   └── graph_tab.py         # Dash layout for Network Graph tab
├── callbacks/
│   ├── tables_callbacks.py  # Table update logic + conditional styling
│   └── graph_callbacks.py   # Network figure rendering + click handling
├── utils/
│   ├── formatting.py        # Number formatting (USD, percent, decimals)
│   ├── styling.py           # Delta conditional cell colouring
│   └── graph_viz.py         # Plotly network figure builder
├── cache/                   # Parquet API response cache (gitignored)
├── requirements.txt
├── render.yaml              # Render.com deployment config
└── Procfile                 # gunicorn start command
```

## Methodology

Trade data is aggregated into four 3-year periods (2013-2015, 2016-2018, 2019-2021, 2022-2024) to smooth annual volatility. Network graphs are constructed as 12xAll graphs (12 focus countries + all connected partners) for metric computation, then pruned to 12x12 with 90% cumulative coverage selection for visualisation.

Edge orientation follows trade flow direction:
- **Export flow**: reporter country -> trade partner
- **Import flow**: trade partner -> reporter country
- **Both flow**: undirected (sum of export + import)

Weight-to-distance conversion (`1/weight`) is applied for closeness and betweenness centrality to ensure that stronger trade links correspond to shorter network distances.

## Licence

Academic use. Data sourced from UN Comtrade under their terms of use.
