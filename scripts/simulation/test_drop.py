"""Physics check inside the actual validation scene.

Builds the transparent box container used by the palletizing script,
places one dynamic item in mid-air inside the container and one static
item beside it, then steps the simulation.  The dynamic item must fall;
the static one must not.

Usage:
    python -u scripts/simulation/test_drop.py
"""

import os
import sys

PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
for path in (PROJECT_ROOT, SCRIPTS_DIR):
    if path not in sys.path:
        sys.path.insert(0, path)

import run_palletizing_validation as rpv


def main():
    print("launching CoppeliaSim...", flush=True)
    process, client, sim = rpv.launch_coppeliasim()
    print("connected", flush=True)
    try:
        sim.stopSimulation()
        print("clearing scene...", flush=True)
        rpv._clear_scene(sim)
        rpv._configure_physics(sim)

        origin = [1.2, -0.5, 0.0]
        print("building container...", flush=True)
        rpv._container(sim, origin, "test_bin")

        # Container interior is 1.0 x 1.0 x WALL_HEIGHT above the pallet.
        dynamic = rpv._box(
            sim, (0.2, 0.2, 0.2),
            [origin[0] + 0.5, origin[1] + 0.5, 0.8],
            (1.0, 0.0, 0.0, 1.0), static=False, alias="dynamic_item",
        )
        static = rpv._box(
            sim, (0.2, 0.2, 0.2),
            [origin[0] + 0.3, origin[1] + 0.7, 0.8],
            (0.0, 1.0, 0.0, 1.0), static=True, alias="static_item",
        )
        sim.resetDynamicObject(dynamic)
        sim.resetDynamicObject(static)
        print("scene built", flush=True)

        sim.startSimulation()
        print(
            "simulation started, state=", sim.getSimulationState(),
            "time=", sim.getSimulationTime(), flush=True,
        )
        z0_dynamic = sim.getObjectPosition(dynamic, -1)[2]
        z0_static = sim.getObjectPosition(static, -1)[2]
        for index in range(30):
            client.step()
            if index % 5 == 0:
                z_dynamic = sim.getObjectPosition(dynamic, -1)[2]
                print(
                    f"step {index}: t={sim.getSimulationTime():.3f} "
                    f"z_dynamic={z_dynamic:.4f}", flush=True,
                )
        z1_dynamic = sim.getObjectPosition(dynamic, -1)[2]
        z1_static = sim.getObjectPosition(static, -1)[2]

        dynamic_sink = z0_dynamic - z1_dynamic
        static_sink = z0_static - z1_static
        print(f"dynamic_sink={dynamic_sink:.4f} m", flush=True)
        print(f"static_sink={static_sink:.4f} m", flush=True)
        print(
            "PASS" if dynamic_sink > 0.05 and abs(static_sink) < 0.01
            else "FAIL",
            flush=True,
        )
    finally:
        try:
            sim.stopSimulation()
        except Exception:
            pass
        try:
            client.close()
        except Exception:
            pass
        try:
            process.terminate()
            process.wait(timeout=10)
        except Exception:
            pass


if __name__ == "__main__":
    main()