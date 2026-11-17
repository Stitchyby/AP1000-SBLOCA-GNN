"""Verify Formal21-favorable, Sozzi-constrained candidates on all facilities."""

from pathlib import Path
import json
import pandas as pd
import run_both_terms as core

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "outputs"
CANDIDATES = {"2B-E": 3.75, "2B-R_p2": 1.8}


def main() -> None:
    frame = pd.read_csv(DATA / "evaluation_inputs_666_no_test23.csv")
    frame = frame[~frame.facility.eq("L3-1")].copy()
    all_points, all_audits = [], []
    for model, candidate in CANDIDATES.items():
        taus = (0.0, candidate)
        forward = core.solve_grid(frame, model, "ascending", tau_values_ms=taus)
        reverse = core.solve_grid(frame, model, "descending", tau_values_ms=taus)
        all_points.append(core.attach_baseline(core.reconcile(forward, reverse)))
        audit = core.root_audit(forward, reverse)
        audit.insert(0, "model", model)
        all_audits.append(audit)
    points = pd.concat(all_points, ignore_index=True)
    audit = pd.concat(all_audits, ignore_index=True)
    metrics = pd.DataFrame(
        core.metric(group, facility)
        for (model, tau, facility), group in points.groupby(["model", "tau_star_ms", "facility"])
    )
    comparison = []
    for model, candidate in CANDIDATES.items():
        dm = metrics[metrics.model.eq(model)].set_index(["scope", "tau_star_ms"])
        for facility in core.FACILITIES[1:]:
            baseline, selected = dm.loc[(facility, 0.0)], dm.loc[(facility, candidate)]
            degradation = selected.MAPE_pct - baseline.MAPE_pct
            comparison.append({
                "model": model, "candidate_tau_star_ms": candidate, "facility": facility,
                "SEG_MAPE_pct": baseline.MAPE_pct, "candidate_MAPE_pct": selected.MAPE_pct,
                "MAPE_degradation_pp": degradation,
                "candidate_Bias_pct": selected.Bias_pct,
                "candidate_success_rate_pct": selected.success_rate_applicable_pct,
                "facility_constraint_pass": degradation <= 2.0 + 1e-10
                    and selected.success_rate_applicable_pct >= baseline.success_rate_applicable_pct - 1e-10,
            })
    comparison = pd.DataFrame(comparison)
    prefix = "Stage2BER_global_quality_Formal21_constrained_cross_facility"
    points.to_csv(OUT / f"{prefix}_points.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUT / f"{prefix}_metrics.csv", index=False, encoding="utf-8-sig")
    comparison.to_csv(OUT / f"{prefix}_acceptance.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / f"{prefix}_root_audit.csv", index=False, encoding="utf-8-sig")
    summary = {
        model: {
            "tau_star_ms": tau,
            "all_facilities_pass": bool(comparison[comparison.model.eq(model)].facility_constraint_pass.all()),
            "max_MAPE_degradation_pp": float(comparison[comparison.model.eq(model)].MAPE_degradation_pp.max()),
        }
        for model, tau in CANDIDATES.items()
    }
    (OUT / f"{prefix}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
