# Active Bins and Adaptive Weights for Online 3D Bin Packing

Code and experiment materials for the manuscript:

> **Active Bins and Adaptive Weights: A Two-Layer EMS Approach for Online 3D Bin Packing**  
> Weizuo Liu, Jingshuai Yang  
> School of Automobile, Chang'an University

The repository contains the EMS-based online 3D packing algorithms, the active bin strategy (ABS), the adaptive weight controller (AWC), experiment grids, selected experiment logs and results, and the final manuscript figures.

## Repository scope

Included:

- `src/bpp/`：EMS, EP and HM algorithms, feasibility and stability checks, metrics, dataset generators, simulation utilities.
- `scripts/`：experiment runner, statistical analysis, paper figure scripts, simulation scripts.
- `experiments/`：fixed-seed datasets, experiment grids, generators.
- `outputs/exps/`：selected JSONL logs and summary tables used for the manuscript.
- `tests/`：unit and golden tests.
- `paper/revision/final/`：English manuscript, figures and source data tables.

Not included:

- local virtual environments, caches and IDE files;
- the private PDF reference library;
- paper drafts, reviewer correspondence and figure source files such as PSD, Origin and Visio;
- large or superseded experiment archives.

## Setup

Python 3.10+ is recommended. From the repository root:

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

The CoppeliaSim client is only needed for the dynamic-stacking simulation. CoppeliaSim itself must be installed separately.

## Reproduce the main experiments

Run the base experiment grid:

```bash
python scripts/run_experiments.py --grid experiments/grids/x0_base.json
```

Run the K_max sensitivity experiment:

```bash
python scripts/run_experiments.py --grid experiments/grids/x3_kmax_large.json
```

Analyze paired results:

```bash
python scripts/analyze_results.py --input outputs/exps/x3_kmax_large.jsonl
```

Regenerate the K_max figure and the graphical abstract:

```bash
python scripts/make_kmax_figure.py
python scripts/make_graphical_abstract.py
```

## Experiment files

| File | Purpose |
|---|---|
| `experiments/grids/x0_base.json` | Base EMS experiment |
| `experiments/grids/x1a_abs.json` | ABS comparison |
| `experiments/grids/x1b_awc.json` | AWC comparison |
| `experiments/grids/x2_eta_m.json` | AWC learning-rate/window grid |
| `experiments/grids/x3_kmax.json` | K_max sensitivity, 128 items |
| `experiments/grids/x3_kmax_large.json` | K_max sensitivity, 640 items |
| `experiments/grids/x4_fixed_tuning.json` | Fixed-weight profiles |
| `experiments/grids/timing_x3_kmax_large.json` | Controlled timing run for Table 4/7 |
| `outputs/exps/main_summary.md` | Main-result summary |
| `outputs/exps/paired_stats.md` | Paired statistics |
| `outputs/exps/sensitivity_summary.md` | Sensitivity summary |
| `outputs/exps/simulation_summary.md` | Dynamic-stacking summary |

## Manuscript

- `paper/revision/final/manuscript_en.md`
- `paper/revision/final/manuscript_en.docx`
- `paper/revision/final/figures/`
- `paper/revision/final/data/benchmark_ablation.xlsx`
- `paper/revision/final/data/sensitivity_analysis.xlsx`

## Tests

```bash
pytest -q
```

## Citation

See `CITATION.cff`. If you use this code, please cite the manuscript above.

## License

No open-source license has been added yet. Please contact the authors before reusing the code beyond academic review.