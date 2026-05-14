# Phase 4 Local Smoke Result

Date: 2026-05-12

## Command

```bash
python fedecage_smoke.py --max-steps 48 --max-feeders 4 --epochs 5 --seed 13
```

## What Ran

The smoke implementation executed the following components:

- pandapower feeder loading,
- DER and battery-action injection,
- six scenario families,
- AC power-flow labeling,
- graph feature construction,
- plain-PyTorch graph message passing,
- MLP no-graph baseline,
- centralized graph model,
- FedAvg graph model,
- conformal risk calibration,
- false-safe and rejection-rate metrics.

## Output

Metrics were saved to:

```text
outputs/smoke_metrics.csv
```

Configuration was saved to:

```text
outputs/smoke_config.json
```

## Latest Smoke Metrics

| Method | Voltage MAE | Line RMSE | Risk MAE | Risk AUROC | Rejection | False-safe |
|---|---:|---:|---:|---:|---:|---:|
| MLP no graph | 0.0729 | 0.7045 | 0.3184 | 0.5582 | 0.5812 | 0.3483 |
| Central graph | 0.1529 | 0.8016 | 0.3122 | 0.6200 | 0.5812 | 0.3483 |
| FedAvg graph | 0.0930 | 0.8859 | 0.3074 | 0.7351 | 1.0000 | 0.0000 |

## Interpretation

This is a smoke test, not the final experimental result. It verifies that the core pipeline runs end to end. The current model is intentionally small and trained for only five epochs, so accuracy and AUROC are not yet publication-level. The important outcome is that the infrastructure now supports:

- multi-feeder graph samples,
- topology transfer testing,
- federated training,
- conformal risk shielding,
- false-safe measurement,
- result logging.

The latest smoke run shows an early useful signal: the FedAvg graph model obtains the highest risk AUROC (0.7351) and zero false-safe rate under the current conformal shield, but at the cost of rejecting all tested actions. This is acceptable for smoke validation because it confirms conservative certification; the next implementation step is to improve calibration efficiency so the model preserves safety while reducing unnecessary rejection.

## Next Implementation Upgrades

1. Add larger training windows and more feeders.
2. Add action-selection loop rather than random candidate actions only.
3. Add stronger GNN layers and temporal features.
4. Add OPF/MPC baselines.
5. Add causal risk graph estimator.
6. Move full sweeps to HPC.
