within TRANSFORM.AP1000_test.H1970_HYD_MLP.Examples;
model TestBreak "Six-inch fluid-port test of the H1 MLP break component"
  replaceable package Medium = Modelica.Media.Water.StandardWater;
  inner Modelica.Fluid.System system;

  Modelica.Fluid.Sources.Boundary_ph upstream(
    redeclare package Medium=Medium,
    nPorts=1,
    p=15.5e6,
    h=1.20e6);
  TRANSFORM.AP1000_test.H1970_HYD_MLP.AdaptiveH1Break h1Break(
    redeclare package Medium=Medium,
    diameter=0.1524,
    length=0.2,
    K_entry=1.0,
    epsilon=2.5e-5,
    Cd=1.0);
  Modelica.Blocks.Sources.Step opening(
    height=1,
    offset=0,
    startTime=0.1);

equation
  connect(upstream.ports[1], h1Break.port_b);
  connect(opening.y, h1Break.opening);

  when time > 0.5 then
    assert(abs(h1Break.m_break - 1607.5764950733521) < 0.2,
      "The six-inch H1 break mass flow differs from the frozen reference");
    assert(h1Break.inputClamped < 0.5,
      "The nominal six-inch verification point must not be clamped");
  end when;

  annotation (experiment(StopTime=1, Tolerance=1e-8),
    Documentation(info="<html><p>After opening, the reference mass flow is about 1607.58 kg/s for the nominal six-inch geometry.</p></html>"));
end TestBreak;
