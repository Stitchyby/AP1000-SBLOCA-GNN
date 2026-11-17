"""Run the frozen-data SEG-0/A/B critical-quality derivative experiment."""

from __future__ import annotations

import json
import math
import argparse
from dataclasses import asdict
from pathlib import Path
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"
OUT = ROOT / "outputs"
HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
if str(HF_ROOT) not in sys.path:
    sys.path.insert(0, str(HF_ROOT))

from model import (  # noqa: E402
    B_HENRY,
    CaseInput,
    UnifiedDerivativeSolver,
    henry_N,
    length_factor,
    quality_derivative_multiplier,
    saturation_pressure,
)


FORMAL = Path(
    r"D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\HF_validation"
    r"\Henry1970_hydraulic_comparison_2026-10-12"
    r"\henry1970_hydraulic_prediction_points.csv"
)
M2H1R = HF_ROOT / "HF_M0_M1" / "results" / "m2_h1r" / "M2H1R_all_points.csv"
OLD_SEG = HF_ROOT / "H_HYD_ZU_SEG_20261019" / "H_HYD_ZU_SEG_points.csv"
L31_INPUT = HF_ROOT / "L3_1_SEG_20261020" / "data" / "l31_digitized_inputs.csv"
OLD_L31 = HF_ROOT / "L3_1_SEG_20261020" / "outputs" / "l31_seg_points.csv"

SCHEMES = ("SEG-0", "SEG-A", "SEG-B")
SUCCESS = {"OK", "OK_NO_INTERNAL_FLASH"}
FACILITIES = (
    "L3-1",
    "Marviken",
    "Sozzi Nozzle 2 (screened Fig. 5)",
    "Sozzi Nozzle 3",
)

L31_AREA_M2 = 205.9e-6
L31_D_M = math.sqrt(4.0 * L31_AREA_M2 / math.pi)
L31_L_M = 0.054
L31_K = 0.50
L31_EPSILON_M = 1.5e-6


def load_608() -> pd.DataFrame:
    formal = pd.read_csv(FORMAL)
    formal = formal[
        formal.source_display.isin(
            ["Marviken", "Sozzi Nozzle 2 (screened Fig. 5)", "Sozzi Nozzle 3"]
        )
    ].copy()
    meta = pd.read_csv(M2H1R)
    meta = meta[
        meta.evaluation_role.eq("PREDICTION")
        & meta.M2H1R_status.eq("OK")
        & meta.source.isin(["MARVIKEN", "SOZZI_SUTHERLAND"])
    ][
        [
            "source",
            "geometry_id",
            "run_id",
            "epsilon_m",
            "K_fixed",
            "K_method",
            "input_mode",
            "h0_Jkg",
        ]
    ].drop_duplicates(["source", "geometry_id", "run_id"])
    p = formal.merge(meta, on=["source", "geometry_id", "run_id"], how="left")
    is_n2 = p.source_display.eq("Sozzi Nozzle 2 (screened Fig. 5)")
    p.loc[is_n2, "epsilon_m"] = 10.16e-6
    p.loc[is_n2, "K_fixed"] = 0.0
    p.loc[is_n2, "K_method"] = "LATER_DARBY_MODEL_ASSUMPTION_NOT_MEASURED"
    p["L_hydraulic_m"] = p.L_m
    p["L_channel_m"] = p.L_m
    p.loc[is_n2, "L_hydraulic_m"] = p.loc[is_n2, "L_m"] - 0.04445
    p.loc[is_n2, "L_channel_m"] = p.loc[is_n2, "L_m"] - 0.04445
    p["facility"] = p.source_display
    p["experiment_id"] = np.where(
        p.source_display.eq("Marviken"), p.run_id.str.split("_").str[0], p.source_display
    )
    p["G_exp"] = p.G_exp_kgm2s
    p["K_entry"] = p.K_fixed
    p["Pn_Pa"] = [saturation_pressure(float(v)) for v in p.T0_K]
    p["input_applicable"] = p.P0_Pa > p.Pn_Pa
    old = pd.read_csv(OLD_SEG)[
        [
            "source_display",
            "geometry_id",
            "run_id",
            "H_HYD_ZU_SEG_status",
            "H_HYD_ZU_SEG_G",
            "H_HYD_ZU_SEG_Pc",
        ]
    ].rename(
        columns={
            "H_HYD_ZU_SEG_status": "old_SEG_status",
            "H_HYD_ZU_SEG_G": "old_SEG_G",
            "H_HYD_ZU_SEG_Pc": "old_SEG_Pc",
        }
    )
    p = p.merge(old, on=["source_display", "geometry_id", "run_id"], how="left")
    if len(p) != 608:
        raise RuntimeError(f"expected 608 Marviken/Sozzi rows, found {len(p)}")
    if p[["epsilon_m", "K_entry", "old_SEG_G", "old_SEG_Pc"]].isna().any().any():
        raise RuntimeError("missing frozen hydraulic or old SEG metadata")
    return p


