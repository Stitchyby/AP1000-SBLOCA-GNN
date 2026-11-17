within TRANSFORM.Marviken_CFT.Components;
model DischargeLine
  "容器底部时变边界到喷嘴连接前局部状态的动态转换组件"

  replaceable package Medium = Modelica.Media.Water.StandardWater
    constrainedby Modelica.Media.Interfaces.PartialTwoPhaseMedium
    "两相水/蒸汽介质" annotation (choicesAllMatching=true);

  parameter SI.Length pipeLength=6.308 "排放管总长（含容器内集流段）";
  parameter SI.Diameter pipeDiameter=0.752 "排放管内径";
  parameter SI.Length elevationChange=-6.308
    "从容器底部边界到喷嘴入口的标高变化；向下为负";
  parameter Integer nV(min=2)=10 "排放管轴向控制体数量";
  parameter SI.Length roughness=4.5e-5 "不锈钢管绝对粗糙度";
  parameter Real entranceK(min=0)=1.0
    "容器低速测点到排放管速度的静压换算系数；大容器到等直径管默认取1";
  parameter Real localLossK(min=0)=0.20
    "仪表环、全开球阀和连接件的总局部阻力系数";
  parameter SI.MassFlowRate m_flow_nominal=1.0e4
    "局部阻力关联式的名义质量流量";
  parameter SI.AbsolutePressure p_start=4.758258e6 "入口初始压力";
  parameter SI.AbsolutePressure p_nozzle_start=4.30e6
    "喷嘴入口初始压力猜测，仅用于初始化";
  parameter SI.SpecificEnthalpy h_start=9.860853e5 "初始比焓";
  parameter SI.Density rho_nominal=800.0
    "局部阻力名义密度；只用于把K换算为名义压降";
  final parameter SI.Area pipeArea=Modelica.Constants.pi*pipeDiameter^2/4
    "排放管流通面积";
  final parameter SI.PressureDifference dp_local_nominal=
      localLossK*m_flow_nominal^2/(2*rho_nominal*pipeArea^2)
    "由局部阻力系数换算的名义压降";
  final parameter SI.PressureDifference dp_entrance_nominal=
      entranceK*m_flow_nominal^2/(2*rho_nominal*pipeArea^2)
    "容器低速测点到管内速度的名义静压换算量";

  Modelica.Blocks.Interfaces.RealInput p_bottom(
    final quantity="Pressure", final unit="Pa")
    "压力容器底部测量压力"
    annotation (Placement(transformation(extent={{-140,50},{-100,90}})));
  Modelica.Blocks.Interfaces.RealInput h_bottom(
    final quantity="SpecificEnergy", final unit="J/kg")
    "压力容器底部重构比焓"
    annotation (Placement(transformation(extent={{-140,10},{-100,50}})));
  Modelica.Fluid.Interfaces.FluidPort_b port_b(redeclare package Medium=Medium)
    "喷嘴连接前的流体端口；可连接实测流量边界或HF破口组件"
    annotation (Placement(transformation(extent={{90,-10},{110,10}})));

  Modelica.Blocks.Interfaces.RealOutput p_nozzle(
    final quantity="Pressure", final unit="Pa") "喷嘴连接前局部压力"
    annotation (Placement(transformation(extent={{100,70},{120,90}})));
  Modelica.Blocks.Interfaces.RealOutput h_nozzle(
    final quantity="SpecificEnergy", final unit="J/kg") "喷嘴连接前流体比焓"
    annotation (Placement(transformation(extent={{100,45},{120,65}})));
  Modelica.Blocks.Interfaces.RealOutput T_nozzle(
    final quantity="ThermodynamicTemperature", final unit="K")
    "喷嘴连接前流体温度"
    annotation (Placement(transformation(extent={{100,20},{120,40}})));
  Modelica.Blocks.Interfaces.RealOutput x_equilibrium
    "喷嘴入口有符号平衡干度：(h-hf)/(hg-hf)，过冷时为负"
    annotation (Placement(transformation(extent={{100,-40},{120,-20}})));
  Modelica.Blocks.Interfaces.RealOutput dp_bottom_to_nozzle(
    final quantity="Pressure", final unit="Pa")
    "容器底部压力减喷嘴入口压力"
    annotation (Placement(transformation(extent={{100,-70},{120,-50}})));

  Modelica.Fluid.Sources.Boundary_ph vesselBottom(
    redeclare package Medium=Medium,
    nPorts=1,
    use_p_in=true,
    use_h_in=true) "容器底部时变p-h边界"
    annotation (Placement(transformation(extent={{-96,-10},{-76,10}})));

  TRANSFORM.Fluid.FittingsAndResistances.NominalLoss entrancePressureConversion(
    redeclare package Medium=Medium,
    from_dp=false,
    m_flow_nominal=m_flow_nominal,
    dp_nominal=dp_entrance_nominal,
    d_nominal=rho_nominal,
    p_nominal=p_start,
    T_nominal=500.0)
    "补偿零维容器边界未显式包含的入口动压转换；不是额外拟合阻力"
    annotation (Placement(transformation(extent={{-72,-10},{-52,10}})));

  TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface dischargePipe(
    redeclare package Medium=Medium,
    allowFlowReversal=false,
    m_flow_a_start=m_flow_nominal,
    p_a_start=p_start - dp_entrance_nominal,
    p_b_start=p_nozzle_start + dp_local_nominal,
    use_Ts_start=false,
    h_a_start=h_start,
    h_b_start=h_start,
    energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
    massDynamics=Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
    momentumDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,
    redeclare model Geometry =
      TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
        (
        length=pipeLength,
        dimension=pipeDiameter,
        roughness=roughness,
        angle=asin(elevationChange/pipeLength),
        nV=nV),
    redeclare model FlowModel =
      TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable
        (
        m_flow_nominal=m_flow_nominal))
    "带储存、传播和均相两相摩阻的分布参数排放管"
    annotation (Placement(transformation(extent={{-44,-10},{-24,10}})));

  TRANSFORM.Fluid.FittingsAndResistances.NominalLoss localLoss(
    redeclare package Medium=Medium,
    from_dp=false,
    m_flow_nominal=m_flow_nominal,
    dp_nominal=dp_local_nominal,
    d_nominal=rho_nominal,
    p_nominal=p_start,
    T_nominal=500.0)
    "仪表环、球阀和连接件的集总局部阻力"
    annotation (Placement(transformation(extent={{-16,-10},{4,10}})));

  TRANSFORM.Fluid.Sensors.PressureTemperatureTwoPort sensor_pT(
    redeclare package Medium=Medium,
    allowFlowReversal=false)
    "喷嘴连接前压力和温度传感器"
    annotation (Placement(transformation(extent={{14,-10},{34,10}})));
  TRANSFORM.Fluid.Sensors.SpecificEnthalpyTwoPort sensor_h(
    redeclare package Medium=Medium,
    allowFlowReversal=false)
    "喷嘴连接前比焓传感器"
    annotation (Placement(transformation(extent={{44,-10},{64,10}})));

  Medium.SaturationProperties sat_nozzle "喷嘴入口压力对应的饱和状态";
  SI.SpecificEnthalpy h_f "喷嘴入口压力下饱和液比焓";
  SI.SpecificEnthalpy h_g "喷嘴入口压力下饱和汽比焓";

