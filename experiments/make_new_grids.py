"""Generate the experiment grids for the current dataset design.

Datasets are loaded from experiments/datasets/*.json through the
``precut`` generator, so every run uses exactly the saved item set and
only the arrival order changes with the shuffle seed.

Run from the repository root:

    python experiments/make_new_grids.py
"""

import glob
import json
import os

PS = [0.05, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95]
CUT_SEED = 46
SHUFFLES = list(range(1, 11))
OUT_DIR = "experiments/grids"
os.makedirs(OUT_DIR, exist_ok=True)


def dataset_entry(p, M=2):
    path = f"experiments/datasets/dataset_p{p:.2f}.json"
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    suffix = f"_M{M}" if M != 2 else ""
    return {
        "id": f"recut_p{p:.2f}_s{CUT_SEED}{suffix}",
        "generator": "precut",
        "items_path": path,
        "n": 64,
        "M": M,
        "seed_cut": CUT_SEED,
        "bin_size": [100, 100, 100],
    }


def ems_config(k=1, awc=False, abs_=False, weights=(0.5, 0.25, 0.25),
               eta=0.05, window=10):
    return {
        "max_active_bins": k,
        "use_awc": awc,
        "use_abs": abs_,
        "awc_init": list(weights),
        "awc_lr": eta,
        "awc_window": window,
        "enforce_ems_containment": True,
    }


def write_grid(name, datasets, algorithms, output):
    grid = {
        "datasets": datasets,
        "algorithms": algorithms,
        "shuffle_seeds": SHUFFLES,
        "output": output,
        "workers": 8,
    }
    path = os.path.join(OUT_DIR, name)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(grid, handle, indent=2)
    runs = len(datasets) * len(algorithms) * len(SHUFFLES)
    print(f"{name}: {runs} runs -> {path}")


ALL = [dataset_entry(p) for p in PS]
P50 = [dataset_entry(0.50)]
P50_LARGE = [dataset_entry(0.50, M=10)]

# X0: why EMS is used as the base algorithm (p=0.50 only).
write_grid(
    "x0_base.json",
    P50,
    [
        {"id": "EPs-K1", "name": "EP", "config": ems_config(1)},
        {"id": "HM-K1", "name": "HM", "config": ems_config(1)},
        {"id": "EMSs-K1", "name": "EMS", "config": ems_config(1)},
    ],
    "outputs/exps/x0_base.jsonl",
)

# X1a: ABS effect, single bin vs three active bins (both with AWC).
write_grid(
    "x1a_abs.json",
    ALL,
    [
        {"id": "EMSs-AWC-K1", "name": "EMS",
         "config": ems_config(1, awc=True, abs_=False)},
        {"id": "EMSs-Full-K3", "name": "EMS",
         "config": ems_config(3, awc=True, abs_=True)},
    ],
    "outputs/exps/x1a_abs.jsonl",
)

# X1b: AWC effect, best fixed weight vs AWC from the same weights.
BEST_FIXED = (0.4, 0.4, 0.2)  # selected by EBU/support in x4_fixed_tuning
write_grid(
    "x1b_awc.json",
    ALL,
    [
        {"id": "EMSs-Fixed-K3", "name": "EMS",
         "config": ems_config(3, awc=False, abs_=True,
                              weights=BEST_FIXED)},
        {"id": "EMSs-AWC-K3", "name": "EMS",
         "config": ems_config(3, awc=True, abs_=True,
                              weights=BEST_FIXED)},
    ],
    "outputs/exps/x1b_awc.jsonl",
)

# X2: eta x window pre-experiment on p=0.50.
etas = [0.01, 0.02, 0.05, 0.1, 0.2]
windows = [5, 10, 20, 30]
write_grid(
    "x2_eta_m.json",
    P50,
    [
        {"id": f"awc-eta{eta}-m{m}", "name": "EMS",
         "config": ems_config(3, awc=True, abs_=True, eta=eta,
                              window=m)}
        for eta in etas for m in windows
    ],
    "outputs/exps/x2_eta_m.jsonl",
)

# X3: K_max sensitivity, main text.
write_grid(
    "x3_kmax.json",
    P50,
    [
        {"id": f"EMSs-Full-K{k}", "name": "EMS",
         "config": ems_config(k, awc=True, abs_=True)}
        for k in range(1, 6)
    ],
    "outputs/exps/x3_kmax.jsonl",
)

# X3-large: K_max sensitivity on 640 items (M=10, p=0.50).
write_grid(
    "x3_kmax_large.json",
    P50_LARGE,
    [
        {"id": f"EMSs-Full-K{k}", "name": "EMS",
         "config": ems_config(k, awc=True, abs_=True)}
        for k in range(1, 6)
    ],
    "outputs/exps/x3_kmax_large.jsonl",
)

# X4: fixed-weight tuning on p=0.50, K=3 + ABS.
PRIORS = {
    "default": (0.50, 0.25, 0.25),
    "space": (0.60, 0.20, 0.20),
    "stability": (0.40, 0.40, 0.20),
    "interference": (0.40, 0.20, 0.40),
}
write_grid(
    "x4_fixed_tuning.json",
    P50,
    [
        {"id": f"fixed-{name}", "name": "EMS",
         "config": ems_config(3, awc=False, abs_=True, weights=weights)}
        for name, weights in PRIORS.items()
    ],
    "outputs/exps/x4_fixed_tuning.jsonl",
)

# Smoke test: one dataset, one shuffle, one algorithm.
smoke = {
    "datasets": P50,
    "algorithms": [
        {"id": "EMSs-K1", "name": "EMS", "config": ems_config(1)}
    ],
    "shuffle_seeds": [1],
    "output": "outputs/exps/smoke.jsonl",
    "workers": 1,
}
with open(os.path.join(OUT_DIR, "smoke.json"), "w",
          encoding="utf-8") as handle:
    json.dump(smoke, handle, indent=2)
print("smoke.json: 1 run")