# Phase 4 Closed-Loop Metric Design

Date: 2026-05-12

## Purpose

The Phase 4 benchmark evaluates whether a learned digital-twin controller can select battery dispatch actions that remain physically admissible across unseen feeder/scenario states. The benchmark is deliberately split into prediction metrics and closed-loop policy metrics so the paper does not collapse forecasting quality, trust gating, and physical safety into one circular score.

## Candidate Actions

For each feeder, scenario, and hourly operating state, the benchmark evaluates the complete candidate set:

```text
[-0.20, -0.10, 0.00, 0.10, 0.20] MW
```

Positive values denote battery discharge and negative values denote charging. Every candidate action is injected into the pandapower network and labeled by AC load flow.

## Feeder-Relative Safety Limits

Several standard pandapower feeders start below 0.95 pu in their original benchmark state. To avoid declaring a feeder unsafe before any controller acts, each feeder receives a baseline-relative voltage limit:

```text
v_min_limit = max(0.90, baseline_min_voltage_pu - 0.005)
line_loading_limit = 100%
```

The baseline is computed after adding zero-output DER and battery elements. An action is physically feasible when:

```text
min_bus_voltage >= v_min_limit
max_line_loading <= 100%
```

The continuous risk label is:

```text
risk = max(0, v_min_limit - min_bus_voltage)
     + max(0, max_line_loading - 100) / 100
```

## Prediction Metrics

Each learned model is evaluated on:

- voltage MAE,
- line-loading RMSE,
- risk MAE,
- risk AUROC for physical infeasibility,
- conformal q90 calibration residual,
- rejection rate under the risk certificate,
- false-safe rate under the risk certificate.

## Closed-Loop Policy Metrics

For each feeder-scenario-time group, the policy ranks candidate actions and either acts or abstains. The reported metrics are:

- action rate,
- abstention rate,
- full-action rate,
- cautious-action rate,
- physical violation rate,
- violation rate conditional on action,
- mean selected risk,
- mean regret relative to the best AC-feasible candidate,
- mean absolute battery action.

## Compared Policy Families

The benchmark reports the following controller families:

- `*_unshielded`: model-ranked action with no conformal or AC feasibility shield.
- `*_conformal`: model-ranked action gated by conformal risk certificate.
- `*_unshielded_ac_shield`: model-ranked action filtered by AC power-flow feasibility.
- `*_conformal_ac_shield`: model-ranked action filtered by both conformal risk and AC feasibility.
- `oracle_ac_power_flow_shield`: upper-bound action selector that ranks candidates using AC labels.

The AC shield is included because the target contribution is a digital-twin decision layer, not a blind model-only controller. Reporting unshielded and shielded variants separately makes the contribution auditable.

## Learned Risk Models

The executable benchmark currently includes four model families:

- `mlp_no_graph`: non-graph neural baseline using pooled node features.
- `central_graph`: centralized graph message-passing model.
- `fedavg_graph`: federated graph model trained by feeder-level FedAvg.
- `causal_action_effect`: causal action-effect model that decomposes risk into a zero-action state baseline plus an action-effect term learned from all candidate actions within the same feeder-scenario-time state.

The causal decomposition is included to make action ranking less dependent on spurious state correlations. Since all candidate actions are evaluated for each state, the estimator can learn how changing only the battery action changes voltage, loading, losses, and risk.

## Risk Certificate

The current certificate uses split conformal calibration on the action-risk output:

```text
upper_risk = predicted_risk + q90
```

An action is conformally eligible at the default operating point when:

```text
upper_risk <= 0.10
```

Actions with `upper_risk <= 0.01` are counted as full actions. Other certified actions are counted as cautious actions.

## AC Simulation-Call Accounting

Policies that use an AC shield are also evaluated by the number of candidate power-flow checks they require:

- Oracle and price-threshold AC shield evaluate all five candidate actions per state.
- Unshielded learned policies evaluate no AC checks.
- Causal conformal plus AC shield first filters candidates by the conformal risk certificate and only sends certified candidates to the AC shield.
- Top-k causal conformal AC-shield variants rank certified candidates by predicted upper risk and check only the best one or two candidates before abstaining.

The reported metrics are:

```text
mean_ac_checks_per_state
ac_check_fraction = checks used / (states x candidate_actions)
```

This separates physical safety from computational efficiency. A useful learned digital-twin policy should approach the oracle shield action rate with fewer AC simulation calls.
