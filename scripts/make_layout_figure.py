"""Generate Figure 5 with the repository's Visualize_Packing drawing style.

Adapted from src/bpp/core/Visualize_Packing.py: the same 3D box/face
drawing is used, but three configurations are placed side by side and
the axis labels/ticks are removed for a journal figure.

Usage:
    python scripts/make_layout_figure.py
"""

import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.bpp.algorithms.ems.Empty_Maximal_Spaces import empty_maximal_spaces
from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import Bin, Item
from src.bpp.core.Generate_Packing_Dataset import random_recursive_cut
from src.bpp.core.Class_3D_BPP import Bin, Item

WEIGHTS = (0.5, 0.25, 0.25)
CONFIGS = [
    ("EMSs", EMSConfig(max_active_bins=1, use_awc=False, use_abs=False,
                       awc_init=WEIGHTS, enforce_ems_containment=False)),
    ("EMSs-AWC", EMSConfig(max_active_bins=1, use_awc=True, use_abs=False,
                           awc_init=WEIGHTS, enforce_ems_containment=False)),
    ("EMSs-Full", EMSConfig(max_active_bins=2, use_awc=True, use_abs=True,
                            awc_init=WEIGHTS, enforce_ems_containment=False)),
]


def draw_bin(ax, bin_):
    """Draw one bin using the same box/face convention as Visualize_Packing."""
    L, W, H = bin_.get_size()
    ax.set_xlim([0, W])
    ax.set_ylim([0, L])
    ax.set_zlim([0, H])
    ax.set_box_aspect([max(W, 1), max(L, 1), max(H, 1)])
    ax.view_init(elev=22, azim=-58)

    edges = [
        [(0, 0, 0), (W, 0, 0)], [(W, 0, 0), (W, L, 0)],
        [(W, L, 0), (0, L, 0)], [(0, L, 0), (0, 0, 0)],
        [(0, 0, H), (W, 0, H)], [(W, 0, H), (W, L, H)],
        [(W, L, H), (0, L, H)], [(0, L, H), (0, 0, H)],
        [(0, 0, 0), (0, 0, H)], [(W, 0, 0), (W, 0, H)],
        [(W, L, 0), (W, L, H)], [(0, L, 0), (0, L, H)],
    ]
    for edge in edges:
        ax.plot3D(*zip(*edge), color="black", linewidth=0.8)

    for item in bin_.placed_items:
        x_min, y_min, z_min = item.get_lrb_coord()
        x_max, y_max, z_max = item.get_rft_coord()
        vertices = [
            [x_min, y_min, z_min], [x_min, y_max, z_min],
            [x_max, y_max, z_min], [x_max, y_min, z_min],
            [x_min, y_min, z_max], [x_min, y_max, z_max],
            [x_max, y_max, z_max], [x_max, y_min, z_max],
        ]
        faces = [
            [vertices[j] for j in [0, 1, 2, 3]],
            [vertices[j] for j in [4, 5, 6, 7]],
            [vertices[j] for j in [0, 1, 5, 4]],
            [vertices[j] for j in [2, 3, 7, 6]],
            [vertices[j] for j in [1, 2, 6, 5]],
            [vertices[j] for j in [0, 3, 7, 4]],
        ]
        rng = np.random.default_rng(int(item.id))
        ax.add_collection3d(Poly3DCollection(
            faces, alpha=0.78, linewidths=0.6,
            edgecolors="black", facecolors=rng.random(3),
        ))

    ax.set_axis_off()
    ax.set_title(
        f"{bin_.id}  Uti={bin_.get_utilization():.3f}", fontsize=8
    )


def main():
    os.makedirs("paper/revision/figures/generated", exist_ok=True)
    import random
    sizes = random_recursive_cut(100, 100, 100, 64, 10, 0.35,
                                 seed=42, ratio_std=0.3)
    pool = [s for s in sizes for _ in range(2)]
    random.Random(9).shuffle(pool)
    items = [Item(*s) for s in pool]
    results = []
    for name, config in CONFIGS:
        Bin.bin_id = 1
        Item.item_id = 1
        bins = empty_maximal_spaces((100, 100, 100), items, config)
        results.append((name, bins))
        print(name, [round(b.get_utilization(), 3) for b in bins])

    max_bins = max(len(bins) for _, bins in results)
    fig = plt.figure(figsize=(9.0, 2.9 * max_bins))
    for col, (name, bins) in enumerate(results):
        for row, bin_ in enumerate(bins):
            ax = fig.add_subplot(max_bins, 3, row * 3 + col + 1,
                                 projection="3d")
            draw_bin(ax, bin_)
            ax.set_title(
                f"{name}, bin {bin_.id}  Uti={bin_.get_utilization():.3f}",
                fontsize=8,
            )
    fig.tight_layout()
    out = "paper/revision/figures/generated/fig_layouts.png"
    fig.savefig(out, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("written", out)


if __name__ == "__main__":
    main()