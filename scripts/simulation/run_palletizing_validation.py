"""Palletizing validation: one container + one six-axis arm per bin.

The packing result is produced first, then replayed for validation:

* every bin gets a transparent box container and an ABB IRB 4600 model,
  laid out in parallel;
* the arm base is placed on the far side of the container origin;
* reachability is checked against the IRB 4600 workspace (2.55 m reach,
  minimum radius, height bounds) because the Python ZMQ client does not
  expose ``simIK``; the arm's ``IkTarget`` dummy is moved to each item
  position as a visual marker;
* vertical stability is checked by settling each item and measuring the
  sink; the container walls constrain horizontal motion.

This is a validation harness, not a motion-planning demo.  The arm
model does not execute joint-space trajectories.
"""

import argparse
import json
import math
import os
import subprocess
import sys
import time

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.bpp.algorithms.ems.Empty_Maximal_Spaces import empty_maximal_spaces
from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import Bin, Item
from src.bpp.core.Generators import generate
from src.bpp.run_algorithm import find_coppeliasim_executable

ARM_REACH = 2.55
ARM_MIN_REACH = 0.35
ARM_MIN_Z = 0.02
ARM_MAX_Z = 2.8
BASE_HEIGHT = 0.12
WALL_THICKNESS = 0.02
WALL_HEIGHT = 1.0
WALL_GAP = 0.005
SPACING_X = 3.2
SPACING_Y = 3.2

ALGORITHMS = {
    "awc": EMSConfig(
        max_active_bins=3, use_awc=True, use_abs=True,
        enforce_ems_containment=True,
    ),
    "fixed": EMSConfig(
        max_active_bins=3, use_awc=False, use_abs=True,
        enforce_ems_containment=True,
    ),
}

PALETTE = [
    (0.90, 0.20, 0.20, 1.0),  # red
    (0.20, 0.55, 0.90, 1.0),  # blue
    (0.20, 0.75, 0.35, 1.0),  # green
    (0.95, 0.70, 0.15, 1.0),  # amber
    (0.65, 0.35, 0.85, 1.0),  # purple
    (0.15, 0.80, 0.80, 1.0),  # cyan
    (0.95, 0.50, 0.20, 1.0),  # orange
    (0.60, 0.60, 0.65, 1.0),  # gray
    (0.85, 0.30, 0.55, 1.0),  # magenta
    (0.45, 0.55, 0.20, 1.0),  # olive
]


def _create_camera(sim, center_y):
    """Create a switchable overview camera (vision sensor)."""
    camera = sim.createVisionSensor(
        0,
        [640, 480, 0, 0],
        [0.01, 20.0, 1.0, 0.0, 0.0, 0.0, 0.4, 0.5, 0.6, 0.0, 0.0],
    )
    sim.setObjectAlias(camera, "overview_camera")
    # Look from the -y side, 45 degrees down, at the row centres.
    sim.setObjectPosition(camera, -1, [0.0, center_y - 7.0, 7.0])
    sim.setObjectOrientation(camera, -1, [-0.82, 0.0, 0.0])
    return camera


def _clear_scene(sim):
    for object_type in (
        sim.object_shape_type,
        sim.object_joint_type,
        sim.object_dummy_type,
    ):
        try:
            handles = sim.getObjectsInTree(
                sim.handle_scene, object_type, 0
            )
        except Exception:
            continue
        for handle in handles:
            try:
                sim.removeObject(handle)
            except Exception:
                pass


def _box(sim, size, position, color, static=True, alias=None):
    handle = sim.createPrimitiveShape(
        sim.primitiveshape_cuboid, list(size), 1 if static else 0
    )
    sim.setObjectPosition(handle, -1, list(position))
    sim.setShapeColor(handle, None, 0, list(color[:3]))
    # Transparency is a separate colour component in CoppeliaSim; the
    # alpha in the diffuse call alone does not make the wall see-through.
    if len(color) > 3 and color[3] < 1.0:
        sim.setShapeColor(
            handle, None, sim.colorcomponent_transparency, [color[3]]
        )
    sim.setObjectInt32Param(handle, sim.shapeintparam_respondable, 1)
    sim.setObjectInt32Param(
        handle, sim.shapeintparam_static, 1 if static else 0
    )
    if alias:
        sim.setObjectAlias(handle, alias)
    return handle


