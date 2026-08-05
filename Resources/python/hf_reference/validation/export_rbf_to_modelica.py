"""把训练完成的自适应RBF参数导出为Modelica常量包。"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Iterable


PROJECT_ROOT = Path(__file__).resolve().parents[4]


def 数值(value: float) -> str:
    """使用足够的有效数字，保证Python与Modelica参数一致。"""
    return format(float(value), ".17g")


def 向量(values: Iterable[float]) -> str:
    return "{" + ", ".join(数值(value) for value in values) + "}"


def 矩阵(rows: list[list[float]], indent: str = "    ") -> str:
    return "[\n" + ";\n".join(indent + ", ".join(数值(value) for value in row) for row in rows) + "\n  ]"


def 读取输入范围(database_path: Path) -> tuple[float, float, float, float]:
    with database_path.open("r", encoding="utf-8-sig", newline="") as file:
        rows = [row for row in csv.DictReader(file) if row["converged"].lower() == "true"]
    pressure = [float(row["p_up_Pa"]) for row in rows]
    enthalpy = [float(row["h_up_J_kg"]) for row in rows]
    return min(pressure), max(pressure), min(enthalpy), max(enthalpy)


def main() -> int:
    parser = argparse.ArgumentParser(description="导出自适应RBF的Modelica参数")
    parser.add_argument(
        "--model",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "HF_fast_predictor_v2"
            / "adaptive_hf_rbf_model_v2.json"
        ),
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=(
            PROJECT_ROOT
            / "AP1000_test"
            / "HF_validation"
            / "HF_database_v1"
            / "HF_state_database.csv"
        ),
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=(PROJECT_ROOT / "AP1000_test" / "HF_RBF" / "Data.mo"),
    )
    args = parser.parse_args()

    data = json.loads(args.model.read_text(encoding="utf-8"))
    base = data["base"]
    p_min, p_max, h_min, h_max = 读取输入范围(args.database)
    n_base = len(base["centers"])
    n_residual = len(data["correction_centers"])
    n_features = len(base["weights"])

    content = f'''within TRANSFORM.AP1000_test.HF_RBF;
package Data "由Python训练结果自动生成的RBF固定参数"
  extends Modelica.Icons.Package;

  constant Integer nInput = 2 "输入数量：压力和比焓";
  constant Integer nOutput = 3 "输出数量：临界压力比、干度和质量通量";
  constant Integer nBase = {n_base} "基础RBF中心数";
  constant Integer nPolynomial = 6 "二次多项式特征数";
  constant Integer nBaseFeatures = {n_features} "基础层总特征数";
  constant Integer nResidual = {n_residual} "残差RBF中心数";

  constant Real inputMean[nInput] = {向量(base["input_mean"])}
    "输入变换后的均值";
  constant Real inputScale[nInput] = {向量(base["input_scale"])}
    "输入变换后的标准差";
  constant Real outputMean[nOutput] = {向量(base["output_mean"])}
    "基础层输出均值";
  constant Real outputScale[nOutput] = {向量(base["output_scale"])}
    "基础层输出标准差";

  constant Real baseLengthScale = {数值(base["length_scale"])} "基础高斯核宽度";
  constant Real residualLengthScale = {数值(data["correction_length_scale"])}
    "残差高斯核宽度";
  constant Real gateScale = {数值(data["gate_scale"])} "可信度门控宽度";
  constant Real correctionGain = {数值(data["correction_gain"])} "残差校正增益";
  constant Modelica.Units.SI.Pressure pDownTraining = {数值(base["p_down_pa"])}
    "训练数据库采用的固定大气背压";

  constant Modelica.Units.SI.Pressure pMinTraining = {数值(p_min)}
    "训练数据库最小上游压力";
  constant Modelica.Units.SI.Pressure pMaxTraining = {数值(p_max)}
    "训练数据库最大上游压力";
  constant Modelica.Units.SI.SpecificEnthalpy hMinTraining = {数值(h_min)}
    "训练数据库最小上游比焓";
  constant Modelica.Units.SI.SpecificEnthalpy hMaxTraining = {数值(h_max)}
    "训练数据库最大上游比焓";

  constant Real baseCenters[nBase,nInput] = {矩阵(base["centers"])}
    "标准化坐标中的基础RBF中心";

  constant Real baseWeights[nBaseFeatures,nOutput] = {矩阵(base["weights"])}
    "基础RBF与二次多项式权重";

  constant Real residualCenters[nResidual,nInput] = {矩阵(data["correction_centers"])}
    "标准化坐标中的残差RBF中心";

  constant Real residualWeights[nResidual,nOutput] = {矩阵(data["correction_weights"])}
    "残差RBF权重，直接作用于变换输出";

  annotation (Documentation(info="<html><p>本文件由export_rbf_to_modelica.py自动生成，不应手工修改数值。</p><p>数据来源为adaptive_hf_rbf_model_v2.json。</p></html>"));
end Data;
'''
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(content, encoding="utf-8")
    print(f"已生成：{args.output}")
    print(f"基础中心：{n_base}，残差中心：{n_residual}，基础特征：{n_features}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
