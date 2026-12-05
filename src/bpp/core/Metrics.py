"""Packing metrics computed from the algorithm's bin objects.

Definitions (revised after the author's clarification):

* The algorithm fills active bins in creation order (first-fit by open
  order), so earlier-opened bins are packed relatively full.  The
  **last-opened non-empty bin** is the tail bin: its low utilization is
  caused by the sequence ending, not by the algorithm.
* ``effective bins`` are all other non-empty bins.  Their utilization
  is attributable to the algorithm and is the population EBU measures.
* ``n_ems_exhausted`` counts effective bins closed because no usable
  EMS remained (natural end); ``n_rule2`` counts effective bins closed
  while they still had room, because the current item fitted nowhere
  (the event ABS is designed to avoid).
* Low-utilization bins are counted within the effective set using a
  threshold-free rule (unused volume can still hold the largest item of
  the instance), with a fixed-threshold count as a sensitivity check.
  The tail bin is reported separately and never counted against the
  algorithm.

This keeps the original EBU motivation while making the definition
well-defined when several bins are open at the end of the sequence.
"""

import math
from dataclasses import asdict, dataclass
from typing import Iterable, List

import numpy as np


@dataclass
class PackingMetrics:
    ubc: int
    avg_util_all: float
    ebu: float
    tbu: float
    n_effective: int
    n_active_at_end: int
    n_ems_exhausted: int
    n_rule2: int
    low_util_effective_bins: int
    low_util_tail_bin: int
    low_util_all_bins: int
    low_util_effective_ratio: float
    low_util_effective_fixed: int
    gap_to_lb: float
    total_waste: float
    tail_waste: float
    at_ms: float
    p50_ms: float
    p95_ms: float
    p99_ms: float
    mt_ms: float
    ems_count_mean: float
    candidate_count_mean: float
    bins_scanned_mean: float
    ems_scanned_mean: float
    positions_scanned_mean: float
    feasible_scanned_mean: float
    stable_scanned_mean: float
    feasible_selected_mean: float
    stable_selected_mean: float
    single_candidate_ratio: float
    tail_bin_id: int
    # Multi-objective indicators: stability and origin distance.
    mean_support_ratio: float
    min_support_ratio: float
    low_support_fraction: float
    mean_distance: float
    max_distance: float

    def to_dict(self):
        return asdict(self)


def _used_volume(bin_) -> float:
    return sum(item.get_volume() for item in bin_.placed_items)


