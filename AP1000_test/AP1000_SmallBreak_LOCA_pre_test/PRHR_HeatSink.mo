within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model PRHR_HeatSink
  "Equivalent PRHR heat removal to the initially cold IRWST"
  parameter Integer nV(min=1)=1 "Number of connected hot-leg heat ports";
  parameter SI.ThermalConductance UA=2e5
    "Effective overall PRHR conductance";
  parameter SI.Temperature T_sink=322.04
    "Initial IRWST temperature";
  Modelica.Blocks.Interfaces.RealInput opening(min=0, max=1)
    "Equivalent PRHR isolation-valve opening"
    annotation (Placement(transformation(extent={{-20,-20},{20,20}},
      rotation=180,
      origin={120,0}), iconTransformation(extent={{-20,-20},{20,20}},
      rotation=180,
      origin={120,0})));

  TRANSFORM.HeatAndMassTransfer.Interfaces.HeatPort_State ports[nV]
    annotation (Placement(transformation(extent={{-110,-10},{-90,10}}),
      iconTransformation(extent={{-110,-10},{-90,10}})));
  SI.HeatFlowRate Q_removed
    "Positive heat removal from the primary coolant";

equation
  for i in 1:nV loop
    ports[i].Q_flow =
      opening*UA/nV*noEvent(max(0, ports[i].T - T_sink));
  end for;
  Q_removed = sum(ports.Q_flow);

  annotation (
    defaultComponentName="PRHR",
    Icon(coordinateSystem(preserveAspectRatio=false), graphics={
      Rectangle(
        extent={{-100,100},{100,-100}},
        lineColor={0,127,255},
        fillColor={235,245,255},
        fillPattern=FillPattern.Solid,
        radius=12),
      Line(points={{-76,52},{-52,-52},{-26,52},{0,-52},{26,52},{52,-52},{76,52}},
        color={238,46,47},
        thickness=2),
      Line(points={{-86,-68},{86,-68}}, color={0,127,255}, thickness=3),
      Text(extent={{-90,94},{90,62}}, textColor={0,0,0}, textString="PRHR")}),
    Diagram(coordinateSystem(preserveAspectRatio=false)),
    Documentation(info="<html>
<p>First-stage AP1000 PRHR representation. The component removes heat from
the hot-leg control volumes through an effective conductance to the initial
IRWST temperature. It preserves the primary-system mass inventory and provides
a directly calibratable <code>Q_removed</code>.</p>
<p>This is an energy-path model, not yet a resolved natural-circulation loop.
The later model should add the PRHR inlet/outlet piping, buoyancy head, pressure
loss and distributed condensation/boiling heat transfer.</p>
</html>"));
end PRHR_HeatSink;
