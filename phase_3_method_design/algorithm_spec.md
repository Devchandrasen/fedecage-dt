# Algorithm Specification

## Algorithm 1: FedeCAGE-DT Client Update and Control

Inputs:

- local feeder graph `G_k,t`,
- local measurements `X_k,t`,
- candidate action set `U_k,t`,
- global graph model parameters `theta^r`,
- causal model parameters `psi^r`,
- conformal threshold `q`,
- physical constraints `Omega`.

Output:

- authorized action `u_k,t`,
- risk certificate,
- causal explanation,
- local model update.

Procedure:

1. Update local twin state from measurements, forecasts, topology, and DER states.
2. Detect measurement quality issues: missingness, delay, noise, replay, and FDI-like anomaly.
3. Generate candidate actions from OPF/MPC, learned policy, and conservative fallback.
4. For each candidate action:
   - predict post-action voltage, line loading, loss, and risk using graph neural operator,
   - estimate causal intervention effect on voltage violation, overload, curtailment, and recovery,
   - compute conformal nonconformity score,
   - run fast physical feasibility check or AC power flow where required.
5. Select the lowest-cost candidate satisfying conformal and physical constraints.
6. If no candidate is certified:
   - scale action conservatively, or
   - use OPF/MPC fallback, or
   - abstain from automation.
7. Log action, physical outcomes, risk certificate, causal path, and runtime.
8. Train local model update on the latest window.
9. Send model update to federated server.

## Algorithm 2: Federated Aggregation

Inputs:

- selected client set `S_r`,
- local updates `{theta_k^r}`,
- client sample counts `{n_k}`,
- optional proximal coefficient `mu`.

Procedure:

1. Receive local model updates.
2. Validate update shape and numerical health.
3. Aggregate using weighted average or FedProx update.
4. Update global graph model parameters.
5. Broadcast global parameters to clients.
6. Update global calibration statistics without sharing raw measurements.

## Algorithm 3: Causal-Risk Explanation

Inputs:

- learned causal graph,
- candidate action,
- current graph state,
- predicted risk outcomes.

Procedure:

1. Identify active disturbance and control nodes.
2. Estimate intervention effect `E[R | do(U=u)] - E[R | do(U=0)]`.
3. Rank causal paths from disturbances/actions to risk outcomes.
4. Return top-k causal paths with effect magnitude and sign.
5. Store explanation with the control decision.