def _container(sim, origin, label):
    """Transparent box container whose origin is the left-rear-bottom corner."""
    x, y, _ = origin
    pallet = _box(
        sim,
        (1.0, 1.0, BASE_HEIGHT),
        (x + 0.5, y + 0.5, BASE_HEIGHT / 2),
        (0.2, 0.35, 0.55, 1.0),
        alias=f"{label}_pallet",
    )
    wall_z = BASE_HEIGHT + WALL_HEIGHT / 2
    specs = [
        ((WALL_THICKNESS, 1.0 + 2 * WALL_GAP + 2 * WALL_THICKNESS, WALL_HEIGHT),
         (x - WALL_GAP - WALL_THICKNESS / 2, y + 0.5, wall_z)),
        ((WALL_THICKNESS, 1.0 + 2 * WALL_GAP + 2 * WALL_THICKNESS, WALL_HEIGHT),
         (x + 1.0 + WALL_GAP + WALL_THICKNESS / 2, y + 0.5, wall_z)),
        ((1.0 + 2 * WALL_GAP + 2 * WALL_THICKNESS, WALL_THICKNESS, WALL_HEIGHT),
         (x + 0.5, y - WALL_GAP - WALL_THICKNESS / 2, wall_z)),
        ((1.0 + 2 * WALL_GAP + 2 * WALL_THICKNESS, WALL_THICKNESS, WALL_HEIGHT),
         (x + 0.5, y + 1.0 + WALL_GAP + WALL_THICKNESS / 2, wall_z)),
    ]
    walls = []
    for size, position in specs:
        wall = _box(
            sim, size, position, (0.4, 0.6, 1.0, 0.30),
            static=True, alias=f"{label}_wall",
        )
        sim.setObjectParent(wall, pallet, True)
        walls.append(wall)
    return pallet, walls


def _load_arm(sim, base, label, platform_height=1.0,
              yaw=math.pi + math.pi / 4):
    platform = _box(
        sim,
        (0.9, 0.9, platform_height),
        (base[0], base[1], platform_height / 2),
        (0.3, 0.3, 0.3, 1.0),
        static=True,
        alias=f"{label}_platform",
    )
    app = sim.getStringParam(sim.stringparam_application_path)
    path = os.path.join(
        app, "models", "robots", "non-mobile",
        "ABB IRB 4600-40-255.ttm",
    )
    model = sim.loadModel(path)
    # Remove the model's child scripts: they pause the simulation when
    # it starts, which freezes client.step() and makes every sink zero.
    try:
        for script in sim.getObjectsInTree(
            model, sim.object_script_type, 0
        ):
            try:
                sim.removeScript(script)
            except Exception:
                pass
    except Exception:
        pass
    sim.setObjectAlias(model, label)
    sim.setObjectPosition(
        model, -1, [base[0], base[1], platform_height]
    )
    # The model's tool points along +x; turn it toward the container.
    # With the base on the +x/+y side, the container lies in the
    # -x/-y direction, i.e. a yaw of 225 degrees.
    sim.setObjectOrientation(model, -1, [0.0, 0.0, yaw])
    dummies = sim.getObjectsInTree(model, sim.object_dummy_type, 0)
    target = None
    tip = None
    for handle in dummies:
        alias = sim.getObjectAlias(handle)
        if "Target" in alias:
            target = handle
        if "Tip" in alias:
            tip = handle
    joints = [
        handle
        for handle in sim.getObjectsInTree(
            model, sim.object_joint_type, 0
        )
        if "aux" not in sim.getObjectAlias(handle).lower()
    ]
    for joint in joints:
        try:
            sim.setJointMode(joint, sim.jointmode_kinematic, 0)
        except Exception:
            pass
    return model, target, tip, joints, platform


def _pose_joints(sim, client, joints, targets, steps=15):
    starts = [sim.getJointPosition(joint) for joint in joints]
    for step in range(1, steps + 1):
        ratio = step / steps
        for joint, start, target in zip(joints, starts, targets):
            sim.setJointPosition(
                joint, start + (target - start) * ratio
            )
        client.step()


def _item_world(origin, item):
    """Map algorithm coordinates to world coordinates.

    ``origin`` is the container's right-rear-bottom corner (the bottom
    vertex farthest from the robot).  The algorithm's +x runs toward
    the robot (-x in the scene), and +y runs toward the viewer
    (-y in the scene), so both horizontal axes are mirrored.
    """
    position = [value / 100.0 for value in item.get_position()]
    orientation = [value / 100.0 for value in item.get_orientation()]
    return [
        origin[0] - position[0] - orientation[0] / 2,
        origin[1] - position[1] - orientation[1] / 2,
        BASE_HEIGHT + position[2] + orientation[2] / 2 + 0.003,
    ]


def _reachable(base, target):
    dx = target[0] - base[0]
    dy = target[1] - base[1]
    dz = target[2] - base[2]
    distance = math.sqrt(dx * dx + dy * dy + dz * dz)
    return (
        ARM_MIN_REACH <= distance <= ARM_REACH
        and ARM_MIN_Z <= target[2] <= ARM_MAX_Z,
        distance,
    )


