within TRANSFORM.AP1000_test.HF_RBF;
function predict "双层RBF快速预测临界压力、干度和理想质量通量"
  import SI = Modelica.Units.SI;

  input SI.Pressure p_up "破口上游绝对压力";
  input SI.SpecificEnthalpy h_up "破口上游比焓";
  input SI.Pressure p_down=Data.pDownTraining
    "下游压力；当前训练模型只验证过大气背压";

  output SI.Pressure Pc "理论临界压力";
  output SI.Pressure p_exit "实际出口压力=max(Pc,p_down)";
  output Real xc(min=0, max=1) "喉部干度";
  output Real G_ideal(unit="kg/(m2.s)") "不包含Cd的理想质量通量";
  output Real confidence(min=0, max=1) "残差校正的数据库覆盖可信度";
  output Real chokedFlag(min=0, max=1)
    "阻塞流诊断量：1为阻塞，0为非阻塞";

protected
  Real z[Data.nInput] "标准化输入坐标";
  Real baseNormalized[Data.nOutput] "基础层标准化输出";
  Real baseTransformed[Data.nOutput] "基础层变换输出";
  Real residual[Data.nOutput] "残差层输出";
  Real transformed[Data.nOutput] "残差校正后的变换输出";
  Real polynomial[Data.nPolynomial] "二次多项式特征";
  Real distanceSquared "当前RBF中心距离平方";
  Real minimumDistanceSquared "最近残差中心距离平方";
  Real kernel "高斯RBF核值";

algorithm
  assert(p_up > 0, "RBF预测器要求上游绝对压力大于0 Pa");

  // 输入定义必须与Python训练程序完全一致。
  z[1] := (log(p_up/1.0e6) - Data.inputMean[1])/Data.inputScale[1];
  z[2] := (h_up/1.0e6 - Data.inputMean[2])/Data.inputScale[2];

  for k in 1:Data.nOutput loop
    baseNormalized[k] := 0;
    residual[k] := 0;
  end for;

  // 第一层：160个基础高斯RBF。
  for j in 1:Data.nBase loop
    distanceSquared :=
      (z[1] - Data.baseCenters[j,1])^2 +
      (z[2] - Data.baseCenters[j,2])^2;
    kernel := exp(-distanceSquared/(Data.baseLengthScale^2));
    for k in 1:Data.nOutput loop
      baseNormalized[k] := baseNormalized[k] + kernel*Data.baseWeights[j,k];
    end for;
  end for;

  // 基础层末尾六项依次为：1、z1、z2、z1^2、z1*z2、z2^2。
  polynomial := {1, z[1], z[2], z[1]^2, z[1]*z[2], z[2]^2};
  for j in 1:Data.nPolynomial loop
    for k in 1:Data.nOutput loop
      baseNormalized[k] := baseNormalized[k] +
        polynomial[j]*Data.baseWeights[Data.nBase + j,k];
    end for;
  end for;

  for k in 1:Data.nOutput loop
    baseTransformed[k] :=
      baseNormalized[k]*Data.outputScale[k] + Data.outputMean[k];
  end for;

  // 第二层：局部残差RBF，并同时寻找最近中心用于可信度门控。
  minimumDistanceSquared := Modelica.Constants.inf;
  for j in 1:Data.nResidual loop
    distanceSquared :=
      (z[1] - Data.residualCenters[j,1])^2 +
      (z[2] - Data.residualCenters[j,2])^2;
    minimumDistanceSquared := min(minimumDistanceSquared, distanceSquared);
    kernel := exp(-distanceSquared/(Data.residualLengthScale^2));
    for k in 1:Data.nOutput loop
      residual[k] := residual[k] + kernel*Data.residualWeights[j,k];
    end for;
  end for;

  confidence := exp(-minimumDistanceSquared/(Data.gateScale^2));
  for k in 1:Data.nOutput loop
    transformed[k] := baseTransformed[k] +
      Data.correctionGain*confidence*residual[k];
  end for;

  // 输出反变换和不可违反的物理边界。
  Pc := noEvent(min(0.999999*p_up, max(1.0e-8*p_up, p_up*exp(transformed[1]))));
  xc := noEvent(min(1, max(0, transformed[2])));
  G_ideal := noEvent(exp(min(50, max(-50, transformed[3]))));

  // Pc是理论临界压力；非阻塞时实际出口压力不能低于背压。
  p_exit := noEvent(max(Pc, p_down));
  chokedFlag := noEvent(if Pc > p_down then 1 else 0);

  annotation (
    Inline=false,
    Documentation(info="<html>
<p>函数实现公式 y=y_base+gain*confidence*y_residual。</p>
<p>三个内部输出依次为ln(Pc/p_up)、xc和ln(G_ideal)。</p>
<p>函数本身不计算破口面积和Cd，便于2、4、6英寸破口共用同一组RBF参数。</p>
</html>"));
end predict;
