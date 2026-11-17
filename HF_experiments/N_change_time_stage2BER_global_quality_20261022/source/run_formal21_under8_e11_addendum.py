"""Add the original 11 and 13 ms exponential grid points to the under-8 audit."""

from pathlib import Path
import pandas as pd
import run_both_terms as core

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "outputs"


def solved(frame, taus):
    fwd = core.solve_grid(frame, "2B-E", "ascending", tau_values_ms=taus)
    rev = core.solve_grid(frame, "2B-E", "descending", tau_values_ms=taus)
    return core.attach_baseline(core.reconcile(fwd, rev)), core.root_audit(fwd, rev)


def main():
    evaluation = pd.read_csv(DATA / "evaluation_inputs_666_no_test23.csv")
    non_l3 = evaluation[~evaluation.facility.eq("L3-1")].copy()
    sozzi = non_l3[non_l3.facility.eq("Sozzi Nozzle 2 (screened Fig. 5)")].copy()
    sozzi_points, sozzi_audit = solved(sozzi, (0.0, 11.0, 13.0))
    sozzi_metrics = pd.DataFrame(
        core.metric(group, "Sozzi N2")
        for _, group in sozzi_points.groupby(["model", "tau_star_ms"], sort=True)
    )
    base = sozzi_metrics.set_index("tau_star_ms").loc[0.0]
    sozzi_summary = sozzi_metrics[sozzi_metrics.tau_star_ms.ne(0)].copy()
    sozzi_summary["Sozzi_N2_degradation_pp"] = sozzi_summary.MAPE_pct - base.MAPE_pct

    entry_points, entry_audit = solved(non_l3, (0.0, 11.0))
    entry_metrics = pd.DataFrame(
        core.metric(group, facility)
        for (_, _, facility), group in entry_points.groupby(["model", "tau_star_ms", "facility"])
    )
    dm = entry_metrics.set_index(["scope", "tau_star_ms"])
    rows=[]
    for facility in core.FACILITIES[1:]:
        b,c=dm.loc[(facility,0.0)],dm.loc[(facility,11.0)]
        rows.append({"model":"2B-E","tau_star_ms":11.0,"facility":facility,
                     "SEG_MAPE_pct":b.MAPE_pct,"candidate_MAPE_pct":c.MAPE_pct,
                     "MAPE_degradation_pp":c.MAPE_pct-b.MAPE_pct,
                     "candidate_Bias_pct":c.Bias_pct,"success_rate_pct":c.success_rate_applicable_pct})
    prefix="Stage2BER_global_quality_Formal21_under8_E11_addendum"
    sozzi_points.to_csv(OUT/f"{prefix}_SozziN2_points.csv",index=False,encoding="utf-8-sig")
    sozzi_summary.to_csv(OUT/f"{prefix}_SozziN2_summary.csv",index=False,encoding="utf-8-sig")
    entry_points.to_csv(OUT/f"{prefix}_cross_facility_points.csv",index=False,encoding="utf-8-sig")
    pd.DataFrame(rows).to_csv(OUT/f"{prefix}_cross_facility.csv",index=False,encoding="utf-8-sig")
    pd.concat([sozzi_audit,entry_audit],ignore_index=True).to_csv(OUT/f"{prefix}_root_audit.csv",index=False,encoding="utf-8-sig")
    print(pd.DataFrame(rows).to_string(index=False),flush=True)
    print(sozzi_summary[["tau_star_ms","MAPE_pct","Sozzi_N2_degradation_pp"]].to_string(index=False),flush=True)


if __name__ == "__main__":
    main()
