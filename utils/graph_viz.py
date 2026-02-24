"""
Plotly network graph builder.

Mirrors OSAT.R lines 713-965: edge binning, Fruchterman-Reingold layout,
coloured directed edges with arrowheads, node highlighting on click.
"""

import math

import numpy as np
import pandas as pd
import networkx as nx
import plotly.graph_objects as go

from config import (
    INTENSITY_BREAKS,
    RAW_NBINS,
    BASE_EDGE_PALETTE,
    LAYOUT_SEED,
    LAYOUT_ITERATIONS,
    FOCUS_COUNTRY_NAMES,
)


def _quadratic_bezier(p0, p1, strength=0.15, n_points=30):
    """
    Compute a quadratic Bezier curve between p0 and p1 with an offset control point.
    Returns arrays (xs, ys) for plotting.
    """
    mid = ((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2)
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    # Perpendicular offset
    ctrl = (mid[0] - strength * dy, mid[1] + strength * dx)

    t = np.linspace(0, 1, n_points)
    xs = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * ctrl[0] + t ** 2 * p1[0]
    ys = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * ctrl[1] + t ** 2 * p1[1]
    return xs, ys


def _arrowhead_coords(p_from, p_to, size=0.03):
    """Compute a small triangle arrowhead near the target point."""
    dx = p_to[0] - p_from[0]
    dy = p_to[1] - p_from[1]
    length = math.sqrt(dx * dx + dy * dy)
    if length < 1e-10:
        return None

    # Normalise
    ux, uy = dx / length, dy / length
    # Perpendicular
    px, py = -uy, ux

    # Tip is slightly before the target (to not overlap node)
    tip = (p_to[0] - ux * size * 0.5, p_to[1] - uy * size * 0.5)
    base_l = (tip[0] - ux * size - px * size * 0.4,
              tip[1] - uy * size - py * size * 0.4)
    base_r = (tip[0] - ux * size + px * size * 0.4,
              tip[1] - uy * size + py * size * 0.4)

    return tip, base_l, base_r


def make_breaks_and_labels(weights, mode):
    """
    Compute edge weight bins and labels.
    Mirrors R's make_breaks_and_labels().
    """
    w = np.array(weights, dtype=float)
    w_pos = w[(w > 0) & np.isfinite(w)]

    if mode == "intensity":
        legend_title = "Normalized share, percent"
        brk = np.array(INTENSITY_BREAKS) / 100.0
        labels = []
        for i in range(len(brk) - 1):
            labels.append(f"{brk[i]:.1%}–{brk[i + 1]:.1%}")
        return {
            "breaks": brk.tolist(),
            "labels": labels,
            "n_bins": len(labels),
            "legend_title": legend_title,
        }
    else:
        legend_title = "Trade value, USD millions"
        if len(w_pos) == 0:
            return {"breaks": [], "labels": [], "n_bins": 0, "legend_title": legend_title}

        q = np.quantile(w_pos, np.linspace(0, 1, RAW_NBINS + 1))
        brk = np.unique(q)
        if len(brk) < 3:
            brk = np.linspace(w_pos.min(), w_pos.max(), RAW_NBINS + 1)
        brk[-1] += 1e-9  # ensure last value is included

        labels = []
        for i in range(len(brk) - 1):
            lo = round(brk[i] / 1e6)
            hi = round(brk[i + 1] / 1e6)
            labels.append(f"{lo:,}–{hi:,}M")

        return {
            "breaks": brk.tolist(),
            "labels": labels,
            "n_bins": len(labels),
            "legend_title": legend_title,
        }


def assign_bins(weights, breaks):
    """Assign each weight to a bin index (0-based). Returns list of ints or -1."""
    if not breaks or len(breaks) < 2:
        return [-1] * len(weights)

    bins = []
    for w in weights:
        if not math.isfinite(w) or w <= 0:
            bins.append(-1)
            continue
        assigned = -1
        for i in range(len(breaks) - 1):
            if breaks[i] <= w < breaks[i + 1]:
                assigned = i
                break
        if assigned == -1 and w >= breaks[-1]:
            assigned = len(breaks) - 2
        bins.append(assigned)
    return bins


def build_network_figure(
    edges_df,
    mode="raw",
    flow="Export",
    period="2022-2024",
    selected_node=None,
    sel_dir="both",
    countries=None,
):
    """
    Build a Plotly figure for the network graph.

    Parameters
    ----------
    edges_df : DataFrame with columns: scale, flow_direction, period_label, from, to, weight
    mode : "raw" or "intensity"
    flow : "Export" or "Import"
    period : period label string
    selected_node : name of clicked node or None
    sel_dir : "both", "out", or "in"
    countries : list of countries to include

    Returns
    -------
    plotly.graph_objects.Figure
    """
    if countries is None:
        countries = FOCUS_COUNTRY_NAMES

    scale = "usd" if mode == "raw" else "int"

    # Filter edges
    mask = (
        (edges_df["scale"] == scale) &
        (edges_df["flow_direction"] == flow) &
        (edges_df["period_label"] == period) &
        (edges_df["from"].isin(countries)) &
        (edges_df["to"].isin(countries))
    )
    ee = edges_df[mask].copy()

    if ee.empty:
        fig = go.Figure()
        fig.update_layout(
            title="No edges to display for this selection",
            xaxis=dict(visible=False),
            yaxis=dict(visible=False),
        )
        return fig

    # Build NetworkX graph
    G = nx.DiGraph()
    nodes = sorted(set(ee["from"].tolist() + ee["to"].tolist()))
    G.add_nodes_from(nodes)
    for _, row in ee.iterrows():
        if G.has_edge(row["from"], row["to"]):
            G[row["from"]][row["to"]]["weight"] += row["weight"]
        else:
            G.add_edge(row["from"], row["to"], weight=row["weight"])

    # Layout
    pos = nx.spring_layout(G, seed=LAYOUT_SEED, iterations=LAYOUT_ITERATIONS)

    # Edge binning
    weights = [G[u][v]["weight"] for u, v in G.edges()]
    bin_info = make_breaks_and_labels(weights, mode)
    bins = assign_bins(weights, bin_info.get("breaks", []))

    # Colour palette
    n_bins = bin_info["n_bins"]
    palette = BASE_EDGE_PALETTE[:n_bins] if n_bins <= len(BASE_EDGE_PALETTE) else (
        BASE_EDGE_PALETTE * ((n_bins // len(BASE_EDGE_PALETTE)) + 1)
    )[:n_bins]

    # Determine highlighted edges
    edge_list = list(G.edges())
    is_highlight = []
    for u, v in edge_list:
        if selected_node is None:
            is_highlight.append(True)
        elif sel_dir == "out":
            is_highlight.append(u == selected_node)
        elif sel_dir == "in":
            is_highlight.append(v == selected_node)
        else:
            is_highlight.append(u == selected_node or v == selected_node)

    fig = go.Figure()

    # Count edges per bin for legend
    bin_counts = {}
    for b in bins:
        bin_counts[b] = bin_counts.get(b, 0) + 1

    # Draw edges as Bezier curves
    legend_added = set()
    for idx, (u, v) in enumerate(edge_list):
        p0 = pos[u]
        p1 = pos[v]
        xs, ys = _quadratic_bezier(p0, p1, strength=0.12)

        b = bins[idx]
        hl = is_highlight[idx]
        color = palette[b] if 0 <= b < len(palette) else "#D0D0D0"
        opacity = 0.8 if hl else 0.2
        width = 2.0 if hl else 0.8

        if not hl:
            color = "#D0D0D0"

        # Legend entry
        show_legend = False
        legend_name = ""
        if 0 <= b < len(bin_info["labels"]) and b not in legend_added:
            show_legend = True
            count = bin_counts.get(b, 0)
            legend_name = f"{bin_info['labels'][b]} ({count})"
            legend_added.add(b)

        fig.add_trace(go.Scatter(
            x=xs.tolist() + [None],
            y=ys.tolist() + [None],
            mode="lines",
            line=dict(color=color, width=width),
            opacity=opacity,
            hoverinfo="text",
            text=f"{u} → {v}: {G[u][v]['weight']:.4g}",
            showlegend=show_legend,
            name=legend_name,
            legendgroup=f"bin_{b}",
        ))

        # Arrowhead
        if hl:
            # Use last two points of bezier for direction
            arr_from = (xs[-3], ys[-3])
            arr_to = (xs[-1], ys[-1])
            arrow = _arrowhead_coords(arr_from, arr_to, size=0.04)
            if arrow:
                tip, bl, br = arrow
                fig.add_trace(go.Scatter(
                    x=[bl[0], tip[0], br[0], bl[0]],
                    y=[bl[1], tip[1], br[1], bl[1]],
                    mode="lines",
                    fill="toself",
                    fillcolor=color,
                    line=dict(color=color, width=0.5),
                    opacity=opacity,
                    hoverinfo="skip",
                    showlegend=False,
                ))

    # Draw nodes
    node_x = [pos[n][0] for n in nodes]
    node_y = [pos[n][1] for n in nodes]
    node_sizes = [18 if n == selected_node else 12 for n in nodes]
    node_colors = ["#FFD700" if n == selected_node else "white" for n in nodes]
    node_borders = ["black" if n == selected_node else "#333" for n in nodes]
    node_border_widths = [3 if n == selected_node else 1.5 for n in nodes]

    fig.add_trace(go.Scatter(
        x=node_x,
        y=node_y,
        mode="markers+text",
        marker=dict(
            size=node_sizes,
            color=node_colors,
            line=dict(color=node_borders, width=node_border_widths),
        ),
        text=nodes,
        textposition="top center",
        textfont=dict(size=11, color="black"),
        hoverinfo="text",
        hovertext=[f"{n}" for n in nodes],
        showlegend=False,
        customdata=nodes,
    ))

    subtitle = f"Focused on: {selected_node}" if selected_node else ""
    norm_text = " (normalized)" if mode == "intensity" else ""
    title = f"{flow} - Capital OSAT - {period}{norm_text}"

    fig.update_layout(
        title=dict(text=f"{title}<br><sub>{subtitle}</sub>" if subtitle else title),
        showlegend=True,
        legend=dict(
            title=dict(text=bin_info["legend_title"]),
            itemsizing="constant",
        ),
        xaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        yaxis=dict(showgrid=False, zeroline=False, showticklabels=False),
        plot_bgcolor="white",
        height=700,
        margin=dict(l=20, r=20, t=60, b=20),
        hovermode="closest",
    )

    return fig
