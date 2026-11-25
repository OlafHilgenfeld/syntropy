"""Render the state-space figures without running a large BFS."""

import argparse
from collections import defaultdict, deque
from itertools import permutations
import math
from pathlib import Path

from analysis import build_realstate_role_graph_direct as coordinate_graph
from analysis.move_graph_worker import validate_fastpath_rows
from core.legal_moves import apply_move_to_seq
from core.rules import RULES_STD
from core.state_model import GameState
import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
from matplotlib.path import Path as PlotPath
from matplotlib.patches import PathPatch
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
EXPORTS = ROOT / "analysis_exports"
FIGURES = ROOT / "DOC/portfolio/A-zustandsraum/diagramme"

BACKGROUND = "#f8fafb"
INK = "#253e52"
TEAL = "#08665c"
PLUM = "#70416a"
EDGE = "#8193a3"
N4_TOP_ROW = 0.934
N4_BOTTOM_ROW = 0.066
N4_ROW_STEP = (N4_TOP_ROW - N4_BOTTOM_ROW) / 9

N4_VISUAL_ORDER = {
    (1, 2): ("1243", "1324", "2134", "2341", "4123", "1342", "1423", "2314", "3124", "3412"),
    (2, 1): ("2143", "2431", "3241", "4132", "4213", "4231", "4312", "1432", "3214", "3421"),
}


def distances(neighbors, start):
    """Return shortest distances in the simple state graph."""
    distance = {start: 0}
    queue = deque([start])
    while queue:
        state = queue.popleft()
        for successor in neighbors[state]:
            if successor not in distance:
                distance[successor] = distance[state] + 1
                queue.append(successor)
    return distance


def build_state_graph(n):
    """Derive the simple three- or four-card graph using actual legal moves."""
    expected_groups = {
        3: {(0, 2): 1, (1, 1): 4, (2, 0): 1},
        4: {(0, 3): 1, (1, 2): 10, (2, 2): 2, (2, 1): 10, (3, 0): 1},
    }[n]
    states = sorted(permutations((0, value) for value in range(1, n + 1)))
    neighbors = {}
    rows, *_ = validate_fastpath_rows(n)
    for hand in states:
        legal = GameState.from_hand(hand, rules=RULES_STD).legal_moves()
        neighbors[hand] = {apply_move_to_seq(hand, move) for move in legal}
        assert neighbors[hand] == {tuple(hand[index] for index in row) for row in rows}
    assert all(hand not in successors for hand, successors in neighbors.items())
    assert all(hand in neighbors[successor] for hand in states for successor in neighbors[hand])
    edges = [(hand, successor) for hand in states for successor in sorted(neighbors[hand]) if hand < successor]
    assert len(edges) == {3: 12, 4: 120}[n]

    d_perfect = distances(neighbors, states[0])
    d_reverse = distances(neighbors, states[-1])
    groups = defaultdict(list)
    for hand in states:
        groups[d_perfect[hand], d_reverse[hand]].append(hand)
    assert {pair: len(group) for pair, group in groups.items()} == expected_groups
    return neighbors, edges, groups


def label(state):
    """Display a permutation by its card ranks."""
    return "".join(str(rank) for _color, rank in state)


def draw_three_card_graph(ax, groups, edges, group_order, group_colors):
    """Keep the original layout of the six labeled permutations."""
    states = [state for pair in group_order for state in groups[pair]]
    layout = ((-2.3, 0), (-0.8, 0.8), (-0.8, -0.8), (0.8, -0.8), (0.8, 0.8), (2.3, 0))
    positions = dict(zip(states, layout, strict=True))
    for start, end in edges:
        x, y = zip(positions[start], positions[end])
        ax.plot(x, y, color=EDGE, lw=1.4, zorder=1)

    for pair, color in zip(group_order, group_colors, strict=True):
        for state in groups[pair]:
            x, y = positions[state]
            ax.text(x, y, label(state), ha="center", va="center", weight="bold", fontsize=15, color="white",
                    bbox={"boxstyle": "round,pad=0.36", "facecolor": color, "edgecolor": "white"}, zorder=3)

    headings = ((-2.3, "Perfect P"), (0, "Mittlere Schale"), (2.3, "Reverse R"))
    for pair, (x, heading) in zip(group_order, headings, strict=True):
        ax.text(x, 1.28, f"{heading}\n({pair[0]}, {pair[1]})", ha="center", va="center",
                fontsize=11, color=INK, linespacing=1.4)
    ax.set(xlim=(-2.95, 2.95), ylim=(-1.12, 1.62))
    ax.set_axis_off()


