"""Evaluate Formal21-selected parameters on Marviken, Park, and Sozzi."""

from pathlib import Path
import json

import pandas as pd

import run_both_terms as core


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "outputs"
FORMAL_SELECTED = {"2B-E": 22.0, "2B-R_p2": 3.25}


def main() -> None:
    frame = pd.read_csv(DATA / "evaluation_inputs_666_no_test23.csv")
    frame = frame[~frame.facility.eq("L3-1")].copy()
    if len(frame) != 636:
        raise RuntimeError("expected 636 non-L3 evaluation rows")

    all_points, all_audits = [], []
    for model, candidate in FORMAL_SELECTED.items():
        taus = (0.0, candidate)
        forward = core.solve_grid(frame, model, "ascending", tau_values_ms=taus)
        reverse = core.solve_grid(frame, model, "descending", tau_values_ms=taus)
        all_points.append(core.attach_baseline(core.reconcile(forward, reverse)))
        audit = core.root_audit(forward, reverse)
        audit.insert(0, "model", model)
        all_audits.append(audit)

    points = pd.concat(all_points, ignore_index=True)
    audit = pd.concat(all_audits, ignore_index=True)
    rows = []
    for (model, tau, facility), group in points.groupby(["model", "tau_star_ms", "facility"]):
        rows.append(core.metric(group, facility))
    metrics = pd.DataFrame(rows)

    comparison = []
    for model, candidate in FORMAL_SELECTED.items():
        dm = metrics[metrics.model.eq(model)].set_index(["scope", "tau_star_ms"])
        for facility in core.FACILITIES[1:]:
            baseline = dm.loc[(facility, 0.0)]
            selected = dm.loc[(facility, candidate)]
            comparison.append({
                "model": model,
                "formal_selected_tau_star_ms": candidate,
                "facility": facility,
                "SEG_MAPE_pct": baseline.MAPE_pct,
                "candidate_MAPE_pct": selected.MAPE_pct,
                "MAPE_degradation_pp": selected.MAPE_pct - baseline.MAPE_pct,
                "baseline_success_rate_pct": baseline.success_rate_applicable_pct,
                "candidate_success_rate_pct": selected.success_rate_applicable_pct,
                "facility_constraint_pass": (
                    selected.MAPE_pct - baseline.MAPE_pct <= 2.0 + 1e-10
                    and selected.success_rate_applicable_pct >= baseline.success_rate_applicable_pct - 1e-10
                ),
            })
    comparison = pd.DataFrame(comparison)

    points.to_csv(OUT / "Stage2BER_global_quality_Formal21_cross_facility_points.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUT / "Stage2BER_global_quality_Formal21_cross_facility_metrics.csv", index=False, encoding="utf-8-sig")
    comparison.to_csv(OUT / "Stage2BER_global_quality_Formal21_cross_facility_acceptance.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / "Stage2BER_global_quality_Formal21_cross_facility_root_audit.csv", index=False, encoding="utf-8-sig")
    summary = {
        model: {
            "tau_star_ms": tau,
            "all_facilities_pass": bool(comparison[comparison.model.eq(model)].facility_constraint_pass.all()),
            "max_MAPE_degradation_pp": float(comparison[comparison.model.eq(model)].MAPE_degradation_pp.max()),
        }
        for model, tau in FORMAL_SELECTED.items()
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
