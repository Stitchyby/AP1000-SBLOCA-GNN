"""Analyze M2-D1 inverse diagnostics by source and across x_E bins."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from HF_M0_M1.scripts._common import PROJECT_ROOT


SOURCE_ORDER = ["PARK", "SOZZI_SUTHERLAND", "MARVIKEN"]
FEATURES_N = [
    ("xeq_N_required", "x_E"),
    ("subcooling_K", "DeltaT_sub"),
    ("P0_Pa", "P0"),
    ("D_m", "D"),
    ("L_over_D", "L_over_D"),
]
FEATURES_ZETA = [
    ("xeq_zeta_required", "x_E"),
    ("subcooling_K", "DeltaT_sub"),
    ("P0_Pa", "P0"),
    ("D_m", "D"),
    ("L_over_D", "L_over_D"),
]


def _numeric(df: pd.DataFrame) -> pd.DataFrame:
    columns = [
        "P0_Pa", "subcooling_K", "D_m", "L_m", "L_over_D", "G_exp_kgm2s",
        "error_M2H1R_pct", "xeq_N_required", "N_HF_at_PcN", "N_required",
        "N_ratio_required_to_HF", "Delta_N", "N_reconstruction_error",
        "xeq_zeta_required", "N_HF_at_Pczeta", "zeta_total_required",
        "zeta_H1_physical", "zeta_extra", "zeta_reconstruction_error",
    ]
    for column in columns:
        df[column] = pd.to_numeric(df[column], errors="coerce")
    return df


def _correlations(prediction: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    scopes = [("ALL", prediction)] + [
        (source, prediction[prediction["source"] == source]) for source in SOURCE_ORDER
    ]
    targets = [
        ("N_required", "N_inversion_status", "OK", FEATURES_N),
        ("zeta_extra", "zeta_inversion_status", "OK", FEATURES_ZETA),
    ]
    for scope, frame in scopes:
        for target, status_column, required_status, features in targets:
            valid_target = frame[frame[status_column] == required_status]
            for feature, feature_label in features:
                clean = valid_target.dropna(subset=[target, feature])
                unique_x = int(clean[feature].nunique())
                unique_y = int(clean[target].nunique())
                if len(clean) < 3:
                    rho = pvalue = float("nan")
                    status = "INSUFFICIENT_POINTS"
                elif unique_x < 2 or unique_y < 2:
                    rho = pvalue = float("nan")
                    status = "CONSTANT_INPUT_OR_TARGET"
                else:
                    result = spearmanr(clean[feature], clean[target])
                    rho = float(result.statistic)
                    pvalue = float(result.pvalue)
                    status = "OK"
                rows.append(
                    {
                        "scope": scope,
                        "target": target,
                        "feature": feature_label,
                        "feature_column": feature,
                        "n": len(clean),
                        "unique_feature_values": unique_x,
                        "spearman_rho": rho,
                        "p_value": pvalue,
                        "correlation_status": status,
                        "population": "PREDICTION_ONLY",
                    }
                )
    return pd.DataFrame(rows)


def _collapse_bins(prediction: pd.DataFrame, width: float) -> pd.DataFrame:
    valid = prediction[
        (prediction["N_inversion_status"] == "OK")
        & prediction["xeq_N_required"].notna()
        & prediction["N_required"].notna()
    ].copy()
    valid["bin_index"] = np.floor(valid["xeq_N_required"] / width).astype(int)
    source_rows: list[dict[str, object]] = []
    grouped_stats: dict[int, list[dict[str, object]]] = {}
    for (bin_index, source), group in valid.groupby(["bin_index", "source"]):
        values = group["N_required"]
        q1 = float(values.quantile(0.25))
        q3 = float(values.quantile(0.75))
        item = {
            "record_type": "SOURCE",
            "bin_index": int(bin_index),
            "xeq_bin_left": float(bin_index * width),
            "xeq_bin_right": float((bin_index + 1) * width),
            "xeq_bin_center": float((bin_index + 0.5) * width),
            "source": source,
            "sources_present": source,
            "n": int(len(group)),
            "median_N_required": float(values.median()),
            "q1_N_required": q1,
            "q3_N_required": q3,
            "IQR_N_required": q3 - q1,
            "min_N_required": float(values.min()),
            "max_N_required": float(values.max()),
            "source_count": 1,
            "qualified_source_count": 1 if len(group) >= 2 else 0,
            "qualified_sources": source if len(group) >= 2 else "",
            "all_sources_have_at_least_two_points": len(group) >= 2,
            "IQR_common_overlap": "",
            "mutual_median_containment": "",
            "median_spread": "",
            "collapse_flag": "SOURCE_STATISTICS",
        }
        source_rows.append(item)
        grouped_stats.setdefault(int(bin_index), []).append(item)

    cross_rows: list[dict[str, object]] = []
    for bin_index, items in sorted(grouped_stats.items()):
        qualified = [item for item in items if int(item["n"]) >= 2]
        sources = sorted(str(item["source"]) for item in items)
        all_have_two = len(qualified) == len(items)
        if len(qualified) >= 2:
            overlap = max(float(item["q1_N_required"]) for item in qualified) <= min(
                float(item["q3_N_required"]) for item in qualified
            )
            mutual_median_containment = all(
                float(other["q1_N_required"])
                <= float(item["median_N_required"])
                <= float(other["q3_N_required"])
                for item in qualified
                for other in qualified
            )
            flag = "N_COLLAPSE_GOOD" if mutual_median_containment else "N_COLLAPSE_POOR"
            medians = [float(item["median_N_required"]) for item in qualified]
            spread: float | str = max(medians) - min(medians)
        else:
            overlap = ""
            mutual_median_containment = ""
            flag = "INSUFFICIENT_SOURCE_OVERLAP"
            spread = ""
        cross_rows.append(
            {
                "record_type": "CROSS_SOURCE",
                "bin_index": bin_index,
                "xeq_bin_left": float(bin_index * width),
                "xeq_bin_right": float((bin_index + 1) * width),
                "xeq_bin_center": float((bin_index + 0.5) * width),
                "source": "ALL",
                "sources_present": ";".join(sources),
                "n": sum(int(item["n"]) for item in items),
                "median_N_required": "",
                "q1_N_required": "",
                "q3_N_required": "",
                "IQR_N_required": "",
                "min_N_required": "",
                "max_N_required": "",
                "source_count": len(items),
                "qualified_source_count": len(qualified),
                "qualified_sources": ";".join(sorted(str(item["source"]) for item in qualified)),
                "all_sources_have_at_least_two_points": all_have_two,
                "IQR_common_overlap": overlap,
                "mutual_median_containment": mutual_median_containment,
                "median_spread": spread,
                "collapse_flag": flag,
            }
        )
    return pd.DataFrame(source_rows + cross_rows).sort_values(
        ["bin_index", "record_type", "source"]
    )


def _descriptive(prediction: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    scopes = [("ALL", prediction)] + [
        (source, prediction[prediction["source"] == source]) for source in SOURCE_ORDER
    ]
    variables = [
        ("N_required", "N_inversion_status"),
        ("N_ratio_required_to_HF", "N_inversion_status"),
        ("Delta_N", "N_inversion_status"),
        ("zeta_extra", "zeta_inversion_status"),
    ]
    for scope, frame in scopes:
        for variable, status_column in variables:
            clean = frame[frame[status_column] == "OK"][variable].dropna()
            if clean.empty:
                continue
            rows.append(
                {
                    "scope": scope,
                    "variable": variable,
                    "n": int(len(clean)),
                    "mean": float(clean.mean()),
                    "median": float(clean.median()),
                    "q1": float(clean.quantile(0.25)),
                    "q3": float(clean.quantile(0.75)),
                    "IQR": float(clean.quantile(0.75) - clean.quantile(0.25)),
                    "min": float(clean.min()),
                    "max": float(clean.max()),
                    "negative_count": int((clean < 0.0).sum()),
                    "above_one_count": int((clean > 1.0).sum()),
                    "population": "PREDICTION_ONLY",
                }
            )
    return pd.DataFrame(rows)


def _write_summary(
    all_rows: pd.DataFrame,
    prediction: pd.DataFrame,
    correlations: pd.DataFrame,
    collapse: pd.DataFrame,
    descriptive: pd.DataFrame,
    output: Path,
) -> None:
    def rho(scope: str, target: str, feature: str) -> tuple[float, int]:
        row = correlations[
            (correlations["scope"] == scope)
            & (correlations["target"] == target)
            & (correlations["feature"] == feature)
        ].iloc[0]
        return float(row["spearman_rho"]), int(row["n"])

    def stat(scope: str, variable: str, column: str) -> float:
        row = descriptive[
            (descriptive["scope"] == scope) & (descriptive["variable"] == variable)
        ].iloc[0]
        return float(row[column])

    n_ok = prediction[prediction["N_inversion_status"] == "OK"]
    zeta_ok = prediction[prediction["zeta_inversion_status"] == "OK"]
    n_invalid = prediction[prediction["N_inversion_status"] != "OK"]
    n_outside = prediction[prediction["N_inversion_flag"].fillna("").str.contains("N_REQ_OUTSIDE_HF_PHYSICAL_RANGE")]
    zeta_negative = zeta_ok[zeta_ok["zeta_extra"] < 0.0]
    assumed_atmosphere = prediction[
        prediction["Pb_basis"].fillna("").str.contains("STANDARD_ATMOSPHERE")
    ]
    n_recon_max = float(n_ok["N_reconstruction_error"].abs().max())
    zeta_recon_max = float(zeta_ok["zeta_reconstruction_error"].abs().max())
    cross = collapse[collapse["record_type"] == "CROSS_SOURCE"]
    collapse_good = int((cross["collapse_flag"] == "N_COLLAPSE_GOOD").sum())
    collapse_poor = int((cross["collapse_flag"] == "N_COLLAPSE_POOR").sum())
    collapse_insufficient = int((cross["collapse_flag"] == "INSUFFICIENT_SOURCE_OVERLAP").sum())

    park_n_x, park_n_x_n = rho("PARK", "N_required", "x_E")
    marv_n_x, marv_n_x_n = rho("MARVIKEN", "N_required", "x_E")
    park_n_sub, park_n_sub_n = rho("PARK", "N_required", "DeltaT_sub")
    marv_n_sub, marv_n_sub_n = rho("MARVIKEN", "N_required", "DeltaT_sub")
    park_z_x, park_z_x_n = rho("PARK", "zeta_extra", "x_E")
    marv_z_x, marv_z_x_n = rho("MARVIKEN", "zeta_extra", "x_E")
    park_z_sub, park_z_sub_n = rho("PARK", "zeta_extra", "DeltaT_sub")
    marv_z_sub, marv_z_sub_n = rho("MARVIKEN", "zeta_extra", "DeltaT_sub")
    park_z_ld, park_z_ld_n = rho("PARK", "zeta_extra", "L_over_D")
    marv_z_ld, marv_z_ld_n = rho("MARVIKEN", "zeta_extra", "L_over_D")

    source_lines = []
    for source in SOURCE_ORDER:
        frame = prediction[prediction["source"] == source]
        source_lines.append(
            f"- {source}：预测点 {len(frame)}；N 反演成功 {(frame['N_inversion_status'] == 'OK').sum()}；"
            f"额外损失反演成功 {(frame['zeta_inversion_status'] == 'OK').sum()}。"
        )

    lines = [
        "# M2-D1 反演机制诊断摘要",
        "",
        "## 1. 诊断范围与约束",
        "",
        "本阶段以更新后的 M2-H1R 为预测基线：Park 直接采用冷水实验反算的总损失，不再拆分粗糙度、K 与 f_D L/D；Sozzi 和 Marviken 保持原有 K+f_D L/D 规则。HF Eq.(45) 和原始 N(x_E) 关联式均未修改。实验质量通量 G_exp 只用于事后反演，逐点反演结果全部标记为 DIAGNOSTIC_ONLY，不得直接写回预测模型。",
        "",
        f"逐点诊断表包含 {len(all_rows)} 个有效液相点，其中 {len(prediction)} 个为正式预测点，另外 {len(all_rows) - len(prediction)} 个为 Marviken 的 K 代理标定点。机制统计只使用正式预测点。",
        "",
        *source_lines,
        "",
        f"本版统一采用标准大气压 Pb=101325 Pa。Sozzi 与 Marviken 共 {len(assumed_atmosphere[assumed_atmosphere['source'].isin(['SOZZI_SUTHERLAND', 'MARVIKEN'])])} 个预测点均已在 Pb_basis 中标明依据：Sozzi 为文献支持的大气排放；Marviken 为本项目统一建模假设。Marviken 原试验实际排入安全壳，安全壳背压随时间变化，因此 101325 Pa 不标记为逐点实测值。",
        "该背压仅作为临界压力求根下界。Sozzi 和 Marviken 当前反演得到的临界压力均远高于 101325 Pa，因此本次背压字段迁移不改变 HF 预测或 M2-D1 反演数值。",
        "",
        "## 2. N_required 反演",
        "",
        f"在 {len(prediction)} 个预测点中，{len(n_ok)} 个成功得到 N_required；{len(n_invalid)} 个点无法定义 N_required，因为由当前来源对应的水力基线和 G_exp 反算出的临界压力仍位于 x_E≤0 的未闪蒸区域。该失败本身是机制证据，未对 x_E 或 N 进行强制修正。",
        "",
        f"成功点中有 {len(n_outside)} 个 N_required>1，均保留原值并标记 N_REQ_OUTSIDE_HF_PHYSICAL_RANGE。N 回代的最大相对误差为 {n_recon_max:.3e}。",
        "",
        "各来源 N_required/N_HF 的中位数为：",
        "",
        f"- Park：{stat('PARK', 'N_ratio_required_to_HF', 'median'):.3f}。",
        f"- Sozzi：{stat('SOZZI_SUTHERLAND', 'N_ratio_required_to_HF', 'median'):.3f}。",
        f"- Marviken：{stat('MARVIKEN', 'N_ratio_required_to_HF', 'median'):.3f}。",
        "",
        "N_required 没有表现为统一的 x_E 单变量函数：",
        "",
        f"- Park：N_required 与 x_E 的 Spearman rho={park_n_x:.3f}（n={park_n_x_n}），与过冷度 rho={park_n_sub:.3f}（n={park_n_sub_n}）。",
        f"- Marviken：N_required 与 x_E 的 rho={marv_n_x:.3f}（n={marv_n_x_n}），与过冷度 rho={marv_n_sub:.3f}（n={marv_n_sub_n}）。",
        "",
        f"按 x_E=0.005 分箱后，跨来源可比较区间中 N_COLLAPSE_GOOD={collapse_good}、N_COLLAPSE_POOR={collapse_poor}、信息不足={collapse_insufficient}。Sozzi 每个重叠分箱通常只有1个点，因此不把其单点视为统计塌缩证据。原始分箱中位数、IQR 和来源覆盖均保存在 M2D1_xeq_bin_collapse.csv。",
        "",
        "因此，当前数据不支持直接把下一阶段简化为重新拟合一个统一的 N=F(x_E)。这不等于证明 N 完全正确，而是说明逐点所需 N 仍明显携带过冷度和装置/几何信息。",
        "",
        "## 3. zeta_extra 反演",
        "",
        f"全部 {len(zeta_ok)} 个正式预测点都在物理压力区间内找到原 HF N(x_E) 的质量通量根。zeta_extra 回代的最大相对误差为 {zeta_recon_max:.3e}。",
        "",
        "zeta_extra 的中位数为：",
        "",
        f"- Park：{stat('PARK', 'zeta_extra', 'median'):.3f}。",
        f"- Sozzi：{stat('SOZZI_SUTHERLAND', 'zeta_extra', 'median'):.3f}。",
        f"- Marviken：{stat('MARVIKEN', 'zeta_extra', 'median'):.3f}。",
        "",
        f"共有 {len(zeta_negative)} 个预测点得到负 zeta_extra，未截成0；其余点主要需要正的额外损失。",
        "",
        "状态和几何相关性为：",
        "",
        f"- Park：zeta_extra 与 x_E 的 rho={park_z_x:.3f}（n={park_z_x_n}），与过冷度 rho={park_z_sub:.3f}（n={park_z_sub_n}），与 L/D rho={park_z_ld:.3f}（n={park_z_ld_n}）。",
        f"- Marviken：zeta_extra 与 x_E 的 rho={marv_z_x:.3f}（n={marv_z_x_n}），与过冷度 rho={marv_z_sub:.3f}（n={marv_z_sub_n}），与 L/D rho={marv_z_ld:.3f}（n={marv_z_ld_n}）。",
        "",
        "当前数据库没有 L_sat/L 或闪蒸位置字段，因此没有绘制 zeta_extra 与两相段长度的关系，也没有从论文图像中猜测该量。",
        "",
        "## 4. 机制判断",
        "",
        "按照本阶段预先设定的决策规则，当前证据更符合情况 B：",
        "",
        "- N_required 在相同 x_E 附近存在明显分支和较宽离散，Park 与 Marviken 内部的 N_required-x_E 相关性都很弱，不能形成稳定的跨数据集 N=F(x_E) 塌缩。",
        "- zeta_extra 在 Park 和 Marviken 中都随 x_E 增大而明显增加、随过冷度增加而降低，并且与 L/D 存在中等相关。",
        f"- {len(n_invalid)} 个 N 反演失败点说明，当前水力基线在这些实验流量下不能把压力降到闪蒸区，而额外损失反演对全部点均可求解。",
        "",
        "因此，下一步优先建议研究 M2-H2，而不是直接拟合 M2-N1。该建议是机制优先级判断，不是已经证明某一具体两相摩擦公式。",
        "",
        "如果后续进入 H2，Park 的修正结构应为：",
        "",
        "zeta_total = zeta_cold,total + zeta_extra",
        "",
        "其中 zeta_cold,total 已经包含冷水条件下的全部管道与局部损失，后续不得再次叠加单相 f_D L/D；否则会重复计算部分管道损失。Sozzi 与 Marviken 仍可在各自 K+f_D L/D 基线上研究额外项。",
        "",
        "## 5. 本阶段停止位置",
        "",
        "本阶段没有拟合新的 N 关联式，没有拟合 zeta_extra 关联式，没有实现两相摩擦或闪蒸位置模型，也没有修改 Modelica。若进入下一阶段，应先补充或建立可验证的闪蒸位置/两相段长度信息，再设计 M2-H2。",
    ]
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=PROJECT_ROOT / "results/m2_d1/M2D1_diagnostics_all_points.csv")
    parser.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "results/m2_d1")
    parser.add_argument("--bin-width", type=float, default=0.005)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    df = _numeric(pd.read_csv(args.input))
    prediction = df[df["diagnostic_role"] == "PREDICTION"].copy()
    correlations = _correlations(prediction)
    collapse = _collapse_bins(prediction, args.bin_width)
    descriptive = _descriptive(prediction)
    correlations.to_csv(args.output_dir / "M2D1_correlations.csv", index=False, encoding="utf-8-sig")
    collapse.to_csv(args.output_dir / "M2D1_xeq_bin_collapse.csv", index=False, encoding="utf-8-sig")
    descriptive.to_csv(args.output_dir / "M2D1_descriptive_by_source.csv", index=False, encoding="utf-8-sig")
    _write_summary(
        df,
        prediction,
        correlations,
        collapse,
        descriptive,
        args.output_dir / "M2D1_summary.md",
    )
    print(
        {
            "prediction_rows": len(prediction),
            "correlation_rows": len(correlations),
            "collapse_rows": len(collapse),
            "descriptive_rows": len(descriptive),
        }
    )


if __name__ == "__main__":
    main()
