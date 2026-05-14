# Phase 2 Benchmark and Experimental Protocol

Date: 2026-05-12

## Benchmark Goal

The benchmark must test whether FedeCAGE-DT generalizes across feeder topology, client heterogeneity, data distribution shift, cyber-physical anomalies, and control stress. The evaluation is designed for a Transactions-style contribution, so it must compare against strong control, graph-learning, federated-learning, and safety-shield baselines.

## Benchmark Tiers

### Tier A: Primary Grid Benchmark

Use SimBench distribution-network cases as the primary benchmark because they provide electrical grid models and full-year load, generation, and storage profiles. Select a broad set of low-voltage, medium-voltage, rural, urban, and mixed cases.

Target:

- 20-50 SimBench feeder/topology cases.
- 8760 hourly profile points per case where available.
- Both client-local and cross-client federated splits.

### Tier B: Standard Feeder Validation

Use standard distribution feeders available through pandapower/open grid tooling:

- IEEE 33-bus or Baran-Wu case if available.
- CIGRE medium-voltage network.
- CIGRE low-voltage network.
- Additional pandapower benchmark cases where compatible.

Purpose:

- provide familiar benchmark comparison,
- test topology transfer outside SimBench,
- support easy reproduction.

### Tier C: Real Time-Series Enrichment

Use real public time-series to create realistic demand and renewable traces:

- OPSD regional load, wind, solar, and price profiles,
- NREL PVDAQ PV output and weather-aligned PV profiles,
- optional Pecan Street residential/prosumer traces if access is available.

Purpose:

- test real temporal variability,
- create realistic PV ramps and prosumer profiles,
- avoid purely synthetic demand/generation.

### Tier D: Control Benchmark

Use Grid2Op/L2RPN-style topology-control scenarios where practical.

Purpose:

- evaluate action factorization and topology control,
- compare with RL/control baselines,
- test action-space scalability.

## Federated Setup

Each feeder or region is treated as a federated client. A client owns:

- topology graph,
- local load/PV/storage profiles,
- local anomaly/stress scenarios,
- local training data,
- local validation data.

The server receives model updates only. Raw time-series and local graph states are not pooled.

Federated splits:

1. IID-like clients: similar profile/weather distributions.
2. Non-IID clients: urban/rural, high-PV/low-PV, high-EV/low-EV, residential/commercial.
3. Leave-feeder-family-out: train on some feeder families and test on unseen family.
4. Leave-topology-out: train on feeder topologies and evaluate on unseen topology.
5. Leave-region-out: train on one region/profile source and test on another.

## Scenario Families

1. Normal operation.
2. High PV reverse-power-flow stress.
3. EV charging evening peak.
4. Load spike.
5. Renewable ramp-down.
6. Line outage N-1.
7. Switch/topology reconfiguration.
8. Missing measurements.
9. Delayed/replayed measurements.
10. Additive noisy sensors.
11. False-data injection on load/PV/voltage.
12. Coordinated multi-sensor FDI.
13. Compound event: PV ramp + line outage + delayed sensors.
14. OOD season/region/topology shift.

## Baselines

### Control Baselines

- AC power-flow feasibility check only.
- AC OPF.
- Robust OPF.
- Chance-constrained OPF.
- MPC with forecast horizon.
- Rule-based voltage/DER control.

### Learning Baselines

- MLP surrogate.
- LSTM/Temporal CNN forecast plus OPF.
- Transformer forecast plus OPF.
- GCN/GAT power-flow surrogate.
- Physics-informed GNN.
- Graph neural operator without causal module.

### Federated Baselines

- Local-only model per feeder.
- Centralized pooled model.
- FedAvg GNN.
- FedProx GNN.
- Federated anomaly detector only.

### Proposed/Ablation Variants

- Full FedeCAGE-DT.
- Without causal graph.
- Without federated learning.
- Without conformal risk certificate.
- Without physics-guided loss.
- Without OPF/MPC shield.
- Without topology-transfer encoder.

## Metrics

### Prediction and Surrogate Accuracy

- voltage MAE/RMSE,
- line-loading MAE/RMSE,
- active/reactive power-flow error,
- loss prediction error,
- infeasibility classification F1.

### Control and Safety

- voltage violation rate,
- line overload rate,
- load-flow non-convergence rate,
- action infeasibility rate,
- energy cost,
- curtailment,
- loss reduction,
- recovery time after disturbance,
- regret versus OPF oracle.

### Trust/Risk

- conformal coverage,
- risk-set size/width,
- OOD detection AUROC,
- high-risk action rejection precision,
- false-safe action rate.

### Federated Learning

- communication rounds,
- bytes transferred,
- convergence rate,
- client fairness,
- performance gap versus centralized pooled training,
- robustness to non-IID clients.

### Causal Explanation

- intervention-effect accuracy against simulated counterfactuals,
- causal-edge stability across seeds,
- top-k causal risk-path precision,
- explanation fidelity under attacks and outages.

### Runtime

- surrogate inference time,
- OPF/MPC solve time,
- shielded action time,
- full closed-loop step time,
- HPC training time.

## Statistical Protocol

- paired comparisons over feeder-scenario-window triples,
- Holm-corrected p-values across baselines,
- bootstrap confidence intervals,
- effect sizes,
- leave-topology-out and leave-region-out summary tables,
- stress-level sensitivity curves.

## Output Tables and Figures

1. Literature comparison table.
2. Dataset/benchmark table.
3. Method architecture figure.
4. Mathematical algorithm table.
5. Main performance table across all baselines.
6. Cross-topology transfer table.
7. Federated non-IID client table.
8. Safety and constraint-violation table.
9. Causal explanation case-study figure.
10. Conformal risk calibration plot.
11. Runtime and scalability plot.
12. Ablation table.

