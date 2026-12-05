"""Dataset generators for the revision experiments.

``recursive_cut`` reproduces the archived generator exactly (same global
seeds and roulette-wheel sequence), so E1 stays comparable with the
original tables.  The other generators add distribution and shape
diversity for E5.  All generators:

* produce integer dimensions with every side >= ``min_size`` (default 10),
  hence volume >= 1000, matching the EMS pruning assumption;
* keep every side <= the corresponding container side;
* use a local ``random.Random`` for the arrival order so that parallel
  workers cannot contaminate each other's RNG state.
"""

import json
import math
import random
from dataclasses import asdict, dataclass

import numpy as np

from src.bpp.core.Class_3D_BPP import Item
from src.bpp.core.Generate_Packing_Dataset import generate_packing_dataset


@dataclass
class DatasetMetadata:
    generator: str
    n_requested: int
    n_distinct: int
    M: int
    item_count: int
    cv: float
    fill_ratio: float
    mean_volume: float
    mean_aspect_ratio: float
    cube_ratio: float
    rod_ratio: float
    flat_ratio: float
    seed: int

    def to_dict(self):
        return asdict(self)


def _distinct_sizes(items):
    seen = []
    known = set()
    for item in items:
        size = item.get_size()
        if size not in known:
            known.add(size)
            seen.append(size)
    return seen


def _metadata(generator, items, n_requested, M, seed, bin_size):
    # Use every item (including repeated sizes) for the descriptors: the
    # 64 blocks of a dataset are 64 physical items even when two of them
    # happen to have the same dimensions.
    sizes_all = [item.get_size() for item in items]
    sizes_distinct = _distinct_sizes(items)
    volumes = [l * w * h for l, w, h in sizes_all]
    mean_volume = sum(volumes) / len(volumes)
    cv = (
        (sum((volume - mean_volume) ** 2 for volume in volumes) / len(volumes))
        ** 0.5
    ) / mean_volume
    total_volume = sum(item.get_volume() for item in items)
    bin_volume = bin_size[0] * bin_size[1] * bin_size[2]
    aspect = [max(size) / min(size) for size in sizes_all]
    cube_ratio = sum(1 for value in aspect if value <= 1.5) / len(aspect)
    rod_ratio = sum(1 for value in aspect if value >= 3.0) / len(aspect)
    flat_ratio = sum(
        1 for size in sizes_all if sorted(size)[0] <= 0.3 * sorted(size)[1]
    ) / len(sizes_all)
    return DatasetMetadata(
        generator=generator,
        n_requested=n_requested,
        n_distinct=len(sizes_distinct),
        M=M,
        item_count=len(items),
        cv=cv,
        fill_ratio=total_volume / bin_volume,
        mean_volume=mean_volume,
        mean_aspect_ratio=sum(aspect) / len(aspect),
        cube_ratio=cube_ratio,
        rod_ratio=rod_ratio,
        flat_ratio=flat_ratio,
        seed=seed,
    )


def _shuffle_sequence(items, shuffle_seed):
    pool = list(items)
    random.Random(shuffle_seed).shuffle(pool)
    return pool


def _replicate(distinct_sizes, M, shuffle_seed, bin_size, min_size,
               target_fill=1.0):
    distinct_sizes = _scale_to_fill(
        distinct_sizes, M, bin_size, min_size, target_fill
    )
    pool = [size for size in distinct_sizes for _ in range(M)]
    random.Random(shuffle_seed).shuffle(pool)
    return [Item(*size) for size in pool]


def _clip(dim, bin_size, min_size):
    return tuple(
        max(min_size, min(int(value), int(bin_size[index])))
        for index, value in enumerate(dim)
    )


def _scale_to_fill(distinct, M, bin_size, min_size, target_fill):
    """Scale item sides so that the total volume approaches M bins.

    ``target_fill`` is the desired total volume divided by
    ``M * bin_volume`` (1.0 reproduces the recursive-cut fill level).
    Integer rounding and the minimum-side clipping mean the realized
    fill ratio is reported in the metadata rather than assumed exact.
    """
    if not distinct or target_fill <= 0:
        return distinct
    bin_volume = bin_size[0] * bin_size[1] * bin_size[2]
    target_total = target_fill * M * bin_volume
    current_total = sum(l * w * h for l, w, h in distinct) * M
    if current_total <= 0:
        return distinct
    scale = (target_total / current_total) ** (1.0 / 3.0)
    return [
        _clip(
            tuple(int(round(value * scale)) for value in dim),
            bin_size,
            min_size,
        )
        for dim in distinct
    ]


def generate_recursive_cut(dataset, shuffle_seed):
    """Archived generator: identical to the original E1 datasets."""
    bin_size = tuple(dataset.get("bin_size", (100, 100, 100)))
    items = generate_packing_dataset(
        container_size=bin_size,
        min_size=int(dataset.get("min_size", 10)),
        n=int(dataset["n"]),
        M=int(dataset.get("M", 2)),
        max_dim_prob=float(dataset["max_dim_prob"]),
        seed_cut=int(dataset["seed_cut"]),
        seed_shuffle=int(shuffle_seed),
        export_excel=False,
        verbose=False,
    )
    metadata = _metadata(
        "recursive_cut",
        items,
        int(dataset["n"]),
        int(dataset.get("M", 2)),
        int(shuffle_seed),
        bin_size,
    )
    return items, metadata


