"""L3-1-only hydraulic sensitivity for derivative-only 2B-E and 2B-R p=2."""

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

import model_exp as EXP
import model_rat_p2 as RAT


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
    l31["K_entry_source"] = l31.K_entry
    l31["K_entry"] = 0.15
    l31["K_method"] = "L31_K_ENTRY_0P15_SENSITIVITY_2026_10_22"
    keys = set(pd.read_csv(DATA / "l31_training21_keys.csv").point_key.astype(str))
    if len(keys) != 21 or not keys.issubset(set(l31.point_key.astype(str))):
        raise RuntimeError("invalid Training 21 keys")
    l31.to_csv(DATA / "L31_later30_inputs_K015.csv", index=False, encoding="utf-8-sig")
    return l31, keys


def case_from_row(row, module):
    return module.ForwardCase(
        P0=float(row.P0_Pa), T0=float(row.T0_K), Pb=float(row.Pb_Pa),
        D=float(row.D_m), L_channel=float(row.L_channel_m),
        L_hydraulic=float(row.L_hydraulic_m), epsilon=float(row.epsilon_m),
        K_entry=float(row.K_entry), friction_mode=str(row.friction_mode), f_D_fixed=None,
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


def solve_grid(frame: pd.DataFrame, model_name: str, direction: str) -> pd.DataFrame:
    module = EXP if model_name == "2B-E" else RAT
    order = tuple(sorted(TAUS_MS, reverse=direction == "descending"))
    solvers = {tau: MODELS[model_name](tau) for tau in order}
    rows: list[dict] = []
    for i, row in enumerate(frame.itertuples(index=False), start=1):
        if i == 1 or i == len(frame):
            print(f"{model_name} {direction} {i}/{len(frame)} {row.run_id}", flush=True)
        g0, pc0 = initial_guess(row)
        by_tau: dict[float, dict] = {}
        for tau in order:
            rec = {
                "model": model_name, "point_key": row.point_key, "run_id": row.run_id,
                "time_s": row.time_s, "tau_star_ms": tau, "sweep_direction": direction,
                "P0_Pa": row.P0_Pa, "T0_K": row.T0_K, "Pb_Pa": row.Pb_Pa,
                "D_m": row.D_m, "L_m": row.L_m, "epsilon_m": row.epsilon_m,
                "K_entry": row.K_entry, "friction_mode": row.friction_mode,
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
        rows.extend(by_tau[t] for t in TAUS_MS)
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
        rows.append(metric(g[g.point_key.isin(training)], "Training 21"))
        rows.append(metric(g[~g.point_key.isin(training)], "Holdout 9"))
        rows.append(metric(g, "Later-redigitized 30"))
    return pd.DataFrame(rows)


def select(metrics: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for model, g in metrics[metrics.scope.eq("Training 21")].groupby("model"):
        g = g[g.success_rate_applicable_pct.eq(100)].copy()
        g["training_rank"] = g.MAPE_pct.rank(method="first").astype(int)
        base = float(g.loc[g.tau_star_ms.eq(0), "MAPE_pct"].iloc[0])
        g["improvement_pp"] = base - g.MAPE_pct
        g["selected"] = g.training_rank.eq(1)
        rows.append(g.sort_values(["training_rank", "tau_star_ms"]))
    return pd.concat(rows, ignore_index=True)


def make_plot(metrics: pd.DataFrame, selection: pd.DataFrame) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, scope in zip(axes, ["Training 21", "Later-redigitized 30"]):
        for model, g in metrics[metrics.scope.eq(scope)].groupby("model"):
            ax.plot(g.tau_star_ms, g.MAPE_pct, marker="o", label=model)
            tau = float(selection[(selection.model.eq(model)) & selection.selected].tau_star_ms.iloc[0])
            ax.axvline(tau, linestyle="--", alpha=.35)
        ax.set_title(scope); ax.set_xlabel(r"$\tau_*$ (ms)"); ax.grid(alpha=.25)
    axes[0].set_ylabel("MAPE (%)"); axes[0].legend()
    fig.suptitle(r"L3-1 $K_{in}=0.15$: derivative-only time response")
    fig.tight_layout(); fig.savefig(OUT / "L31_K015_2BE_2BR_p2_sensitivity.png", dpi=180); plt.close(fig)


def report(metrics: pd.DataFrame, selection: pd.DataFrame, audit: pd.DataFrame) -> None:
    lines = [
        "# L3-1入口局部阻力系数K_in=0.15敏感性：2B-E与2B-R（p=2）", "",
        "本轮仅重算L3-1。epsilon=25 μm、Colebrook摩擦、B=0.0523及其余SEG闭合不变。时间响应只乘入Henry临界条件第二项，x_t与轴向品质不变。未读取formal Henry 21。", "",
        "## Training 21重新选参", "",
        "|模型|最优tau_star/ms|Training MAPE/%|Bias/%|较本次K=0.15 SEG改善/百分点|Later30 MAPE/%|成功率/%|", "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for model in MODELS:
        s = selection[(selection.model.eq(model)) & selection.selected].iloc[0]
        later = metrics[(metrics.model.eq(model)) & metrics.scope.eq("Later-redigitized 30") & metrics.tau_star_ms.eq(s.tau_star_ms)].iloc[0]
        lines.append(f"|{model}|{s.tau_star_ms:g}|{s.MAPE_pct:.3f}|{s.Bias_pct:.3f}|{s.improvement_pp:.3f}|{later.MAPE_pct:.3f}|{later.success_rate_applicable_pct:.1f}|")
    lines += ["", "## 完整Training扫描", "", "|模型|tau_star/ms|MAPE/%|Bias/%|改善/百分点|排名|", "|---|---:|---:|---:|---:|---:|"]
    for model in MODELS:
        for _, r in selection[selection.model.eq(model)].sort_values("tau_star_ms").iterrows():
            lines.append(f"|{model}|{r.tau_star_ms:g}|{r.MAPE_pct:.3f}|{r.Bias_pct:.3f}|{r.improvement_pp:.3f}|{int(r.training_rank)}|")
    lines += ["", "## 数值审计", "", f"正反扫描审计共{len(audit)}条；可能多根{int(audit.possible_multiple_root.sum())}条，状态不一致{int(audit.status_mismatch.sum())}条，分支不一致{int(audit.branch_mismatch.sum())}条。最终结果采用管内根优先、同类根残差较小者优先的确定性规则。", ""]
    (OUT / "L31_K015_report_CN.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frame, training = inputs()
    all_points, audits = [], []
    for model in MODELS:
        fwd = solve_grid(frame, model, "ascending")
        rev = solve_grid(frame, model, "descending")
        final = attach_baseline(reconcile(fwd, rev))
        all_points.append(final)
        a = root_audit(fwd, rev); a.insert(0, "model", model); audits.append(a)
    points = pd.concat(all_points, ignore_index=True)
    audit = pd.concat(audits, ignore_index=True)
    metrics = all_metrics(points, training)
    selection = select(metrics)
    points.to_csv(OUT / "L31_K015_all_points_2BE_2BR_p2.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUT / "L31_K015_metrics.csv", index=False, encoding="utf-8-sig")
    selection.to_csv(OUT / "L31_K015_training_selection.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / "L31_K015_root_path_audit.csv", index=False, encoding="utf-8-sig")
    make_plot(metrics, selection)
    report(metrics, selection, audit)
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "scope": "L3-1 only; Training21 selection and later-redigitized30 evaluation",
        "K_entry": 0.15, "epsilon_m": 25e-6, "friction": "Colebrook", "formal21_used": False,
        "tau_star_ms": list(TAUS_MS), "models": ["2B-E", "2B-R_p2"],
        "input_sha256": sha256(DATA / "L31_later30_inputs_K015.csv"),
        "selected": {r.model: float(r.tau_star_ms) for r in selection[selection.selected].itertuples()},
        "point_rows": len(points), "root_audit_rows": len(audit),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
