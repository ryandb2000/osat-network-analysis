"""
Core network metric computation using NetworkX.

Mirrors Precompute 12xALL.R lines 340-423 (compute_metrics_flow).
Builds graphs from edge DataFrames and computes:
  degree, strength, eigenvector, closeness, betweenness,
  clustering, k-core for each (flow, scale, period).
"""

import logging

import numpy as np
import pandas as pd
import networkx as nx
import scipy.sparse.linalg as sla

from config import FOCUS_COUNTRY_NAMES, PERIOD_LABELS

logger = logging.getLogger(__name__)


def _weight_to_distance(weights: dict) -> dict:
    """Convert edge weights to distances: distance = 1 / max(weight, 1e-12)."""
    return {
        edge: 1.0 / max(w, 1e-12)
        for edge, w in weights.items()
    }


def _to_undirected_sum(G):
    """
    Collapse a directed graph to undirected, summing parallel edge weights.
    Mirrors R's as.undirected(mode="collapse", edge.attr.comb=list(weight="sum")).
    """
    UG = nx.Graph()
    UG.add_nodes_from(G.nodes())
    for u, v, data in G.edges(data=True):
        w = data.get("weight", 0)
        if UG.has_edge(u, v):
            UG[u][v]["weight"] += w
        else:
            UG.add_edge(u, v, weight=w)
    return UG


def _safe_eigenvector_centrality(G, directed=True):
    """
    Compute eigenvector centrality with scipy fallback for disconnected graphs.
    Uses the dominant eigenvector of the (transposed) adjacency matrix,
    which handles disconnected graphs gracefully (mirrors R igraph behaviour).
    """
    nodes = list(G.nodes())
    if len(nodes) == 0:
        return {}

    try:
        # First try the standard NetworkX approach
        if directed and isinstance(G, nx.DiGraph):
            return nx.eigenvector_centrality_numpy(G, weight="weight")
        else:
            G_work = G if isinstance(G, nx.Graph) and not isinstance(G, nx.DiGraph) else _to_undirected_sum(G)
            return nx.eigenvector_centrality_numpy(G_work, weight="weight")
    except Exception:
        pass

    # Fallback: compute dominant eigenvector via scipy
    try:
        if directed and isinstance(G, nx.DiGraph):
            A = nx.adjacency_matrix(G, nodelist=nodes, weight="weight").astype(float)
            # Right eigenvector of A^T = left eigenvector of A
            eigenvalues, eigenvectors = sla.eigs(A.T, k=1, which="LR")
        else:
            G_work = G if isinstance(G, nx.Graph) and not isinstance(G, nx.DiGraph) else _to_undirected_sum(G)
            A = nx.adjacency_matrix(G_work, nodelist=nodes, weight="weight").astype(float)
            eigenvalues, eigenvectors = sla.eigs(A, k=1, which="LR")

        centrality = np.abs(eigenvectors.flatten()).real
        max_val = centrality.max()
        if max_val > 0:
            centrality = centrality / max_val
        return dict(zip(nodes, centrality))
    except Exception as e:
        logger.warning("Eigenvector centrality (scipy fallback) failed: %s. Returning 0.", e)
        return {n: 0.0 for n in nodes}


def _local_weighted_clustering(G):
    """
    Compute local weighted clustering on an undirected projection.
    Mirrors R's .local_weighted_clustering().
    """
    if isinstance(G, nx.DiGraph):
        UG = _to_undirected_sum(G)
    else:
        UG = G

    try:
        clust = nx.clustering(UG, weight="weight")
    except Exception:
        clust = {n: 0.0 for n in UG.nodes()}

    # Replace non-finite with 0
    return {n: (v if np.isfinite(v) else 0.0) for n, v in clust.items()}


def _kcore_numbers(G):
    """Compute k-core on undirected projection."""
    if isinstance(G, nx.DiGraph):
        UG = _to_undirected_sum(G)
    else:
        UG = G

    try:
        return nx.core_number(UG)
    except Exception:
        return {n: 0 for n in G.nodes()}