def load_l31() -> pd.DataFrame:
    p = pd.read_csv(L31_INPUT)
    p["source"] = "LOFT_L3_1"
    p["source_display"] = "L3-1"
    p["facility"] = "L3-1"
    p["geometry_id"] = "L3_1_D16p191_L54"
    p["experiment_id"] = "LOFT_L3_1_TRANSIENT"
    p["entrance"] = "sharp"
    p["data_quality_tag"] = "MANUAL_DIGITIZATION_TRANSIENT_TIME_SLICE"
    p["validation_subset"] = "L3_1_LITERATURE_DIGITIZED"
    p["D_m"] = L31_D_M
    p["L_m"] = L31_L_M
    p["L_channel_m"] = L31_L_M
    p["L_hydraulic_m"] = L31_L_M
    p["epsilon_m"] = L31_EPSILON_M
    p["K_entry"] = L31_K
    p["K_method"] = "GEOMETRY_ESTIMATE_NOT_FITTED"
    p["G_exp"] = p.G_exp_kg_m2_s
    p["Pn_Pa"] = p.Pn_IF97_Pa
    p["input_applicable"] = p.P0_Pa > p.Pn_Pa
    old = pd.read_csv(OLD_L31)[
        ["run_id", "SEG_status", "SEG_G_kg_m2_s", "SEG_Pc_Pa"]
    ].rename(
        columns={
            "SEG_status": "old_SEG_status",
            "SEG_G_kg_m2_s": "old_SEG_G",
            "SEG_Pc_Pa": "old_SEG_Pc",
        }
    )
    p = p.merge(old, on="run_id", how="left")
    if len(p) != 30:
        raise RuntimeError(f"expected 30 L3-1 time slices, found {len(p)}")
    return p


def load_inputs() -> pd.DataFrame:
    cols = [
        "source",
        "source_display",
        "facility",
        "geometry_id",
        "experiment_id",
        "run_id",
        "time_s",
        "entrance",
        "data_quality_tag",
        "validation_subset",
        "P0_Pa",
        "T0_K",
        "Pb_Pa",
        "Pn_Pa",
        "D_m",
        "L_m",
        "L_channel_m",
        "L_hydraulic_m",
        "epsilon_m",
        "K_entry",
        "K_method",
        "G_exp",
        "input_applicable",
        "old_SEG_status",
        "old_SEG_G",
        "old_SEG_Pc",
    ]
    frames = []
    for f in (load_l31(), load_608()):
        for col in cols:
            if col not in f:
                f[col] = np.nan
        frames.append(f[cols])
    p = pd.concat(frames, ignore_index=True)
    p["point_key"] = p.facility.astype(str) + "|" + p.geometry_id.astype(str) + "|" + p.run_id.astype(str)
    return p.sort_values(["facility", "geometry_id", "time_s", "run_id"], na_position="last").reset_index(drop=True)


def case_from_row(row) -> CaseInput:
    return CaseInput(
        P0=float(row.P0_Pa),
        T0=float(row.T0_K),
        Pb=float(row.Pb_Pa),
        D=float(row.D_m),
        L_channel=float(row.L_channel_m),
        L_hydraulic=float(row.L_hydraulic_m),
        epsilon=float(row.epsilon_m),
        K_entry=float(row.K_entry),
    )


def base_record(row, scheme: str) -> dict[str, object]:
    return {
        "point_key": row.point_key,
        "facility": row.facility,
        "source": row.source,
        "geometry_id": row.geometry_id,
        "experiment_id": row.experiment_id,
        "run_id": row.run_id,
        "time_s": row.time_s,
        "scheme": scheme,
        "P0_Pa": row.P0_Pa,
        "T0_K": row.T0_K,
        "Pb_Pa": row.Pb_Pa,
        "Pn_Pa": row.Pn_Pa,
        "D_m": row.D_m,
        "L_channel_m": row.L_channel_m,
        "L_hydraulic_m": row.L_hydraulic_m,
        "K_entry": row.K_entry,
        "epsilon_m": row.epsilon_m,
        "G_exp_kgm2s": row.G_exp,
        "input_applicable": bool(row.input_applicable),
        "old_SEG_status": row.old_SEG_status,
        "old_SEG_G_kgm2s": row.old_SEG_G,
        "old_SEG_Pc_Pa": row.old_SEG_Pc,
    }