def draw_four_card_graph(ax, groups, edges, group_order, group_colors):
    """Route the denser four-card graph between its five coordinate groups."""
    x_values = (0.055, 0.262, 0.500, 0.738, 0.945)
    positions = {}
    for pair, x, color in zip(group_order, x_values, group_colors, strict=True):
        group = groups[pair]
        if pair in N4_VISUAL_ORDER:
            by_rank = {label(state): state for state in group}
            ranks = N4_VISUAL_ORDER[pair]
            assert len(ranks) == len(group) and set(ranks) == set(by_rank)
            group = [by_rank[rank] for rank in ranks]
            heights = np.linspace(N4_TOP_ROW, N4_BOTTOM_ROW, len(group))
        elif len(group) == 2:
            heights = (N4_TOP_ROW + N4_ROW_STEP, N4_BOTTOM_ROW - N4_ROW_STEP)
        else:
            heights = (0.5,)
        for state, y in zip(group, heights, strict=True):
            positions[state] = (x, y, color)
        heading = {(0, 3): "Perfect P", (3, 0): "Reverse R"}.get(pair, "")
        distance = f"({pair[0]}, {pair[1]})"
        ax.text(x, 1.003 + N4_ROW_STEP, distance, ha="center", va="bottom", fontsize=11, color=color, weight="bold")
        if heading:
            ax.text(x, 1.039 + N4_ROW_STEP, heading, ha="center", va="bottom", fontsize=10, color=color)

    ax.axvline(0.5, color="#a8b5bf", lw=1.0, ls=(0, (4, 4)), zorder=0)
    for start, end in edges:
        x0, y0, color0 = positions[start]
        x1, y1, color1 = positions[end]
        if x0 == x1:
            turn = -1 if x0 <= 0.5 else 1
            arc = x0 + turn * (0.037 + 0.13 * abs(y1 - y0))
            control = (arc, (y0 + y1) / 2)
        else:
            rise = 0.020 * abs(y1 - y0)
            control = ((x0 + x1) / 2, (y0 + y1) / 2 + rise)
        path = PlotPath([(x0, y0), control, (x1, y1)], [PlotPath.MOVETO, PlotPath.CURVE3, PlotPath.CURVE3])
        pole = color0 != INK or color1 != INK
        color = color0 if color0 != INK else color1 if color1 != INK else EDGE
        ax.add_patch(PathPatch(path, fill=False, lw=0.85 if pole else 0.76,
                               edgecolor=color, alpha=0.50 if pole else 0.39, zorder=1))

    for state, (x, y, color) in positions.items():
        ax.text(x, y, label(state), ha="center", va="center", color="white", fontsize=10.4,
                weight="bold", family="DejaVu Sans Mono",
                bbox={"boxstyle": "round,pad=0.33", "facecolor": color,
                      "edgecolor": "white", "linewidth": 1.0}, zorder=4)
    ax.set(xlim=(0, 1), ylim=(0.015 - N4_ROW_STEP, 1.082 + N4_ROW_STEP))
    ax.set_axis_off()


