"""Create a graphical abstract for the CAOR manuscript.

The figure follows Elsevier's landscape recommendation: 13 cm x 5 cm
at 300 dpi (approximately 1535 x 591 pixels), with a 5:2 aspect ratio.
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import (
    FancyBboxPatch, Rectangle, FancyArrowPatch, Circle
)

plt.rcParams.update({
    "font.family": "Arial",
    "font.size": 7,
    "axes.linewidth": 0.0,
})

NAVY = "#16324F"
ORANGE = "#D97706"
TEAL = "#0F766E"
RED = "#B91C1C"
GREEN = "#15803D"
GRAY = "#6B7280"
LIGHT = "#F3F4F6"
BLUE_BG = "#EFF6FF"
GREEN_BG = "#F0FDF4"

fig = plt.figure(figsize=(13 / 2.54, 5 / 2.54))
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 13)
ax.set_ylim(0, 5)
ax.set_aspect("equal")
ax.axis("off")
fig.patch.set_facecolor("white")


def panel(x, y, w, h, face, edge="#D1D5DB"):
    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.02,rounding_size=0.08",
        facecolor=face, edgecolor=edge, linewidth=0.8,
    ))


def container(x, y, w=0.72, h=1.15, lw=1.1, color=NAVY, face="white"):
    ax.add_patch(Rectangle(
        (x, y), w, h, facecolor=face, edgecolor=color, linewidth=lw,
    ))


def box(x, y, w, h, color="#DCE6F1", edge=NAVY, lw=0.5):
    ax.add_patch(Rectangle(
        (x, y), w, h, facecolor=color, edgecolor=edge, linewidth=lw,
    ))


def arrow(x1, y1, x2, y2, color=NAVY, lw=1.0, rad=0.0):
    ax.add_patch(FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>", mutation_scale=8,
        linewidth=lw, color=color,
        connectionstyle=f"arc3,rad={rad}",
        shrinkA=1, shrinkB=1,
    ))


def check(x, y, r=0.12):
    ax.add_patch(Circle((x, y), r, facecolor=GREEN, edgecolor="none"))
    ax.plot(
        [x - 0.055, x - 0.010, x + 0.060],
        [y, y - 0.045, y + 0.055],
        color="white", linewidth=1.2, solid_capstyle="round",
    )


# Title
ax.text(6.5, 4.72, "Two-layer EMS for online 3D bin packing",
        ha="center", va="center", fontsize=9, fontweight="bold", color=NAVY)

# ---------------- Panel A: problem ----------------
panel(0.25, 0.28, 3.35, 4.05, LIGHT)
ax.text(0.45, 4.10, "Single-bin EMS", fontsize=8, fontweight="bold",
        color=NAVY, va="center")

container(0.95, 1.15, w=1.55, h=2.25)
# packed boxes
box(1.00, 1.20, 0.78, 0.48, "#DCE6F1")
box(1.82, 1.20, 0.62, 0.66, "#E5E7EB")
box(1.00, 1.72, 0.50, 0.58, "#E5E7EB")
box(1.54, 1.76, 0.90, 0.44, "#DCE6F1")
box(1.04, 2.38, 0.68, 0.52, "#E5E7EB")
box(1.78, 2.40, 0.66, 0.38, "#DCE6F1")

# fragmented EMS
for (x, y, w, h) in [
    (1.02, 2.98, 0.50, 0.28),
    (1.62, 2.90, 0.78, 0.34),
    (1.06, 1.93, 0.28, 0.30),
    (2.36, 1.22, 0.10, 0.40),
]:
    ax.add_patch(Rectangle(
        (x, y), w, h, facecolor="none", edgecolor=RED,
        linewidth=0.7, linestyle=(0, (2, 2)),
    ))

# current item that does not fit
box(2.72, 3.12, 0.38, 0.26, "#FEE2E2", RED, 0.9)
ax.text(2.91, 3.50, "next item", ha="center", va="bottom",
        fontsize=6, color=RED)

ax.text(0.48, 0.78, "premature closure", fontsize=7.2,
        color=RED, fontweight="bold", va="center")
ax.text(0.48, 0.52, "wasted residual space", fontsize=6.2,
        color=GRAY, va="center")

# ---------------- Panel B: method ----------------
panel(4.05, 0.28, 4.05, 4.05, BLUE_BG)
ax.text(4.25, 4.10, "Two-layer EMS", fontsize=8, fontweight="bold",
        color=NAVY, va="center")

# ABS row
ax.text(4.25, 3.68, "ABS: keep $K_{max}=3$ bins active",
        fontsize=7.0, color=NAVY, va="center")
for i, x in enumerate([4.45, 5.38, 6.31]):
    container(x, 2.45, w=0.72, h=1.02, lw=0.9)
    box(x + 0.07, 2.53, 0.26, 0.22, "#DCE6F1", NAVY, 0.4)
    box(x + 0.38, 2.53, 0.25, 0.30, "#E5E7EB", NAVY, 0.4)
    box(x + 0.07, 2.82, 0.22, 0.28, "#E5E7EB", NAVY, 0.4)
    check(x + 0.36, 3.23, 0.11)

# AWC row
ax.text(4.25, 2.05, "AWC: adapt weights online",
        fontsize=7.0, color=NAVY, va="center")
bar_x = [4.55, 5.25, 5.95]
bar_h = [0.72, 0.52, 0.36]
bar_col = [NAVY, ORANGE, TEAL]
labels = ["space", "stability", "distance"]
for x, h, c, lab in zip(bar_x, bar_h, bar_col, labels):
    ax.add_patch(Rectangle((x, 0.72), 0.38, h, facecolor=c,
                           edgecolor="white", linewidth=0.4))
    ax.text(x + 0.19, 0.61, lab, ha="center", va="top",
            fontsize=5.6, color=NAVY)
arrow(6.62, 1.05, 6.62, 1.55, color=TEAL, lw=1.0, rad=-0.35)
ax.text(6.84, 1.30, "feedback", fontsize=5.6, color=TEAL,
        ha="left", va="center")

# ---------------- Panel C: evidence ----------------
panel(8.45, 0.28, 4.30, 4.05, GREEN_BG)
ax.text(8.65, 4.10, "Evidence", fontsize=8, fontweight="bold",
        color=NAVY, va="center")

# used bins
ax.text(8.65, 3.62, "Used bins", fontsize=7.2, color=NAVY,
        fontweight="bold", va="center")
# single
ax.add_patch(Rectangle((9.05, 3.10), 1.35, 0.22,
                       facecolor="#D1D5DB", edgecolor="none"))
ax.text(9.10, 3.22, "single 3.93", fontsize=6.0, color=GRAY,
        va="center", ha="left")
# ABS
ax.add_patch(Rectangle((9.05, 2.78), 1.04, 0.22,
                       facecolor=NAVY, edgecolor="none"))
ax.text(10.17, 2.89, "ABS 3.03", fontsize=6.0, color=NAVY,
        va="center", ha="left")
ax.text(11.55, 2.96, "−23%", fontsize=8.0, color=ORANGE,
        fontweight="bold", va="center")

# dynamic stacking
ax.text(8.65, 2.28, "Dynamic stacking pass", fontsize=7.2,
        color=NAVY, fontweight="bold", va="center")
ax.add_patch(Rectangle((9.05, 1.78), 0.84, 0.20,
                       facecolor="#D1D5DB", edgecolor="none"))
ax.text(9.95, 1.88, "56/70", fontsize=6.0, color=GRAY,
        va="center", ha="left")
ax.add_patch(Rectangle((9.05, 1.48), 1.04, 0.20,
                       facecolor=GREEN, edgecolor="none"))
ax.text(10.17, 1.58, "69/70", fontsize=6.0, color=GREEN,
        va="center", ha="left")
check(11.62, 1.58, 0.12)
ax.text(11.80, 1.58, "+13", fontsize=6.5, color=GREEN,
        va="center", ha="left")

# bottom note
ax.text(6.5, 0.10,
        "strict online  |  7 heterogeneity levels  |  10 arrival sequences",
        ha="center", va="bottom", fontsize=5.8, color=GRAY)

# arrows between panels
arrow(3.62, 2.25, 4.02, 2.25, color=NAVY, lw=1.2)
arrow(8.12, 2.25, 8.42, 2.25, color=NAVY, lw=1.2)

out_png = "paper/revision/final/figures/graphical_abstract.png"
out_pdf = "paper/revision/final/figures/graphical_abstract.pdf"
fig.savefig(out_png, dpi=300, facecolor="white")
fig.savefig(out_pdf, facecolor="white")
plt.close(fig)
print("written", out_png)
print("written", out_pdf)