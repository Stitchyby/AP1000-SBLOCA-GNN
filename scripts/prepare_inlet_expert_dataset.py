"""Extract the continuous inlet-boundary candidate branch for a dedicated MLP."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--attempts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=20261112)
    args = parser.parse_args()

    source = pd.read_csv(args.attempts, low_memory=False)
    records: list[dict] = []
    for row in source.itertuples(index=False):
        candidates = json.loads(row.branch_candidates_json)
        inlet = [item for item in candidates if item["regime"] == "INLET_FLASH_BOUNDARY"]
        if not inlet:
            continue
        if len(inlet) != 1:
            raise RuntimeError(f"proposal {row.proposal_index} has {len(inlet)} inlet candidates")
        candidate = inlet[0]
        record = row._asdict()
        record.update(
            Gc_kg_m2_s=float(candidate["G"]),
            Pc_Pa=float(candidate["Pc"]),
            regime="INLET_FLASH_BOUNDARY",
            solver_status="OK_INLET_FLASH_BOUNDARY_EXPERT",
            trial_l_n_raw=float(candidate["l_n_raw"]),
            trial_l_n_over_L=float(candidate["u"]),
            pressure_residual_relative=abs(float(candidate["pressure_residual_relative"])),
            critical_residual_log=float(candidate["critical_residual_log"]),
            branch_selection_rule="DEDICATED_INLET_CANDIDATE",
        )
        records.append(record)

    frame = pd.DataFrame(records).sort_values("proposal_index").reset_index(drop=True)
    valid = (
        np.isfinite(frame["Gc_kg_m2_s"])
        & np.isfinite(frame["Pc_Pa"])
        & frame["Gc_kg_m2_s"].gt(0)
        & frame["Pc_Pa"].gt(0)
        & frame["Pc_Pa"].lt(frame["P0_Pa"])
        & frame["pressure_residual_relative"].le(2e-6)
        & frame["critical_residual_log"].abs().le(2e-6)
    )
    if not valid.all():
        raise RuntimeError(f"invalid inlet candidates: {int((~valid).sum())}")

    generator = np.random.default_rng(args.seed)
    order = generator.permutation(len(frame))
    n_train = int(round(0.70 * len(frame)))
    n_validation = int(round(0.15 * len(frame)))
    indices = {
        "train": order[:n_train],
        "validation": order[n_train:n_train + n_validation],
        "test": order[n_train + n_validation:],
    }
    args.output.mkdir(parents=True, exist_ok=True)
    split_counts = {}
    for name, selected in indices.items():
        subset = frame.iloc[selected].sort_values("proposal_index").reset_index(drop=True)
        subset.to_csv(args.output / f"{name}.csv", index=False, encoding="utf-8-sig")
        split_counts[name] = len(subset)
    frame.to_csv(args.output / "all_inlet_candidates.csv", index=False, encoding="utf-8-sig")
    summary = {
        "source": str(args.attempts),
        "seed": args.seed,
        "count": len(frame),
        "split_counts": split_counts,
        "policy": "one separately enumerated inlet-boundary candidate per retained point; no outlet/internal labels",
        "checks": {
            "all_candidates_physical": bool(valid.all()),
            "all_regimes_inlet": bool(frame["regime"].eq("INLET_FLASH_BOUNDARY").all()),
            "no_duplicate_proposal_index": bool(frame["proposal_index"].is_unique),
        },
    }
    (args.output / "split_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
