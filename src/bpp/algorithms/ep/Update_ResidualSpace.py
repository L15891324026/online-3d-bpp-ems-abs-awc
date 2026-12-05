"""更新 EP 剩余空间（Residual Space）的辅助模块。"""

def Update_ResidualSpace(item, EPL, bin):
    """新物品放置后，收紧受影响 EP 的 RS_x/RS_y/RS_z。"""
    for ep in EPL:
        if ep.RS_x is None or ep.RS_y is None or ep.RS_z is None:
            ep.initialize_RS(bin)  # 确保所有EP对象在使用之前已初始化剩余空间

        if item.z <= ep.z < item.z_max:
            if ep.x <= item.x and is_on_side(item, ep, 'Y'):
                ep.set_RS(RS_x = min(ep.RS_x, item.x - ep.x))

            if ep.y <= item.y and is_on_side(item, ep, 'X'):
                ep.set_RS(RS_y = min(ep.RS_y, item.y - ep.y))

        if ep.z <= item.z and is_on_side(item, ep, 'XY'):
            ep.set_RS(RS_z = min(ep.RS_z, item.z - ep.z))

        ep.set_RS_volume_min_dimension()

def is_on_side(item, ep, plane):
    """判断 EP 是否位于物品在指定投影平面的影响区域。"""
    if plane == 'X':
        return item.x <= ep.x < item.x_max
    elif plane == 'Y':
        return item.y <= ep.y < item.y_max
    elif plane == 'XY':
        return (item.x <= ep.x < item.x_max) and (item.y < ep.y < item.y_max)
    return False