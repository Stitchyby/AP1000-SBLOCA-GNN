within TRANSFORM.AP1000_test.HF_RBF.Examples;
model TestBreak "2英寸流体端口破口组件测试"
  replaceable package Medium = Modelica.Media.Water.StandardWater;
  inner Modelica.Fluid.System system;

  Modelica.Fluid.Sources.Boundary_ph upstream(
    redeclare package Medium=Medium,
    nPorts=1,
    p=15.5e6,
    h=1.20e6) "固定上游状态";
  TRANSFORM.AP1000_test.HF_RBF.AdaptiveHFBreak hfBreak(
    redeclare package Medium=Medium,
    diameter=0.0508,
    Cd=1.10) "2英寸RBF破口";
  Modelica.Blocks.Sources.Step opening(
    height=1,
    offset=0,
    startTime=0.1) "0.1秒时打开破口";

equation
  connect(upstream.ports[1], hfBreak.port_b);
  connect(opening.y, hfBreak.opening);

  annotation (experiment(StopTime=1, Tolerance=1e-8),
    Documentation(info="<html><p>破口打开后质量流量应约为275.915 kg/s。</p></html>"));
end TestBreak;
