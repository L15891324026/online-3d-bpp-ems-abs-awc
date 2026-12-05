"""Parallel experiment driver for the revision.

The driver reads a JSON experiment grid, runs every
(dataset, algorithm, shuffle seed) combination, and appends one JSONL
row per run.  Existing rows are skipped, so the script can be stopped
and resumed.

Example grid::

    {
      "datasets": [
        {"id": "cv0349_128", "n": 64, "M": 2, "max_dim_prob": 0.90,
         "seed_cut": 42}
      ],
      "algorithms": [
        {"id": "EMSs-Full", "name": "EMS",
         "config": {"max_active_bins": 3, "use_awc": true,
                    "use_abs": true, "enforce_ems_containment": true}}
      ],
      "shuffle_seeds": [1, 2, 3],
      "output": "outputs/exps/e1.jsonl",
      "workers": 8
    }

Usage:
    python scripts/run_experiments.py --grid grid.json
"""

import argparse
import json
import os
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from src.bpp.config import EMSConfig
from src.bpp.core.Class_3D_BPP import Bin, Item
from src.bpp.core.Generators import generate as generate_dataset
from src.bpp.core.Metrics import compute_metrics

ALGORITHM_FUNCS = {
    "EMS": ("src.bpp.algorithms.ems.Empty_Maximal_Spaces", "empty_maximal_spaces"),
    "EP": ("src.bpp.algorithms.ep.Extreme_Points", "extreme_points"),
    "HM": ("src.bpp.algorithms.hm.Heightmap_Minimization", "heightmap_minimization"),
}


def _load_algorithm(name):
    import importlib

    module_name, function_name = ALGORITHM_FUNCS[name]
    module = importlib.import_module(module_name)
    return getattr(module, function_name)


def _run_key(dataset_id, algorithm_id, shuffle_seed):
    return f"{dataset_id}|{algorithm_id}|{shuffle_seed}"


def _execute(job):
    """Run one experiment.  Must be top-level for multiprocessing."""
    dataset = job["dataset"]
    algorithm = job["algorithm"]
    shuffle_seed = job["shuffle_seed"]
    bin_size = tuple(dataset.get("bin_size", (100, 100, 100)))

    Bin.bin_id = 1
    Item.item_id = 1

    try:
        items, metadata = generate_dataset(dataset, shuffle_seed)
        config = EMSConfig(**algorithm.get("config", {}))
        algorithm_func = _load_algorithm(algorithm["name"])

        start = time.perf_counter()
        bins = algorithm_func(bin_size, items, config)
        runtime_sec = time.perf_counter() - start

        metrics = compute_metrics(
            bins, bin_size[0] * bin_size[1] * bin_size[2]
        ).to_dict()

        row = {
            "key": _run_key(dataset["id"], algorithm["id"], shuffle_seed),
            "dataset_id": dataset["id"],
            "generator": metadata.generator,
            "n_requested": metadata.n_requested,
            "n_distinct": metadata.n_distinct,
            "item_count": metadata.item_count,
            "cv": metadata.cv,
            "fill_ratio": metadata.fill_ratio,
            "mean_volume": metadata.mean_volume,
            "mean_aspect_ratio": metadata.mean_aspect_ratio,
            "cube_ratio": metadata.cube_ratio,
            "rod_ratio": metadata.rod_ratio,
            "flat_ratio": metadata.flat_ratio,
            "seed_cut": int(dataset.get("seed_cut", 0)),
            "shuffle_seed": int(shuffle_seed),
            "algorithm_id": algorithm["id"],
            "algorithm": algorithm["name"],
            "config": algorithm.get("config", {}),
            "runtime_sec": runtime_sec,
            "status": "ok",
        }
        row.update(metrics)
        return row
    except Exception as exc:  # keep the grid running on a single failure
        return {
            "key": _run_key(dataset["id"], algorithm["id"], shuffle_seed),
            "dataset_id": dataset["id"],
            "algorithm_id": algorithm["id"],
            "shuffle_seed": int(shuffle_seed),
            "status": "error",
            "error": str(exc),
            "traceback": traceback.format_exc(),
        }


def _load_existing_keys(path):
    keys = set()
    if not os.path.exists(path):
        return keys
    with open(path, "r", encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("status") == "ok":
                keys.add(entry.get("key"))
    return keys


def _build_jobs(grid, done_keys):
    jobs = []
    for dataset in grid["datasets"]:
        for algorithm in grid["algorithms"]:
            for shuffle_seed in grid["shuffle_seeds"]:
                key = _run_key(dataset["id"], algorithm["id"], shuffle_seed)
                if key in done_keys:
                    continue
                jobs.append(
                    {
                        "dataset": dataset,
                        "algorithm": algorithm,
                        "shuffle_seed": shuffle_seed,
                    }
                )
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grid", required=True, help="JSON experiment grid")
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    with open(args.grid, "r", encoding="utf-8") as handle:
        grid = json.load(handle)

    output_path = grid["output"]
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    done_keys = _load_existing_keys(output_path)
    jobs = _build_jobs(grid, done_keys)

    total = len(jobs)
    print(json.dumps({
        "grid": args.grid,
        "output": output_path,
        "pending": total,
        "already_done": len(done_keys),
    }, ensure_ascii=False))

    if args.dry_run or total == 0:
        return

    workers = args.workers or int(grid.get("workers", os.cpu_count() or 1))
    completed = 0
    errors = 0
    with open(output_path, "a", encoding="utf-8") as sink:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(_execute, job): job for job in jobs}
            for future in as_completed(futures):
                row = future.result()
                sink.write(json.dumps(row, ensure_ascii=False) + "\n")
                sink.flush()
                completed += 1
                if row.get("status") != "ok":
                    errors += 1
                    print(f"ERROR {row.get('key')}: {row.get('error')}")
                if completed % 50 == 0 or completed == total:
                    print(
                        f"progress {completed}/{total} "
                        f"(errors={errors})", flush=True
                    )


if __name__ == "__main__":
    main()