within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model MassFlowBoundary_NoState
  "Prescribed mass-flow boundary without an internal medium state"
  extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

  parameter SI.SpecificEnthalpy h_outflow=Medium.h_default
    "Enthalpy used only in the unlikely event of reverse inflow";
  parameter Medium.MassFraction X_outflow[Medium.nX]=Medium.X_default;

  Modelica.Blocks.Interfaces.RealInput m_flow_in
    "Positive injects into the connected system; negative extracts";
  TRANSFORM.Fluid.Interfaces.FluidPort_Flow port(
    redeclare package Medium = Medium);

equation
  port.m_flow = -m_flow_in;
  port.h_outflow = h_outflow;
  port.Xi_outflow = X_outflow[1:Medium.nXi];
  port.C_outflow = zeros(Medium.nC);

  annotation (Documentation(info="<html>
<p>Prescribed one-port mass-flow boundary with the same input sign convention
as <code>MassFlowSource_h</code>. It deliberately has no internal pressure,
temperature or thermodynamic state. This avoids invalid IF97 trial states when
a normally closed relief branch carries zero flow or extracts fluid from the
connected system.</p>
</html>"));
end MassFlowBoundary_NoState;
