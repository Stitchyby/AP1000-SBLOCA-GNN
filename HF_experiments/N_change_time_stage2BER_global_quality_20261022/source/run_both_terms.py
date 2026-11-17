"""Run 2B-E and 2B-R p=2 with time response on critical and axial quality."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import model_both_e as EXP
import model_both_r as RAT


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"
TAUS_MS = (0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0)
SUCCESS = {"OK_INTERNAL_FLASH", "OK_OUTLET_FLASH_FALLBACK", "OK_SINGLE_PHASE_NO_FLASH_FALLBACK"}
MODELS = {
    "2B-E": lambda tau: EXP.ExponentialDerivativeSolver(tau_star_s=tau / 1000.0),
    "2B-R_p2": lambda tau: RAT.RationalDerivativeSolver(tau_star_s=tau / 1000.0, p=2.0),
}
FACILITIES = (
    "L3-1", "Marviken", "Park",
    "Sozzi Nozzle 2 (screened Fig. 5)", "Sozzi Nozzle 3",
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def inputs() -> tuple[pd.DataFrame, set[str]]:
    frozen = pd.read_csv(DATA / "frozen_inputs_670_unchanged.csv")
    l31 = frozen[frozen.facility.eq("L3-1")].copy()
    if len(l31) != 30 or l31.point_key.nunique() != 30:
        raise RuntimeError("expected 30 unique L3-1 later-redigitized points")
    if not (
        l31.K_entry.eq(0.23).all()
        and l31.epsilon_m.eq(25e-6).all()
        and l31.friction_mode.eq("COLEBROOK_FROM_EPSILON").all()
        and l31.f_D_fixed.isna().all()
    ):
        raise RuntimeError("unexpected source hydraulics")
    keys = set(pd.read_csv(DATA / "l31_training21_keys.csv").point_key.astype(str))
    if len(keys) != 21 or not keys.issubset(set(l31.point_key.astype(str))):
        raise RuntimeError("invalid Training 21 keys")
    excluded = frozen[frozen.facility.eq("Marviken") & frozen.experiment_id.astype(str).eq("Test23")].copy()
    if len(frozen) != 670 or len(excluded) != 4:
        raise RuntimeError("expected frozen 670 and four Test23 rows")
    evaluation = frozen[~frozen.point_key.isin(excluded.point_key)].copy()
    if len(evaluation) != 666:
        raise RuntimeError("expected 666 evaluation rows")
    evaluation.to_csv(DATA / "evaluation_inputs_666_no_test23.csv", index=False, encoding="utf-8-sig")
    excluded.to_csv(DATA / "excluded_marviken_test23_4points.csv", index=False, encoding="utf-8-sig")
    return evaluation, keys


def case_from_row(row, module):
    epsilon = float(row.epsilon_m) if pd.notna(row.epsilon_m) else math.nan
    f_fixed = float(row.f_D_fixed) if pd.notna(row.f_D_fixed) else None
    return module.ForwardCase(
        P0=float(row.P0_Pa), T0=float(row.T0_K), Pb=float(row.Pb_Pa),
        D=float(row.D_m), L_channel=float(row.L_channel_m),
        L_hydraulic=float(row.L_hydraulic_m), epsilon=epsilon,
        K_entry=float(row.K_entry), friction_mode=str(row.friction_mode), f_D_fixed=f_fixed,
    )


def initial_guess(row) -> tuple[float, float]:
    g = 50_000.0
    pc = 0.5 * float(row.P0_Pa)
    for name in ("old_SEG_G", "initial_G"):
        if hasattr(row, name) and pd.notna(getattr(row, name)) and float(getattr(row, name)) > 0:
            g = float(getattr(row, name)); break
    for name in ("old_SEG_Pc", "initial_Pc"):
        if hasattr(row, name) and pd.notna(getattr(row, name)) and float(getattr(row, name)) > 0:
            pc = float(getattr(row, name)); break
    return g, pc


def solve_grid(frame: pd.DataFrame, model_name: str, direction: str, *, tau_values_ms=TAUS_MS) -> pd.DataFrame:
    module = EXP if model_name == "2B-E" else RAT
    tau_values_ms = tuple(tau_values_ms)
    order = tuple(sorted(tau_values_ms, reverse=direction == "descending"))
    solvers = {tau: MODELS[model_name](tau) for tau in order}
    rows: list[dict] = []
    for i, row in enumerate(frame.itertuples(index=False), start=1):
        if i == 1 or i % 50 == 0 or i == len(frame):
            print(f"{model_name} {direction} {i}/{len(frame)} {row.run_id}", flush=True)
        g0, pc0 = initial_guess(row)
        by_tau: dict[float, dict] = {}
        for tau in order:
            rec = {
                "model": model_name, "point_key": row.point_key, "source": row.source,
                "source_display": row.source_display, "facility": row.facility,
                "geometry_id": row.geometry_id, "experiment_id": row.experiment_id,
                "run_id": row.run_id,
                "time_s": row.time_s, "tau_star_ms": tau, "sweep_direction": direction,
                "P0_Pa": row.P0_Pa, "T0_K": row.T0_K, "Pb_Pa": row.Pb_Pa,
                "D_m": row.D_m, "L_m": row.L_m, "epsilon_m": row.epsilon_m,
                "K_entry": row.K_entry, "K_method": row.K_method,
                "friction_mode": row.friction_mode, "f_D_fixed": row.f_D_fixed,
                "G_exp_kgm2s": row.G_exp, "input_applicable": bool(row.input_applicable),
                "p": math.nan if model_name == "2B-E" else 2.0,
            }
            if not bool(row.input_applicable):
                rec.update(status="NOT_APPLICABLE_INLET_NOT_SUBCOOLED", position_regime="INLET_NOT_SUBCOOLED")
                by_tau[tau] = rec
                continue
            case = case_from_row(row, module)
            result = solvers[tau].solve(case, G_initial=g0, Pc_initial=pc0, variant="SEG")
            rec.update(status=result.status, warning=result.warning,
                       solver_residual_norm=result.residual_norm, solver_nfev=result.nfev)
            if result.trial is not None:
                t = result.trial
                rec.update(asdict(t))
                rec.update(G_c_kgm2s=t.G, P_c_Pa=t.Pc, x_E=t.xE_c,
                           relative_error_pct=100.0 * (t.G / float(row.G_exp) - 1.0))
                rec.update(solvers[tau].diagnostics(case, t))
                if result.status == "OK_INTERNAL_FLASH":
                    rec["position_regime"] = "RAW_LN_LT_0_CLAMPED_TO_0" if t.l_n_raw < 0 else "INTERNAL_FLASH_0_LE_LN_LT_L"
                elif result.status == "OK_OUTLET_FLASH_FALLBACK":
                    rec["position_regime"] = "OUTLET_FLASH_LN_EQ_OR_GE_L"
                elif result.status == "OK_SINGLE_PHASE_NO_FLASH_FALLBACK":
                    rec["position_regime"] = "SINGLE_PHASE_NO_FLASH"
                else:
                    rec["position_regime"] = "FAILED_WITH_TRIAL"
                if result.status in SUCCESS:
                    g0, pc0 = t.G, t.Pc
            else:
                rec["position_regime"] = "FAILED_NO_TRIAL"
            by_tau[tau] = rec
        rows.extend(by_tau[t] for t in tau_values_ms)
    return pd.DataFrame(rows)


def reconcile(forward: pd.DataFrame, reverse: pd.DataFrame) -> pd.DataFrame:
    idx = reverse.set_index(["point_key", "tau_star_ms"], drop=False)
    rank = {"OK_INTERNAL_FLASH": 3, "OK_OUTLET_FLASH_FALLBACK": 2, "OK_SINGLE_PHASE_NO_FLASH_FALLBACK": 2}
    rows = []
    for f in forward.itertuples(index=False):
        fd = f._asdict()
        rd = idx.loc[(f.point_key, f.tau_star_ms)].to_dict()
        fr, rr = rank.get(fd.get("status"), 0), rank.get(rd.get("status"), 0)
        choose_r = rr > fr
        if rr == fr and rr > 0:
            fres = fd.get("solver_residual_norm", math.inf)
            rres = rd.get("solver_residual_norm", math.inf)
            fres = float(fres) if pd.notna(fres) else math.inf
            rres = float(rres) if pd.notna(rres) else math.inf
            choose_r = rres < fres
        chosen, other = (rd, fd) if choose_r else (fd, rd)
        chosen = dict(chosen)
        chosen["selected_sweep_direction"] = "descending" if choose_r else "ascending"
        chosen["alternative_status"] = other.get("status")
        chosen["alternative_position_regime"] = other.get("position_regime")
        chosen["path_reconciled"] = chosen.get("status") != other.get("status") or chosen.get("position_regime") != other.get("position_regime")
        rows.append(chosen)
    return pd.DataFrame(rows)


def attach_baseline(frame: pd.DataFrame) -> pd.DataFrame:
    base = frame[frame.tau_star_ms.eq(0)][["point_key", "G", "Pc", "status", "position_regime"]].rename(
        columns={"G": "G_baseline", "Pc": "Pc_baseline", "status": "status_baseline", "position_regime": "position_regime_baseline"}
    )
    out = frame.merge(base, on="point_key", how="left")
    out["G_new_over_SEG"] = out.G / out.G_baseline
    out["G_change_vs_SEG_pct"] = 100 * (out.G_new_over_SEG - 1)
    return out


def root_audit(fwd: pd.DataFrame, rev: pd.DataFrame) -> pd.DataFrame:
    cols = ["point_key", "tau_star_ms", "status", "position_regime", "G", "Pc"]
    a = fwd[cols].rename(columns={c: f"{c}_forward" for c in cols[2:]})
    b = rev[cols].rename(columns={c: f"{c}_reverse" for c in cols[2:]})
    out = a.merge(b, on=["point_key", "tau_star_ms"])
    both = out.status_forward.isin(SUCCESS) & out.status_reverse.isin(SUCCESS)
    out["G_relative_difference"] = np.where(both, abs(out.G_forward-out.G_reverse)/np.maximum(abs(out.G_forward),abs(out.G_reverse)), np.nan)
    out["status_mismatch"] = out.status_forward != out.status_reverse
    out["branch_mismatch"] = out.position_regime_forward != out.position_regime_reverse
    out["possible_multiple_root"] = both & out.G_relative_difference.gt(1e-5)
    return out


def metric(group: pd.DataFrame, scope: str) -> dict:
    applicable = group.input_applicable.eq(True)
    ok = applicable & group.status.isin(SUCCESS) & group.relative_error_pct.notna()
    err = group.loc[ok, "relative_error_pct"]
    phi_col = "Phi_E" if group.model.iloc[0] == "2B-E" else "Phi_R"
    return {
        "model": group.model.iloc[0], "scope": scope, "tau_star_ms": group.tau_star_ms.iloc[0],
        "n_total": len(group), "n_applicable": int(applicable.sum()), "n_success": int(ok.sum()),
        "success_rate_applicable_pct": 100 * ok.sum()/max(1,applicable.sum()),
        "MAPE_pct": err.abs().mean(), "Bias_pct": err.mean(),
        "RMSE_relative_pct": math.sqrt(float(np.mean(err**2))),
        "Phi_min": group.loc[ok, phi_col].min(), "Phi_median": group.loc[ok, phi_col].median(),
        "Phi_max": group.loc[ok, phi_col].max(),
        "tau_res_ms_min": 1000*group.loc[ok,"tau_res_s"].min(),
        "tau_res_ms_median": 1000*group.loc[ok,"tau_res_s"].median(),
        "tau_res_ms_max": 1000*group.loc[ok,"tau_res_s"].max(),
        "G_ratio_mean": group.loc[ok,"G_new_over_SEG"].mean(),
    }


def all_metrics(points: pd.DataFrame, training: set[str]) -> pd.DataFrame:
    rows = []
    for (model, tau), g in points.groupby(["model", "tau_star_ms"], sort=True):
        l31 = g[g.facility.eq("L3-1")]
        for facility in FACILITIES:
            rows.append(metric(g[g.facility.eq(facility)], facility))
        rows.append(metric(l31[l31.point_key.isin(training)], "L3-1 training 21"))
        rows.append(metric(l31[~l31.point_key.isin(training)], "L3-1 holdout 9"))
        rows.append(metric(l31, "L3-1 later redigitized 30"))
    return pd.DataFrame(rows)


def select(metrics: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for model, g in metrics[metrics.scope.eq("L3-1 training 21")].groupby("model"):
        g = g[g.success_rate_applicable_pct.eq(100)].copy()
        g["training_rank"] = g.MAPE_pct.rank(method="first").astype(int)
        base = float(g.loc[g.tau_star_ms.eq(0), "MAPE_pct"].iloc[0])
        g["improvement_pp"] = base - g.MAPE_pct
        g["selected"] = g.training_rank.eq(1)
        rows.append(g.sort_values(["training_rank", "tau_star_ms"]))
    return pd.concat(rows, ignore_index=True)


def acceptance(metrics: pd.DataFrame, selection: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for model in MODELS:
        tau = float(selection[(selection.model.eq(model)) & selection.selected].tau_star_ms.iloc[0])
        m = metrics[metrics.model.eq(model)].set_index(["scope", "tau_star_ms"])
        train0, train = m.loc[("L3-1 training 21", 0.0)], m.loc[("L3-1 training 21", tau)]
        degradation = {}
        success_ok = True
        for facility in FACILITIES[1:]:
            b, c = m.loc[(facility, 0.0)], m.loc[(facility, tau)]
            degradation[facility] = c.MAPE_pct - b.MAPE_pct
            success_ok &= c.success_rate_applicable_pct >= b.success_rate_applicable_pct - 1e-10
        max_deg = max(degradation.values())
        rows.append({
            "model": model, "tau_star_ms": tau,
            "L31_training_MAPE_pct": train.MAPE_pct,
            "L31_improvement_pp": train0.MAPE_pct-train.MAPE_pct,
            "max_nonL31_MAPE_degradation_pp": max_deg,
            "nonL31_each_degradation_le_2pp": max_deg <= 2.0+1e-10,
            "success_not_lower": success_ok,
            "GO": train0.MAPE_pct-train.MAPE_pct >= 10.0 and max_deg <= 2.0+1e-10 and success_ok,
            **{f"{k}_MAPE_degradation_pp": v for k,v in degradation.items()},
        })
    return pd.DataFrame(rows)


def make_plots(training_metrics: pd.DataFrame, metrics: pd.DataFrame, selection: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    for model, g in training_metrics.groupby("model"):
        ax.plot(g.tau_star_ms, g.MAPE_pct, marker="o", label=model)
        tau = float(selection[(selection.model.eq(model)) & selection.selected].tau_star_ms.iloc[0])
        ax.axvline(tau, linestyle="--", alpha=.35)
    ax.set(xlabel=r"$\tau_*$ (ms)", ylabel="MAPE (%)", title="Critical + axial quality response: L3-1 Training 21")
    ax.grid(alpha=.25); ax.legend(); fig.tight_layout()
    fig.savefig(OUT / "01_L31_training_sensitivity_both_terms.png", dpi=180); plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(12, 4.8), sharey=True)
    scopes = ("L3-1 later redigitized 30", *FACILITIES[1:])
    x = np.arange(len(scopes))
    for ax, model in zip(axes, MODELS):
        tau = float(selection[(selection.model.eq(model)) & selection.selected].tau_star_ms.iloc[0])
        m = metrics[metrics.model.eq(model)].set_index(["scope","tau_star_ms"])
        base = [m.loc[(s,0.0),"MAPE_pct"] for s in scopes]
        cand = [m.loc[(s,tau),"MAPE_pct"] for s in scopes]
        ax.plot(x,base,"o--",label="SEG baseline"); ax.plot(x,cand,"o-",label=f"candidate {tau:g} ms")
        ax.set_xticks(x, ["L3-1","Marviken","Park","Sozzi N2","Sozzi N3"], rotation=25, ha="right")
        ax.set_title(model); ax.grid(alpha=.25); ax.legend()
    axes[0].set_ylabel("MAPE (%)"); fig.tight_layout()
    fig.savefig(OUT / "02_facility_candidate_comparison_both_terms.png", dpi=180); plt.close(fig)


def report(training_metrics: pd.DataFrame, metrics: pd.DataFrame, selection: pd.DataFrame, acc: pd.DataFrame, audit: pd.DataFrame) -> None:
    lines = [
        "# Henry临界条件与轴向品质共同时间响应：2B-E与2B-R（p=2）", "",
        "时间响应同时乘入Henry临界条件的已有蒸汽膨胀项、局部汽化导数项以及轴向品质。临界有效品质为x_t,eff=Phi F_L N_H x_E；轴向品质为x(z)=Phi F_L(z) N_H(x_E(z)) x_E(z)，因此两相摩擦和加速压降均随Phi更新。Phi由tau_res=rho_l0 L_dev/G_c自洽计算。L3-1采用K_entry=0.23、epsilon=25 μm和Colebrook。formal Henry 21未读取；Marviken Test23四点未进入评价。", "",
        "## Training 21独立选参及主评价", "",
        "|模型|最优tau_star/ms|Training MAPE/%|改善/百分点|Later30 MAPE/%|最大独立设施恶化/百分点|判定|", "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for model in MODELS:
        s = selection[(selection.model.eq(model)) & selection.selected].iloc[0]
        later = metrics[(metrics.model.eq(model)) & metrics.scope.eq("L3-1 later redigitized 30") & metrics.tau_star_ms.eq(s.tau_star_ms)].iloc[0]
        a = acc[acc.model.eq(model)].iloc[0]
        lines.append(f"|{model}|{s.tau_star_ms:g}|{s.MAPE_pct:.3f}|{s.improvement_pp:.3f}|{later.MAPE_pct:.3f}|{a.max_nonL31_MAPE_degradation_pp:.3f}|{'GO' if a.GO else 'NO-GO'}|")
    lines += ["", "## 完整Training扫描", "", "|模型|tau_star/ms|MAPE/%|Bias/%|改善/百分点|排名|", "|---|---:|---:|---:|---:|---:|"]
    for model in MODELS:
        for _, r in selection[selection.model.eq(model)].sort_values("tau_star_ms").iterrows():
            lines.append(f"|{model}|{r.tau_star_ms:g}|{r.MAPE_pct:.3f}|{r.Bias_pct:.3f}|{r.improvement_pp:.3f}|{int(r.training_rank)}|")
    lines += ["", "## 各设施候选结果", "", "|模型|设施|SEG MAPE/%|候选MAPE/%|变化/百分点|Bias/%|成功率/%|", "|---|---|---:|---:|---:|---:|---:|"]
    for model in MODELS:
        tau = float(selection[(selection.model.eq(model)) & selection.selected].tau_star_ms.iloc[0])
        m = metrics[metrics.model.eq(model)].set_index(["scope","tau_star_ms"])
        for scope in ("L3-1 later redigitized 30", *FACILITIES[1:]):
            b,c=m.loc[(scope,0.0)],m.loc[(scope,tau)]
            lines.append(f"|{model}|{scope}|{b.MAPE_pct:.3f}|{c.MAPE_pct:.3f}|{c.MAPE_pct-b.MAPE_pct:.3f}|{c.Bias_pct:.3f}|{c.success_rate_applicable_pct:.1f}|")
    lines += ["", "## 数值审计", "", f"Training扫描与全设施候选评价的正反路径审计共{len(audit)}条；可能多根{int(audit.possible_multiple_root.sum())}条，状态不一致{int(audit.status_mismatch.sum())}条，分支不一致{int(audit.branch_mismatch.sum())}条。最终结果采用管内根优先、同类根残差较小者优先的确定性规则。", ""]
    (OUT / "Stage2BER_both_terms_report_CN.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frame, training = inputs()
    training_frame = frame[frame.point_key.isin(training)].copy()
    training_points, training_audits = [], []
    for model in MODELS:
        fwd = solve_grid(training_frame, model, "ascending")
        rev = solve_grid(training_frame, model, "descending")
        final = attach_baseline(reconcile(fwd, rev))
        training_points.append(final)
        a = root_audit(fwd, rev); a.insert(0,"phase","training_scan"); a.insert(1,"model",model); training_audits.append(a)
    training_points = pd.concat(training_points, ignore_index=True)
    training_metrics = pd.DataFrame(
        metric(g, "L3-1 training 21")
        for _, g in training_points.groupby(["model","tau_star_ms"], sort=True)
    )
    selection = select(training_metrics)
    print("LOCKED", {r.model: float(r.tau_star_ms) for r in selection[selection.selected].itertuples()}, flush=True)

    all_points, eval_audits = [], []
    for model in MODELS:
        tau = float(selection[(selection.model.eq(model)) & selection.selected].tau_star_ms.iloc[0])
        taus = (0.0, tau) if tau != 0 else (0.0,)
        fwd = solve_grid(frame, model, "ascending") if taus == TAUS_MS else solve_grid(frame, model, "ascending", tau_values_ms=taus)
        rev = solve_grid(frame, model, "descending") if taus == TAUS_MS else solve_grid(frame, model, "descending", tau_values_ms=taus)
        final = attach_baseline(reconcile(fwd, rev)); all_points.append(final)
        a=root_audit(fwd,rev); a.insert(0,"phase","full_evaluation"); a.insert(1,"model",model); eval_audits.append(a)
    points = pd.concat(all_points, ignore_index=True)
    audit = pd.concat([*training_audits,*eval_audits], ignore_index=True)
    metrics = all_metrics(points, training)
    acc = acceptance(metrics, selection)
    training_points.to_csv(OUT / "Stage2BER_both_terms_training_points.csv", index=False, encoding="utf-8-sig")
    points.to_csv(OUT / "Stage2BER_both_terms_all_points_666.csv", index=False, encoding="utf-8-sig")
    training_metrics.to_csv(OUT / "Stage2BER_both_terms_training_metrics.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUT / "Stage2BER_both_terms_metrics.csv", index=False, encoding="utf-8-sig")
    selection.to_csv(OUT / "Stage2BER_both_terms_training_selection.csv", index=False, encoding="utf-8-sig")
    acc.to_csv(OUT / "Stage2BER_both_terms_acceptance.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / "Stage2BER_both_terms_root_path_audit.csv", index=False, encoding="utf-8-sig")
    make_plots(training_metrics, metrics, selection)
    report(training_metrics, metrics, selection, acc, audit)
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "critical terms plus axial quality; Training21 selection; 666-point evaluation",
        "formula": "x_t=Phi*F_L*N_H*x_E; N_derivative=Phi*N_H; x(z)=Phi*F_L(z)*N_H(x_E(z))*x_E(z)",
        "tau_residence": "rho_l0*L_dev/G_c",
        "L31_K_entry": 0.23, "L31_epsilon_m": 25e-6, "L31_friction": "Colebrook", "formal21_used": False,
        "Marviken_Test23_used": False,
        "tau_star_ms": list(TAUS_MS), "models": ["2B-E", "2B-R_p2"],
        "input_sha256": sha256(DATA / "evaluation_inputs_666_no_test23.csv"),
        "selected": {r.model: float(r.tau_star_ms) for r in selection[selection.selected].itertuples()},
        "training_point_rows": len(training_points), "evaluation_point_rows": len(points), "root_audit_rows": len(audit),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
