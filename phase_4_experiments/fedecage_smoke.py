from __future__ import annotations

import argparse
import copy
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Tuple

import networkx as nx
import numpy as np
import pandas as pd
import pandapower as pp
import pandapower.networks as pn
import torch
from sklearn.metrics import mean_absolute_error, mean_squared_error, roc_auc_score
from sklearn.ensemble import RandomForestRegressor


ROOT = Path(__file__).resolve().parents[2]
INPUT_PROFILE = ROOT / "phase_4_executable_research" / "data" / "processed" / "microgrid_opsd_de_lu_hourly.csv"
OUTPUT_DIR = Path(__file__).resolve().parent / "outputs"


SCENARIOS = ["normal", "high_pv", "ev_peak", "line_outage", "fdi_load_bias", "compound"]
ACTION_SET = np.array([-0.20, -0.10, 0.0, 0.10, 0.20], dtype=float)  # MW, positive is discharge
RISK_CERTIFICATION_THRESHOLD = 0.10
FULL_ACTION_RISK_THRESHOLD = 0.01
DEFAULT_VOLTAGE_FLOOR_PU = 0.90
BASELINE_VOLTAGE_TOLERANCE_PU = 0.005
LINE_LOADING_LIMIT_PERCENT = 100.0
LOW_PRICE_EUR_KWH = 0.044
HIGH_PRICE_EUR_KWH = 0.056
THRESHOLD_GRID = [0.01, 0.02, 0.05, 0.08, 0.10, 0.15]


@dataclass
class GraphSample:
    feeder: str
    scenario: str
    step: int
    action_mw: float
    x: np.ndarray
    adj: np.ndarray
    y: np.ndarray
    feasible: int
    load_kw: float
    renewable_kw: float
    price_eur_kwh: float


def ensure_dirs() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def load_profiles(max_steps: int) -> pd.DataFrame:
    if not INPUT_PROFILE.exists():
        raise FileNotFoundError(f"Expected processed OPSD profile at {INPUT_PROFILE}")
    df = pd.read_csv(INPUT_PROFILE, parse_dates=["timestamp"]).head(max_steps).copy()
    for col in ["load_kw", "renewable_kw", "price_eur_kwh"]:
        df[col] = df[col].interpolate(limit_direction="both")
    return df.reset_index(drop=True)


def feeder_builders() -> Dict[str, Callable[[], pp.pandapowerNet]]:
    return {
        "case33bw": pn.case33bw,
        "cigre_mv": pn.create_cigre_network_mv,
        "cigre_lv": pn.create_cigre_network_lv,
        "kerber_village": pn.create_kerber_dorfnetz,
        "kerber_suburban": pn.create_kerber_vorstadtnetz_kabel_1,
    }


