"""Audit all Formal21-MAPE<8% tau values against independent facilities."""

from pathlib import Path
import json
import pandas as pd
import run_both_terms as core

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "outputs"
UNDER8 = {
    "2B-E": (0.0, 12.0, 14.0, 15.0, 16.0, 18.0, 20.0, 22.0, 25.0, 30.0, 40.0),
    "2B-R_p2": (0.0, 2.5, 2.75, 3.0, 3.25, 3.5, 4.0, 5.0),
}
ENTRY = {"2B-E": 12.0, "2B-R_p2": 2.5}


def solved(frame, model, taus):
    fwd = core.solve_grid(frame, model, "ascending", tau_values_ms=taus)
    rev = core.solve_grid(frame, model, "descending", tau_values_ms=taus)
    return core.attach_baseline(core.reconcile(fwd, rev)), core.root_audit(fwd, rev)


def main():
    evaluation = pd.read_csv(DATA / "evaluation_inputs_666_no_test23.csv")
    non_l3 = evaluation[~evaluation.facility.eq("L3-1")].copy()
    sozzi = non_l3[non_l3.facility.eq("Sozzi Nozzle 2 (screened Fig. 5)")].copy()

    sweep_points, sweep_metrics, audits = [], [], []
    for model, taus in UNDER8.items():
        points, audit = solved(sozzi, model, taus)
        sweep_points.append(points)
        sweep_metrics.extend(
            core.metric(group, "Sozzi N2")
            for _, group in points.groupby(["model", "tau_star_ms"], sort=True)
        )
        audit.insert(0, "phase", "Sozzi_N2_under8_sweep")
        audit.insert(1, "model", model)
        audits.append(audit)
    sweep_points = pd.concat(sweep_points, ignore_index=True)
    sweep_metrics = pd.DataFrame(sweep_metrics)
    sweep_rows = []
    for model in UNDER8:
        dm = sweep_metrics[sweep_metrics.model.eq(model)].set_index("tau_star_ms")
        base = dm.loc[0.0]
        for tau in UNDER8[model][1:]:
            row = dm.loc[tau]
            sweep_rows.append({
                "model": model, "tau_star_ms": tau,
                "Sozzi_N2_MAPE_pct": row.MAPE_pct,
                "Sozzi_N2_degradation_pp": row.MAPE_pct - base.MAPE_pct,
                "success_rate_pct": row.success_rate_applicable_pct,
            })
    sweep = pd.DataFrame(sweep_rows)

    entry_points, entry_metrics = [], []
    for model, tau in ENTRY.items():
        points, audit = solved(non_l3, model, (0.0, tau))
        entry_points.append(points)
        entry_metrics.extend(
            core.metric(group, facility)
            for (_, _, facility), group in points.groupby(["model", "tau_star_ms", "facility"])
        )
        audit.insert(0, "phase", "under8_entry_cross_facility")
        audit.insert(1, "model", model)
        audits.append(audit)
    entry_points = pd.concat(entry_points, ignore_index=True)
    entry_metrics = pd.DataFrame(entry_metrics)
    entry_rows = []
    for model, tau in ENTRY.items():
        dm = entry_metrics[entry_metrics.model.eq(model)].set_index(["scope", "tau_star_ms"])
        for facility in core.FACILITIES[1:]:
            base, row = dm.loc[(facility, 0.0)], dm.loc[(facility, tau)]
            entry_rows.append({
                "model": model, "tau_star_ms": tau, "facility": facility,
                "SEG_MAPE_pct": base.MAPE_pct, "candidate_MAPE_pct": row.MAPE_pct,
                "MAPE_degradation_pp": row.MAPE_pct - base.MAPE_pct,
                "candidate_Bias_pct": row.Bias_pct,
                "success_rate_pct": row.success_rate_applicable_pct,
            })
    entry = pd.DataFrame(entry_rows)

    prefix = "Stage2BER_global_quality_Formal21_under8"
    sweep_points.to_csv(OUT/f"{prefix}_SozziN2_points.csv", index=False, encoding="utf-8-sig")
    sweep.to_csv(OUT/f"{prefix}_SozziN2_sweep.csv", index=False, encoding="utf-8-sig")
    entry_points.to_csv(OUT/f"{prefix}_entry_cross_facility_points.csv", index=False, encoding="utf-8-sig")
    entry.to_csv(OUT/f"{prefix}_entry_cross_facility.csv", index=False, encoding="utf-8-sig")
    pd.concat(audits, ignore_index=True).to_csv(OUT/f"{prefix}_root_audit.csv", index=False, encoding="utf-8-sig")
    summary = {
        model: {
            "minimum_Sozzi_N2_degradation_over_Formal_under8_grid_pp": float(
                sweep[sweep.model.eq(model)].Sozzi_N2_degradation_pp.min()
            ),
            "all_under8_grid_values_violate_2pp": bool(
                sweep[sweep.model.eq(model)].Sozzi_N2_degradation_pp.gt(2.0).all()
            ),
        }
        for model in UNDER8
    }
    (OUT/f"{prefix}_summary.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps(summary,ensure_ascii=False,indent=2),flush=True)


if __name__ == "__main__":
    main()
