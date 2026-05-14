# Phase 1 Gap Lock: FedeCAGE-DT

Date: 2026-05-12

## Proposed Title

**FedeCAGE-DT: Federated Causal-Graph Digital Twin for Transferable Resilient Control of Active Distribution Networks**

## Motivation

Smart-energy digital twins are moving from monitoring and forecasting toward operational control. Recent work has advanced graph neural control, digital-twin voltage control, federated anomaly detection, and causal failure analysis. However, these advances are still mostly separated. A high-impact contribution can be made by integrating them into one closed-loop, reproducible distribution-grid digital twin that learns across feeders, explains action-risk mechanisms, and certifies when control is safe.

## Evidence From Recent Literature

Recent causal grid work shows that causal inference can identify directed propagation relationships that differ from physical topology, but it focuses on transmission cascading-failure prediction rather than federated active distribution-control twins.

Recent graph neural distribution-grid work shows that GNNs can help solve dynamic reconfiguration using topology-aware message passing and physics-informed rounding, but it does not provide causal intervention evidence, privacy-preserving multi-feeder learning, conformal risk certification, or a full DT control loop.

Recent digital-twin voltage-control work demonstrates that DTs can improve computational and sampling efficiency on IEEE 123/34/13-bus systems, but the scope is voltage control rather than federated causal transfer across many feeder families and cyber-physical stress modes.

Recent federated smart-grid security reviews and FDIA studies show that FL is important for privacy-preserving attack detection, but most work remains detection-centered and does not jointly handle graph-topology transfer, causal decision explanation, and OPF/MPC safety shielding.

Benchmark resources now make a massive study feasible. SimBench provides benchmark grid models from low voltage to extra high voltage with full-year load, generation, and storage profiles. NREL PVDAQ provides public PV time-series and metadata. Pecan Street provides high-resolution residential/prosumer data. Grid2Op/L2RPN-style scenarios support power-grid control evaluation.

## Locked Research Gap

No recent work appears to jointly provide:

1. a federated multi-feeder digital twin,
2. topology-transferable graph learning,
3. causal action-risk graphs for counterfactual control explanation,
4. conformal risk certificates under distribution shift,
5. OPF/MPC safety-shielded closed-loop control,
6. massive validation across benchmark feeders, real time-series data, attacks, missing/delayed/noisy measurements, topology changes, DER stress, and external regions.

## Proposed Method

FedeCAGE-DT will use four coupled modules:

1. **Federated graph twin encoder**  
   Learns feeder-local graph embeddings without pooling raw measurements across sites.

2. **Physics-guided graph neural operator**  
   Predicts voltage, line loading, losses, and infeasibility risk under candidate actions and topology states.

3. **Causal action-risk graph**  
   Learns directed causal relationships among disturbances, measurements, control actions, voltage violations, line overloads, curtailment, and recovery. Supports counterfactual questions such as: What risk changes if battery dispatch or topology switching is applied?

4. **Conformal safety shield**  
   Produces finite-sample risk certificates and rejects or scales actions when uncertainty, OOD score, or physical feasibility risk is too high. Final action is checked by AC power flow, OPF, or MPC.

## Main Contributions

1. A federated causal-graph digital twin architecture for active distribution networks.
2. A topology-transferable physics-guided graph neural operator for fast control-risk estimation.
3. A causal intervention layer that explains action-risk pathways and counterfactual control effects.
4. A conformal risk certificate that flags out-of-distribution or high-risk states.
5. An OPF/MPC safety shield that prevents graph-model errors from becoming unsafe control actions.
6. A large benchmark suite across SimBench, IEEE feeders, OPSD profiles, PVDAQ solar data, Grid2Op-style topology actions, and optional Pecan Street prosumer data.

## Candidate High-Impact Claim

FedeCAGE-DT improves transferable smart-energy digital-twin control by combining federated graph learning, causal action-risk reasoning, conformal risk certification, and physical safety shielding. Compared with centralized GNNs, local-only models, non-causal graph twins, and OPF/MPC-only baselines, it is expected to reduce constraint violations and low-confidence control actions under topology shift, cyber-physical anomalies, and compound DER stress while preserving privacy and runtime feasibility.

## Experimental Scale Target

The experimental campaign should include:

- at least 20-50 feeder/topology cases,
- full-year or multi-season load/PV profiles where available,
- IEEE 13/33/34/123-bus and multiple SimBench LV/MV/HV cases,
- at least 10 scenario families,
- 10+ baselines and ablations,
- external topology transfer tests,
- federated client heterogeneity tests,
- communication-round and runtime analysis,
- statistical significance testing with confidence intervals.

## Phase 1 Decision

Proceed to Phase 2. The novelty gap is strong enough for a second Transactions-level research work if the benchmark and implementation are executed at the planned scale.