def add_der_and_battery(net: pp.pandapowerNet) -> Tuple[int, List[int]]:
    load_buses = list(net.load.bus.astype(int).unique()) if len(net.load) else [int(net.bus.index[-1])]
    der_buses = load_buses[:: max(1, len(load_buses) // 4)][:4]
    for bus in der_buses:
        pp.create_sgen(net, bus, p_mw=0.0, q_mvar=0.0, name=f"pv_bus_{bus}")
    battery_bus = int(load_buses[-1])
    pp.create_sgen(net, battery_bus, p_mw=0.0, q_mvar=0.0, name="battery_discharge")
    return battery_bus, der_buses


def attach_feeder_limits(net: pp.pandapowerNet) -> None:
    try:
        pp.runpp(net, algorithm="nr", max_iteration=25, tolerance_mva=1e-6, init="auto", numba=False)
        base_min_v = float(net.res_bus.vm_pu.min())
    except Exception:
        base_min_v = DEFAULT_VOLTAGE_FLOOR_PU
    net["fedecage_limits"] = {
        "v_min_pu": max(DEFAULT_VOLTAGE_FLOOR_PU, base_min_v - BASELINE_VOLTAGE_TOLERANCE_PU),
        "line_loading_percent": LINE_LOADING_LIMIT_PERCENT,
    }


def graph_adjacency(net: pp.pandapowerNet) -> np.ndarray:
    n = len(net.bus)
    graph = nx.Graph()
    graph.add_nodes_from(range(n))
    bus_to_pos = {int(bus): i for i, bus in enumerate(net.bus.index)}
    if len(net.line):
        for row in net.line.itertuples():
            if bool(getattr(row, "in_service", True)):
                graph.add_edge(bus_to_pos[int(row.from_bus)], bus_to_pos[int(row.to_bus)])
    if len(net.trafo):
        for row in net.trafo.itertuples():
            if bool(getattr(row, "in_service", True)):
                graph.add_edge(bus_to_pos[int(row.hv_bus)], bus_to_pos[int(row.lv_bus)])
    adj = nx.to_numpy_array(graph, nodelist=list(range(n)), dtype=np.float32)
    adj = adj + np.eye(n, dtype=np.float32)
    degree = np.maximum(adj.sum(axis=1), 1.0)
    return (adj / degree[:, None]).astype(np.float32)


def apply_profile(
    net: pp.pandapowerNet,
    profile: pd.Series,
    scenario: str,
    step: int,
    action_mw: float,
    battery_bus: int,
) -> None:
    base_load = net.load["p_mw"].replace(0, np.nan).fillna(net.load["p_mw"].mean() if len(net.load) else 0.01)
    base_q = net.load["q_mvar"].copy() if "q_mvar" in net.load else 0.25 * base_load
    load_factor = float(profile.load_kw / 600.0)
    pv_factor = float(profile.renewable_kw / max(1.0, 400.0))
    if scenario == "high_pv":
        pv_factor *= 1.8
        load_factor *= 0.85
    elif scenario == "ev_peak":
        load_factor *= 1.45
    elif scenario == "fdi_load_bias":
        load_factor *= 1.30
    elif scenario == "compound":
        load_factor *= 1.55
        pv_factor *= 1.60
    net.load["p_mw"] = (base_load * load_factor).clip(lower=0.001)
    net.load["q_mvar"] = (base_q * load_factor).clip(lower=0.0)
    pv_indices = [idx for idx, row in net.sgen.iterrows() if "pv_bus" in str(row.get("name", ""))]
    if pv_indices:
        pv_each = max(pv_factor, 0.0) * float(net.load["p_mw"].sum()) * 0.30 / len(pv_indices)
        net.sgen.loc[pv_indices, "p_mw"] = pv_each
    batt_idx = net.sgen.index[net.sgen["name"].astype(str) == "battery_discharge"]
    if len(batt_idx):
        net.sgen.loc[batt_idx, "p_mw"] = max(action_mw, 0.0)
    if action_mw < 0:
        pp.create_load(net, battery_bus, p_mw=abs(action_mw), q_mvar=0.0, name="battery_charge")
    if scenario in {"line_outage", "compound"} and len(net.line):
        outage_idx = int(net.line.index[step % len(net.line)])
        net.line.at[outage_idx, "in_service"] = False


def extract_features(net: pp.pandapowerNet, action_mw: float, battery_bus: int) -> np.ndarray:
    bus_index = list(net.bus.index)
    pos = {int(bus): i for i, bus in enumerate(bus_index)}
    n = len(bus_index)
    x = np.zeros((n, 8), dtype=np.float32)
    x[:, 0] = np.arange(n, dtype=np.float32) / max(n - 1, 1)
    x[:, 1] = net.bus["vn_kv"].to_numpy(dtype=np.float32) / max(float(net.bus["vn_kv"].max()), 1.0)
    if len(net.load):
        for row in net.load.itertuples():
            x[pos[int(row.bus)], 2] += float(row.p_mw)
            x[pos[int(row.bus)], 3] += float(row.q_mvar)
    if len(net.sgen):
        for row in net.sgen.itertuples():
            x[pos[int(row.bus)], 4] += float(row.p_mw)
    if len(net.ext_grid):
        for row in net.ext_grid.itertuples():
            x[pos[int(row.bus)], 5] = 1.0
    x[pos[int(battery_bus)], 6] = action_mw
    x[:, 7] = action_mw
    scale = np.maximum(np.percentile(np.abs(x[:, 2:5]), 95), 1e-3)
    x[:, 2:5] /= scale
    x[:, 6] /= 0.20
    x[:, 7] /= 0.20
    return x


def run_powerflow_label(net: pp.pandapowerNet) -> Tuple[np.ndarray, int]:
    limits = net.get(
        "fedecage_limits",
        {"v_min_pu": DEFAULT_VOLTAGE_FLOOR_PU, "line_loading_percent": LINE_LOADING_LIMIT_PERCENT},
    )
    v_min_limit = float(limits["v_min_pu"])
    line_limit = float(limits["line_loading_percent"])
    try:
        pp.runpp(net, algorithm="nr", max_iteration=25, tolerance_mva=1e-6, init="auto", numba=False)
        min_v = float(net.res_bus.vm_pu.min())
        max_loading = float(net.res_line.loading_percent.max()) if len(net.line) else 0.0
        losses = float(net.res_line.pl_mw.sum()) if len(net.line) else 0.0
        if not np.isfinite(min_v) or not np.isfinite(max_loading) or not np.isfinite(losses):
            raise ValueError("non-finite load-flow result")
        feasible = int(min_v >= v_min_limit and max_loading <= line_limit)
    except Exception:
        min_v, max_loading, losses, feasible = 0.0, 200.0, 1.0, 0
    risk = max(0.0, v_min_limit - min_v) + max(0.0, max_loading - line_limit) / 100.0
    y = np.array([min_v, min(max_loading / 100.0, 2.0), min(losses, 1.0), min(risk, 1.0)], dtype=np.float32)
    return y, feasible


def generate_samples(max_steps: int, max_feeders: int, seed: int) -> List[GraphSample]:
    _ = np.random.default_rng(seed)
    profiles = load_profiles(max_steps)
    builders = list(feeder_builders().items())[:max_feeders]
    samples: List[GraphSample] = []
    for feeder_name, builder in builders:
        base = builder()
        battery_bus, _ = add_der_and_battery(base)
        attach_feeder_limits(base)
        for step, profile in profiles.iterrows():
            for scenario in SCENARIOS:
                for action in ACTION_SET:
                    action_mw = float(action)
                    net = copy.deepcopy(base)
                    apply_profile(net, profile, scenario, int(step), action_mw, battery_bus)
                    adj = graph_adjacency(net)
                    x = extract_features(net, action_mw, battery_bus)
                    y, feasible = run_powerflow_label(net)
                    samples.append(
                        GraphSample(
                            feeder_name,
                            scenario,
                            int(step),
                            action_mw,
                            x,
                            adj,
                            y,
                            feasible,
                            float(profile.load_kw),
                            float(profile.renewable_kw),
                            float(profile.price_eur_kwh),
                        )
                    )
    return samples


class GraphRiskNet(torch.nn.Module):
    def __init__(self, in_dim: int = 8, hidden: int = 64, layers: int = 3):
        super().__init__()
        self.input = torch.nn.Linear(in_dim, hidden)
        self.self_layers = torch.nn.ModuleList(torch.nn.Linear(hidden, hidden) for _ in range(layers))
        self.neigh_layers = torch.nn.ModuleList(torch.nn.Linear(hidden, hidden) for _ in range(layers))
        self.out = torch.nn.Sequential(
            torch.nn.Linear(hidden, hidden),
            torch.nn.ReLU(),
            torch.nn.Linear(hidden, 4),
        )

    def forward(self, x: torch.Tensor, adj: torch.Tensor) -> torch.Tensor:
        h = torch.relu(self.input(x))
        for self_layer, neigh_layer in zip(self.self_layers, self.neigh_layers):
            h = torch.relu(self_layer(h) + neigh_layer(adj @ h))
        pooled = h.mean(dim=0)
        return self.out(pooled)


class MlpRiskNet(torch.nn.Module):
    def __init__(self, in_dim: int = 8, hidden: int = 64):
        super().__init__()
        self.net = torch.nn.Sequential(
            torch.nn.Linear(in_dim, hidden),
            torch.nn.ReLU(),
            torch.nn.Linear(hidden, hidden),
            torch.nn.ReLU(),
            torch.nn.Linear(hidden, 4),
        )

    def forward(self, x: torch.Tensor, adj: torch.Tensor) -> torch.Tensor:
        return self.net(x.mean(dim=0))


def split_samples(samples: List[GraphSample], train_feeders: Iterable[str]) -> Tuple[List[GraphSample], List[GraphSample]]:
    train_names = set(train_feeders)
    train = [s for s in samples if s.feeder in train_names and s.step % 5 != 0]
    test = [s for s in samples if s.feeder not in train_names or s.step % 5 == 0]
    return train, test


def group_key(sample: GraphSample) -> Tuple[str, str, int]:
    return sample.feeder, sample.scenario, sample.step


def grouped_samples(samples: List[GraphSample]) -> Dict[Tuple[str, str, int], List[GraphSample]]:
    groups: Dict[Tuple[str, str, int], List[GraphSample]] = {}
    for sample in samples:
        groups.setdefault(group_key(sample), []).append(sample)
    for values in groups.values():
        values.sort(key=lambda item: item.action_mw)
    return groups


def calibration_split(train: List[GraphSample]) -> Tuple[List[GraphSample], List[GraphSample]]:
    groups = grouped_samples(train)
    calibration_keys = set(sorted(groups)[::5])
    calibration = [sample for key in calibration_keys for sample in groups[key]]
    train_core = [sample for key, values in groups.items() if key not in calibration_keys for sample in values]
    return train_core, calibration


def train_model(
    model: torch.nn.Module,
    samples: List[GraphSample],
    epochs: int,
    lr: float,
    seed: int,
) -> torch.nn.Module:
    torch.manual_seed(seed)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr, weight_decay=1e-4)
    loss_fn = torch.nn.SmoothL1Loss()
    for _ in range(epochs):
        np.random.shuffle(samples)
        for s in samples:
            x = torch.tensor(s.x, dtype=torch.float32)
            adj = torch.tensor(s.adj, dtype=torch.float32)
            y = torch.tensor(s.y, dtype=torch.float32)
            pred = model(x, adj)
            target_weight = torch.tensor([0.5, 0.5, 0.25, 3.0], dtype=torch.float32)
            weighted_error = torch.abs(pred - y) * target_weight
            risk_penalty = torch.relu(-pred[3]) + torch.relu(pred[3] - 1.0)
            loss = loss_fn(pred, y) + weighted_error.mean() + 0.05 * risk_penalty
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
    return model


def predict(model: torch.nn.Module, samples: List[GraphSample]) -> np.ndarray:
    preds = []
    model.eval()
    with torch.no_grad():
        for s in samples:
            preds.append(model(torch.tensor(s.x, dtype=torch.float32), torch.tensor(s.adj, dtype=torch.float32)).numpy())
    return np.vstack(preds)


def fedavg_train(samples: List[GraphSample], rounds: int, local_epochs: int, seed: int) -> torch.nn.Module:
    feeders = sorted({s.feeder for s in samples})
    global_model = GraphRiskNet()
    for r in range(rounds):
        state_acc = None
        total = 0
        for feeder in feeders:
            local_samples = [s for s in samples if s.feeder == feeder]
            local = GraphRiskNet()
            local.load_state_dict(global_model.state_dict())
            train_model(local, local_samples, local_epochs, lr=1e-3, seed=seed + r)
            weight = len(local_samples)
            total += weight
            local_state = local.state_dict()
            if state_acc is None:
                state_acc = {k: v.detach().clone() * weight for k, v in local_state.items()}
            else:
                for k in state_acc:
                    state_acc[k] += local_state[k].detach() * weight
        assert state_acc is not None
        global_model.load_state_dict({k: v / total for k, v in state_acc.items()})
    return global_model


def state_vector(sample: GraphSample, action_mw: float | None = None) -> np.ndarray:
    action = sample.action_mw if action_mw is None else action_mw
    scenario_flags = [1.0 if sample.scenario == scenario else 0.0 for scenario in SCENARIOS]
    edge_density = float((sample.adj > 0).sum()) / float(max(sample.adj.size, 1))
    return np.array(
        [
            sample.x.shape[0] / 100.0,
            edge_density,
            float(sample.x[:, 1].mean()),
            float(sample.x[:, 2].sum()),
            float(sample.x[:, 3].sum()),
            float(sample.x[:, 4].sum()),
            float(sample.x[:, 5].sum()),
            action / 0.20,
            sample.load_kw / 1000.0,
            sample.renewable_kw / 1000.0,
            sample.price_eur_kwh / 0.10,
            *scenario_flags,
        ],
        dtype=np.float32,
    )


class CausalActionRiskModel:
    def __init__(self, seed: int):
        self.base_model = RandomForestRegressor(
            n_estimators=120,
            min_samples_leaf=2,
            random_state=seed,
            n_jobs=-1,
        )
        self.effect_model = RandomForestRegressor(
            n_estimators=120,
            min_samples_leaf=2,
            random_state=seed + 1,
            n_jobs=-1,
        )

    def fit(self, samples: List[GraphSample]) -> "CausalActionRiskModel":
        groups = grouped_samples(samples)
        base_x = []
        base_y = []
        effect_x = []
        effect_y = []
        for candidates in groups.values():
            zero_sample = min(candidates, key=lambda item: abs(item.action_mw))
            zero_y = zero_sample.y
            base_x.append(state_vector(zero_sample, action_mw=0.0))
            base_y.append(zero_y)
            for sample in candidates:
                effect_x.append(state_vector(sample))
                effect_y.append(sample.y - zero_y)
        self.base_model.fit(np.vstack(base_x), np.vstack(base_y))
        self.effect_model.fit(np.vstack(effect_x), np.vstack(effect_y))
        return self

    def predict(self, samples: List[GraphSample]) -> np.ndarray:
        features = np.vstack([state_vector(sample) for sample in samples])
        base_features = np.vstack([state_vector(sample, action_mw=0.0) for sample in samples])
        pred = self.base_model.predict(base_features) + self.effect_model.predict(features)
        pred[:, 3] = np.clip(pred[:, 3], 0.0, 1.0)
        pred[:, 1] = np.clip(pred[:, 1], 0.0, 2.0)
        return pred.astype(np.float32)


def conformal_threshold(pred: np.ndarray, truth: np.ndarray, alpha: float = 0.10) -> float:
    scores = np.abs(pred[:, 3] - truth[:, 3])
    level = min(1.0, math.ceil((len(scores) + 1) * (1.0 - alpha)) / max(len(scores), 1))
    return float(np.quantile(scores, level, method="higher"))


def evaluate_with_predictor(
    name: str,
    predictor: Callable[[List[GraphSample]], np.ndarray],
    calibration: List[GraphSample],
    test: List[GraphSample],
    scenario_label: str = "all",
) -> Dict[str, float | str]:
    cal_pred = predictor(calibration)
    cal_true = np.vstack([s.y for s in calibration])
    q = conformal_threshold(cal_pred, cal_true)
    pred = predictor(test)
    true = np.vstack([s.y for s in test])
    feasible = np.array([s.feasible for s in test])
    pred_risk_upper = pred[:, 3] + q
    reject = pred_risk_upper > RISK_CERTIFICATION_THRESHOLD
    unsafe = feasible == 0
    try:
        auroc = roc_auc_score(unsafe.astype(int), pred_risk_upper)
    except ValueError:
        auroc = float("nan")
    certified_unsafe_rate = float(np.mean(unsafe & ~reject))
    return {
        "method": name,
        "metric_family": "prediction",
        "scenario": scenario_label,
        "voltage_mae": float(mean_absolute_error(true[:, 0], pred[:, 0])),
        "line_loading_rmse": float(math.sqrt(mean_squared_error(true[:, 1], pred[:, 1]))),
        "risk_mae": float(mean_absolute_error(true[:, 3], pred[:, 3])),
        "risk_auroc": auroc,
        "conformal_q90": q,
        "rejection_rate": float(np.mean(reject)),
        "false_safe_rate": certified_unsafe_rate,
        "n_test": len(test),
    }


def evaluate(name: str, model: torch.nn.Module, calibration: List[GraphSample], test: List[GraphSample]) -> Dict[str, float | str]:
    return evaluate_with_predictor(name, lambda batch: predict(model, batch), calibration, test)


def _mean_or_nan(values: List[float]) -> float:
    return float(np.mean(values)) if values else float("nan")


def evaluate_policy(
    method_name: str,
    model: object,
    calibration: List[GraphSample],
    test: List[GraphSample],
    *,
    conformal: bool,
    require_ac_feasible: bool = False,
    ac_budget: int | None = None,
    predict_fn: Callable[[List[GraphSample]], np.ndarray] | None = None,
    risk_threshold: float = RISK_CERTIFICATION_THRESHOLD,
    full_threshold: float = FULL_ACTION_RISK_THRESHOLD,
    action_penalty: float = 0.015,
    scenario_label: str = "all",
) -> Dict[str, float | str]:
    predictor = predict_fn if predict_fn is not None else lambda batch: predict(model, batch)  # type: ignore[arg-type]
    cal_pred = predictor(calibration)
    cal_true = np.vstack([s.y for s in calibration])
    q = conformal_threshold(cal_pred, cal_true)
    groups = grouped_samples(test)

    selected = 0
    violations = 0
    abstained = 0
    full_actions = 0
    cautious_actions = 0
    selected_risks: List[float] = []
    selected_regrets: List[float] = []
    selected_action_abs: List[float] = []
    ac_checks_total = 0
    candidate_total = 0

    for candidates in groups.values():
        pred = predictor(candidates)
        true_risk = np.array([float(candidate.y[3]) for candidate in candidates])
        feasible = np.array([candidate.feasible for candidate in candidates], dtype=bool)
        actions = np.array([candidate.action_mw for candidate in candidates], dtype=float)
        upper_risk = pred[:, 3] + (q if conformal else 0.0)
        score = upper_risk + action_penalty * np.abs(actions)
        eligible_before_ac = upper_risk <= risk_threshold if conformal else np.ones(len(candidates), dtype=bool)
        eligible = eligible_before_ac.copy()
        candidate_total += len(candidates)
        if require_ac_feasible:
            if ac_budget is None:
                checked = eligible_before_ac
            else:
                checked = np.zeros(len(candidates), dtype=bool)
                precheck_indices = np.where(eligible_before_ac)[0]
                ranked = precheck_indices[np.argsort(score[precheck_indices])]
                checked[ranked[:ac_budget]] = True
            ac_checks_total += int(np.sum(checked))
            eligible = checked & feasible

        if not np.any(eligible):
            abstained += 1
            continue

        candidate_indices = np.where(eligible)[0]
        choice = int(candidate_indices[np.argmin(score[candidate_indices])])
        oracle_eligible = feasible & (true_risk <= risk_threshold)
        oracle_best = float(np.min(true_risk[oracle_eligible])) if np.any(oracle_eligible) else float(np.min(true_risk))
        selected += 1
        violations += int(not feasible[choice])
        selected_risks.append(float(true_risk[choice]))
        selected_action_abs.append(float(abs(actions[choice])))
        selected_regrets.append(float(true_risk[choice] - oracle_best))
        if upper_risk[choice] <= full_threshold:
            full_actions += 1
        else:
            cautious_actions += 1

    group_count = len(groups)
    suffix_parts = []
    if conformal:
        suffix_parts.append("conformal")
    else:
        suffix_parts.append("unshielded")
    if require_ac_feasible:
        suffix_parts.append("ac_shield")
    if require_ac_feasible and ac_budget is not None:
        suffix_parts.append(f"top{ac_budget}")
    return {
        "method": f"{method_name}_{'_'.join(suffix_parts)}",
        "metric_family": "closed_loop_policy",
        "scenario": scenario_label,
        "risk_threshold": risk_threshold,
        "groups": group_count,
        "action_rate": selected / max(group_count, 1),
        "abstention_rate": abstained / max(group_count, 1),
        "full_action_rate": full_actions / max(group_count, 1),
        "cautious_action_rate": cautious_actions / max(group_count, 1),
        "physical_violation_rate": violations / max(group_count, 1),
        "violation_given_action": violations / max(selected, 1),
        "mean_selected_risk": _mean_or_nan(selected_risks),
        "mean_oracle_regret": _mean_or_nan(selected_regrets),
        "mean_abs_action_mw": _mean_or_nan(selected_action_abs),
        "mean_ac_checks_per_state": ac_checks_total / max(group_count, 1),
        "ac_check_fraction": ac_checks_total / max(candidate_total, 1),
        "conformal_q90": q if conformal else 0.0,
    }


def evaluate_oracle_policy(test: List[GraphSample], action_penalty: float = 0.015) -> Dict[str, float | str]:
    groups = grouped_samples(test)
    selected = 0
    violations = 0
    abstained = 0
    selected_risks: List[float] = []
    selected_action_abs: List[float] = []
    ac_checks_total = 0
    candidate_total = 0
    for candidates in groups.values():
        true_risk = np.array([float(candidate.y[3]) for candidate in candidates])
        feasible = np.array([candidate.feasible for candidate in candidates], dtype=bool)
        actions = np.array([candidate.action_mw for candidate in candidates], dtype=float)
        candidate_total += len(candidates)
        ac_checks_total += len(candidates)
        eligible = feasible & (true_risk <= RISK_CERTIFICATION_THRESHOLD)
        if not np.any(eligible):
            abstained += 1
            continue
        candidate_indices = np.where(eligible)[0]
        choice = int(candidate_indices[np.argmin(true_risk[candidate_indices] + action_penalty * np.abs(actions[candidate_indices]))])
        selected += 1
        violations += int(not feasible[choice])
        selected_risks.append(float(true_risk[choice]))
        selected_action_abs.append(float(abs(actions[choice])))
    group_count = len(groups)
    return {
        "method": "oracle_ac_power_flow_shield",
        "metric_family": "closed_loop_policy",
        "scenario": "all",
        "risk_threshold": RISK_CERTIFICATION_THRESHOLD,
        "groups": group_count,
        "action_rate": selected / max(group_count, 1),
        "abstention_rate": abstained / max(group_count, 1),
        "full_action_rate": selected / max(group_count, 1),
        "cautious_action_rate": 0.0,
        "physical_violation_rate": violations / max(group_count, 1),
        "violation_given_action": violations / max(selected, 1),
        "mean_selected_risk": _mean_or_nan(selected_risks),
        "mean_oracle_regret": 0.0,
        "mean_abs_action_mw": _mean_or_nan(selected_action_abs),
        "mean_ac_checks_per_state": ac_checks_total / max(group_count, 1),
        "ac_check_fraction": ac_checks_total / max(candidate_total, 1),
        "conformal_q90": 0.0,
    }


def price_target_action(price_eur_kwh: float) -> float:
    if price_eur_kwh >= HIGH_PRICE_EUR_KWH:
        return 0.20
    if price_eur_kwh <= LOW_PRICE_EUR_KWH:
        return -0.20
    return 0.0


def evaluate_price_threshold_policy(
    test: List[GraphSample],
    *,
    require_ac_feasible: bool,
    risk_threshold: float = RISK_CERTIFICATION_THRESHOLD,
    action_penalty: float = 0.015,
    scenario_label: str = "all",
) -> Dict[str, float | str]:
    groups = grouped_samples(test)
    selected = 0
    violations = 0
    abstained = 0
    selected_risks: List[float] = []
    selected_regrets: List[float] = []
    selected_action_abs: List[float] = []
    ac_checks_total = 0
    candidate_total = 0

    for candidates in groups.values():
        true_risk = np.array([float(candidate.y[3]) for candidate in candidates])
        feasible = np.array([candidate.feasible for candidate in candidates], dtype=bool)
        actions = np.array([candidate.action_mw for candidate in candidates], dtype=float)
        target = price_target_action(float(candidates[0].price_eur_kwh))
        candidate_total += len(candidates)
        eligible = np.ones(len(candidates), dtype=bool)
        if require_ac_feasible:
            ac_checks_total += len(candidates)
            eligible = feasible & (true_risk <= risk_threshold)
        if not np.any(eligible):
            abstained += 1
            continue
        candidate_indices = np.where(eligible)[0]
        objective = (actions - target) ** 2 + 0.10 * true_risk + action_penalty * np.abs(actions)
        choice = int(candidate_indices[np.argmin(objective[candidate_indices])])
        oracle_eligible = feasible & (true_risk <= risk_threshold)
        oracle_best = float(np.min(true_risk[oracle_eligible])) if np.any(oracle_eligible) else float(np.min(true_risk))
        selected += 1
        violations += int(not feasible[choice])
        selected_risks.append(float(true_risk[choice]))
        selected_regrets.append(float(true_risk[choice] - oracle_best))
        selected_action_abs.append(float(abs(actions[choice])))

    group_count = len(groups)
    return {
        "method": "price_threshold_ac_shield" if require_ac_feasible else "price_threshold_unshielded",
        "metric_family": "closed_loop_policy",
        "scenario": scenario_label,
        "risk_threshold": risk_threshold,
        "groups": group_count,
        "action_rate": selected / max(group_count, 1),
        "abstention_rate": abstained / max(group_count, 1),
        "full_action_rate": selected / max(group_count, 1),
        "cautious_action_rate": 0.0,
        "physical_violation_rate": violations / max(group_count, 1),
        "violation_given_action": violations / max(selected, 1),
        "mean_selected_risk": _mean_or_nan(selected_risks),
        "mean_oracle_regret": _mean_or_nan(selected_regrets),
        "mean_abs_action_mw": _mean_or_nan(selected_action_abs),
        "mean_ac_checks_per_state": ac_checks_total / max(group_count, 1),
        "ac_check_fraction": ac_checks_total / max(candidate_total, 1),
        "conformal_q90": 0.0,
    }


def model_spec_rows(
    model_specs: List[Tuple[str, object, Callable[[List[GraphSample]], np.ndarray] | None]],
    calibration: List[GraphSample],
    test: List[GraphSample],
    scenario_label: str,
) -> Tuple[List[Dict[str, float | str]], List[Dict[str, float | str]]]:
    prediction_rows: List[Dict[str, float | str]] = []
    policy_rows: List[Dict[str, float | str]] = []
    policy_rows.append({**evaluate_oracle_policy(test), "scenario": scenario_label})
    policy_rows.append(evaluate_price_threshold_policy(test, require_ac_feasible=False, scenario_label=scenario_label))
    policy_rows.append(evaluate_price_threshold_policy(test, require_ac_feasible=True, scenario_label=scenario_label))
    for name, model, predict_fn in model_specs:
        predictor = predict_fn if predict_fn is not None else lambda batch, model=model: predict(model, batch)  # type: ignore[arg-type]
        prediction_rows.append(evaluate_with_predictor(name, predictor, calibration, test, scenario_label=scenario_label))
        policy_rows.append(evaluate_policy(name, model, calibration, test, conformal=False, predict_fn=predict_fn, scenario_label=scenario_label))
        policy_rows.append(evaluate_policy(name, model, calibration, test, conformal=True, predict_fn=predict_fn, scenario_label=scenario_label))
        policy_rows.append(
            evaluate_policy(
                name,
                model,
                calibration,
                test,
                conformal=False,
                require_ac_feasible=True,
                predict_fn=predict_fn,
                scenario_label=scenario_label,
            )
        )
        policy_rows.append(
            evaluate_policy(
                name,
                model,
                calibration,
                test,
                conformal=True,
                require_ac_feasible=True,
                ac_budget=1,
                predict_fn=predict_fn,
                scenario_label=scenario_label,
            )
        )
        policy_rows.append(
            evaluate_policy(
                name,
                model,
                calibration,
                test,
                conformal=True,
                require_ac_feasible=True,
                ac_budget=2,
                predict_fn=predict_fn,
                scenario_label=scenario_label,
            )
        )
        policy_rows.append(
            evaluate_policy(
                name,
                model,
                calibration,
                test,
                conformal=True,
                require_ac_feasible=True,
                predict_fn=predict_fn,
                scenario_label=scenario_label,
            )
        )
    return prediction_rows, policy_rows


def threshold_sensitivity_rows(
    model_specs: List[Tuple[str, object, Callable[[List[GraphSample]], np.ndarray] | None]],
    calibration: List[GraphSample],
    test: List[GraphSample],
) -> List[Dict[str, float | str]]:
    rows: List[Dict[str, float | str]] = []
    for threshold in THRESHOLD_GRID:
        rows.append({**evaluate_price_threshold_policy(test, require_ac_feasible=True, risk_threshold=threshold), "metric_family": "threshold_sensitivity"})
        for name, model, predict_fn in model_specs:
            for require_ac in [False, True]:
                row = evaluate_policy(
                    name,
                    model,
                    calibration,
                    test,
                    conformal=True,
                    require_ac_feasible=require_ac,
                    predict_fn=predict_fn,
                    risk_threshold=threshold,
                )
                row["metric_family"] = "threshold_sensitivity"
                rows.append(row)
            row = evaluate_policy(
                name,
                model,
                calibration,
                test,
                conformal=True,
                require_ac_feasible=True,
                ac_budget=2,
                predict_fn=predict_fn,
                risk_threshold=threshold,
            )
            row["metric_family"] = "threshold_sensitivity"
            rows.append(row)
    return rows


def run_from_samples(samples: List[GraphSample], max_steps: int, max_feeders: int, epochs: int, seed: int) -> pd.DataFrame:
    start = time.perf_counter()
    runtime_rows: List[Dict[str, float | str]] = []
    feeders = sorted({s.feeder for s in samples})
    train_feeders = feeders[:-1] if len(feeders) > 1 else feeders
    train, test = split_samples(samples, train_feeders)
    train_core, calibration = calibration_split(train)

    tic = time.perf_counter()
    gnn = train_model(GraphRiskNet(), train_core, epochs=epochs, lr=1e-3, seed=seed)
    runtime_rows.append({"method": "central_graph", "metric_family": "runtime", "runtime_component": "train", "component_runtime_sec": time.perf_counter() - tic})
    tic = time.perf_counter()
    mlp = train_model(MlpRiskNet(), train_core, epochs=epochs, lr=1e-3, seed=seed)
    runtime_rows.append({"method": "mlp_no_graph", "metric_family": "runtime", "runtime_component": "train", "component_runtime_sec": time.perf_counter() - tic})
    tic = time.perf_counter()
    fed = fedavg_train(train_core, rounds=max(2, epochs), local_epochs=1, seed=seed)
    runtime_rows.append({"method": "fedavg_graph", "metric_family": "runtime", "runtime_component": "train", "component_runtime_sec": time.perf_counter() - tic})
    tic = time.perf_counter()
    causal = CausalActionRiskModel(seed=seed).fit(train_core)
    runtime_rows.append({"method": "causal_action_effect", "metric_family": "runtime", "runtime_component": "train", "component_runtime_sec": time.perf_counter() - tic})

    model_specs = [
        ("mlp_no_graph", mlp, None),
        ("central_graph", gnn, None),
        ("fedavg_graph", fed, None),
        ("causal_action_effect", causal, causal.predict),
    ]
    tic = time.perf_counter()
    prediction_rows, policy_rows = model_spec_rows(model_specs, calibration, test, scenario_label="all")
    runtime_rows.append({"method": "all_methods", "metric_family": "runtime", "runtime_component": "evaluation_all", "component_runtime_sec": time.perf_counter() - tic})

    scenario_prediction_rows: List[Dict[str, float | str]] = []
    scenario_policy_rows: List[Dict[str, float | str]] = []
    tic = time.perf_counter()
    for scenario in SCENARIOS:
        scenario_test = [sample for sample in test if sample.scenario == scenario]
        pred_rows, pol_rows = model_spec_rows(model_specs, calibration, scenario_test, scenario_label=scenario)
        for row in pred_rows:
            row["metric_family"] = "scenario_prediction"
        for row in pol_rows:
            row["metric_family"] = "scenario_policy"
        scenario_prediction_rows.extend(pred_rows)
        scenario_policy_rows.extend(pol_rows)
    runtime_rows.append({"method": "all_methods", "metric_family": "runtime", "runtime_component": "scenario_breakdown", "component_runtime_sec": time.perf_counter() - tic})

    tic = time.perf_counter()
    threshold_rows = threshold_sensitivity_rows(model_specs, calibration, test)
    runtime_rows.append({"method": "all_methods", "metric_family": "runtime", "runtime_component": "threshold_sensitivity", "component_runtime_sec": time.perf_counter() - tic})

    prediction_metrics = pd.DataFrame(prediction_rows)
    policy_metrics = pd.DataFrame(policy_rows)
    scenario_prediction_metrics = pd.DataFrame(scenario_prediction_rows)
    scenario_policy_metrics = pd.DataFrame(scenario_policy_rows)
    threshold_metrics = pd.DataFrame(threshold_rows)
    runtime_metrics = pd.DataFrame(runtime_rows)
    metrics = prediction_metrics.copy()
    metrics["max_steps"] = max_steps
    metrics["max_feeders"] = max_feeders
    metrics["n_samples"] = len(samples)
    metrics["n_train"] = len(train_core)
    metrics["n_calibration"] = len(calibration)
    metrics["train_feeders"] = ",".join(train_feeders)
    metrics["test_feeders"] = ",".join(sorted(set(s.feeder for s in test) - set(train_feeders)))
    metrics["runtime_sec"] = time.perf_counter() - start
    metrics.to_csv(OUTPUT_DIR / "smoke_metrics.csv", index=False)
    policy_metrics["max_steps"] = max_steps
    policy_metrics["max_feeders"] = max_feeders
    policy_metrics["n_samples"] = len(samples)
    policy_metrics["train_feeders"] = ",".join(train_feeders)
    policy_metrics["test_feeders"] = ",".join(sorted(set(s.feeder for s in test) - set(train_feeders)))
    policy_metrics["runtime_sec"] = time.perf_counter() - start
    policy_metrics.to_csv(OUTPUT_DIR / "policy_metrics.csv", index=False)
    scenario_prediction_metrics.to_csv(OUTPUT_DIR / "scenario_prediction_metrics.csv", index=False)
    scenario_policy_metrics.to_csv(OUTPUT_DIR / "scenario_policy_metrics.csv", index=False)
    threshold_metrics.to_csv(OUTPUT_DIR / "threshold_sensitivity_metrics.csv", index=False)
    runtime_metrics.to_csv(OUTPUT_DIR / "runtime_metrics.csv", index=False)
    with open(OUTPUT_DIR / "smoke_config.json", "w", encoding="utf-8") as f:
        json.dump(
            {
                "max_steps": max_steps,
                "max_feeders": max_feeders,
                "epochs": epochs,
                "seed": seed,
                "scenarios": SCENARIOS,
                "action_set_mw": ACTION_SET.tolist(),
                "risk_certification_threshold": RISK_CERTIFICATION_THRESHOLD,
                "full_action_risk_threshold": FULL_ACTION_RISK_THRESHOLD,
                "low_price_eur_kwh": LOW_PRICE_EUR_KWH,
                "high_price_eur_kwh": HIGH_PRICE_EUR_KWH,
                "threshold_grid": THRESHOLD_GRID,
                "feeders": feeders,
                "sample_design": "all candidate actions are evaluated for every feeder-scenario-time state",
            },
            f,
            indent=2,
        )
    combined = pd.concat(
        [
            prediction_metrics,
            policy_metrics,
            scenario_prediction_metrics,
            scenario_policy_metrics,
            threshold_metrics,
            runtime_metrics,
        ],
        ignore_index=True,
        sort=False,
    )
    combined["max_steps"] = max_steps
    combined["max_feeders"] = max_feeders
    combined["n_samples"] = len(samples)
    combined["train_feeders"] = ",".join(train_feeders)
    combined["test_feeders"] = ",".join(sorted(set(s.feeder for s in test) - set(train_feeders)))
    combined["runtime_sec"] = time.perf_counter() - start
    combined.to_csv(OUTPUT_DIR / "combined_metrics.csv", index=False)
    return combined


def run_smoke(max_steps: int, max_feeders: int, epochs: int, seed: int) -> pd.DataFrame:
    ensure_dirs()
    samples = generate_samples(max_steps=max_steps, max_feeders=max_feeders, seed=seed)
    return run_from_samples(samples, max_steps=max_steps, max_feeders=max_feeders, epochs=epochs, seed=seed)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run FedeCAGE-DT local smoke experiment.")
    parser.add_argument("--max-steps", type=int, default=24)
    parser.add_argument("--max-feeders", type=int, default=3)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    metrics = run_smoke(args.max_steps, args.max_feeders, args.epochs, args.seed)
    print(metrics.to_string(index=False))
    print(f"\nSaved: {OUTPUT_DIR / 'smoke_metrics.csv'}")


if __name__ == "__main__":
    main()