def run_all(inputs: pd.DataFrame) -> pd.DataFrame:
    solvers = {name: UnifiedDerivativeSolver(name) for name in SCHEMES}
    records: list[dict[str, object]] = []
    for i, row in enumerate(inputs.itertuples(index=False), start=1):
        if i == 1 or i % 25 == 0 or i == len(inputs):
            print(f"point {i}/{len(inputs)}: {row.facility} {row.run_id}", flush=True)
        if not row.input_applicable:
            for scheme in SCHEMES:
                rec = base_record(row, scheme)
                rec.update(
                    {
                        "status": "NOT_APPLICABLE_INLET_NOT_SUBCOOLED",
                        "warning": "P0<=Psat(T0); liquid-inlet SEG assumptions are violated",
                        "position_regime": "INLET_NOT_SUBCOOLED",
                    }
                )
                records.append(rec)
            continue
        case = case_from_row(row)
        G0 = float(row.old_SEG_G) if pd.notna(row.old_SEG_G) else float(row.G_exp)
        Pc0 = float(row.old_SEG_Pc) if pd.notna(row.old_SEG_Pc) else 0.82 * float(row.Pn_Pa)
        starts: dict[str, tuple[float, float]] = {}
        for scheme in SCHEMES:
            if scheme == "SEG-0":
                start_G, start_Pc = G0, Pc0
            else:
                start_G, start_Pc = starts.get("SEG-0", (G0, Pc0))
            solver = solvers[scheme]
            result = solver.solve(case, G_initial=start_G, Pc_initial=start_Pc, variant="SEG")
            rec = base_record(row, scheme)
            rec.update(
                {
                    "status": result.status,
                    "warning": result.warning,
                    "solver_residual_norm": result.residual_norm,
                    "solver_nfev": result.nfev,
                }
            )
            if result.trial is not None:
                t = result.trial
                starts[scheme] = (t.G, t.Pc)
                for key, value in asdict(t).items():
                    rec[key] = value
                rec["relative_error_pct"] = 100.0 * (t.G / float(row.G_exp) - 1.0)
                rec["L_dev_over_D"] = t.L_dev / case.D
                rec["pressure_residual_normalized"] = t.pressure_residual / case.P0
                if result.status == "OK_NO_INTERNAL_FLASH":
                    rec["position_regime"] = "NO_INTERNAL_FLASH_LN_GE_L"
                elif t.l_n_raw < 0.0:
                    rec["position_regime"] = "RAW_LN_LT_0_CLAMPED_TO_0"
                else:
                    rec["position_regime"] = "INTERNAL_FLASH_0_LE_LN_LT_L"
                rec.update(solver.critical_diagnostics(case, t))
            else:
                rec["position_regime"] = "FAILED_NO_TRIAL"
            records.append(rec)
    out = pd.DataFrame(records)
    baseline = out[out.scheme.eq("SEG-0")][["point_key", "G"]].rename(columns={"G": "G_SEG0_kgm2s"})
    out = out.merge(baseline, on="point_key", how="left")
    out["G_ratio_vs_SEG0"] = out.G / out.G_SEG0_kgm2s
    return out