equation
  connect(p_bottom, vesselBottom.p_in);
  connect(h_bottom, vesselBottom.h_in);
  connect(vesselBottom.ports[1], entrancePressureConversion.port_a);
  connect(entrancePressureConversion.port_b, dischargePipe.port_a);
  connect(dischargePipe.port_b, localLoss.port_a);
  connect(localLoss.port_b, sensor_pT.port_a);
  connect(sensor_pT.port_b, sensor_h.port_a);
  connect(sensor_h.port_b, port_b);

  p_nozzle = sensor_pT.p;
  T_nozzle = sensor_pT.T;
  h_nozzle = sensor_h.h_out;
  sat_nozzle = Medium.setSat_p(p_nozzle);
  h_f = Medium.bubbleEnthalpy(sat_nozzle);
  h_g = Medium.dewEnthalpy(sat_nozzle);
  x_equilibrium = (h_nozzle - h_f)/max(h_g - h_f, 1.0);
  dp_bottom_to_nozzle = p_bottom - p_nozzle;

  annotation (
    defaultComponentName="dischargeLine",
    Icon(coordinateSystem(preserveAspectRatio=false), graphics={
      Rectangle(extent={{-100,60},{100,-60}}, lineColor={0,0,127},
        fillColor={230,240,255}, fillPattern=FillPattern.Solid),
      Line(points={{-90,0},{90,0}}, color={0,128,255}, thickness=2),
      Polygon(points={{80,10},{100,0},{80,-10},{80,10}},
        lineColor={0,128,255}, fillColor={0,128,255}, fillPattern=FillPattern.Solid),
      Text(extent={{-88,52},{88,18}}, textString="CFT discharge line"),
      Text(extent={{-88,-18},{88,-50}}, textString="D=%pipeDiameter m, L=%pipeLength m")}),
    Documentation(info="<html>
<p>该组件只负责容器底部测点到喷嘴连接前控制容积的动态状态转换。</p>
<p>port_b后可在验证模式连接负质量流量源，也可在预测模式连接HF/RBF破口组件。</p>
<p>主组件不包含0.500 m喷嘴孔道，以避免把HF内部的喷嘴膨胀重复计算。</p>
</html>"));
end DischargeLine;
