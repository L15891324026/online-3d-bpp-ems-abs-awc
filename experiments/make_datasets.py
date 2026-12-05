"""Generate the seven fixed-seed recursive-cut datasets.

Each heterogeneity level p uses the same cutting seed (42), so that the
ten arrival permutations of a level share exactly the same item set.
Run from the repository root:

    python experiments/make_datasets.py
"""

import json
import os
import sys

import numpy as np

sys.path.insert(0, ".")
from src.bpp.core.Generate_Packing_Dataset import random_recursive_cut

OUT = "experiments/datasets"
PS = [0.05, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95]
CUT_SEED = 46
N = 64
M = 2
MIN_SIZE = 10
CONTAINER = (100, 100, 100)
SHUFFLE_SEEDS = list(range(1, 11))

os.makedirs(OUT, exist_ok=True)

for p in PS:
    ratio_std = 0.02 + 0.45 * (1.0 - p)
    items = random_recursive_cut(
        *CONTAINER, N, MIN_SIZE, p,
        seed=CUT_SEED, ratio_std=ratio_std,
        ratio_min=0.1, ratio_max=0.9,
    )
    assert len(items) == N, (p, len(items))
    volumes = np.array([l * w * h for l, w, h in items], dtype=float)
    sums = np.array([l + w + h for l, w, h in items], dtype=float)
    ars = np.array(
        [max(l, w, h) / min(l, w, h) for l, w, h in items], dtype=float
    )

    assert int(volumes.sum()) == CONTAINER[0] * CONTAINER[1] * CONTAINER[2], p
    assert min(min(l, w, h) for l, w, h in items) >= MIN_SIZE, p
    assert volumes.min() >= MIN_SIZE ** 3, p

    payload = {
        "dataset_id": f"recut_p{p:.2f}_s{CUT_SEED}",
        "p": p,
        "cutting_seed": CUT_SEED,
        "n": N,
        "M": M,
        "min_size": MIN_SIZE,
        "container": list(CONTAINER),
        "ratio_std": ratio_std,
        "ratio_min": 0.1,
        "ratio_max": 0.9,
        "items": [[int(l), int(w), int(h)] for l, w, h in items],
        "shuffle_seeds": SHUFFLE_SEEDS,
        "metrics": {
            "CV_v": float(volumes.std() / volumes.mean()),
            "CV_s": float(sums.std() / sums.mean()),
            "CV_AR": float(ars.std() / ars.mean()),
            "AR_mean": float(ars.mean()),
            "total_volume": int(volumes.sum()),
            "min_side": int(min(min(l, w, h) for l, w, h in items)),
        },
    }
    path = os.path.join(OUT, f"dataset_p{p:.2f}.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2)
    print(
        f"p={p:.2f} n={len(items)} CV_v={payload['metrics']['CV_v']:.3f} "
        f"CV_s={payload['metrics']['CV_s']:.3f} "
        f"CV_AR={payload['metrics']['CV_AR']:.3f} "
        f"AR={payload['metrics']['AR_mean']:.3f} -> {path}"
    )