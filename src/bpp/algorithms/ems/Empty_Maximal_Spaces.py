import random
import time

from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import AdaptiveWeightController, Bin
from src.bpp.core.Feasibility import can_place_item
from src.bpp.core.Stability_Estimation import stability_estimation
from src.bpp.algorithms.ems.Select_Best_Placement import select_best_placement
from src.bpp.algorithms.ems.Update_EMSL import Update_EMSL

"""EMS 主算法实现。

The default configuration reproduces the archived behaviour.  All
experimental factors (active bins, AWC, pruning bounds, close rule,
EMS containment) are passed through ``EMSConfig``.
"""


def _make_controller(config):
    """Build an AWC matching the configuration."""
    return AdaptiveWeightController(
        a0=config.awc_init[0],
        b0=config.awc_init[1],
        c0=config.awc_init[2],
        lr=config.awc_lr,
        memory_len=config.awc_window,
        enabled=config.use_awc,
        warmup=config.awc_enabled_warmup,
        eps=config.awc_eps,
        w_min=config.awc_w_min,
        w_max=config.awc_w_max,
        momentum=config.awc_momentum,
        blend=config.awc_blend,
        anchor=config.awc_anchor,
    )


def _new_bin(bin_size, config, shared_ctrl=None):
    """Create a bin with a controller matching the configuration."""
    bin_ = Bin(*bin_size)
    bin_.weight_ctrl = (
        shared_ctrl if shared_ctrl is not None else _make_controller(config)
    )
    return bin_


def _select_bin_to_close(active_bins, config, rng):
    """Select the active bin to retire when the set is full."""
    if not config.use_abs:
        return active_bins[0]  # FIFO fallback without the ABS rule
    rule = config.close_rule
    if rule == "highest_util":
        return max(active_bins, key=lambda bin_: bin_.get_utilization())
    if rule == "lowest_util":
        return min(active_bins, key=lambda bin_: bin_.get_utilization())
    if rule == "fifo":
        return active_bins[0]
    if rule == "lifo":
        return active_bins[-1]
    if rule == "most_fragmented":
        return max(active_bins, key=lambda bin_: len(bin_.EMSL))
    if rule == "random":
        return rng.choice(active_bins)
    raise ValueError(f"unknown close_rule: {rule}")


def _fits_inside_ems(ems, orientation):
    """Whether the oriented item lies completely inside the EMS."""
    dl, dw, dh = orientation
    return dl <= ems.l and dw <= ems.w and dh <= ems.h


def empty_maximal_spaces(bin_size, items, config=None):
    """使用 EMS 候选空间逐个放置物品。"""
    if config is None:
        config = EMSConfig()
    config.validate()

    bins = []
    shared_ctrl = (
        _make_controller(config)
        if config.use_awc and config.awc_scope == "global"
        else None
    )
    active_bins = [_new_bin(bin_size, config, shared_ctrl)]
    rng = random.Random(config.random_seed)

    for item in items:
        placed = False
        attempts = 0
        item.n_bins_scanned = 0
        item.n_ems_scanned = 0
        item.n_positions_scanned = 0
        item.n_feasible_scanned = 0
        item.n_stable_scanned = 0
        item.n_feasible_selected = 0
        item.n_stable_selected = 0
        start_time = time.perf_counter()
        while not placed:
            attempts += 1
            if attempts > 10000:
                raise RuntimeError(
                    f"item {item.id} cannot be placed after {attempts} attempts"
                )
            for current_bin in active_bins:
                candidate_placements = []
                orientations = item.orientations
                bin_feasible_count = 0
                item.n_bins_scanned += 1
                item.n_ems_scanned += len(current_bin.EMSL)
                for ems in current_bin.EMSL:
                    for orientation in orientations:
                        item.n_positions_scanned += 1
                        if config.enforce_ems_containment and not _fits_inside_ems(
                            ems, orientation
                        ):
                            continue
                        if can_place_item(current_bin, ems, orientation):
                            item.n_feasible_scanned += 1
                            bin_feasible_count += 1
                            candidate_placement = (ems, orientation)
                            stable, stability_score = stability_estimation(
                                candidate_placement, current_bin
                            )
                            if stable:
                                item.n_stable_scanned += 1
                                candidate_placements.append(
                                    (*candidate_placement, stability_score)
                                )

                if candidate_placements:
                    item.n_candidates = len(candidate_placements)
                    item.n_ems = len(current_bin.EMSL)
                    item.n_feasible_selected = bin_feasible_count
                    item.n_stable_selected = len(candidate_placements)
                    # 获取动态权重
                    a, b, c = current_bin.weight_ctrl.get_weights()

                    # === 选出最优放置 ===
                    best_placement, best_norms = select_best_placement(
                        candidate_placements,
                        a,
                        b,
                        c,
                        awc_normalization=(
                            "rank" if config.awc_rank_normalization else "minmax"
                        ),
                    )
                    item.set_placement(best_placement)

                    placed = True

                    # === 更新容器状态 ===
                    current_bin.EMSL = Update_EMSL(
                        current_bin.EMSL,
                        item,
                        min_item_volume=config.ems_min_volume,
                        min_item_dimension=config.ems_min_dim,
                    )
                    current_bin.placed_items.append(item)
                    current_bin.weight_ctrl.update(best_norms)

                    if not current_bin.EMSL:
                        current_bin.close_reason = "ems_exhausted"
                        bins.append(current_bin)
                        active_bins.remove(current_bin)
                        active_bins.append(_new_bin(bin_size, config, shared_ctrl))

                    end_time = time.perf_counter()
                    item.set_place_time((end_time - start_time) * 1000)
                    break

            if not placed:
                if len(active_bins) < config.max_active_bins:
                    active_bins.append(_new_bin(bin_size, config, shared_ctrl))
                    continue
                remove_bin = _select_bin_to_close(active_bins, config, rng)
                remove_bin.close_reason = "rule2"
                bins.append(remove_bin)
                active_bins.remove(remove_bin)
                active_bins.append(_new_bin(bin_size, config, shared_ctrl))
                continue

    # 空箱不应计入 UBC：只有实际装入过物品的活跃箱才是结果箱。
    for bin_ in active_bins:
        if bin_.placed_items:
            bins.append(bin_)
    return bins