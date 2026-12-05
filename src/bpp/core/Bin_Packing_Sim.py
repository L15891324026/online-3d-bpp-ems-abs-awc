from coppeliasim_zmqremoteapi_client import RemoteAPIClient
import time
import random
from src.bpp.core.Class_3D_BPP import Bin, Item

"""把装箱结果送入 CoppeliaSim 进行物理仿真验证。

``bin_packing_sim`` keeps the original boolean interface.
``bin_packing_sim_detailed`` returns per-item sink/slide measurements and
the first failing item, which is what the revision needs to compare AWC
and fixed weights.

Physics protocol: items are created in packing order; after a short
settling window the item is checked for vertical sink and horizontal
slide.  A settled item is made static before the next one is created,
so the test measures whether each item is supported by the current
configuration, not whether the whole stack survives a dynamic
disturbance.  This limitation is stated in the paper.
"""

DEFAULT_STEPS = 100
DEFAULT_THRESHOLD = 0.01  # metres


def _cm(value):
    return value / 100


def _cm_vec(vec):
    return [_cm(value) for value in vec]


def _clear_scene(sim):
    """Remove residual shapes so repeated runs start from a clean scene."""
    try:
        handles = sim.getObjectsInTree(
            sim.handle_scene, sim.object_shape_type, 0
        )
    except Exception:
        return
    for handle in handles:
        try:
            sim.removeObject(handle)
        except Exception:
            pass


def _create_scene(sim):
    ground = sim.createPrimitiveShape(sim.primitiveshape_cuboid, [30, 30, 0.1], 1)
    sim.setObjectPosition(ground, -1, [0, 0, -0.05])
    sim.setShapeColor(ground, None, 0, [0.7, 0.7, 0.7, 0])
    sim.setObjectInt32Param(ground, sim.shapeintparam_respondable, 1)
    return ground


def _place_pallet(sim, bin_, bin_index, base_height):
    length, width, _ = _cm_vec(bin_.get_size())
    pallet_x = 0.3
    pallet_y = (bin_index - 1) * 1.5
    pallet = sim.createPrimitiveShape(
        sim.primitiveshape_cuboid, [length, width, base_height], 1
    )
    mass = length * width * base_height * 1000
    sim.setShapeMass(pallet, mass)
    sim.setObjectSpecialProperty(pallet, sim.objectspecialproperty_collidable)
    sim.setObjectInt32Param(pallet, sim.shapeintparam_respondable, 1)
    sim.setObjectInt32Param(pallet, sim.shapeintparam_static, 1)
    sim.setObjectPosition(
        pallet, -1, [pallet_x, pallet_y, base_height / 2]
    )
    sim.setObjectAlias(pallet, f"bin_{bin_.id}")

    # Transparent walls: the algorithm only guarantees vertical support,
    # so horizontal motion must not be interpreted as instability.
    thickness = 0.02
    wall_height = 1.0
    wall_z = base_height + wall_height / 2
    walls = []
    wall_specs = [
        (
            [thickness, width + 2 * thickness, wall_height],
            [pallet_x - length / 2 - thickness / 2, pallet_y, wall_z],
        ),
        (
            [thickness, width + 2 * thickness, wall_height],
            [pallet_x + length / 2 + thickness / 2, pallet_y, wall_z],
        ),
        (
            [length + 2 * thickness, thickness, wall_height],
            [pallet_x, pallet_y - width / 2 - thickness / 2, wall_z],
        ),
        (
            [length + 2 * thickness, thickness, wall_height],
            [pallet_x, pallet_y + width / 2 + thickness / 2, wall_z],
        ),
    ]
    for size, position in wall_specs:
        wall = sim.createPrimitiveShape(sim.primitiveshape_cuboid, size, 1)
        sim.setObjectPosition(wall, -1, position)
        sim.setShapeColor(wall, None, 0, [0.4, 0.6, 1.0, 0.12])
        sim.setObjectInt32Param(wall, sim.shapeintparam_respondable, 1)
        sim.setObjectInt32Param(wall, sim.shapeintparam_static, 1)
        sim.setObjectParent(wall, pallet, True)
        walls.append(wall)

    return pallet, length, width, walls