def make_metrics(results: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for facility in FACILITIES:
        f_all = results[results.facility.eq(facility)]
        for scheme in SCHEMES:
            f = f_all[f_all.scheme.eq(scheme)]
            applicable = f.input_applicable.eq(True)
            success = applicable & f.status.isin(SUCCESS) & f.relative_error_pct.notna()
            error = f.loc[success, "relative_error_pct"].astype(float)
            rows.append(
                {
                    "facility": facility,
                    "scheme": scheme,
                    "n_total": len(f),
                    "n_applicable": int(applicable.sum()),
                    "n_success": int(success.sum()),
                    "success_rate_total_pct": 100.0 * success.sum() / len(f),
                    "success_rate_applicable_pct": 100.0 * success.sum() / max(1, applicable.sum()),
                    "MAPE_pct": error.abs().mean() if len(error) else math.nan,
                    "Bias_pct": error.mean() if len(error) else math.nan,
                    "RMSE_relative_pct": math.sqrt(float(np.mean(error**2))) if len(error) else math.nan,
                    "no_internal_flash_count": int((success & f.status.eq("OK_NO_INTERNAL_FLASH")).sum()),
                    "raw_ln_negative_count": int((success & f.position_regime.eq("RAW_LN_LT_0_CLAMPED_TO_0")).sum()),
                    "internal_ln_count": int((success & f.position_regime.eq("INTERNAL_FLASH_0_LE_LN_LT_L")).sum()),
                    "failed_applicable_count": int((applicable & ~f.status.isin(SUCCESS)).sum()),
                    "invalid_inlet_count": int((~applicable).sum()),
                    "max_abs_critical_residual_log": f.loc[success, "critical_residual_log"].abs().max(),
                    "max_abs_pressure_residual_normalized": f.loc[success, "pressure_residual_normalized"].abs().max(),
                }
            )
    m = pd.DataFrame(rows)
    base = m[m.scheme.eq("SEG-0")][["facility", "MAPE_pct", "Bias_pct", "success_rate_applicable_pct"]].rename(
        columns={
            "MAPE_pct": "SEG0_MAPE_pct",
            "Bias_pct": "SEG0_Bias_pct",
            "success_rate_applicable_pct": "SEG0_success_rate_applicable_pct",
        }
    )
    m = m.merge(base, on="facility", how="left")
    m["delta_MAPE_vs_SEG0_pp"] = m.MAPE_pct - m.SEG0_MAPE_pct
    m["delta_abs_Bias_vs_SEG0_pp"] = m.Bias_pct.abs() - m.SEG0_Bias_pct.abs()
    m["delta_success_vs_SEG0_pp"] = m.success_rate_applicable_pct - m.SEG0_success_rate_applicable_pct
    m["obvious_degradation_vs_SEG0"] = (
        (m.delta_MAPE_vs_SEG0_pp > 1.0) | (m.delta_success_vs_SEG0_pp < -1e-9)
    )
    return m


def regression_check(results: pd.DataFrame) -> pd.DataFrame:
    f = results[results.scheme.eq("SEG-0") & results.input_applicable.eq(True)].copy()
    f["status_match"] = f.status.eq(f.old_SEG_status)
    f["relative_G_difference"] = (f.G - f.old_SEG_G_kgm2s) / f.old_SEG_G_kgm2s
    f["relative_Pc_difference"] = (f.Pc - f.old_SEG_Pc_Pa) / f.old_SEG_Pc_Pa
    return f[
        [
            "facility",
            "geometry_id",
            "run_id",
            "status",
            "old_SEG_status",
            "status_match",
            "G",
            "old_SEG_G_kgm2s",
            "relative_G_difference",
            "Pc",
            "old_SEG_Pc_Pa",
            "relative_Pc_difference",
        ]
    ]


def critical_summary(results: pd.DataFrame) -> pd.DataFrame:
    f = results[
        results.status.eq("OK")
        & results.critical_share_quality.notna()
        & results.critical_share_derivative.notna()
    ]
    return (
        f.groupby(["facility", "scheme"], sort=False)
        .agg(
            n=("point_key", "size"),
            mean_quality_share=("critical_share_quality", "mean"),
            median_quality_share=("critical_share_quality", "median"),
            mean_derivative_share=("critical_share_derivative", "mean"),
            median_derivative_share=("critical_share_derivative", "median"),
            mean_term_quality=("critical_term_quality", "mean"),
            mean_term_derivative=("critical_term_derivative", "mean"),
        )
        .reset_index()
    )


def l31_21_table(results: pd.DataFrame) -> pd.DataFrame:
    keys = results[
        results.facility.eq("L3-1")
        & results.scheme.eq("SEG-0")
        & results.position_regime.eq("RAW_LN_LT_0_CLAMPED_TO_0")
    ].point_key
    f = results[results.point_key.isin(keys)].copy()
    base_cols = ["point_key", "run_id", "time_s", "G_exp_kgm2s"]
    base = f[base_cols].drop_duplicates("point_key").sort_values("time_s")
    for scheme in SCHEMES:
        s = f[f.scheme.eq(scheme)][
            [
                "point_key",
                "status",
                "warning",
                "solver_residual_norm",
                "G",
                "Pc",
                "relative_error_pct",
                "xE_c",
                "N_c",
                "x_c",
                "l_n_raw",
                "l_n_used",
                "L_dev_over_D",
                "critical_share_quality",
                "critical_share_derivative",
            ]
        ].rename(columns={c: f"{scheme}_{c}" for c in s_columns()})
        base = base.merge(s, on="point_key", how="left")
    return base


def s_columns() -> list[str]:
    return [
        "status",
        "warning",
        "solver_residual_norm",
        "G",
        "Pc",
        "relative_error_pct",
        "xE_c",
        "N_c",
        "x_c",
        "l_n_raw",
        "l_n_used",
        "L_dev_over_D",
        "critical_share_quality",
        "critical_share_derivative",
    ]


def common_success_metrics(results: pd.DataFrame) -> pd.DataFrame:
    """Metrics on identical points that succeeded under all three schemes."""
    rows = []
    for facility in FACILITIES:
        f = results[results.facility.eq(facility) & results.input_applicable.eq(True)]
        good = (
            f.assign(ok=f.status.isin(SUCCESS))
            .pivot(index="point_key", columns="scheme", values="ok")
            .reindex(columns=SCHEMES, fill_value=False)
            .all(axis=1)
        )
        keys = good[good].index
        for scheme in SCHEMES:
            q = f[f.point_key.isin(keys) & f.scheme.eq(scheme)]
            e = q.relative_error_pct.astype(float)
            rows.append(
                {
                    "facility": facility,
                    "scheme": scheme,
                    "n_common_success": len(q),
                    "MAPE_common_pct": e.abs().mean() if len(e) else math.nan,
                    "Bias_common_pct": e.mean() if len(e) else math.nan,
                }
            )
    return pd.DataFrame(rows)


def marviken_experiment_metrics(results: pd.DataFrame) -> pd.DataFrame:
    """Return one wide row per Marviken Test with like-for-like diagnostics."""
    marviken = results[results.facility.eq("Marviken")].copy()
    rows: list[dict[str, object]] = []
    order = sorted(
        marviken.experiment_id.dropna().unique(),
        key=lambda value: int(str(value).replace("Test", "")),
    )
    for experiment in order:
        f = marviken[marviken.experiment_id.eq(experiment)]
        total = int(f.point_key.nunique())
        geometry = f[["D_m", "L_channel_m"]].drop_duplicates()
        if len(geometry) != 1:
            raise RuntimeError(f"{experiment} has multiple SEG channel geometries")
        D_m = float(geometry.D_m.iloc[0])
        L_channel_m = float(geometry.L_channel_m.iloc[0])
        ok_matrix = (
            f.assign(ok=f.status.isin(SUCCESS))
            .pivot(index="point_key", columns="scheme", values="ok")
            .reindex(columns=SCHEMES, fill_value=False)
        )
        common_keys = ok_matrix.index[ok_matrix.all(axis=1)]
        row: dict[str, object] = {
            "experiment_id": experiment,
            "n_total": total,
            "n_common_success": len(common_keys),
            "D_m": D_m,
            "L_channel_m": L_channel_m,
            "L_over_D": L_channel_m / D_m,
        }
        for scheme in SCHEMES:
            q = f[f.scheme.eq(scheme)]
            ok = q.status.isin(SUCCESS) & q.relative_error_pct.notna()
            e = q.loc[ok, "relative_error_pct"].astype(float)
            common_e = q.loc[q.point_key.isin(common_keys), "relative_error_pct"].astype(float)
            tag = scheme.replace("-", "_")
            row.update(
                {
                    f"{tag}_n_success": int(ok.sum()),
                    f"{tag}_success_rate_pct": 100.0 * ok.sum() / total,
                    f"{tag}_MAPE_pct": e.abs().mean() if len(e) else math.nan,
                    f"{tag}_Bias_pct": e.mean() if len(e) else math.nan,
                    f"{tag}_RMSE_pct": math.sqrt(float(np.mean(e**2))) if len(e) else math.nan,
                    f"{tag}_common_MAPE_pct": common_e.abs().mean() if len(common_e) else math.nan,
                    f"{tag}_common_Bias_pct": common_e.mean() if len(common_e) else math.nan,
                }
            )
        row["SEG_A_delta_MAPE_vs_SEG0_pp"] = row["SEG_A_MAPE_pct"] - row["SEG_0_MAPE_pct"]
        row["SEG_B_delta_MAPE_vs_SEG0_pp"] = row["SEG_B_MAPE_pct"] - row["SEG_0_MAPE_pct"]
        rows.append(row)
    return pd.DataFrame(rows)


def write_marviken_experiment_table(table: pd.DataFrame) -> None:
    lines = [
        "# Marviken各独立实验SEG-0/A/B误差表",
        "",
        "误差定义为`100*(G_pred/G_exp-1)`；MAPE取相对误差绝对值的平均，Bias保留符号。SEG-B存在失败时，其普通MAPE只统计成功点；`共同点MAPE`使用三方案均成功的相同点。",
        "表中的`D`为流道内径，`L`为SEG实际用于品质发展和分段水力计算的恒截面流道长度`L_channel`；`L/D=L_channel/D`。",
        "",
        "| 实验 | D/mm | L/mm | L/D | 总点 | SEG-0 成功/ MAPE/ Bias % | SEG-A 成功/ MAPE/ Bias % | SEG-B 成功/ MAPE/ Bias % | 共同成功点 | SEG-0/A/B共同点MAPE % |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in table.iterrows():
        lines.append(
            f"| {r.experiment_id} | {1000*r.D_m:.1f} | {1000*r.L_channel_m:.1f} | {r.L_over_D:.3f} | {int(r.n_total)} | {int(r.SEG_0_n_success)}/{r.SEG_0_MAPE_pct:.3f}/{r.SEG_0_Bias_pct:.3f} | "
            f"{int(r.SEG_A_n_success)}/{r.SEG_A_MAPE_pct:.3f}/{r.SEG_A_Bias_pct:.3f} | "
            f"{int(r.SEG_B_n_success)}/{r.SEG_B_MAPE_pct:.3f}/{r.SEG_B_Bias_pct:.3f} | "
            f"{int(r.n_common_success)} | {r.SEG_0_common_MAPE_pct:.3f}/{r.SEG_A_common_MAPE_pct:.3f}/{r.SEG_B_common_MAPE_pct:.3f} |"
        )
    (OUT / "Marviken_experiment_metrics_CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def boundary_table() -> pd.DataFrame:
    rows = []
    x_values = [0.0499, 0.04999, 0.049999, 0.05, 0.050001, 0.05001, 0.0501]
    ratios = [0.1, 1.0, L31_L_M / L31_D_M, 10.0, 50.0]
    for ratio in ratios:
        F = 1.0 - math.exp(-B_HENRY * ratio)
        for xE in x_values:
            N = henry_N(xE)
            x_t = F * N * xE
            for scheme in SCHEMES:
                mult = quality_derivative_multiplier(scheme, xE=xE, N=N, F_L=F)
                rows.append(
                    {
                        "L_dev_over_D": ratio,
                        "F_L": F,
                        "xE": xE,
                        "N": N,
                        "x_t": x_t,
                        "scheme": scheme,
                        "derivative_multiplier": mult,
                        "derivative_multiplier_over_F": mult / F if F else math.nan,
                    }
                )
    return pd.DataFrame(rows)


def make_plots(results: pd.DataFrame, metrics: pd.DataFrame, critical: pd.DataFrame) -> None:
    colors = {
        "L3-1": "#4C78A8",
        "Marviken": "#F58518",
        "Sozzi Nozzle 2 (screened Fig. 5)": "#54A24B",
        "Sozzi Nozzle 3": "#E45756",
    }
    fig, axes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
    for ax, scheme in zip(axes, ("SEG-A", "SEG-B")):
        f = results[
            results.scheme.eq(scheme)
            & results.status.eq("OK")
            & results.L_dev_over_D.gt(0)
            & results.G_ratio_vs_SEG0.notna()
        ]
        for facility in FACILITIES:
            q = f[f.facility.eq(facility)]
            ax.scatter(q.L_dev_over_D, q.G_ratio_vs_SEG0, s=13, alpha=0.55, label=facility, color=colors[facility])
        ax.axhline(1.0, color="#333333", lw=1)
        ax.set_xscale("log")
        ax.set_xlabel(r"$L_{dev}/D$")
        ax.set_title(f"{scheme} / SEG-0")
        ax.grid(alpha=0.25)
    axes[0].set_ylabel(r"$G_c/G_{c,SEG-0}$")
    axes[1].legend(fontsize=8)
    fig.suptitle("Critical mass-flux change versus vaporization development length")
    fig.tight_layout()
    fig.savefig(OUT / "01_G_ratio_vs_LdevD.png", dpi=190)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 5.5))
    x = np.arange(len(FACILITIES))
    width = 0.24
    for j, scheme in enumerate(SCHEMES):
        vals = [float(metrics[(metrics.facility == fac) & (metrics.scheme == scheme)].MAPE_pct.iloc[0]) for fac in FACILITIES]
        ax.bar(x + (j - 1) * width, vals, width=width, label=scheme)
    ax.set_xticks(x)
    ax.set_xticklabels(["L3-1", "Marviken", "Sozzi N2", "Sozzi N3"])
    ax.set_ylabel("MAPE (%)")
    ax.set_title("SEG derivative A/B comparison")
    ax.grid(axis="y", alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "02_dataset_MAPE.png", dpi=190)
    plt.close(fig)

    l3 = results[results.facility.eq("L3-1")]
    fig, ax = plt.subplots(figsize=(11, 5.5))
    exp = l3[["time_s", "G_exp_kgm2s"]].drop_duplicates().sort_values("time_s")
    ax.plot(exp.time_s, exp.G_exp_kgm2s / 1000.0, "ko-", ms=3, lw=1.2, label="Experiment")
    for scheme, color in zip(SCHEMES, ("#4C78A8", "#F58518", "#E45756")):
        f = l3[l3.scheme.eq(scheme) & l3.status.isin(SUCCESS)].sort_values("time_s")
        ax.plot(f.time_s, f.G / 1000.0, marker="o", ms=2.5, lw=1.1, label=scheme, color=color)
    ax.set_xlabel("Time (s)")
    ax.set_ylabel(r"Mass flux ($10^3$ kg m$^{-2}$ s$^{-1}$)")
    ax.set_title("L3-1 pointwise prediction")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "03_L3_1_point_predictions.png", dpi=190)
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(14, 5), sharey=True)
    for ax, scheme in zip(axes, SCHEMES):
        f = critical[critical.scheme.eq(scheme)].set_index("facility").reindex(FACILITIES)
        q = f.median_quality_share.fillna(0).to_numpy() * 100.0
        d = f.median_derivative_share.fillna(0).to_numpy() * 100.0
        ax.bar(range(len(FACILITIES)), q, label="quality term", color="#4C78A8")
        ax.bar(range(len(FACILITIES)), d, bottom=q, label="derivative term", color="#F58518")
        ax.set_xticks(range(len(FACILITIES)))
        ax.set_xticklabels(["L3", "Marv", "N2", "N3"])
        ax.set_title(scheme)
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("Median contribution to $1/G_c^2$ (%)")
    axes[-1].legend(fontsize=8)
    fig.suptitle("Two terms of the critical condition")
    fig.tight_layout()
    fig.savefig(OUT / "04_critical_term_contributions.png", dpi=190)
    plt.close(fig)

    b = boundary_table()
    rep = b[np.isclose(b.L_dev_over_D, L31_L_M / L31_D_M)]
    fig, ax = plt.subplots(figsize=(9, 5))
    for scheme in SCHEMES:
        f = rep[rep.scheme.eq(scheme)]
        ax.plot(f.xE, f.derivative_multiplier_over_F, marker="o", label=scheme)
    ax.axvline(0.05, color="#333333", ls="--", lw=1)
    ax.set_xlabel(r"$x_E$")
    ax.set_ylabel(r"Derivative multiplier / $F_L$")
    ax.set_title(r"Derivative behavior around $x_E=0.05$")
    ax.grid(alpha=0.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "05_xE_005_continuity.png", dpi=190)
    plt.close(fig)


