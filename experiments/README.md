# Experiments: current design

## Layout

```
experiments/
  datasets/          # 7 fixed-seed datasets (p = 0.05..0.95), 64 items, M = 2
  make_datasets.py   # regenerate the 7 datasets
  grids/             # new experiment grids (X0, X1a, X1b, sensitivity)
    archive/         # old grids (E1-E5), kept for reference only
  results/           # optional location for new results
  archive/           # old grid-generation scripts and the old README

scripts/
  run_experiments.py # parallel, resumable JSONL driver
  analyze_results.py # instance-level Wilcoxon / Holm / bootstrap CI
  simulation/        # CoppeliaSim validation scripts (pending license)

outputs/
  exps/              # new results (JSONL + summary CSVs)
  archive/           # old results and data:
                     #   exps_old/, experiment_data_old/,
                     #   package_old/, runs_old/, reference/
```

## Dataset design

- Seven heterogeneity levels: p = 0.05, 0.20, 0.35, 0.50, 0.65, 0.80, 0.95.
- Fixed cutting seed 46 for every level; n = 64; M = 2 (128 items).
- Local cut ratio: N(0.5, sigma_p) clipped to [0.1, 0.9],
  sigma_p = 0.02 + 0.45(1 - p).
- Each dataset JSON stores the 64 item sizes, 10 shuffle seeds and
  CV_v / CV_s / CV_AR / AR_mean.

## Commands

```bash
# Regenerate the 7 datasets
venv/Scripts/python.exe experiments/make_datasets.py

# Run a grid (resumable)
venv/Scripts/python.exe scripts/run_experiments.py \
    --grid experiments/grids/x1a_abs.json

# Analyse one JSONL
venv/Scripts/python.exe scripts/analyze_results.py \
    --input outputs/exps/x1a_abs.jsonl \
    --baseline EMSs-Full-K3 --metric ubc
```

## Archive rule

Anything under `archive/` is from the old design (fixed ratio_std = 0.3,
5 CV levels, 10 cutting seeds) and must not be mixed with the new
results in the paper.