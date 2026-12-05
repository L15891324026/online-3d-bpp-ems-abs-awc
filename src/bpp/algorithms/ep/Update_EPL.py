from src.bpp.core.Class_3D_BPP import EP

"""EP 列表更新逻辑。"""

def Update_EPL(bin, EPL, k):
    """
    新物品防止后更新EP列表
    :param bin: current_bin
    :param EPL: current_bin_EPL
    :param k: new_item
    :return: 更新后的EPL
    """

    # 删除被新物品占据的极端点
    EPL = [ep for ep in EPL if not is_ep_used(ep, k)]

    x_min_k, y_min_k, z_min_k = k.get_lrb_coord()
    x_max_k, y_max_k, z_max_k = k.get_rft_coord()

    new_eps = [EP(x_max_k, y_min_k, z_min_k),EP(x_max_k, y_min_k, z_min_k),
               EP(x_min_k, y_max_k, z_min_k),EP(x_min_k, y_max_k, z_min_k),
               EP(x_min_k, y_min_k, z_max_k),EP(x_min_k, y_min_k, z_max_k)]

    max_bound = [-1, -1, -1, -1, -1, -1]

    for i in bin.placed_items:
        x_max_i, y_max_i, z_max_i = i.get_rft_coord()

        if can_take_projection(k, i, "Xy") and (y_max_i > max_bound[0]):
            new_eps[0] = EP(x_max_k, y_max_i, z_min_k)
            max_bound[0] = y_max_i

        if can_take_projection(k, i, "Xz") and (z_max_i > max_bound[1]):
            new_eps[1] = EP(x_max_k, y_min_k, z_max_i)
            max_bound[1] = z_max_i

        if can_take_projection(k, i, "Yx") and (x_max_i > max_bound[2]):
            new_eps[2] = EP(x_max_i, y_max_k, z_min_k)
            max_bound[2] = x_max_i

        if can_take_projection(k, i, "Yz") and (z_max_i > max_bound[3]):
            new_eps[3] = EP(x_min_k, y_max_k, z_max_i)
            max_bound[3] = z_max_i

        if can_take_projection(k, i, "Zx") and (x_max_i > max_bound[4]):
            new_eps[4] = EP(x_max_i, y_min_k, z_max_k)
            max_bound[4] = x_max_i

        if can_take_projection(k, i, "Zy") and (y_max_i > max_bound[5]):
            new_eps[5] = EP(x_min_k, y_max_i, z_max_k)
            max_bound[5] = y_max_i

    for ep in new_eps:
        ep.initialize_RS(bin)

    EPL.extend(new_eps)

    # 删除剩余空间无效的极端点
    EPL = [ep for ep in EPL if is_ep_valid(ep)]

    # 按照 (z, y, x) 进行排序，并去重
    def custom_key(ep):
        return ep.z, ep.y, ep.x

    unique_eps = []
    seen = set()
    for ep in sorted(EPL, key=custom_key):
        key = (ep.x, ep.y, ep.z)
        if key not in seen:
            unique_eps.append(ep)
            seen.add(key)
    EPL = unique_eps

    return EPL

def can_take_projection(k, i, direction):
    """
    新物品k是否能在已放置物体i的某个方向投影
    :param k: new_item
    :param i: placed_item
    :param direction: Yx Yz Xy Xz Zx Zy
    :return:
    """
    x_min_k, y_min_k, z_min_k = k.get_lrb_coord()
    x_max_k, y_max_k, z_max_k = i.get_rft_coord()

    x_min_i, y_min_i, z_min_i = i.get_lrb_coord()
    x_max_i, y_max_i, z_max_i = i.get_rft_coord()

    if direction == "Xy":
        return x_min_i <= x_min_k < x_max_i and z_min_i <= z_min_k < z_max_i

    elif direction == "Xz":
        return x_min_i <= x_min_k < x_max_i and y_min_i <= y_min_k < y_max_i

    elif direction == "Yx":
        return y_min_i <= y_min_k < y_max_i and z_min_i <= z_min_k < z_max_i

    elif direction == "Yz":
        return y_min_i <= y_min_k < y_max_i and x_min_i <= x_min_k < x_max_i

    elif direction == "Zx":
        return z_min_i <= z_min_k < z_max_i and y_min_i <= y_min_k < y_max_i

    elif direction == "Zy":
        return z_min_i <= z_max_k < z_max_i and x_min_i <= x_min_k < x_max_i

    return False

def is_ep_used(ep, item):
    """
    检查极端点是否被新物品使用
    :param ep: 极端点
    :param item: 新放置的物品
    :return: 如果被使用，返回True，否则返回False
    """
    x, y, z = ep.x, ep.y, ep.z
    x_min, y_min, z_min = item.get_lrb_coord()
    x_max, y_max, z_max = item.get_rft_coord()

    return (x_min <= x < x_max) and (y_min <= y < y_max) and (z_min <= z < z_max)

def is_ep_valid(ep):
    """
    检查 EP 的剩余空间是否有效: 如果该EP不能放置最小的item，则无效
    :param ep: EP 对象
    :return: 如果剩余空间有效返回 True，否则返回 False
    """
    # 设定固定的最小物品体积阈值
    min_item_volume = 1000
    # 设定固定的最小物品边长阈值
    min_item_dimension = 10

    return ep.RS_volume >= min_item_volume and ep.RS_min_dimension >= min_item_dimension