def draw_adjacency_matrix(ax, groups, neighbors, edges, group_order, group_colors):
    """Draw the symmetric adjacency matrix in the graph group order."""
    ordered = [state for pair in group_order for state in groups[pair]]
    matrix = np.array([[target in neighbors[state] for target in ordered] for state in ordered], dtype=int)
    assert matrix.sum() == 2 * len(edges) and np.array_equal(matrix, matrix.T)
    ax.imshow(matrix, cmap=ListedColormap(["#edf1f4", INK]), vmin=0, vmax=1, interpolation="none")
    ticks = range(len(ordered))
    labels = [label(state) for state in ordered]
    ax.set_xticks(ticks, labels, rotation=90, fontsize=8, fontfamily="DejaVu Sans Mono")
    ax.set_yticks(ticks, labels, fontsize=8, fontfamily="DejaVu Sans Mono")
    ax.tick_params(length=0, pad=4, top=True, labeltop=True, bottom=False, labelbottom=False)
    grid = np.arange(0.5, len(ordered) - 0.5)
    ax.set_xticks(grid, minor=True)
    ax.set_yticks(grid, minor=True)
    ax.tick_params(which="minor", length=0)
    ax.grid(which="minor", color=BACKGROUND, linewidth=0.52)
    count = 0
    for pair, color in zip(group_order, group_colors, strict=True):
        end = count + len(groups[pair])
        for tick in ax.get_xticklabels()[count:end] + ax.get_yticklabels()[count:end]:
            tick.set_color(color)
        if end < len(ordered):
            ax.axhline(end - 0.5, color="#a8b5bf", lw=1.05)
            ax.axvline(end - 0.5, color="#a8b5bf", lw=1.05)
        count = end
    for spine in ax.spines.values():
        spine.set_edgecolor("#a8b5bf")
        spine.set_linewidth(0.8)


def render_state_graph(directory, n):
    """Render the full state graph next to its adjacency matrix."""
    neighbors, edges, groups = build_state_graph(n)
    sizes = {3: (13.6, 5.5), 4: (16.4, 8.3)}
    card_counts = {3: "drei", 4: "vier"}
    # Place the two equidistant states between the large mirrored classes for n=4.
    group_order = tuple(sorted(groups, key=lambda pair: pair[0] - pair[1]))
    group_colors = (TEAL,) + (INK,) * (len(groups) - 2) + (PLUM,)
    figure = plt.figure(figsize=sizes[n], facecolor=BACKGROUND)
    if n == 3:
        graph = figure.add_axes((0.045, 0.136, 0.57, 0.69))
        matrix = figure.add_axes((0.701, 0.157, 0.227, 0.584))
        matrix_label_x = 0.669
        draw_three_card_graph(graph, groups, edges, group_order, group_colors)
    else:
        extra_height = 0.724 * N4_ROW_STEP / (1.082 - 0.015)
        graph = figure.add_axes((0.045, 0.122 - extra_height, 0.55, 0.724 + 2 * extra_height))
        matrix = figure.add_axes((0.643, 0.137, 0.31, 0.652))
        matrix_label_x = 0.643
        draw_four_card_graph(graph, groups, edges, group_order, group_colors)

    figure.text(0.045, 0.951 if n == 3 else 0.972, f"RealState · Vollständiger Zustandsgraph für {card_counts[n]} Karten",
                color=INK, fontsize=22, weight="bold", va="top")
    subtitle = (f"{len(neighbors)} Permutationen · {len(edges)} eindeutige legale Übergänge" if n == 3
                else "Beste Anordnung mit festen Hälften · 24 von 80 betrachteten Kanten ohne Spiegelkante")
    figure.text(0.045, 0.891 if n == 3 else 0.928, subtitle,
                color=INK, fontsize=12.8, va="top")
    figure.text(matrix_label_x, 0.848, "Adjazenzmatrix", color=INK, fontsize=12, weight="bold")
    draw_adjacency_matrix(matrix, groups, neighbors, edges, group_order, group_colors)
    caption = "Kante = eindeutiger legaler Übergang · (dP, dR) = minimale Zugzahlen zu P und R"
    figure.text(0.045, 0.063 if n == 3 else 0.046, caption,
                fontsize=10.5, color=INK)
    figure.text(matrix_label_x, 0.063 if n == 3 else 0.046, "Dunkles Feld = Übergang · jede Kante erscheint zweimal",
                fontsize=10.5, color=INK)
    filename = {3: "zustandsgraph-n3-adjazenz.png", 4: "zustandsgraph-n4-spiegelanordnung-polfarben.png"}[n]
    output = directory / filename
    figure.savefig(output, dpi=170, metadata={"Software": "SYNTROPY · Zustandsraumanalyse"})
    plt.close(figure)


