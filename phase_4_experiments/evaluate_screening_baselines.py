from __future__ import annotations

import argparse
from pathlib import Path
from typing import Callable

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from fedecage_smoke import (
    ACTION_SET,
    HIGH_PRICE_EUR_KWH,
    LOW_PRICE_EUR_KWH,
    RISK_CERTIFICATION_THRESHOLD,
    generate_samples,
    grouped_samples,
    split_samples,
    state_vector,
)


def price_target(price_eur_kwh: float) -> float:
    if price_eur_kwh >= HIGH_PRICE_EUR_KWH:
        return 0.20
    if price_eur_kwh <= LOW_PRICE_EUR_KWH:
        return -0.20
    return 0.0


def evaluate_ranked_topk(
    test,
    ranker: Callable[[list], np.ndarray],
    method: str,
    k: int = 2,
    risk_threshold: float = RISK_CERTIFICATION_THRESHOLD,
) -> dict:
    groups = grouped_samples(test)
    selected = 0
    abstained = 0
    violations = 0
    ac_checks = 0
    candidate_total = 0
    selected_risk = []

    for candidates in groups.values():
        scores = ranker(candidates)
        true_risk = np.array([float(sample.y[3]) for sample in candidates])
        feasible = np.array([bool(sample.feasible) for sample in candidates])
        order = np.argsort(scores)
        checked = order[: min(k, len(order))]
        ac_checks += len(checked)
        candidate_total += len(candidates)
        eligible = [idx for idx in checked if feasible[idx] and true_risk[idx] <= risk_threshold]
        if not eligible:
            abstained += 1
            continue
        choice = eligible[0]
        selected += 1
        violations += int(not feasible[choice])
        selected_risk.append(float(true_risk[choice]))

    n = max(len(groups), 1)
    return {
        "method": method,
        "action_rate": selected / n,
        "abstention_rate": abstained / n,
        "physical_violation_rate": violations / n,
        "mean_selected_risk": float(np.mean(selected_risk)) if selected_risk else float("nan"),
        "mean_ac_checks_per_state": ac_checks / n,
        "ac_check_fraction": ac_checks / max(candidate_total, 1),
        "groups": len(groups),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max-steps", type=int, default=96)
    parser.add_argument("--max-feeders", type=int, default=5)
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--output", type=Path, default=Path("outputs/screening_baselines.csv"))
    args = parser.parse_args()

    samples = generate_samples(args.max_steps, args.max_feeders, args.seed)
    feeders = sorted(set(sample.feeder for sample in samples))
    train_feeders = feeders[:-1] if len(feeders) > 1 else feeders
    train, test = split_samples(samples, train_feeders)

    x_train = np.vstack([state_vector(sample) for sample in train])
    y_train = np.array([float(sample.y[3]) for sample in train])
    linear_risk = Ridge(alpha=1.0).fit(x_train, y_train)

    def price_threshold_ranker(candidates: list) -> np.ndarray:
        target = price_target(float(candidates[0].price_eur_kwh))
        actions = np.array([sample.action_mw for sample in candidates])
        return (actions - target) ** 2 + 0.015 * np.abs(actions)

    def zero_margin_ranker(candidates: list) -> np.ndarray:
        actions = np.array([sample.action_mw for sample in candidates])
        return np.abs(actions)

    def linear_sensitivity_ranker(candidates: list) -> np.ndarray:
        x = np.vstack([state_vector(sample) for sample in candidates])
        pred = np.clip(linear_risk.predict(x), 0.0, 1.0)
        actions = np.array([sample.action_mw for sample in candidates])
        return pred + 0.015 * np.abs(actions)

    rows = [
        evaluate_ranked_topk(test, price_threshold_ranker, "price_threshold_top2_ac_shield"),
        evaluate_ranked_topk(test, zero_margin_ranker, "zero_margin_top2_ac_shield"),
        evaluate_ranked_topk(test, linear_sensitivity_ranker, "linear_sensitivity_top2_ac_shield"),
    ]
    df = pd.DataFrame(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
