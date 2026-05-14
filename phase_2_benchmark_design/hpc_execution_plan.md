# HPC Execution Plan

Date: 2026-05-12

## Purpose

Local execution is suitable for small smoke tests, code validation, and manuscript-table generation. HPC execution will be used for graph model training, federated multi-client runs, large scenario sweeps, repeated random seeds, and baseline comparisons.

## Security Rule

No private credentials, keys, or access tokens will be written into project files, scripts, Git repositories, result tables, or manuscripts. HPC connection details are treated as runtime-only information.

## Compute Stages

### Local Smoke Tests

Run locally:

- data loader tests,
- one feeder,
- one scenario,
- one random seed,
- short horizon,
- no large hyperparameter sweep.

### HPC Small Batch

Run on HPC:

- 5 feeders,
- 3 scenarios,
- 2 seeds,
- local-only, centralized, FedAvg, and full method.

Goal:

- validate environment,
- check job scripts,
- estimate runtime/memory.

### HPC Full Benchmark

Run on HPC:

- 20-50 feeders,
- 10+ scenario families,
- 5-10 random seeds,
- all baselines and ablations,
- topology-transfer and non-IID federated splits.

Expected outputs:

- per-step action logs,
- per-scenario summary tables,
- trained model checkpoints,
- calibration/risk tables,
- runtime/memory logs.

## Job Organization

Recommended job array dimensions:

- feeder family,
- scenario family,
- seed,
- baseline/method.

Suggested output layout:

```text
outputs/
  raw_runs/
    method=.../
      feeder=.../
        scenario=.../
          seed=.../
            metrics.csv
            actions.csv
            runtime.json
            config.json
  aggregate/
  figures/
```

## Reproducibility

Each run must save:

- git commit hash,
- Python version,
- package versions,
- random seed,
- dataset identifiers,
- feeder identifier,
- scenario parameters,
- model hyperparameters,
- runtime configuration.
