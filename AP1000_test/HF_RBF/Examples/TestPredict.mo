within TRANSFORM.AP1000_test.HF_RBF.Examples;
model TestPredict "与Python固定状态点进行逐量核对"
  import      Modelica.Units.SI;

  parameter SI.Pressure p_up=15.5e6;
  parameter SI.SpecificEnthalpy h_up=1.20e6;
  SI.Pressure Pc;
  SI.Pressure p_exit;
  Real xc;
  Real G_ideal(unit="kg/(m2.s)");
  Real confidence;
  Real chokedFlag;

equation
  (Pc, p_exit, xc, G_ideal, confidence, chokedFlag) =
    TRANSFORM.AP1000_test.HF_RBF.predict(p_up, h_up, Data.pDownTraining);

initial algorithm
  assert(abs(Pc - 5.323647978745e6) < 1,
    "Modelica与Python的临界压力不一致");
  assert(abs(xc - 0.0097068) < 1.0e-5,
    "Modelica与Python的喉部干度不一致");
  assert(abs(G_ideal - 123755.760965) < 0.1,
    "Modelica与Python的质量通量不一致");
  assert(abs(confidence - 0.994618) < 1.0e-5,
    "Modelica与Python的可信度不一致");

  annotation (experiment(StopTime=1, Tolerance=1e-8),
    Documentation(info="<html><p>仿真成功表示Modelica参数和Python v2模型在示例状态点一致。</p></html>"));
end TestPredict;
