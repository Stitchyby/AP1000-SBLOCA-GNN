within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model CS_Manual "Manual control system for steady-state debugging"
  extends BaseClasses.Partial_ControlSystem;

  Data.Data_CMT data
    annotation (Placement(transformation(extent={{-10,-90},{10,-70}})));

Modelica.Blocks.Sources.Constant zeroReactivity(k=2.05e-3)
    "No control rod reactivity insertion";

  Modelica.Blocks.Sources.Constant SGpumpFlow(k=2.5*data.m_flow_shellSide_total)
    "Fixed SG recirculation pump flow";

  Modelica.Blocks.Sources.Constant FWpumpFlow(k=data.m_flow_shellSide_total)
    "Fixed feedwater pump flow";

  Modelica.Blocks.Sources.Constant PZRheaterPower(k=0)
    "Fixed pressurizer heater power";

equation
  connect(zeroReactivity.y, actuatorBus.reactivity_ControlRod);
  connect(SGpumpFlow.y, actuatorBus.SGpump_m_flow);
  connect(FWpumpFlow.y, actuatorBus.FWpump_m_flow);
  connect(PZRheaterPower.y, actuatorBus.Q_flow_liquidHeater);

annotation (
  defaultComponentName="PHS_CS",
  Icon(coordinateSystem(extent={{-100,-100},{100,100}}),
    graphics={
      Text(
        extent={{-90,20},{90,-20}},
        textString="CS Manual")}));
end CS_Manual;
