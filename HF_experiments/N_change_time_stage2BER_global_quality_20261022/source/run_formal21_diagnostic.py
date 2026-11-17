"""Scan the historical L3-1 Formal21 set with the global-quality 2B models.

This is a same-sample calibration diagnostic.  It intentionally does not use
Training21 and must not be described as independent validation when the
minimum-MAPE tau_star is selected on Formal21 itself.
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

import run_both_terms as core


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = ROOT / "outputs"
FORMAL = DATA / "l31_formal21_inputs_K023.csv"
FORMAL_TAUS_MS = (
    0.0, 0.1, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0,
    2.25, 2.5, 2.75, 3.0, 3.25, 3.5, 4.0, 5.0,
    7.5, 10.0, 12.0, 14.0, 15.0, 16.0, 18.0, 20.0,
    22.0, 25.0, 30.0, 40.0,
)


def main() -> None:
    frame = pd.read_csv(FORMAL)
    if len(frame) != 21 or frame.point_key.nunique() != 21:
        raise RuntimeError("expected 21 unique Formal L3-1 points")
    if not (
        frame.K_entry.eq(0.23).all()
        and frame.epsilon_m.eq(25e-6).all()
        and frame.friction_mode.eq("COLEBROOK_FROM_EPSILON").all()
        and frame.input_applicable.eq(True).all()
    ):
        raise RuntimeError("Formal21 hydraulic/applicability scope is not frozen K=0.23")

    points_all = []
    audits = []
    for model in core.MODELS:
        forward = core.solve_grid(frame, model, "ascending", tau_values_ms=FORMAL_TAUS_MS)
        reverse = core.solve_grid(frame, model, "descending", tau_values_ms=FORMAL_TAUS_MS)
        points_all.append(core.attach_baseline(core.reconcile(forward, reverse)))
        audit = core.root_audit(forward, reverse)
        audit.insert(0, "model", model)
        audits.append(audit)

    points = pd.concat(points_all, ignore_index=True)
    audit = pd.concat(audits, ignore_index=True)
    metrics = pd.DataFrame(
        core.metric(group, "L3-1 Formal21")
        for _, group in points.groupby(["model", "tau_star_ms"], sort=True)
    )

    selections = []
    for model, group in metrics.groupby("model"):
        eligible = group[group.success_rate_applicable_pct.eq(100)].copy()
        eligible["formal_rank"] = eligible.MAPE_pct.rank(method="first").astype(int)
        eligible["selected_on_Formal21"] = eligible.formal_rank.eq(1)
        baseline = float(eligible.loc[eligible.tau_star_ms.eq(0), "MAPE_pct"].iloc[0])
        eligible["improvement_vs_SEG_pp"] = baseline - eligible.MAPE_pct
        selections.append(eligible.sort_values(["formal_rank", "tau_star_ms"]))
    selection = pd.concat(selections, ignore_index=True)

    OUT.mkdir(parents=True, exist_ok=True)
    points.to_csv(OUT / "Stage2BER_global_quality_Formal21_points.csv", index=False, encoding="utf-8-sig")
    metrics.to_csv(OUT / "Stage2BER_global_quality_Formal21_metrics.csv", index=False, encoding="utf-8-sig")
    selection.to_csv(OUT / "Stage2BER_global_quality_Formal21_selection.csv", index=False, encoding="utf-8-sig")
    audit.to_csv(OUT / "Stage2BER_global_quality_Formal21_root_audit.csv", index=False, encoding="utf-8-sig")

    fig, ax = plt.subplots(figsize=(7.2, 4.6))
    for model, group in metrics.groupby("model"):
        ax.plot(group.tau_star_ms, group.MAPE_pct, marker="o", label=model)
        chosen = selection[(selection.model.eq(model)) & selection.selected_on_Formal21].iloc[0]
        ax.scatter([chosen.tau_star_ms], [chosen.MAPE_pct], s=75, zorder=5)
    ax.set(xlabel=r"$\tau_*$ (ms)", ylabel="MAPE (%)", title="L3-1 Formal21 same-sample sensitivity")
    ax.grid(alpha=.25)
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "Stage2BER_global_quality_Formal21_sensitivity.png", dpi=180)
    plt.close(fig)

    training_locked = {"2B-E": 3.0, "2B-R_p2": 1.5}
    lines = [
        "# L3-1 Formal21诊断：临界条件与轴向品质共同时间响应", "",
        "本报告完全不使用Training21。Formal21共21点，统一采用K_entry=0.23、epsilon=25 μm和Colebrook。", "",
        "注意：若在Formal21上选择最小MAPE的tau_star，则下表是同集标定性能，不是独立验证性能。", "",
        "|模型|Formal最优tau_star/ms|Formal MAPE/%|Bias/%|相对SEG改善/百分点|Training锁定tau_star/ms|锁定参数Formal MAPE/%|", 
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    summary = {}
    for model in core.MODELS:
        chosen = selection[(selection.model.eq(model)) & selection.selected_on_Formal21].iloc[0]
        locked_tau = training_locked[model]
        locked = metrics[(metrics.model.eq(model)) & metrics.tau_star_ms.eq(locked_tau)].iloc[0]
        lines.append(
            f"|{model}|{chosen.tau_star_ms:g}|{chosen.MAPE_pct:.3f}|{chosen.Bias_pct:.3f}|"
            f"{chosen.improvement_vs_SEG_pp:.3f}|{locked_tau:g}|{locked.MAPE_pct:.3f}|"
        )
        summary[model] = {
            "formal_selected_tau_star_ms": float(chosen.tau_star_ms),
            "formal_selected_MAPE_pct": float(chosen.MAPE_pct),
            "training_locked_tau_star_ms": locked_tau,
            "training_locked_Formal_MAPE_pct": float(locked.MAPE_pct),
        }
    lines += ["", "## 完整扫描", "", "|模型|tau_star/ms|MAPE/%|Bias/%|成功率/%|", "|---|---:|---:|---:|---:|"]
    for row in metrics.sort_values(["model", "tau_star_ms"]).itertuples():
        lines.append(
            f"|{row.model}|{row.tau_star_ms:g}|{row.MAPE_pct:.3f}|{row.Bias_pct:.3f}|"
            f"{row.success_rate_applicable_pct:.1f}|"
        )
    multiple = int(audit.possible_multiple_root.sum())
    mismatch = int(audit.status_mismatch.sum())
    lines += ["", "## 数值审计", "", f"正反扫描共{len(audit)}条；可能多根{multiple}条，状态不一致{mismatch}条。", ""]
    (OUT / "Stage2BER_global_quality_Formal21_report_CN.md").write_text("\n".join(lines), encoding="utf-8")

    manifest = {
        "scope": "historical L3-1 Formal21 only; same-sample diagnostic",
        "Training21_used": False,
        "Formal21_points": 21,
        "L31_K_entry": 0.23,
        "L31_epsilon_m": 25e-6,
        "friction": "Colebrook",
        "tau_star_ms": list(FORMAL_TAUS_MS),
        "summary": summary,
        "possible_multiple_roots": multiple,
        "status_mismatches": mismatch,
    }
    (OUT / "Stage2BER_global_quality_Formal21_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
