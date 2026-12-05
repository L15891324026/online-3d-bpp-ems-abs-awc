from src.bpp.core.Class_3D_BPP import EMS

"""EMS 列表更新逻辑。"""

def Update_EMSL(EMSL, item, min_item_volume=1000, min_item_dimension=10):
    """
    与item不相交的ems直接加入到更新的EMSL中
    若相交，根据相交情况生成新的ems
    检查新的ems，删除无效ems，其余的加入到更新的EMSL中
    """
    new_EMSs = []
    updated_EMSL = []
    for ems in EMSL:
        if is_intersect(ems, item):
            new_EMSs.extend(generate_ems(ems, item))
        else:
            updated_EMSL.append(ems)

    # 先按几何键去重：``ems != other`` 是对象身份比较，两个几何完全
    # 相同的新 EMS 会互相包含、同时被删除，从而丢失合法空间。
    filtered_EMSs = []
    seen = set()
    for ems in new_EMSs:
        if ems.volume < min_item_volume or ems.min_dimension < min_item_dimension:
            continue
        key = _ems_key(ems)
        if key in seen:
            continue
        seen.add(key)
        filtered_EMSs.append(ems)

    # 若新 EMS 包含旧 EMS，旧 EMS 不再是极大空间，删除旧 EMS。
    final_old = []
    for old in updated_EMSL:
        old_key = _ems_key(old)
        if any(
            _ems_key(new) != old_key and is_contained(old, new)
            for new in filtered_EMSs
        ):
            continue
        final_old.append(old)

    # 新 EMS 若被已保留的 EMS 包含，则丢弃；只与已保留项比较，
    # 避免被已丢弃的 EMS 误伤。
    result = list(final_old)
    for ems in filtered_EMSs:
        ems_key = _ems_key(ems)
        if any(
            _ems_key(other) != ems_key and is_contained(ems, other)
            for other in result
        ):
            continue
        result.append(ems)

    return result


def _ems_key(ems):
    """几何键，用于去重两个坐标完全相同的 EMS。"""
    return (ems.x, ems.y, ems.z, ems.x_max, ems.y_max, ems.z_max)

def is_intersect(ems, item):
    """物品是否与ems相交"""
    return not (ems.x_max <= item.x_min or ems.x >= item.x_max or
                ems.y_max <= item.y_min or ems.y >= item.y_max or
                ems.z_max <= item.z_min or ems.z >= item.z_max)

def generate_ems(ems, item):
    """生成新的ems"""
    new_EMSs = []

    # 左侧空间
    if item.x_min > ems.x:
        new_EMSs.append(EMS(ems.x, ems.y, ems.z, item.x_min, ems.y_max, ems.z_max))

    # 右侧空间
    if item.x_max < ems.x_max:
        new_EMSs.append(EMS(item.x_max, ems.y, ems.z, ems.x_max, ems.y_max, ems.z_max))

    # 前方空间
    if item.y_min > ems.y:
        new_EMSs.append(EMS(ems.x, ems.y, ems.z, ems.x_max, item.y_min, ems.z_max))

    # 后方空间
    if item.y_max < ems.y_max:
        new_EMSs.append(EMS(ems.x, item.y_max, ems.z, ems.x_max, ems.y_max, ems.z_max))

    # 下方空间
    if item.z_min > ems.z:
        new_EMSs.append(EMS(ems.x, ems.y, ems.z, ems.x_max, ems.y_max, item.z_min))

    # 上方空间
    if item.z_max < ems.z_max:
        new_EMSs.append(EMS(ems.x, ems.y, item.z_max, ems.x_max, ems.y_max, ems.z_max))

    return new_EMSs

def is_contained(ems1, ems2):
    """ems是否被其他ems完全包含"""
    return (ems1.x >= ems2.x and ems1.x_max <= ems2.x_max and
            ems1.y >= ems2.y and ems1.y_max <= ems2.y_max and
            ems1.z >= ems2.z and ems1.z_max <= ems2.z_max)