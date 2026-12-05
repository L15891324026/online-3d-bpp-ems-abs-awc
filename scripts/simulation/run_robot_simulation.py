"""Run the conveyor + gantry robot + active-bin replacement demo.

The script generates a small instance, runs one algorithm, and replays
its bins in CoppeliaSim.  Use ``--n`` and ``--M`` to keep the demo
short; the full 128-item instance also works but takes longer.

Usage:
    python scripts/run_robot_simulation.py --algorithm awc --n 16 --M 1
"""

import argparse
import json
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
from src.bpp.core.Robot_Packing_Sim import RobotPackingSimulator
from src.bpp.run_algorithm import find_coppeliasim_executable

ALGORITHMS = {
    "awc": EMSConfig(
        max_active_bins=3,
        use_awc=True,
        use_abs=True,
        enforce_ems_containment=True,
    ),
    "fixed": EMSConfig(
        max_active_bins=3,
        use_awc=False,
        use_abs=True,
        enforce_ems_containment=True,
    ),
}


def _try_connect(timeout=2.0):
    from coppeliasim_zmqremoteapi_client import RemoteAPIClient

    client = RemoteAPIClient()
    client.timeout = timeout
    sim = client.getObject("sim")
    return client, sim


def launch_coppeliasim(timeout=60):
    # Reuse an existing instance if one is already listening.
    try:
        client, sim = _try_connect(2.0)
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
            client, sim = _try_connect(2.0)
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
    parser.add_argument("--settle-steps", type=int, default=30)
    parser.add_argument(
        "--output", default="outputs/exps/robot_simulation.json"
    )
    parser.add_argument(
        "--cleanup", action="store_true",
        help="remove the simulated objects when finished",
    )
    parser.add_argument(
        "--close", action="store_true",
        help="close CoppeliaSim if this script started it",
    )
    args = parser.parse_args()

    dataset = {
        "id": f"robot_n{args.n}_M{args.M}_s{args.seed}",
        "generator": "recursive_cut",
        "n": args.n,
        "M": args.M,
        "max_dim_prob": 0.35,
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
    try:
        simulator = RobotPackingSimulator(
            sim, client, settle_steps=args.settle_steps
        )
        result = simulator.run(bins)
        result["algorithm"] = args.algorithm
        result["dataset"] = dataset["id"]
        result["item_count"] = len(items)
        result["bin_count"] = len(bins)
        if args.cleanup:
            simulator.cleanup()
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

    print(
        f"passed={result['passed']} failed_item={result['failed_item']} "
        f"max_sink={result['max_sink']:.4f} "
        f"max_slide={result['max_slide']:.4f}"
    )
    print(f"written {args.output}")


if __name__ == "__main__":
    main()