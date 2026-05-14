# Phase 4 Final HPC Result Summary

Date: 2026-05-13

## Run

```text
tag: hpc_phase4_final_topk_96x5_e6_s3
steps: 96 hourly states
feeders: 5 pandapower feeders
scenarios: 6
candidate actions per state: 5
seeds: 31, 37, 41
epochs: 6
total labeled action samples: 14400
```

Outputs:

```text
outputs/hpc_phase4_final_topk_96x5_e6_s3/
outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts/
```

## Main Prediction Result

| Model | Risk AUROC | Risk MAE | Voltage MAE | Line RMSE | False-safe | Rejection |
|---|---:|---:|---:|---:|---:|---:|
| Causal action-effect | 0.9484 | 0.1455 | 0.0563 | 0.5433 | 0.2445 | 0.4792 |
| Central graph | 0.8099 | 0.0539 | 0.0276 | 0.2193 | 0.0000 | 1.0000 |
| FedAvg graph | 0.7448 | 0.3010 | 0.0755 | 0.7843 | 0.0000 | 1.0000 |
| MLP no graph | 0.8066 | 0.0626 | 0.0301 | 0.2176 | 0.0000 | 1.0000 |

The causal action-effect model has the strongest infeasibility discrimination. The MLP and central graph models have lower regression error on some continuous labels, but their conformal risk certificates reject all actions at the selected operating threshold and therefore do not provide useful closed-loop authorization.

## Main Closed-Loop Result

| Policy | Action rate | Physical violation | AC checks/state | AC check fraction | Comment |
|---|---:|---:|---:|---:|---|
| Oracle AC power-flow shield | 0.5407 | 0.0000 | 5.0000 | 1.0000 | Exhaustive upper-bound shield |
| Price-threshold AC shield | 0.5407 | 0.0000 | 5.0000 | 1.0000 | Myopic price-rule baseline |
| Causal conformal + AC shield | 0.5313 | 0.0000 | 2.6042 | 0.5208 | Learned prescreen, full certified set |
| Causal conformal + top-1 AC shield | 0.5123 | 0.0000 | 0.9261 | 0.1852 | Aggressive prescreen |
| Causal conformal + top-2 AC shield | 0.5313 | 0.0000 | 1.8523 | 0.3705 | Best safety-efficiency point |
| Causal unshielded | 1.0000 | 0.4782 | 0.0000 | 0.0000 | Unsafe without shield |
| Price-threshold unshielded | 1.0000 | 0.4593 | 0.0000 | 0.0000 | Unsafe without shield |

The best final policy is `causal_action_effect_conformal_ac_shield_top2`. It achieves:

```text
safe action-rate retention vs oracle = 0.53125 / 0.54072 = 98.25%
AC-check reduction vs oracle = 1 - (1.85227 / 5.00000) = 62.95%
physical violation rate = 0.0000
```

## Scenario-Level Finding

The top-2 policy exactly matches oracle action rate in normal, high-PV, line-outage, and false-data-bias scenarios while using 20-40% of the AC checks. It abstains more conservatively in compound stress cases, which is acceptable because compound stress is the highest-risk condition and the policy keeps zero physical violations.

## Threshold Sensitivity

At risk thresholds 0.08, 0.10, and 0.15, causal conformal top-2 AC shield keeps zero physical violations and obtains action rates 0.5313, 0.5313, and 0.5341, respectively, while using only about 36-38% of candidate AC checks. This indicates the result is not a one-point threshold artifact.

## Gate Decision

Phase 4 is now strong enough to proceed to Phase 5 manuscript preparation.

The final experimental contribution is not merely that an AC shield can prevent unsafe actions; the important result is that the causal conformal digital-twin prescreener preserves nearly the same safe action rate as exhaustive AC-shielded oracle and price-threshold dispatch while reducing AC feasibility calls by about 63% and maintaining zero physical violations across the transfer benchmark.
