#!/usr/bin/env bash
# Generic SLURM template for FedeCAGE-DT experiments.
# Edit partition/account/module lines for the target HPC environment.

#SBATCH --job-name=fedecage
#SBATCH --output=logs/fedecage_%A_%a.out
#SBATCH --error=logs/fedecage_%A_%a.err
#SBATCH --array=0-99
#SBATCH --time=12:00:00
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G

set -euo pipefail

mkdir -p logs

python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

SEEDS=(1 2 3 4 5)
FEEDER_GROUPS=(small medium large transfer)
SCENARIOS=(normal high_pv ev_peak line_outage fdi_load_bias compound)

SEED=${SEEDS[$((SLURM_ARRAY_TASK_ID % ${#SEEDS[@]}))]}
GROUP=${FEEDER_GROUPS[$(((SLURM_ARRAY_TASK_ID / ${#SEEDS[@]}) % ${#FEEDER_GROUPS[@]}))]}
SCENARIO=${SCENARIOS[$(((SLURM_ARRAY_TASK_ID / (${#SEEDS[@]} * ${#FEEDER_GROUPS[@]})) % ${#SCENARIOS[@]}))]}

python fedecage_smoke.py \
  --max-steps 168 \
  --max-feeders 5 \
  --epochs 20 \
  --seed "${SEED}"

