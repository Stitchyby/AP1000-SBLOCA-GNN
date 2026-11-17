within TRANSFORM.AP1000_test.HF_RBF;
block AdaptiveHFMassFlux "无流体端口的自适应RBF质量通量计算块"
  import      Modelica.Units.SI;

  Modelica.Blocks.Interfaces.RealInput p_up(unit="Pa") "上游绝对压力"
    annotation (Placement(transformation(extent={{-120,40},{-80,80}})));
  Modelica.Blocks.Interfaces.RealInput h_up(unit="J/kg") "上游比焓"
    annotation (Placement(transformation(extent={{-120,-80},{-80,-40}})));

  Modelica.Blocks.Interfaces.RealOutput Pc(unit="Pa") "理论临界压力"
    annotation (Placement(transformation(extent={{100,70},{120,90}})));
  Modelica.Blocks.Interfaces.RealOutput p_exit(unit="Pa") "实际出口压力"
    annotation (Placement(transformation(extent={{100,35},{120,55}})));
  Modelica.Blocks.Interfaces.RealOutput xc "喉部干度"
    annotation (Placement(transformation(extent={{100,0},{120,20}})));
  Modelica.Blocks.Interfaces.RealOutput G_ideal(unit="kg/(m2.s)")
    "不包含Cd的理想质量通量"
    annotation (Placement(transformation(extent={{100,-35},{120,-15}})));
  Modelica.Blocks.Interfaces.RealOutput confidence "数据库覆盖可信度"
    annotation (Placement(transformation(extent={{100,-70},{120,-50}})));
  Modelica.Blocks.Interfaces.RealOutput chokedFlag "阻塞流诊断量，1为阻塞"
    annotation (Placement(transformation(extent={{100,-100},{120,-80}})));

  parameter SI.Pressure p_down=Data.pDownTraining
    "下游压力；当前数据库固定为大气压";

equation
  (Pc, p_exit, xc, G_ideal, confidence, chokedFlag) = predict(p_up, h_up, p_down);

  annotation (
    defaultComponentName="hfRBF",
    Icon(graphics={
      Rectangle(extent={{-100,100},{100,-100}}, lineColor={0,85,170},
        fillColor={235,245,255}, fillPattern=FillPattern.Solid),
      Text(extent={{-90,35},{90,-5}}, textString="HF-RBF", textColor={0,85,170}),
      Text(extent={{-90,-15},{90,-55}}, textString="G=%G_ideal", textColor={0,85,170})}),
    Documentation(info="<html><p>该计算块适合单独核对RBF数值，不包含流体端口和破口面积。</p></html>"));
end AdaptiveHFMassFlux;
