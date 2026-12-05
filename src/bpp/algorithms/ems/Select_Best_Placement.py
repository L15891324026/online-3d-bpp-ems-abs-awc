"""EMS 候选位置评分与选择。

The comprehensive score always uses within-step min-max normalization,
so the decision rule is unchanged.  ``awc_normalization="rank"`` only
changes the signal returned to the AWC: a percentile rank in [0, 1]
(0 = best) that is comparable across decision steps.
"""


def _percentile_ranks(values):
    """Return 0-based percentile ranks with average ties, 0 = smallest."""
    count = len(values)
    if count <= 1:
        return [0.5] * count
    order = sorted(range(count), key=lambda index: values[index])
    ranks = [0.0] * count
    position = 0
    while position < count:
        end = position
        while end + 1 < count and values[order[end + 1]] == values[order[position]]:
            end += 1
        average_rank = (position + end) / 2.0
        for cursor in range(position, end + 1):
            ranks[order[cursor]] = average_rank / (count - 1)
        position = end + 1
    return ranks


def select_best_placement(candidate_placements, a, b, c, awc_normalization="minmax"):
    """按归一化多目标评分选出最优放置。

    Args:
        candidate_placements: list of (ems, orientation, stability_score).
        a, b, c: current AWC weights.
        awc_normalization: "minmax" (legacy signal) or "rank" (v2 signal).
    """
    best_score = float('inf')
    best_placement = None
    best_index = None

    all_u = []
    all_s = []
    all_d = []

    for candidate_placement in candidate_placements:
        f_u, f_s, f_d = evaluate_placement(candidate_placement)
        all_u.append(f_u)
        all_s.append(f_s)
        all_d.append(f_d)

    min_u, max_u = min(all_u), max(all_u)
    min_s, max_s = min(all_s), max(all_s)
    min_d, max_d = min(all_d), max(all_d)

    norm_u = [
        (value - min_u) / (max_u - min_u) if max_u != min_u else 0.5
        for value in all_u
    ]
    norm_s = [
        (value - min_s) / (max_s - min_s) if max_s != min_s else 0.5
        for value in all_s
    ]
    norm_d = [
        (value - min_d) / (max_d - min_d) if max_d != min_d else 0.5
        for value in all_d
    ]

    for index in range(len(candidate_placements)):
        score = a * norm_u[index] + b * norm_s[index] + c * norm_d[index]
        if score < best_score:
            best_score = score
            best_placement = candidate_placements[index]
            best_index = index

    if awc_normalization == "rank":
        rank_u = _percentile_ranks(all_u)
        rank_s = _percentile_ranks(all_s)
        rank_d = _percentile_ranks(all_d)
        best_norms = (rank_u[best_index], rank_s[best_index], rank_d[best_index])
    else:
        best_norms = (
            norm_u[best_index],
            norm_s[best_index],
            norm_d[best_index],
        )

    return best_placement, best_norms


def evaluate_placement(candidate_placement):
    """计算单个候选的三个原始目标值。"""
    position = candidate_placement[0]
    orientation = candidate_placement[1]
    x, y, z = position.x, position.y, position.z
    dl, dw, dh = orientation

    f_u = (position.l - dl)/position.l + (position.w - dw)/position.w + (position.h - dh)/position.h
    f_s = candidate_placement[2]
    f_d = x + y + z

    return f_u, f_s, f_d