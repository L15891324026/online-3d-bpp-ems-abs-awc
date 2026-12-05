"""Instance-level statistical analysis of experiment JSONL results.

The analysis unit is the **instance** (a dataset_id / cutting seed), not
the arrival permutation.  For each (instance, algorithm) the metric is
first averaged over the instance's shuffle seeds; paired tests then use
one value per instance.  This avoids the pseudo-replication of treating
permutations as independent samples.

Outputs:
* console summary with per-algorithm means and 95% bootstrap CIs;
* ``<prefix>_summary.csv``: per (cv, algorithm) metrics;
* ``<prefix>_comparisons.csv``: paired Wilcoxon, Holm-adjusted p,
  rank-biserial effect size, win rate and Wilson interval.

Usage:
    python scripts/analyze_results.py --input outputs/exps/w2_pilot.jsonl \
        --baseline EMSs-Full-K3 --metric ubc
"""

import argparse
import json
import math
import os

import numpy as np
from scipy.stats import rankdata, wilcoxon


def load_rows(path):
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
    """Average each (dataset, algorithm) over its shuffle seeds."""
    buckets = {}
    for row in rows:
        key = (row["dataset_id"], row["algorithm_id"])
        buckets.setdefault(key, []).append(float(row[metric]))
    return {key: float(np.mean(values)) for key, values in buckets.items()}


def instance_group(rows):
    """Map dataset_id -> analysis group.

    The realized CV of a cutting seed drifts substantially within the
    same ``max_dim_prob``, so grouping by rounded CV would leave one or
    two instances per group.  Dataset ids are named ``<group>_s<seed>``
    by the grid generators; the prefix before ``_s`` is the group.
    """
    mapping = {}
    for row in rows:
        dataset_id = row["dataset_id"]
        mapping.setdefault(
            dataset_id, dataset_id.rsplit("_s", 1)[0]
        )
    return mapping


def bootstrap_ci(values, n_boot=10000, seed=0):
    values = np.asarray(values, dtype=float)
    if len(values) == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    means = [
        float(np.mean(rng.choice(values, size=len(values), replace=True)))
        for _ in range(n_boot)
    ]
    return (
        float(np.percentile(means, 2.5)),
        float(np.percentile(means, 97.5)),
    )


def paired_effect_and_p(a, b):
    """Rank-biserial effect size and two-sided Wilcoxon p-value."""
    a = np.asarray(a, dtype=float)
    b = np.asarray(b, dtype=float)
    differences = a - b
    nonzero = differences[differences != 0]
    if len(nonzero) == 0:
        return 0.0, 1.0
    try:
        _, p_value = wilcoxon(a, b, alternative="two-sided")
    except ValueError:
        p_value = 1.0
    ranks = rankdata(np.abs(nonzero))
    positive = ranks[nonzero > 0].sum()
    negative = ranks[nonzero < 0].sum()
    denominator = positive + negative
    effect = (positive - negative) / denominator if denominator else 0.0
    return float(effect), float(p_value)


def holm_adjust(p_values):
    count = len(p_values)
    order = np.argsort(p_values)
    adjusted = np.empty(count)
    previous = 0.0
    for rank, index in enumerate(order):
        value = min(1.0, (count - rank) * p_values[index])
        value = max(value, previous)
        adjusted[index] = value
        previous = value
    return adjusted


def wilson_interval(successes, total, z=1.96):
    if total == 0:
        return (0.0, 0.0)
    proportion = successes / total
    denominator = 1 + z * z / total
    center = (proportion + z * z / (2 * total)) / denominator
    half = (
        z
        * math.sqrt(
            proportion * (1 - proportion) / total + z * z / (4 * total * total)
        )
        / denominator
    )
    return (max(0.0, center - half), min(1.0, center + half))


def group_key(group):
    """Analysis group label (dataset prefix)."""
    return group


