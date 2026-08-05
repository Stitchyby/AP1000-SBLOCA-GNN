within TRANSFORM.AP1000_test.HF_RBF.Examples;
model TestSweep "连续扫过压力和比焓范围的DASSL稳定性测试"
  import SI = Modelica.Units.SI;

  SI.Pressure p_up "从15.5 MPa连续降至2 MPa";
  SI.SpecificEnthalpy h_up "在0.4到2.8 MJ/kg之间连续变化";
  SI.Pressure Pc;
  SI.Pressure p_exit;
  Real xc;
  Real G_ideal(unit="kg/(m2.s)");
  Real confidence;
  Real chokedFlag;

equation
  p_up = 15.5e6 - 13.5e6*time/10;
  h_up = 1.6e6 + 1.2e6*sin(2*Modelica.Constants.pi*time/10);
  (Pc, p_exit, xc, G_ideal, confidence, chokedFlag) =
    TRANSFORM.AP1000_test.HF_RBF.predict(p_up, h_up, Data.pDownTraining);

  annotation (experiment(StopTime=10, Interval=0.01, Tolerance=1e-8),
    Documentation(info="<html><p>用于检查动态输入下是否产生NaN、积分失败或大量状态事件。</p></html>"));
end TestSweep;
