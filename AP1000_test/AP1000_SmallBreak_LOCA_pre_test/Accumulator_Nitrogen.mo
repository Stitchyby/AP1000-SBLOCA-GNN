within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model Accumulator_Nitrogen
  "Finite water inventory pressurized by a nitrogen gas cushion"
  extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

  parameter Integer nTanks(min=1)=2
    "Number of identical accumulators represented";
  parameter SI.Volume V_total_single=56.6
    "Total internal volume of one accumulator";
  parameter SI.Volume V_water_start_single=48.1
    "Initial water volume of one accumulator";
  parameter SI.Pressure p_gas_start=4.93e6
    "Initial absolute nitrogen pressure";
  parameter SI.Temperature T_water_start=322.15
    "Initial accumulator water temperature";
  parameter Real n_polytropic(min=1, max=1.67)=1.4
    "Nitrogen polytropic exponent";
  parameter SI.Length dheight=0
    "Equivalent elevation head between water surface and outlet";
  parameter Medium.MassFraction X_start[Medium.nX]=Medium.X_default
    "Initial water composition";

  final parameter Medium.ThermodynamicState state_start=
      Medium.setState_pTX(p_gas_start, T_water_start, X_start);
  final parameter SI.Density rho_start=Medium.density(state_start)
    "Constant liquid density used by the inventory model";
  final parameter SI.SpecificEnthalpy h_start=
      Medium.specificEnthalpy(state_start);
  final parameter SI.Volume V_total=nTanks*V_total_single;
  final parameter SI.Volume V_water_start=nTanks*V_water_start_single;
  final parameter SI.Volume V_gas_start=V_total - V_water_start;
  final parameter SI.Volume V_gas_min=max(1e-4, 1e-4*V_total);
  final parameter SI.Mass m_start=rho_start*V_water_start;

  TRANSFORM.Fluid.Interfaces.FluidPort_State port(
    redeclare package Medium = Medium,
    h_outflow(start=h_start),
    p(start=p_gas_start))
    "Accumulator outlet; discharge corresponds to port.m_flow < 0"
    annotation (Placement(transformation(extent={{-10,-110},{10,-90}}),
      iconTransformation(extent={{-10,-110},{10,-90}})));

  SI.Mass m(start=m_start, fixed=true)
    "Remaining accumulator water mass";
  SI.Volume V_water "Remaining water volume";
  SI.Volume V_gas "Nitrogen gas volume";
  SI.Pressure p_gas "Nitrogen pressure";
  SI.Pressure p_outlet "Hydrostatic outlet pressure";
  Real massFraction(min=0, max=1)
    "Remaining water mass divided by initial mass";

equation
  der(m) = port.m_flow;

  // A fixed liquid density avoids adding a stiff water energy state. The gas
  // cushion supplies the physically important pressure-inventory coupling.
  V_water = noEvent(max(0, m/rho_start));
  V_gas = noEvent(max(V_gas_min, V_total - V_water));
  p_gas = p_gas_start*(V_gas_start/V_gas)^n_polytropic;
  p_outlet = p_gas + rho_start*Modelica.Constants.g_n*dheight;
  massFraction = noEvent(max(0, min(1, m/m_start)));

  port.p = p_outlet;
  port.h_outflow = h_start;
  port.Xi_outflow = X_start[1:Medium.nXi];
  port.C_outflow = zeros(Medium.nC);

  assert(m > -0.001*m_start,
    "Accumulator water inventory is exhausted.",
    level=AssertionLevel.warning);

  annotation (
    defaultComponentName="ACC",
    Icon(coordinateSystem(preserveAspectRatio=false), graphics={
      Rectangle(
        extent={{-70,100},{70,-100}},
        lineColor={0,0,0},
        fillColor={255,255,255},
        fillPattern=FillPattern.Solid,
        radius=30),
      Rectangle(
        extent={{-66,30},{66,-96}},
        lineColor={0,127,255},
        fillColor={0,127,255},
        fillPattern=FillPattern.Solid),
      Ellipse(
        extent={{-42,82},{42,38}},
        lineColor={255,170,0},
        fillColor={255,213,79},
        fillPattern=FillPattern.Solid),
      Text(extent={{-90,24},{90,-18}}, textColor={255,255,255},
        textString="ACC"),
      Text(extent={{-58,84},{58,50}}, textColor={0,0,0},
        textString="N2")}),
    Diagram(coordinateSystem(preserveAspectRatio=false)),
    Documentation(info="<html>
<p>Reduced-order AP1000 accumulator model for SBLOCA studies. The represented
accumulators contain a finite water inventory and a nitrogen gas cushion. Gas
pressure follows <code>p*V^n = constant</code>, so pressure decreases as water
is discharged.</p>
<p>The water temperature and density are held at their initial values. This is
intentional for the first validation stage: it captures inventory depletion
without introducing an additional stiff energy balance near the water critical
region.</p>
</html>"));
end Accumulator_Nitrogen;
