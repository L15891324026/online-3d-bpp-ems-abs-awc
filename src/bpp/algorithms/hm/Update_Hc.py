import numpy as np

"""高度图更新工具。"""

def Update_Hc(Hc, candidate_placement):
    """把候选物品覆盖区域写回虚拟高度图。"""
    ems, orientation = candidate_placement
    x, y, z = ems.x, ems.y, ems.z
    dl, dw, dh = orientation

    Hc_virtual = Hc.copy()
    Ht = np.full((dl, dw), dh)

    Hc_virtual[x:x + dl, y:y + dw] = np.maximum(Ht + z, Hc_virtual[x:x + dl, y:y + dw])
    return Hc_virtual