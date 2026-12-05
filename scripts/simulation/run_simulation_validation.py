"""Validate AWC vs fixed weights in CoppeliaSim.

For each selected instance the script runs the two algorithms, then
feeds each packing into the physics check.  The output records whether
the packing passed, the first failing item, and the maximum sink/slide.

Start CoppeliaSim first (or let the script start it via
``start_coppeliasim``).  The simulation is deliberately small: a full
128-item packing takes minutes per run, so use ``--limit`` and
``--steps`` to control the budget.

Usage:
    python scripts/run_simulation_validation.py --limit 1 --steps 30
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
from src.bpp.core.Bin_Packing_Sim import bin_packing_sim_detailed
from src.bpp.core.Class_3D_BPP import Bin, Item
from src.bpp.core.Generators import generate
from src.bpp.run_algorithm import start_coppeliasim

CVS = [
    ("cv0349", 0.90),
    ("cv0500", 0.35),
    ("cv0678", 0.25),
    ("cv0830", 0.20),
    ("cv1178", 0.15),
]

DATASETS = [
    {
        "id": f"{name}_s{seed}",
        "generator": "recursive_cut",
        "n": 64,
        "M": 2,
        "max_dim_prob": probability,
        "seed_cut": seed,
        "min_size": 10,
    }
    for name, probability in CVS
    for seed in range(42, 47)
]

ALGORITHMS = {
    "awc": {
        "id": "EMSs-Full-K3",
        "config": {
            "max_active_bins": 3,
            "use_awc": True,
            "use_abs": True,
            "enforce_ems_containment": True,
        },
    },
    "fixed": {
        "id": "EMSs-ABS-K3",
        "config": {
            "max_active_bins": 3,
            "use_awc": False,
            "use_abs": True,
            "enforce_ems_containment": True,
        },
    },
}


def wait_for_client(attempts=30, delay=1.0):
    import zmq
    from coppeliasim_zmqremoteapi_client import RemoteAPIClient

    last_error = None
    for _ in range(attempts):
        try:
            client = RemoteAPIClient()
            client.socket.setsockopt(zmq.RCVTIMEO, 2000)
            client.socket.setsockopt(zmq.SNDTIMEO, 2000)
            client.timeout = 2.0
            client.getObject("sim")
            return True
        except Exception as exc:  # connection not ready yet
            last_error = exc
            time.sleep(delay)
    raise RuntimeError(f"cannot connect to CoppeliaSim: {last_error}")


def restart_coppeliasim():
    """Restart CoppeliaSim so every run starts from an empty scene."""
    subprocess.run(
        ["taskkill", "/F", "/IM", "coppeliasim.exe"],
        capture_output=True,
        shell=False,
    )
    time.sleep(1.0)
    start_coppeliasim()
    wait_for_client()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="outputs/exps/simulation_validation.jsonl")
    parser.add_argument("--limit", type=int, default=len(DATASETS))
    parser.add_argument("--steps", type=int, default=50)
    parser.add_argument(
        "--algorithms",
        default="awc,fixed",
        help="comma-separated subset of awc,fixed",
    )
    parser.add_argument("--no-start", action="store_true")
    args = parser.parse_args()

    algorithms = [
        ALGORITHMS[name.strip()]
        for name in args.algorithms.split(",")
        if name.strip() in ALGORITHMS
    ]
    datasets = DATASETS[: args.limit]

    if not args.no_start:
        try:
            start_coppeliasim()
        except Exception as exc:
            print(f"could not start CoppeliaSim automatically: {exc}")
    wait_for_client()

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    existing = set()
    if os.path.exists(args.output):
        with open(args.output, "r", encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    entry = json.loads(line)
                    existing.add((entry["dataset_id"], entry["algorithm_id"]))

    with open(args.output, "a", encoding="utf-8") as sink:
        for dataset in datasets:
            Bin.bin_id = 1
            Item.item_id = 1
            items, _ = generate(dataset, 1)
            for algorithm in algorithms:
                key = (dataset["id"], algorithm["id"])
                if key in existing:
                    print(f"skip {key}")
                    continue
                Bin.bin_id = 1
                Item.item_id = 1
                config = EMSConfig(**algorithm["config"])
                bins = empty_maximal_spaces(
                    (100, 100, 100), items, config
                )
                # The simulation function clears the scene itself; do
                # not restart CoppeliaSim between runs.
                start = time.perf_counter()
                result = bin_packing_sim_detailed(
                    bins, steps_per_item=args.steps
                )
                runtime = time.perf_counter() - start
                row = {
                    "dataset_id": dataset["id"],
                    "algorithm_id": algorithm["id"],
                    "ubc": len(bins),
                    "runtime_sec": runtime,
                    "steps_per_item": args.steps,
                }
                row.update(
                    {
                        key_: value
                        for key_, value in result.items()
                        if key_ != "items"
                    }
                )
                sink.write(json.dumps(row, ensure_ascii=False) + "\n")
                sink.flush()
                print(
                    f"{dataset['id']} {algorithm['id']}: "
                    f"passed={result['passed']} "
                    f"failed_item={result['failed_item_id']} "
                    f"max_sink={result['max_sink']:.4f} "
                    f"max_slide={result['max_slide']:.4f} "
                    f"items={result['items_checked']} "
                    f"time={runtime:.1f}s"
                )


if __name__ == "__main__":
    main()