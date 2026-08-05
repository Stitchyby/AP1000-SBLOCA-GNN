within TRANSFORM.Fluid.Machines;
model Pump_SimpleMassFlow "规定流经该组件的质量流量（理想流量源）"
  replaceable package Medium =
    Modelica.Media.Interfaces.PartialMedium "介质模型"
    annotation(choicesAllMatching = true);

  parameter Boolean use_input=false "是否使用外部连接器输入来动态控制质量流量" annotation(choices(checkBox=true));
  parameter SI.MassFlowRate m_flow_nominal=0 "额定质量流量（固定值）" annotation(Dialog(enable=not use_input));
  parameter Boolean allowFlowReversal=true
    "= true 允许流体反向流动, false 则强制只能按设计方向单向流动" annotation(Dialog(tab="Advanced"));

  SI.MassFlowRate m_flow "当前的质量流量";

  Modelica.Fluid.Interfaces.FluidPort port_a(redeclare package Medium = Medium, m_flow(
        min=if allowFlowReversal then -Modelica.Constants.inf else 0))
    annotation (Placement(transformation(extent={{-110,-10},{-90,10}})));

  Modelica.Fluid.Interfaces.FluidPort port_b(redeclare package Medium = Medium, m_flow(
        max=if allowFlowReversal then +Modelica.Constants.inf else 0))
    annotation (Placement(transformation(extent={{90,-10},{110,10}})));

  Modelica.Blocks.Interfaces.RealInput in_m_flow = m_flow_internal
                                             if use_input annotation (
      Placement(transformation(
        origin={0,80},
        extent={{-20,-20},{20,20}},
        rotation=270), iconTransformation(
        extent={{-13,-13},{13,13}},
        rotation=270,
        origin={0,73})));

protected
  SI.MassFlowRate m_flow_internal;

equation
  // 判断是使用固定参数还是外部输入信号
  if not use_input then
    m_flow_internal = m_flow_nominal;
  end if;
  m_flow = m_flow_internal;

  // 质量守恒：a口进来的质量必须等于b口出去的质量（无质量损失或累积）
  port_a.m_flow + port_b.m_flow = 0;
  port_a.m_flow = m_flow;

  // 能量与组分守恒方程 (不考虑泵做功导致的热量和焓值变化)
  port_a.h_outflow = inStream(port_b.h_outflow);   // 比焓
  port_b.h_outflow = inStream(port_a.h_outflow);
  port_a.Xi_outflow = inStream(port_b.Xi_outflow); // 独立质量分数
  port_b.Xi_outflow = inStream(port_a.Xi_outflow);
  port_a.C_outflow = inStream(port_b.C_outflow);   // 微量物质/裂变产物浓度
  port_b.C_outflow = inStream(port_a.C_outflow);
  annotation (defaultComponentName="pump",
    Icon(graphics={
        Rectangle(
          extent={{-80,30},{-40,-30}},
          lineColor={0,0,0},
          fillColor={0,127,255},
          fillPattern=FillPattern.HorizontalCylinder),
        Rectangle(
          extent={{-2,60},{80,0}},
          lineColor={0,0,0},
          fillColor={0,127,255},
          fillPattern=FillPattern.HorizontalCylinder),
        Ellipse(
          extent={{60,60},{-60,-60}},
          lineColor={0,0,0},
          fillColor={0,128,255},
          fillPattern=FillPattern.Sphere),
        Polygon(
          points={{-20,20},{-20,-22},{30,0},{-20,20}},
          lineColor={0,0,0},
          pattern=LinePattern.None,
          fillPattern=FillPattern.HorizontalCylinder,
          fillColor={255,255,255}),
                   Text(extent={{-22,18},{28,-14}},
          textString="m_flow",
          lineColor={0,0,0})}),
    Documentation(info="<html>
<p>This component prescribes the flow rate passing through it. The change of specific enthalpy due to the pressure difference between the inlet and the outlet is ignored; use Pump models if this has to be taken into account correctly. </p>
<h4>Modelling options</h4>
<p>If <span style=\"font-family: Courier New;\">w0Fix</span> is set to true, the flowrate is given by the parameter <span style=\"font-family: Courier New;\">w0</span>; otherwise, the <span style=\"font-family: Courier New;\">in_w0</span> connector must be wired, providing the (possibly varying) flowrate value.</p>
<p>第二部分：这个代码到底讲了什么？（核心逻辑解析）</p>
<p>这个组件虽然名字叫&nbsp;Pump_SimpleMassFlow（简单质量流量泵），但在物理本质上，它不是一台真正的&ldquo;泵&rdquo;，而是一个&ldquo;理想质量流量源&rdquo;。</p>
<p>你可以把它理解为电路中的**&ldquo;理想电流源&rdquo;**：无论系统两端的阻力（压降）有多大，它都会强行让指定大小的水流通过去。</p>
<p>它的核心逻辑可以拆解为以下三点：</p>
<p>1. 流量是怎么确定的？（控制逻辑）</p>
<p>代码给了用户两种控制流量的方法，通过布尔开关&nbsp;use_input&nbsp;来切换：</p>
<ul>
<li>方法A（静态）：&nbsp;如果&nbsp;use_input = false，那么这个管道里的流量就是一个死数字，由参数&nbsp;m_flow_nominal&nbsp;决定（比如永远是 10 kg/s）。</li>
<li>方法B（动态）：&nbsp;如果&nbsp;use_input = true，组件上方会暴露出一个蓝色的信号输入引脚（in_m_flow）。你可以把一个控制系统（比如 PID 控制器或随时间变化的曲线）连接到这里，实现流量的实时调节。</li>
</ul>
<p>2. 流体的基本物理法则（流体方程）</p>
<ul>
<li>质量守恒：&nbsp;port_a.m_flow + port_b.m_flow = 0;。在 Modelica 中，流量流入组件记为正，流出记为负。这句话的意思是&ldquo;进去多少水，就出来多少水&rdquo;，组件内部不会发生&ldquo;水胀开管子&rdquo;或&ldquo;漏水&rdquo;的情况。</li>
<li>能量与组分传递：&nbsp;代码中的&nbsp;h_outflow（比焓，代表温度/能量）、Xi_outflow（组分）、C_outflow（微量物质浓度）都使用了&nbsp;inStream()&nbsp;函数</li>
<li><ul>
<li>大白话解释：&nbsp;意思是流体从 A 口进去时温度是 300℃，从 B 口出来时依然是 300℃。</li>
<li>这是一个理想化的处理。真正的水泵在加压时，会有一部分机械能转化为热能，导致出口水温微微升高。但这个组件忽略了泵做功带来的热量变化。</li>
</ul></li>
</ul>
<p><br>inStream() 物理本质：解决信息流向矛盾</p>
<p>当流体在管道中流动时：</p>
<ul>
<li>正向流动（A&rarr;B）：A口的温度/浓度取决于B口的上游状态</li>
<li>反向流动（B&rarr;A）：B口的温度/浓度又取决于A口的上游状态<br>这形成了&quot;先有鸡还是先有蛋&quot;的循环依赖。inStream()&nbsp;通过数学手段打破这种死循环。</li>
</ul>
</html>",
        revisions="<html>
<ul>
<li><i>18 Mar 2005</i>
    by <a href=\"mailto:francesco.casella@polimi.it\">Francesco Casella</a>:<br>
       First release.</li>
</ul>
</html>"));
end Pump_SimpleMassFlow;