def generate_uniform(dataset, shuffle_seed):
    bin_size = tuple(dataset.get("bin_size", (100, 100, 100)))
    n = int(dataset["n"])
    M = int(dataset.get("M", 2))
    min_size = int(dataset.get("min_size", 10))
    seed = int(dataset.get("seed_cut", 42))
    rng = np.random.default_rng(seed)

    distinct = []
    for _ in range(n):
        dim = tuple(
            int(rng.integers(min_size, bin_size[axis] + 1))
            for axis in range(3)
        )
        distinct.append(_clip(dim, bin_size, min_size))

    items = _replicate(
        distinct, M, shuffle_seed, bin_size, min_size,
        float(dataset.get("target_fill", 1.0)),
    )
    return items, _metadata(
        "uniform", items, n, M, shuffle_seed, bin_size
    )


def generate_lognormal(dataset, shuffle_seed):
    bin_size = tuple(dataset.get("bin_size", (100, 100, 100)))
    n = int(dataset["n"])
    M = int(dataset.get("M", 2))
    min_size = int(dataset.get("min_size", 10))
    sigma = float(dataset.get("sigma", 0.6))
    seed = int(dataset.get("seed_cut", 42))
    rng = np.random.default_rng(seed)

    distinct = []
    for _ in range(n):
        dim = []
        for axis in range(3):
            value = int(
                rng.lognormal(mean=math.log(bin_size[axis] / 3.0), sigma=sigma)
            )
            dim.append(value)
        distinct.append(_clip(tuple(dim), bin_size, min_size))

    items = _replicate(
        distinct, M, shuffle_seed, bin_size, min_size,
        float(dataset.get("target_fill", 1.0)),
    )
    return items, _metadata(
        "lognormal", items, n, M, shuffle_seed, bin_size
    )


def generate_bimodal(dataset, shuffle_seed):
    bin_size = tuple(dataset.get("bin_size", (100, 100, 100)))
    n = int(dataset["n"])
    M = int(dataset.get("M", 2))
    min_size = int(dataset.get("min_size", 10))
    small_prob = float(dataset.get("small_prob", 0.7))
    seed = int(dataset.get("seed_cut", 42))
    rng = np.random.default_rng(seed)
    smallest_container_side = min(bin_size)

    distinct = []
    for _ in range(n):
        if rng.random() < small_prob:
            low = min_size
            high = max(min_size, int(smallest_container_side * 0.3))
        else:
            low = max(min_size, int(smallest_container_side * 0.4))
            high = smallest_container_side
        dim = tuple(
            int(rng.integers(low, high + 1)) for _ in range(3)
        )
        distinct.append(_clip(dim, bin_size, min_size))

    items = _replicate(
        distinct, M, shuffle_seed, bin_size, min_size,
        float(dataset.get("target_fill", 1.0)),
    )
    return items, _metadata(
        "bimodal", items, n, M, shuffle_seed, bin_size
    )


def generate_aspect(dataset, shuffle_seed):
    bin_size = tuple(dataset.get("bin_size", (100, 100, 100)))
    n = int(dataset["n"])
    M = int(dataset.get("M", 2))
    min_size = int(dataset.get("min_size", 10))
    cube_prob = float(dataset.get("cube_prob", 0.34))
    rod_prob = float(dataset.get("rod_prob", 0.33))
    seed = int(dataset.get("seed_cut", 42))
    rng = np.random.default_rng(seed)
    smallest_container_side = min(bin_size)

    distinct = []
    for _ in range(n):
        kind = rng.choice(
            ["cube", "rod", "flat"],
            p=[cube_prob, rod_prob, max(0.0, 1.0 - cube_prob - rod_prob)],
        )
        if kind == "cube":
            base = int(
                rng.integers(min_size, max(min_size, smallest_container_side // 2))
            )
            dim = [base, base, base]
        elif kind == "rod":
            base = int(
                rng.integers(min_size, max(min_size, smallest_container_side // 4))
            )
            long_side = min(
                bin_size[0], base * int(rng.integers(3, 6))
            )
            dim = [long_side, base, base]
        else:
            base = int(
                rng.integers(min_size, max(min_size, smallest_container_side // 2))
            )
            thin = max(min_size, base // 4)
            dim = [base, base, thin]
        rng.shuffle(dim)
        distinct.append(_clip(tuple(dim), bin_size, min_size))

    items = _replicate(
        distinct, M, shuffle_seed, bin_size, min_size,
        float(dataset.get("target_fill", 1.0)),
    )
    return items, _metadata(
        "aspect_ratio", items, n, M, shuffle_seed, bin_size
    )


def generate_precut(dataset, shuffle_seed):
    """Load a pre-generated item set from a dataset JSON file.

    The JSON stores the 64 distinct sizes, M and the container size.
    Only the arrival order is randomized, so all permutations of a
    dataset share exactly the same item set.
    """
    with open(dataset["items_path"], "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    bin_size = tuple(dataset.get("bin_size", payload.get("container",
                                                        (100, 100, 100))))
    distinct = [tuple(int(value) for value in size)
                for size in payload["items"]]
    M = int(dataset.get("M", payload.get("M", 1)))
    n = int(dataset.get("n", payload.get("n", len(distinct))))
    pool = [size for size in distinct for _ in range(M)]
    random.Random(shuffle_seed).shuffle(pool)
    items = [Item(*size) for size in pool]
    return items, _metadata(
        "precut", items, n, M, int(shuffle_seed), bin_size
    )


GENERATORS = {
    "precut": generate_precut,
    "recursive_cut": generate_recursive_cut,
    "uniform": generate_uniform,
    "lognormal": generate_lognormal,
    "bimodal": generate_bimodal,
    "aspect_ratio": generate_aspect,
}


def generate(dataset, shuffle_seed):
    """Generate items and metadata for one dataset configuration."""
    generator = dataset.get("generator", "recursive_cut")
    if generator not in GENERATORS:
        raise ValueError(f"unknown generator: {generator}")
    return GENERATORS[generator](dataset, shuffle_seed)