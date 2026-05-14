# Phase 2 Decision Gate

Date: 2026-05-12

## Decision

Proceed to Phase 3.

## Reason

The benchmark design is sufficiently broad for a high-impact contribution:

- multiple grid topologies,
- real public time-series enrichment,
- federated client heterogeneity,
- cyber-physical stress scenarios,
- strong control and graph-learning baselines,
- closed-loop safety metrics,
- conformal calibration and runtime evaluation,
- statistical testing.

## Risks

1. SimBench setup may require dependency work on the local machine or HPC.
2. IEEE 13/34/123-bus feeders may require conversion if not directly available in pandapower.
3. Pecan Street access may be optional because it is access-controlled.
4. Full GNN/federated experiments may be compute-heavy and should be moved to HPC after smoke tests.

## Mitigation

- Use SimBench and pandapower-compatible networks as the primary reproducible benchmark.
- Treat Pecan Street as optional external validation.
- Build small local smoke tests before HPC job arrays.
- Save every run configuration and seed.

