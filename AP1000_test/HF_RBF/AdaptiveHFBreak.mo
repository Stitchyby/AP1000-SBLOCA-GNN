within TRANSFORM.AP1000_test.HF_RBF;
model AdaptiveHFBreak "可连接AP1000流体系统的自适应RBF小破口组件"
  import      Modelica.Units.SI;

  replaceable package Medium = Modelica.Media.Water.StandardWater
    "一回路水/蒸汽介质" annotation (choicesAllMatching=true);

  TRANSFORM.Fluid.Interfaces.FluidPort_State port_b(redeclare package Medium=Medium)
    "连接到冷管段或其他破口上游节点"
    annotation (Placement(transformation(extent={{130,-6},{146,10}}),
        iconTransformation(extent={{130,-6},{146,10}})));

  Modelica.Blocks.Interfaces.RealInput opening "破口开度，0为关闭，1为全开"
    annotation (Placement(transformation(extent={{-154,-12},{-130,12}}),
        iconTransformation(extent={{-154,-12},{-130,12}})));

  parameter SI.Length diameter=0.0508 "破口等效直径，默认2英寸";
  parameter Real Cd(min=0)=1.10 "统一标定后的流量系数";
  parameter SI.Pressure p_down=Data.pDownTraining
    "环境背压；当前RBF只对101325 Pa完成验证";
  parameter SI.Temperature T_sink=298.15 "环境反向流出焓对应温度";
  parameter Boolean limitInputs=true
    "是否把输入限制在数据库全局压力和焓范围内";
  parameter Real openingEps=1.0e-10 "保证关闭状态严格无泄漏的开度阈值";

  final parameter SI.Area area=Modelica.Constants.pi*diameter^2/4
    "几何破口面积";
  final parameter SI.SpecificEnthalpy h_sink=
    Medium.specificEnthalpy_pT(p_down, T_sink)
    "反向流动时端口给出的环境比焓";

  SI.Pressure p_up_raw "端口原始上游压力";
  SI.SpecificEnthalpy h_up_raw "端口原始上游比焓";
  SI.Pressure p_up "送入RBF的压力";
  SI.SpecificEnthalpy h_up "送入RBF的比焓";
  SI.Pressure Pc "理论临界压力";
  SI.Pressure p_exit "实际出口压力";
  Real xc(min=0, max=1) "喉部干度";
  Real G_ideal(unit="kg/(m2.s)") "RBF预测的理想质量通量";
  Real confidence(min=0, max=1) "数据库覆盖可信度";
  Real chokedFlag(min=0, max=1) "阻塞流诊断量，1为阻塞";
  Real openingActual(min=0, max=1) "限幅后的实际开度";
  SI.MassFlowRate m_break "从一回路排向环境的质量流量";
  Real inputClamped(min=0, max=1) "输入限幅诊断量，1表示触及数据库全局边界";

initial equation
  assert(abs(p_down - Data.pDownTraining) <= 1,
    "当前RBF数据库固定采用101325 Pa背压；改变p_down后质量通量未经验证。",
    level=AssertionLevel.warning);

equation
  p_up_raw = port_b.p;
  h_up_raw = inStream(port_b.h_outflow);

  p_up = noEvent(if limitInputs then
    min(Data.pMaxTraining, max(Data.pMinTraining, p_up_raw))
    else max(1, p_up_raw));
  h_up = noEvent(if limitInputs then
    min(Data.hMaxTraining, max(Data.hMinTraining, h_up_raw))
    else h_up_raw);

  inputClamped = noEvent(if limitInputs and
    (p_up_raw < Data.pMinTraining or p_up_raw > Data.pMaxTraining or
     h_up_raw < Data.hMinTraining or h_up_raw > Data.hMaxTraining) then 1 else 0);

  (Pc, p_exit, xc, G_ideal, confidence, chokedFlag) = predict(p_up, h_up, p_down);

  openingActual = noEvent(if opening <= openingEps then 0 else min(1, max(0, opening)));
  m_break = noEvent(if openingActual <= 0 or p_up_raw <= p_down then 0
    else openingActual*Cd*area*G_ideal);

  // Modelica.Fluid约定m_flow流入组件为正，因此破口外流对应正的port_b.m_flow。
  port_b.m_flow = m_break;
  port_b.h_outflow = h_sink;
  port_b.Xi_outflow = zeros(Medium.nXi);
  port_b.C_outflow = zeros(Medium.nC);

  annotation (
    defaultComponentName="hfBreak",
    Icon(coordinateSystem(extent={{-160,-100},{160,100}}), graphics={
      Text(extent={{-60,85},{56,68}},                            textColor={0,85,170},

          textString="临界流破口组件"),
      Rectangle(
        extent={{-130,60},{130,-70}},
        lineColor={95,95,95},
        fillColor={245,245,245},
        fillPattern=FillPattern.Solid,
        borderPattern=BorderPattern.Raised),
      Rectangle(
        extent={{-110,22},{22,-18}},
        lineColor={0,85,170},
        fillColor={0,127,255},
        fillPattern=FillPattern.HorizontalCylinder),
      Rectangle(
        extent={{70,22},{118,-18}},
        lineColor={0,85,170},
        fillColor={0,127,255},
        fillPattern=FillPattern.HorizontalCylinder),
      Ellipse(
        extent={{-118,23},{-102,-19}},
        lineColor={0,85,170},
        fillColor={170,213,255},
        fillPattern=FillPattern.Solid),
      Ellipse(
        extent={{110,23},{126,-19}},
        lineColor={0,85,170},
        fillColor={170,213,255},
        fillPattern=FillPattern.Solid),
      Polygon(
        points={{22,22},{38,48},{48,15},{70,22},{58,0},{70,-18},{42,-8},{22,-18},
              {32,4},{22,22}},
        lineColor={180,0,0},
        fillColor={255,85,85},
        fillPattern=FillPattern.Solid),
      Line(
        points={{46,-8},{32,-46}},
        color={0,127,255},
        thickness=0.5),
      Line(
        points={{50,-4},{60,-48}},
        color={0,127,255},
        thickness=0.5),
      Line(
        points={{54,2},{84,-38}},
        color={0,127,255},
        thickness=0.5),
      Ellipse(
        extent={{26,-54},{36,-44}},
        lineColor={0,127,255},
        fillColor={170,213,255},
        fillPattern=FillPattern.Solid),
      Ellipse(
        extent={{56,-56},{68,-44}},
        lineColor={0,127,255},
        fillColor={170,213,255},
        fillPattern=FillPattern.Solid),
      Ellipse(
        extent={{82,-44},{94,-32}},
        lineColor={0,127,255},
        fillColor={170,213,255},
        fillPattern=FillPattern.Solid),
      Text(
        extent={{122,-10},{175,-26}},
        textColor={0,85,170},
        textString="RCS")}),
    Documentation(info="<html>
<p>该组件直接连接一回路节点，读取端口压力和inStream比焓，由双层RBF预测质量通量。</p>
<p>质量流量为m_flow=opening*Cd*pi*diameter^2/4*G_ideal。</p>
<p>模型不含流道长度；它对应已经通过Henry-Fauske数据库校准的零维破口边界。</p>
</html>"),
    Diagram(coordinateSystem(extent={{-160,-100},{160,100}})));
end AdaptiveHFBreak;
