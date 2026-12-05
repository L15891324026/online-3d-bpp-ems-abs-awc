"""Full-scene drop validation: 5 CV x 5 seeds x 2 algorithms.

Reuses the multi-container + six-axis-arm scene from
``run_palletizing_validation`` but the outcome is only whether an item
drops (vertical sink above ``--drop-threshold``).  Reachability is
recorded but does not decide the result.

Usage:
    python scripts/run_full_scene_drop.py --steps 10
"""

import argparse
import json
import math
import os
import subprocess
import sys
import time

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)
SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import run_palletizing_validation as rpv
from src.bpp.algorithms.ems.Empty_Maximal_Spaces import empty_maximal_spaces
from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import Bin, Item
from src.bpp.core.Generators import generate

PS = [0.05, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95]
CUT_SEED = 46
SHUFFLES = list(range(1, 11))

DATASETS = [
    {
        "id": f"recut_p{p:.2f}_s{CUT_SEED}",
        "generator": "precut",
        "items_path": f"experiments/datasets/dataset_p{p:.2f}.json",
        "n": 64,
        "M": 2,
        "seed_cut": CUT_SEED,
        "bin_size": [100, 100, 100],
    }
    for p in PS
]

ALGORITHMS = {
    "awc": EMSConfig(
        max_active_bins=3, use_awc=True, use_abs=True,
        awc_init=(0.4, 0.4, 0.2),
    ),
    "fixed": EMSConfig(
        max_active_bins=3, use_awc=False, use_abs=True,
        awc_init=(0.4, 0.4, 0.2),
    ),
}


def _build_scene(sim, bins):
    states = []
    for index, bin_ in enumerate(bins):
        group_x = 0.0
        group_y = -index * 3.6
        container_origin = [group_x + 1.2, group_y - 0.5, 0.0]
        pallet, walls = rpv._container(
            sim, container_origin, f"bin_{bin_.id}"
        )
        item_origin = [
            container_origin[0] + 1.0,
            container_origin[1] + 1.0,
            0.0,
        ]
        base = [group_x, group_y, 0.0]
        model, target, tip, joints, platform = rpv._load_arm(
            sim, base, f"arm_{bin_.id}", platform_height=1.0, yaw=0.0
        )
        feed = [group_x - 1.2, group_y, 0.45]
        rpv._box(
            sim, (0.5, 0.5, 0.9), feed, (0.4, 0.4, 0.45, 1.0),
            static=True, alias=f"feed_{bin_.id}",
        )
        states.append(
            {
                "bin": bin_,
                "origin": item_origin,
                "base": base,
                "target": target,
                "tip": tip,
                "joints": joints,
                "feed": [feed[0], feed[1], 0.9],
            }
        )
    return states


def _run_one(sim, client, dataset, shuffle_seed, algorithm, args):
    Bin.bin_id = 1
    Item.item_id = 1
    items, metadata = generate(dataset, shuffle_seed)
    bins = empty_maximal_spaces(
        (100, 100, 100), items, ALGORITHMS[algorithm]
    )
    try:
        sim.stopSimulation()
    except Exception:
        pass
    rpv._clear_scene(sim)
    states = _build_scene(sim, bins)
    rpv._configure_physics(sim)
    sim.startSimulation()

    result = {
        "dataset_id": dataset["id"],
        "algorithm": algorithm,
        "shuffle_seed": shuffle_seed,
        "item_count": len(items),
        "bin_count": len(bins),
        "bins": [],
    }
    for state in states:
        bin_ = state["bin"]
        origin = state["origin"]
        base = state["base"]
        joints = state["joints"]
        tip = state["tip"]
        feed = state["feed"]
        record = {
            "bin_id": bin_.id,
            "items": 0,
            "reachable": 0,
            "stable": 0,
            "max_sink": 0.0,
            "failed_item": None,
            "passed": False,
        }
        for item in bin_.placed_items:
            target = rpv._item_world(origin, item)
            reachable, _ = rpv._reachable(
                [base[0], base[1], 1.0], target
            )
            orientation = [v / 100.0 for v in item.get_orientation()]
            feed_position = [
                feed[0], feed[1],
                feed[2] + orientation[2] / 2 + 0.001,
            ]
            handle = rpv._box(
                sim, orientation, feed_position,
                rpv.PALETTE[item.id % len(rpv.PALETTE)],
                static=True, alias=f"item_{item.id}",
            )
            rpv._pose_joints(
                sim, client, joints,
                [math.pi, -0.4, 0.8, 0.0, 0.4, 0.0], steps=10,
            )
            sim.setObjectParent(handle, tip, True)
            sim.setObjectPosition(handle, tip, [0.0, 0.0, 0.0])
            rpv._pose_joints(
                sim, client, joints,
                [0.0, -0.3, 0.6, 0.0, 0.4, 0.0], steps=10,
            )
            sim.setObjectParent(handle, -1, True)
            sim.setObjectOrientation(handle, -1, [0.0, 0.0, 0.0])
            sim.setObjectPosition(handle, -1, target)
            sim.setObjectInt32Param(
                handle, sim.shapeintparam_static, 0
            )
            sim.resetDynamicObject(handle)

            if args.steps > 0:
                initial = sim.getObjectPosition(handle, -1)
                for _ in range(args.steps):
                    client.step()
                final = sim.getObjectPosition(handle, -1)
                sink = max(0.0, initial[2] - final[2])
            else:
                sink = 0.0
            stable = sink <= args.drop_threshold
            if not args.dynamic_stack:
                sim.setObjectInt32Param(
                    handle, sim.shapeintparam_static, 1
                )
            record["items"] += 1
            record["reachable"] += int(reachable)
            record["stable"] += int(stable)
            record["max_sink"] = max(record["max_sink"], sink)
            if not stable and record["failed_item"] is None:
                record["failed_item"] = item.id
        record["passed"] = record["stable"] == record["items"]
        result["bins"].append(record)
    result["passed"] = all(entry["passed"] for entry in result["bins"])
    result["cv"] = metadata.cv
    return result


