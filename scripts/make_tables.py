"""Generate paper tables directly from experiment JSONL files.

The output is Markdown (easy to paste into Word/LaTeX or convert with
Pandoc).  Every number comes from the JSONL results; nothing is typed
by hand.

Usage:
    python scripts/make_tables.py --output paper/revision/tables.md
"""

import argparse
import collections
import json
import os


def load(path):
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


def group_of(row):
    return row["dataset_id"].rsplit("_s", 1)[0]


METRICS = (
    "ubc",
    "ebu",
    "n_rule2",
    "at_ms",
    "mean_support_ratio",
    "mean_distance",
    "low_support_fraction",
)


def aggregate(rows):
    """(algorithm, group) -> mean of each metric over all runs."""
    buckets = collections.defaultdict(lambda: collections.defaultdict(list))
    for row in rows:
        key = (row["algorithm_id"], group_of(row))
        for metric in METRICS:
            if metric in row:
                buckets[key][metric].append(float(row[metric]))
    result = {}
    for (algorithm, group), values in buckets.items():
        result[(algorithm, group)] = {
            metric: sum(series) / len(series)
            for metric, series in values.items()
        }
    return result


def overall(rows):
    buckets = collections.defaultdict(lambda: collections.defaultdict(list))
    for row in rows:
        for metric in METRICS:
            if metric in row:
                buckets[row["algorithm_id"]][metric].append(
                    float(row[metric])
                )
    return {
        algorithm: {
            metric: sum(series) / len(series)
            for metric, series in values.items()
        }
        for algorithm, values in buckets.items()
    }


def format_value(value, digits=3):
    if value is None:
        return "-"
    return f"{value:.{digits}f}"


def wide_table(rows, title,
               metrics=("ubc", "mean_support_ratio", "mean_distance"),
               digits=3):
    data = aggregate(rows)
    totals = overall(rows)
    groups = sorted({group_of(row) for row in rows})
    algorithms = sorted({row["algorithm_id"] for row in rows})
    lines = [f"### {title}", ""]
    header = "| Algorithm | " + " | ".join(groups) + " | Overall |"
    lines.append(header)
    lines.append(
        "|---|" + "|".join(["---"] * (len(groups) + 1)) + "|"
    )
    for algorithm in algorithms:
        cells = []
        for group in groups:
            values = data.get((algorithm, group))
            if not values:
                cells.append("-")
                continue
            cells.append(
                " / ".join(
                    format_value(values.get(metric), digits)
                    for metric in metrics
                )
            )
        totals_cell = " / ".join(
            format_value(totals[algorithm].get(metric), digits)
            for metric in metrics
        )
        lines.append(
            f"| {algorithm} | " + " | ".join(cells) + f" | {totals_cell} |"
        )
    lines.append("")
    return lines


def compact_table(rows, title, metric="ubc", digits=3):
    totals = overall(rows)
    algorithms = sorted(totals)
    lines = [f"### {title}", "", f"| Algorithm | {metric} |", "|---|---|"]
    for algorithm in algorithms:
        lines.append(
            f"| {algorithm} | {format_value(totals[algorithm].get(metric), digits)} |"
        )
    lines.append("")
    return lines


def multiobjective_table(rows_e1, rows_e5, title):
    e1 = overall(rows_e1)
    e5 = overall(rows_e5)
    algorithms = [
        name for name in sorted(set(e1) & set(e5))
        if name in {"EMSs-ABS-K3", "EMSs-Full-K3", "EPs-K1"}
    ]
    lines = [
        f"### {title}", "",
        "| Algorithm | E1 UBC | E1 support | E1 distance "
        "| E5 UBC | E5 support | E5 distance |",
        "|---|---|---|---|---|---|---|",
    ]
    for name in algorithms:
        lines.append(
            f"| {name} | {e1[name]['ubc']:.3f} "
            f"| {e1[name]['mean_support_ratio']:.4f} "
            f"| {e1[name]['mean_distance']:.2f} "
            f"| {e5[name]['ubc']:.3f} "
            f"| {e5[name]['mean_support_ratio']:.4f} "
            f"| {e5[name]['mean_distance']:.2f} |"
        )
    lines.append("")
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", default="paper/revision/tables.md"
    )
    parser.add_argument("--root", default="outputs/exps")
    args = parser.parse_args()

    root = args.root
    lines = ["# Experiment tables (generated from JSONL)", ""]

    specs = [
        (3, "e1_main.jsonl", "Main comparison (T=128, 50 instances)", "wide"),
        (4, "e1_large.jsonl", "Large instances (T=640, 15 instances)", "wide"),
        (5, "e2_ablation.jsonl", "Ablation and K_max plateau (T=128)", "wide"),
        (6, "__multiobjective__", "Multi-objective summary (E1 and E5)", "multi"),
        (7, "e4_rules.jsonl", "Close rules (T=128)", "wide"),
        (8, "e1_large_rules.jsonl", "Close rules (T=640)", "wide"),
        (9, "e3a_eta_m.jsonl", "AWC eta/window sensitivity", "compact"),
        (10, "e3c_fixed_stage1.jsonl", "Fixed-weight grid", "compact"),
        (11, "e5_diversity.jsonl", "Dataset diversity (5 generators, 2-3 sizes)", "wide"),
        (12, "e3e_versions.jsonl", "AWC versions (appendix)", "compact"),
        (13, "e3d_thresholds.jsonl", "Pruning-threshold sensitivity (appendix)", "compact"),
        (14, "e3g_blend.jsonl", "Blended AWC (appendix)", "compact"),
        (15, "e3b_init.jsonl", "Initial-weight sensitivity (appendix)", "compact"),
    ]

    for number, filename, title, kind in specs:
        label = f"Table {number}: {title}"
        if kind == "multi":
            e1_rows = load(os.path.join(root, "e1_main.jsonl"))
            e5_rows = load(os.path.join(root, "e5_diversity.jsonl"))
            lines.extend(multiobjective_table(e1_rows, e5_rows, label))
            continue
        rows = load(os.path.join(root, filename))
        if not rows:
            lines.append(f"### {label}")
            lines.append("")
            lines.append("_not available_")
            lines.append("")
            continue
        if kind == "wide":
            lines.extend(wide_table(rows, label))
        else:
            lines.extend(compact_table(rows, label))
        lines.append(
            f"_source: {filename}, {len(rows)} runs_\n"
        )

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines))
    print(f"written {args.output}")


if __name__ == "__main__":
    main()