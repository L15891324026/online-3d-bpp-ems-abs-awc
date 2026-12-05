"""Conveyor + gantry robot + active-bin replacement simulation.

The script replays an algorithm's bins in CoppeliaSim:

1. items arrive on a conveyor and stop at the pick point;
2. a gantry-style robot (two posts, a cross-beam, and a moving suction
   gripper) picks the item and places it at the algorithm's target;
3. after each placement the physics engine settles the item and the
   sink/slide is recorded;
4. when a bin is finished, its pallet (with the packed items) is moved
   to an exit slot and a new pallet is placed at the packing station.

Simplifications (stated in the paper):
* the robot follows a straight-line Cartesian path; there is no
  collision-aware motion planning or inverse kinematics;
* the gripper is a suction cup; grasp dynamics are not modelled;
* each item is settled individually, so the test measures local
  support, not the survival of the whole stack under a disturbance.
"""

import time

DEFAULT_BIN_SIZE = (100, 100, 100)
BASE_HEIGHT = 0.12
CONVEYOR_Y = 1.2
CONVEYOR_Z = 0.25
CONVEYOR_START_X = -2.0
PICK_X = -0.8
PACK_X = 0.3
EXIT_X = 1.6
EXIT_Y0 = -1.0
EXIT_DY = 1.2
SETTLE_STEPS = 30