def summarize(rows, metric, baseline):
    means = instance_means(rows, metric)
    groups = instance_group(rows)
    algorithms = sorted({row["algorithm_id"] for row in rows})
    datasets = sorted({row["dataset_id"] for row in rows})

    summary_rows = []
    for algorithm in algorithms:
        values = [
            means[(dataset, algorithm)]
            for dataset in datasets
            if (dataset, algorithm) in means
        ]
        low, high = bootstrap_ci(values)
        summary_rows.append(
            {
                "algorithm": algorithm,
                "metric": metric,
                "n_instances": len(values),
                "mean": float(np.mean(values)) if values else float("nan"),
                "ci_low": low,
                "ci_high": high,
            }
        )

    # Per-CV and overall paired comparisons against the baseline.
    comparison_rows = []
    scopes = {"overall": datasets}
    for dataset in datasets:
        scopes.setdefault(group_key(groups[dataset]), []).append(dataset)

    for scope, scope_datasets in scopes.items():
        candidates = [a for a in algorithms if a != baseline]
        raw_p = []
        effects = []
        wins = []
        pairs = []
        for algorithm in candidates:
            paired_dataset = [
                dataset
                for dataset in scope_datasets
                if (dataset, baseline) in means
                and (dataset, algorithm) in means
            ]
            a = [means[(dataset, baseline)] for dataset in paired_dataset]
            b = [means[(dataset, algorithm)] for dataset in paired_dataset]
            if not paired_dataset:
                raw_p.append(1.0)
                effects.append(0.0)
                wins.append((0, 0))
                pairs.append(0)
                continue
            effect, p_value = paired_effect_and_p(a, b)
            raw_p.append(p_value)
            effects.append(effect)
            # Higher-is-better metrics: utilization and support ratios.
            higher_is_better = {
                "ebu",
                "tbu",
                "avg_util_all",
                "mean_support_ratio",
                "min_support_ratio",
            }
            if metric in higher_is_better:
                win_count = sum(1 for x, y in zip(a, b) if y > x)
            else:
                win_count = sum(1 for x, y in zip(a, b) if y < x)
            wins.append((win_count, len(paired_dataset)))
            pairs.append(len(paired_dataset))

        adjusted = holm_adjust(np.asarray(raw_p)) if raw_p else []
        for index, algorithm in enumerate(candidates):
            win_count, total = wins[index]
            low, high = wilson_interval(win_count, total)
            comparison_rows.append(
                {
                    "scope": scope,
                    "baseline": baseline,
                    "algorithm": algorithm,
                    "metric": metric,
                    "n_pairs": pairs[index],
                    "p_value": raw_p[index],
                    "p_holm": float(adjusted[index]) if len(adjusted) else 1.0,
                    "effect_rank_biserial": effects[index],
                    "win_count": win_count,
                    "win_rate": win_count / total if total else 0.0,
                    "win_ci_low": low,
                    "win_ci_high": high,
                }
            )
    return summary_rows, comparison_rows


def write_csv(path, rows, columns):
    import csv

    with open(path, "w", newline="", encoding="utf-8-sig") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({column: row.get(column, "") for column in columns})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True)
    parser.add_argument("--metric", default="ubc")
    parser.add_argument("--baseline", default=None)
    parser.add_argument("--prefix", default=None)
    args = parser.parse_args()

    rows = load_rows(args.input)
    if not rows:
        raise SystemExit("no successful rows found")
    algorithms = sorted({row["algorithm_id"] for row in rows})
    baseline = args.baseline or algorithms[0]
    prefix = args.prefix or os.path.splitext(args.input)[0]

    summary_rows, comparison_rows = summarize(rows, args.metric, baseline)

    print(f"input: {args.input}")
    print(f"metric: {args.metric} | baseline: {baseline}")
    print(f"instances: {len(set(row['dataset_id'] for row in rows))} | "
          f"algorithms: {len(algorithms)} | runs: {len(rows)}")
    print()
    print(f"{'algorithm':24s} {'n':>3s} {'mean':>10s} {'95% CI':>22s}")
    for row in summary_rows:
        print(
            f"{row['algorithm']:24s} {row['n_instances']:3d} "
            f"{row['mean']:10.4f} "
            f"[{row['ci_low']:.4f}, {row['ci_high']:.4f}]"
        )
    print()
    print("effect = rank-biserial of (baseline - algorithm); "
          "negative favors baseline for lower-is-better metrics")
    print(f"{'scope':10s} {'algorithm':24s} {'p':>7s} {'p_holm':>7s} "
          f"{'effect':>7s} {'win':>10s}")
    for row in comparison_rows:
        print(
            f"{row['scope']:10s} {row['algorithm']:24s} "
            f"{row['p_value']:7.4f} {row['p_holm']:7.4f} "
            f"{row['effect_rank_biserial']:7.3f} "
            f"{row['win_count']:4d}/{row['n_pairs']:<4d}"
        )

    write_csv(
        prefix + "_summary.csv",
        summary_rows,
        ["algorithm", "metric", "n_instances", "mean", "ci_low", "ci_high"],
    )
    write_csv(
        prefix + "_comparisons.csv",
        comparison_rows,
        [
            "scope", "baseline", "algorithm", "metric", "n_pairs",
            "p_value", "p_holm", "effect_rank_biserial",
            "win_count", "win_rate", "win_ci_low", "win_ci_high",
        ],
    )
    print()
    print(f"written: {prefix}_summary.csv, {prefix}_comparisons.csv")


if __name__ == "__main__":
    main()