def _restart(process):
    """Restart CoppeliaSim to clear accumulated scene/model state."""
    try:
        if process is not None:
            process.terminate()
            process.wait(timeout=10)
    except Exception:
        pass
    subprocess.run(
        ["taskkill", "/F", "/IM", "coppeliasim.exe"],
        capture_output=True,
    )
    time.sleep(1.5)
    return rpv.launch_coppeliasim()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=10)
    parser.add_argument("--drop-threshold", type=float, default=0.05)
    parser.add_argument("--dynamic-stack", action="store_true")
    parser.add_argument(
        "--output", default="outputs/exps/awc_feasibility.jsonl"
    )
    parser.add_argument("--restart-every", type=int, default=5)
    parser.add_argument("--limit", type=int, default=0)
    args = parser.parse_args()

    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)

    completed = set()
    if os.path.exists(args.output):
        with open(args.output, "r", encoding="utf-8") as handle:
            for line in handle:
                if not line.strip():
                    continue
                entry = json.loads(line)
                if entry.get("status") == "ok":
                    completed.add(
                        (entry["dataset_id"],
                         entry.get("shuffle_seed"),
                         entry["algorithm"])
                    )
    jobs = [
        (dataset, shuffle, algorithm)
        for dataset in DATASETS
        for shuffle in SHUFFLES
        for algorithm in ("awc", "fixed")
        if (dataset["id"], shuffle, algorithm) not in completed
    ]
    if args.limit:
        jobs = jobs[: args.limit]
    print(
        f"{len(completed)} completed, {len(jobs)} pending",
        flush=True,
    )

    process, client, sim = rpv.launch_coppeliasim()
    rows = []
    try:
        for index, (dataset, shuffle, algorithm) in enumerate(jobs):
            if index > 0 and index % args.restart_every == 0:
                print(
                    f"restarting CoppeliaSim before job {index}",
                    flush=True,
                )
                process, client, sim = _restart(process)
            start = time.perf_counter()
            try:
                result = _run_one(
                    sim, client, dataset, shuffle, algorithm, args
                )
                result["runtime_sec"] = time.perf_counter() - start
                result["status"] = "ok"
            except Exception as exc:
                result = {
                    "dataset_id": dataset["id"],
                    "shuffle_seed": shuffle,
                    "algorithm": algorithm,
                    "status": "error",
                    "error": str(exc),
                }
            rows.append(result)
            with open(args.output, "a", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(result, ensure_ascii=False) + "\n"
                )
            print(
                f"{dataset['id']} s{shuffle} {algorithm}: "
                f"passed={result.get('passed')} "
                f"bins={[b['passed'] for b in result.get('bins', [])]}",
                flush=True,
            )
    finally:
        # Keep the last scene for inspection; only close if requested.
        pass

    passed = sum(1 for r in rows if r.get("passed"))
    print(f"\nsummary: {passed}/{len(rows)} passed", flush=True)


if __name__ == "__main__":
    main()