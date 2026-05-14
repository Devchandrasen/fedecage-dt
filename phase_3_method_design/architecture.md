# FedeCAGE-DT Architecture

```mermaid
flowchart LR
    A["Feeder clients: SimBench / IEEE / CIGRE / Grid2Op"] --> B["Local twin-state builder"]
    B --> C["Physics-guided graph neural operator"]
    B --> D["Causal action-risk graph"]
    C --> E["Candidate risk predictions"]
    D --> F["Counterfactual action effects"]
    E --> G["Conformal risk certificate"]
    F --> G
    G --> H["OPF/MPC safety shield"]
    H --> I["Authorized action / scaled action / abstention"]
    C --> J["Local training update"]
    J --> K["Federated server"]
    K --> C
```

## Layer 1: Multi-Feeder Physical Layer

Contains feeder topology, load, PV, EV, storage, switching states, and control constraints.

## Layer 2: Local Twin-State Builder

Converts raw measurements and profiles into graph states:

- node features,
- edge features,
- topology matrix,
- DER state,
- measurement-quality state,
- candidate-action set.

## Layer 3: Physics-Guided Graph Neural Operator

Predicts post-action electrical states and physical risk.

## Layer 4: Causal Action-Risk Layer

Learns and explains directed relationships among disturbances, actions, and outcomes.

## Layer 5: Conformal Risk Layer

Calibrates risk under uncertainty and rejects out-of-distribution/high-risk actions.

## Layer 6: Safety-Shielded Control Layer

Combines learned policy, OPF/MPC, and AC power-flow feasibility.

## Layer 7: Federated Learning Layer

Aggregates client updates without pooling raw feeder measurements.

## Layer 8: Reporting Layer

Produces:

- safety table,
- cost table,
- causal explanation paths,
- runtime table,
- transfer/generalization table,
- client fairness table.

