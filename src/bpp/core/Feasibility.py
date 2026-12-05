"""放置可行性检查。

最基础的两步：先查边界，再查与已放置物体是否重叠。
"""

def can_place_item(bin, position, orientation):
    """判断一个候选放置是否可行。"""
    x, y, z = position.x, position.y, position.z
    dl, dw, dh = orientation

    # 1.边界检测
    if x + dl > bin.L or y + dw > bin.W or z + dh > bin.H:
        return False

    # 2.重合检测
    for item in bin.placed_items:
        if not is_non_overlapping(item, x, y, z, dl, dw, dh):
            return False
    return True

def is_non_overlapping(item, x, y, z, dl, dw, dh):
    """AABB 轴对齐包围盒不重叠判定。"""
    return (x >= item.x_max or x + dl <= item.x_min or
            y >= item.y_max or y + dw <= item.y_min or
            z >= item.z_max or z + dh <= item.z_min)