"""Generate the paper figures from the JSONL experiment results.

The statistical unit is the instance: each (dataset, algorithm) value is
averaged over its arrival permutations before plotting.

Usage:
    python scripts/make_figures.py
"""

import collections
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = "outputs/exps"
OUT = "paper/revision/figures/generated"
os.makedirs(OUT, exist_ok=True)


def load(name):
    path = os.path.join(ROOT, name)
    if not os.path.exists(path):
        return []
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


def instance_means(rows, metric):
    buckets = collections.defaultdict(list)
    for row in rows:
        if metric in row:
            buckets[(row["dataset_id"], row["algorithm_id"])].append(
                float(row[metric])
            )
    return {key: float(np.mean(values)) for key, values in buckets.items()}


def values_by_algorithm(rows, metric):
    means = instance_means(rows, metric)
    output = collections.defaultdict(list)
    for (_, algorithm), value in means.items():
        output[algorithm].append(value)
    return output


def save(fig, name):
    path = os.path.join(OUT, name)
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("written", path)


def fig1_main_ubc():
    rows = load("e1_main.jsonl")
    values = values_by_algorithm(rows, "ubc")
    order = [
        "EMSs-K1", "EMSs-AWC-K1", "EPs-K1", "EPs-ABS-K3",
        "EMSs-FIFO-K3", "EMSs-ABS-K3", "EMSs-Full-K3",
    ]
    order = [name for name in order if name in values]
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.boxplot(
        [values[name] for name in order],
        tick_labels=order, showfliers=True,
    )
    ax.set_ylabel("Used bins (UBC)")
    ax.set_title("E1: instance-level UBC distribution")
    ax.tick_params(axis="x", rotation=25)
    ax.grid(axis="y", alpha=0.3)
    save(fig, "fig1_e1_ubc_box.png")


def fig2_ablation():
    rows = load("e2_ablation.jsonl")
    values = values_by_algorithm(rows, "ubc")
    order = [
        "A0-EMSs-K1", "A1-EMSs-AWC-K1",
        "A2-EMSs-FIFO-K2", "A3-EMSs-ABS-K2", "A4-EMSs-Full-K2",
        "A5-EMSs-FIFO-K3", "A6-EMSs-ABS-K3", "A7-EMSs-Full-K3",
    ]
    order = [name for name in order if name in values]
    means = [np.mean(values[name]) for name in order]
    errors = [
        1.96 * np.std(values[name], ddof=1) / np.sqrt(len(values[name]))
        if len(values[name]) > 1 else 0.0
        for name in order
    ]
    fig, ax = plt.subplots(figsize=(8.0, 3.6))
    ax.bar(range(len(order)), means, yerr=errors, capsize=4)
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels(order, rotation=30, ha="right")
    ax.set_ylabel("UBC (mean and 95% CI)")
    ax.set_title("E2: ablation and K_max plateau")
    ax.grid(axis="y", alpha=0.3)
    save(fig, "fig2_e2_ablation.png")


def fig3_rules():
    fig, axes = plt.subplots(1, 2, figsize=(10.0, 3.6))
    for ax, filename, title in [
        (axes[0], "e4_rules.jsonl", "T = 128"),
        (axes[1], "e1_large_rules.jsonl", "T = 640"),
    ]:
        rows = load(filename)
        values = values_by_algorithm(rows, "ubc")
        if filename == "e4_rules.jsonl":
            labels = [
                "fifo-K2", "highest_util-K2", "lowest_util-K2",
                "lifo-K2", "random-K2", "most_fragmented-K2",
            ]
            keys = [f"rule-{label}" for label in labels]
        else:
            labels = ["fifo", "highest_util", "lowest_util"]
            keys = [
                "EMSs-FIFO-K3-large",
                "EMSs-highest_util-K3-large",
                "EMSs-lowest_util-K3-large",
            ]
        means = [np.mean(values.get(key, [0.0])) for key in keys]
        ax.bar(range(len(labels)), means)
        ax.set_xticks(range(len(labels)))
        ax.set_xticklabels(labels, rotation=35, ha="right")
        ax.set_ylabel("UBC")
        ax.set_title(f"Close rules, {title}")
        ax.grid(axis="y", alpha=0.3)
    save(fig, "fig3_e4_rules.png")


