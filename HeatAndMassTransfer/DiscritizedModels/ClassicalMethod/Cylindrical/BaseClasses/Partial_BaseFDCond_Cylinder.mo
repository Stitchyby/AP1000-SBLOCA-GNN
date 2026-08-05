within TRANSFORM.HeatAndMassTransfer.DiscritizedModels.ClassicalMethod.Cylindrical.BaseClasses;
partial model Partial_BaseFDCond_Cylinder
  import Modelica.Units.SI;

  /* 通用参数 */
  replaceable package Material =
      TRANSFORM.Media.Solids.SS316 constrainedby TRANSFORM.Media.Interfaces.Solids.PartialAlloy
    "指定材料类型"
    annotation(choicesAllMatching=true);

  parameter Boolean use_q_ppp = false
    "切换体热源生成接口"
    annotation(Evaluate=true, choices(checkBox=true));

  parameter Integer nR(min=2) = 2 "径向节点数";
  parameter Integer nZ(min=2) = 2 "轴向节点数";

  input SI.Length r_inner(min=0) = 0 "圆柱中心线/内半径，或通过 rs 指定"
    annotation(Dialog(group="输入参数"));

  input SI.Length r_outer "圆柱外半径，或通过 rs 指定"
    annotation(Dialog(group="输入参数"));

  input SI.Length length "圆柱长度，或通过 zs 指定"
    annotation(Dialog(group="输入参数"));

  input SI.Length rs[nR] = if nR == 1 then {0.5*(r_inner + r_outer)} else
      linspace(r_inner, r_outer, nR) "定义径向节点位置"
    annotation(Dialog(group="输入参数"));

  input SI.Length zs[nZ] = if nZ == 1 then {0.5*length} else
      linspace(0, length, nZ) "定义轴向节点位置"
    annotation(Dialog(group="输入参数"));

  /* 假设条件 */
  parameter Modelica.Fluid.Types.Dynamics energyDynamics =
      Modelica.Fluid.Types.Dynamics.DynamicFreeInitial
    "能量平衡方程的动力学形式"
    annotation(Dialog(tab="高级设置", group="动力学"));

  /* 初始化 */
  parameter SI.Temperature Tref = 273.15 "中心节点初始温度"
    annotation(Dialog(tab="初始化"));

  parameter SI.Temperature Ts_start[nR, nZ] = fill(Tref, nR, nZ)
    "温度初始值"
    annotation(Dialog(tab="初始化"));

  /* 接口定义 */
  Modelica.Blocks.Interfaces.RealInput[nR, nZ] q_ppp_input(unit="W/m3")
    if use_q_ppp "体积热源生成"
    annotation(Placement(transformation(
        extent={{-130,45},{-100,75}}),
        iconTransformation(
          extent={{-6,-6},{6,6}},
          rotation=-45,
          origin={-40,40})));

  Modelica.Fluid.Interfaces.HeatPorts_a[nZ] heatPorts_inner(T(start=Ts_start[1, :]))
    "内侧边界热接口"
    annotation(Placement(transformation(
        extent={{-10,-10},{10,10}},
        rotation=90,
        origin={-100,0}),
      iconTransformation(
        extent={{-20,-5},{20,5}},
        rotation=-90,
        origin={-59,0})));

  Modelica.Fluid.Interfaces.HeatPorts_a[nZ] heatPorts_outer(T(start=Ts_start[end, :]))
    "外侧边界热接口"
    annotation(Placement(transformation(
        extent={{-10,-10},{10,10}},
        rotation=90,
        origin={100,0}),
      iconTransformation(
        extent={{-20,-5},{20,5}},
        rotation=-90,
        origin={59,0})));

  Modelica.Fluid.Interfaces.HeatPorts_a[nR] heatPorts_bottom(T(start=Ts_start[:, 1]))
    "底部边界热接口"
    annotation(Placement(transformation(
        extent={{-10,-110},{10,-90}}),
      iconTransformation(
        extent={{-20,-64},{20,-54}})));

  Modelica.Fluid.Interfaces.HeatPorts_a[nR] heatPorts_top(T(start=Ts_start[:, end]))
    "顶部边界热接口"
    annotation(Placement(transformation(
        extent={{-10,90},{10,110}}),
      iconTransformation(
        extent={{-20,56},{20,66}})));

equation
  /* 参数验证 */
  assert(r_outer > r_inner, "r_outer 必须大于 r_inner");
  assert(abs(rs[1] - r_inner) < Modelica.Constants.eps,
    "r_inner 和 rs[1] 必须相等");
  assert(abs(rs[end] - r_outer) < Modelica.Constants.eps,
    "r_outer 和 rs[end] 必须相等");
  assert(size(rs, 1) == nR, "rs 数组大小必须等于 nR");
  assert(size(zs, 1) == nZ, "zs 数组大小必须等于 nZ");
  assert(length > 0, "圆柱长度必须大于零");
  assert(zs[1] >= 0, "圆柱轴向起始位置 zs[1] 必须 ≥ 0");
  assert(zs[end] <= length, "圆柱轴向结束位置 zs[end] 必须 ≤ length");

  // 注意：原代码中有一条注释掉的断言，保留原样
  // assert((length-abs(z[end]-z[1]))/length < 1e-3, "length of cylinder must be equal to length of z");

end Partial_BaseFDCond_Cylinder;
