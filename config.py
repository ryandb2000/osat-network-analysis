"""
Central configuration for the OSAT Network Analysis project.
All constants, country mappings, HS codes, period definitions, and styling.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Comtrade API
# ---------------------------------------------------------------------------
COMTRADE_API_KEY = os.environ.get("COMTRADE_API_KEY", "")

# ---------------------------------------------------------------------------
# 12 Focus Countries — names and UN Comtrade M49 numeric codes
# ---------------------------------------------------------------------------
FOCUS_COUNTRIES = {
    "USA": 842,
    "China": 156,
    "Taiwan": 490,         # "Other Asia, nes" in Comtrade
    "Hong Kong": 344,
    "Japan": 392,
    "South Korea": 410,
    "Singapore": 702,
    "Malaysia": 458,
    "Vietnam": 704,
    "Thailand": 764,
    "Philippines": 608,
    "Indonesia": 360,
}

FOCUS_COUNTRY_NAMES = sorted(FOCUS_COUNTRIES.keys())
FOCUS_COUNTRY_CODES = list(FOCUS_COUNTRIES.values())

# Reverse lookup: M49 code -> canonical name
CODE_TO_COUNTRY = {v: k for k, v in FOCUS_COUNTRIES.items()}

# ---------------------------------------------------------------------------
# Country name normalisation (Comtrade variants -> canonical name)
# ---------------------------------------------------------------------------
COUNTRY_NAME_MAP = {
    "China, mainland": "China",
    "Mainland China": "China",
    "China (Mainland)": "China",
    "China, People's Republic of": "China",
    "Taiwan, China": "Taiwan",
    "Taiwan Province of China": "Taiwan",
    "Chinese Taipei": "Taiwan",
    "Taipei, Chinese": "Taiwan",
    "Other Asia, nes": "Taiwan",
    "Other Asia, n.e.s.": "Taiwan",
    "Other Asia, not elsewhere specified": "Taiwan",
    "Hong Kong, China": "Hong Kong",
    "China, Hong Kong SAR": "Hong Kong",
    "Hong Kong SAR, China": "Hong Kong",
    "Hong Kong SAR": "Hong Kong",
    "Rep. of Korea": "South Korea",
    "Korea, Rep. of": "South Korea",
    "Republic of Korea": "South Korea",
    "Korea, Republic of": "South Korea",
    "Viet Nam": "Vietnam",
    "United States of America": "USA",
    "USA, Puerto Rico and US Virgin Islands": "USA",
}

# ---------------------------------------------------------------------------
# HS codes — Capital OSAT equipment
# ---------------------------------------------------------------------------
OSAT_CAPITAL_HS = ["903082", "903141"]

# ---------------------------------------------------------------------------
# 3-year period definitions
# ---------------------------------------------------------------------------
PERIODS = [
    {"start": 2013, "end": 2015, "label": "2013-2015"},
    {"start": 2016, "end": 2018, "label": "2016-2018"},
    {"start": 2019, "end": 2021, "label": "2019-2021"},
    {"start": 2022, "end": 2024, "label": "2022-2024"},
]

PERIOD_LABELS = [p["label"] for p in PERIODS]
FIRST_PERIOD = PERIOD_LABELS[0]
LAST_PERIOD = PERIOD_LABELS[-1]

ALL_YEARS = list(range(2013, 2025))  # 2013..2024

# ---------------------------------------------------------------------------
# Network graph constants
# ---------------------------------------------------------------------------
LAYOUT_SEED = 123
LAYOUT_ITERATIONS = 3500

# Edge binning — intensity mode (fixed percentage breaks)
INTENSITY_BREAKS = [0, 5, 10, 15, 20, 25, 30, 40, 50, 100]

# Edge binning — raw USD mode (quantile-based, N bins)
RAW_NBINS = 9

# 90% cumulative coverage threshold for 12x12 visualisation edges
COVERAGE_PCT = 0.90

# ---------------------------------------------------------------------------
# Edge palette (9 colours for bins)
# ---------------------------------------------------------------------------
BASE_EDGE_PALETTE = [
    "#9C755F", "#33BBEE", "#E31A1C", "#228833",
    "#005AB5", "#EE3377", "#FF7F0E", "#AA4499", "#000000",
]

# ---------------------------------------------------------------------------
# Delta cell styling palette
# ---------------------------------------------------------------------------
DELTA_PALETTE = {
    "pos": "#A5D6A7",
    "neg": "#EF9A9A",
    "neu": "#f2f2f2",
}

# ---------------------------------------------------------------------------
# Metric dictionary — maps internal metric key to display label and units
# ---------------------------------------------------------------------------
METRIC_DICTIONARY = {
    "deg_in":        {"label": "In-degree",                          "units": "count"},
    "deg_out":       {"label": "Out-degree",                         "units": "count"},
    "deg_tot":       {"label": "Total degree",                       "units": "count"},
    "str_in":        {"label": "In-strength",                        "units": "USD or share"},
    "str_out":       {"label": "Out-strength",                       "units": "USD or share"},
    "str_tot":       {"label": "Total strength",                     "units": "USD or share"},
    "eigen":         {"label": "Eigenvector centrality",             "units": "unitless"},
    "closeness":     {"label": "Closeness centrality",               "units": "1/distance"},
    "betweenness":   {"label": "Betweenness centrality",             "units": "paths share"},
    "clustering":    {"label": "Local clustering coefficient",       "units": "[0,1]"},
    "core":          {"label": "K-core level",                       "units": "level"},
    "hhi":           {"label": "Per-reporter partner HHI",           "units": "unitless"},
    "enp":           {"label": "Per-reporter partner ENP",           "units": "unitless"},
    "closeness_z":   {"label": "Closeness (z-score, within period)", "units": "unitless"},
    "closeness_pct": {"label": "Closeness (percentile)",             "units": "[0,1]"},
}

# ---------------------------------------------------------------------------
# Metric selectors per dashboard section
# ---------------------------------------------------------------------------
CX_OK_METRICS = [
    "str_in", "str_out", "str_tot", "eigen", "betweenness",
    "deg_in", "deg_out", "deg_tot", "clustering", "hhi", "enp",
]
CX_INTENSITY_ONLY = ["clustering", "hhi", "enp"]

MV_OK_METRICS = [
    "str_in", "str_out", "str_tot", "eigen", "betweenness",
    "clustering", "hhi", "enp", "closeness_z",
]
MV_INTENSITY_ONLY = ["clustering", "hhi", "enp"]

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROJECT_DIR = Path(__file__).resolve().parent
CACHE_DIR = PROJECT_DIR / "cache"
CACHE_DIR.mkdir(exist_ok=True)