def render_annotated_coordinates(payload, output, config):
    """Reuse the graph layout and label the occupied BFS coordinates."""
    positions = coordinate_graph.deterministic_positions(payload, render_config=config)
    diameter = coordinate_graph.graph_diameter(payload)
    spacing = coordinate_graph.coordinate_spacing(payload)
    figure, ax = plt.subplots(figsize=coordinate_graph.figure_size(payload, positions), dpi=160)
    figure.patch.set_facecolor("#f8fafb")
    ax.set_facecolor("#f8fafb")
    coordinate_graph.draw_distance_lines(ax, payload, positions)
    coordinate_graph.draw_edges(ax, payload, positions, render_config={"edge_color_rgb": "#43586c"})
    coordinate_graph.draw_nodes(ax, payload, positions)
    for pair, nodes in coordinate_graph.roles_by_distance_pair(payload).items():
        x, y = coordinate_graph.scaled_base_position(pair, diameter, spacing)
        highest_node = max(positions[node["role_id"]][1] for node in nodes)
        largest_radius = max(math.sqrt(coordinate_graph.node_size(node["count"])) / 2 for node in nodes)
        ax.annotate(f"({pair[0]}, {pair[1]})", (x, max(y, highest_node)),
                    xytext=(0, largest_radius + 7), textcoords="offset points", ha="center",
                    fontsize=10, color="#253e52", zorder=8,
                    bbox={"facecolor": "#f8fafb", "edgecolor": "none", "pad": 1})
    xs, ys = zip(*positions.values())
    n = payload["metadata"]["N"]
    ax.set(xlim=(min(xs) - 0.9, max(xs) + 0.9), ylim=(min(ys) - 0.9, max(ys) + 1.05),
           title=f"RealState · Koordinatengraph für n={n}")
    ax.title.set_fontweight("bold")
    ax.set_axis_off()
    figure.text(0.5, 0.036, "(dP, dR) · Knotenbeschriftung = Zustände pro struktureller Signaturklasse",
                ha="center", fontsize=10, color="#253e52")
    figure.subplots_adjust(left=0.035, right=0.965, top=0.91, bottom=0.10)
    figure.savefig(output, metadata={"Software": "SYNTROPY · Zustandsraumanalyse"})
    plt.close(figure)


def render_coordinate_graphs(directory, include_heatmaps):
    """Render from compact, precomputed graph and MCCF exports."""
    sizes = (3, 4, 5, 8, 6, 10) if include_heatmaps else (3, 4, 5, 8)
    for n in sizes:
        payload = coordinate_graph.read_json(EXPORTS / f"realstate_role_graph_direct_n{n}.json")
        config = {
            "default": (3.5, -1.5),
            "coordinate_quotient_inset": {"enabled": False},
            "6": (1, -0.4),
            "8": (-2.5, -1),
            "10": {"canvas": (34, 22), "default": (3.5, -1.5), "(5, 5)": (-3, -1.5)},
        }
        heatmap = n in (6, 10)
        if heatmap:
            config["coordinate_heatmap"] = {
                "enabled": True,
                "metric": "state_weighted_mean_mccf_at_coordinate",
                "path": EXPORTS / "portfolio_mccf_n6_n10.parquet",
                "alpha": 1,
                "size_factor": 1.8,
                "draw_behind_nodes": True,
                "cmap": "magma",
                "transform": lambda value: math.log1p(100 * value) / math.log1p(100),
            }
        suffix = "-mccf" if heatmap else ""
        output = directory / f"koordinaten-n{n}{suffix}.png"
        if heatmap:
            coordinate_graph.render_direct_graph(payload, output, render_config=config)
        else:
            render_annotated_coordinates(payload, output, config)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=FIGURES)
    parser.add_argument("--heatmaps", action="store_true", help="Also render the two MCCF plots (requires Polars).")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for n in (3, 4):
        render_state_graph(args.out, n)
    render_coordinate_graphs(args.out, args.heatmaps)


if __name__ == "__main__":
    main()
