# Phase 4 Status

Date: 2026-05-12

## Completed

- Local experiment scaffold created.
- Multi-feeder pandapower sample generation implemented.
- Stress scenarios implemented.
- Plain-PyTorch graph model implemented.
- MLP baseline implemented.
- Centralized graph baseline implemented.
- FedAvg graph baseline implemented.
- Causal action-effect risk estimator implemented.
- Conformal risk certificate implemented.
- False-safe and rejection-rate metrics implemented.
- Local smoke run completed successfully.
- Closed-loop all-action policy benchmark implemented.
- AC power-flow safety shield baseline implemented.
- Multi-seed HPC sweep completed with direct SSH execution.
- Manuscript-style result summaries and policy figure generated.
- Price-threshold AC-shield baseline implemented.
- Scenario-wise, threshold-sensitivity, runtime, and AC-check efficiency tables generated.
- Causal conformal top-1/top-2 AC-shield policies implemented and evaluated.
- Final 96-hour, 5-feeder, 3-seed HPC top-k sweep completed.

## Not Yet Complete

- SimBench installation and large feeder selection.
- Optional larger-horizon benchmark beyond 96 hours.
- Optional SimBench-specific expansion.
- Graph/federated calibration improvement if we want graph models to act directly.

## Gate Decision

Proceed to Phase 5. The final HPC result is strong enough for Transactions-style manuscript preparation: causal action-effect risk prediction reaches 0.9484 mean AUROC, model-only and unshielded price-threshold policies violate physical constraints in roughly 46-48% of transferred states, and the causal conformal top-2 AC-shield policy achieves zero physical violations with 0.5313 action rate versus 0.5407 for exhaustive oracle/price-threshold AC shielding. Crucially, it uses only 1.8523 AC checks per state versus 5.0000 for exhaustive shielding, reducing candidate AC feasibility calls by about 63% while preserving 98.25% of the oracle safe action rate.
