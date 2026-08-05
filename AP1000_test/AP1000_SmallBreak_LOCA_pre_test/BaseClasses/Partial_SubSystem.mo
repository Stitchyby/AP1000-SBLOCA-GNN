within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses;
partial model Partial_SubSystem
  extends TRANSFORM.Examples.BaseClasses.Partial_SubSystem;
  replaceable Partial_ControlSystem CS annotation (choicesAllMatching=true,
      Placement(transformation(extent={{-18,122},{-2,138}})));
  replaceable Partial_EventDriver ED annotation (choicesAllMatching=true,
      Placement(transformation(extent={{4,122},{20,138}})));
  replaceable Record_Data data
    annotation (Placement(transformation(extent={{140,120},{156,136}})));
  SignalSubBus_ActuatorInput actuatorBus
    annotation (Placement(transformation(extent={{10,80},{50,120}}),
        iconTransformation(extent={{10,80},{50,120}})));
  SignalSubBus_SensorOutput sensorBus
    annotation (Placement(transformation(extent={{-50,80},{-10,120}}),
        iconTransformation(extent={{-50,80},{-10,120}})));
equation
  connect(sensorBus, ED.sensorBus) annotation (Line(
      points={{-30,100},{9.6,100},{9.6,122}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus, CS.sensorBus) annotation (Line(
      points={{-30,100},{-12.4,100},{-12.4,122}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus, CS.actuatorBus) annotation (Line(
      points={{30,100},{12,100},{-7.6,100},{-7.6,122}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus, ED.actuatorBus) annotation (Line(
      points={{30,100},{14.4,100},{14.4,122}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  annotation (
    defaultComponentName="PHS",
    Icon(coordinateSystem(preserveAspectRatio=false, extent={{-160,-140},{160,
            140}})),
    Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-160,-140},{
            160,140}})));
end Partial_SubSystem;
