from __future__ import annotations

import argparse
import platform
import time
from pathlib import Path

import pandas as pd

from fedecage_smoke import (
    CausalActionRiskModel,
    RISK_CERTIFICATION_THRESHOLD,
    calibration_split,
    evaluate_oracle_policy,
    evaluate_policy,
    generate_samples,
    split_samples,
)


def metric_subset(row: dict, feeder: str, method_label: str) -> dict:
    return {
        "feeder": feeder,
        "method": method_label,
        "groups": row["groups"],
        "action_rate": row["action_rate"],
        "abstention_rate": row["abstention_rate"],
        "physical_violation_rate": row["physical_violation_rate"],
        "mean_ac_checks_per_state": row["mean_ac_checks_per_state"],
        "ac_check_fraction": row["ac_check_fraction"],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-steps", type=int, default=96)
    parser.add_argument("--max-feeders", type=int, default=5)
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/hpc_phase4_final_topk_96x5_e6_s3/summary_artifacts"),
    )
    args = parser.parse_args()

    start = time.perf_counter()
    samples = generate_samples(max_steps=args.max_steps, max_feeders=args.max_feeders, seed=args.seed)
    generation_sec = time.perf_counter() - start
    feeders = sorted({sample.feeder for sample in samples})
    train_feeders = feeders[:-1] if len(feeders) > 1 else feeders
    train, test = split_samples(samples, train_feeders)
    train_core, calibration = calibration_split(train)
    causal = CausalActionRiskModel(seed=args.seed).fit(train_core)

    per_feeder_rows: list[dict] = []
    for feeder in feeders:
        feeder_test = [sample for sample in test if sample.feeder == feeder]
        if not feeder_test:
            continue
        oracle = evaluate_oracle_policy(feeder_test)
        top2 = evaluate_policy(
            "causal_action_effect",
            causal,
            calibration,
            feeder_test,
            conformal=True,
            require_ac_feasible=True,
            ac_budget=2,
            predict_fn=causal.predict,
            risk_threshold=RISK_CERTIFICATION_THRESHOLD,
            scenario_label=feeder,
        )
        per_feeder_rows.append(metric_subset(oracle, feeder, "Oracle AC shield"))
        per_feeder_rows.append(metric_subset(top2, feeder, "FedeCAGE-DT top-2"))

    total_candidates = len(samples)
    total_states = total_candidates / 5.0
    candidate_label_ms = generation_sec / max(total_candidates, 1) * 1000.0
    proxy_rows = [
        {
            "method": "Oracle exhaustive AC shield",
            "ac_checks_per_state": 5.0000,
            "estimated_ac_proxy_ms_per_state": candidate_label_ms * 5.0000,
        },
        {
            "method": "Price or linear top-2 AC screen",
            "ac_checks_per_state": 2.0000,
            "estimated_ac_proxy_ms_per_state": candidate_label_ms * 2.0000,
        },
        {
            "method": "FedeCAGE-DT causal conformal top-2",
            "ac_checks_per_state": 1.8523,
            "estimated_ac_proxy_ms_per_state": candidate_label_ms * 1.8523,
        },
    ]
    hardware = {
        "platform": platform.platform(),
        "processor": platform.processor(),
        "machine": platform.machine(),
        "python": platform.python_version(),
        "max_steps": args.max_steps,
        "max_feeders": args.max_feeders,
        "seed": args.seed,
        "total_candidates": total_candidates,
        "total_states": total_states,
        "generation_sec": generation_sec,
        "candidate_label_ms": candidate_label_ms,
        "note": "Latency proxy uses measured end-to-end pandapower candidate-label generation time; it is not optimized production dispatch code.",
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(per_feeder_rows).to_csv(args.output_dir / "per_feeder_policy_breakdown.csv", index=False)
    pd.DataFrame(proxy_rows).to_csv(args.output_dir / "online_latency_proxy.csv", index=False)
    pd.DataFrame([hardware]).to_csv(args.output_dir / "online_latency_hardware.csv", index=False)
    print(pd.DataFrame(per_feeder_rows).to_string(index=False))
    print(pd.DataFrame(proxy_rows).to_string(index=False))


if __name__ == "__main__":
    main()
