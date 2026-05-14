# FedeCAGE-DT

FedeCAGE-DT is a reproducible benchmark implementation for causal-conformal digital-twin authorization in active distribution networks. The code evaluates whether a learned causal action-effect risk prescreener can reduce AC power-flow feasibility calls while keeping the final physics-based shield in the loop.

Repository URL: https://github.com/Devchandrasen/fedecage-dt

## Main Idea

The workflow has two stages:

1. Offline interventional labeling: every candidate battery action is evaluated with AC power flow for each feeder, scenario, and time state.
2. Online authorization: a causal action-effect model ranks candidate actions, split-conformal calibration filters high-risk candidates, and a top-k AC shield authorizes only actions that pass final AC feasibility.

The reported configuration uses five public pandapower feeder models, OPSD-derived time-series profiles, six operating and stress scenarios, five battery-dispatch actions, and three random seeds.

## Key Result

For the final 96-hour, five-feeder, six-scenario benchmark:

- Causal action-effect risk AUROC: `0.9484 +/- 0.0022`
- Causal conformal top-2 AC shield action rate: `0.5313`
- Exhaustive oracle AC shield action rate: `0.5407`
- Oracle safe-action retention: `98.25%`
- Physical violation rate: `0.0000`
- Mean AC checks/state: `1.8523` versus `5.0000` for exhaustive shielding
- AC-check reduction versus exhaustive shielding: `62.95%`
- AC-check reduction versus simple top-2 engineering screeners: `7.39%`

## Repository Layout

```text
phase_1_literature_gap_lock/       Gap analysis and literature matrix
phase_2_benchmark_design/          Benchmark protocol and scenario design
phase_3_method_design/             Method formulation and algorithm notes
phase_4_experiments/               Executable benchmark implementation
phase_4_experiments/outputs/       Final benchmark result artifacts
phase_5_manuscript/latex/          IEEEtran LaTeX source and figures
```

## Important Scripts

```text
phase_4_experiments/fedecage_smoke.py
phase_4_experiments/run_fedecage_sweep.py
phase_4_experiments/summarize_phase4_results.py
phase_4_experiments/evaluate_screening_baselines.py
phase_4_experiments/extended_breakdowns.py
```

## Quick Start

```bash
cd phase_4_experiments
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python fedecage_smoke.py --max-steps 12 --max-feeders 2 --epochs 2 --seed 7
```

On Windows PowerShell, activate the environment with:

```powershell
.\.venv\Scripts\Activate.ps1
```

## Reproducing the Final Sweep

```bash
cd phase_4_experiments
python run_fedecage_sweep.py \
  --tag hpc_phase4_final_topk_96x5_e6_s3 \
  --seeds 31 37 41 \
  --max-steps 96 \
  --max-feeders 5 \
  --epochs 6

python summarize_phase4_results.py \
  outputs/hpc_phase4_final_topk_96x5_e6_s3/hpc_phase4_final_topk_96x5_e6_s3_combined.csv \
  --output-dir outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts

python evaluate_screening_baselines.py \
  --max-steps 96 \
  --max-feeders 5 \
  --seed 31 \
  --output outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts/screening_baselines.csv

python extended_breakdowns.py \
  --max-steps 96 \
  --max-feeders 5 \
  --seed 31 \
  --output-dir outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts
```

## Manuscript Source

The LaTeX source is in `phase_5_manuscript/latex/`. Build with:

```bash
pdflatex -interaction=nonstopmode main.tex
bibtex main
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex
```

## Data Sources

The benchmark uses open datasets and models:

- Open Power System Data time-series package
- pandapower built-in feeder models
- Public distribution feeder test cases available through pandapower

No private measurements, keys, credentials, or authentication tokens are required by the repository.
