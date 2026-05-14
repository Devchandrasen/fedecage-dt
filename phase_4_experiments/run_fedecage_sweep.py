from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import List

import pandas as pd

from fedecage_smoke import OUTPUT_DIR, generate_samples, run_from_samples


def parse_seeds(raw: str) -> List[int]:
    return [int(item.strip()) for item in raw.split(",") if item.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description="Run a multi-seed FedeCAGE-DT benchmark sweep.")
    parser.add_argument("--max-steps", type=int, default=48)
    parser.add_argument("--max-feeders", type=int, default=5)
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--seeds", type=str, default="11,13,17")
    parser.add_argument("--tag", type=str, default="phase4_sweep")
    args = parser.parse_args()

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    seeds = parse_seeds(args.seeds)
    run_started = time.strftime("%Y%m%d_%H%M%S")
    rows = []
    print(
        f"[sweep] generating shared labels steps={args.max_steps} feeders={args.max_feeders}",
        flush=True,
    )
    samples = generate_samples(args.max_steps, args.max_feeders, seeds[0] if seeds else 0)

    for seed in seeds:
        print(f"[sweep] seed={seed} steps={args.max_steps} feeders={args.max_feeders} epochs={args.epochs}", flush=True)
        metrics = run_from_samples(samples, args.max_steps, args.max_feeders, args.epochs, seed)
        metrics["seed"] = seed
        metrics["sweep_tag"] = args.tag
        rows.append(metrics)
        metrics.to_csv(OUTPUT_DIR / f"{args.tag}_seed_{seed}.csv", index=False)

    combined = pd.concat(rows, ignore_index=True, sort=False)
    combined_path = OUTPUT_DIR / f"{args.tag}_combined.csv"
    summary_path = OUTPUT_DIR / f"{args.tag}_summary.csv"
    config_path = OUTPUT_DIR / f"{args.tag}_config.json"

    combined.to_csv(combined_path, index=False)
    numeric_cols = combined.select_dtypes(include="number").columns.tolist()
    summary = combined.groupby(["metric_family", "method"], dropna=False)[numeric_cols].agg(["mean", "std"]).reset_index()
    summary.columns = ["_".join(col).strip("_") if isinstance(col, tuple) else col for col in summary.columns]
    summary.to_csv(summary_path, index=False)

    with open(config_path, "w", encoding="utf-8") as handle:
        json.dump(
            {
                "run_started": run_started,
                "max_steps": args.max_steps,
                "max_feeders": args.max_feeders,
                "epochs": args.epochs,
                "seeds": seeds,
                "tag": args.tag,
                "combined_csv": str(combined_path),
                "summary_csv": str(summary_path),
            },
            handle,
            indent=2,
        )

    print(f"[sweep] combined: {combined_path}", flush=True)
    print(f"[sweep] summary: {summary_path}", flush=True)


if __name__ == "__main__":
    main()