def compute_metrics(
    bins: Iterable,
    bin_volume: float,
    low_util_threshold: float = 0.3,
) -> PackingMetrics:
    """Compute the revised metric set for one packing run."""
    bins = [bin_ for bin_ in bins if bin_.placed_items]
    if not bins:
        return PackingMetrics(
            ubc=0,
            avg_util_all=0.0,
            ebu=0.0,
            tbu=0.0,
            n_effective=0,
            n_active_at_end=0,
            n_ems_exhausted=0,
            n_rule2=0,
            low_util_effective_bins=0,
            low_util_tail_bin=0,
            low_util_all_bins=0,
            low_util_effective_ratio=0.0,
            low_util_effective_fixed=0,
            gap_to_lb=0.0,
            total_waste=0.0,
            tail_waste=0.0,
            at_ms=0.0,
            p50_ms=0.0,
            p95_ms=0.0,
            p99_ms=0.0,
            mt_ms=0.0,
            ems_count_mean=0.0,
            candidate_count_mean=0.0,
            bins_scanned_mean=0.0,
            ems_scanned_mean=0.0,
            positions_scanned_mean=0.0,
            feasible_scanned_mean=0.0,
            stable_scanned_mean=0.0,
            feasible_selected_mean=0.0,
            stable_selected_mean=0.0,
            single_candidate_ratio=0.0,
            tail_bin_id=-1,
            mean_support_ratio=0.0,
            min_support_ratio=0.0,
            low_support_fraction=0.0,
            mean_distance=0.0,
            max_distance=0.0,
        )

    utilizations = [bin_.get_utilization() for bin_ in bins]
    used_volumes = [_used_volume(bin_) for bin_ in bins]
    total_volume = sum(used_volumes)
    ubc = len(bins)

    # Tail bin = last-opened non-empty bin (largest global bin id).
    tail_bin = max(bins, key=lambda bin_: bin_.id)
    effective_bins = [bin_ for bin_ in bins if bin_ is not tail_bin]

    effective = [bin_.get_utilization() for bin_ in effective_bins]
    n_active_at_end = sum(
        1 for bin_ in bins if bin_.close_reason == "active"
    )
    n_ems_exhausted = sum(
        1 for bin_ in effective_bins
        if bin_.close_reason == "ems_exhausted"
    )
    n_rule2 = sum(
        1 for bin_ in effective_bins if bin_.close_reason == "rule2"
    )

    items: List = [item for bin_ in bins for item in bin_.placed_items]
    max_item_volume = max((item.get_volume() for item in items), default=0.0)

    def _is_low_util(bin_):
        """Unused volume could still hold the largest item of the instance."""
        return bin_volume - _used_volume(bin_) >= max_item_volume

    low_util_effective_bins = sum(
        1 for bin_ in effective_bins if _is_low_util(bin_)
    )
    low_util_tail_bin = 1 if _is_low_util(tail_bin) else 0
    low_util_all_bins = low_util_effective_bins + low_util_tail_bin
    low_util_effective_ratio = (
        low_util_effective_bins / len(effective_bins)
        if effective_bins else 0.0
    )
    low_util_effective_fixed = sum(
        1 for util in effective if util < low_util_threshold
    )

    lower_bound = math.ceil(total_volume / bin_volume) if bin_volume > 0 else 0
    gap_to_lb = (ubc - lower_bound) / lower_bound if lower_bound > 0 else 0.0

    times = [
        item.get_place_time()
        for item in items
        if item.get_place_time() is not None
    ]
    if times:
        at_ms = float(np.mean(times))
        p50, p95, p99 = (
            float(value) for value in np.percentile(times, [50, 95, 99])
        )
        mt_ms = float(max(times))
    else:
        at_ms = p50 = p95 = p99 = mt_ms = 0.0

    ems_counts = [item.n_ems for item in items if item.n_ems is not None]
    candidate_counts = [
        item.n_candidates for item in items if item.n_candidates is not None
    ]
    bins_scanned = [
        item.n_bins_scanned for item in items
        if item.n_bins_scanned is not None
    ]
    ems_scanned = [
        item.n_ems_scanned for item in items
        if item.n_ems_scanned is not None
    ]
    positions_scanned = [
        item.n_positions_scanned for item in items
        if item.n_positions_scanned is not None
    ]
    feasible_scanned = [
        item.n_feasible_scanned for item in items
        if item.n_feasible_scanned is not None
    ]
    stable_scanned = [
        item.n_stable_scanned for item in items
        if item.n_stable_scanned is not None
    ]
    feasible_selected = [
        item.n_feasible_selected for item in items
        if item.n_feasible_selected is not None
    ]
    stable_selected = [
        item.n_stable_selected for item in items
        if item.n_stable_selected is not None
    ]
    single_candidate_ratio = (
        sum(1 for count in candidate_counts if count == 1)
        / len(candidate_counts)
        if candidate_counts
        else 0.0
    )

    support_ratios = [
        max(0.0, min(1.0, 1.0 - item.stability_score))
        for item in items
        if item.stability_score is not None
    ]
    distances = [
        item.distance_score
        for item in items
        if item.distance_score is not None
    ]

    return PackingMetrics(
        ubc=ubc,
        avg_util_all=(
            total_volume / (ubc * bin_volume) if bin_volume > 0 else 0.0
        ),
        ebu=float(np.mean(effective)) if effective else 0.0,
        tbu=tail_bin.get_utilization(),
        n_effective=len(effective_bins),
        n_active_at_end=n_active_at_end,
        n_ems_exhausted=n_ems_exhausted,
        n_rule2=n_rule2,
        low_util_effective_bins=low_util_effective_bins,
        low_util_tail_bin=low_util_tail_bin,
        low_util_all_bins=low_util_all_bins,
        low_util_effective_ratio=low_util_effective_ratio,
        low_util_effective_fixed=low_util_effective_fixed,
        gap_to_lb=gap_to_lb,
        total_waste=ubc * bin_volume - total_volume,
        tail_waste=bin_volume - _used_volume(tail_bin),
        at_ms=at_ms,
        p50_ms=p50,
        p95_ms=p95,
        p99_ms=p99,
        mt_ms=mt_ms,
        ems_count_mean=float(np.mean(ems_counts)) if ems_counts else 0.0,
        candidate_count_mean=(
            float(np.mean(candidate_counts)) if candidate_counts else 0.0
        ),
        bins_scanned_mean=(
            float(np.mean(bins_scanned)) if bins_scanned else 0.0
        ),
        ems_scanned_mean=(
            float(np.mean(ems_scanned)) if ems_scanned else 0.0
        ),
        positions_scanned_mean=(
            float(np.mean(positions_scanned)) if positions_scanned else 0.0
        ),
        feasible_scanned_mean=(
            float(np.mean(feasible_scanned)) if feasible_scanned else 0.0
        ),
        stable_scanned_mean=(
            float(np.mean(stable_scanned)) if stable_scanned else 0.0
        ),
        feasible_selected_mean=(
            float(np.mean(feasible_selected)) if feasible_selected else 0.0
        ),
        stable_selected_mean=(
            float(np.mean(stable_selected)) if stable_selected else 0.0
        ),
        single_candidate_ratio=single_candidate_ratio,
        tail_bin_id=tail_bin.id,
        mean_support_ratio=(
            float(np.mean(support_ratios)) if support_ratios else 0.0
        ),
        min_support_ratio=(
            float(np.min(support_ratios)) if support_ratios else 0.0
        ),
        low_support_fraction=(
            sum(1 for value in support_ratios if value < 0.5)
            / len(support_ratios)
            if support_ratios
            else 0.0
        ),
        mean_distance=(
            float(np.mean(distances)) if distances else 0.0
        ),
        max_distance=(
            float(np.max(distances)) if distances else 0.0
        ),
    )