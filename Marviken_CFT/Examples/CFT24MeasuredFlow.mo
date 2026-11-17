within TRANSFORM.Marviken_CFT.Examples;
model CFT24MeasuredFlow
  "CFT-24实测流量驱动的排放管边界转换验证模型"
  extends TRANSFORM.Icons.Example;

  replaceable package Medium = Modelica.Media.Water.StandardWater;
  parameter TRANSFORM.Marviken_CFT.Data.CFT24 data;

  inner TRANSFORM.Fluid.SystemTF systemTF(
    redeclare package Medium=Medium,
    allowFlowReversal=false,
    p_start=data.boundaryTable[1,2],
    use_T_start=false,
    h_start=data.boundaryTable[1,3],
    m_flow_start=data.boundaryTable[1,4],
    energyDynamics=TRANSFORM.Types.Dynamics.SteadyStateInitial,
    massDynamics=TRANSFORM.Types.Dynamics.SteadyStateInitial,
    momentumDynamics=TRANSFORM.Types.Dynamics.SteadyState)
    annotation (Placement(transformation(extent={{-90,70},{-70,90}})));

  Modelica.Blocks.Sources.CombiTimeTable boundaryTable(
    table=data.boundaryTable,
    columns={2,3,4},
    smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
    extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint,
    timeEvents=Modelica.Blocks.Types.TimeEvents.NoTimeEvents)
    "输出y[1]=p_bottom, y[2]=h_bottom, y[3]=实测正向质量流量"
    annotation (Placement(transformation(extent={{-90,30},{-70,50}})));

  TRANSFORM.Marviken_CFT.Components.DischargeLine dischargeLine(
    redeclare package Medium=Medium,
    pipeLength=6.308,
    pipeDiameter=0.752,
    elevationChange=-6.308,
    nV=10,
    roughness=4.5e-5,
    entranceK=1.0,
    localLossK=0.20,
    m_flow_nominal=1.0e4,
    p_start=data.boundaryTable[1,2],
    p_nozzle_start=4.30e6,
    h_start=data.boundaryTable[1,3],
    rho_nominal=800.0)
    annotation (Placement(transformation(extent={{-20,-10},{20,10}})));

  Modelica.Blocks.Math.Gain reverseFlowSign(k=-1)
    "实测流量为向外正值；质量流量源以流入网络为正，因此取负号"
    annotation (Placement(transformation(extent={{-20,-50},{0,-30}})));

  Modelica.Fluid.Sources.MassFlowSource_h measuredFlowSink(
    redeclare package Medium=Medium,
    nPorts=1,
    use_m_flow_in=true,
    h=data.boundaryTable[1,3])
    "只规定排出质量流量，不规定喷嘴入口压力"
    annotation (Placement(transformation(extent={{70,-10},{50,10}})));

  SI.PressureDifference dp "容器底部至喷嘴入口压差";
  Real relativePressureDifference "相对压差";

equation
  connect(boundaryTable.y[1], dischargeLine.p_bottom);
  connect(boundaryTable.y[2], dischargeLine.h_bottom);
  connect(boundaryTable.y[3], reverseFlowSign.u);
  connect(reverseFlowSign.y, measuredFlowSink.m_flow_in);
  connect(dischargeLine.port_b, measuredFlowSink.ports[1]);
  dp = dischargeLine.dp_bottom_to_nozzle;
  relativePressureDifference = dp/max(boundaryTable.y[1], 1.0);

  annotation (
    experiment(StartTime=0, StopTime=54, Interval=0.05, Tolerance=1e-6),
    Documentation(info="<html>
<p>本例用实测质量流量驱动排放管，目的是独立评估容器底部测点与喷嘴入口状态的差异，不用于拟合HF。</p>
<p>建议绘制boundaryTable.y[1]、dischargeLine.p_nozzle、dischargeLine.h_nozzle、dischargeLine.x_equilibrium和relativePressureDifference。</p>
</html>"));
end CFT24MeasuredFlow;
