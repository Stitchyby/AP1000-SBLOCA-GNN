within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses;
block RealExpression_NoName
  "RealExpression without displaying instance name"

  Modelica.Blocks.Interfaces.RealOutput y = 0.0 "Value of Real output"
    annotation (
      Dialog(group="Time varying output signal"),
      Placement(transformation(extent={{100,-10},{120,10}})));

  annotation (
    Icon(coordinateSystem(
        preserveAspectRatio=false,
        extent={{-100,-100},{100,100}}),
      graphics={
        Rectangle(
          extent={{-100,40},{100,-40}},
          fillColor={235,235,235},
          fillPattern=FillPattern.Solid,
          borderPattern=BorderPattern.Raised),
        Text(
          extent={{-96,15},{96,-15}},
          textString="%name")}));
end RealExpression_NoName;