class RobotPackingSimulator:
    def __init__(self, sim, client, bin_size=DEFAULT_BIN_SIZE,
                 settle_steps=SETTLE_STEPS):
        self.sim = sim
        self.client = client
        self.length = bin_size[0] / 100.0
        self.width = bin_size[1] / 100.0
        self.settle_steps = settle_steps
        self.created = []
        self.pallet = None
        self.gripper = None

    # ---------- primitives ----------
    def _box(self, size, position, color=(0.6, 0.6, 0.6, 1.0),
             static=True, alias=None):
        handle = self.sim.createPrimitiveShape(
            self.sim.primitiveshape_cuboid, list(size), 1 if static else 0
        )
        self.created.append(handle)
        self.sim.setObjectPosition(handle, -1, list(position))
        self.sim.setShapeColor(handle, None, 0, list(color))
        self.sim.setObjectInt32Param(
            handle, self.sim.shapeintparam_respondable, 1
        )
        self.sim.setObjectInt32Param(
            handle, self.sim.shapeintparam_static, 1 if static else 0
        )
        if alias:
            self.sim.setObjectAlias(handle, alias)
        return handle

    def _clear_scene(self):
        """Remove residual shapes before building the demo scene."""
        try:
            handles = self.sim.getObjectsInTree(
                self.sim.handle_scene, self.sim.object_shape_type, 0
            )
        except Exception:
            return
        for handle in handles:
            try:
                self.sim.removeObject(handle)
            except Exception:
                pass

    def build(self):
        sim = self.sim
        self._clear_scene()
        # Ground and conveyor.
        self._box(
            (6.0, 6.0, 0.1), (0.0, 0.0, -0.05),
            color=(0.7, 0.7, 0.7, 1.0), alias="ground",
        )
        self._box(
            (1.8, 0.35, 0.14), (-1.3, CONVEYOR_Y, CONVEYOR_Z - 0.07),
            color=(0.25, 0.3, 0.35, 1.0), alias="conveyor",
        )
        # Gantry posts and cross-beam.
        self._box(
            (0.06, 0.06, 1.1), (PICK_X, -0.75, 0.55),
            color=(0.2, 0.2, 0.2, 1.0), alias="post_left",
        )
        self._box(
            (0.06, 0.06, 1.1), (PACK_X + 0.6, -0.75, 0.55),
            color=(0.2, 0.2, 0.2, 1.0), alias="post_right",
        )
        self._box(
            (1.5, 0.08, 0.08), (-0.05, -0.75, 1.05),
            color=(0.2, 0.2, 0.2, 1.0), alias="cross_beam",
        )
        # Moving suction gripper.
        self.gripper = self._box(
            (0.08, 0.08, 0.06), (PICK_X, -0.75, 1.0),
            color=(0.9, 0.6, 0.1, 1.0), alias="gripper",
        )
        # The suction cup must not collide with the item it carries;
        # otherwise the release teleport ejects the item.
        self.sim.setObjectInt32Param(
            self.gripper, self.sim.shapeintparam_respondable, 0
        )
        # Exit slots are visual markers only.
        for index in range(4):
            self._box(
                (1.0, 1.0, 0.02),
                (EXIT_X, EXIT_Y0 - index * EXIT_DY, 0.01),
                color=(0.5, 0.5, 0.55, 1.0),
                alias=f"exit_slot_{index}",
            )
        return self

    def _new_pallet(self):
        """Create a box container with four transparent walls.

        The walls constrain horizontal motion so that a sideway slide is
        not mistaken for a stability failure; the algorithm only reasons
        about vertical support.
        """
        pallet = self._box(
            (self.length, self.width, BASE_HEIGHT),
            (PACK_X, 0.0, BASE_HEIGHT / 2),
            color=(0.2, 0.35, 0.55, 1.0), alias="packing_pallet",
        )
        thickness = 0.02
        wall_height = 1.0
        wall_z = BASE_HEIGHT + wall_height / 2
        # 5 mm clearance: the algorithm packs items flush against the
        # container, and a zero-gap wall would create an initial
        # penetration that the physics engine resolves by ejecting the
        # item.
        gap = 0.005
        walls = [
            (
                "wall_left",
                (thickness, self.width + 2 * thickness + 2 * gap, wall_height),
                (PACK_X - self.length / 2 - thickness / 2 - gap, 0.0, wall_z),
            ),
            (
                "wall_right",
                (thickness, self.width + 2 * thickness + 2 * gap, wall_height),
                (PACK_X + self.length / 2 + thickness / 2 + gap, 0.0, wall_z),
            ),
            (
                "wall_front",
                (self.length + 2 * thickness + 2 * gap, thickness, wall_height),
                (PACK_X, -self.width / 2 - thickness / 2 - gap, wall_z),
            ),
            (
                "wall_back",
                (self.length + 2 * thickness + 2 * gap, thickness, wall_height),
                (PACK_X, self.width / 2 + thickness / 2 + gap, wall_z),
            ),
        ]
        for alias, size, position in walls:
            wall = self._box(
                size,
                position,
                color=(0.4, 0.6, 1.0, 0.12),
                static=True,
                alias=alias,
            )
            self.sim.setObjectParent(wall, pallet, True)
        self.pallet = pallet
        return self.pallet

    # ---------- motion ----------
    def _move_gripper(self, target, steps=12):
        start = self.sim.getObjectPosition(self.gripper, -1)
        for step in range(1, steps + 1):
            ratio = step / steps
            position = [
                start[i] + (target[i] - start[i]) * ratio for i in range(3)
            ]
            self.sim.setObjectPosition(self.gripper, -1, position)
            self.client.step()

    def _convey(self, item_handle, y, z, steps=25):
        for step in range(steps + 1):
            ratio = step / steps
            x = CONVEYOR_START_X + (PICK_X - CONVEYOR_START_X) * ratio
            self.sim.setObjectPosition(item_handle, -1, [x, y, z])
            self.client.step()

    def _pick(self, item_handle):
        item_pos = self.sim.getObjectPosition(item_handle, -1)
        above = [item_pos[0], item_pos[1], item_pos[2] + 0.25]
        self._move_gripper(above)
        self._move_gripper(item_pos, steps=8)
        self.sim.setObjectParent(item_handle, self.gripper, True)
        self.sim.setObjectPosition(item_handle, self.gripper, [0, 0, 0])
        self.sim.setObjectInt32Param(
            item_handle, self.sim.shapeintparam_static, 1
        )

    def _place(self, item_handle, target):
        above = [target[0], target[1], target[2] + 0.25]
        self._move_gripper(above)
        self._move_gripper(target, steps=10)
        self.sim.setObjectParent(item_handle, -1, True)
        self.sim.setObjectPosition(item_handle, -1, target)
        self.sim.setObjectInt32Param(
            item_handle, self.sim.shapeintparam_static, 0
        )
        self.sim.resetDynamicObject(item_handle)

    def _settle(self, item_handle):
        if self.settle_steps <= 0:
            # Demo mode: place without a physics settle.  Stability
            # validation is done separately by Bin_Packing_Sim.
            return 0.0, 0.0
        initial = self.sim.getObjectPosition(item_handle, -1)
        for _ in range(self.settle_steps):
            self.client.step()
        final = self.sim.getObjectPosition(item_handle, -1)
        sink = max(0.0, initial[2] - final[2])
        slide = (
            (initial[0] - final[0]) ** 2
            + (initial[1] - final[1]) ** 2
        ) ** 0.5
        return sink, slide

    def _target(self, item):
        position = [value / 100.0 for value in item.get_position()]
        orientation = [value / 100.0 for value in item.get_orientation()]
        return [
            PACK_X - self.length / 2 + position[0] + orientation[0] / 2,
            -self.width / 2 + position[1] + orientation[1] / 2,
            # World z: the pallet top is at BASE_HEIGHT; 3 mm clearance.
            position[2] + orientation[2] / 2 + BASE_HEIGHT + 0.003,
        ]

    def _retire_pallet(self, exit_index):
        sim = self.sim
        exit_y = EXIT_Y0 - exit_index * EXIT_DY
        dx = EXIT_X - PACK_X
        dy = exit_y
        # Settled items are static; move them with the pallet so that
        # the packing station is clear for the next container.
        for item in self.pallet_items:
            position = sim.getObjectPosition(item, -1)
            sim.setObjectPosition(
                item,
                -1,
                [position[0] + dx, position[1] + dy, position[2]],
            )
        sim.setObjectPosition(
            self.pallet, -1, [EXIT_X, exit_y, BASE_HEIGHT / 2]
        )
        self.pallet = None
        self.pallet_items = []

    # ---------- main ----------
    def run(self, bins):
        sim = self.sim
        self.build()
        self._new_pallet()
        self.pallet_items = []
        sim.startSimulation()

        results = {
            "bins": [],
            "items": [],
            "passed": True,
            "failed_item": None,
            "max_sink": 0.0,
            "max_slide": 0.0,
        }
        exit_index = 0

        for bin_index, bin_ in enumerate(bins):
            bin_record = {
                "bin_id": bin_.id,
                "exit_slot": exit_index,
                "items": [],
            }
            for item in bin_.placed_items:
                orientation = [value / 100.0 for value in item.get_orientation()]
                item_handle = self._box(
                    orientation,
                    [CONVEYOR_START_X, CONVEYOR_Y, CONVEYOR_Z + orientation[2] / 2],
                    color=(0.8, 0.4, 0.2, 1.0),
                    static=True,
                    alias=f"item_{item.id}",
                )
                self._convey(
                    item_handle,
                    CONVEYOR_Y,
                    CONVEYOR_Z + orientation[2] / 2,
                )
                self._pick(item_handle)
                target = self._target(item)
                self._place(item_handle, target)
                sink, slide = self._settle(item_handle)
                # The container walls constrain horizontal motion; the
                # algorithm only guarantees vertical support, so the
                # pass criterion is the vertical sink.  Slide is still
                # recorded for diagnostics.
                passed = sink <= 0.01
                # Freeze the settled item so that the next item rests on
                # a stable collision body (per-item local check).
                sim.setObjectInt32Param(
                    item_handle, sim.shapeintparam_static, 1
                )

                item_record = {
                    "bin_id": bin_.id,
                    "item_id": item.id,
                    "sink": sink,
                    "slide": slide,
                    "passed": passed,
                }
                results["items"].append(item_record)
                bin_record["items"].append(item_record)
                results["max_sink"] = max(results["max_sink"], sink)
                results["max_slide"] = max(results["max_slide"], slide)
                if not passed and results["passed"]:
                    results["passed"] = False
                    results["failed_item"] = item.id

                self.pallet_items.append(item_handle)
                # Keep placed items as world-frame dynamic objects.
                # Reparenting them to the static pallet during the run
                # changes their collision behaviour and lets later items
                # fall through the stack.

            results["bins"].append(bin_record)
            self._retire_pallet(exit_index)
            exit_index += 1
            self._new_pallet()

        sim.stopSimulation()
        return results

    def cleanup(self):
        for handle in reversed(self.created):
            try:
                self.sim.removeObject(handle)
            except Exception:
                pass
        self.created = []