"""Run Henry1970+SEG Stage-2B time-scale N experiment."""

from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import shutil

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from model import B_HENRY, ForwardCase, TimeScaleNSolver


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"
HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")

FROZEN_SOURCE = HF_ROOT / "N_change_time_stage2A" / "data" / "frozen_inputs.csv"
FROZEN_MANIFEST_SOURCE = (
    HF_ROOT / "N_change_time_stage2A" / "data" / "frozen_inputs_manifest_parent.json"
)
L31_SELECTED21_SOURCE = HF_ROOT / "SEG_change" / "outputs" / "L3_1_21point_predictions.csv"
L31_FORMAL21_SOURCE = (
    HF_ROOT / "DEM_2017_Reproduction" / "data" / "henry1970_hydraulic_frozen735.csv"
)

P2 = 2.0
TAU_STAR_MS = (0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0)
SUCCESS = {"OK", "OK_NO_INTERNAL_FLASH"}
FACILITIES = (
    "L3-1",
    "Marviken",
    "Park",
    "Sozzi Nozzle 2 (screened Fig. 5)",
    "Sozzi Nozzle 3",
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def freeze_inputs() -> tuple[pd.DataFrame, pd.DataFrame, set[str]]:
    DATA.mkdir(parents=True, exist_ok=True)
    target = DATA / "frozen_inputs_670.csv"
    shutil.copy2(FROZEN_SOURCE, target)
    shutil.copy2(FROZEN_MANIFEST_SOURCE, DATA / "frozen_inputs_manifest_parent.json")
    if sha256(target) != sha256(FROZEN_SOURCE):
        raise RuntimeError("670-point frozen snapshot hash mismatch")
    frame = pd.read_csv(target)
    expected = {
        "L3-1": 30,
        "Marviken": 546,
        "Park": 32,
        "Sozzi Nozzle 2 (screened Fig. 5)": 56,
        "Sozzi Nozzle 3": 6,
    }
    if len(frame) != 670 or frame.point_key.nunique() != 670:
        raise RuntimeError("expected 670 unique primary frozen points")
    if frame.facility.value_counts().to_dict() != expected:
        raise RuntimeError("unexpected primary facility counts")

    selected21 = set(
        pd.read_csv(L31_SELECTED21_SOURCE, usecols=["point_key"])
        .point_key.drop_duplicates()
        .astype(str)
    )
    if len(selected21) != 21 or not selected21.issubset(set(frame.point_key)):
        raise RuntimeError("the selected 21-point L3-1 set is not a subset of the 30-point set")
    pd.DataFrame({"point_key": sorted(selected21)}).to_csv(
        DATA / "l31_selected21_keys.csv", index=False, encoding="utf-8-sig"
    )

    old = pd.read_csv(L31_FORMAL21_SOURCE)
    old = old[old.source.eq("LOFT_L3-1")].copy()
    if len(old) != 21:
        raise RuntimeError("expected 21 formal L3-1 rows in frozen735")
    formal = pd.DataFrame(
        {
            "point_key": "L3-1-formal21|" + old.geometry_id.astype(str) + "|" + old.run_id.astype(str),
            "source": "LOFT_L3_1_FORMAL21",
            "source_display": "L3-1 formal Henry 21",
            "facility": "L3-1 formal Henry 21",
            "geometry_id": old.geometry_id,
            "experiment_id": "LOFT_L3-1_23_43s",
            "run_id": old.run_id,
            "time_s": old.time_s,
            "entrance": "slightly_rounded",
            "data_quality_tag": old.data_quality_tag,
            "validation_subset": old.validation_subset,
            "P0_Pa": old.P0_Pa,
            "T0_K": old.T0_K,
            "Pb_Pa": old.Pb_Pa,
            "D_m": old.D_m,
            "L_m": old.L_m,
            "L_channel_m": old.L_m,
            "L_hydraulic_m": old.L_m,
            "epsilon_m": 25.0e-6,
            "K_entry": 0.23,
            "K_method": "PROJECT_FROZEN_SLIGHTLY_ROUNDED_K0P23_2026_10_21",
            "G_exp": old.G_exp_kgm2s,
            "input_applicable": True,
            "friction_mode": "COLEBROOK_FROM_EPSILON",
            "f_D_fixed": np.nan,
            "initial_G": old.G_H1970_HYD_kgm2s,
            "initial_Pc": old.Pc_H1970_HYD_Pa,
            "source_snapshot": str(L31_FORMAL21_SOURCE),
            "source_scope_note": (
                "Formal 23-43 s integer-second Henry validation series; independent of the later 30-point redigitization"
            ),
        }
    )
    formal.to_csv(DATA / "l31_formal21_inputs.csv", index=False, encoding="utf-8-sig")
    return frame, formal, selected21


def case_from_row(row) -> ForwardCase:
    epsilon = float(row.epsilon_m) if pd.notna(row.epsilon_m) else math.nan
    f_fixed = float(row.f_D_fixed) if pd.notna(row.f_D_fixed) else None
    return ForwardCase(
        P0=float(row.P0_Pa),
        T0=float(row.T0_K),
        Pb=float(row.Pb_Pa),
        D=float(row.D_m),
        L_channel=float(row.L_channel_m),
        L_hydraulic=float(row.L_hydraulic_m),
        epsilon=epsilon,
        K_entry=float(row.K_entry),
        friction_mode=str(row.friction_mode),
        f_D_fixed=f_fixed,
    )


def initial_guess(row) -> tuple[float, float]:
    # Experimental mass flux is deliberately excluded from all prediction inputs.
    for name in ("old_SEG_G", "initial_G"):
        if hasattr(row, name):
            value = getattr(row, name)
            if pd.notna(value) and float(value) > 0.0:
                G0 = float(value)
                break
    else:
        G0 = 50_000.0
    for name in ("old_SEG_Pc", "initial_Pc"):
        if hasattr(row, name):
            value = getattr(row, name)
            if pd.notna(value) and float(value) > 0.0:
                Pc0 = float(value)
                break
    else:
        Pc0 = 0.5 * float(row.P0_Pa)
    return G0, Pc0


def base_record(row, *, p: float, tau_star_ms: float, dataset_scope: str) -> dict[str, object]:
    return {
        "dataset_scope": dataset_scope,
        "point_key": row.point_key,
        "source": row.source,
        "source_display": row.source_display,
        "facility": row.facility,
        "geometry_id": row.geometry_id,
        "experiment_id": row.experiment_id,
        "run_id": row.run_id,
        "time_s": row.time_s,
        "entrance": row.entrance,
        "data_quality_tag": row.data_quality_tag,
        "validation_subset": row.validation_subset,
        "p": p,
        "tau_star_ms": tau_star_ms,
        "B": B_HENRY,
        "P0_Pa": row.P0_Pa,
        "T0_K": row.T0_K,
        "Pb_Pa": row.Pb_Pa,
        "D_m": row.D_m,
        "L_m": row.L_m,
        "L_channel_m": row.L_channel_m,
        "L_hydraulic_m": row.L_hydraulic_m,
        "L_over_D": float(row.L_channel_m) / float(row.D_m),
        "epsilon_m": row.epsilon_m,
        "K_entry": row.K_entry,
        "K_method": row.K_method,
        "friction_mode": row.friction_mode,
        "f_D_fixed": row.f_D_fixed,
        "G_exp_kgm2s": row.G_exp,
        "input_applicable": bool(row.input_applicable),
    }


def solve_grid(
    inputs: pd.DataFrame,
    *,
    p: float,
    tau_values_ms: tuple[float, ...],
    direction: str,
    dataset_scope: str,
) -> pd.DataFrame:
    if direction not in {"ascending", "descending"}:
        raise ValueError(direction)
    order = tuple(sorted(tau_values_ms, reverse=direction == "descending"))
    solvers = {tau: TimeScaleNSolver(tau_star_s=tau / 1000.0, p=p) for tau in order}
    records: list[dict[str, object]] = []
    for i, row in enumerate(inputs.itertuples(index=False), start=1):
        if i == 1 or i % 50 == 0 or i == len(inputs):
            print(
                f"{dataset_scope} p={p:g} {direction} point {i}/{len(inputs)}: {row.run_id}",
                flush=True,
            )
        G0, Pc0 = initial_guess(row)
        point_records: dict[float, dict[str, object]] = {}
        for tau_ms in order:
            rec = base_record(row, p=p, tau_star_ms=tau_ms, dataset_scope=dataset_scope)
            rec["sweep_direction"] = direction
            if not bool(row.input_applicable):
                rec.update(
                    {
                        "status": "NOT_APPLICABLE_INLET_NOT_SUBCOOLED",
                        "warning": "P0<=Psat(T0); liquid-inlet SEG assumptions are violated",
                        "position_regime": "INLET_NOT_SUBCOOLED",
                    }
                )
                point_records[tau_ms] = rec
                continue
            case = case_from_row(row)
            result = solvers[tau_ms].solve(
                case, G_initial=G0, Pc_initial=Pc0, variant="SEG"
            )
            rec.update(
                {
                    "status": result.status,
                    "warning": result.warning,
                    "solver_residual_norm": result.residual_norm,
                    "solver_nfev": result.nfev,
                }
            )
            if result.trial is None:
                rec["position_regime"] = "FAILED_NO_TRIAL"
            else:
                trial = result.trial
                rec.update(asdict(trial))
                rec["relative_error_pct"] = 100.0 * (
                    trial.G / float(row.G_exp) - 1.0
                )
                rec["L_dev_over_D"] = trial.L_dev / case.D
                rec["pressure_residual_normalized"] = trial.pressure_residual / case.P0
                rec.update(solvers[tau_ms].diagnostics(case, trial))
                rec["rho_l0_kgm3"] = 1.0 / solvers[tau_ms].properties.state_PT(
                    case.P0, case.T0
                ).v
                if result.status == "OK_NO_INTERNAL_FLASH":
                    rec["position_regime"] = "NO_INTERNAL_FLASH_LN_GE_L"
                elif trial.l_n_raw < 0.0:
                    rec["position_regime"] = "RAW_LN_LT_0_CLAMPED_TO_0"
                else:
                    rec["position_regime"] = "INTERNAL_FLASH_0_LE_LN_LT_L"
                rec["onset_pressure_contradiction"] = bool(
                    trial.l_n_raw < 0.0 and rec.get("Pstart_below_Pn", False)
                )
                if result.status in SUCCESS:
                    G0, Pc0 = trial.G, trial.Pc
            point_records[tau_ms] = rec
        records.extend(point_records[tau] for tau in tau_values_ms)
    return pd.DataFrame(records)


def attach_baseline_ratios(results: pd.DataFrame) -> pd.DataFrame:
    base = results[results.tau_star_ms.eq(0.0)][["point_key", "p", "G"]].rename(
        columns={"G": "G_tau0_kgm2s"}
    )
    out = results.merge(base, on=["point_key", "p"], how="left")
    out["Gc_new_over_Gc_old"] = out.G / out.G_tau0_kgm2s
    out["Gc_change_vs_tau0_pct"] = 100.0 * (out.Gc_new_over_Gc_old - 1.0)
    return out


def root_audit(forward: pd.DataFrame, reverse: pd.DataFrame) -> pd.DataFrame:
    cols = ["point_key", "p", "tau_star_ms", "status", "G", "Pc", "position_regime"]
    left = forward[cols].rename(
        columns={c: f"{c}_forward" for c in cols if c not in {"point_key", "p", "tau_star_ms"}}
    )
    right = reverse[cols].rename(
        columns={c: f"{c}_reverse" for c in cols if c not in {"point_key", "p", "tau_star_ms"}}
    )
    out = left.merge(right, on=["point_key", "p", "tau_star_ms"], how="outer")
    both = out.status_forward.isin(SUCCESS) & out.status_reverse.isin(SUCCESS)
    out["G_relative_difference"] = np.where(
        both,
        (out.G_forward - out.G_reverse).abs()
        / np.maximum(out.G_forward.abs(), out.G_reverse.abs()),
        np.nan,
    )
    out["Pc_relative_difference"] = np.where(
        both,
        (out.Pc_forward - out.Pc_reverse).abs()
        / np.maximum(out.Pc_forward.abs(), out.Pc_reverse.abs()),
        np.nan,
    )
    out["status_mismatch"] = out.status_forward.fillna("") != out.status_reverse.fillna("")
    out["branch_mismatch"] = (
        out.position_regime_forward.fillna("") != out.position_regime_reverse.fillna("")
    )
    out["possible_multiple_root"] = both & (
        (out.G_relative_difference > 1e-5) | (out.Pc_relative_difference > 1e-5)
    )
    return out


def metric_row(frame: pd.DataFrame, label: str) -> dict[str, object]:
    applicable = frame.input_applicable.eq(True)
    success = applicable & frame.status.isin(SUCCESS) & frame.relative_error_pct.notna()
    err = frame.loc[success, "relative_error_pct"].astype(float)
    return {
        "scope": label,
        "p": frame.p.iloc[0] if len(frame) else math.nan,
        "tau_star_ms": frame.tau_star_ms.iloc[0] if len(frame) else math.nan,
        "n_total": len(frame),
        "n_applicable": int(applicable.sum()),
        "n_success": int(success.sum()),
        "success_rate_applicable_pct": 100.0 * success.sum() / max(1, applicable.sum()),
        "MAPE_pct": err.abs().mean() if len(err) else math.nan,
        "Bias_pct": err.mean() if len(err) else math.nan,
        "RMSE_relative_pct": math.sqrt(float(np.mean(err**2))) if len(err) else math.nan,
        "Phi_min": frame.loc[success, "Phi"].min(),
        "Phi_median": frame.loc[success, "Phi"].median(),
        "Phi_max": frame.loc[success, "Phi"].max(),
        "G_ratio_mean": frame.loc[success, "Gc_new_over_Gc_old"].mean(),
        "G_ratio_median": frame.loc[success, "Gc_new_over_Gc_old"].median(),
        "G_ratio_min": frame.loc[success, "Gc_new_over_Gc_old"].min(),
        "G_ratio_max": frame.loc[success, "Gc_new_over_Gc_old"].max(),
        "failed_applicable": int((applicable & ~frame.status.isin(SUCCESS)).sum()),
    }


def metrics_table(
    results: pd.DataFrame, selected21: set[str], formal: bool = False
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for (p, tau), group in results.groupby(["p", "tau_star_ms"], sort=True):
        if formal:
            rows.append(metric_row(group, "L3-1 formal Henry 21 (23-43 s)"))
            continue
        for facility in FACILITIES:
            rows.append(metric_row(group[group.facility.eq(facility)], facility))
        rows.append(metric_row(group[group.point_key.isin(selected21)], "L3-1 selected 21 of later 30"))
        rows.append(metric_row(group[group.facility.eq("L3-1")], "L3-1 later redigitized 30"))
    return pd.DataFrame(rows)


def acceptance_table(metrics: pd.DataFrame) -> pd.DataFrame:
    p2 = metrics[metrics.p.eq(P2)].copy()
    base = p2[p2.tau_star_ms.eq(0.0)].set_index("scope")
    rows = []
    non_l3 = FACILITIES[1:]
    for tau in TAU_STAR_MS:
        now = p2[p2.tau_star_ms.eq(tau)].set_index("scope")
        l3_scope = "L3-1 selected 21 of later 30"
        l3_improvement = base.at[l3_scope, "MAPE_pct"] - now.at[l3_scope, "MAPE_pct"]
        degradations = {
            facility: now.at[facility, "MAPE_pct"] - base.at[facility, "MAPE_pct"]
            for facility in non_l3
        }
        stability = all(
            now.at[facility, "success_rate_applicable_pct"]
            >= base.at[facility, "success_rate_applicable_pct"] - 1e-10
            for facility in FACILITIES
        )
        rows.append(
            {
                "p": P2,
                "tau_star_ms": tau,
                "L31_selected21_MAPE_improvement_pp": l3_improvement,
                "max_nonL31_MAPE_degradation_pp": max(degradations.values()),
                **{f"MAPE_degradation_pp__{k}": v for k, v in degradations.items()},
                "L31_pass_ge_10pp": l3_improvement >= 10.0,
                "nonL31_pass_each_le_2pp": max(degradations.values()) <= 2.0,
                "stability_not_lower": stability,
                "acceptance_pass": (
                    l3_improvement >= 10.0
                    and max(degradations.values()) <= 2.0
                    and stability
                ),
            }
        )
    return pd.DataFrame(rows)


def equal_weight_metrics(metrics: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (p, tau), g in metrics[metrics.scope.isin(FACILITIES)].groupby(
        ["p", "tau_star_ms"], sort=True
    ):
        for scope, facilities in (
            ("ALL_5_FACILITIES_EQUAL_WEIGHT", FACILITIES),
            ("NON_L31_4_FACILITIES_EQUAL_WEIGHT", FACILITIES[1:]),
        ):
            x = g[g.scope.isin(facilities)]
            rows.append(
                {
                    "scope": scope,
                    "p": p,
                    "tau_star_ms": tau,
                    "facility_count": len(x),
                    "MAPE_pct": x.MAPE_pct.mean(),
                    "Bias_pct": x.Bias_pct.mean(),
                    "mean_abs_facility_Bias_pct": x.Bias_pct.abs().mean(),
                    "success_rate_applicable_pct": x.success_rate_applicable_pct.mean(),
                }
            )
    return pd.DataFrame(rows)


def branch_summary(results: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (facility, p, tau), g in results.groupby(
        ["facility", "p", "tau_star_ms"], sort=False
    ):
        applicable = g.input_applicable.eq(True)
        success = applicable & g.status.isin(SUCCESS)
        rows.append(
            {
                "facility": facility,
                "p": p,
                "tau_star_ms": tau,
                "n_total": len(g),
                "n_applicable": int(applicable.sum()),
                "n_success": int(success.sum()),
                "raw_ln_negative": int((success & g.raw_ln_negative.eq(True)).sum()),
                "Pstart_below_Pn": int((success & g.Pstart_below_Pn.eq(True)).sum()),
                "raw_ln_negative_and_Pstart_below_Pn": int(
                    (success & g.onset_pressure_contradiction.eq(True)).sum()
                ),
                "no_internal_flash": int(
                    (success & g.position_regime.eq("NO_INTERNAL_FLASH_LN_GE_L")).sum()
                ),
                "internal_flash": int(
                    (success & g.position_regime.eq("INTERNAL_FLASH_0_LE_LN_LT_L")).sum()
                ),
                "failed": int((applicable & ~g.status.isin(SUCCESS)).sum()),
                "invalid_inlet": int((~applicable).sum()),
            }
        )
    return pd.DataFrame(rows)


def fixed_common_metrics(results: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for facility in FACILITIES:
        f = results[results.facility.eq(facility)]
        scenarios = f[["p", "tau_star_ms"]].drop_duplicates()
        required = len(scenarios)
        ok_counts = (
            f[f.status.isin(SUCCESS)].groupby("point_key").size().rename("n_success")
        )
        keys = set(ok_counts[ok_counts.eq(required)].index)
        for (p, tau), g in f.groupby(["p", "tau_star_ms"], sort=True):
            common = g[g.point_key.isin(keys)]
            row = metric_row(common, facility)
            row["common_sample_n"] = len(keys)
            rows.append(row)
    return pd.DataFrame(rows)


def select_sozzi_overlap(baseline: pd.DataFrame, selected21: set[str]) -> pd.DataFrame:
    l3 = baseline[baseline.point_key.isin(selected21) & baseline.status.isin(SUCCESS)]
    lo, hi = l3.tau_nom_pred_s.min(), l3.tau_nom_pred_s.max()
    soz = baseline[
        baseline.facility.eq("Sozzi Nozzle 2 (screened Fig. 5)")
        & baseline.status.isin(SUCCESS)
        & baseline.tau_nom_pred_s.between(lo, hi, inclusive="both")
    ].copy()
    soz["L31_tau_min_s"] = lo
    soz["L31_tau_max_s"] = hi
    return soz


def continuity_audit(results: pd.DataFrame) -> pd.DataFrame:
    rows = []
    p2 = results[results.p.eq(P2)].sort_values(["point_key", "tau_star_ms"])
    for key, g in p2.groupby("point_key", sort=False):
        prev = None
        for row in g.itertuples(index=False):
            if prev is None:
                prev = row
                continue
            both = prev.status in SUCCESS and row.status in SUCCESS
            jump = abs(row.G / prev.G - 1.0) if both else math.nan
            rows.append(
                {
                    "point_key": key,
                    "facility": row.facility,
                    "tau_star_ms_from": prev.tau_star_ms,
                    "tau_star_ms_to": row.tau_star_ms,
                    "status_from": prev.status,
                    "status_to": row.status,
                    "branch_from": prev.position_regime,
                    "branch_to": row.position_regime,
                    "G_relative_step": jump,
                    "status_changed": prev.status != row.status,
                    "branch_changed": prev.position_regime != row.position_regime,
                    "large_step_gt_20pct": bool(both and jump > 0.20),
                }
            )
            prev = row
    return pd.DataFrame(rows)


def make_plots(
    results: pd.DataFrame,
    metrics: pd.DataFrame,
    acceptance: pd.DataFrame,
    selected21: set[str],
    sozzi7_keys: set[str],
    candidate_tau: float | None,
) -> None:
    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
            "axes.unicode_minus": False,
            "figure.dpi": 150,
            "savefig.dpi": 180,
        }
    )
    colors = dict(zip(FACILITIES, ["#C44E52", "#4C72B0", "#55A868", "#8172B2", "#CCB974"]))
    p2m = metrics[metrics.p.eq(P2) & metrics.scope.isin(FACILITIES)]
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    for facility in FACILITIES:
        g = p2m[p2m.scope.eq(facility)].sort_values("tau_star_ms")
        ax.plot(g.tau_star_ms, g.MAPE_pct, marker="o", label=facility, color=colors[facility])
    ax.set(xlabel=r"$\tau_*$ (ms)", ylabel="MAPE (%)", title="2B-1: p=2 facility MAPE")
    ax.grid(alpha=0.25); ax.legend(fontsize=8, ncol=2); fig.tight_layout()
    fig.savefig(OUT / "01_p2_facility_MAPE.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    for scope, style in [
        ("L3-1 later redigitized 30", "-"),
        ("L3-1 selected 21 of later 30", "--"),
    ]:
        g = metrics[metrics.p.eq(P2) & metrics.scope.eq(scope)].sort_values("tau_star_ms")
        ax.plot(g.tau_star_ms, g.MAPE_pct, marker="o", linestyle=style, label=scope)
    ax.axhline(
        metrics[(metrics.p.eq(P2)) & metrics.scope.eq("L3-1 selected 21 of later 30") & metrics.tau_star_ms.eq(0)].MAPE_pct.iloc[0] - 10,
        color="#555555", linestyle=":", label="selected-21 acceptance target"
    )
    ax.set(xlabel=r"$\tau_*$ (ms)", ylabel="MAPE (%)", title="L3-1 later 30 and its selected 21 subset")
    ax.grid(alpha=0.25); ax.legend(fontsize=8); fig.tight_layout()
    fig.savefig(OUT / "02_L31_later_sets_MAPE.png"); plt.close(fig)

    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    tau_grid = np.logspace(-4.5, -1.0, 400)
    for tau_ms in TAU_STAR_MS[1:]:
        phi = 1.0 / (1.0 + ((tau_ms / 1000.0) / tau_grid) ** 2)
        ax.plot(tau_grid * 1000.0, phi, linewidth=1.1, label=f"tau*={tau_ms:g} ms")
    ax.set_xscale("log")
    ax.set(xlabel=r"$\tau_{nom}$ (ms)", ylabel=r"$\Phi$", title="p=2 time-scale response")
    ax.grid(alpha=0.25); ax.legend(fontsize=7, ncol=2); fig.tight_layout()
    fig.savefig(OUT / "03_Phi_vs_tau_nom.png"); plt.close(fig)

    if candidate_tau is not None:
        c = results[results.p.eq(P2) & results.tau_star_ms.eq(candidate_tau) & results.status.isin(SUCCESS)]
        fig, ax = plt.subplots(figsize=(8.8, 5.2))
        data = [c[c.facility.eq(f)].Phi.dropna().to_numpy() for f in FACILITIES]
        ax.boxplot(data, tick_labels=["L3-1", "Marviken", "Park", "Sozzi N2", "Sozzi N3"], showfliers=False)
        ax.set(ylabel=r"$\Phi$", title=f"Accuracy-feasible diagnostic (not accepted): p=2, tau*={candidate_tau:g} ms")
        ax.grid(axis="y", alpha=0.25); fig.tight_layout()
        fig.savefig(OUT / "04_candidate_Phi_distribution.png"); plt.close(fig)

        fig, ax = plt.subplots(figsize=(8.8, 5.2))
        data = [c[c.facility.eq(f)].Gc_new_over_Gc_old.dropna().to_numpy() for f in FACILITIES]
        ax.boxplot(data, tick_labels=["L3-1", "Marviken", "Park", "Sozzi N2", "Sozzi N3"], showfliers=False)
        ax.axhline(1.0, color="#444444", linewidth=1)
        ax.set(ylabel=r"$G_{new}/G_{\tau_*=0}$", title=f"Accuracy-feasible diagnostic (not accepted): p=2, tau*={candidate_tau:g} ms")
        ax.grid(axis="y", alpha=0.25); fig.tight_layout()
        fig.savefig(OUT / "05_candidate_G_ratio.png"); plt.close(fig)

    s7 = results[results.p.eq(P2) & results.point_key.isin(sozzi7_keys) & results.status.isin(SUCCESS)]
    fig, ax = plt.subplots(figsize=(8.6, 5.2))
    for key, g in s7.groupby("point_key"):
        ax.plot(g.tau_star_ms, g.relative_error_pct, marker="o", linewidth=1, alpha=0.8, label=key.split("|")[-1])
    ax.axhline(0, color="#444444", linewidth=1)
    ax.set(xlabel=r"$\tau_*$ (ms)", ylabel="Relative error (%)", title="Seven Sozzi points overlapping L3-1 residence times")
    ax.grid(alpha=0.25); ax.legend(fontsize=6, ncol=2); fig.tight_layout()
    fig.savefig(OUT / "06_Sozzi7_overlap_errors.png"); plt.close(fig)

    sensitivity_taus = sorted(
        set(results.loc[results.p.ne(P2) & results.tau_star_ms.gt(0.0), "tau_star_ms"])
    )
    if sensitivity_taus:
        fig, axes = plt.subplots(1, len(sensitivity_taus), figsize=(6.0 * len(sensitivity_taus), 5.0), squeeze=False)
        for ax, tau in zip(axes[0], sensitivity_taus):
            subset = metrics[
                metrics.tau_star_ms.eq(tau)
                & metrics.scope.isin(("L3-1 selected 21 of later 30", *FACILITIES[1:]))
            ]
            for scope in ("L3-1 selected 21 of later 30", *FACILITIES[1:]):
                g = subset[subset.scope.eq(scope)].sort_values("p")
                ax.plot(g.p, g.MAPE_pct, marker="o", label=scope)
            ax.set(xlabel="p", ylabel="MAPE (%)", title=f"tau*={tau:g} ms")
            ax.set_xticks([1, 2, 3]); ax.grid(alpha=0.25)
        axes[0, -1].legend(fontsize=7)
        fig.suptitle("2B-2 exponent sensitivity")
        fig.tight_layout()
        fig.savefig(OUT / "07_p_sensitivity_MAPE.png"); plt.close(fig)


def fmt(value: object, digits: int = 3) -> str:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "NA"
    return f"{number:.{digits}f}" if math.isfinite(number) else "NA"


def write_report(
    results: pd.DataFrame,
    formal_results: pd.DataFrame,
    metrics: pd.DataFrame,
    formal_metrics: pd.DataFrame,
    equal_weight: pd.DataFrame,
    acceptance: pd.DataFrame,
    root: pd.DataFrame,
    continuity: pd.DataFrame,
    branch: pd.DataFrame,
    sozzi7: pd.DataFrame,
    selected21: set[str],
    candidate_tau: float | None,
    sensitivity_taus: tuple[float, ...],
) -> None:
    p2m = metrics[metrics.p.eq(P2)]
    root_multi = int(root.possible_multiple_root.sum())
    root_status = int(root.status_mismatch.sum())
    large_jumps = int(continuity.large_step_gt_20pct.sum())
    branch_changes = int(continuity.branch_changed.sum())
    passed = acceptance[acceptance.acceptance_pass.eq(True)]
    verdict = "GO" if candidate_tau is not None else "NO-GO"
    lines = [
        "# Henry1970+SEG 第二阶段2B：单一时间尺度 N 修正",
        "",
        "## 1. 冻结范围与实现",
        "",
        f"- 主数据库：670个唯一点；B={B_HENRY}。",
        "- 2B-1完整扫描：p=2，tau_star=0、0.5、1、1.5、2、2.5、3、4、5 ms。",
        "- tau_nom=rho_l0*L/Gc，其中Gc是当前联合迭代预测值；G_exp只用于事后误差，不进入任何预测初值、闭合或水力项。",
        "- N_eff=N_H*Phi；Henry局部导数保持N_eff*dxE/dPc，没有对N_eff求全导数。",
        "- 轴向两相摩擦使用同一全局Phi(Gc)，但每个轴向节点的N_H仍按该点局部xE计算。",
        "- 原SEG、H0和2A目录均未修改。",
        "",
        "## 2. L3-1数据口径",
        "",
        "1. 主库中的后期重新数字化30点：约26.20–129.86 s，K=0.5、固定Darcy f_D=0.015；计入670点主统计。",
        "2. 上述30点中的21点评价子集：由SEG_change既有point_key清单冻结；只作同口径验收，不重复加入总体点数。",
        "3. 正式Henry验证21点：23–43 s整数秒序列，来自frozen735快照，K=0.15、epsilon=25 um；作为独立外部核对，不并入670点指标。",
        "",
        "## 3. p=2各设施结果",
        "",
        "|设施|tau_star/ms|MAPE/%|Bias/%|成功率/%|Phi中位数|Gnew/Gold中位数|",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for facility in FACILITIES:
        for row in p2m[p2m.scope.eq(facility)].sort_values("tau_star_ms").itertuples(index=False):
            lines.append(
                f"|{facility}|{row.tau_star_ms:g}|{fmt(row.MAPE_pct)}|{fmt(row.Bias_pct)}|{fmt(row.success_rate_applicable_pct,1)}|{fmt(row.Phi_median,4)}|{fmt(row.G_ratio_median,4)}|"
            )
    lines += [
        "",
        "## 4. L3-1三种口径",
        "",
        "|口径|tau_star/ms|MAPE/%|Bias/%|成功率/%|",
        "|---|---:|---:|---:|---:|",
    ]
    for scope in ("L3-1 selected 21 of later 30", "L3-1 later redigitized 30"):
        for row in p2m[p2m.scope.eq(scope)].sort_values("tau_star_ms").itertuples(index=False):
            lines.append(
                f"|{scope}|{row.tau_star_ms:g}|{fmt(row.MAPE_pct)}|{fmt(row.Bias_pct)}|{fmt(row.success_rate_applicable_pct,1)}|"
            )
    for row in formal_metrics[formal_metrics.p.eq(P2)].sort_values("tau_star_ms").itertuples(index=False):
        lines.append(
            f"|{row.scope}|{row.tau_star_ms:g}|{fmt(row.MAPE_pct)}|{fmt(row.Bias_pct)}|{fmt(row.success_rate_applicable_pct,1)}|"
        )
    lines += [
        "",
        "## 5. 验收判据",
        "",
        "|tau_star/ms|L3-1 21点改善/百分点|其余设施最大恶化/百分点|L3通过|其余通过|稳定性通过|总通过|",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in acceptance.itertuples(index=False):
        lines.append(
            f"|{row.tau_star_ms:g}|{fmt(row.L31_selected21_MAPE_improvement_pp)}|{fmt(row.max_nonL31_MAPE_degradation_pp)}|{row.L31_pass_ge_10pp}|{row.nonL31_pass_each_le_2pp}|{row.stability_not_lower}|{row.acceptance_pass}|"
        )
    lines += [
        "",
        "## 6. 多根、连续性和分支",
        "",
        f"p=2采用tau_star正向和反向两套延续扫描；两套扫描的可能多根标记为{root_multi}，状态不一致为{root_status}。相邻tau_star档位中，Gc跳变超过20%的记录为{large_jumps}，分支改变记录为{branch_changes}。",
        "",
        "每个单次求解内部还保留原SEG的四组确定性多起点。正反扫描一致不能构成数学上的全局唯一性证明，但能排查本参数区间内的路径依赖和明显多根。",
        "",
        "分支统计（raw ln<0、Pstart<Pn、无管内闪蒸、失败）见Stage2B_branch_summary.csv；逐点状态保留在主CSV，没有通过删点改善MAPE。",
        "",
        "## 7. Sozzi停留时间重叠",
        "",
        f"tau_star=0基准下，严格按L3-1后期21点模型预测tau_nom范围筛得Sozzi Nozzle 2重叠点{len(sozzi7)}个。它们的完整扫描结果单独输出；这7点参与Sozzi总体指标，没有被剔除。",
        "",
        "## 8. 2B-2敏感性",
        "",
    ]
    if not sensitivity_taus:
        lines.append("p=2没有精度可行候选，因此没有启动p=1、3敏感性计算。")
    else:
        lines.append(
            "p=2中通过两项精度门槛、但不一定通过稳定性门槛的候选为"
            + "、".join(f"{tau:g} ms" for tau in sensitivity_taus)
            + "。为判断函数形状是否改善边界稳定性，在这些共同tau_star上计算p=1和p=3；最终验收仍使用全部三项条件。"
        )
        lines += [
            "",
            "|p|tau_star/ms|L3-1 21点MAPE/%|Marviken/%|Park/%|Sozzi N2/%|Sozzi N3/%|",
            "|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for tau in sensitivity_taus:
            for p in (1.0, 2.0, 3.0):
                vals = metrics[metrics.p.eq(p) & metrics.tau_star_ms.eq(tau)].set_index("scope")
                lines.append(
                    f"|{p:g}|{tau:g}|{fmt(vals.at['L3-1 selected 21 of later 30','MAPE_pct'])}|{fmt(vals.at['Marviken','MAPE_pct'])}|{fmt(vals.at['Park','MAPE_pct'])}|{fmt(vals.at['Sozzi Nozzle 2 (screened Fig. 5)','MAPE_pct'])}|{fmt(vals.at['Sozzi Nozzle 3','MAPE_pct'])}|"
                )
    lines += [
        "",
        "## 9. GO/NO-GO",
        "",
        f"**{verdict}。** " + (
            f"p=2、tau_star={candidate_tau:g} ms满足预设验收；它是跨设施共同参数，不是L3-1专用系数。建议下一阶段先验证独立数据和不确定度，再讨论公式推广。"
            if candidate_tau is not None
            else "扫描范围内没有共同参数同时满足L3-1改善、其余设施保护和稳定性三项要求，不建议进入经验公式拟合。"
        ),
        "",
        "设施等权指标和固定共同样本指标分别见Stage2B_facility_equal_weight_metrics.csv与Stage2B_fixed_common_sample_metrics.csv。",
    ]
    (OUT / "Stage2B_report_CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    primary, formal, selected21 = freeze_inputs()

    cache_path = OUT / "Stage2B_all_points.csv"
    audit_path = OUT / "Stage2B_root_path_audit.csv"
    if cache_path.exists() and audit_path.exists():
        cached = pd.read_csv(cache_path)
        cached_p2 = cached[cached.p.eq(P2)].copy()
    else:
        cached_p2 = pd.DataFrame()
    cached_l31 = cached_p2[cached_p2.facility.eq("L3-1")] if len(cached_p2) else pd.DataFrame()
    cache_hydraulics_ok = (
        len(cached_l31) > 0
        and cached_l31.K_entry.eq(0.23).all()
        and cached_l31.epsilon_m.eq(25.0e-6).all()
        and cached_l31.friction_mode.eq("COLEBROOK_FROM_EPSILON").all()
        and cached_l31.f_D_fixed.isna().all()
    )
    if len(cached_p2) == 670 * len(TAU_STAR_MS) and cache_hydraulics_ok:
        print("reusing verified p=2 forward scan", flush=True)
        p2_forward = cached_p2
        audit = pd.read_csv(audit_path)
    else:
        p2_forward = solve_grid(
            primary, p=P2, tau_values_ms=TAU_STAR_MS, direction="ascending", dataset_scope="PRIMARY_670"
        )
        p2_reverse = solve_grid(
            primary, p=P2, tau_values_ms=TAU_STAR_MS, direction="descending", dataset_scope="PRIMARY_670"
        )
        p2_forward = attach_baseline_ratios(p2_forward)
        audit = root_audit(p2_forward, p2_reverse)
    p2_metrics = metrics_table(p2_forward, selected21)
    acceptance = acceptance_table(p2_metrics)

    passed = acceptance[acceptance.acceptance_pass.eq(True)]
    accuracy_feasible = acceptance[
        acceptance.L31_pass_ge_10pp.eq(True)
        & acceptance.nonL31_pass_each_le_2pp.eq(True)
    ]
    sensitivity_taus = tuple(float(x) for x in accuracy_feasible.tau_star_ms if x > 0.0)
    candidate_tau: float | None = None
    sensitivity_frames: list[pd.DataFrame] = []
    if len(passed):
        l3_metrics = p2_metrics[p2_metrics.scope.eq("L3-1 selected 21 of later 30")]
        candidate_pool = passed.merge(
            l3_metrics[["tau_star_ms", "MAPE_pct"]], on="tau_star_ms", how="left"
        )
        candidate_tau = float(candidate_pool.sort_values(["MAPE_pct", "tau_star_ms"]).iloc[0].tau_star_ms)
    if sensitivity_taus:
        for p in (1.0, 3.0):
            frame = solve_grid(
                primary,
                p=p,
                tau_values_ms=(0.0, *sensitivity_taus),
                direction="ascending",
                dataset_scope="PRIMARY_670",
            )
            sensitivity_frames.append(attach_baseline_ratios(frame))
    results = pd.concat([p2_forward, *sensitivity_frames], ignore_index=True, sort=False)
    metrics = metrics_table(results, selected21)
    equal_weight = equal_weight_metrics(metrics)
    fixed_common = fixed_common_metrics(results)
    branch = branch_summary(results)
    continuity = continuity_audit(p2_forward)

    formal_tau = TAU_STAR_MS
    if candidate_tau is not None:
        formal_sensitivity = []
    else:
        formal_sensitivity = []
    formal_cache = OUT / "Stage2B_L31_formal21_points.csv"
    if formal_cache.exists():
        cached_formal = pd.read_csv(formal_cache)
        cached_formal_p2 = cached_formal[cached_formal.p.eq(P2)].copy()
    else:
        cached_formal_p2 = pd.DataFrame()
    formal_cache_hydraulics_ok = (
        len(cached_formal_p2) > 0
        and cached_formal_p2.K_entry.eq(0.23).all()
        and cached_formal_p2.epsilon_m.eq(25.0e-6).all()
        and cached_formal_p2.friction_mode.eq("COLEBROOK_FROM_EPSILON").all()
        and cached_formal_p2.f_D_fixed.isna().all()
    )
    if len(cached_formal_p2) == 21 * len(formal_tau) and formal_cache_hydraulics_ok:
        formal_p2 = cached_formal_p2
    else:
        formal_p2 = attach_baseline_ratios(
            solve_grid(
                formal,
                p=P2,
                tau_values_ms=formal_tau,
                direction="ascending",
                dataset_scope="L31_FORMAL21_EXTERNAL",
            )
        )
    if sensitivity_taus:
        for p in (1.0, 3.0):
            formal_sensitivity.append(
                attach_baseline_ratios(
                    solve_grid(
                        formal,
                        p=p,
                        tau_values_ms=(0.0, *sensitivity_taus),
                        direction="ascending",
                        dataset_scope="L31_FORMAL21_EXTERNAL",
                    )
                )
            )
    formal_results = pd.concat([formal_p2, *formal_sensitivity], ignore_index=True, sort=False)
    formal_metrics = metrics_table(formal_results, selected21, formal=True)

    baseline = p2_forward[p2_forward.tau_star_ms.eq(0.0)]
    sozzi7 = select_sozzi_overlap(baseline, selected21)
    if len(sozzi7) != 7:
        raise RuntimeError(f"expected 7 Sozzi overlap points, found {len(sozzi7)}")
    sozzi7_results = results[results.point_key.isin(set(sozzi7.point_key))].copy()

    results.to_csv(OUT / "Stage2B_all_points.csv", index=False, encoding="utf-8-sig")
    formal_results.to_csv(OUT / "Stage2B_L31_formal21_points.csv", index=False, encoding="utf-8-sig")
    results[results.point_key.isin(selected21)].to_csv(
        OUT / "Stage2B_L31_selected21_points.csv", index=False, encoding="utf-8-sig"
    )
    results[results.facility.eq("L3-1")].to_csv(
        OUT / "Stage2B_L31_later30_points.csv", index=False, encoding="utf-8-sig"
    )
    metrics.to_csv(OUT / "Stage2B_facility_metrics.csv", index=False, encoding="utf-8-sig")
    formal_metrics.to_csv(OUT / "Stage2B_L31_formal21_metrics.csv", index=False, encoding="utf-8-sig")
    equal_weight.to_csv(OUT / "Stage2B_facility_equal_weight_metrics.csv", index=False, encoding="utf-8-sig")
    fixed_common.to_csv(OUT / "Stage2B_fixed_common_sample_metrics.csv", index=False, encoding="utf-8-sig")
    acceptance.to_csv(OUT / "Stage2B_acceptance.csv", index=False, encoding="utf-8-sig")
    branch.to_csv(OUT / "Stage2B_branch_summary.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / "Stage2B_root_path_audit.csv", index=False, encoding="utf-8-sig")
    continuity.to_csv(OUT / "Stage2B_continuity_audit.csv", index=False, encoding="utf-8-sig")
    sozzi7.to_csv(OUT / "Stage2B_Sozzi7_overlap_keys.csv", index=False, encoding="utf-8-sig")
    sozzi7_results.to_csv(OUT / "Stage2B_Sozzi7_overlap_points.csv", index=False, encoding="utf-8-sig")

    representative_tau = None
    if sensitivity_taus:
        l3_for_plot = p2_metrics[
            p2_metrics.scope.eq("L3-1 selected 21 of later 30")
            & p2_metrics.tau_star_ms.isin(sensitivity_taus)
        ]
        representative_tau = float(l3_for_plot.sort_values("MAPE_pct").iloc[0].tau_star_ms)
    make_plots(results, metrics, acceptance, selected21, set(sozzi7.point_key), representative_tau)
    write_report(
        results,
        formal_results,
        metrics,
        formal_metrics,
        equal_weight,
        acceptance,
        audit,
        continuity,
        branch,
        sozzi7,
        selected21,
        candidate_tau,
        sensitivity_taus,
    )
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "stage": "2B",
        "B": B_HENRY,
        "p2_tau_star_ms": list(TAU_STAR_MS),
        "candidate_tau_star_ms": candidate_tau,
        "p1_p3_sensitivity_run": bool(sensitivity_taus),
        "p1_p3_sensitivity_tau_star_ms": list(sensitivity_taus),
        "primary_rows": len(primary),
        "primary_unique_points": primary.point_key.nunique(),
        "primary_input_sha256": sha256(DATA / "frozen_inputs_670.csv"),
        "parent_primary_input_sha256": sha256(FROZEN_SOURCE),
        "formal21_input_sha256": sha256(DATA / "l31_formal21_inputs.csv"),
        "selected21_keys_sha256": sha256(DATA / "l31_selected21_keys.csv"),
        "result_rows": len(results),
        "formal21_result_rows": len(formal_results),
        "possible_multiple_root_count": int(audit.possible_multiple_root.sum()),
        "root_status_mismatch_count": int(audit.status_mismatch.sum()),
        "outputs": sorted(path.name for path in OUT.iterdir() if path.is_file()),
    }
    (OUT / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
