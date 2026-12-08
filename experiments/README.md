# Experiments

This directory contains the fixed-seed datasets and experiment grids used in the manuscript.

## Datasets

- Seven heterogeneity levels: \(p=0.05,0.20,0.35,0.50,0.65,0.80,0.95\).
- Fixed cutting seed 46; 64 blocks; \(M=2\), i.e. 128 items.
- Local cut ratio: \(N(0.5,\sigma_p)\) clipped to \([0.1,0.9]\), with
  \(\sigma_p=0.02+0.45(1-p)\).
- Each JSON file stores the 64 item sizes and the ten shuffle seeds used in the paper.

Regenerate the datasets:

```bash
python experiments/make_datasets.py
```

## Grids used in the paper

| Grid | Paper use |
|---|---|
| `grids/x0_base_all.json` | Base algorithm comparison, Table 4 |
| `grids/x1a_abs.json` | Single-bin versus ABS, Table 5 |
| `grids/x1b_awc.json` | Fixed weights versus AWC, Table 6 |
| `grids/x2_eta_m.json` | AWC learning-rate/window grid, Appendix A |
| `grids/x3_kmax_large.json` | K_max sensitivity, 640 items, Table 8 |
| `grids/x4_fixed_tuning.json` | Fixed-weight profiles, Appendix A |
| `grids/timing_x3_kmax_large.json` | Controlled timing run for Table 8 |

Run a grid:

```bash
python scripts/run_experiments.py --grid experiments/grids/x1a_abs.json
```

Analyze a result file:

```bash
python scripts/analyze_results.py \
    --input outputs/exps/x1a_abs.jsonl \
    --baseline EMSs-Full-K3 --metric ubc
```