def fig4_awc_heatmap():
    rows = load("e3a_eta_m.jsonl")
    values = values_by_algorithm(rows, "ubc")
    etas = sorted({float(name.split("-eta")[1].split("-")[0]) for name in values})
    windows = sorted({int(name.split("-m")[1]) for name in values})
    matrix = np.full((len(etas), len(windows)), np.nan)
    for i, eta in enumerate(etas):
        for j, window in enumerate(windows):
            key = f"awc-eta{eta}-m{window}"
            if key in values:
                matrix[i, j] = np.mean(values[key])
    fig, ax = plt.subplots(figsize=(5.4, 3.4))
    image = ax.imshow(matrix, aspect="auto", cmap="viridis_r")
    ax.set_xticks(range(len(windows)))
    ax.set_xticklabels([str(value) for value in windows])
    ax.set_yticks(range(len(etas)))
    ax.set_yticklabels([f"{value:g}" for value in etas])
    ax.set_xlabel("Window m")
    ax.set_ylabel("Learning rate eta")
    ax.set_title("E3a: AWC UBC")
    fig.colorbar(image, ax=ax, label="UBC")
    save(fig, "fig4_e3a_heatmap.png")


def fig5_e5_generators():
    rows = load("e5_diversity.jsonl")
    values = values_by_algorithm(rows, "ubc")
    # use instance means grouped by generator/size and algorithm
    means = instance_means(rows, "ubc")
    groups = collections.defaultdict(dict)
    for (dataset, algorithm), value in means.items():
        parts = dataset.rsplit("_M", 1)
        generator = parts[0]
        size = parts[1].split("_")[0]
        groups[(generator, size)][algorithm] = value
    generators = sorted({key[0] for key in groups})
    fig, ax = plt.subplots(figsize=(9.0, 3.8))
    algorithms = ["EMSs-ABS-K3", "EMSs-Full-K3", "EPs-K1"]
    width = 0.25
    for index, algorithm in enumerate(algorithms):
        heights = [
            np.mean([g[algorithm] for (gen, _), g in groups.items()
                     if gen == generator and algorithm in g])
            for generator in generators
        ]
        ax.bar(
            np.arange(len(generators)) + (index - 1) * width,
            heights, width, label=algorithm,
        )
    ax.set_xticks(range(len(generators)))
    ax.set_xticklabels(generators, rotation=20)
    ax.set_ylabel("UBC (mean over sizes)")
    ax.set_title("E5: five dataset generators")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.3)
    save(fig, "fig5_e5_generators.png")


def fig6_pareto():
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for filename, marker, label in [
        ("e1_main.jsonl", "o", "E1"),
        ("e5_diversity.jsonl", "^", "E5"),
    ]:
        rows = load(filename)
        ubc = values_by_algorithm(rows, "ubc")
        support = values_by_algorithm(rows, "mean_support_ratio")
        for algorithm in ["EMSs-ABS-K3", "EMSs-Full-K3", "EPs-K1"]:
            if algorithm not in ubc or algorithm not in support:
                continue
            ax.scatter(
                np.mean(ubc[algorithm]), np.mean(support[algorithm]),
                marker=marker, s=60,
            )
            ax.annotate(
                f"{label}-{algorithm}", (
                    np.mean(ubc[algorithm]),
                    np.mean(support[algorithm]),
                ), fontsize=6, xytext=(3, 3), textcoords="offset points",
            )
    ax.set_xlabel("UBC (lower is better)")
    ax.set_ylabel("Mean support ratio (higher is better)")
    ax.set_title("UBC versus support stability")
    ax.grid(alpha=0.3)
    save(fig, "fig6_pareto.png")


def fig7_cdf():
    rows = load("e1_main.jsonl")
    values = values_by_algorithm(rows, "ubc")
    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    for algorithm in ["EMSs-K1", "EMSs-FIFO-K3", "EMSs-Full-K3", "EPs-K1"]:
        if algorithm not in values:
            continue
        sorted_values = np.sort(values[algorithm])
        cdf = np.arange(1, len(sorted_values) + 1) / len(sorted_values)
        ax.step(sorted_values, cdf, where="post", label=algorithm)
    ax.set_xlabel("UBC")
    ax.set_ylabel("CDF over instances")
    ax.set_title("E1: UBC distribution")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    save(fig, "fig7_e1_cdf.png")


def fig8_time():
    rows = load("e1_main.jsonl")
    values = values_by_algorithm(rows, "at_ms")
    order = [
        "EPs-K1", "EMSs-K1", "EMSs-FIFO-K3",
        "EMSs-ABS-K3", "EMSs-Full-K3",
    ]
    order = [name for name in order if name in values]
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    ax.boxplot(
        [values[name] for name in order],
        tick_labels=order, showfliers=False,
    )
    ax.set_ylabel("Decision time per item (ms)")
    ax.set_title("E1: decision time (parallel-run reference)")
    ax.tick_params(axis="x", rotation=20)
    ax.grid(axis="y", alpha=0.3)
    save(fig, "fig8_e1_time.png")


def main():
    fig1_main_ubc()
    fig2_ablation()
    fig3_rules()
    fig4_awc_heatmap()
    fig5_e5_generators()
    fig6_pareto()
    fig7_cdf()
    fig8_time()


if __name__ == "__main__":
    main()