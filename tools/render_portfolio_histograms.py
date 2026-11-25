"""Render the curated historical feature histograms from their archived bins."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

from matplotlib import pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator, MultipleLocator
import numpy as np


CASE = Path(__file__).resolve().parents[1] / "DOC/portfolio/B-featureanalyse"
COLORS = {
    "feature_push_a_dist_to_solved": "tab:red",
    "feature_push_m_unique_tokens_touched": "tab:brown",
    "greedy_effort_numpy": "tab:green",
    "random_fast_numpy": "tab:blue",
}
PANEL_LABELS = ("end", "raw", "end | policy target reached")


def draw_bars(ax, panel, policies, normalized):
    present = [policy for policy in policies if policy in panel["counts"]]
    if not present:
        return

    edges = np.asarray(panel["edges"])
    centers = 0.5 * (edges[:-1] + edges[1:])
    width = (edges[1] - edges[0]) * 0.9 / len(present)
    for index, policy in enumerate(present):
        counts = np.asarray(panel["counts"][policy], dtype=float)
        if normalized:
            counts = counts / counts.sum()
        offset = (index - (len(present) - 1) / 2.0) * width
        ax.bar(centers + offset, counts, width=width, color=COLORS[policy],
               alpha=0.82, edgecolor="black", linewidth=0.2)


def render_histograms(data, output):
    policies = data["policies"]
    fig, cells = plt.subplots(2, 5, figsize=(25, 14), squeeze=False)
    for cell in cells.flat:
        cell.set_axis_off()

    for cell, (feature_id, panels) in zip(cells.flat, data["features"].items()):
        height = (0.97 - 0.04 - 2 * 0.08) / 3
        half_centered = feature_id.startswith("m_repetition_rate_")
        for index, (panel, xlabel) in enumerate(zip(panels, PANEL_LABELS, strict=True)):
            y = 0.97 - (index + 1) * height - index * 0.08
            ax = cell.inset_axes([0, y, 1, height])
            draw_bars(ax, panel, policies, normalized=index == 2)
            ax.tick_params(axis="x", labelsize=6, labelbottom=index > 0, labeltop=index == 0, pad=1)
            ax.tick_params(axis="y", labelsize=6)
            ax.grid(alpha=0.25)
            if index == 0:
                ax.set_title(feature_id, fontsize=12)
                ax.xaxis.set_ticks_position("top")
                ax.xaxis.set_label_position("top")
            if half_centered:
                ax.xaxis.set_major_locator(MultipleLocator(0.1))
                ax.grid(which="major", axis="x", alpha=0.35)
            elif panel["counts"]:
                ax.xaxis.set_major_locator(MaxNLocator(nbins=10, integer=True))
            if index == 1 and feature_id.startswith("a_"):
                xlabel = "start"
            ax.set_xlabel(xlabel, fontsize=6, labelpad=2)
            if index == 2:
                ax.set_ylabel("share", fontsize=6, labelpad=2)

    handles = [Line2D([], [], color=COLORS[policy], linewidth=6, alpha=0.82) for policy in policies]
    fig.legend(handles, policies, loc="upper center", bbox_to_anchor=(0.5, 0.974),
               ncol=4, frameon=False, fontsize=8)
    fig.suptitle("Policy Feature Overview (Grouped Histogram Bars)", y=0.995, fontsize=12)
    fig.tight_layout(rect=(0.0, 0.0, 1.0, 0.948))
    fig.savefig(output, bbox_inches="tight", dpi=100)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=CASE / "histogramme.png")
    args = parser.parse_args()
    data = json.loads((CASE / "histogramm-bins.json").read_text(encoding="utf-8"))
    render_histograms(data, args.out)


if __name__ == "__main__":
    main()
