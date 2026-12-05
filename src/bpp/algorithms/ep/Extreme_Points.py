import random
import time

from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import Bin, EP
from src.bpp.core.Feasibility import can_place_item
from src.bpp.core.Stability_Estimation import stability_estimation
from src.bpp.algorithms.ep.Select_Best_Placement import select_best_placement
from src.bpp.algorithms.ep.Update_EPL import Update_EPL
from src.bpp.algorithms.ep.Update_ResidualSpace import Update_ResidualSpace

"""EP 主算法实现。

The default configuration keeps a single active bin, reproducing the
original baseline.  Setting ``max_active_bins`` > 1 gives the
``EP + bin-management wrapper`` used in the fair-comparison experiments.
"""


def _new_state(bin_size):
    """Create a bin together with its own extreme-point list."""
    bin_ = Bin(*bin_size)
    epl = []
    ep = EP(0, 0, 0)
    ep.initialize_RS(bin_)
    epl.append(ep)
    return {"bin": bin_, "epl": epl}


def _select_state_to_close(active, config, rng):
    if not config.use_abs:
        return active[0]
    rule = config.close_rule
    if rule == "highest_util":
        return max(active, key=lambda state: state["bin"].get_utilization())
    if rule == "lowest_util":
        return min(active, key=lambda state: state["bin"].get_utilization())
    if rule == "fifo":
        return active[0]
    if rule == "lifo":
        return active[-1]
    if rule == "most_fragmented":
        return max(active, key=lambda state: len(state["epl"]))
    if rule == "random":
        return rng.choice(active)
    raise ValueError(f"unknown close_rule: {rule}")


def extreme_points(bin_size, items, config=None):
    """使用极端点列表为每个物品寻找可行且稳定的位置。"""
    if config is None:
        config = EMSConfig(max_active_bins=1)
    config.validate()

    bins = []
    active = [_new_state(bin_size)]
    rng = random.Random(config.random_seed)
    orientations_for_item = lambda item: [
        (item.l, item.w, item.h),
        (item.w, item.l, item.h),
    ]

    for item in items:
        placed = False
        attempts = 0
        start_time = time.perf_counter()

        while not placed:
            attempts += 1
            if attempts > 10000:
                raise RuntimeError(
                    f"item {item.id} cannot be placed after {attempts} attempts"
                )

            for state in list(active):
                bin_ = state["bin"]
                epl = state["epl"]
                candidate_placements = []

                for ep in epl:
                    for orientation in orientations_for_item(item):
                        if can_place_item(bin_, ep, orientation):
                            candidate_placement = (ep, orientation)
                            stable, stability_score = stability_estimation(
                                candidate_placement, bin_
                            )
                            if stable:
                                candidate_placements.append(
                                    (*candidate_placement, stability_score)
                                )

                if candidate_placements:
                    item.n_candidates = len(candidate_placements)
                    item.n_ems = len(epl)
                    best_placement = select_best_placement(candidate_placements)
                    item.set_placement(best_placement)

                    placed = True
                    end_time = time.perf_counter()
                    item.set_place_time((end_time - start_time) * 1000)

                    state["epl"] = Update_EPL(bin_, epl, item)
                    Update_ResidualSpace(item, state["epl"], bin_)
                    bin_.placed_items.append(item)

                    if not state["epl"]:
                        bin_.close_reason = "ems_exhausted"
                        bins.append(bin_)
                        active.remove(state)
                        active.append(_new_state(bin_size))
                    break

            if not placed:
                if len(active) < config.max_active_bins:
                    active.append(_new_state(bin_size))
                    continue
                state = _select_state_to_close(active, config, rng)
                state["bin"].close_reason = "rule2"
                bins.append(state["bin"])
                active.remove(state)
                active.append(_new_state(bin_size))
                continue

    for state in active:
        if state["bin"].placed_items:
            bins.append(state["bin"])
    return bins