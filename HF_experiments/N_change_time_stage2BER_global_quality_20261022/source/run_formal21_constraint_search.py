"""Find Formal21-favorable tau values under the Sozzi-N2 2 pp constraint."""

from pathlib import Path
import json

import pandas as pd

import run_both_terms as core


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "outputs"
GRIDS = {
    "2B-E": (0.0, 3.0, 3.25, 3.5, 3.75, 4.0, 4.25, 4.5, 5.0),
    "2B-R_p2": (0.0, 1.5, 1.55, 1.6, 1.65, 1.7, 1.75, 1.8, 1.9, 2.0),
}


def solve_scope(frame: pd.DataFrame, model: str, taus: tuple[float, ...], scope: str):
    forward = core.solve_grid(frame, model, "ascending", tau_values_ms=taus)
    reverse = core.solve_grid(frame, model, "descending", tau_values_ms=taus)
    points = core.attach_baseline(core.reconcile(forward, reverse))
    metrics = pd.DataFrame(
        core.metric(group, scope)
        for _, group in points.groupby(["model", "tau_star_ms"], sort=True)
    )
    audit = core.root_audit(forward, reverse)
    audit.insert(0, "scope", scope)
    audit.insert(1, "model", model)
    return points, metrics, audit


def main() -> None:
    formal = pd.read_csv(DATA / "l31_formal21_inputs_K023.csv")
    evaluation = pd.read_csv(DATA / "evaluation_inputs_666_no_test23.csv")
    sozzi = evaluation[evaluation.facility.eq("Sozzi Nozzle 2 (screened Fig. 5)")].copy()
    if len(formal) != 21 or len(sozzi) != 56:
        raise RuntimeError("unexpected Formal21 or Sozzi-N2 scope")

    point_sets, metric_sets, audits = [], [], []
    for model, taus in GRIDS.items():
        for frame, scope in ((formal, "L3-1 Formal21"), (sozzi, "Sozzi N2")):
            points, metrics, audit = solve_scope(frame, model, taus, scope)
            points.insert(0, "diagnostic_scope", scope)
            point_sets.append(points)
            metric_sets.append(metrics)
            audits.append(audit)
    points = pd.concat(point_sets, ignore_index=True)
    metrics = pd.concat(metric_sets, ignore_index=True)
    audit = pd.concat(audits, ignore_index=True)

    rows = []
    summary = {}
    for model, taus in GRIDS.items():
        mf = metrics[(metrics.model.eq(model)) & metrics.scope.eq("L3-1 Formal21")].set_index("tau_star_ms")
        ms = metrics[(metrics.model.eq(model)) & metrics.scope.eq("Sozzi N2")].set_index("tau_star_ms")
        base_sozzi = ms.loc[0.0]
        for tau in taus:
            f, s = mf.loc[tau], ms.loc[tau]
            degradation = s.MAPE_pct - base_sozzi.MAPE_pct
            rows.append({
                "model": model, "tau_star_ms": tau,
                "Formal21_MAPE_pct": f.MAPE_pct, "Formal21_Bias_pct": f.Bias_pct,
                "Sozzi_N2_MAPE_pct": s.MAPE_pct,
                "Sozzi_N2_degradation_pp": degradation,
                "Formal_success_rate_pct": f.success_rate_applicable_pct,
                "Sozzi_N2_success_rate_pct": s.success_rate_applicable_pct,
                "passes_Sozzi_N2_constraint": degradation <= 2.0 + 1e-10
                    and s.success_rate_applicable_pct >= base_sozzi.success_rate_applicable_pct - 1e-10,
            })
    comparison = pd.DataFrame(rows)
    for model in GRIDS:
        feasible = comparison[(comparison.model.eq(model)) & comparison.passes_Sozzi_N2_constraint]
        chosen = feasible.loc[feasible.Formal21_MAPE_pct.idxmin()]
        summary[model] = {
            "constraint_candidate_tau_star_ms": float(chosen.tau_star_ms),
            "Formal21_MAPE_pct": float(chosen.Formal21_MAPE_pct),
            "Sozzi_N2_MAPE_pct": float(chosen.Sozzi_N2_MAPE_pct),
            "Sozzi_N2_degradation_pp": float(chosen.Sozzi_N2_degradation_pp),
        }

    points.to_csv(OUT / "Stage2BER_global_quality_Formal21_constraint_search_points.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUT / "Stage2BER_global_quality_Formal21_constraint_search_metrics.csv", index=False, encoding="utf-8-sig")
    comparison.to_csv(OUT / "Stage2BER_global_quality_Formal21_constraint_search.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / "Stage2BER_global_quality_Formal21_constraint_search_root_audit.csv", index=False, encoding="utf-8-sig")
    (OUT / "Stage2BER_global_quality_Formal21_constraint_search_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
