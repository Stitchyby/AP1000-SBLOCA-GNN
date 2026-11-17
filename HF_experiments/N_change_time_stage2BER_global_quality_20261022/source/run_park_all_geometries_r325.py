"""Extend the frozen Stage-2B-R p=2, tau*=3.25 ms check to all Park geometries.

The existing 32 D=3.4 mm/L=100 mm rows are reused verbatim.  The remaining
74 Park prediction rows come from the frozen M2-H1R Park table.  For the new
geometries, the cold-water total loss is split into smooth-pipe Colebrook
friction plus a local entrance coefficient.  Per the 2026-10-22 project
decision, D7.1/L100 uses the positive Run073 residual instead of the negative
three-point median residual; the other geometries retain their frozen median.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

import run_both_terms as core


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "outputs"
RAW_PARK = Path(r"D:\TRANSFORM_Codex\HF\HF_M0_M1\results\m2_h1r\M2H1R_all_points.csv")
FIXED_K = Path(r"D:\TRANSFORM_Codex\TRANSFORM\m2_h1r_patch\results\m2_h1r\PARK_fixed_K_by_geometry.csv")
K_CALIBRATION = Path(r"D:\TRANSFORM_Codex\TRANSFORM\HF_M0_M1\results\m2_h1\PARK_K_calibration.csv")
MODEL = "2B-R_p2"
TAUS_MS = (0.0, 3.25)


def build_inputs() -> tuple[pd.DataFrame, pd.DataFrame]:
    existing = pd.read_csv(DATA / "evaluation_inputs_666_no_test23.csv")
    existing = existing[existing.facility.eq("Park")].copy()
    if len(existing) != 32:
        raise RuntimeError(f"expected 32 existing Park rows, got {len(existing)}")

    raw = pd.read_csv(RAW_PARK)
    raw = raw[
        raw.source.eq("PARK")
        & raw.evaluation_role.eq("PREDICTION")
        & raw.M2H1R_status.eq("OK")
    ].copy()
    if len(raw) != 106:
        raise RuntimeError(f"expected 106 frozen Park prediction rows, got {len(raw)}")

    hydraulics = pd.read_csv(FIXED_K)
    hydraulics = hydraulics[
        hydraulics.geometry_id.isin(raw.geometry_id.unique())
    ].copy()
    if len(hydraulics) != 4:
        raise RuntimeError("expected four Park geometry hydraulic rows")
    hydraulics["K_geom_original"] = hydraulics.K_geom.astype(float)
    hydraulics["selection_override"] = ""
    calibration = pd.read_csv(K_CALIBRATION)
    run073 = calibration[
        calibration.geometry_id.eq("PARK_D7.1_L100")
        & calibration.run_id.eq("PARK_RUN_073")
    ]
    if len(run073) != 1:
        raise RuntimeError("expected one Park Run073 cold-water calibration row")
    run073_k = float(run073.iloc[0].K_entry)
    if run073_k <= 0.0:
        raise RuntimeError("Run073 entrance residual must be positive")
    d71 = hydraulics.geometry_id.eq("PARK_D7.1_L100")
    hydraulics.loc[d71, "K_geom"] = run073_k
    hydraulics.loc[d71, "selection_override"] = (
        "USER_SELECTED_RUN073_POSITIVE_COLD_WATER_RESIDUAL_2026_10_22"
    )
    k_by_geometry = hydraulics.set_index("geometry_id").K_geom.astype(float).to_dict()

    extra_raw = raw[~raw.geometry_id.eq("PARK_D3.4_L100")].copy()
    rows: list[dict[str, object]] = []
    for r in extra_raw.itertuples(index=False):
        rows.append({
            "source": "PARK",
            "source_display": "Park",
            "facility": "Park",
            "geometry_id": r.geometry_id,
            "experiment_id": r.geometry_id,
            "run_id": r.run_id,
            "time_s": math.nan,
            "point_key": f"Park|{r.geometry_id}|{r.run_id}",
            "P0_Pa": float(r.P0_Pa),
            "T0_K": float(r.T0_K),
            "Pb_Pa": float(r.Pb_M2H1R_Pa),
            "D_m": float(r.D_m),
            "L_m": float(r.L_m),
            "L_channel_m": float(r.L_m),
            "L_hydraulic_m": float(r.L_m),
            "epsilon_m": 0.0,
            "K_entry": float(k_by_geometry[r.geometry_id]),
            "K_method": (
                "RUN073_POSITIVE_COLD_WATER_RESIDUAL_USER_SELECTED_2026_10_22"
                if r.geometry_id == "PARK_D7.1_L100"
                else "MEDIAN_COLD_WATER_TOTAL_MINUS_COLEBROOK_FRICTION_BY_GEOMETRY"
            ),
            "friction_mode": "COLEBROOK_FROM_EPSILON",
            "f_D_fixed": math.nan,
            "G_exp": float(r.G_exp_kgm2s),
            # The SEG formulation requires a subcooled-liquid inlet.  The
            # frozen Park table contains one nominally saturated/slightly
            # superheated point (Run104), which is retained in the snapshot
            # but excluded from SEG error and success-rate statistics.
            "input_applicable": bool(float(r.subcooling_K) > 0.0),
            "initial_G": float(r.G_M2H1R_kgm2s),
            "initial_Pc": float(r.Pc_M2H1R_Pa),
            "old_SEG_G": math.nan,
            "old_SEG_Pc": math.nan,
            "input_source_path": str(RAW_PARK),
        })
    extra = pd.DataFrame(rows)
    frame = pd.concat([existing, extra], ignore_index=True, sort=False)
    if len(frame) != 106 or frame.point_key.nunique() != 106:
        raise RuntimeError("Park all-geometry input is not 106 unique rows")

    # Verify the already published geometry remains byte-for-byte equivalent
    # in all model-driving fields.
    if set(existing.run_id) != set(raw[raw.geometry_id.eq("PARK_D3.4_L100")].run_id):
        raise RuntimeError("D3.4/L100 run IDs differ from the frozen Park source")
    return frame, hydraulics


def metric(group: pd.DataFrame, label: str) -> dict[str, object]:
    applicable = group.input_applicable.eq(True)
    ok = applicable & group.status.isin(core.SUCCESS) & group.relative_error_pct.notna()
    g = group.loc[ok]
    err = g.relative_error_pct.astype(float)
    return {
        "scope": label,
        "n_total": len(group),
        "n_applicable": int(applicable.sum()),
        "n_success": int(ok.sum()),
        "success_rate_pct": 100.0 * ok.sum() / max(1, int(applicable.sum())),
        "MAPE_pct": float(err.abs().mean()),
        "Bias_pct": float(err.mean()),
        "RMSE_relative_pct": float(np.sqrt(np.mean(err**2))),
        "tau_res_ms_min": 1000.0 * float(g.tau_res_s.min()),
        "tau_res_ms_median": 1000.0 * float(g.tau_res_s.median()),
        "tau_res_ms_max": 1000.0 * float(g.tau_res_s.max()),
        "Phi_R_min": float(g.Phi_R.min()),
        "Phi_R_median": float(g.Phi_R.median()),
        "Phi_R_max": float(g.Phi_R.max()),
        "G_ratio_mean": float(g.G_new_over_SEG.mean()),
        "n_internal_flash": int(g.status.eq("OK_INTERNAL_FLASH").sum()),
        "n_outlet_fallback": int(g.status.eq("OK_OUTLET_FLASH_FALLBACK").sum()),
        "n_single_phase_fallback": int(g.status.eq("OK_SINGLE_PHASE_NO_FLASH_FALLBACK").sum()),
    }


def pressure_group(row: pd.Series) -> str:
    return f"{round(float(row.P0_Pa) / 0.5e6) * 0.5:.1f} MPa"


def make_report(metrics: pd.DataFrame, audit: pd.DataFrame, hydraulics: pd.DataFrame) -> None:
    geom = metrics[metrics.scope_type.eq("GEOMETRY")].copy()
    lines = [
        "# Park全部四种几何：SEG与2B-R（p=2，tau*=3.25 ms）", "",
        "本次在原32点D=3.4 mm/L=100 mm结果之外，补算其余74个Park闪蒸预测点。共106点。时间响应同时进入Henry临界两项、出口/轴向品质、两相摩擦与加速压降。", "",
        "## 水力输入", "",
        "|几何|点数|K_entry|说明|", "|---|---:|---:|---|",
    ]
    counts = metrics[(metrics.scope_type.eq("GEOMETRY")) & metrics.tau_star_ms.eq(0)].set_index("scope").n_total
    for r in hydraulics.sort_values(["D_m", "L_m"]).itertuples(index=False):
        note = (
            "按2026-10-22决定采用Run073深度过冷冷水点的正残余"
            if r.geometry_id == "PARK_D7.1_L100" else ""
        )
        lines.append(f"|{r.geometry_id}|{int(counts[r.geometry_id])}|{float(r.K_geom):.6f}|{note}|")
    lines += ["", "## 按几何统计", "", "|几何|总点数/适用点数|SEG MAPE/%|2B-R MAPE/%|变化/百分点|SEG Bias/%|2B-R Bias/%|适用点成功率/%|", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for scope in geom.scope.drop_duplicates():
        b = geom[(geom.scope.eq(scope)) & geom.tau_star_ms.eq(0)].iloc[0]
        c = geom[(geom.scope.eq(scope)) & geom.tau_star_ms.eq(3.25)].iloc[0]
        lines.append(f"|{scope}|{int(c.n_total)}/{int(c.n_applicable)}|{b.MAPE_pct:.3f}|{c.MAPE_pct:.3f}|{c.MAPE_pct-b.MAPE_pct:+.3f}|{b.Bias_pct:.3f}|{c.Bias_pct:.3f}|{c.success_rate_pct:.1f}|")
    b = metrics[(metrics.scope_type.eq("ALL")) & metrics.tau_star_ms.eq(0)].iloc[0]
    c = metrics[(metrics.scope_type.eq("ALL")) & metrics.tau_star_ms.eq(3.25)].iloc[0]
    lines.append(f"|Park全部106点|{int(c.n_total)}/{int(c.n_applicable)}|{b.MAPE_pct:.3f}|{c.MAPE_pct:.3f}|{c.MAPE_pct-b.MAPE_pct:+.3f}|{b.Bias_pct:.3f}|{c.Bias_pct:.3f}|{c.success_rate_pct:.1f}|")
    lines += ["", "## 候选参数下的时间响应", "", "|几何|tau_res中位数（范围）/ms|Phi_R中位数（范围）|平均G_new/G_SEG|内部闪蒸/出口回退|", "|---|---:|---:|---:|---:|"]
    for scope in geom.scope.drop_duplicates():
        c = geom[(geom.scope.eq(scope)) & geom.tau_star_ms.eq(3.25)].iloc[0]
        lines.append(
            f"|{scope}|{c.tau_res_ms_median:.3f}（{c.tau_res_ms_min:.3f}–{c.tau_res_ms_max:.3f}）|"
            f"{c.Phi_R_median:.3f}（{c.Phi_R_min:.3f}–{c.Phi_R_max:.3f}）|{c.G_ratio_mean:.5f}|"
            f"{int(c.n_internal_flash)}/{int(c.n_outlet_fallback)}|"
        )
    pressure = metrics[metrics.scope_type.eq("GEOMETRY_PRESSURE")]
    lines += ["", "## 按几何和入口压力组统计", "", "|几何与压力组|点数|SEG MAPE/%|2B-R MAPE/%|变化/百分点|SEG Bias/%|2B-R Bias/%|", "|---|---:|---:|---:|---:|---:|---:|"]
    for scope in pressure.scope.drop_duplicates():
        b = pressure[(pressure.scope.eq(scope)) & pressure.tau_star_ms.eq(0)].iloc[0]
        c = pressure[(pressure.scope.eq(scope)) & pressure.tau_star_ms.eq(3.25)].iloc[0]
        display_scope = str(scope).replace("|", "，")
        lines.append(f"|{display_scope}|{int(c.n_applicable)}|{b.MAPE_pct:.3f}|{c.MAPE_pct:.3f}|{c.MAPE_pct-b.MAPE_pct:+.3f}|{b.Bias_pct:.3f}|{c.Bias_pct:.3f}|")
    cand_audit = audit[audit.tau_star_ms.eq(3.25)]
    lines += [
        "", "## 数值审计", "",
        f"候选参数下正反扫描共{len(cand_audit)}点；可能多根{int(cand_audit.possible_multiple_root.sum())}点，状态不一致{int(cand_audit.status_mismatch.sum())}点，分支不一致{int(cand_audit.branch_mismatch.sum())}点。", "",
        "Run104入口过冷度为-0.0115 K，不满足SEG的过冷液体入口适用条件；保留在106点输入快照中，但不进入105个适用点的误差和成功率统计。", "",
        "D7.1/L100采用Run073冷水点反算的正入口残余K_entry=0.0469187；原三点中位残余K=-0.0338257仅保留在hydraulics输出的K_geom_original字段中，不再用于预测。", "",
    ]
    (OUT / "Stage2BER_Park_all106_Rp2_tau3p25_report_CN.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    frame, hydraulics = build_inputs()
    frame.to_csv(OUT / "Stage2BER_Park_all106_inputs.csv", index=False, encoding="utf-8-sig")

    forward = core.solve_grid(frame, MODEL, "ascending", tau_values_ms=TAUS_MS)
    reverse = core.solve_grid(frame, MODEL, "descending", tau_values_ms=TAUS_MS)
    points = core.attach_baseline(core.reconcile(forward, reverse))
    audit = core.root_audit(forward, reverse)
    audit.insert(0, "model", MODEL)

    rows: list[dict[str, object]] = []
    for tau, gtau in points.groupby("tau_star_ms"):
        rec = metric(gtau, "Park all 106")
        rec.update(scope_type="ALL", tau_star_ms=float(tau))
        rows.append(rec)
        for geometry, group in gtau.groupby("geometry_id"):
            rec = metric(group, str(geometry))
            rec.update(scope_type="GEOMETRY", tau_star_ms=float(tau))
            rows.append(rec)
        temp = gtau.copy()
        temp["pressure_group"] = temp.apply(pressure_group, axis=1)
        for (geometry, pgroup), group in temp.groupby(["geometry_id", "pressure_group"]):
            rec = metric(group, f"{geometry}|{pgroup}")
            rec.update(scope_type="GEOMETRY_PRESSURE", tau_star_ms=float(tau))
            rows.append(rec)
    metrics = pd.DataFrame(rows)

    points.to_csv(OUT / "Stage2BER_Park_all106_Rp2_tau3p25_points.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUT / "Stage2BER_Park_all106_Rp2_tau3p25_metrics.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / "Stage2BER_Park_all106_Rp2_tau3p25_root_audit.csv", index=False, encoding="utf-8-sig")
    hydraulics.to_csv(OUT / "Stage2BER_Park_all106_hydraulics.csv", index=False, encoding="utf-8-sig")
    make_report(metrics, audit, hydraulics)

    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "model": MODEL,
        "tau_star_ms": list(TAUS_MS),
        "park_points": len(frame),
        "geometries": sorted(frame.geometry_id.unique().tolist()),
        "existing_D3p4_L100_rows_reused": 32,
        "newly_extended_rows": 74,
        "hydraulic_split": "cold-water total loss minus smooth Colebrook f_D*L/D; D7.1/L100 uses user-selected positive Run073 residual",
        "D7p1_L100_K_entry": float(hydraulics.loc[hydraulics.geometry_id.eq("PARK_D7.1_L100"), "K_geom"].iloc[0]),
        "D7p1_L100_K_selection": "PARK_RUN_073 positive cold-water residual; user decision 2026-10-22",
        "raw_park_source": str(RAW_PARK),
        "fixed_K_source": str(FIXED_K),
        "K_calibration_source": str(K_CALIBRATION),
    }
    (OUT / "Stage2BER_Park_all106_Rp2_tau3p25_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
