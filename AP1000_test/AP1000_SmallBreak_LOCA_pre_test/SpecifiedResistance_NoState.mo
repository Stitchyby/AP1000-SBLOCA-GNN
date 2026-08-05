within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model SpecifiedResistance_NoState
  "Linear hydraulic resistance without unnecessary medium-state evaluation"
  extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

  parameter Units.HydraulicResistance R
    "Pressure drop divided by mass flow rate";

  TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
    redeclare package Medium = Medium);
  TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
    redeclare package Medium = Medium);

  SI.PressureDifference dp;
  SI.MassFlowRate m_flow;

equation
  port_a.m_flow + port_b.m_flow = 0;
  m_flow = port_a.m_flow;
  dp = port_a.p - port_b.p;
  m_flow*R = dp;

  port_a.h_outflow = inStream(port_b.h_outflow);
  port_b.h_outflow = inStream(port_a.h_outflow);
  port_a.Xi_outflow = inStream(port_b.Xi_outflow);
  port_b.Xi_outflow = inStream(port_a.Xi_outflow);
  port_a.C_outflow = inStream(port_b.C_outflow);
  port_b.C_outflow = inStream(port_a.C_outflow);

  annotation (Documentation(info="<html>
<p>This component has the same linear momentum relation as
<code>SpecifiedResistance</code>, but does not construct an unused
thermodynamic state from a stream variable. It is intended for flow-reversing
connections such as the pressurizer surge line, where evaluating an arbitrary
upstream state exactly at zero flow can drive IF97 outside its valid domain
during nonlinear iterations.</p>
</html>"));
end SpecifiedResistance_NoState;