def fmt(v: float, digits: int = 3) -> str:
    return "NA" if pd.isna(v) else f"{v:.{digits}f}"


def write_report(
    results: pd.DataFrame,
    metrics: pd.DataFrame,
    regression: pd.DataFrame,
    critical: pd.DataFrame,
    l31: pd.DataFrame,
    common: pd.DataFrame,
) -> None:
    reg_ok = bool(regression.status_match.all()) and regression.relative_G_difference.abs().max() < 2e-6
    l3m = metrics[metrics.facility.eq("L3-1")].set_index("scheme")
    eligible_names = [
        name
        for name in ("SEG-A", "SEG-B")
        if l3m.loc[name, "success_rate_applicable_pct"]
        >= l3m.loc["SEG-0", "success_rate_applicable_pct"] - 1e-9
    ]
    best_scheme = min(eligible_names, key=lambda name: l3m.loc[name, "MAPE_pct"]) if eligible_names else "无"
    if best_scheme == "无":
        l3_improvement = math.nan
        preserved = False
    else:
        l3_improvement = float(l3m.loc["SEG-0", "MAPE_pct"] - l3m.loc[best_scheme, "MAPE_pct"])
        other = metrics[metrics.scheme.eq(best_scheme) & ~metrics.facility.eq("L3-1")]
        preserved = bool((other.delta_MAPE_vs_SEG0_pp <= 1.0).all() and (other.delta_success_vs_SEG0_pp >= -1e-9).all())
    go = reg_ok and best_scheme != "无" and l3_improvement >= 1.0 and preserved
    conclusion = "GO" if go else "NO-GO"

    lines = [
        "# Henry1970 + SEG统一汽化发展长度品质导数A/B实验",
        "",
        f"## 结论：{conclusion}",
        "",
        f"按预先明确的判据（L3-1 MAPE至少改善1个百分点；Marviken、Sozzi N2/N3任一MAPE不得恶化超过1个百分点；适用点成功率不得下降），通过成功率门槛的最佳候选为 **{best_scheme}**。其L3-1 MAPE相对SEG-0改善 **{fmt(l3_improvement)}** 个百分点；其他设施保持条件为 **{'满足' if preserved else '不满足'}**。",
        "",
        "本结论没有调整B、K、粗糙度、Darcy摩擦因子、N分段关系或实验数据。SEG-B采用固定l_n的局部偏导，不包含dl_n/dPc。",
        "",
        "## 模型定义",
        "",
        "统一品质：`F_L=1-exp(-0.0523 L_dev/D)`，`x_t=F_L N x_E`。SEG-0使用`N dx_E/dPc`；SEG-A使用`F_L N dx_E/dPc`；SEG-B使用`F_L(N+x_E dN/dx_E)dx_E/dPc`。三者的水力损失、闪蒸位置与轴向品质积分完全相同，并均重新联立求解Gc、Pc。",
        "",
        "## SEG-0回归核对",
        "",
        f"SEG-0与冻结旧SEG的状态一致率为 **{100*regression.status_match.mean():.3f}%**；最大相对G差为 **{regression.relative_G_difference.abs().max():.3e}**，最大相对Pc差为 **{regression.relative_Pc_difference.abs().max():.3e}**。回归核对：**{'通过' if reg_ok else '失败'}**。",
        "",
        "## 各设施误差和成功率",
        "",
        "| 设施 | 方案 | 成功/适用/总点 | MAPE % | Bias % | 相对SEG-0 MAPE变化/百分点 | 无管内闪蒸 | 原始ln<0截断 | 适用点失败 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in metrics.iterrows():
        lines.append(
            f"| {r.facility} | {r.scheme} | {int(r.n_success)}/{int(r.n_applicable)}/{int(r.n_total)} | {fmt(r.MAPE_pct)} | {fmt(r.Bias_pct)} | {fmt(r.delta_MAPE_vs_SEG0_pp)} | {int(r.no_internal_flash_count)} | {int(r.raw_ln_negative_count)} | {int(r.failed_applicable_count)} |"
        )

    lines += [
        "",
        "为避免失败点被剔除后人为降低MAPE，另在三方案共同成功点上复算如下：",
        "",
        "| 设施 | 方案 | 共同成功点 | 共同点MAPE % | 共同点Bias % |",
        "|---|---|---:|---:|---:|",
    ]
    for _, r in common.iterrows():
        lines.append(
            f"| {r.facility} | {r.scheme} | {int(r.n_common_success)} | {fmt(r.MAPE_common_pct)} | {fmt(r.Bias_common_pct)} |"
        )

    lines += [
        "",
        "“原始ln<0截断”仅表示按约定使用`l_n_used=0`继续诊断计算，不把入口截断位置解释为真实起闪位置。`l_n>=L`时三套方案均转入液相/出口起闪分支，不使用两相临界公式。",
        "",
        "## 21个L3-1入口截断点",
        "",
        "| t/s | Gexp | SEG-0 G/误差% | SEG-A G/误差% | SEG-B G/误差% |",
        "|---:|---:|---:|---:|---:|",
    ]
    for _, r in l31.iterrows():
        def pred_cell(scheme: str) -> str:
            status = r[f"{scheme}_status"]
            if status not in SUCCESS:
                return f"FAILED（残差 {fmt(r[f'{scheme}_solver_residual_norm'], 4)}）"
            return f"{r[f'{scheme}_G']:.0f} / {r[f'{scheme}_relative_error_pct']:.2f}"
        lines.append(
            f"| {r.time_s:.3f} | {r.G_exp_kgm2s:.0f} | {pred_cell('SEG-0')} | {pred_cell('SEG-A')} | {pred_cell('SEG-B')} |"
        )

    lines += [
        "",
        "## 临界条件两项贡献",
        "",
        "贡献比例按`x_t v_g/Pc`与`-(v_g-v_l0) dx/dPc`分别除以二者之和计算。下表为成功的管内两相点中位数。",
        "",
        "| 设施 | 方案 | 点数 | 品质项占比 % | 导数项占比 % |",
        "|---|---|---:|---:|---:|",
    ]
    for _, r in critical.iterrows():
        lines.append(
            f"| {r.facility} | {r.scheme} | {int(r.n)} | {100*r.median_quality_share:.2f} | {100*r.median_derivative_share:.2f} |"
        )

    near = results[
        results.status.eq("OK") & results.xE_c.between(0.049, 0.051, inclusive="both")
    ]
    max_crit = results.loc[results.status.eq("OK"), "critical_residual_log"].abs().max()
    max_press = results.loc[results.status.isin(SUCCESS), "pressure_residual_normalized"].abs().max()
    lines += [
        "",
        "## x_E=0.05连续性与数值有效性",
        "",
        "`x_t=F_L N x_E`在0.05处连续。SEG-0和SEG-A的导数乘子连续；SEG-B由于N的分段定义，在0.05左侧极限为`2F_L`、右侧为`F_L`，因此品质函数连续但不可微，导数存在2:1跳变。这是给定分段N关系的数学结果，不是数值误差。",
        "",
        f"求解结果中位于`0.049<=x_E<=0.051`的成功管内两相解共有 **{len(near)}** 行（含三方案）。SEG-B另有L3-1 2点、Marviken 10点被优化器推到`x_E≈0.05`但仍无法同时闭合临界条件与压力平衡，已判定为FAILED，不计入预测误差。所有成功管内点最大临界对数残差为 **{max_crit:.3e}**；所有成功点最大归一化压力残差为 **{max_press:.3e}**。",
        "",
        "## 解释限制",
        "",
        "- L3-1的30行是同一次瞬态的时间切片，不是30个独立稳态实验；其中5点不满足P0>Psat(T0)，未强制进入液相入口SEG。",
        "- Marviken同一Test内时间点相关，546行不能解释为546个独立实验。",
        "- SEG-B未包含l_n对Pc的隐式变化；若后续研究全导数，需要同时推导并验证dl_n/dPc及其与G耦合，不能直接把本轮局部偏导结果解释为全导数。",
        "- 1个百分点的“明显恶化”阈值只用于本轮GO/NO-GO工程筛选，不是统计显著性检验。",
    ]
    (OUT / "SEG_change_report_CN.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--postprocess-only", action="store_true")
    parser.add_argument(
        "--rebuild-input-snapshot",
        action="store_true",
        help="rebuild data/frozen_inputs.csv from the upstream frozen databases",
    )
    args = parser.parse_args()
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    if args.postprocess_only:
        inputs = pd.read_csv(DATA / "frozen_inputs.csv")
        results = pd.read_csv(OUT / "SEG_change_all_points.csv")
    else:
        snapshot = DATA / "frozen_inputs.csv"
        if snapshot.exists() and not args.rebuild_input_snapshot:
            inputs = pd.read_csv(snapshot)
        else:
            inputs = load_inputs()
            inputs.to_csv(snapshot, index=False, encoding="utf-8-sig")
        results = run_all(inputs)
        results.to_csv(OUT / "SEG_change_all_points.csv", index=False, encoding="utf-8-sig")
    metrics = make_metrics(results)
    metrics.to_csv(OUT / "SEG_change_metrics.csv", index=False, encoding="utf-8-sig")
    regression = regression_check(results)
    regression.to_csv(OUT / "SEG0_oldSEG_regression.csv", index=False, encoding="utf-8-sig")
    critical = critical_summary(results)
    critical.to_csv(OUT / "critical_term_contributions.csv", index=False, encoding="utf-8-sig")
    l31 = l31_21_table(results)
    l31.to_csv(OUT / "L3_1_21point_predictions.csv", index=False, encoding="utf-8-sig")
    common = common_success_metrics(results)
    common.to_csv(OUT / "common_success_metrics.csv", index=False, encoding="utf-8-sig")
    marviken_table = marviken_experiment_metrics(results)
    marviken_table.to_csv(OUT / "Marviken_experiment_metrics.csv", index=False, encoding="utf-8-sig")
    write_marviken_experiment_table(marviken_table)
    boundary = boundary_table()
    boundary.to_csv(OUT / "xE_005_boundary_check.csv", index=False, encoding="utf-8-sig")
    near = results[
        results.status.eq("OK") & results.xE_c.between(0.049, 0.051, inclusive="both")
    ].copy()
    near.to_csv(OUT / "xE_005_near_solved_points.csv", index=False, encoding="utf-8-sig")
    statuses = (
        results.groupby(["facility", "scheme", "status", "position_regime"], dropna=False)
        .size()
        .rename("n")
        .reset_index()
    )
    statuses.to_csv(OUT / "status_and_branch_summary.csv", index=False, encoding="utf-8-sig")
    failures = results[results.input_applicable.eq(True) & ~results.status.isin(SUCCESS)].copy()
    failures.to_csv(OUT / "failure_details.csv", index=False, encoding="utf-8-sig")
    make_plots(results, metrics, critical)
    write_report(results, metrics, regression, critical, l31, common)
    manifest = {
        "input_points": len(inputs),
        "result_rows": len(results),
        "facility_counts": inputs.facility.value_counts().to_dict(),
        "schemes": list(SCHEMES),
        "B": B_HENRY,
        "parameters_refitted": False,
        "SEG_B_derivative": "fixed-l_n local partial derivative; dl_n/dPc excluded",
        "original_code_modified": False,
        "outputs": sorted(p.name for p in OUT.iterdir()),
    }
    (OUT / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
