# Reproducibility Guide

This guide describes how to regenerate the main FedeCAGE-DT benchmark results.

## Environment

The experiments were developed with Python 3.12. A CPU-only environment is sufficient for the reported benchmark, although the full sweep can take time because every feeder-state-action tuple is AC-labeled with pandapower.

```bash
cd phase_4_experiments
python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Windows PowerShell activation:

```powershell
cd phase_4_experiments
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Smoke Test

```bash
python fedecage_smoke.py --max-steps 12 --max-feeders 2 --epochs 2 --seed 7
```

Expected behavior: the script writes prediction, policy, scenario, threshold, and runtime CSV files under `phase_4_experiments/outputs/`.

## Final Benchmark Sweep

```bash
python run_fedecage_sweep.py \
  --tag hpc_phase4_final_topk_96x5_e6_s3 \
  --seeds 31 37 41 \
  --max-steps 96 \
  --max-feeders 5 \
  --epochs 6
```

## Summary Tables and Figures

```bash
python summarize_phase4_results.py \
  outputs/hpc_phase4_final_topk_96x5_e6_s3/hpc_phase4_final_topk_96x5_e6_s3_combined.csv \
  --output-dir outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts
```

## Classical Fast-Screening Baselines

```bash
python evaluate_screening_baselines.py \
  --max-steps 96 \
  --max-feeders 5 \
  --seed 31 \
  --output outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts/screening_baselines.csv
```

## Per-Feeder and Latency-Proxy Breakdowns

```bash
python extended_breakdowns.py \
  --max-steps 96 \
  --max-feeders 5 \
  --seed 31 \
  --output-dir outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts
```

## Main Reported Artifacts

The final reported results are stored in:

```text
phase_4_experiments/outputs/hpc_phase4_final_topk_96x5_e6_s3/
phase_4_experiments/outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts/
```

Important files:

```text
hpc_phase4_final_topk_96x5_e6_s3_combined.csv
summary_artifacts/prediction_summary_table.csv
summary_artifacts/policy_summary_table.csv
summary_artifacts/scenario_policy_summary_table.csv
summary_artifacts/threshold_sensitivity_summary_table.csv
summary_artifacts/runtime_summary_table.csv
summary_artifacts/screening_baselines.csv
summary_artifacts/per_feeder_policy_breakdown.csv
summary_artifacts/online_latency_proxy.csv
```

## Building the LaTeX Source

```bash
cd phase_5_manuscript/latex
pdflatex -interaction=nonstopmode main.tex
bibtex main
pdflatex -interaction=nonstopmode main.tex
pdflatex -interaction=nonstopmode main.tex
```
