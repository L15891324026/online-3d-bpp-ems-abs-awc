"""Redraw the K_max sensitivity figure in black and white.

Reads the controlled timing results, aggregates UBC and EBU over the
10 shuffles, and writes a two-panel figure without a title or grid.

Usage:
    python scripts/make_kmax_figure.py
"""

import collections
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = "outputs/exps/timing_x3_kmax_large.jsonl"
OUT = "paper/revision/final/figures/fig_kmax_large.png"
OUT_PDF = "paper/revision/final/figures/fig_kmax_large.pdf"
OUT_TIF = "paper/revision/final/figures/fig_kmax_large.tif"


def load(path):
    rows = []
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            entry = json.loads(line)
            if entry.get("status") == "ok":
                rows.append(entry)
    return rows


def main():
    rows = load(ROOT)
    by_k = collections.defaultdict(list)
    for row in rows:
        k = int(row["algorithm_id"].rsplit("K", 1)[1])
        by_k[k].append(row)

    ks = sorted(by_k)
    ubc_mean = [np.mean([r["ubc"] for r in by_k[k]]) for k in ks]
    ubc_std = [
        np.std([r["ubc"] for r in by_k[k]], ddof=1) for k in ks
    ]
    ebu_mean = [np.mean([r["ebu"] for r in by_k[k]]) for k in ks]
    ebu_std = [
        np.std([r["ebu"] for r in by_k[k]], ddof=1) for k in ks
    ]

    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "font.size": 9,
        "axes.linewidth": 0.8,
        "xtick.direction": "in",
        "ytick.direction": "in",
    })

    fig, axes = plt.subplots(
        1, 2, figsize=(7.2, 2.8), sharex=True,
        gridspec_kw={"wspace": 0.35},
    )
    panels = [
        (axes[0], ubc_mean, ubc_std, "UBC"),
        (axes[1], ebu_mean, ebu_std, "EBU"),
    ]

    for ax, mean, std, ylabel in panels:
        ax.errorbar(
            ks, mean, yerr=std,
            fmt="o-", color="black", ecolor="black",
            markerfacecolor="black", markeredgecolor="black",
            markersize=4.0, linewidth=1.0,
            capsize=3.0, elinewidth=0.8, capthick=0.8,
        )
        ax.set_xlabel(r"$K_{\max}$")
        ax.set_ylabel(ylabel)
        ax.set_xticks(ks)
        ax.grid(False)
        ax.margins(x=0.06, y=0.15)
        ax.tick_params(
            direction="in", top=True, right=True,
            length=3.0, width=0.8,
        )
        for spine in ax.spines.values():
            spine.set_color("black")
            spine.set_linewidth(0.8)

    fig.savefig(
        OUT, dpi=300, bbox_inches="tight", pad_inches=0.02,
        facecolor="white",
    )
    fig.savefig(
        OUT_PDF, bbox_inches="tight", pad_inches=0.02,
        facecolor="white",
    )
    fig.savefig(
        OUT_TIF, dpi=600, bbox_inches="tight", pad_inches=0.02,
        facecolor="white", format="tiff",
        pil_kwargs={"compression": "tiff_lzw"},
    )
    plt.close(fig)
    print("written", OUT)
    print("written", OUT_PDF)
    print("written", OUT_TIF)


if __name__ == "__main__":
    main()