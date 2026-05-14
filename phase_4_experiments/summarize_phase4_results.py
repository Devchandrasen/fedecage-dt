from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd


POLICY_COLUMNS = [
    "action_rate",
    "abstention_rate",
    "physical_violation_rate",
    "violation_given_action",
    "mean_selected_risk",
    "mean_oracle_regret",
    "mean_ac_checks_per_state",
    "ac_check_fraction",
]

PREDICTION_COLUMNS = [
    "voltage_mae",
    "line_loading_rmse",
    "risk_mae",
    "risk_auroc",
    "rejection_rate",
    "false_safe_rate",
]


def _available(frame: pd.DataFrame, columns: list[str]) -> list[str]:
    return [column for column in columns if column in frame.columns]


def summarize(input_csv: Path, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    data = pd.read_csv(input_csv)

    prediction = data[data["metric_family"] == "prediction"].copy()
    policy = data[data["metric_family"] == "closed_loop_policy"].copy()
    scenario_prediction = data[data["metric_family"] == "scenario_prediction"].copy()
    scenario_policy = data[data["metric_family"] == "scenario_policy"].copy()
    threshold = data[data["metric_family"] == "threshold_sensitivity"].copy()
    runtime = data[data["metric_family"] == "runtime"].copy()

    if not prediction.empty:
        cols = _available(prediction, PREDICTION_COLUMNS)
        table = prediction.groupby("method")[cols].agg(["mean", "std"]).reset_index()
        table.columns = ["_".join(item).strip("_") if isinstance(item, tuple) else item for item in table.columns]
        table.to_csv(output_dir / "prediction_summary_table.csv", index=False)

    if not policy.empty:
        cols = _available(policy, POLICY_COLUMNS)
        table = policy.groupby("method")[cols].agg(["mean", "std"]).reset_index()
        table.columns = ["_".join(item).strip("_") if isinstance(item, tuple) else item for item in table.columns]
        table.to_csv(output_dir / "policy_summary_table.csv", index=False)

        plot_policy_bars(policy, output_dir / "policy_action_safety_bars.png")

    if not scenario_prediction.empty:
        cols = _available(scenario_prediction, PREDICTION_COLUMNS)
        table = scenario_prediction.groupby(["scenario", "method"])[cols].agg(["mean", "std"]).reset_index()
        table.columns = ["_".join(item).strip("_") if isinstance(item, tuple) else item for item in table.columns]
        table.to_csv(output_dir / "scenario_prediction_summary_table.csv", index=False)

    if not scenario_policy.empty:
        cols = _available(scenario_policy, POLICY_COLUMNS)
        table = scenario_policy.groupby(["scenario", "method"])[cols].agg(["mean", "std"]).reset_index()
        table.columns = ["_".join(item).strip("_") if isinstance(item, tuple) else item for item in table.columns]
        table.to_csv(output_dir / "scenario_policy_summary_table.csv", index=False)

    if not threshold.empty:
        cols = _available(threshold, POLICY_COLUMNS)
        table = threshold.groupby(["risk_threshold", "method"])[cols].agg(["mean", "std"]).reset_index()
        table.columns = ["_".join(item).strip("_") if isinstance(item, tuple) else item for item in table.columns]
        table.to_csv(output_dir / "threshold_sensitivity_summary_table.csv", index=False)
        plot_threshold_sensitivity(threshold, output_dir / "threshold_sensitivity.png")

    if not runtime.empty and "component_runtime_sec" in runtime.columns:
        table = runtime.groupby(["runtime_component", "method"])["component_runtime_sec"].agg(["mean", "std"]).reset_index()
        table.to_csv(output_dir / "runtime_summary_table.csv", index=False)


def plot_policy_bars(policy: pd.DataFrame, path: Path) -> None:
    summary = policy.groupby("method")[["action_rate", "physical_violation_rate", "abstention_rate"]].mean()
    preferred_order = [
        "oracle_ac_power_flow_shield",
        "price_threshold_unshielded",
        "price_threshold_ac_shield",
        "mlp_no_graph_unshielded",
        "mlp_no_graph_conformal",
        "mlp_no_graph_unshielded_ac_shield",
        "mlp_no_graph_conformal_ac_shield",
        "mlp_no_graph_conformal_ac_shield_top1",
        "mlp_no_graph_conformal_ac_shield_top2",
        "central_graph_unshielded",
        "central_graph_conformal",
        "central_graph_unshielded_ac_shield",
        "central_graph_conformal_ac_shield",
        "central_graph_conformal_ac_shield_top1",
        "central_graph_conformal_ac_shield_top2",
        "fedavg_graph_unshielded",
        "fedavg_graph_conformal",
        "fedavg_graph_unshielded_ac_shield",
        "fedavg_graph_conformal_ac_shield",
        "fedavg_graph_conformal_ac_shield_top1",
        "fedavg_graph_conformal_ac_shield_top2",
        "causal_action_effect_unshielded",
        "causal_action_effect_conformal",
        "causal_action_effect_unshielded_ac_shield",
        "causal_action_effect_conformal_ac_shield",
        "causal_action_effect_conformal_ac_shield_top1",
        "causal_action_effect_conformal_ac_shield_top2",
    ]
    methods = [method for method in preferred_order if method in summary.index]
    summary = summary.loc[methods]

    fig, ax = plt.subplots(figsize=(12, 5.8))
    x = range(len(summary))
    width = 0.26
    ax.bar([i - width for i in x], summary["action_rate"], width=width, label="Action rate", color="#2166ac")
    ax.bar(x, summary["physical_violation_rate"], width=width, label="Physical violation", color="#b2182b")
    ax.bar([i + width for i in x], summary["abstention_rate"], width=width, label="Abstention", color="#4d9221")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("Rate")
    ax.set_xticks(list(x))
    ax.set_xticklabels([label.replace("_", " ") for label in summary.index], rotation=35, ha="right")
    ax.grid(axis="y", alpha=0.25)
    ax.legend(ncol=3, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.12))
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def plot_threshold_sensitivity(threshold: pd.DataFrame, path: Path) -> None:
    methods = [
        "price_threshold_ac_shield",
        "causal_action_effect_conformal",
        "causal_action_effect_conformal_ac_shield",
        "causal_action_effect_conformal_ac_shield_top2",
        "central_graph_conformal_ac_shield",
        "fedavg_graph_conformal_ac_shield",
        "mlp_no_graph_conformal_ac_shield",
    ]
    filtered = threshold[threshold["method"].isin(methods)].copy()
    if filtered.empty:
        return
    summary = (
        filtered.groupby(["risk_threshold", "method"])[["action_rate", "physical_violation_rate"]]
        .mean()
        .reset_index()
        .sort_values("risk_threshold")
    )
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharex=True)
    for method in methods:
        frame = summary[summary["method"] == method]
        if frame.empty:
            continue
        label = method.replace("_", " ")
        axes[0].plot(frame["risk_threshold"], frame["action_rate"], marker="o", label=label)
        axes[1].plot(frame["risk_threshold"], frame["physical_violation_rate"], marker="o", label=label)
    axes[0].set_ylabel("Action rate")
    axes[1].set_ylabel("Physical violation rate")
    for ax in axes:
        ax.set_xlabel("Risk certificate threshold")
        ax.grid(alpha=0.25)
        ax.set_ylim(-0.02, 1.02)
    axes[0].legend(frameon=False, fontsize=8, loc="best")
    fig.tight_layout()
    fig.savefig(path, dpi=300)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize FedeCAGE-DT Phase 4 benchmark outputs.")
    parser.add_argument("input_csv", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs") / "phase4_summary")
    args = parser.parse_args()
    summarize(args.input_csv, args.output_dir)
    print(f"Saved summaries to {args.output_dir}")


if __name__ == "__main__":
    main()