def _create_item(sim, pallet, item, length, width, base_height):
    position = _cm_vec(item.get_position())
    orientation = _cm_vec(item.get_orientation())
    # position is the left-rear-bottom corner in the bin frame.  The
    # pallet centre is the reference; subtract the pallet half-size and
    # add the item half-size.  The pallet centre is at base_height/2,
    # so the relative z is position_z + h/2 + base_height/2.
    relative = [
        position[0] - length / 2 + orientation[0] / 2,
        position[1] - width / 2 + orientation[1] / 2,
        # +1 mm avoids an initial penetration with the pallet top.
        position[2] + orientation[2] / 2 + base_height / 2 + 0.001,
    ]
    cube = sim.createPrimitiveShape(sim.primitiveshape_cuboid, orientation, 0)
    sim.setObjectPosition(cube, pallet, relative)
    sim.resetDynamicObject(cube)
    sim.setObjectParent(cube, pallet, True)
    mass = orientation[0] * orientation[1] * orientation[2] * 1000
    sim.setShapeMass(cube, mass)
    sim.setObjectSpecialProperty(cube, sim.objectspecialproperty_collidable)
    sim.setObjectInt32Param(cube, sim.shapeintparam_respondable, 1)
    sim.setObjectInt32Param(cube, sim.shapeintparam_static, 0)
    color = [random.uniform(0.3, 1.0) for _ in range(3)] + [1.0]
    sim.setShapeColor(cube, None, 0, color)
    sim.setObjectAlias(cube, f"item_{item.id}")
    return cube


def bin_packing_sim_detailed(bins, steps_per_item=DEFAULT_STEPS,
                             threshold=DEFAULT_THRESHOLD):
    """Run the physics check and return structured measurements."""
    client = RemoteAPIClient()
    sim = client.getObject("sim")
    sim.setInt32Param(sim.intparam_dynamic_engine, 0)
    sim.setArrayParam(sim.arrayparam_gravity, [0, 0, -9.81])
    time.sleep(0.2)
    _clear_scene(sim)

    result = {
        "passed": True,
        "failed_bin_id": None,
        "failed_item_id": None,
        "max_sink": 0.0,
        "max_slide": 0.0,
        "items_checked": 0,
        "items": [],
    }
    base_height = 0.12
    created = []

    try:
        created.append(_create_scene(sim))
        sim.startSimulation()

        for bin_index, bin_ in enumerate(bins):
            pallet, length, width, walls = _place_pallet(
                sim, bin_, bin_index, base_height
            )
            created.append(pallet)
            created.extend(walls)
            sim.step()

            for item in bin_.placed_items:
                cube = _create_item(
                    sim, pallet, item, length, width, base_height
                )
                created.append(cube)
                sim.step()

                initial = sim.getObjectPosition(cube, -1)
                for _ in range(steps_per_item):
                    client.step()
                final = sim.getObjectPosition(cube, -1)

                sink = max(0.0, initial[2] - final[2])
                slide = (
                    (initial[0] - final[0]) ** 2
                    + (initial[1] - final[1]) ** 2
                ) ** 0.5
                # Vertical stability is the algorithmic criterion; the
                # transparent walls constrain horizontal motion.  Slide
                # is recorded for diagnostics only.
                passed = sink <= threshold

                result["items_checked"] += 1
                result["max_sink"] = max(result["max_sink"], sink)
                result["max_slide"] = max(result["max_slide"], slide)
                result["items"].append(
                    {
                        "bin_id": bin_.id,
                        "item_id": item.id,
                        "sink": sink,
                        "slide": slide,
                        "passed": passed,
                    }
                )

                if not passed:
                    result["passed"] = False
                    result["failed_bin_id"] = bin_.id
                    result["failed_item_id"] = item.id
                    return result

                sim.setObjectInt32Param(
                    cube, sim.shapeintparam_static, 1
                )
    finally:
        try:
            sim.stopSimulation()
        except Exception:
            pass
        for handle in reversed(created):
            try:
                sim.removeObject(handle)
            except Exception:
                pass

    return result


def bin_packing_sim(bins):
    """Backward-compatible boolean wrapper."""
    result = bin_packing_sim_detailed(bins)
    if not result["passed"]:
        print(
            f"装箱失败：物品 {result['failed_item_id']} 不稳定"
            f"（下沉 {result['max_sink']:.2f} m）"
        )
    else:
        print("装箱成功")
    return result["passed"]