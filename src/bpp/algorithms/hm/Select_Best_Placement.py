import numpy as np

"""HM 候选位置评分与选择。"""

def select_best_placement(candidate_placements):
    """按高度图代价、稳定性、距离综合评分。"""
    best_placement = None
    best_score = float('inf')

    all_h = []
    all_s = []
    all_d = []

    for candidate_placement in candidate_placements:
        f_u,f_s,f_d = evaluate_placement(candidate_placement)
        all_h.append(f_u)
        all_s.append(f_s)
        all_d.append(f_d)

    min_h, max_h = min(all_h), max(all_h)
    min_s, max_s = min(all_s), max(all_s)
    min_d, max_d = min(all_d), max(all_d)

    for i, candidate_placement in enumerate(candidate_placements):
        norm_h = (all_h[i] - min_h) / (max_h - min_h) if max_h != min_h else 0.5
        norm_s = (all_s[i] - min_s) / (max_s - min_s) if max_s != min_s else 0.5
        norm_d = (all_d[i] - min_d) / (max_d - min_d) if max_d != min_d else 0.5

        a, b, c = 0.5, 0.25, 0.25
        f_p = a * norm_h + b * norm_s + c * norm_d
        if f_p < best_score:
            best_score = f_p
            best_placement = candidate_placement

    return best_placement

def evaluate_placement(candidate_placement):
    """计算单个候选的三项目标值。"""
    position = candidate_placement[0]
    orientation = candidate_placement[1]
    Hc_virtual = candidate_placement[3]
    x, y, z = position.x, position.y, position.z
    dl, dw, dh = orientation

    f_h = np.sum(Hc_virtual[x:x+dl, y:y+dw])
    f_s = candidate_placement[2]
    f_d = x + y + z

    return f_h, f_s, f_d