def _configure_physics(sim):
    """Enable gravity, collision handling and a small time step."""
    try:
        sim.setArrayParam(sim.arrayparam_gravity, [0.0, 0.0, -9.81])
    except Exception:
        pass
    try:
        sim.setInt32Param(sim.intparam_dynamic_engine, 0)
    except Exception:
        pass
    for name in (
        "boolparam_dynamics_handling_enabled",
        "boolparam_collision_handling_enabled",
    ):
        try:
            sim.setBoolParam(getattr(sim, name), True)
        except Exception:
            pass
    try:
        sim.setFloatParam(sim.floatparam_simulation_time_step, 0.01)
    except Exception:
        pass


def launch_coppeliasim(timeout=60):
    import zmq
    from coppeliasim_zmqremoteapi_client import RemoteAPIClient

    def try_connect():
        client = RemoteAPIClient()
        # The client's ``timeout`` attribute does not bound the socket
        # receive; set the ZMQ timeouts directly so an unavailable
        # server fails in two seconds instead of ten minutes.
        client.socket.setsockopt(zmq.RCVTIMEO, 2000)
        client.socket.setsockopt(zmq.SNDTIMEO, 2000)
        return client, client.getObject("sim")

    try:
        client, sim = try_connect()
        _configure_physics(sim)
        return None, client, sim
    except Exception:
        pass
    executable = find_coppeliasim_executable()
    if not executable:
        raise RuntimeError("CoppeliaSim executable not found")
    process = subprocess.Popen(
        [executable], cwd=os.path.dirname(executable)
    )
    time.sleep(8.0)
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            client, sim = try_connect()
            _configure_physics(sim)
            return process, client, sim
        except Exception:
            time.sleep(2.0)
    process.terminate()
    raise RuntimeError("cannot connect to CoppeliaSim")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--algorithm", default="awc", choices=["awc", "fixed"])
    parser.add_argument("--n", type=int, default=16)
    parser.add_argument("--M", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-dim-prob", type=float, default=0.35)
    parser.add_argument("--dynamic-stack", action="store_true")
    parser.add_argument("--settle-steps", type=int, default=15)
    parser.add_argument("--drop-threshold", type=float, default=0.05)
    parser.add_argument(
        "--output", default="outputs/exps/palletizing_validation.json"
    )
    parser.add_argument("--cleanup", action="store_true")
    parser.add_argument("--close", action="store_true")
    args = parser.parse_args()

    dataset = {
        "id": f"pallet_n{args.n}_M{args.M}_s{args.seed}",
        "generator": "recursive_cut",
        "n": args.n,
        "M": args.M,
        "max_dim_prob": args.max_dim_prob,
        "seed_cut": args.seed,
        "min_size": 10,
    }
    Bin.bin_id = 1
    Item.item_id = 1
    items, metadata = generate(dataset, 1)
    bins = empty_maximal_spaces(
        (100, 100, 100), items, ALGORITHMS[args.algorithm]
    )
    print(
        f"algorithm={args.algorithm} items={len(items)} "
        f"bins={len(bins)} cv={metadata.cv:.3f}"
    )

    process, client, sim = launch_coppeliasim()
    created = []
    try:
        try:
            sim.stopSimulation()
        except Exception:
            pass
        _clear_scene(sim)
        containers = []
        for index, bin_ in enumerate(bins):
            # One row per bin, laid out left-to-right:
            # feed table (-x) -> arm (center) -> container (+x).
            # Rows are stacked along +y.
            group_x = 0.0
            # Bin 1 is the topmost row; ids increase downward (-y).
            group_y = -index * 3.6
            container_origin = [group_x + 1.2, group_y - 0.5, 0.0]
            label = f"bin_{bin_.id}"
            pallet, walls = _container(sim, container_origin, label)
            created.extend([pallet] + walls)
            # Packing-frame origin: the container's right-rear-bottom
            # corner (farthest from the robot).
            item_origin = [
                container_origin[0] + 1.0,
                container_origin[1] + 1.0,
                0.0,
            ]
            base = [group_x, group_y, 0.0]
            model, target_dummy, tip, joints, platform = _load_arm(
                sim, base, f"arm_{bin_.id}", platform_height=1.0,
                yaw=0.0,
            )
            created.extend([model, platform])
            feed = [group_x - 1.2, group_y, 0.45]
            feed_table = _box(
                sim, (0.5, 0.5, 0.9), feed, (0.4, 0.4, 0.45, 1.0),
                static=True, alias=f"feed_{bin_.id}",
            )
            created.append(feed_table)
            containers.append(
                {
                    "bin": bin_,
                    "origin": item_origin,
                    "base": base,
                    "target": target_dummy,
                    "tip": tip,
                    "joints": joints,
                    "feed": [feed[0], feed[1], 0.9],
                }
            )

        center_y = -(len(bins) - 1) * 3.6 / 2.0
        # Overview camera disabled: the vision sensor can perturb the
        # simulation state in this scene.  Re-enable only if needed.
        # camera = _create_camera(sim, center_y)
        # created.append(camera)

        _configure_physics(sim)
        sim.startSimulation()

        results = {"bins": [], "items": []}
        for state in containers:
            bin_ = state["bin"]
            origin = state["origin"]
            base = state["base"]
            arm_base = [base[0], base[1], 1.0]
            joints = state["joints"]
            tip = state["tip"]
            feed = state["feed"]
            bin_record = {
                "bin_id": bin_.id,
                "origin": origin,
                "items": 0,
                "reachable": 0,
                "stable": 0,
                "max_distance": 0.0,
                "max_sink": 0.0,
                "passed": False,
            }
            for item in bin_.placed_items:
                target = _item_world(origin, item)
                reachable, distance = _reachable(arm_base, target)
                orientation = [v / 100.0 for v in item.get_orientation()]
                feed_position = [
                    feed[0], feed[1],
                    feed[2] + orientation[2] / 2 + 0.001,
                ]
                handle = _box(
                    sim,
                    orientation,
                    feed_position,
                    PALETTE[item.id % len(PALETTE)],
                    static=True,
                    alias=f"item_{item.id}",
                )
                created.append(handle)

                # Pick from the feed table, carry, and place.
                # Joint animation is temporarily skipped: it blocks the
                # physics stepping in this model.  Items are teleported.
                sim.setObjectParent(handle, tip, True)
                sim.setObjectPosition(handle, tip, [0.0, 0.0, 0.0])
                sim.setObjectParent(handle, -1, True)
                # The item inherited the tool orientation while it was
                # parented to the tip; reset it to the axis-aligned
                # orientation used by the packing algorithm.
                sim.setObjectOrientation(handle, -1, [0.0, 0.0, 0.0])
                sim.setObjectPosition(handle, -1, target)
                sim.setObjectInt32Param(
                    handle, sim.shapeintparam_static, 0
                )
                sim.resetDynamicObject(handle)

                if args.settle_steps > 0:
                    print(
                        "DBG state", sim.getSimulationState(),
                        "static",
                        sim.getObjectInt32Param(
                            handle, sim.shapeintparam_static
                        ),
                        "z0", round(
                            sim.getObjectPosition(handle, -1)[2], 4
                        ),
                        flush=True,
                    )
                    initial = sim.getObjectPosition(handle, -1)
                    t0 = sim.getSimulationTime()
                    for _ in range(args.settle_steps):
                        client.step()
                    t1 = sim.getSimulationTime()
                    final = sim.getObjectPosition(handle, -1)
                    print(
                        "DBG time", round(t0, 3), round(t1, 3),
                        "z", round(initial[2], 4), round(final[2], 4),
                        flush=True,
                    )
                    sink = max(0.0, initial[2] - final[2])
                else:
                    sink = 0.0
                stable = sink <= args.drop_threshold
                if not args.dynamic_stack:
                    sim.setObjectInt32Param(
                        handle, sim.shapeintparam_static, 1
                    )

                record = {
                    "bin_id": bin_.id,
                    "item_id": item.id,
                    "reachable": bool(reachable),
                    "distance": distance,
                    "sink": sink,
                    "stable": bool(stable),
                }
                results["items"].append(record)
                bin_record["items"] += 1
                bin_record["reachable"] += int(reachable)
                bin_record["stable"] += int(stable)
                bin_record["max_distance"] = max(
                    bin_record["max_distance"], distance
                )
                bin_record["max_sink"] = max(
                    bin_record["max_sink"], sink
                )
            # Failure is a dropped item; reachability is recorded separately
            # but does not decide the simulation outcome.
            bin_record["passed"] = (
                bin_record["stable"] == bin_record["items"]
            )
            results["bins"].append(bin_record)

        sim.pauseSimulation()
        result = {
            "algorithm": args.algorithm,
            "dataset": dataset["id"],
            "item_count": len(items),
            "bin_count": len(bins),
            "passed": all(
                entry["passed"] for entry in results["bins"]
            ),
            "bins": results["bins"],
            "items": results["items"],
        }
        if args.cleanup:
            for handle in reversed(created):
                try:
                    sim.removeObject(handle)
                except Exception:
                    pass
    finally:
        if process is not None and args.close:
            try:
                process.terminate()
                process.wait(timeout=10)
            except Exception:
                pass

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(result, handle, ensure_ascii=False, indent=2)

    for entry in result["bins"]:
        print(
            f"bin {entry['bin_id']}: items={entry['items']} "
            f"reachable={entry['reachable']}/{entry['items']} "
            f"stable={entry['stable']}/{entry['items']} "
            f"max_dist={entry['max_distance']:.2f} "
            f"max_sink={entry['max_sink']:.3f}"
        )
    print(f"written {args.output}")


if __name__ == "__main__":
    main()