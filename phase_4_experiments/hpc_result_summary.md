# Phase 4 HPC Result Summary

Date: 2026-05-12

## Run

```text
tag: hpc_phase4_reuse_48x5_e4_s3
steps: 48 hourly states
feeders: 5 pandapower feeders
scenarios: 6
candidate actions per state: 5
seeds: 11, 13, 17
epochs: 4
total labeled action samples: 7200
```

Remote execution used direct SSH access to the HPC host. Outputs were retrieved locally under:

```text
outputs/hpc_phase4_reuse_48x5_e4_s3/
```

## Main Prediction Result

| Model | Risk AUROC | Risk MAE | Voltage MAE | Line RMSE | False-safe | Rejection |
|---|---:|---:|---:|---:|---:|---:|
| Causal action-effect | 0.8999 | 0.1387 | 0.0882 | 0.5018 | 0.0977 | 0.6519 |
| Central graph | 0.7123 | 0.1898 | 0.0679 | 0.4566 | 0.0000 | 1.0000 |
| FedAvg graph | 0.6653 | 0.2943 | 0.0673 | 0.8625 | 0.0000 | 1.0000 |
| MLP no graph | 0.7084 | 0.1943 | 0.0679 | 0.4761 | 0.0000 | 1.0000 |

The causal action-effect estimator gives the strongest risk discrimination in this run. The graph and MLP conformal predictors are safe but over-conservative, rejecting all actions under the current threshold.

## Main Closed-Loop Policy Result

| Policy | Action rate | Abstention | Physical violation | Violation given action | Mean selected risk | Mean oracle regret |
|---|---:|---:|---:|---:|---:|---:|
| Oracle AC power-flow shield | 0.5398 | 0.4602 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| Causal conformal | 0.6004 | 0.3996 | 0.1174 | 0.1912 | 0.0008 | 0.0000 |
| Causal conformal + AC shield | 0.5019 | 0.4981 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| Causal unshielded | 1.0000 | 0.0000 | 0.4792 | 0.4792 | 0.0367 | 0.0007 |
| Central graph unshielded | 1.0000 | 0.0000 | 0.4811 | 0.4811 | 0.0376 | 0.0016 |
| FedAvg graph unshielded | 1.0000 | 0.0000 | 0.4811 | 0.4811 | 0.0379 | 0.0020 |
| MLP unshielded | 1.0000 | 0.0000 | 0.4956 | 0.4956 | 0.0374 | 0.0015 |

## Interpretation

This run supports the core research direction:

- Model-only controllers are unsafe under feeder/scenario transfer, with physical violation rates near 48-50%.
- AC digital-twin shielding removes physical violations.
- The causal action-effect estimator is the only learned risk model in this run that retains a nonzero conformal action rate without AC shielding.
- The strongest safe policy is currently `causal_action_effect_conformal_ac_shield`, which reaches 93.0% of the oracle shield action rate while maintaining zero physical violations.

## Gate Assessment

The method now has a credible experimental signal, but Phase 4 should continue before manuscript writing. Required next improvements:

- increase horizon beyond 48 hours,
- add a stronger optimization baseline, such as AC-OPF or MPC dispatch,
- report scenario-wise breakdowns,
- add runtime overhead,
- run threshold sensitivity for the conformal certificate,
- improve graph/federated calibration so graph methods do not reject all actions.
