import random
import time

import numpy as np

from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import Bin, HM
from src.bpp.core.Feasibility import can_place_item
from src.bpp.core.Stability_Estimation import stability_estimation
from src.bpp.algorithms.hm.Select_Best_Placement import select_best_placement
from src.bpp.algorithms.hm.Update_Hc import Update_Hc

"""HM 主算法实现（高度图最小化）。

The default configuration keeps a single active bin, reproducing the
original baseline.  The multi-bin wrapper exists for completeness; HM is
reported only as a quality reference because of its runtime.
"""


def _new_state(bin_size):
    bin_ = Bin(*bin_size)
    return {
        "bin": bin_,
        "Hc": np.zeros((bin_.L, bin_.W), dtype=int),
    }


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
        return max(active, key=lambda state: int(np.count_nonzero(state["Hc"])))
    if rule == "random":
        return rng.choice(active)
    raise ValueError(f"unknown close_rule: {rule}")


def heightmap_minimization(bin_size, items, config=None):
    """通过遍历高度图窗口生成候选位置并择优放置。"""
    if config is None:
        config = EMSConfig(max_active_bins=1)
    config.validate()

    bins = []
    active = [_new_state(bin_size)]
    rng = random.Random(config.random_seed)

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
                Hc = state["Hc"]
                candidate_placements = []
                orientations = [(item.l, item.w, item.h), (item.w, item.l, item.h)]

                for orientation in orientations:
                    dl, dw, dh = orientation
                    output_h = Hc.shape[0] - dl + 1
                    output_w = Hc.shape[1] - dw + 1
                    if output_h <= 0 or output_w <= 0:
                        continue

                    for x in range(output_h):
                        for y in range(output_w):
                            window = Hc[x:x + dl, y:y + dw]
                            z = int(round(np.max(window)))
                            position = HM(x, y, z)

                            if can_place_item(bin_, position, orientation):
                                candidate_placement = (position, orientation)
                                stable, stability_score = stability_estimation(
                                    candidate_placement, bin_
                                )
                                if stable:
                                    Hc_virtual = Update_Hc(
                                        Hc, candidate_placement
                                    )
                                    candidate_placements.append(
                                        (*candidate_placement, stability_score,
                                         Hc_virtual)
                                    )

                if candidate_placements:
                    item.n_candidates = len(candidate_placements)
                    item.n_ems = None
                    best_placement = select_best_placement(candidate_placements)
                    item.set_placement(best_placement)

                    placed = True
                    end_time = time.perf_counter()
                    item.set_place_time((end_time - start_time) * 1000)

                    state["Hc"] = best_placement[3]
                    bin_.placed_items.append(item)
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