def compute_metrics_for_period(
    edges_df: pd.DataFrame,
    flow: str,
    period: str,
    focus_countries: list = None,
) -> pd.DataFrame:
    """
    Compute all network metrics for one (flow, period) slice.

    Parameters
    ----------
    edges_df : Edge DataFrame with columns: period_label, bucket,
               flow_direction, from, to, weight
    flow : "Export", "Import", or "Both"
    period : e.g. "2013-2015"
    focus_countries : list of country names to extract metrics for

    Returns
    -------
    DataFrame with one row per focus country, columns:
        country, period_label, flow_direction, bucket,
        deg_in, deg_out, deg_tot, str_in, str_out, str_tot,
        eigen, closeness, betweenness, clustering, core
    """
    if focus_countries is None:
        focus_countries = FOCUS_COUNTRY_NAMES

    is_both = (flow == "Both")

    # Filter edges
    ee = edges_df[
        (edges_df["period_label"] == period) &
        (edges_df["bucket"] == "Capital")
    ].copy()

    if not is_both:
        ee = ee[ee["flow_direction"] == flow]
        # Keep only edges involving at least one focus country
        ee = ee[
            ee["from"].isin(focus_countries) |
            ee["to"].isin(focus_countries)
        ]

    if ee.empty:
        # Return NaN rows for all focus countries
        return pd.DataFrame({
            "country": focus_countries,
            "period_label": period,
            "flow_direction": flow,
            "bucket": "Capital",
            "deg_in": np.nan, "deg_out": np.nan, "deg_tot": np.nan,
            "str_in": np.nan, "str_out": np.nan, "str_tot": np.nan,
            "eigen": np.nan, "closeness": np.nan, "betweenness": np.nan,
            "clustering": np.nan, "core": np.nan,
        })

    # Build graph
    if is_both:
        G = nx.Graph()
    else:
        G = nx.DiGraph()

    for _, row in ee.iterrows():
        src, tgt, w = row["from"], row["to"], row["weight"]
        if not np.isfinite(w):
            w = 0.0
        if G.has_edge(src, tgt):
            G[src][tgt]["weight"] += w
        else:
            G.add_edge(src, tgt, weight=w)

    # Add missing focus countries as isolates
    for c in focus_countries:
        if c not in G:
            G.add_node(c)

    # Add distance attribute for closeness/betweenness
    for u, v, data in G.edges(data=True):
        data["distance"] = 1.0 / max(data["weight"], 1e-12)

    nodes = list(G.nodes())

    if is_both:
        # Undirected: deg/str are symmetric
        deg = dict(G.degree())
        str_all = dict(G.degree(weight="weight"))

        deg_in = deg
        deg_out = deg
        deg_tot = deg
        str_in = str_all
        str_out = str_all
        str_tot = str_all

        eig = _safe_eigenvector_centrality(G, directed=False)
        clo = nx.closeness_centrality(G, distance="distance")
        bet = nx.betweenness_centrality(G, weight="distance", normalized=True)

    else:
        # Directed
        deg_in_d = dict(G.in_degree())
        deg_out_d = dict(G.out_degree())
        deg_tot_d = {n: deg_in_d.get(n, 0) + deg_out_d.get(n, 0) for n in nodes}

        str_in_d = dict(G.in_degree(weight="weight"))
        str_out_d = dict(G.out_degree(weight="weight"))
        str_tot_d = {n: str_in_d.get(n, 0) + str_out_d.get(n, 0) for n in nodes}

        deg_in = deg_in_d
        deg_out = deg_out_d
        deg_tot = deg_tot_d
        str_in = str_in_d
        str_out = str_out_d
        str_tot = str_tot_d

        eig = _safe_eigenvector_centrality(G, directed=True)

        # Closeness: Export -> mode="out" (outgoing), Import -> mode="in" (incoming)
        # NetworkX closeness_centrality on DiGraph computes based on shortest paths
        # FROM node (outgoing). For "in" mode, transpose the graph.
        if flow == "Export":
            clo = nx.closeness_centrality(G, distance="distance")
        else:  # Import
            clo = nx.closeness_centrality(G.reverse(), distance="distance")

        bet = nx.betweenness_centrality(G, weight="distance", normalized=True)

    clust = _local_weighted_clustering(G)
    core = _kcore_numbers(G)

    # Build result for focus countries only
    rows = []
    for c in focus_countries:
        rows.append({
            "country": c,
            "period_label": period,
            "flow_direction": flow,
            "bucket": "Capital",
            "deg_in": deg_in.get(c, 0),
            "deg_out": deg_out.get(c, 0),
            "deg_tot": deg_tot.get(c, 0),
            "str_in": str_in.get(c, 0.0),
            "str_out": str_out.get(c, 0.0),
            "str_tot": str_tot.get(c, 0.0),
            "eigen": eig.get(c, np.nan),
            "closeness": clo.get(c, np.nan),
            "betweenness": bet.get(c, np.nan),
            "clustering": clust.get(c, 0.0),
            "core": core.get(c, 0),
        })

    return pd.DataFrame(rows)


def compute_all_metrics(edge_sets: dict) -> dict:
    """
    Compute network metrics for all (flow, scale, period) combinations.

    Parameters
    ----------
    edge_sets : dict from edge_builder.build_all_edges() with keys:
                edges_usd_all, edges_int_all, edges_both_usd, edges_both_int

    Returns
    -------
    dict with keys "metrics_usd" and "metrics_int", each a DataFrame
    with columns: country, period_label, flow_direction, bucket,
                  deg_in..core, scale
    """
    results = {}

    for scale_name, directed_key, both_key in [
        ("usd", "edges_usd_all", "edges_both_usd"),
        ("int", "edges_int_all", "edges_both_int"),
    ]:
        frames = []
        directed_edges = edge_sets[directed_key]
        both_edges = edge_sets[both_key]

        for flow in ["Export", "Import"]:
            for period in PERIOD_LABELS:
                logger.info("Computing %s / %s / %s ...", scale_name, flow, period)
                df = compute_metrics_for_period(directed_edges, flow, period)
                frames.append(df)

        for period in PERIOD_LABELS:
            logger.info("Computing %s / Both / %s ...", scale_name, period)
            df = compute_metrics_for_period(both_edges, "Both", period)
            frames.append(df)

        combined = pd.concat(frames, ignore_index=True)
        combined["scale"] = scale_name
        results[f"metrics_{scale_name}"] = combined

    return results
