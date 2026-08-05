within TRANSFORM.AP1000_test;
package AP1000_SmallBreak_LOCA_pre_correct
  "基于 Westinghouse 四环路压水堆的一回路/事故调试模型"
  extends TRANSFORM.Icons.ExamplesPackage;
  package Examples
    extends TRANSFORM.Icons.ExamplesPackage;
    model AP1000_SBLOCA_Top
      import TRANSFORM;
      extends TRANSFORM.Icons.Example;
      SI.SpecificEnthalpy Ts_tube[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.tube.mediums.T;
      SI.SpecificEnthalpy hs_tube[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.tube.mediums.h;
      SI.SpecificEnthalpy hs_shell[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.shell.mediums.h;

      AP1000_SBLOCA PHS(redeclare
          CS_SBLOCA_Stage2 CS(
          use_CR_control=true,
          use_SGpump_control=true,
          use_PZRheater_control=false,
          RCP_flow_frac_min=0.15,
          t_break=400))
        annotation (Placement(transformation(extent={{-40,-48},{40,32}})));

      TRANSFORM.Utilities.ErrorAnalysis.UnitTests unitTests(n=2, x={PHS.pressurizer.drum2Phase.p,
            PHS.coreSubchannel.kinetics.Q_total})
        annotation (Placement(transformation(extent={{80,80},{100,100}})));
      Modelica.Fluid.Sources.Boundary_ph steam(
        redeclare package Medium = Modelica.Media.Water.StandardWater,
        use_p_in=false,
        p=PHS.data.p_shellSide,
        h=PHS.data.h_vsat,
        nPorts=1) annotation (Placement(transformation(extent={{69,9},{59,19}})));
      Modelica.Fluid.Sources.Boundary_pT feedwater(
        redeclare package Medium = Modelica.Media.Water.StandardWater,
        use_p_in=false,
        use_T_in=false,
        p=PHS.data.p_shellSide - 1e5,
        T=PHS.data.T_inlet_shell,
        nPorts=1) annotation (Placement(transformation(extent={{69,-23},{59,-13}})));
      //==============================曲线对比==================================
    Modelica.Blocks.Sources.CombiTimeTable refPressure2inch(
      tableOnFile=true,
      tableName="pressure2inch",
      fileName="D:/TRANSFORM_Codex/AP1000_pressure_ref_shift400_2inch.txt",
      columns={2},
      smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
      extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint)
      "论文 2 inch 破口参考压力，时间平移 +400 s，单位 MPa";
    Modelica.Blocks.Sources.CombiTimeTable refPressure4inch(
      tableOnFile=true,
      tableName="pressure4inch",
      fileName="D:/TRANSFORM_Codex/AP1000_pressure_ref_shift400_4inch.txt",
      columns={2},
      smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
      extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint)
      "论文 4 inch 破口参考压力，时间平移 +400 s，单位 MPa";
      Modelica.Blocks.Sources.CombiTimeTable refPressure6inch(
      tableOnFile=true,
      tableName="pressure6inch",
      fileName="D:/TRANSFORM_Codex/AP1000_pressure_ref_shift400_6inch.txt",
      columns={2},
      smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
      extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint)
      "论文 6 inch 破口参考压力，时间平移 +400 s，单位 MPa";

    Modelica.Blocks.Sources.RealExpression p_pzr_MPa(
      y=PHS.coldleg.port_a.p/1e6)
      "一回路压力，单位 MPa";

    Modelica.Blocks.Sources.RealExpression p_ref_2inch(
      y=refPressure2inch.y[1])
      "论文 2 inch 破口参考压力，时间平移 +400 s，单位 MPa";

    Modelica.Blocks.Sources.RealExpression p_ref_4inch(
      y=refPressure4inch.y[1])
      "论文 4 inch 破口参考压力，时间平移 +400 s，单位 MPa";
    Modelica.Blocks.Sources.RealExpression p_ref_6inch(
      y=refPressure6inch.y[1])
      "论文 6 inch 破口参考压力，时间平移 +400 s，单位 MPa";
    Modelica.Blocks.Sources.RealExpression err_2inch(
      y=p_pzr_MPa.y - p_ref_2inch.y)
      "Dymola 结果减论文参考值，单位 MPa";

    equation
      connect(PHS.port_b, steam.ports[1])
        annotation (Line(points={{32.4,5.33333},{46,5.33333},{46,14},{59,14}},
                                                   color={0,127,255}));
      connect(feedwater.ports[1], PHS.port_a)
        annotation (Line(points={{59,-18},{46,-18},{46,-16},{32,-16}},
                                                     color={0,127,255}));
      annotation (
        Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{
                100,100}})),
        experiment(
          StopTime=720,
          __Dymola_NumberOfIntervals=1000,
          __Dymola_Algorithm="Esdirk45a"),
        __Dymola_experimentSetupOutput);
    end AP1000_SBLOCA_Top;
  end Examples;

  model CS_Default
    extends BaseClasses.Partial_ControlSystem;
    Modelica.Blocks.Sources.Constant ControlRod_Reactivity(k=0)
      annotation (Placement(transformation(extent={{-10,40},{10,60}})));
    Modelica.Blocks.Sources.Constant Q_flow_liquidHeater(k=0)
      annotation (Placement(transformation(extent={{-10,-80},{10,-60}})));
  equation
    connect(actuatorBus.reactivity_ControlRod, ControlRod_Reactivity.y)
      annotation (Line(
        points={{30.1,-99.9},{30.1,-99.9},{30.1,50},{11,50}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.Q_flow_liquidHeater, Q_flow_liquidHeater.y)
      annotation (Line(
        points={{30.1,-99.9},{30.1,-70},{11,-70}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
  annotation(defaultComponentName="PHS_CS", Icon(graphics={
          Text(
            extent={{-94,82},{94,74}},
            lineColor={0,0,0},
            lineThickness=1,
            fillColor={255,255,237},
            fillPattern=FillPattern.Solid,
            textString="控制系统：基础默认")}));
  end CS_Default;

  model CS_v2 "堆芯按平均温度控制，蒸汽发生器按平均温差控制"
    extends BaseClasses.Partial_ControlSystem;
    parameter SI.Time delayStart_SGpump=0 "SG 再循环泵控制延迟时间";
    parameter SI.Time delayStart_CR=0 "控制棒反应性控制延迟时间";
    parameter SI.Time delayStart_PZRheater=0 "稳压器加热器控制延迟时间";

    Modelica.Blocks.Sources.ContinuousClock clock(offset=0, startTime=0)
      annotation (Placement(transformation(extent={{-170,60},{-150,80}})));
    Modelica.Blocks.Logical.Greater greater5
      annotation (Placement(transformation(extent={{-130,100},{-110,80}})));
    Modelica.Blocks.Sources.Constant delay_CR(k=delayStart_CR)
      annotation (Placement(transformation(extent={{-170,100},{-150,120}})));
    Modelica.Blocks.Logical.Greater greater
      annotation (Placement(transformation(extent={{-130,40},{-110,60}})));
    Modelica.Blocks.Sources.Constant delay_SGpump(k=delayStart_SGpump)
      annotation (Placement(transformation(extent={{-170,20},{-150,40}})));
    Modelica.Blocks.Math.Add add
      annotation (Placement(transformation(extent={{-90,170},{-70,190}})));
    Modelica.Blocks.Math.Division T_avg_meas
      annotation (Placement(transformation(extent={{-50,150},{-30,170}})));
    Modelica.Blocks.Sources.Constant Divisor(k=2)
      annotation (Placement(transformation(extent={{-90,130},{-70,150}})));
    Modelica.Blocks.Sources.Constant T_avg_nominal(k=data.T_core_avg)
      annotation (Placement(transformation(extent={{-50,110},{-30,130}})));
    Controls.LimPID PID_CR(
      controllerType=Modelica.Blocks.Types.SimpleController.PI,
      initType=Modelica.Blocks.Types.Init.SteadyState,
      k_s=1/data.T_core_avg,
      k_m=1/data.T_core_avg)
      annotation (Placement(transformation(extent={{30,130},{50,110}})));
    Modelica.Blocks.Logical.Switch switch_CR
      annotation (Placement(transformation(extent={{-10,130},{10,150}})));
    Modelica.Blocks.Logical.Hysteresis hysteresis(uLow=15.2e6, uHigh=15.7e6)
      annotation (Placement(transformation(extent={{48,-40},{68,-20}})));
    Modelica.Blocks.Logical.Switch switch_liquidHeater
      annotation (Placement(transformation(extent={{160,-40},{180,-20}})));
    Modelica.Blocks.Sources.Constant Q_liquidHeater(k=150e4)
      "液相加热器输入热功率"
      annotation (Placement(transformation(extent={{80,0},{100,20}})));
    Modelica.Blocks.Sources.Constant zeroheat(k=0)
      annotation (Placement(transformation(extent={{80,-71},{100,-51}})));
    Modelica.Blocks.Logical.Not not1
      annotation (Placement(transformation(extent={{80,-40},{100,-20}})));
    Modelica.Blocks.Logical.Switch switch_Q_total1
      annotation (Placement(transformation(extent={{120,-20},{140,0}})));
    Data.Data_CMT data
      annotation (Placement(transformation(extent={{-10,-88},{10,-68}})));
    Controls.LimPID PID_SGpump(
      controllerType=Modelica.Blocks.Types.SimpleController.PI,
      k=3,
      yb=data.m_flow_shellSide_total,
      k_s=1/data.T_core_avgRise_nominal,
      k_m=1/data.T_core_avgRise_nominal)
      annotation (Placement(transformation(extent={{30,40},{50,20}})));
    Modelica.Blocks.Logical.Switch switch_SGpump
      annotation (Placement(transformation(extent={{-10,40},{10,60}})));
    Modelica.Blocks.Sources.Constant dT_core_nominal(k=data.T_core_avgRise_nominal)
      annotation (Placement(transformation(extent={{-50,20},{-30,40}})));
    Modelica.Blocks.Math.Add add1(k2=-1)
      annotation (Placement(transformation(extent={{-50,60},{-30,80}})));
    Modelica.Blocks.Logical.Greater greater1
      annotation (Placement(transformation(extent={{-130,-20},{-110,0}})));
    Modelica.Blocks.Sources.Constant delay_PZRheater(k=delayStart_PZRheater)
      annotation (Placement(transformation(extent={{-170,-40},{-150,-20}})));
    Modelica.Blocks.Math.Gain FWpump(k=1)
      annotation (Placement(transformation(extent={{180,-90},{200,-70}})));

  equation

    connect(delay_CR.y, greater5.u2) annotation (Line(points={{-149,110},{-144,110},
            {-144,98},{-132,98}}, color={0,0,127}));
    connect(clock.y, greater5.u1) annotation (Line(points={{-149,70},{-144,70},{-144,
            90},{-132,90}},         color={0,0,127}));
    connect(delay_SGpump.y, greater.u2) annotation (Line(points={{-149,30},{-142,30},
            {-142,42},{-132,42}}, color={0,0,127}));
    connect(greater.u1, greater5.u1) annotation (Line(points={{-132,50},{-144,50},
            {-144,90},{-132,90}},        color={0,0,127}));
    connect(T_avg_nominal.y, switch_CR.u3) annotation (Line(points={{-29,120},{-20,
            120},{-20,132},{-12,132}}, color={0,0,127}));
    connect(T_avg_meas.y, switch_CR.u1) annotation (Line(points={{-29,160},{-22,160},
            {-22,148},{-12,148}}, color={0,0,127}));
    connect(Divisor.y, T_avg_meas.u2) annotation (Line(points={{-69,140},{-62,140},
            {-62,154},{-52,154}}, color={0,0,127}));
    connect(add.y, T_avg_meas.u1) annotation (Line(points={{-69,180},{-62,180},{-62,
            166},{-52,166}}, color={0,0,127}));
    connect(hysteresis.y, not1.u)
      annotation (Line(points={{69,-30},{78,-30}}, color={255,0,255}));
    connect(not1.y, switch_liquidHeater.u2) annotation (Line(points={{101,-30},{158,
            -30}},               color={255,0,255}));
    connect(Q_liquidHeater.y, switch_Q_total1.u1) annotation (Line(points={{101,10},
            {108,10},{108,-2},{118,-2}},         color={0,0,127}));
    connect(zeroheat.y, switch_liquidHeater.u3) annotation (Line(points={{101,-61},
            {141,-61},{141,-38},{158,-38}}, color={0,0,127}));
    connect(zeroheat.y, switch_Q_total1.u3) annotation (Line(points={{101,-61},{110,
            -61},{110,-18},{118,-18}},     color={0,0,127}));
    connect(switch_Q_total1.y, switch_liquidHeater.u1) annotation (Line(points={{141,-10},
            {150,-10},{150,-22},{158,-22}},          color={0,0,127}));
    connect(sensorBus.T_Core_Inlet, add.u1) annotation (Line(
        points={{-29.9,-99.9},{-29.9,-100},{-180,-100},{-180,186},{-92,186}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.T_Core_Outlet, add.u2) annotation (Line(
        points={{-29.9,-99.9},{-29.9,-100},{-180,-100},{-180,174},{-92,174}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.p_pressurizer, hysteresis.u) annotation (Line(
        points={{-29.9,-99.9},{-29.9,-30},{46,-30}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.Q_flow_liquidHeater, switch_liquidHeater.y)
      annotation (Line(
        points={{30.1,-99.9},{280,-99.9},{280,-30},{181,-30}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(greater5.y, switch_CR.u2) annotation (Line(points={{-109,90},{-58,90},
            {-58,140},{-12,140}},color={255,0,255}));
    connect(dT_core_nominal.y, switch_SGpump.u3) annotation (Line(points={{-29,30},
            {-20,30},{-20,42},{-12,42}}, color={0,0,127}));
    connect(sensorBus.T_Core_Outlet, add1.u1) annotation (Line(
        points={{-29.9,-99.9},{-80,-99.9},{-80,76},{-52,76}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.T_Core_Inlet, add1.u2) annotation (Line(
        points={{-29.9,-99.9},{-80,-99.9},{-80,64},{-52,64}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(greater.y, switch_SGpump.u2)
      annotation (Line(points={{-109,50},{-12,50}}, color={255,0,255}));
    connect(T_avg_nominal.y, PID_CR.u_s)
      annotation (Line(points={{-29,120},{28,120}}, color={0,0,127}));
    connect(switch_CR.y, PID_CR.u_m)
      annotation (Line(points={{11,140},{40,140},{40,132}}, color={0,0,127}));
    connect(dT_core_nominal.y, PID_SGpump.u_s)
      annotation (Line(points={{-29,30},{28,30}}, color={0,0,127}));
    connect(switch_SGpump.y, PID_SGpump.u_m)
      annotation (Line(points={{11,50},{40,50},{40,42}}, color={0,0,127}));
    connect(actuatorBus.reactivity_ControlRod, PID_CR.y) annotation (Line(
        points={{30.1,-99.9},{280,-99.9},{280,120},{51,120}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.SGpump_m_flow, PID_SGpump.y) annotation (Line(
        points={{30.1,-99.9},{280,-99.9},{280,30},{51,30}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(switch_SGpump.u1, add1.y) annotation (Line(points={{-12,58},{-20,58},{
            -20,70},{-29,70}}, color={0,0,127}));
    connect(delay_PZRheater.y, greater1.u2) annotation (Line(points={{-149,-30},{-140,
            -30},{-140,-18},{-132,-18}}, color={0,0,127}));
    connect(clock.y, greater1.u1) annotation (Line(points={{-149,70},{-144,70},{-144,
            -10},{-132,-10}}, color={0,0,127}));
    connect(greater1.y, switch_Q_total1.u2) annotation (Line(points={{-109,-10},{118,
            -10}},                     color={255,0,255}));
    connect(sensorBus.m_flow_boilerDrum, FWpump.u) annotation (Line(
        points={{-29.9,-99.9},{14,-99.9},{14,-80},{178,-80}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.FWpump_m_flow, FWpump.y) annotation (Line(
        points={{30.1,-99.9},{280,-99.9},{280,-80},{201,-80}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
  annotation(defaultComponentName="PHS_CS", Icon(coordinateSystem(extent={{-100,-100},
              {100,100}}),                       graphics={
          Text(
            extent={{-94,82},{94,74}},
            lineColor={0,0,0},
            lineThickness=1,
            fillColor={255,255,237},
            fillPattern=FillPattern.Solid,
            textString="控制系统：平均温度/控制棒/压力带启动延迟")}),
      Diagram(coordinateSystem(extent={{-180,-100},{280,200}})));
  end CS_v2;

  model ED_Default
    extends BaseClasses.Partial_EventDriver;
  annotation(defaultComponentName="PHS_CS", Icon(graphics={
          Text(
            extent={{-94,82},{94,74}},
            lineColor={0,0,0},
            lineThickness=1,
            fillColor={255,255,237},
            fillPattern=FillPattern.Solid,
            textString="事件驱动：基础默认")}));
  end ED_Default;

  package Data
    record Data_CMT
      import from_inch =
             TRANSFORM.Units.Conversions.Functions.Distance_m.from_in;
      import from_feet =
             TRANSFORM.Units.Conversions.Functions.Distance_m.from_ft;
      import TRANSFORM.Units.Conversions.Functions.Temperature_K.from_degF;
      import from_feet3 =
             TRANSFORM.Units.Conversions.Functions.Volume_m3.from_ft3;
      import TRANSFORM.Units.Conversions.Functions.Pressure_Pa.from_psi;
      import TRANSFORM.Units.Conversions.Functions.MassFlowRate_kg_s.from_lbm_hr;
       extends BaseClasses.Record_Data;
       parameter SI.Length dimension_hotleg = 0.7874 "热管段内径（d1s1）";
       parameter SI.Length dimension_coldleg = 0.559 "冷管段内径（d1s1）";
       parameter SI.Length length_hotleg = from_feet(50) "热管段长度";
       parameter SI.Length length_coldleg = from_feet(50) "冷管段长度";
       parameter Real nParallel_hotleg=2
                                        "热管段并联数";
       parameter Real nParallel_coldleg=4
                                         "冷管段并联数";
       parameter Real nParallel_coldleg_broken=1
         "破口支路代表的冷管段数量";
       parameter Real nParallel_coldleg_intact=nParallel_coldleg -
           nParallel_coldleg_broken
         "完整支路代表的冷管段数量";
    parameter SI.Power Q_total_th=3415e6 "DCD 第 5 章给出的总热功率";
       parameter SIadd.NonDim Q_frac = 0.974 "燃料内产生热量占总功率的比例（d2s1）";
       parameter SI.Pressure p_nominal = from_psi(2250)-0.72e6 "15.513Mpa";
       parameter SI.MassFlowRate m_flow_nominal = 15185.6 "总名义流量；热管段约 7592.8 kg/s，单冷管段约 3796.4 kg/s";
       parameter Real nParallel_pump=4
                                      "";
       parameter SI.MassFlowRate m_flow_single_nominal = m_flow_nominal/nParallel_pump
                                                                         "";
       parameter SI.MassFlowRate m_flow_coldleg_broken_start=
           m_flow_nominal*nParallel_coldleg_broken/nParallel_coldleg
         "单根破口冷管段支路的初始总流量";
       parameter SI.MassFlowRate m_flow_coldleg_intact_start=
           m_flow_nominal*nParallel_coldleg_intact/nParallel_coldleg
         "三根完整冷管段的初始总流量";
       parameter SI.PressureDifference dp_coldleg_balance_nominal=1
         "沿用原公共冷管段阻力的名义平衡压降";
       parameter Real k_coldleg_broken_resistance(min=0)=1
         "单根破口冷管段支路阻力校准系数";
       parameter Real k_coldleg_intact_resistance(min=0)=1
         "三根完整冷管段支路阻力校准系数";
       parameter Units.HydraulicResistance R_coldleg_broken=
           k_coldleg_broken_resistance*dp_coldleg_balance_nominal/
           m_flow_coldleg_broken_start
         "单根破口冷管段支路线性阻力";
       parameter Units.HydraulicResistance R_coldleg_intact=
           k_coldleg_intact_resistance*dp_coldleg_balance_nominal/
           m_flow_coldleg_intact_start
         "三根完整冷管段线性阻力";
       parameter SI.Temperature T_core_inlet_nominal = from_degF(535) "280.7";
       parameter SI.Temperature T_core_outlet_nominal = from_degF(612.2) "321.1";
       parameter SI.TemperatureDifference T_core_avgRise_nominal = T_core_outlet_nominal - T_core_inlet_nominal "压力容器内平均温升，参考 77.2 F / 300.9 K";
       parameter SI.Temperature T_core_avg = 0.5*(T_core_outlet_nominal+T_core_inlet_nominal) "堆芯平均温度";
       parameter SI.Length dimension_core = from_feet(11.06) "等效堆芯直径（d2s1）";
       parameter SI.Length length_fuel = from_inch(168) "燃料有效段长度 4.2672 m";
       parameter SI.Mass m_uranium_1 = 84590 "首炉铀燃料质量（d2s1）";
       parameter SIadd.NonDim nAssembly = 157 "燃料组件数量，17x17 组件（d2s1）";
       parameter String Material_fuel = "Uranium Oxide" "燃料芯块材料";
       parameter String Material_cladding = "Zircaloy-4" "包壳材料";
       parameter SI.Length r_outer_fuelRod = 0.5*from_inch(0.374) "燃料棒外径（d3s1）";
       parameter SI.Length th_clad_fuelRod = from_inch(0.0225) "燃料棒包壳厚度（d3s1）";
       parameter SI.Length th_gap_fuelRod = 0.5*from_inch(0.0065) "芯块与包壳之间气隙厚度（d3s1）";
       parameter SI.Length r_pellet_fuelRod = 0.5*from_inch(0.3225) "燃料芯块半径（d3s1）";
       parameter SI.Length pitch_fuelRod = from_inch(0.496) "燃料棒栅距（d3s1）";
       parameter SIadd.NonDim sizeAssembly = 17 "组件方阵边数，例如 17 表示 17x17";
       parameter SIadd.NonDim nRodFuel_assembly = 264 "每个组件中的燃料棒数量（d3s1）";
       parameter SIadd.NonDim nRodNonFuel_assembly = sizeAssembly^2 - 264 "每个组件中的非燃料棒数量（d3s1）";
       parameter SI.Temperature T_ref_fuel=T_core_avg+400
                                              " 892 995.384K";
       parameter Real k_core_power_large(min=0, max=1)=1.00
         "大破口工况下堆芯名义功率/衰变热等效修正系数";
       parameter SI.Temperature T_ref_coolant=T_core_avg
                                             " 292 291.85";
       parameter Units.TempFeedbackCoeff alpha_fuel=-9.44e-6
                                                            "";
       parameter Units.TempFeedbackCoeff alpha_coolant=-9.72e-5
                                                               "";
       parameter SI.Length length_inlet_plenum = length_fuel "堆芯入口腔室长度";
       parameter SI.Area crossArea_inlet_plenum = 0.25*Modelica.Constants.pi*dimension_core^2 "堆芯入口腔室流通面积";
       parameter SI.Length length_outlet_plenum = length_fuel "堆芯出口腔室长度";
       parameter SI.Area crossArea_outlet_plenum = 0.25*Modelica.Constants.pi*dimension_core^2 "堆芯出口腔室流通面积";
       parameter SI.Length length_downcomer = length_inlet_plenum + length_fuel + length_outlet_plenum "下降段长度";
       parameter SI.Area crossArea_downcomer = Modelica.Constants.pi*0.56^2 "0.56m ";
       parameter SI.Length perimeter_downcomer = Modelica.Constants.pi*0.56*2 "下降段估算周长";
       //parameter SI.Height pressurizer_level=1.68 "稳压器名义液位";
       //parameter Units.NonDim pressurizer_Vfrac_liquid=0.34 "稳压器名义液相体积分数";
       // 稳压器
       parameter SI.Length dimension_pzr =1.108*2  "稳压器直径（d5s1）";
       parameter SI.Area crossArea_pzr=0.25*Modelica.Constants.pi*dimension_pzr^2;
       parameter SI.Length th_pzr = from_inch(5.688) "稳压器壁厚";
       parameter SI.Length length_pzr =V_pzr/crossArea_pzr  "稳压器高度（d5s1）";
       parameter SI.Volume V_pzr = from_feet3(2100) "稳压器总空腔体积（d5s1）";
       parameter SI.Volume V_water_pzr_nominal = from_feet3(700) "稳压器名义水体积（d5s1），原注记 1300";
       parameter SI.Volume V_steam_pzr_nominal = V_pzr-V_water_pzr_nominal "稳压器名义蒸汽体积（d5s1）";
      parameter SIadd.NonDim Vfrac_liquid_pzr = V_water_pzr_nominal/V_pzr "稳压器名义液相体积分数";
      parameter Real pzr_liquid_guard_open_frac=0.12
        "高于该液相库存比例时，底部 surge 通道全开";
      parameter Real pzr_liquid_guard_close_frac=0.05
        "低于该液相库存比例时，压力连通转向汽相通道";
       // 蒸汽发生器
       // 两个区域：下部传热管区，上部汽水分离/锅炉水位区
       // 每个环路 1 台 SG，共 2 个环路
       parameter Real nSG = 2 "蒸汽发生器总数，即 2 个环路、每环路 1 台";
       parameter String Material_SGtube = "Inconel Alloy 690";
       parameter SI.Pressure p_shellSide = from_psi(836) "SG 壳侧满功率压力 5.76 MPa";
       parameter SI.Temperature T_inlet_shell = 500.15 " 440=227";
       parameter SI.SpecificEnthalpy h_inlet_shell = Medium.specificEnthalpy_pT(p_shellSide,T_inlet_shell) "壳侧入口温度，来自给水加热器假设";
       parameter SI.MassFlowRate m_flow_shellSide_per = from_lbm_hr(7.49e6) "每台蒸汽发生器蒸汽流量（d6s1）";
       parameter SI.MassFlowRate m_flow_shellSide_total = m_flow_shellSide_per*nSG "进入蒸汽发生器的总蒸汽流量";
       parameter SI.Length length_lowerShell = 10.42 "";
       parameter SI.Length length_upperShell = 6.62 "";
       parameter SI.Volume V_SG_InletPlenum=8.32
                                                "";
       parameter SI.Volume V_SG_OutletPlenum=8.32 "";
       parameter SI.Volume V_mainSteamHeader=20
         "主蒸汽隔离阀后的等效蒸汽管道/集管容积，用于缓冲固定压力外边界";
       parameter SI.Pressure p_RCP_suction_min=1.0e5
         "SG 出口/RCP 吸入口压力低于该值时限制 RCP 流量";
       parameter SI.PressureDifference dp_RCP_suction_band=5.0e5
         "低吸入口压力下 RCP 平滑限流的压力带宽";
      parameter Real RCP_suction_flow_floor_frac(min=0, max=1)=0.15
        "一回路低吸入口限流中保留的单泵最小流量比例";
       parameter SI.Length r_outer_upperShell_eff = 0.5*diameter_inner_upperShell*sqrt(nSG) "按 nSG 台蒸汽发生器合并后的上壳体等效外半径";
       parameter SI.Length th_shell = from_inch(8) "壳体厚度估算值（参考 s2 图）";
       parameter SI.Length diameter_inner_lowerShell = 3.96 "下壳体内径（d6s1）";
       parameter SI.Length diameter_inner_upperShell = 5.334 "上壳体内径（d6s1）";
       parameter SI.Area crossArea_SG_downcomer = 0.2*nSG*0.25*Modelica.Constants.pi*(diameter_inner_lowerShell^2 - diameter_outer_SGtube^2*nTubes*2) "SG 下降段流通面积估算，取可用面积的 0.2";
       parameter SI.Volume volume_SG_downcomer = crossArea_SG_downcomer*length_lowerShell "SG 下降段体积估算，参考 103.2 m3 / 3646 ft3";
       parameter Real nTubes = 10025 "SG 传热管数量，按可用面积估算";
       parameter SI.Length length_SGtube = 2*length_lowerShell "SG 传热管长度估算";
       parameter SI.Length diameter_outer_SGtube = 0.01748 "SG 传热管外径 0.688 inch";
       parameter SI.Length th_SGtube = 0.001016 "SG 传热管壁厚 0.040 inch";
       parameter SI.Length diameter_inner_SGtube = diameter_outer_SGtube-2*th_SGtube "SG 传热管内径";
       parameter SI.CoefficientOfHeatTransfer alpha_SGtube_nominal=3.7e4
         "SG 一次侧换热系数，由名义详细关联式校准得到";
       parameter SI.CoefficientOfHeatTransfer alpha_SGtube_min=500
         "近零循环流量下保留的 SG 一次侧残余换热系数";
       parameter Real k_SGtube_alpha_min_large(min=0)=1.0
         "大破口工况下 SG 一次侧残余换热系数修正倍率";
       parameter SI.MassFlowRate m_flow_SGtube_single_nominal=0.757
         "单根等效 SG 传热管名义流量";
       parameter Real SGtube_flowExponent=0.8
         "稳健 SG 一次侧换热模型中的质量流量指数";
       // SG 饱和状态参数
       package Medium=Modelica.Media.Water.StandardWater;
      parameter Medium.SaturationProperties sat=Medium.setSat_p(p_shellSide) "";
       parameter Medium.ThermodynamicState bubble=Medium.setBubbleState(sat, 1) "";
       parameter Medium.ThermodynamicState dew=Medium.setDewState(sat, 1) "";
       parameter Medium.SpecificEnthalpy h_lsat=bubble.h "";
       parameter Medium.SpecificEnthalpy h_vsat=dew.h "";
      // 冷管段破口
      parameter SI.Length D_break=0.0508
        "冷管段破口直径，初始 SBLOCA 测试为 2 inch";

      parameter SI.Area A_break=Modelica.Constants.pi/4*D_break^2
        "等效破口面积";
      parameter Real Cd_break(min=0, max=1)=1.0
        "RELAP 风格的有效破口面积系数，按 2 inch 停堆时间校准";
      parameter SI.Area Av_break=sqrt(2)*Cd_break*A_break
        "等效 IEC/ISA 阀门流通面积系数，等于 Cd*A*sqrt(2)";
      parameter Real k_break_flash_Av_small(min=0)=0.50
        "2 inch 压力保持用的早期闪蒸支路面积降低系数";
      parameter Real break_flash_boost_small(min=0)=0.00
        "2 inch 破口开始后的早期闪蒸临时增强系数";
      parameter SI.Time break_flash_boost_decay_start_small=455
        "2 inch 早期闪蒸增强开始衰减时间";
      parameter SI.Time break_flash_boost_decay_full_small=575
        "2 inch 早期闪蒸增强完全移除时间";
      parameter Real k_break_flash_Av_medium(min=0)=1.00
        "4 inch 压力保持用的早期闪蒸支路面积降低系数";
      parameter Real k_break_flash_Av_large(min=0)=1.00
        "6 inch 工况早期闪蒸支路基准面积系数";
      parameter Real break_flash_boost_large(min=0)=0.00
        "6 inch 破口开始后的早期闪蒸临时增强系数";
      parameter SI.Time break_flash_boost_decay_start_large=700
        "6 inch 早期闪蒸增强开始衰减时间";
      parameter SI.Time break_flash_boost_decay_full_large=950
        "6 inch 早期闪蒸增强完全移除时间";
      parameter Real k_break_twophase_Av(min=0)=0.20
        "后期两相破口支路面积倍率";
      parameter Real k_break_twophase_Av_small(min=0)=9.20
        "2 inch 压力校准用的后期两相支路增强倍率";
      parameter Real k_break_twophase_Av_medium(min=0)=1.50
        "4 inch 压力校准用的后期两相支路增强倍率";
      parameter Real k_break_twophase_Av_large(min=0)=0.35
        "6 inch 压力校准保留的后期两相支路倍率";
      parameter SI.TemperatureDifference break_subcool_high=20
        "过冷度高于该值时，汽化破口支路保持全作用";
      parameter SI.TemperatureDifference break_subcool_low=5
        "过冷度低于该值时，破口模型转向后期两相支路";
      parameter SI.Pressure break_twophase_p_high=4.5e6
        "高于该压力时，后期破口支路保持关闭";
      parameter SI.Pressure break_twophase_p_low=3.5e6
        "低于该压力时，后期破口支路可以完全替代早期闪蒸支路";
      parameter SI.Pressure break_twophase_p_high_small=5.3e6
        "2 inch 后期破口提前排放的高压阈值";
      parameter SI.Pressure break_twophase_p_low_small=4.3e6
        "2 inch 后期破口完全排放的低压阈值";
      parameter SI.Pressure break_twophase_p_high_medium=4.7e6
        "4 inch 后期破口提前排放的高压阈值";
      parameter SI.Pressure break_twophase_p_low_medium=3.7e6
        "4 inch 后期破口完全排放的低压阈值";
      parameter SI.Pressure break_twophase_p_high_large=4.5e6
        "6 inch 沿用稳定基线的高压阈值";
      parameter SI.Pressure break_twophase_p_low_large=3.5e6
        "6 inch 沿用稳定基线的低压阈值";
      parameter SI.Time break_twophase_time_start_small=850
        "2 inch 后期两相支路开始混入的绝对时间";
      parameter SI.Time break_twophase_time_full_small=950
        "2 inch 后期两相支路按时间完全启用的绝对时间";
      parameter SI.Time break_twophase_time_start_medium=600
        "4 inch 后期两相支路开始混入的绝对时间";
      parameter SI.Time break_twophase_time_full_medium=720
        "4 inch 后期两相支路按时间完全启用的绝对时间";
      parameter SI.Time break_twophase_time_start_large=0
        "6 inch 支路保持基线的纯压力启用逻辑";
      parameter SI.Time break_twophase_time_full_large=0
        "6 inch 支路保持基线的纯压力启用逻辑";
      parameter SI.Time break_twophase_decay_start_large=1200
        "6 inch 后期两相支路开始衰减的绝对时间";
      parameter SI.Time break_twophase_decay_full_large=1220
        "6 inch 后期两相支路降到最低开度的绝对时间";
      parameter Real break_twophase_decay_floor_large(min=0, max=1)=0.10
        "6 inch 后期衰减后的最低剩余开度比例";
      parameter SI.Time break_twophase_decay_start_small=1200
        "2 inch 后期两相支路开始衰减的绝对时间";
      parameter SI.Time break_twophase_decay_full_small=1500
        "2 inch 后期两相支路降到最低开度的绝对时间";
      parameter Real break_twophase_decay_floor_small(min=0, max=1)=0.05
        "2 inch 后期衰减后的最低剩余开度比例";
      parameter SI.Time break_twophase_decay_start_medium=1200
        "4 inch 后期两相支路开始衰减的绝对时间";
      parameter SI.Time break_twophase_decay_full_medium=1220
        "4 inch 后期两相支路降到最低开度的绝对时间";
      parameter Real break_twophase_decay_floor_medium(min=0, max=1)=0.00
        "4 inch 后期衰减后的最低剩余开度比例";
      parameter Boolean use_break_twophase_late_boost_small=false
        "是否启用仅 2 inch 使用的额外后期两相破口排放支路";
      parameter SI.Time break_twophase_late_boost_start_small=1000
        "仅 2 inch 额外后期两相支路爬升开始时间";
      parameter SI.Time break_twophase_late_boost_full_small=1200
        "仅 2 inch 额外后期两相支路完全启用时间";
      parameter Real k_break_twophase_late_boost_Av_small(min=0)=0
        "仅 2 inch 额外后期两相支路 Av 倍率";
      parameter SI.Time break_twophase_late_boost_decay_start_small=1e9
        "仅 2 inch 额外后期两相增强开始衰减时间";
      parameter SI.Time break_twophase_late_boost_decay_full_small=1e9
        "仅 2 inch 额外后期两相增强衰减完成时间";
      parameter Real break_twophase_late_boost_decay_floor_small(min=0, max=1)=1
        "仅 2 inch 额外后期两相增强衰减后的剩余比例";
      parameter Boolean use_break_twophase_late_boost_large=false
        "是否启用仅 6 inch 使用的额外后期两相破口排放支路";
      parameter SI.Time break_twophase_late_boost_start_large=610
        "仅 6 inch 额外后期两相支路爬升开始时间";
      parameter SI.Time break_twophase_late_boost_full_large=820
        "仅 6 inch 额外后期两相支路完全启用时间";
      parameter Real k_break_twophase_late_boost_Av_large(min=0)=0
        "仅 6 inch 额外后期两相支路 Av 倍率";
      parameter SI.Time break_twophase_late_boost_decay_start_large=900
        "仅 6 inch 额外后期两相增强开始衰减时间";
      parameter SI.Time break_twophase_late_boost_decay_full_large=1050
        "仅 6 inch 额外后期两相增强衰减完成时间";
      parameter Real break_twophase_late_boost_decay_floor_large(min=0, max=1)=0
        "仅 6 inch 额外后期两相增强衰减后的剩余比例";
      parameter Boolean use_flash_forced_decay_small=false
        "2 inch 工况是否强制汽化支路衰减";
      parameter SI.Time flash_forced_decay_start_small=520
        "2 inch 强制汽化支路衰减开始时间";
      parameter SI.Time flash_forced_decay_full_small=650
        "2 inch 强制汽化支路衰减完成时间";
      parameter Real flash_forced_decay_floor_small(min=0, max=1)=0.0
        "2 inch 强制汽化支路衰减最低倍率";
      parameter Boolean use_flash_forced_decay_medium=false
        "4 inch 工况是否强制汽化支路衰减";
      parameter SI.Time flash_forced_decay_start_medium=520
        "4 inch 强制汽化支路衰减开始时间";
      parameter SI.Time flash_forced_decay_full_medium=760
        "4 inch 强制汽化支路衰减完成时间";
      parameter Real flash_forced_decay_floor_medium(min=0, max=1)=0.35
        "4 inch 强制汽化支路衰减最低倍率";
       //CMT
      parameter Real nCMT_equiv=2
                               "CMT";
      parameter SI.Volume V_CMT=70.8;
      parameter SI.Length length_CMT=10.0;
      parameter SI.Area crossArea_CMT=V_CMT/length_CMT;
      parameter Integer nCMT=2 "CMT 数量";
      parameter SI.Temperature T_CMT_start=322.15
        "CMT 初始水温，一阶段简化假设";
      parameter Medium.ThermodynamicState CMT_state_start=
          Medium.setState_pT(p_nominal, T_CMT_start)
        "用于计算 CMT 初始库存的热力状态";
      parameter SI.Mass CMT_m_initial=nCMT_equiv*V_CMT*
          Medium.density(CMT_state_start)
        "等效 CMT 所代表的初始水质量";
      parameter Real C_boron_CMT=3400
        "CMT 水中最低硼浓度，单位 ppm";
      parameter SI.MassFlowRate m_flow_CMT_nominal=130
        "ADS 降压后两个等效 CMT 全开流通能力";
      parameter SI.Pressure dp_CMT_nominal=1e5
        "用于确定 CMT 注入阀尺寸的名义压降";
      parameter Units.HydraulicResistance R_CMT_injection=10
        "CMT 注入下游管线等效阻力";

      //ACC
      parameter SI.Pressure p_ACC_start=4.930e6
        "论文给出的安注箱初始绝对压力";
      parameter Integer nACC_equiv=2
        "ACC 支路代表的安注箱数量";
      parameter SI.Volume V_ACC_total_single=56.6
        "论文给出的单个球形安注箱总内体积";
      parameter SI.Volume V_ACC_water_start_single=48.1
        "论文给出的单个安注箱初始水体积";
      parameter SI.Temperature T_ACC_start=322.15
        "安注箱初始水温，按安全壳温度假设";
      parameter Real n_ACC_polytropic(min=1, max=1.67)=1.4
        "氮气膨胀指数，1.4 为一阶段绝热假设";
      parameter SI.Length dheight_ACC=0
        "安注箱出口等效高度压头";
      parameter SI.MassFlowRate m_flow_ACC_nominal=300
        "名义支路压降下两个安注箱的等效流量";
      parameter SI.Pressure dp_ACC_nominal=1e6
        "用于确定等效 ACC 注入通道尺寸的名义压降";
      parameter SI.Pressure dp_ACC_check=4.70e5
        "ACC 止回阀、高差和管线损失合并后的等效开启压差";

      //ADS
      parameter Real ADS123_mass_frac=0.675
        "ADS-1/2/3 等效触发所用的 CMT 剩余质量比例";
      parameter Real ADS4_mass_frac=0.31
        "表示论文 20% 几何液位触发点的校准 CMT 质量比例";

      parameter SI.MassFlowRate ADS123_m_flow_nominal=20
        "为结果兼容保留的旧定流量容量";
      parameter SI.Area Av_ADS123=2.25e-2
        "ADS-1/2/3 总等效汽化阀面积";
      parameter SI.MassFlowRate m_flow_ADS123_valve_nominal=200
        "ADS-1/2/3 阀门正则化用名义流量";
      parameter SI.Pressure dp_ADS123_nominal=2e6
        "ADS-1/2/3 阀门正则化用名义压降";
      parameter SI.Area Av_ADS4=3.0e-3
        "数值校准得到的 ADS-4 等效汽化阀流通面积";
      parameter SI.MassFlowRate m_flow_ADS4_nominal=280
        "ADS-4 阀门正则化用名义流量";
      parameter SI.Pressure dp_ADS4_nominal=2e6
        "ADS-4 阀门正则化用名义压降";
      parameter SI.Time ADS4_riseTime=5
        "ADS-4 阀门滤波开度上升时间";
      parameter SI.Time ADS4_riseTime_large=ADS4_riseTime
        "6-inch ADS-4 阀门滤波开度上升时间";
      parameter Real ADS4_leakageOpening(min=0, max=1)=1e-5
        "ADS-4 数值正则化用泄漏开度";
      parameter Real ADS4_leakageOpening_large(min=0, max=1)=ADS4_leakageOpening
        "6-inch ADS-4 数值正则化用泄漏开度";

      // IRWST 重力注入
      parameter SI.Volume V_IRWST=2092
        "论文给出的 IRWST 最小水体积";
      parameter SI.Area A_IRWST=200
        "等效水平水面面积";
      parameter SI.Length level_IRWST_start=V_IRWST/A_IRWST
        "IRWST 初始等效水位";
      parameter SI.Length dheight_IRWST=230
        "IRWST 到 DVI 集总通道的校准等效压头，不是几何高差";
      parameter SI.Pressure p_IRWST_surface=101325
        "IRWST 自由液面初始绝对压力";
      parameter SI.MassFlowRate m_flow_IRWST_nominal=3
        "名义压降下两条重力注入线的等效流量";
      parameter SI.Pressure dp_IRWST_nominal=2e5
        "用于确定 IRWST 注入阀尺寸的名义压降";

      // PRHR 一阶段等效余热排出模型
      parameter SI.Temperature T_IRWST_start=273.15 + 48.89
        "论文给出的 IRWST 初始温度";
      parameter SI.ThermalConductance UA_PRHR=2.92e5
        "结合升级后的 CMT 流量并按 2 inch ACC 动作时间校准的 PRHR 等效导热能力";
      annotation (
        defaultComponentName="data",
        Icon(coordinateSystem(preserveAspectRatio=false), graphics={Text(
              lineColor={0,0,0},
              extent={{-100,-90},{100,-70}},
              textString="Basic")}),
        Diagram(coordinateSystem(preserveAspectRatio=false)),
        Documentation(info="<html>
</html>"));
    end Data_CMT;
  end Data;

  package BaseClasses
    extends TRANSFORM.Icons.BasesPackage;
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

    partial model Partial_SubSystem_A
      extends Partial_SubSystem;
      extends Record_SubSystem_A;
      import Modelica.Constants;
       Fluid.Interfaces.FluidPort_State      port_a(redeclare package Medium =
             Medium, m_flow(min=if allowFlowReversal then -Constants.inf else 0))
         "流体接口 a，正设计流向为 port_a 到 port_b"
         annotation (Placement(transformation(extent={{110,-50},{130,-30}}),
             iconTransformation(extent={{110,-50},{130,-30}})));
       Fluid.Interfaces.FluidPort_Flow       port_b(redeclare package Medium =
             Medium, m_flow(max=if allowFlowReversal then +Constants.inf else 0))
         "流体接口 b，正设计流向为 port_a 到 port_b"
         annotation (Placement(transformation(extent={{112,30},{132,50}}),
            iconTransformation(extent={{112,30},{132,50}})));
    equation
      connect(port_b, port_b)
        annotation (Line(points={{122,40},{122,40}}, color={0,127,255}));
      annotation (
        defaultComponentName="PHS",
        Icon(coordinateSystem(preserveAspectRatio=false, extent={{-160,-140},{160,140}})),
        Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-160,-140},{160,
                140}})));
    end Partial_SubSystem_A;

    partial record Record_Data
      extends TRANSFORM.Icons.Record;
      annotation (defaultComponentName="data",
      Icon(coordinateSystem(preserveAspectRatio=false)), Diagram(
            coordinateSystem(preserveAspectRatio=false)));
    end Record_Data;

    partial model Partial_ControlSystem
      extends TRANSFORM.Examples.BaseClasses.Partial_ControlSystem;//
      SignalSubBus_ActuatorInput actuatorBus
        annotation (Placement(transformation(extent={{10,-120},{50,-80}}),
            iconTransformation(extent={{10,-120},{50,-80}})));
      SignalSubBus_SensorOutput sensorBus
        annotation (Placement(transformation(extent={{-50,-120},{-10,-80}}),
            iconTransformation(extent={{-50,-120},{-10,-80}})));
      annotation (
        defaultComponentName="CS",
        Icon(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{100,
                100}})),
        Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{
                100,100}})));
    end Partial_ControlSystem;

    partial model Partial_EventDriver
      extends TRANSFORM.Examples.BaseClasses.Partial_EventDriver;
      SignalSubBus_ActuatorInput actuatorBus
        annotation (Placement(transformation(extent={{10,-120},{50,-80}}),
            iconTransformation(extent={{10,-120},{50,-80}})));
      SignalSubBus_SensorOutput sensorBus
        annotation (Placement(transformation(extent={{-50,-120},{-10,-80}}),
            iconTransformation(extent={{-50,-120},{-10,-80}})));
      annotation (
        defaultComponentName="ED",
        Icon(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{100,100}})),
        Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{100,
                100}})));
    end Partial_EventDriver;

    expandable connector SignalSubBus_ActuatorInput
      extends TRANSFORM.Examples.Interfaces.SignalSubBus_ActuatorInput;
      Real reactivity_ControlRod "控制棒驱动机构反应性";
      SI.Power Q_flow_liquidHeater "稳压器液相加热器热功率";
      SI.MassFlowRate SGpump_m_flow "SG 再循环流量";
      SI.MassFlowRate FWpump_m_flow "给水质量流量";
      SI.MassFlowRate RCPpump_m_flow "小破口 LOCA";
      Real coldBreak_opening "LOCA 信号";
      Real CMT_INJ_opening "CMT";
      Real ACC_opening "ACC";
      Real ADS123_relief_opening "ADS123";
      Real ADS4_relief_opening "ADS4";
      Real IRWST_opening "IRWST 重力注入隔离阀开度";
      Real PRHR_opening "PRHR 等效隔离阀开度";
      Real MSIV_opening "主蒸汽隔离阀开度";
      annotation (
        defaultComponentName="actuatorBus",
        Icon(coordinateSystem(preserveAspectRatio=false)),
        Diagram(coordinateSystem(preserveAspectRatio=false)));
    end SignalSubBus_ActuatorInput;

    expandable connector SignalSubBus_SensorOutput
      extends TRANSFORM.Examples.Interfaces.SignalSubBus_SensorOutput;
      SI.Power Q_total "反应堆总热功率输出";
      SI.Temperature T_Core_Inlet "堆芯入口温度";
      SI.Temperature T_Core_Outlet "堆芯出口温度";
      SI.Pressure p_pressurizer "稳压器压力";
      SI.MassFlowRate m_flow_boilerDrum "锅炉汽包出口蒸汽流量";
      SI.MassFlowRate m_flow_feedWater "给水质量流量";
      SI.Length CMT_Level "CMT";
      Real CMT_MassFraction(unit="1")
        "CMT 当前质量除以计算得到的初始水质量";
      Real ACC_MassFraction(unit="1")
        "ACC 当前水质量除以初始水质量";
      annotation (defaultComponentName="sensorBus",
      Icon(coordinateSystem(preserveAspectRatio=false)), Diagram(
            coordinateSystem(preserveAspectRatio=false)));
    end SignalSubBus_SensorOutput;

    partial record Record_SubSystem_A
      extends AP1000_test.AP1000_closeLoop.BaseClasses.Record_SubSystem;
      replaceable package Medium = Modelica.Media.Water.StandardWater
        constrainedby Modelica.Media.Interfaces.PartialMedium
        "流体接口介质" annotation (choicesAllMatching=true);
      /* Nominal Conditions */
      parameter TRANSFORM.Examples.Utilities.Record_fluidPorts port_a_nominal(
          redeclare package Medium = Medium, T=Medium.temperature(
            Medium.setState_ph(port_a_nominal.p, port_a_nominal.h))) "port_a"
        annotation (Dialog(tab="Nominal Conditions"));
      parameter TRANSFORM.Examples.Utilities.Record_fluidPorts port_b_nominal(
        redeclare package Medium = Medium,
        T=Medium.temperature(Medium.setState_ph(port_b_nominal.p,
            port_b_nominal.h)),
        m_flow=-port_a_nominal.m_flow) "port_b"
        annotation (Dialog(tab="Nominal Conditions"));
      /* Initialization */
      parameter TRANSFORM.Examples.Utilities.Record_fluidPorts port_a_start(
        redeclare package Medium = Medium,
        p=port_a_nominal.p,
        T=Medium.temperature(Medium.setState_ph(port_a_start.p, port_a_start.h)),
        h= port_a_nominal.h,
        m_flow=port_a_nominal.m_flow) "port_a"
        annotation (Dialog(tab="Initialization"));
      parameter TRANSFORM.Examples.Utilities.Record_fluidPorts port_b_start(
        redeclare package Medium = Medium,
        p=port_b_nominal.p,
        T=Medium.temperature(Medium.setState_ph(port_b_start.p, port_b_start.h)),
        h= port_b_nominal.h,
        m_flow=-port_a_start.m_flow) "port_b"
        annotation (Dialog(tab="Initialization"));
      /* Assumptions */
      parameter Boolean allowFlowReversal=true
        "true 表示允许反向流动；false 表示限制为设计流向 port_a 到 port_b"
        annotation (Dialog(tab="Assumptions"), Evaluate=true);
      annotation (defaultComponentName="data",
      Icon(coordinateSystem(preserveAspectRatio=false)), Diagram(
            coordinateSystem(preserveAspectRatio=false)));
    end Record_SubSystem_A;

    block RealExpression_NoName
      "不显示实例名称的 RealExpression"

      Modelica.Blocks.Interfaces.RealOutput y = 0.0 "Real 输出值"
        annotation (
          Dialog(group="随时间变化的输出信号"),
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
  end BaseClasses;

  model Accumulator_Nitrogen
    "由氮气气垫加压的有限水库存模型"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter Integer nTanks(min=1)=2
      "等效代表的相同安注箱数量";
    parameter SI.Volume V_total_single=56.6
      "单个安注箱总内体积";
    parameter SI.Volume V_water_start_single=48.1
      "单个安注箱初始水体积";
    parameter SI.Pressure p_gas_start=4.93e6
      "氮气初始绝对压力";
    parameter SI.Temperature T_water_start=322.15
      "安注箱初始水温";
    parameter Real n_polytropic(min=1, max=1.67)=1.4
      "氮气多变指数";
    parameter SI.Length dheight=0
      "水面到出口之间的等效高差压头";
    parameter Medium.MassFraction X_start[Medium.nX]=Medium.X_default
      "初始水组分";

    final parameter Medium.ThermodynamicState state_start=
        Medium.setState_pTX(p_gas_start, T_water_start, X_start);
    final parameter SI.Density rho_start=Medium.density(state_start)
      "库存模型使用的常数液相密度";
    final parameter SI.SpecificEnthalpy h_start=
        Medium.specificEnthalpy(state_start);
    final parameter SI.Volume V_total=nTanks*V_total_single;
    final parameter SI.Volume V_water_start=nTanks*V_water_start_single;
    final parameter SI.Volume V_gas_start=V_total - V_water_start;
    final parameter SI.Volume V_gas_min=max(1e-4, 1e-4*V_total);
    final parameter SI.Mass m_start=rho_start*V_water_start;

    TRANSFORM.Fluid.Interfaces.FluidPort_State port(
      redeclare package Medium = Medium,
      h_outflow(start=h_start),
      p(start=p_gas_start))
      "安注箱出口；port.m_flow < 0 表示向系统排放"
      annotation (Placement(transformation(extent={{-10,-110},{10,-90}}),
        iconTransformation(extent={{-10,-110},{10,-90}})));

    SI.Mass m(start=m_start, fixed=true)
      "安注箱剩余水质量";
    SI.Volume V_water "剩余水体积";
    SI.Volume V_gas "氮气体积";
    SI.Pressure p_gas "氮气压力";
    SI.Pressure p_outlet "出口静压";
    Real massFraction(min=0, max=1)
      "剩余水质量除以初始水质量";

  equation
    der(m) = port.m_flow;

    // 固定液相密度可以避免增加刚性的水能量状态；氮气
    // 气垫提供物理上重要的压力-库存耦合。
    V_water = noEvent(max(0, m/rho_start));
    V_gas = noEvent(max(V_gas_min, V_total - V_water));
    p_gas = p_gas_start*(V_gas_start/V_gas)^n_polytropic;
    p_outlet = p_gas + rho_start*Modelica.Constants.g_n*dheight;
    massFraction = noEvent(max(0, min(1, m/m_start)));

    port.p = p_outlet;
    port.h_outflow = h_start;
    port.Xi_outflow = X_start[1:Medium.nXi];
    port.C_outflow = zeros(Medium.nC);

    assert(m > -0.001*m_start,
      "安注箱水库存已耗尽。",
      level=AssertionLevel.warning);

    annotation (
      defaultComponentName="ACC",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Rectangle(
          extent={{-70,100},{70,-100}},
          lineColor={0,0,0},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid,
          radius=30),
        Rectangle(
          extent={{-66,30},{66,-96}},
          lineColor={0,127,255},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{-42,82},{42,38}},
          lineColor={255,170,0},
          fillColor={255,213,79},
          fillPattern=FillPattern.Solid),
        Text(extent={{-90,24},{90,-18}}, textColor={255,255,255},
          textString="ACC"),
        Text(extent={{-58,84},{58,50}}, textColor={0,0,0},
          textString="N2")}),
      Diagram(coordinateSystem(preserveAspectRatio=false)),
      Documentation(info="<html>
<p>Reduced-order AP1000 accumulator model for SBLOCA studies. The represented
accumulators contain a finite water inventory and a nitrogen gas cushion. Gas
pressure follows <code>p*V^n = constant</code>, so pressure decreases as water
is discharged.</p>
<p>The water temperature and density are held at their initial values. This is
intentional for the first validation stage: it captures inventory depletion
without introducing an additional stiff energy balance near the water critical
region.</p>
</html>"));
  end Accumulator_Nitrogen;

  model SpecifiedResistance_NoState
    "不额外计算介质状态的线性水力阻力"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter Units.HydraulicResistance R
      "压降除以质量流量得到的阻力";

    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium);
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium);

    SI.PressureDifference dp;
    SI.MassFlowRate m_flow;

  equation
    port_a.m_flow + port_b.m_flow = 0;
    m_flow = port_a.m_flow;
    dp = port_a.p - port_b.p;
    m_flow*R = dp;

    port_a.h_outflow = inStream(port_b.h_outflow);
    port_b.h_outflow = inStream(port_a.h_outflow);
    port_a.Xi_outflow = inStream(port_b.Xi_outflow);
    port_b.Xi_outflow = inStream(port_a.Xi_outflow);
    port_a.C_outflow = inStream(port_b.C_outflow);
    port_b.C_outflow = inStream(port_a.C_outflow);

    annotation (Documentation(info="<html>
<p>This component has the same linear momentum relation as
<code>SpecifiedResistance</code>, but does not construct an unused
thermodynamic state from a stream variable. It is intended for flow-reversing
connections such as the pressurizer surge line, where evaluating an arbitrary
upstream state exactly at zero flow can drive IF97 outside its valid domain
during nonlinear iterations.</p>
</html>"));
  end SpecifiedResistance_NoState;

  model MassFlowBoundary_NoState
    "无内部介质状态的指定质量流量边界"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter SI.SpecificEnthalpy h_outflow=Medium.h_default
      "仅在少见反向流入时使用的焓值";
    parameter Medium.MassFraction X_outflow[Medium.nX]=Medium.X_default;

    Modelica.Blocks.Interfaces.RealInput m_flow_in
      "正值表示注入连接系统，负值表示从系统抽出";
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port(
      redeclare package Medium = Medium);

  equation
    port.m_flow = -m_flow_in;
    port.h_outflow = h_outflow;
    port.Xi_outflow = X_outflow[1:Medium.nXi];
    port.C_outflow = zeros(Medium.nC);

    annotation (Documentation(info="<html>
<p>Prescribed one-port mass-flow boundary with the same input sign convention
as <code>MassFlowSource_h</code>. It deliberately has no internal pressure,
temperature or thermodynamic state. This avoids invalid IF97 trial states when
a normally closed relief branch carries zero flow or extracts fluid from the
connected system.</p>
</html>"));
  end MassFlowBoundary_NoState;

  model PRHR_HeatSink
    "向初始低温 IRWST 排热的等效 PRHR 模型"
    parameter Integer nV(min=1)=1 "连接的热管段换热端口数量";
    parameter SI.ThermalConductance UA=2e5
      "PRHR 总等效导热能力";
    parameter SI.Temperature T_sink=322.04
      "IRWST 初始温度";
    Modelica.Blocks.Interfaces.RealInput opening(min=0, max=1)
      "PRHR 等效隔离阀开度"
      annotation (Placement(transformation(extent={{-20,-20},{20,20}},
        rotation=180,
        origin={120,0}), iconTransformation(extent={{-20,-20},{20,20}},
        rotation=180,
        origin={120,0})));

    TRANSFORM.HeatAndMassTransfer.Interfaces.HeatPort_State ports[nV]
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}}),
        iconTransformation(extent={{-110,-10},{-90,10}})));
    SI.HeatFlowRate Q_removed
      "从一回路冷却剂移除的热量为正";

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

  model SGTubeHeatTransfer_NoViscosity
    "不计算粘度的稳健 SG 一次侧换热模型"
    import Modelica.Units.SI;

    extends
      TRANSFORM.Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.PartialHeatTransfer_setQ_flows;

    parameter SI.CoefficientOfHeatTransfer alpha_nominal=3.7e4
      "单管名义流量下的一次侧换热系数";
    parameter SI.CoefficientOfHeatTransfer alpha_min=500
      "循环流量接近零时的残余换热系数";
    parameter SI.MassFlowRate m_flow_single_nominal=0.757
      "单根 SG 管代表的名义质量流量";
    parameter Real flowExponent(min=0)=0.8
      "湍流强迫对流流量指数";
    parameter SI.MassFlowRate m_flow_regularization=1e-4
      "反向流和零流量附近的正则化量";

  protected
    SI.MassFlowRate m_flow_abs_regularized[nHT];
    Real flowRatio[nHT];

  equation
    for i in 1:nHT loop
      // 降压过程中接近相态物性边界时，避免调用粘度计算。
      m_flows[i] = vs[i]*Medium.density(states[i])*crossAreas[i];
      m_flow_abs_regularized[i] =
        sqrt(m_flows[i]^2 + m_flow_regularization^2);
      flowRatio[i] = noEvent(min(
        1,
        m_flow_abs_regularized[i]/m_flow_single_nominal));
      Res[i] = 0;
      Prs[i] = 0;
      for j in 1:nSurfaces loop
        alphas[i, j] = alpha_min + (alpha_nominal - alpha_min)*
          flowRatio[i]^flowExponent;
        Nus[i, j] = 0;
      end for;
    end for;

    annotation (Documentation(info="<html>
<p>This AP1000-specific steam-generator primary-side model replaces the
Reynolds/Prandtl property correlation with a calibrated mass-flow power law.
It avoids calls to dynamic viscosity when a depressurization transient drives
the primary fluid close to phase-property limits.</p>
</html>"));
  end SGTubeHeatTransfer_NoViscosity;

  model CoreHeatTransfer_NoViscosity
    "使用名义粘度的单相两区堆芯换热模型"
    extends
      TRANSFORM.Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.PartialHeatTransfer_setQ_flows;

    parameter SI.DynamicViscosity mu_nominal=1.0e-4
      "用于 Reynolds 数和 Prandtl 数的一回路水名义粘度";

    SI.Density ds[nHT]=Medium.density(states);
    SI.ThermalConductivity lambdas[nHT]=Medium.thermalConductivity(states);
    SI.SpecificHeatCapacity cps[nHT]=Medium.specificHeatCapacityCp(states);

    input SI.NusseltNumber Nus_lam[nHT,nSurfaces]=
      {{4.36 for j in 1:nSurfaces} for i in 1:nHT};
    input SI.NusseltNumber Nus_turb[nHT,nSurfaces]=
      {{TRANSFORM.HeatAndMassTransfer.ClosureRelations.HeatTransfer.Functions.SinglePhase.InternalFlow.Nu_DittusBoelter(
        Res[i],
        Prs[i]) for j in 1:nSurfaces} for i in 1:nHT};
    input SI.Length L_char[nHT,nSurfaces]=
      transpose({dimensions for i in 1:nSurfaces});
    input SI.ThermalConductivity lambda[nHT,nSurfaces]=
      transpose({lambdas for i in 1:nSurfaces});

  equation
    m_flows = vs .* ds .* crossAreas;
    Res = ds .* dimensions .* abs(vs) ./ mu_nominal;
    Prs = TRANSFORM.Math.smoothMax_exponential(
      0,
      mu_nominal .* cps ./ lambdas,
      1e-8);

    for i in 1:nHT loop
      for j in 1:nSurfaces loop
        Nus[i, j] = TRANSFORM.Math.spliceTanh(
          Nus_turb[i, j],
          Nus_lam[i, j],
          Res[i] - Re_center,
          Re_width);
      end for;
    end for;
    alphas = Nus .* lambda ./ L_char;
    annotation (
      defaultComponentName="heatTransfer",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Rectangle(
          extent={{-100,100},{100,-100}},
          lineColor={28,108,200},
          fillColor={230,240,255},
          fillPattern=FillPattern.Solid,
          radius=12),
        Line(points={{-78,-58},{-52,58},{-24,-58},{4,58},{32,-58},{60,58},{82,-58}},
          color={238,46,47},
          thickness=2),
        Text(
          extent={{-90,92},{90,60}},
          textColor={0,0,0},
          textString="Core HT"),
        Text(
          extent={{-90,-62},{90,-90}},
          textColor={28,108,200},
          textString="mu_nom")}),
      Diagram(coordinateSystem(preserveAspectRatio=false)));
  end CoreHeatTransfer_NoViscosity;

  model TraceMassTransfer_NoViscosity
    "不调用 Reynolds/Schmidt 物性的理想示踪质量边界"

    extends
      TRANSFORM.Fluid.ClosureRelations.MassTransfer.Models.DistributedPipe_TraceMass_1D_MultiTransferSurface.PartialMassTransfer_setC(
                               final flagIdeal=1);

  equation
    for i in 1:nMT loop
      m_flows[i] = vs[i]*Medium.density(states[i])*crossAreas[i];
      Res[i] = 0;
      Scs[i, :] = zeros(nC);
      for j in 1:nSurfaces loop
        Cs_wall[i, j, :] = Cs_fluid[i, :];
        alphasM[i, j, :] = Modelica.Constants.inf*ones(nC);
        Shs[i, j, :] = Modelica.Constants.inf*ones(nC);
      end for;
    end for;

    annotation (Documentation(info="<html>
<p>The standard ideal trace-mass model evaluates viscosity even when trace
mass transfer is disabled. This equivalent boundary model removes those
unused Reynolds and Schmidt calculations for low-density SBLOCA states.</p>
</html>"));
  end TraceMassTransfer_NoViscosity;

  model AP1000_SBLOCA "核蒸汽供应系统"
    import TRANSFORM;
    extends BaseClasses.Partial_SubSystem_A(
      redeclare package Medium = Modelica.Media.Water.StandardWater,
      allowFlowReversal=system.allowFlowReversal,
      redeclare replaceable CS_SBLOCA_Stage2 CS,
      redeclare replaceable ED_Default ED,
      port_a_nominal(
        p=data.p_shellSide,
        h=Medium.specificEnthalpy_pT(port_a_nominal.p, data.T_inlet_shell),
        m_flow=data.m_flow_shellSide_total),
      port_b_nominal(p=data.p_shellSide, h=data.h_vsat),
      redeclare Data.Data_CMT data);
    package Medium_PHTS = Modelica.Media.Water.StandardWater
      "一回路冷却剂介质" annotation (Dialog(enable=false));
    parameter Real breakSmallWeight(min=0, max=1)=max(0, min(1,
        (0.1016 - data.D_break)/(0.1016 - 0.0508)))
      "2 inch 压力校准分支权重";
    parameter Real breakMediumWeight(min=0, max=1)=max(0, min(1,
        1 - abs(data.D_break - 0.1016)/0.0508))
      "以 4 inch 为中心的压力校准分支权重";
    parameter Real breakLargeWeight(min=0, max=1)=max(0, min(1,
        (data.D_break - 0.1016)/(0.1524 - 0.1016)))
      "6 inch 及以上破口工况权重";
    parameter SI.Pressure break_twophase_p_high_effective=
        breakSmallWeight*data.break_twophase_p_high_small +
        breakMediumWeight*data.break_twophase_p_high_medium +
        breakLargeWeight*data.break_twophase_p_high_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*
        data.break_twophase_p_high
      "随破口尺寸变化的两相支路开始混入压力";
    parameter SI.Pressure break_twophase_p_low_effective=
        breakSmallWeight*data.break_twophase_p_low_small +
        breakMediumWeight*data.break_twophase_p_low_medium +
        breakLargeWeight*data.break_twophase_p_low_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*
        data.break_twophase_p_low
      "随破口尺寸变化的两相支路完全启用压力";
    parameter SI.Time break_twophase_time_start_effective=
        breakSmallWeight*data.break_twophase_time_start_small +
        breakMediumWeight*data.break_twophase_time_start_medium +
        breakLargeWeight*data.break_twophase_time_start_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*0
      "随破口尺寸变化的后期两相支路时间门控开始时间";
    parameter SI.Time break_twophase_time_full_effective=
        breakSmallWeight*data.break_twophase_time_full_small +
        breakMediumWeight*data.break_twophase_time_full_medium +
        breakLargeWeight*data.break_twophase_time_full_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*0
      "随破口尺寸变化的后期两相支路时间门控完全开启时间";
    parameter SI.Time break_twophase_decay_start_effective=
        breakSmallWeight*data.break_twophase_decay_start_small +
        breakMediumWeight*data.break_twophase_decay_start_medium +
        breakLargeWeight*data.break_twophase_decay_start_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1e9
      "随破口尺寸变化的后期两相支路衰减开始时间";
    parameter SI.Time break_twophase_decay_full_effective=
        breakSmallWeight*data.break_twophase_decay_full_small +
        breakMediumWeight*data.break_twophase_decay_full_medium +
        breakLargeWeight*data.break_twophase_decay_full_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1e9
      "随破口尺寸变化的后期两相支路衰减完成时间";
    parameter Real break_twophase_decay_floor_effective(min=0, max=1)=
        breakSmallWeight*data.break_twophase_decay_floor_small +
        breakMediumWeight*data.break_twophase_decay_floor_medium +
        breakLargeWeight*data.break_twophase_decay_floor_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1
      "随破口尺寸变化的后期两相支路衰减后剩余比例";
    parameter Real break_flash_boost_effective(min=0)=
        breakSmallWeight*data.break_flash_boost_small +
        breakLargeWeight*data.break_flash_boost_large
      "随破口尺寸变化的早期闪蒸临时增强倍率";
    parameter SI.Time break_flash_boost_decay_start_effective=
        breakSmallWeight*data.break_flash_boost_decay_start_small +
        breakLargeWeight*data.break_flash_boost_decay_start_large +
        max(0, 1 - breakSmallWeight - breakLargeWeight)*1e9
      "随破口尺寸变化的早期闪蒸增强开始移除时间";
    parameter SI.Time break_flash_boost_decay_full_effective=
        breakSmallWeight*data.break_flash_boost_decay_full_small +
        breakLargeWeight*data.break_flash_boost_decay_full_large +
        max(0, 1 - breakSmallWeight - breakLargeWeight)*1e9
      "随破口尺寸变化的早期闪蒸增强完全移除时间";
      //=================调参诊断变量==============
    SI.Mass M_break_loss(start=0, fixed=true)
      "破口累计流失质量，单位 kg";

    //==========================引入 ANS-1971 +20% 衰变热模型========================

    parameter SI.Time t_decay_switch=2
      "停堆后从 TRACE 衰变热切换到 ANS 衰变热的过渡时间";

    Modelica.Blocks.Sources.RealExpression t_after_trip_ANS(y=if CS.tripSignal
           then max(0, time - CS.t_trip_actual) else 0)
      "ANS-1971 衰变热表使用的停堆后时间";

    Modelica.Blocks.Tables.CombiTable1Ds ANS1971_plus20_table(
      tableOnFile=true,
      tableName="ANS1971plus20",
      fileName="D:/TRANSFORM_Codex/ANS1971_decay_heat_plus20.txt",
      columns={2},
      smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
      extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint)
      "ANS-1971 +20% 衰变热份额";

    Modelica.Blocks.Sources.RealExpression alpha_ANS_decayHeat(y=if not CS.tripSignal
           then 0 else min(1, max(0, (time - CS.t_trip_actual)/t_decay_switch)))
      "停堆前为 0，使用 TRACE 衰变热；停堆后逐渐到 1，切换到 ANS-1971 +20% 衰变热";

    Modelica.Blocks.Sources.RealExpression Q_decay_ANS1971_plus20(y=data.Q_total_th
          *ANS1971_plus20_table.y[1]) "ANS-1971 +20% 衰变热功率，单位 W";


    TRANSFORM.Nuclear.CoreSubchannels.Regions_3 coreSubchannel(
      redeclare package Medium = Medium_PHTS,
      redeclare package Material_1 = Media.Solids.UO2,
      redeclare package Material_2 = Media.Solids.Helium,
      redeclare package Material_3 = Media.Solids.ZrNb_E125,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (use_mu_nominal=true),
      specifyPower=false,
      kineticDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      precursorDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      decayheatDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      fissionProductDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      exposeState_b=true,
      nParallel=data.nAssembly,
      redeclare model Geometry =
          Nuclear.ClosureRelations.Geometry.Models.CoreSubchannels.Assembly (
          nPins=data.nRodFuel_assembly,
          nPins_nonFuel=data.nRodNonFuel_assembly,
          width_FtoF_inner=data.sizeAssembly*data.pitch_fuelRod,
          length=data.length_fuel,
          angle=1.5707963267949,
          rs_outer={data.r_pellet_fuelRod,data.r_pellet_fuelRod + data.th_gap_fuelRod,
              data.r_outer_fuelRod}),
      Ts_start_1(displayUnit="K"),
      Ts_start_2(displayUnit="K"),
      Ts_start_3(displayUnit="K"),
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      Ts_start(displayUnit="K"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K") = data.T_core_outlet_nominal,
      m_flow_a_start=data.m_flow_nominal,
      Q_nominal=data.Q_total_th*(1 - breakLargeWeight*(1 - data.k_core_power_large)),
      redeclare model HeatTransfer =
           CoreHeatTransfer_NoViscosity,
      T_start_1=data.T_core_avg + 400,
      T_start_2=data.T_core_avg + 130,
      T_start_3=data.T_core_avg + 30,
      redeclare record Data_DH =
          TRANSFORM.Nuclear.ReactorKinetics.Data.DecayHeat.decayHeat_11_TRACEdefault,
      redeclare record Data_FP =
          TRANSFORM.Nuclear.ReactorKinetics.Data.FissionProducts.fissionProducts_TeIXe_U235,
      SigmaF_start=1,
      rho_input=CR_reactivity.y,
      alpha_ANS_decayHeat=alpha_ANS_decayHeat.y,
      Q_decay_ANS_input=Q_decay_ANS1971_plus20.y,
      Teffref_fuel=data.T_ref_fuel,
      Teffref_coolant=data.T_ref_coolant,
      toggle_ReactivityFP=false)
                             annotation (Placement(transformation(
          extent={{-7,-6},{7,6}},
          rotation=90,
          origin={-126,-68})));
    Fluid.Volumes.SimpleVolume    core_outletPlenum(
      redeclare package Medium = Medium_PHTS,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.Cylinder (
          length=data.length_outlet_plenum,
          crossArea=data.crossArea_outlet_plenum,
          angle=1.5707963267949),
      p_start=data.p_nominal,
      T_start=data.T_core_outlet_nominal)    annotation (Placement(transformation(
          extent={{10,-10},{-10,10}},
          rotation=-90,
          origin={-126,-22})));
    Fluid.Pipes.GenericPipe_MultiTransferSurface
                            DownComer(
      redeclare package Medium = Medium_PHTS,
      energyDynamics=system.energyDynamics,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      momentumDynamics=system.momentumDynamics,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_nominal,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          crossArea=data.crossArea_downcomer,
          length=data.length_downcomer,
          perimeter=data.perimeter_downcomer,
          angle=-1.5707963267949))           annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=-90,
          origin={-102,-110})));
    Fluid.FittingsAndResistances.TeeJunctionVolume
                                              PressurizerHeader(
      redeclare package Medium = Medium_PHTS,
      V=1,
      p_start(displayUnit="Pa") = data.p_nominal,
      T_start(displayUnit="K") = data.T_core_outlet_nominal)
      annotation (Placement(transformation(extent={{-74,-6},{-66,2}})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreOutlet(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          origin={-126,-46.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=90)));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreInlet(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          extent={{-5.5,-5},{5.5,5}},
          rotation=90,
          origin={-126,-88.5})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_toHeader(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=180,
          origin={-88,-2})));
    // 稳压器喷淋系统保留物理占位，但在 SBLOCA 调试中强制关闭。
    // 关闭阀阻止喷淋源参与后期非线性
    // 压力/焓迭代，同时在图中保留清晰的喷淋系统占位。
    inner Fluid.System   system(
      m_flow_start=4712,
      p_start(displayUnit="MPa") = data.p_nominal,
      energyDynamics=Modelica.Fluid.Types.Dynamics.DynamicFreeInitial,
      T_start=565.15)
      annotation (Placement(transformation(extent={{104,108},{124,128}})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_SGtubeOutlet(
        redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          origin={52,-38.5},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_SGtubeInlet(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          origin={29.25,-77.25},
          extent={{4.75,-4.75},{-4.75,4.75}},
          rotation=0)));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_SGshellInlet(
        redeclare package Medium = Medium, R=1*p_units/data.m_flow_shellSide_total)
      annotation (Placement(transformation(
          origin={36,-24.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=0)));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_SGshellOutlet(
        redeclare package Medium = Medium, R=1*p_units/data.m_flow_shellSide_total)
      annotation (Placement(transformation(
          origin={18,-21.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=90)));
    Fluid.Volumes.SimpleVolume    SG_InletPlenum(
      redeclare package Medium = Medium_PHTS,
      p_start=data.p_nominal,
      T_start=data.T_core_outlet_nominal,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=1))
                                             annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=0,
          origin={14,-77.25})));
    Fluid.Volumes.SimpleVolume    SG_OutletPlenum(
      redeclare package Medium = Medium_PHTS,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=1))
                                             annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=-90,
          origin={62,-78})));
    Fluid.Volumes.MixingVolume downcomer_SG(
      redeclare package Medium = Medium,
      energyDynamics=system.energyDynamics,
      p_start=data.p_shellSide,
      T_start=data.T_inlet_shell,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=
              data.volume_SG_downcomer),
      nPorts_a=1,
      nPorts_b=1) annotation (Placement(transformation(
          extent={{6,6},{-6,-6}},
          rotation=180,
          origin={50,-24.5})));
    Fluid.Sensors.Temperature          T_Core_Inlet(redeclare package Medium =
          Modelica.Media.Water.StandardWater)
      annotation (Placement(transformation(extent={{-134,-86},{-142,-94}})));
    Fluid.Sensors.Temperature          T_Core_Outlet(redeclare package Medium =
          Modelica.Media.Water.StandardWater)
      annotation (Placement(transformation(extent={{-134,-50},{-142,-42}})));
    BaseClasses.RealExpression_NoName RCS_pressurizer(
      y=coldleg.port_a.p)
      "一回路压力"
      annotation (Placement(transformation(extent={{-132,120},{-102,140}})));
    Fluid.Volumes.SimpleVolume core_inletPlenum(
      redeclare package Medium = Medium_PHTS,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.Cylinder (
          length=data.length_inlet_plenum,
          crossArea=data.crossArea_inlet_plenum,
          angle=1.5707963267949),
      p_start(displayUnit="Pa") = data.p_nominal,
      T_start(displayUnit="K") = data.T_core_inlet_nominal) annotation (Placement(
          transformation(
          extent={{-8,8},{8,-8}},
          rotation=90,
          origin={-126,-106})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_fromHeader(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=180,
          origin={-44,-2})));
    HeatExchangers.GenericDistributed_HX    steamGenerator(
      redeclare package Material_tubeWall = Media.Solids.Inconel690,
      energyDynamics={system.energyDynamics,system.energyDynamics,system.energyDynamics},
      exposeState_b_shell=true,
      exposeState_b_tube=true,
      redeclare package Medium_shell = Medium,
      redeclare package Medium_tube = Medium_PHTS,
        redeclare model HeatTransfer_shell =
          Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.Alphas_TwoPhase_3Region,
        redeclare model HeatTransfer_tube =
            SGTubeHeatTransfer_NoViscosity (
              alpha_nominal=data.alpha_SGtube_nominal,
              alpha_min=data.alpha_SGtube_min*(1 + breakLargeWeight*(data.k_SGtube_alpha_min_large - 1)),
              m_flow_single_nominal=data.m_flow_SGtube_single_nominal,
              flowExponent=data.SGtube_flowExponent),
      redeclare model FlowModel_tube =
          Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (  use_mu_nominal=true),
        tube(redeclare model TraceMassTransfer =
            TraceMassTransfer_NoViscosity),
        p_a_start_shell(displayUnit="bar") = data.p_shellSide,
      p_b_start_shell(displayUnit="bar"),
      Ts_start_shell(displayUnit="K"),
      T_a_start_shell(displayUnit="K"),
      T_b_start_shell(displayUnit="K"),
      use_Ts_start_shell=false,
      p_a_start_tube(displayUnit="Pa") = data.p_nominal,
      p_b_start_tube(displayUnit="Pa"),
      T_a_start_tube=data.T_core_outlet_nominal,
      T_b_start_tube=data.T_core_inlet_nominal,
      m_flow_a_start_tube=data.m_flow_nominal,
      nParallel=data.nSG,
      m_flow_a_start_shell=data.m_flow_shellSide_total,
      h_b_start_shell=data.h_vsat - 1e5,
      h_a_start_shell=data.h_inlet_shell,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.HeatExchanger.ShellAndTubeHX
          (
          nV=20,
          nR=3,
          D_o_shell=data.diameter_inner_lowerShell,
          length_shell=data.length_lowerShell,
          nTubes=data.nTubes,
          dimension_tube=data.diameter_inner_SGtube,
          length_tube=data.length_SGtube,
          th_wall=data.th_SGtube))                    annotation (Placement(
          transformation(
          extent={{13,11},{-13,-11}},
          rotation=-90,
          origin={34,-51})));

    Blocks.RealExpression CR_reactivity
      annotation (Placement(transformation(extent={{62,106},{88,124}})));
    BaseClasses.RealExpression_NoName Q_total(y=coreSubchannel.kinetics.Q_total)
      "堆芯总热功率"
      annotation (Placement(transformation(extent={{-132,108},{-88,128}})));
    // 三根完整冷管段保留为一个等效并联支路。
    // 为了结果文件兼容性，保留历史组件名 "coldleg"；
    // 现在它只代表三根完整冷管段组。
    Fluid.Pipes.GenericPipe_MultiTransferSurface coldleg(
      nParallel=data.nParallel_coldleg_intact,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_coldleg_intact_start,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      exposeState_b=true,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2)) annotation (Placement(transformation(
          extent={{8,8},{-8,-8}},
          rotation=0,
          origin={-16,-90})));
    // 包含破口的一根物理冷管段。
    Fluid.Pipes.GenericPipe_MultiTransferSurface coldlegBroken(
      nParallel=data.nParallel_coldleg_broken,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_coldleg_broken_start,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      exposeState_b=true,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2)) annotation (Placement(transformation(
          extent={{6,6},{-6,-6}},
          rotation=0,
          origin={-8,-106})));
    Fluid.Pipes.GenericPipe_MultiTransferSurface hotLeg(
      nParallel=data.nParallel_hotleg,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      use_HeatTransfer=true,
      exposeState_b=true,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_hotleg,
          length=data.length_hotleg,
          nV=2),
      T_a_start(displayUnit="K") = data.T_core_outlet_nominal)
                 annotation (Placement(transformation(
          extent={{-6,-6},{6,6}},
          rotation=0,
          origin={-20,-2})));
    PRHR_HeatSink PRHR(
      nV=hotLeg.geometry.nV,
      UA=data.UA_PRHR,
      T_sink=data.T_IRWST_start)
      "一阶段等效 PRHR 余热排出"
      annotation (Placement(transformation(extent={{-7.33339,-10},{14.6666,10}},
        origin={-2.66661,28})));
    Fluid.FittingsAndResistances.TeeJunctionVolume coldLegSplit(
      redeclare package Medium = Medium_PHTS,
      V=0.05,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal)
      "四台等效主泵出口到各冷管段前的小型物理分流容积" annotation (Placement(transformation(
      extent={{6,-6},{-6,6}},
      rotation=0,
      origin={22,-106})));
    Fluid.FittingsAndResistances.TeeJunctionVolume coldLegMerge(
      redeclare package Medium = Medium_PHTS,
      V=0.05,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal,
      showName=true)
      "破口冷管段和完整冷管段重新汇合的小型物理容积"  annotation (Placement(transformation(
      extent={{-6,6},{6,-6}},
      rotation=-90,
      origin={-38,-96})));
    Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegBroken(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=data.R_coldleg_broken)
      "单根破口冷管段的流量平衡阻力"
      annotation (Placement(transformation(
          origin={6,-106},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegIntact(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=data.R_coldleg_intact)
      "三根完整冷管段等效支路的流量平衡阻力"
      annotation (Placement(transformation(
          origin={6,-90},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_hotLeg(redeclare
        package Medium =
                 Medium_PHTS,
      showName=false,         R=1*p_units/data.m_flow_nominal) annotation (
        Placement(transformation(
          origin={-6,-2},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));

  protected
    final parameter SI.Pressure p_units = 1;
      //============================CMT=======================================
      // ===== CMT  =====

    // CMT 压力边界逻辑
    // CMT.p_surface 随稳压器压力变化，ADS 后由阀门开度控制注入能力
    // coldBreak_Junction 使用 IF97 水物性
    // CMT
  public
    Fluid.FittingsAndResistances.TeeJunctionVolume Mix_INJ_Junction(
      redeclare package Medium = Medium_PHTS,
      V=5,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal) annotation (Placement(transformation(
          extent={{4,-4},{-4,4}},
          rotation=0,
          origin={-80,-96})));

    // CMT
    //
    // ExpansionTank_1Port 的 p_surface 用来表示 CMT 顶部压力边界
    //
    //   port.p = p_surface + rho*g*level + rho*g*dheight
    // level_start=data.length_CMT 表示 CMT 初始满水位
    // dheight 原计划表示 CMT 到注入点的等效高差
    TRANSFORM.Fluid.Volumes.ExpansionTank_1Port CMT(
      redeclare package Medium = Medium_PHTS,
      A=data.nCMT_equiv*data.crossArea_CMT,
      V0=0,
      p_start=data.p_nominal,
      p_surface=noEvent(min(data.p_nominal, max(1e5, RCS_pressurizer.y))),
      level_start=data.length_CMT,
      T_start=data.T_CMT_start,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      use_fixed_h=true,
      dheight=15)
      annotation (Placement(transformation(
          extent={{-6,-6},{6,6}},
          rotation=0,
          origin={-96,-32})));
    BaseClasses.RealExpression_NoName CMT_Level(y=CMT.level) "CMT 液位"
      annotation (Placement(transformation(extent={{-148,78},{-118,98}})));
    BaseClasses.RealExpression_NoName CMT_MassFraction(
      y=noEvent(max(0, min(1, CMT.m/data.CMT_m_initial))))
      "用于 ADS 触发的稳健 CMT 库存信号"
      annotation (Placement(transformation(extent={{-148,66},{-118,86}})));
    BaseClasses.RealExpression_NoName ACC_MassFraction(
      y=ACC.massFraction)
      "有限库存安注箱剩余水质量比例"
      annotation (Placement(transformation(extent={{-148,54},{-118,74}})));

    //
    TRANSFORM.Fluid.Valves.ValveIncompressible CMT_INJ_Valve(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      showName=false,
      checkValve=true,
      dp_nominal=data.dp_CMT_nominal,
      m_flow_nominal=data.m_flow_CMT_nominal,
      rho_nominal=Medium_PHTS.density(data.CMT_state_start)) annotation (Placement(transformation(
          extent={{4,-4},{-4,4}},
          rotation=90,
          origin={-96,-54})));

    //
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_CMT_INJ(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=data.R_CMT_injection)
      annotation (Placement(transformation(
          extent={{4,-4},{-4,4}},
          rotation=90,
          origin={-96,-68})));

    // ============================
    // ACC 有限库存注入模型
    // ============================
    // 论文中的两个安注箱用一个等效组件表示。
    // 水库存有限，氮气压力按多变过程变化。

    // CMT、ACC 和 IRWST 共用一个安全注入连接点。
    // ports_b[1]：CMT 注入支路
    // ports_b[2]：ACC 注入支路
    // ports_b[3]：IRWST 重力注入支路
    // port_a    ：连接到原 CMT_INJ_Junction 的公共注入点
    TRANSFORM.Fluid.FittingsAndResistances.MultiPort SI_MultiPort(
      redeclare package Medium = Medium_PHTS, nPorts_b=3)
      annotation (Placement(transformation(
          extent={{-4,-8},{4,8}},
          rotation=90,
          origin={-80,-82})));

    Accumulator_Nitrogen ACC(
      redeclare package Medium = Medium_PHTS,
      nTanks=data.nACC_equiv,
      V_total_single=data.V_ACC_total_single,
      V_water_start_single=data.V_ACC_water_start_single,
      p_gas_start=data.p_ACC_start,
      T_water_start=data.T_ACC_start,
      n_polytropic=data.n_ACC_polytropic,
      dheight=data.dheight_ACC)
      annotation (Placement(transformation(
          extent={{-6,-6},{6,6}},
          rotation=0,
          origin={-80,-30})));

    TRANSFORM.Fluid.Valves.ValveIncompressible ACC_Valve(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      showName=false,
      checkValve=true,
      dp_nominal=data.dp_ACC_nominal,
      m_flow_nominal=data.m_flow_ACC_nominal,
      rho_nominal=ACC.rho_start)
      annotation (Placement(transformation(
          extent={{-4,4},{4,-4}},
          rotation=-90,
          origin={-80,-54})));

    TRANSFORM.Fluid.Volumes.ExpansionTank_1Port IRWST(
      redeclare package Medium = Medium_PHTS,
      A=data.A_IRWST,
      V0=0,
      p_start=data.p_IRWST_surface,
      p_surface=data.p_IRWST_surface,
      level_start=data.level_IRWST_start,
      T_start=data.T_IRWST_start,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      use_fixed_h=true,
      allowFlowReversal=false,
      dheight=data.dheight_IRWST)
      "带重力压头的有限库存常压 IRWST"
      annotation (Placement(transformation(
          extent={{-6,-6},{6,6}},
          rotation=0,
          origin={-66,-32})));

    TRANSFORM.Fluid.Valves.ValveIncompressible IRWST_Valve(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      checkValve=true,
      dp_nominal=data.dp_IRWST_nominal,
      m_flow_nominal=data.m_flow_IRWST_nominal,
      rho_nominal=Medium_PHTS.density(
        Medium_PHTS.setState_pT(
          data.p_IRWST_surface,
          data.T_IRWST_start)))
      "等效并联的 IRWST 隔离阀和止回阀通道"
      annotation (Placement(transformation(
          extent={{-4,4},{4,-4}},
          rotation=-90,
          origin={-66,-54})));

  //=============================ADS4==================================
    TRANSFORM.Fluid.Valves.ValveVaporizing ADS4_Valve(
      redeclare package Medium = Medium_PHTS,
      CvData=Modelica.Fluid.Types.CvTypes.Av,
      Av=data.Av_ADS4,
      allowFlowReversal=false,
      checkValve=true,
      dp_nominal=data.dp_ADS4_nominal,
      m_flow_nominal=data.m_flow_ADS4_nominal,
      filteredOpening=true,
      riseTime=data.ADS4_riseTime + breakLargeWeight*(data.ADS4_riseTime_large -
          data.ADS4_riseTime),
      leakageOpening=data.ADS4_leakageOpening + breakLargeWeight*(data.ADS4_leakageOpening_large
           - data.ADS4_leakageOpening)) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={-30,48})));

    Modelica.Fluid.Sources.Boundary_pT containment_ADS_sink(
      redeclare package Medium = Medium_PHTS,
      p=101325,
      T=data.T_CMT_start,
      nPorts=1)
      annotation (Placement(transformation(
          extent={{6,-6},{-6,6}},
          rotation=90,
          origin={-30,80})));

    // CMT  actuatorBus.CMT_INJ_opening PBL
    Fluid.FittingsAndResistances.SpecifiedResistance res_downcomer(redeclare
        package Medium = Medium_PHTS,
      showName=false,                 R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          origin={-56,-96.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.Sensors.MassFlowRate FW_massFlowRate(redeclare package Medium =
          Medium) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={88,-6})));
    Fluid.Volumes.BoilerDrum drum(
      redeclare package Medium = Medium,
      p_vapor_start=data.p_shellSide,
      cp_wall=600,
      Twall_start=data.sat.Tsat,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.TwoVolume_withLevel.Cylinder
          (
          length=data.length_upperShell,
          th_wall=data.th_shell,
          r_inner=data.r_outer_upperShell_eff),
      d_wall=7000)
      annotation (Placement(transformation(extent={{26,-10},{52,18}})));
    Fluid.FittingsAndResistances.SpecifiedResistance           res_SGshellOutlet1(
        redeclare package Medium = Medium, R=1*p_units/data.m_flow_shellSide_total)
      annotation (Placement(transformation(
          origin={80,14.5},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));
    Fluid.Sensors.MassFlowRate Steam_massFlowRate(redeclare package Medium =
          Medium)
      annotation (Placement(transformation(extent={{96,8},{108,20}})));
    TRANSFORM.Fluid.Valves.ValveLinear MSIV_Valve(
      redeclare package Medium = Medium,
      dp_nominal=1e3,
      m_flow_nominal=data.m_flow_shellSide_total)
      "主蒸汽隔离阀：S 信号后切断二次侧蒸汽出口，避免给水已关而蒸汽边界仍持续抽空汽包"
      annotation (Placement(transformation(extent={{132,8},{144,20}})));
    Fluid.Volumes.SimpleVolume mainSteamHeader(
      redeclare package Medium = Medium,
      p_start=data.p_shellSide,
      use_T_start=false,
      h_start=data.h_vsat,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=
            data.V_mainSteamHeader))
      "主蒸汽隔离阀上游的等效蒸汽容积：保留 SG 侧蒸汽缓冲，减少事故后固定压力外边界硬抽汽"
      annotation (Placement(transformation(extent={{112,8},{124,20}})));
    Fluid.Machines.Pump_SimpleMassFlow SG_pump(
      redeclare package Medium = Medium,
      m_flow_nominal=data.m_flow_shellSide_total,
      use_input=true) annotation (Placement(transformation(
          extent={{8,8},{-8,-8}},
          rotation=90,
          origin={66,-16})));
    TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow FW_pump(
      redeclare package Medium = Medium,
      use_input=true,
      m_flow_nominal=data.m_flow_shellSide_total) annotation (Placement(
          transformation(
          extent={{-10,10},{10,-10}},
          rotation=90,
          origin={88,-26})));
    TRANSFORM.Fluid.Machines.Pump_nParallel RCP_pump(
      redeclare package Medium = Medium_PHTS,
      use_input=true,
      m_flow_single_nominal=data.m_flow_single_nominal,
      nParallel=data.nParallel_pump)
      annotation (Placement(transformation(extent={{56,-116},{36,-96}})));
    Modelica.Blocks.Routing.RealPassThrough RCP_flow_command
      "从 expandable actuatorBus 读取 RCP 请求流量";
    BaseClasses.RealExpression_NoName RCP_flow_suction_limited(
      y=max(
        RCP_flow_command.y,
        data.RCP_suction_flow_floor_frac*data.m_flow_single_nominal)*noEvent(min(
        1,
        max(
          0,
          (SG_OutletPlenum.medium.p - data.p_RCP_suction_min)/
          data.dp_RCP_suction_band))))
      "当吸入口压力接近真空时平滑抑制给定 RCP 流量"  annotation (Placement(transformation(
      extent={{22,-9},{-22,9}},
      rotation=0,
      origin={134,-89})));
    // ============================
    // 冷管段小破口模型
    // ============================

    Fluid.FittingsAndResistances.TeeJunctionVolume coldBreak_Junction(
      redeclare package Medium = Medium_PHTS,
      V=5,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal)
      annotation (Placement(transformation(extent={{4,4},{-4,-4}},
          rotation=0,
          origin={-28,-106})));

    // 第一版物理破口模型：
    //   m_flow 约等于 Cd*A_break*sqrt(2*rho*dpEff)
    // 当缩流断面闪蒸导致
    // 临界排放时，ValveVaporizing 会限制 dpEff；它适合初始过冷液体和
    // 闪蒸阶段。破口入口本身出现明显汽相后，仍需要专门的
    // 两相临界流关联式。
    // 混合并联支路保留早期闪蒸模型，同时避免
    // 入口接近饱和后破口流量不真实地塌陷。
    //

    BaseClasses.RealExpression_NoName T_sat_hotLeg(y=
          Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - 273.15)
      annotation (Placement(transformation(extent={{-204,64},{-176,80}})));

    BaseClasses.RealExpression_NoName subcool_hotLeg(y=
          Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - hotLeg.mediums[
          1].T)
      annotation (Placement(transformation(extent={{-204,48},{-176,64}})));
    BaseClasses.RealExpression_NoName coldLegBrokenFlowUpstream(
      y=coldlegBroken.port_a.m_flow)
      "进入单根破口冷管段的流量"
      annotation (Placement(transformation(extent={{-205,-108},{-175,-92}})));
    BaseClasses.RealExpression_NoName coldLegBrokenFlowToDowncomer(
      y=-coldBreak_Junction.port_2.m_flow)
      "破口排放后继续流向下降段的破口冷管段剩余流量"
      annotation (Placement(transformation(extent={{-205,-130},{-175,-114}})));
    BaseClasses.RealExpression_NoName T_sat_breakInlet(
      y=Medium_PHTS.saturationTemperature(coldBreak_Junction.medium.p) - 273.15)
      annotation (Placement(transformation(extent={{-204,34},{-176,50}})));
    BaseClasses.RealExpression_NoName subcool_breakInlet(
      y=Medium_PHTS.saturationTemperature(coldBreak_Junction.medium.p) -
        coldBreak_Junction.medium.T)
      annotation (Placement(transformation(extent={{-204,18},{-176,34}})));
    BaseClasses.RealExpression_NoName breakFlashWeightSubcool(
      y=noEvent(max(0, min(1,
        (subcool_breakInlet.y - data.break_subcool_low)/
        max(1e-3, data.break_subcool_high - data.break_subcool_low)))))
      annotation (Placement(transformation(extent={{-204,-12},{-176,4}})));
    BaseClasses.RealExpression_NoName breakTwoPhasePressureEnable(
      y=noEvent(max(0, min(1,
        (break_twophase_p_high_effective - RCS_pressurizer.y)/
        max(1.0, break_twophase_p_high_effective - break_twophase_p_low_effective)))))
      annotation (Placement(transformation(extent={{-204,-24},{-176,-8}})));
    BaseClasses.RealExpression_NoName breakTwoPhaseTimeEnable(
      y=noEvent(if break_twophase_time_full_effective <=
          break_twophase_time_start_effective then 1 else max(0, min(1,
          (time - break_twophase_time_start_effective)/max(1.0,
          break_twophase_time_full_effective -
          break_twophase_time_start_effective)))))
      annotation (Placement(transformation(extent={{-204,-34},{-176,-18}})));
    BaseClasses.RealExpression_NoName breakTwoPhaseLateTaper(
      y=noEvent(if time <= break_twophase_decay_start_effective then 1 else
          break_twophase_decay_floor_effective + (1 - break_twophase_decay_floor_effective)*
          max(0, min(1, 1 - (time - break_twophase_decay_start_effective)/
          max(1.0, break_twophase_decay_full_effective -
          break_twophase_decay_start_effective)))))
      annotation (Placement(transformation(extent={{-204,-56},{-176,-40}})));
    BaseClasses.RealExpression_NoName breakTwoPhaseWeight(
      y=(1 - breakFlashWeightSubcool.y)*breakTwoPhasePressureEnable.y*
        breakTwoPhaseTimeEnable.y*breakTwoPhaseLateTaper.y)
      annotation (Placement(transformation(extent={{-138,-160},{-110,-144}})));
    BaseClasses.RealExpression_NoName breakTwoPhaseLateBoostWeight(
      y=noEvent((if (breakSmallWeight > 0.5 and data.use_break_twophase_late_boost_small)
          or (breakLargeWeight > 0.5 and data.use_break_twophase_late_boost_large) then
          1 else 0)*
          breakTwoPhasePressureEnable.y*max(0, min(1,
          (time - (breakSmallWeight*data.break_twophase_late_boost_start_small +
          breakLargeWeight*data.break_twophase_late_boost_start_large))/max(1.0,
          (breakSmallWeight*data.break_twophase_late_boost_full_small +
          breakLargeWeight*data.break_twophase_late_boost_full_large) -
          (breakSmallWeight*data.break_twophase_late_boost_start_small +
          breakLargeWeight*data.break_twophase_late_boost_start_large))))*
          (if time <= (breakSmallWeight*data.break_twophase_late_boost_decay_start_small +
          breakLargeWeight*data.break_twophase_late_boost_decay_start_large) then 1 else
          (breakSmallWeight*data.break_twophase_late_boost_decay_floor_small +
          breakLargeWeight*data.break_twophase_late_boost_decay_floor_large) +
          (1 - (breakSmallWeight*data.break_twophase_late_boost_decay_floor_small +
          breakLargeWeight*data.break_twophase_late_boost_decay_floor_large))*max(0, min(1,
          1 - (time - (breakSmallWeight*data.break_twophase_late_boost_decay_start_small +
          breakLargeWeight*data.break_twophase_late_boost_decay_start_large))/max(1.0,
          (breakSmallWeight*data.break_twophase_late_boost_decay_full_small +
          breakLargeWeight*data.break_twophase_late_boost_decay_full_large) -
          (breakSmallWeight*data.break_twophase_late_boost_decay_start_small +
          breakLargeWeight*data.break_twophase_late_boost_decay_start_large)))))))
      annotation (Placement(transformation(extent={{-138,-170},{-110,-154}})));
    BaseClasses.RealExpression_NoName breakFlashLargeBoost(
      y=noEvent(1 + break_flash_boost_effective*max(0, min(1,
          1 - (time - break_flash_boost_decay_start_effective)/
          max(1.0, break_flash_boost_decay_full_effective -
          break_flash_boost_decay_start_effective)))))
      annotation (Placement(transformation(extent={{-138,-150},{-110,-134}})));
    BaseClasses.RealExpression_NoName coldLegIntactFlowTotal(
      y=coldleg.port_a.m_flow)
      "三根完整冷管段的总流量"
      annotation (Placement(transformation(extent={{-205,-78},{-175,-62}})));
    BaseClasses.RealExpression_NoName coldLegPerLegFlowDifference(
      y=coldleg.port_a.m_flow/data.nParallel_coldleg_intact +
        coldBreak_Junction.port_2.m_flow/data.nParallel_coldleg_broken)
      "单根完整冷管段流量减去破口冷管段下游流量"
      annotation (Placement(transformation(extent={{-205,-90},{-175,-74}})));
    TRANSFORM.Fluid.Valves.ValveLinear pzrLiquidSurgeValve(
        redeclare package Medium = Medium_PHTS,
        allowFlowReversal=true,
      showName=false,
      dp_nominal=2e6,
        m_flow_nominal=30) annotation (Placement(
          transformation(
          extent={{5,-5},{-5,5}},
          rotation=90,
          origin={-70,19})));
    TRANSFORM.Fluid.Volumes.Pressurizer_withWall
                                   pressurizer(
      cp_wall=600,
      redeclare package Medium = Medium_PHTS,
      redeclare model BulkEvaporation =
          TRANSFORM.Fluid.Volumes.BaseClasses.BaseDrum.Evaporation.ConstantTimeDelay
          (tau=15),
      redeclare model BulkCondensation =
          TRANSFORM.Fluid.Volumes.BaseClasses.BaseDrum.Condensation.ConstantTimeDelay
          (tau=15),
      redeclare model MassTransfer_VL =
          TRANSFORM.Fluid.Volumes.BaseClasses.BaseDrum.PhaseInterface.ConstantMassTransportCoefficient
          (alphaD0=0.001),
      redeclare model HeatTransfer_VL =
          TRANSFORM.Fluid.Volumes.BaseClasses.BaseDrum.PhaseInterface.ConstantHeatTransferCoefficient
          (alpha0=100),
      redeclare model HeatTransfer_WL =
          TRANSFORM.Fluid.Volumes.BaseClasses.BaseDrum.HeatTransfer.ConstantHeatTransferCoefficient,
      redeclare model HeatTransfer_WV =
          TRANSFORM.Fluid.Volumes.BaseClasses.BaseDrum.HeatTransfer.ConstantHeatTransferCoefficient,
      redeclare model DrumType =
          TRANSFORM.Fluid.Volumes.BaseClasses.BaseDrum.DrumTypes.SimpleCylinder
          ( r_1=0.5*data.dimension_pzr, h_1=data.length_pzr),
      V_wall=Modelica.Constants.pi*((0.5*data.dimension_pzr + data.th_pzr)^2 - (0.5
          *data.dimension_pzr)^2)*data.length_pzr,
      rho_wall=7000,
      Vfrac_liquid_start=data.Vfrac_liquid_pzr,
      p_start(displayUnit="Pa") = data.p_nominal)
      annotation (Placement(transformation(extent={{-82,36},{-70,50}})));

    TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.Temperature
                                                            Temp_walLiquid(T=data.T_core_avg)
      annotation (Placement(transformation(extent={{-48,39},{-56,47}})));
    TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.HeatFlow
                                                         liquidHeater(use_port=true)
                annotation (Placement(transformation(extent={{-96,32},{-90,38}})));
    Modelica.Blocks.Sources.Constant vaporHeaterSource(k=0)
      annotation (Placement(transformation(extent={{-108,42},{-99,51}})));
    TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.HeatFlow
                                                         vaporHeater(use_port=true)
                annotation (Placement(transformation(extent={{-96,44},{-90,50}})));
    Modelica.Fluid.Sources.MassFlowSource_h spray(
      h=400e3,
      m_flow=0,
      redeclare package Medium = Medium_PHTS,
      use_m_flow_in=false,
      nPorts=1)
      annotation (Placement(transformation(extent={{-4,-4},{4,4}},
          rotation=-90,
          origin={-84,80})));
    TRANSFORM.Fluid.Valves.ValveLinear PZR_sprayBlockValve(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      dp_nominal=100000,
      m_flow_nominal=1e-3)
      "用于数值关闭稳压器喷淋管线的隔离阀"
      annotation (Placement(transformation(
          extent={{-4,4},{4,-4}},
          rotation=-90,
          origin={-84,63})));
    Modelica.Blocks.Sources.Constant PZR_spray_closed(k=1e-6)
      "近零开度指令：保持稳压器喷淋阀数值关闭，同时避免奇异的零开度"
      annotation (Placement(transformation(extent={{-104,59},{-96,68}})));
    TRANSFORM.Fluid.Valves.ValveVaporizing ADS123_Valve(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      CvData=Modelica.Fluid.Types.CvTypes.Av,
      Av=data.Av_ADS123,
      allowFlowReversal=false,
      checkValve=true,
      dp_nominal=data.dp_ADS123_nominal,
      m_flow_nominal=data.m_flow_ADS123_valve_nominal,
      filteredOpening=true,
      riseTime=10,
      leakageOpening=1e-5)
      annotation (Placement(transformation(extent={{4,-4},{-4,4}},
          rotation=-90,
          origin={-70,64})));
    Modelica.Fluid.Sources.Boundary_pT IRWST_ADS_sink(
      redeclare package Medium = Medium_PHTS,
      p=data.p_IRWST_surface,
      T=data.T_IRWST_start,
      nPorts=1)
      "ADS-1/2/3 排放的低压接收边界"
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=90,
          origin={-70,80})));
    final parameter SI.Mass pzr_m_liquid_initial=data.V_water_pzr_nominal*
        Medium_PHTS.bubbleDensity(Medium_PHTS.setSat_p(data.p_nominal));
    BaseClasses.RealExpression_NoName pzrLiquidInventoryFraction(
      y=noEvent(pressurizer.drum2Phase.m_liquid/pzr_m_liquid_initial))
      annotation (Placement(transformation(extent={{-205,96},{-175,112}})));
    BaseClasses.RealExpression_NoName pzrLiquidGuardRaw(
      y=noEvent(max(0, min(1,
        (pzrLiquidInventoryFraction.y - data.pzr_liquid_guard_close_frac)/
        (data.pzr_liquid_guard_open_frac - data.pzr_liquid_guard_close_frac)))))
      annotation (Placement(transformation(extent={{-205,82},{-175,98}})));
  //   BaseClasses.RealExpression_NoName pzrLiquidSurgeOpening(
  //     y=pzrLiquidGuardRaw.y*pzrLiquidGuardRaw.y*
  //       (3 - 2*pzrLiquidGuardRaw.y))
  //     annotation (Placement(transformation(extent={{-118,10},{-88,26}})));
    BaseClasses.RealExpression_NoName pzrLiquidSurgeOpening(
      y=1)
      annotation (Placement(transformation(extent={{-118,10},{-88,26}})));
    CriticalTwoPhaseBreak_Lite breakmodel1(
        redeclare package Medium_PHTS = Medium_PHTS,
    p_nominal=data.p_nominal,
    Av_break=data.Av_break,
    D_break=data.D_break,
    k_break_flash_Av_small=data.k_break_flash_Av_small,
    k_break_flash_Av_medium=data.k_break_flash_Av_medium,
    k_break_flash_Av_large=data.k_break_flash_Av_large,
    k_break_twophase_Av_small=data.k_break_twophase_Av_small,
    k_break_twophase_Av_medium=data.k_break_twophase_Av_medium,
    k_break_twophase_Av_large=data.k_break_twophase_Av_large,
    k_break_twophase_Av=data.k_break_twophase_Av,
    k_break_twophase_late_boost_Av=if breakSmallWeight > 0.5 then
        data.k_break_twophase_late_boost_Av_small else
        (if breakLargeWeight > 0.5 then data.k_break_twophase_late_boost_Av_large else 0),
    use_late_twophase_branch=(breakSmallWeight > 0.5 and
        data.use_break_twophase_late_boost_small and
        data.k_break_twophase_late_boost_Av_small > 0) or
        (breakLargeWeight > 0.5 and
        data.use_break_twophase_late_boost_large and
        data.k_break_twophase_late_boost_Av_large > 0),
    use_flash_forced_decay=(breakSmallWeight > 0.5 and data.use_flash_forced_decay_small)
        or (breakMediumWeight > 0.5 and data.use_flash_forced_decay_medium),
    flash_forced_decay_start=if breakMediumWeight > 0.5 then
        data.flash_forced_decay_start_medium else data.flash_forced_decay_start_small,
    flash_forced_decay_full=if breakMediumWeight > 0.5 then
        data.flash_forced_decay_full_medium else data.flash_forced_decay_full_small,
    flash_forced_decay_floor=if breakMediumWeight > 0.5 then
        data.flash_forced_decay_floor_medium else data.flash_forced_decay_floor_small) annotation (Placement(transformation(
            rotation=0, extent={{-84,-164},{-42,-126}})));
  equation
    der(M_break_loss) = breakmodel1.m_break;//算累计破口流量得

    connect(coreSubchannel.port_a, res_coreInlet.port_b)
      annotation (Line(points={{-126,-75},{-126,-84.65}},
                                                        color={0,127,255}));
    connect(PressurizerHeader.port_1, res_toHeader.port_b)
      annotation (Line(points={{-74,-2},{-84.5,-2}}, color={0,127,255}));
    // 本 SBLOCA 调试配置中稳压器喷淋系统关闭。
    connect(PressurizerHeader.port_2, res_fromHeader.port_a)
      annotation (Line(points={{-66,-2},{-47.5,-2}}, color={0,127,255}));
    connect(coreSubchannel.port_b, res_coreOutlet.port_a)
      annotation (Line(points={{-126,-61},{-126,-50.35}},
                                                        color={0,127,255}));
    connect(core_outletPlenum.port_a, res_coreOutlet.port_b)
      annotation (Line(points={{-126,-28},{-126,-42.65}},
                                                       color={0,127,255}));
    connect(res_coreInlet.port_a, core_inletPlenum.port_b)
      annotation (Line(points={{-126,-92.35},{-126,-101.2}}, color={0,127,255}));
    connect(core_outletPlenum.port_b, res_toHeader.port_a) annotation (Line(
          points={{-126,-16},{-126,-2},{-91.5,-2}},color={0,127,255}));
    connect(res_fromHeader.port_b, hotLeg.port_a)
      annotation (Line(points={{-40.5,-2},{-26,-2}},color={0,127,255}));
    connect(res_SGshellOutlet1.port_a, drum.steamPort) annotation (Line(points={{76.15,
            14.5},{52,14.5},{52,14.64},{48.1,14.64}},
                                        color={0,127,255}));
    connect(drum.riserPort, res_SGshellOutlet.port_b) annotation (Line(points={{29.9,
            -7.2},{29.9,-10},{18,-10},{18,-17.65}},  color={0,127,255}));
    connect(SG_pump.port_a, drum.downcomerPort) annotation (Line(points={{66,-8},
            {66,-7.2},{48.1,-7.2}}, color={0,127,255}));
    connect(FW_massFlowRate.port_b, drum.feedwaterPort)
      annotation (Line(points={{88,0},{88,4},{52,4}}, color={0,127,255}));
    connect(res_SGshellOutlet1.port_b, Steam_massFlowRate.port_a) annotation (
        Line(points={{83.85,14.5},{84.925,14.5},{84.925,14},{96,14}}, color={0,
            127,255}));
    connect(Steam_massFlowRate.port_b, mainSteamHeader.port_a)
      annotation (Line(points={{108,14},{114.4,14}}, color={0,127,255}));
    connect(mainSteamHeader.port_b, MSIV_Valve.port_a)
      annotation (Line(points={{121.6,14},{132,14}}, color={0,127,255}));
    connect(MSIV_Valve.port_b, port_b) annotation (Line(points={{144,14},
            {150,14},{150,40},{122,40}}, color={0,127,255}));
    connect(FW_massFlowRate.port_a, FW_pump.port_b)
      annotation (Line(points={{88,-12},{88,-16}}, color={0,127,255}));
    connect(FW_pump.port_a, port_a) annotation (Line(points={{88,-36},{88,-40},
            {120,-40}}, color={0,127,255}));
    connect(SG_InletPlenum.port_b, res_SGtubeInlet.port_b) annotation (Line(
          points={{17.6,-77.25},{25.925,-77.25}},                        color={0,
            127,255}));
    connect(downcomer_SG.port_a[1], res_SGshellInlet.port_b) annotation (Line(
          points={{46.4,-24.5},{39.85,-24.5}},        color={0,127,255}));
    connect(res_SGshellInlet.port_a, steamGenerator.port_a_shell) annotation (
        Line(points={{32.15,-24.5},{32.15,-24},{28.94,-24},{28.94,-38}},
                                                                    color={0,127,255}));
    connect(SG_OutletPlenum.port_a, res_SGtubeOutlet.port_b) annotation (Line(
          points={{62,-74.4},{62,-38.5},{55.85,-38.5}},                  color={0,
            127,255}));
    connect(steamGenerator.port_b_tube, res_SGtubeOutlet.port_a) annotation (Line(
          points={{34,-38},{42.075,-38},{42.075,-38.5},{48.15,-38.5}},
                                                                     color={0,127,
            255}));
    connect(res_hotLeg.port_b, SG_InletPlenum.port_a) annotation (Line(points={{-2.15,
            -2},{4,-2},{4,-77.25},{10.4,-77.25}},                   color={0,127,255}));
    connect(T_Core_Inlet.port, res_coreInlet.port_b) annotation (Line(points={{-138,
            -86},{-134,-86},{-134,-84.65},{-126,-84.65}},
                                                       color={0,127,255}));
    connect(SG_OutletPlenum.port_b, RCP_pump.port_a) annotation (Line(points={{
            62,-81.6},{62,-106},{56,-106}}, color={0,127,255}));
    connect(RCP_pump.port_b, coldLegSplit.port_1)
      annotation (Line(points={{36,-106},{28,-106}}, color={0,127,255}));
    connect(coldLegSplit.port_2, res_coldLegBroken.port_a)
      annotation (Line(points={{16,-106},{9.85,-106}},
        color={0,127,255}));
    connect(res_coldLegBroken.port_b, coldlegBroken.port_a)
      annotation (Line(points={{2.15,-106},{-2,-106}},  color={0,127,255}));
    connect(coldlegBroken.port_b, coldBreak_Junction.port_1)
      annotation (Line(points={{-14,-106},{-24,-106}},
        color={0,127,255}));
    connect(coldLegSplit.port_3, res_coldLegIntact.port_a)
      annotation (Line(points={{22,-100},{22,-90},{9.85,-90}},
        color={0,127,255}));
    connect(res_coldLegIntact.port_b, coldleg.port_a)
      annotation (Line(points={{2.15,-90},{-8,-90}},  color={0,127,255}));
    connect(CMT.port, CMT_INJ_Valve.port_a)
      annotation (Line(points={{-96,-37.04},{-96,-50}}, color={0,127,255}));
    connect(res_CMT_INJ.port_a, CMT_INJ_Valve.port_b)
      annotation (Line(points={{-96,-65.2},{-96,-58}}, color={0,127,255}));
    connect(Mix_INJ_Junction.port_2, DownComer.port_a) annotation (Line(points={{-84,-96},
            {-102,-96},{-102,-104}},     color={0,127,255}));
    connect(coldleg.port_b, coldLegMerge.port_1)
      annotation (Line(points={{-24,-90},{-38,-90}},
        color={0,127,255}));
    connect(coldBreak_Junction.port_2, coldLegMerge.port_2)
      annotation (Line(points={{-32,-106},{-38,-106},{-38,-102}},
        color={0,127,255}));
    connect(coldLegMerge.port_3, res_downcomer.port_a)
      annotation (Line(points={{-44,-96},{-48,-96},{-48,-96.5},{-52.15,-96.5}},
        color={0,127,255}));
    connect(steamGenerator.port_a_tube, res_SGtubeInlet.port_a) annotation (Line(
          points={{34,-64},{34,-78},{32.575,-78},{32.575,-77.25}},
                                                          color={0,127,255}));
    connect(coldBreak_Junction.port_3, breakmodel1.port_b)
      annotation (Line(points={{-28,-110},{-28,-145.063},{-48.825,-145.063}},
                                                                  color={0,127,255}));
    connect(Mix_INJ_Junction.port_1, res_downcomer.port_b) annotation (Line(
          points={{-76,-96},{-62.925,-96},{-62.925,-96.5},{-59.85,-96.5}},
                                                                     color={0,127,
            255}));
    connect(res_CMT_INJ.port_b, SI_MultiPort.ports_b[1]) annotation (Line(points={{-96,
            -70.8},{-96,-78},{-78.9333,-78}},   color={0,127,255}));
    connect(Temp_walLiquid.port,pressurizer. heatTransfer_wall)
      annotation (Line(points={{-56,43},{-70,43}},          color={191,0,0}));
    connect(pressurizer.surgePort,pzrLiquidSurgeValve.port_a)
      annotation (Line(points={{-76,36},{-76,24},{-70,24}},
                                                     color={0,127,255}));
    connect(vaporHeater.port,pressurizer. vaporHeater) annotation (Line(points={{-90,47},
            {-85,47},{-85,45.8},{-82,45.8}},     color={191,0,0}));
    connect(liquidHeater.port,pressurizer. liquidHeater) annotation (Line(points={{-90,35},
            {-88,35},{-88,38},{-82,38},{-82,40.2}},          color={191,0,0}));
    connect(PZR_sprayBlockValve.port_b,pressurizer. sprayPort) annotation (Line(points={{-84,59},
            {-84,52.5},{-79.6,52.5},{-79.6,50}},
                                            color={0,127,255}));
    connect(pressurizer.reliefPort, ADS123_Valve.port_a)
      annotation (Line(points={{-72.4,50},{-72.4,56},{-70,56},{-70,60}},
        color={0,127,255}));
    connect(ADS123_Valve.port_b, IRWST_ADS_sink.ports[1])
      annotation (Line(points={{-70,68},{-70,75}},
        color={0,127,255}));
    connect(vaporHeaterSource.y,vaporHeater. Q_flow_ext) annotation (Line(points={{-98.55,
            46.5},{-98.55,47},{-94.2,47}},                 color={0,0,127}));
    connect(PZR_spray_closed.y, PZR_sprayBlockValve.opening)
      annotation (Line(points={{-95.6,63.5},{-88,63.5},{-88,63},{-87.2,63}},
                                                       color={0,0,127}));
    connect(hotLeg.port_b, res_hotLeg.port_a)
      annotation (Line(points={{-14,-2},{-9.85,-2}},color={0,127,255}));
    connect(hotLeg.heatPorts[:, 1], PRHR.ports)
      annotation (Line(points={{-20,1},{-20,28},{-10,28}},
        color={191,0,0}));
    connect(containment_ADS_sink.ports[1], ADS4_Valve.port_b)
      annotation (Line(points={{-30,74},{-30,54}},
                                                 color={0,127,255}));
    connect(SI_MultiPort.port_a, Mix_INJ_Junction.port_3)
      annotation (Line(points={{-80,-86},{-80,-92}}, color={0,127,255}));
    connect(ACC.port, ACC_Valve.port_a)
      annotation (Line(points={{-80,-36},{-80,-50}}, color={0,127,255}));
    connect(ACC_Valve.port_b, SI_MultiPort.ports_b[2]) annotation (Line(points={{-80,-58},
            {-80,-78}},                  color={0,127,255}));
    connect(IRWST.port, IRWST_Valve.port_a)
      annotation (Line(points={{-66,-37.04},{-66,-50}},
                                                     color={0,127,255}));
    connect(IRWST_Valve.port_b, SI_MultiPort.ports_b[3])
      annotation (Line(points={{-66,-58},{-66,-78},{-81.0667,-78}},
        color={0,127,255}));
    connect(res_SGshellOutlet.port_a, steamGenerator.port_b_shell) annotation (
        Line(points={{18,-25.35},{18,-64},{28.94,-64}}, color={0,127,255}));
    connect(downcomer_SG.port_b[1], SG_pump.port_b) annotation (Line(points={{
            53.6,-24.5},{53.6,-24},{66,-24}}, color={0,127,255}));
    connect(actuatorBus.FWpump_m_flow, FW_pump.in_m_flow) annotation (Line(
        points={{30.1,100.1},{148,100.1},{148,-26},{95.3,-26}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(RCP_flow_suction_limited.y, RCP_pump.in_m_flow) annotation (Line(
        points={{109.8,-89},{109.8,-90},{46,-90},{46,-98.7}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.SGpump_m_flow, SG_pump.in_m_flow) annotation (Line(
        points={{30.1,100.1},{30.1,104},{148,104},{148,-16},{71.84,-16}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.reactivity_ControlRod, CR_reactivity.u) annotation (Line(
        points={{30.1,100.1},{59.4,100.1},{59.4,115}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.CMT_INJ_opening, CMT_INJ_Valve.opening) annotation (Line(
        points={{30.1,100.1},{-158,100.1},{-158,-54},{-99.2,-54}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ACC_opening, ACC_Valve.opening) annotation (Line(
        points={{30.1,100.1},{30.1,100},{-158,100},{-158,-54},{-83.2,-54}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ADS123_relief_opening, ADS123_Valve.opening) annotation (Line(
        points={{30.1,100.1},{-56,100.1},{-56,64},{-66.8,64}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ADS4_relief_opening, ADS4_Valve.opening) annotation (Line(
        points={{30.1,100.1},{148,100.1},{148,48},{-25.2,48}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.coldBreak_opening,breakmodel1.u1)
      annotation (Line(points={{30.1,100.1},{30.1,100},{-158,100},{-158,-132},{
            -98,-132},{-98,-139.427},{-78.75,-139.427}},
                                 color={111,216,99},
        pattern=LinePattern.Dash, thickness=0.5));

    connect(sensorBus.RCS_pressurizer, RCS_pressurizer.y) annotation (Line(
        points={{-30,100},{-30,130},{-100.5,130}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.Q_total, Q_total.y) annotation (Line(
        points={{-29.9,100.1},{-30,100.1},{-30,118},{-85.8,118}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.T_Core_Inlet, T_Core_Inlet.T) annotation (Line(
        points={{-29.9,100.1},{-150,100.1},{-150,-90},{-140.4,-90}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.T_Core_Outlet, T_Core_Outlet.T) annotation (Line(
        points={{-29.9,100.1},{-150,100.1},{-150,-46},{-140.4,-46}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.CMT_Level, CMT_Level.y) annotation (Line(
        points={{-29.9,100.1},{-110,100.1},{-110,88},{-116.5,88}},
        color={239,82,82},
        pattern=LinePattern.Dash,
             thickness=0.5));
    connect(sensorBus.CMT_MassFraction, CMT_MassFraction.y)
      annotation (Line(points={{-29.9,100.1},{-110,100.1},{-110,76},{-116.5,76}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.ACC_MassFraction, ACC_MassFraction.y)
      annotation (Line(points={{-29.9,100.1},{-110,100.1},{-110,64},{-116.5,64}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.m_flow_boilerDrum, Steam_massFlowRate.m_flow) annotation (
       Line(
        points={{-29.9,100.1},{156,100.1},{156,26},{102,26},{102,16.16}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.m_flow_feedWater, FW_massFlowRate.m_flow) annotation (
        Line(
        points={{-29.9,100.1},{156,100.1},{156,-6},{90.16,-6}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(spray.ports[1], PZR_sprayBlockValve.port_a)
      annotation (Line(points={{-84,76},{-84,67}}, color={0,127,255}));
    connect(ADS4_Valve.port_a, hotLeg.port_a) annotation (Line(points={{-30,42},{-30,
            -2},{-26,-2}},                          color={0,127,255}));
    connect(pzrLiquidSurgeValve.opening, pzrLiquidSurgeOpening.y) annotation (
        Line(points={{-74,19},{-82,19},{-82,18},{-86.5,18}}, color={0,0,127}));
    connect(actuatorBus.Q_flow_liquidHeater, liquidHeater.Q_flow_ext) annotation (
       Line(
        points={{30.1,100.1},{-158,100.1},{-158,35},{-94.2,35}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.RCPpump_m_flow, RCP_flow_command.u);
    connect(t_after_trip_ANS.y, ANS1971_plus20_table.u);
    connect(DownComer.port_b, core_inletPlenum.port_a) annotation (Line(points={{-102,
            -116},{-102,-124},{-126,-124},{-126,-110.8}}, color={0,127,255}));
    connect(actuatorBus.IRWST_opening, IRWST_Valve.opening) annotation (Line(
        points={{30.1,100.1},{22,100.1},{22,100},{-158,100},{-158,-54},{-69.2,-54}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.MSIV_opening, MSIV_Valve.opening) annotation (Line(
        points={{30.1,100.1},{148,100.1},{148,28},{138,28},{138,18.8}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));

    connect(T_Core_Outlet.port, res_coreOutlet.port_a) annotation (Line(points={{-138,
            -50},{-132,-50},{-132,-50.35},{-126,-50.35}}, color={0,127,255}));

    connect(breakFlashLargeBoost.y, breakmodel1.flashBoost) annotation (Line(
          points={{-108.6,-142},{-102.985,-142},{-102.985,-143.86},{-78.75,
            -143.86}},
          color={0,0,127}));
    connect(breakTwoPhaseWeight.y, breakmodel1.twoPhaseWeight) annotation (Line(
          points={{-108.6,-152},{-104,-152},{-104,-148.42},{-78.75,-148.42}},
          color={0,0,127}));
    connect(breakTwoPhaseLateBoostWeight.y, breakmodel1.lateTwoPhaseWeight)
      annotation (Line(points={{-108.6,-162},{-100,-162},{-100,-152.727},{
            -78.75,-152.727}},
                        color={0,0,127}));
    connect(actuatorBus.PRHR_opening, PRHR.opening) annotation (Line(
        points={{30.1,100.1},{30.1,28},{14.2,28}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(pzrLiquidSurgeValve.port_b, PressurizerHeader.port_3)
      annotation (Line(points={{-70,14},{-70,2}}, color={0,127,255}));
    annotation (
      defaultComponentName="PHS",
      Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-240,-160},{160,
              140}})),
      Icon(coordinateSystem(extent={{-240,-160},{160,140}}), graphics={
          Text(
            extent={{-94,82},{94,74}},
            lineColor={0,0,0},
            lineThickness=1,
            fillColor={255,255,237},
            fillPattern=FillPattern.Solid,
            textString="AP1000 一回路"),
          Rectangle(
            extent={{-0.492602,1.39701},{17.9804,-1.39699}},
            lineColor={0,0,0},
            origin={-28.0196,32.603},
            rotation=180,
            fillColor={230,0,0},
            fillPattern=FillPattern.HorizontalCylinder),
          Rectangle(
            extent={{0.9,1.1334},{12.3937,-1.1334}},
            lineColor={0,0,0},
            origin={-45.8666,30.3395},
            rotation=90,
            fillColor={230,0,0},
            fillPattern=FillPattern.HorizontalCylinder),
          Rectangle(
            extent={{-1.81827,5.40665},{66.3684,-5.40665}},
            lineColor={0,0,0},
            origin={-22.5933,-44.1817},
            rotation=90,
            fillColor={240,215,26},
            fillPattern=FillPattern.HorizontalCylinder),
          Rectangle(
            extent={{-1.54667,5},{56.453,-5}},
            lineColor={0,0,0},
            origin={-26.453,41},
            rotation=0,
            fillColor={230,0,0},
            fillPattern=FillPattern.HorizontalCylinder),
          Rectangle(
            extent={{-1.28,5},{46.7196,-5}},
            lineColor={0,0,0},
            origin={-16.7196,-41},
            rotation=0,
            fillColor={240,215,26},
            fillPattern=FillPattern.HorizontalCylinder),
          Polygon(
            points={{-2,38},{-6,34},{10,34},{6,38},{-2,38}},
            lineColor={0,0,255},
            pattern=LinePattern.None,
            fillColor={0,0,0},
            fillPattern=FillPattern.VerticalCylinder),
          Ellipse(
            extent={{-4,48},{8,36}},
            lineColor={0,0,0},
            fillPattern=FillPattern.Sphere,
            fillColor={0,100,199}),
          Polygon(
            points={{0,45},{0,39},{4,42},{0,45}},
            lineColor={0,0,0},
            pattern=LinePattern.None,
            fillPattern=FillPattern.HorizontalCylinder,
            fillColor={255,255,255}),
          Rectangle(
            extent={{-57,64},{-35,41}},
            lineColor={0,0,0},
            fillColor={175,175,175},
            fillPattern=FillPattern.Solid),
          Rectangle(
            extent={{-55,61},{-38,51}},
            pattern=LinePattern.None,
            fillColor={255,255,255},
            fillPattern=FillPattern.Solid,
            lineColor={0,0,0}),
          Rectangle(
            extent={{-55,51},{-38,43}},
            fillColor={0,128,255},
            fillPattern=FillPattern.Solid,
            pattern=LinePattern.None),
          Rectangle(
            extent={{-1.17337,6},{42.8266,-6}},
            lineColor={0,0,0},
            origin={-22,3.17337},
            rotation=90,
            fillColor={230,0,0},
            fillPattern=FillPattern.HorizontalCylinder),
          Ellipse(
            extent={{-46,-24},{2,-32}},
            lineColor={0,0,0},
            fillPattern=FillPattern.HorizontalCylinder,
            fillColor={240,215,26}),
          Ellipse(
            extent={{-46,16},{2,8}},
            lineColor={0,0,0},
            fillPattern=FillPattern.HorizontalCylinder,
            fillColor={230,0,0}),
          Rectangle(
            extent={{-46,12},{2,-28}},
            lineColor={0,0,0},
            fillColor={200,0,0},
            fillPattern=FillPattern.Solid),
          Rectangle(
            extent={{-40,12},{-38,-28}},
            lineColor={0,0,0},
            fillColor={135,135,135},
            fillPattern=FillPattern.Solid),
          Rectangle(
            extent={{-32,12},{-30,-28}},
            lineColor={0,0,0},
            fillColor={135,135,135},
            fillPattern=FillPattern.Solid),
          Rectangle(
            extent={{-24,12},{-22,-28}},
            lineColor={0,0,0},
            fillColor={135,135,135},
            fillPattern=FillPattern.Solid),
          Rectangle(
            extent={{-16,12},{-14,-28}},
            lineColor={0,0,0},
            fillColor={135,135,135},
            fillPattern=FillPattern.Solid),
          Rectangle(
            extent={{-8,12},{-6,-28}},
            lineColor={0,0,0},
            fillColor={135,135,135},
            fillPattern=FillPattern.Solid),
          Line(points={{-58,48},{-50,48},{-52,46},{-50,44},{-58,44}}, color={0,0,0}),
          Rectangle(
            extent={{-13,4},{13,-4}},
            lineColor={0,0,0},
            fillPattern=FillPattern.HorizontalCylinder,
            fillColor={230,0,0},
            origin={28,33},
            rotation=-90),
          Rectangle(
            extent={{-20,3},{20,-3}},
            lineColor={0,0,0},
            fillColor={95,95,95},
            fillPattern=FillPattern.Forward,
            origin={35,0},
            rotation=-90),
          Rectangle(
            extent={{-20,4},{20,-4}},
            lineColor={0,0,0},
            fillPattern=FillPattern.HorizontalCylinder,
            fillColor={0,128,255},
            origin={42,0},
            rotation=-90),
          Rectangle(
            extent={{-0.693333,3.99999},{25.307,-4}},
            lineColor={0,0,0},
            origin={28,-45.307},
            rotation=90,
            fillColor={240,215,26},
            fillPattern=FillPattern.HorizontalCylinder),
          Rectangle(
            extent={{38,46},{76,34}},
            lineColor={0,0,0},
            fillColor={66,200,200},
            fillPattern=FillPattern.HorizontalCylinder),
          Rectangle(
            extent={{-13,4},{13,-4}},
            lineColor={0,0,0},
            fillColor={66,200,200},
            fillPattern=FillPattern.HorizontalCylinder,
            origin={42,33},
            rotation=90),
          Rectangle(
            extent={{-15,6},{15,-6}},
            lineColor={0,0,0},
            fillPattern=FillPattern.HorizontalCylinder,
            fillColor={0,0,255},
            origin={61,-40},
            rotation=360),
          Rectangle(
            extent={{-13,4},{13,-4}},
            lineColor={0,0,0},
            fillPattern=FillPattern.HorizontalCylinder,
            fillColor={0,0,255},
            origin={42,-33},
            rotation=-90),
          Rectangle(
            extent={{-20,4},{20,-4}},
            lineColor={0,0,0},
            fillPattern=FillPattern.HorizontalCylinder,
            fillColor={255,136,0},
            origin={28,0},
            rotation=-90)}),
      experiment(
        StopTime=10000,
        __Dymola_NumberOfIntervals=100,
        __Dymola_Algorithm="Esdirk45a"));
  end AP1000_SBLOCA;

  model CS_Manual "用于稳态调试的手动控制系统"
    extends BaseClasses.Partial_ControlSystem;

    Data.Data_CMT data
      annotation (Placement(transformation(extent={{-10,-90},{10,-70}})));

  Modelica.Blocks.Sources.Constant zeroReactivity(k=2.05e-3)
      "不插入控制棒负反应性";

    Modelica.Blocks.Sources.Constant SGpumpFlow(k=2.5*data.m_flow_shellSide_total)
      "固定的 SG 再循环泵流量";

    Modelica.Blocks.Sources.Constant FWpumpFlow(k=data.m_flow_shellSide_total)
      "固定给水泵流量";

    Modelica.Blocks.Sources.Constant PZRheaterPower(k=0)
      "固定稳压器加热功率";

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
          textString="手动控制")}));
  end CS_Manual;

  model CS_SemiAuto "基于已调稳态偏置的半自动控制系统"
    extends BaseClasses.Partial_ControlSystem;

    import      Modelica.Units.SI;

    Data.Data_CMT data
      annotation (Placement(transformation(extent={{-10,-90},{10,-70}})));

    // ============================================================
    // 1. 启用开关
    // ============================================================
    parameter Boolean use_CR_control = false
      "启用反应堆功率/反应性修正";

    parameter Boolean use_SGpump_control = false
      "启用 SG 再循环泵温度修正";

    parameter Boolean use_PZRheater_control = false
      "启用稳压器加热器低压修正";

    // ============================================================
    // 2. 已调好的开环偏置值
    // ============================================================
    parameter Real reactivity_bias = 1.9e-3
      "手动调试得到的控制棒反应性基础偏置";

    parameter SI.MassFlowRate SGpump_bias =
        2.5*data.m_flow_shellSide_total
      "手动调试得到的 SG 再循环泵基础流量";

    parameter SI.MassFlowRate FWpump_bias =
        data.m_flow_shellSide_total
      "手动调试得到的基础给水泵流量";

    parameter SI.HeatFlowRate PZRheater_bias = 5e4
      "稳压器液相加热器基础功率";

    // ============================================================
    // 3. 控制定值
    // ============================================================
    parameter SI.Power Q_set = data.Q_total_th
      "反应堆热功率目标值";

    parameter SI.Temperature Tavg_set =
        0.5*(data.T_core_inlet_nominal + data.T_core_outlet_nominal)
      "一回路堆芯平均温度目标值";

    parameter SI.Pressure p_pzr_set = data.p_nominal
      "稳压器压力目标值";

    // ============================================================
    // 4. 控制器增益
    // ============================================================
    parameter Real K_CR = 2e-3
      "单位归一化功率误差对应的反应性修正量";

    parameter Real K_SG = 40
      "SG 泵流量修正系数，单位 kg/s/K";

    parameter Real K_PZRheater = 0.5
      "稳压器加热器修正系数，单位 W/Pa";

    // ============================================================
    // 5. 输出限幅
    // ============================================================
    parameter Real reactivity_min = 1.50e-3;
    parameter Real reactivity_max = 3.2e-3;

    parameter SI.MassFlowRate SGpump_min =
        1.5*data.m_flow_shellSide_total;

    parameter SI.MassFlowRate SGpump_max =
        3.0*data.m_flow_shellSide_total;

    parameter SI.MassFlowRate FWpump_min =
        0.5*data.m_flow_shellSide_total;

    parameter SI.MassFlowRate FWpump_max =
        1.5*data.m_flow_shellSide_total;

    parameter SI.HeatFlowRate PZRheater_min = 0;
    parameter SI.HeatFlowRate PZRheater_max = 1.5e6;

    // ============================================================
    // 6. 本地测量输入
    //
    // 注意：
    // 不要在方程或表达式中直接使用 sensorBus.xxx。
    // 应先把 expandable connector 信号连接到本地 RealInput。
    // ============================================================
    Modelica.Blocks.Interfaces.RealInput Q_total_meas
      "测得的反应堆热功率";

    Modelica.Blocks.Interfaces.RealInput T_Core_Inlet_meas
      "测得的堆芯入口温度";

    Modelica.Blocks.Interfaces.RealInput T_Core_Outlet_meas
      "测得的堆芯出口温度";

    Modelica.Blocks.Interfaces.RealInput p_pressurizer_meas
      "测得的稳压器压力";

    // ============================================================
    // 7. 内部测量表达式
    // ============================================================
    Modelica.Blocks.Sources.RealExpression Tavg_meas(
      y=0.5*(T_Core_Inlet_meas + T_Core_Outlet_meas))
      "测得的一回路堆芯平均温度";

    // ============================================================
    // 8. 半自动指令表达式
    // ============================================================

    Modelica.Blocks.Sources.RealExpression reactivity_cmd(
      y=min(
          reactivity_max,
          max(
            reactivity_min,
            reactivity_bias
            + (if use_CR_control then
                 K_CR*(Q_set - Q_total_meas)/Q_set
               else
                 0))));

    Modelica.Blocks.Sources.RealExpression SGpump_cmd(
      y=min(
          SGpump_max,
          max(
            SGpump_min,
            SGpump_bias
            + (if use_SGpump_control then
                 K_SG*(Tavg_meas.y - Tavg_set)
               else
                 0))));

    Modelica.Blocks.Sources.RealExpression FWpump_cmd(
      y=min(
          FWpump_max,
          max(
            FWpump_min,
            FWpump_bias)));

    Modelica.Blocks.Sources.RealExpression PZRheater_cmd(
      y=min(
          PZRheater_max,
          max(
            PZRheater_min,
            PZRheater_bias
            + (if use_PZRheater_control and p_pressurizer_meas < p_pzr_set then
                 K_PZRheater*(p_pzr_set - p_pressurizer_meas)
               else
                 0))));

  equation
    // 传感器总线连接
    connect(sensorBus.Q_total, Q_total_meas);
    connect(sensorBus.T_Core_Inlet, T_Core_Inlet_meas);
    connect(sensorBus.T_Core_Outlet, T_Core_Outlet_meas);
    connect(sensorBus.p_pressurizer, p_pressurizer_meas);

    // 执行器总线连接
    connect(reactivity_cmd.y, actuatorBus.reactivity_ControlRod);
    connect(SGpump_cmd.y, actuatorBus.SGpump_m_flow);
    connect(FWpump_cmd.y, actuatorBus.FWpump_m_flow);
    connect(PZRheater_cmd.y, actuatorBus.Q_flow_liquidHeater);

  annotation (
    defaultComponentName="PHS_CS",
    Icon(coordinateSystem(extent={{-100,-100},{100,100}}),
      graphics={
        Text(
          extent={{-90,30},{90,-30}},
          textString="半自动控制")}),
    Diagram(coordinateSystem(extent={{-100,-100},{100,100}})));
  end CS_SemiAuto;

  model CS_SBLOCA_Stage1
    extends BaseClasses.Partial_ControlSystem;

    import Modelica.Units.SI;

    Data.Data_CMT data
      annotation (Placement(transformation(extent={{-10,-90},{10,-70}})));

    // ============================================================
    // 启用开关
    // ============================================================
    parameter Boolean use_CR_control = true;
    parameter Boolean use_SGpump_control = true;
    parameter Boolean use_PZRheater_control = false;

    // ============================================================
    // 事故时序
    // ============================================================
    parameter SI.Time t_break = 400
      "冷管段破口开启时间";
    parameter SI.Time FW_close_time = 10;
    parameter SI.Time break_open_time = 20;

    parameter SI.Time RCP_delay_after_S = 7.3
      "S 信号后 RCP 惰转延迟时间";

    parameter SI.Time FW_delay_after_S = 2.0
      "S 信号后给水隔离延迟时间";

    parameter SI.Time coastdown_tau = 20
      "RCP 惰转时间常数";

    // ============================================================
    // 保护定值
    // ============================================================
    parameter SI.Pressure p_trip = 12.421e6
      "稳压器低压停堆定值";

    parameter SI.Pressure p_S = 11.721e6
      "稳压器低压 S 信号定值";

    // ============================================================
    // 稳态偏置
    // ============================================================
    parameter Real reactivity_bias = 1.85e-3;
    parameter SI.MassFlowRate SGpump_bias =
        2.5*data.m_flow_shellSide_total;
    parameter SI.MassFlowRate FWpump_bias =
        data.m_flow_shellSide_total;
    parameter SI.HeatFlowRate PZRheater_bias = 5e4;

    // ============================================================
    // 控制定值
    // ============================================================
    parameter SI.Power Q_set = data.Q_total_th;
    parameter SI.Temperature Tavg_set =
        0.5*(data.T_core_inlet_nominal + data.T_core_outlet_nominal);
    parameter SI.Pressure p_pzr_set = data.p_nominal;

    // ============================================================
    // 控制器增益
    // ============================================================
    parameter Real K_CR = 2e-3;
    parameter Real K_SG = 40;
    parameter Real K_PZRheater = 0.5;

    // ============================================================
    // 输出限幅
    // ============================================================
    parameter Real reactivity_min = -0.08;
    parameter Real reactivity_max = 3.2e-3;

    parameter Real shutdown_reactivity = -0.03
      "停堆后插入的负反应性";

    parameter SI.MassFlowRate SGpump_min =
        1.5*data.m_flow_shellSide_total;

    parameter SI.MassFlowRate SGpump_max =
        3.0*data.m_flow_shellSide_total;

    parameter SI.MassFlowRate FWpump_min = 0;
    parameter SI.MassFlowRate FWpump_max =
        1.5*data.m_flow_shellSide_total;

    parameter SI.HeatFlowRate PZRheater_min = 0;
    parameter SI.HeatFlowRate PZRheater_max = 1.5e6;

    // ============================================================
    // 本地测量输入
    // ============================================================
    Modelica.Blocks.Interfaces.RealInput Q_total_meas;
    Modelica.Blocks.Interfaces.RealInput T_Core_Inlet_meas;
    Modelica.Blocks.Interfaces.RealInput T_Core_Outlet_meas;
    Modelica.Blocks.Interfaces.RealInput p_pressurizer_meas;

    // ============================================================
    // 内部信号
    // ============================================================
    Modelica.Blocks.Sources.RealExpression Tavg_meas(
      y=0.5*(T_Core_Inlet_meas + T_Core_Outlet_meas));

    Boolean breakSignal;
    discrete Boolean tripSignal(start=false, fixed=true);
    discrete Boolean S_signal(start=false, fixed=true);

    discrete SI.Time t_trip_actual(start=1e99, fixed=true);
    discrete SI.Time t_S_actual(start=1e99, fixed=true);

    SI.Time time_after_S;

    // ============================================================
    // 指令表达式
    // ============================================================

    Modelica.Blocks.Sources.RealExpression coldBreak_opening_cmd(y=if time <
          t_break then 0 else min(1, (time - t_break)/break_open_time));

    Modelica.Blocks.Sources.RealExpression reactivity_cmd(
      y=if tripSignal then
          shutdown_reactivity
        else
          min(
            reactivity_max,
            max(
              1.50e-3,
              reactivity_bias
              + (if use_CR_control then
                   K_CR*(Q_set - Q_total_meas)/Q_set
                 else
                   0))));

    Modelica.Blocks.Sources.RealExpression SGpump_cmd(
      y=if S_signal then
          0.2*SGpump_bias
        else
          min(
            SGpump_max,
            max(
              SGpump_min,
              SGpump_bias
              + (if use_SGpump_control then
                   K_SG*(Tavg_meas.y - Tavg_set)
                 else
                   0))));

    Modelica.Blocks.Sources.RealExpression FWpump_cmd(y=if S_signal and
          time_after_S >= FW_delay_after_S then FWpump_bias*max(0, 1 - (
          time_after_S - FW_delay_after_S)/FW_close_time) else min(FWpump_max,
          max(FWpump_min, FWpump_bias)));

    Modelica.Blocks.Sources.RealExpression RCPpump_cmd(y=if S_signal and
          time_after_S >= RCP_delay_after_S then data.m_flow_single_nominal*exp(-(
          time_after_S - RCP_delay_after_S)/coastdown_tau) else data.m_flow_single_nominal);

    Modelica.Blocks.Sources.RealExpression PZRheater_cmd(
      y=if S_signal then
          0
        else
          min(
            PZRheater_max,
            max(
              PZRheater_min,
              PZRheater_bias
              + (if use_PZRheater_control and p_pressurizer_meas < p_pzr_set then
                   K_PZRheater*(p_pzr_set - p_pressurizer_meas)
                 else
                   0))));

  equation
    // 传感器总线连接
    connect(sensorBus.Q_total, Q_total_meas);
    connect(sensorBus.T_Core_Inlet, T_Core_Inlet_meas);
    connect(sensorBus.T_Core_Outlet, T_Core_Outlet_meas);
    connect(sensorBus.p_pressurizer, p_pressurizer_meas);

    // 事故逻辑
    breakSignal = time >= t_break;

    when breakSignal and p_pressurizer_meas <= p_trip then
      tripSignal = true;
      t_trip_actual = time;
    end when;

    when breakSignal and p_pressurizer_meas <= p_S then
      S_signal = true;
      t_S_actual = time;
    end when;

    time_after_S = if S_signal then time - t_S_actual else 0;

    // 执行器总线连接
    connect(coldBreak_opening_cmd.y, actuatorBus.coldBreak_opening);
    connect(reactivity_cmd.y, actuatorBus.reactivity_ControlRod);
    connect(SGpump_cmd.y, actuatorBus.SGpump_m_flow);
    connect(FWpump_cmd.y, actuatorBus.FWpump_m_flow);
    connect(RCPpump_cmd.y, actuatorBus.RCPpump_m_flow);
    connect(PZRheater_cmd.y, actuatorBus.Q_flow_liquidHeater);

  annotation (
    defaultComponentName="PHS_CS",
    Icon(coordinateSystem(extent={{-100,-100},{100,100}}),
      graphics={
        Text(
          extent={{-90,30},{90,-30}},
          textString="SBLOCA 一阶段控制")}),
    Diagram(coordinateSystem(extent={{-100,-100},{100,100}})));
  end CS_SBLOCA_Stage1;

  model CS_SBLOCA_Stage2
    extends BaseClasses.Partial_ControlSystem;

    import Modelica.Units.SI;

    Data.Data_CMT data
      annotation (Placement(transformation(extent={{-10,-90},{10,-70}})));

    // ============================================================
    // 启用开关
    // ============================================================
    parameter Boolean use_CR_control = true;
    parameter Boolean use_SGpump_control = true;
    parameter Boolean use_PZRheater_control = false;
    parameter Boolean use_SG_coastdown=false
      "启用 S 信号后的 SG 再循环泵惰转";
    parameter Boolean use_FW_isolation=true
      "启用 S 信号后的给水逐渐隔离";
    parameter Boolean use_MS_isolation=true
      "启用 S 信号后的主蒸汽隔离";

    // ============================================================
    // 事故时序
    // ============================================================
    parameter SI.Time t_break = 400
      "冷管段破口开启时间";
    parameter SI.Time FW_close_time = 1;
    parameter Real FW_flow_frac_min=0
      "S 信号后主给水完全隔离时的最小流量比例";
    parameter SI.Time break_open_time = 1
      "RELAP5 事故设置使用的近瞬时破口开启时间";
    parameter SI.Time break_open_time_medium = break_open_time
      "仅 4 inch 使用的等效冷管段破口开启时间";
    parameter SI.Time break_open_time_large = break_open_time
      "仅 6 inch 使用的等效冷管段破口开启时间";
    parameter SI.Time CMT_delay_after_S = 2
      "S 信号后 CMT 隔离阀保守延迟时间";
    parameter SI.Time CMT_open_time = 1
      "CMT 隔离阀开启时间";
    parameter Real CMT_opening_during_ACC(min=0, max=1)=0.073
      "ACC 经 DVI 注入期间保留的 CMT 等效开度";
    parameter Real CMT_opening_during_ACC_largeBreak(min=0, max=1)=0.16
      "大破口 ACC 注入期间保留的 CMT 等效开度";
    parameter Real ACC_inventory_active_min(min=0, max=1)=0.02
      "ACC 剩余库存低于该值后，解除 CMT 共用管线抑制";
    parameter Real ACC_inventory_transition(min=1e-4, max=1)=0.02
      "解除 CMT 共用管线抑制的平滑库存过渡带宽";
    parameter SI.Time PRHR_delay_after_S = 2
      "PRHR 隔离阀开始开启前的保守延迟时间";
    parameter SI.Time PRHR_open_time = 20
      "PRHR 等效隔离阀开启时间";
    parameter SI.Time ACC_open_time = 1
      "安全信号后 ACC 隔离通道开启时间";
    parameter SI.PressureDifference dp_ACC_open_band=1e5
      "等效 ACC 止回通道平滑开启所用压力带宽";
    parameter SI.Length D_large_break_start=0.1016
      "大破口权重开始增加的破口直径，对应 4 inch";
    parameter SI.Length D_large_break_full=0.1524
      "大破口权重完全生效的破口直径，对应 6 inch";
    parameter SI.PressureDifference dp_ACC_check_largeBreak=2.60e5
      "6 inch 工况使用的 ACC 止回阀等效开启压差";
    parameter SI.Time large_break_detect_window=220
      "S 信号后用于判断大破口的时间窗口";
    parameter SI.Pressure p_large_break_detect=4.75e6
      "";
    parameter SI.Time medium_break_detect_window=260
      "S 信号后用于判断 4 inch 中等破口的时间窗口";
    parameter SI.Pressure p_medium_break_detect=4.75e6
      "";
    parameter SI.Pressure p_ADS123_mediumBreak=1.785e6
      "4 inch 工况 ADS123 提前触发压力";
    parameter Real ADS123_mass_frac_largeBreak(min=0, max=1)=0.89735
      "6 inch 工况按集总 CMT 质量比例触发 ADS123";
    parameter Real ADS123_mass_frac_mediumBreak(min=0, max=1)=0.8005
      "4 inch 工况按 CMT 质量比例触发 ADS123";
    parameter Real ADS4_mass_frac_largeBreak(min=0, max=1)=0.86
      "6 inch 工况按集总 CMT 质量比例触发 ADS4";
    parameter Real ADS4_mass_frac_mediumBreak(min=0, max=1)=0.8005
      "4 inch 工况按 CMT 质量比例触发 ADS4";
    parameter Boolean use_S_time_debug=false
      "稳定破口模型校准期间，使用按时间触发的 S 信号";
    parameter SI.Time t_S_debug=650
      "调试用 S 信号时间；若要只按压力触发，应关闭 use_S_time_debug";

    parameter SI.Time RCP_delay_after_S = 7.3
      "S 信号后 RCP 惰转延迟时间";

    parameter SI.Time FW_delay_after_S = 2.0
      "S 信号后给水隔离延迟时间";

    parameter SI.Time coastdown_tau = 20
      "RCP 惰转时间常数";
    parameter Real RCP_flow_frac_min=0.15
      "当前简化泵模型保留的残余强迫流量比例";
    parameter SI.Time SG_coastdown_time=60
      "S 信号后二次侧再循环泵斜坡变化时间";
    parameter Real SG_coastdown_floor_frac(min=0, max=1)=0.05
      "S 信号后 SG 再循环泵惰转完成后的保留流量比例；小旁通流量用于避免二次侧循环被数值硬切断";
    parameter SI.Time MSIV_delay_after_S=2.0
      "S 信号后主蒸汽隔离阀开始关闭前的延迟时间";
    parameter SI.Time MSIV_close_time=5.0
      "主蒸汽隔离阀从全开到最低开度的关闭时间";
    parameter Real MSIV_opening_min(min=0, max=1)=0.0002
      "主蒸汽隔离阀关闭后的最小等效旁通开度；当前简化蒸汽边界保留少量泄放以避免数值硬断路";

    // ============================================================
    // 保护定值
    // ============================================================
    parameter SI.Pressure p_trip=12.421e6
      "稳压器低压停堆定值";
    parameter SI.Pressure p_S=11.721e6
      "论文给出的稳压器低压 S 信号定值";

    // ============================================================
    // 稳态偏置
    // ============================================================
    parameter Real reactivity_bias = 2.0e-3;
    parameter SI.MassFlowRate SGpump_bias =
        2.5*data.m_flow_shellSide_total;
    parameter SI.MassFlowRate FWpump_bias =
        data.m_flow_shellSide_total;
    parameter SI.HeatFlowRate PZRheater_bias = 5e4;

    // ============================================================
    // 控制定值
    // ============================================================
    parameter SI.Power Q_set = data.Q_total_th;
    parameter SI.Temperature Tavg_set =
        0.5*(data.T_core_inlet_nominal + data.T_core_outlet_nominal);
    parameter SI.Pressure p_pzr_set = data.p_nominal;

    // ============================================================
    // 控制器增益
    // ============================================================
    parameter Real K_CR = 2e-3;
    parameter Real K_SG = 40;
    parameter Real K_PZRheater = 0.5;

    // ============================================================
    // 输出限幅
    // ============================================================
    parameter Real reactivity_min = -0.10;
    parameter Real reactivity_max = 3.2e-3;

    parameter Real shutdown_reactivity = -0.10
      "停堆后插入的负反应性";
    parameter SI.Time shutdown_reactivity_ramp_time = 0
      "停堆后负反应性斜坡插入时间；0 表示保持原来的阶跃插入";

    parameter SI.MassFlowRate SGpump_min =
        1.5*data.m_flow_shellSide_total;

    parameter SI.MassFlowRate SGpump_max =
        3.0*data.m_flow_shellSide_total;

    parameter SI.MassFlowRate FWpump_min = 0;
    parameter SI.MassFlowRate FWpump_max =
        1.5*data.m_flow_shellSide_total;

    parameter SI.HeatFlowRate PZRheater_min = 0;
    parameter SI.HeatFlowRate PZRheater_max = 1.5e6;
    // ============================
    // ADS 简化降压模型
    // ============================
    // ADS-1/2/3 等效路径：
    //   稳压器泄压/汽相空间 -> ADS123_Valve -> res_ADS123 -> IRWST_ADS_sink
    // ADS-4 等效路径：
    //   热管段 -> ADS4_Valve -> res_ADS4 -> containment_ADS_sink
    // 时间触发只用于 CMT 液位逻辑完全校准前的调试。
    parameter Boolean use_ADS_time_debug=false
      "最终 CMT 液位触发定型前，用时间触发调试 ADS";
    parameter SI.Time t_ADS123_debug=650
      "ADS-1/2/3 等效阀调试开启时间";
    parameter SI.Time t_ADS4_debug=760
      "ADS-4 等效阀调试开启时间";
    parameter SI.Time ADS_open_time=5
      "每级等效 ADS 的开启斜坡时间";
    parameter SI.Time ADS4_open_time=30
      "等效 ADS-4 通道开启斜坡时间";
    parameter SI.Time ADS2_delay_after_ADS1=48
      "ADS-1 后 ADS-2 动作延迟";
    parameter SI.Time ADS3_delay_after_ADS2=120
      "ADS-2 后 ADS-3 动作延迟";
    parameter SI.Time ADS4_delay_after_ADS3=128
      "允许 ADS-4 前要求的 ADS-3 最小运行时间";
    parameter SI.Time ADS2_delay_after_ADS1_largeBreak=148
      "6 inch 工况 ADS-1 后 ADS-2 动作延迟";
    parameter SI.Time ADS3_delay_after_ADS2_largeBreak=20
      "6 inch 工况 ADS-2 后 ADS-3 动作延迟";
    parameter SI.Time ADS4_delay_after_ADS3_largeBreak=149
      "6 inch 工况 ADS-3 后 ADS-4 动作延迟";
    parameter SI.Time ADS4_delay_after_ADS3_mediumBreak=275
      "4 inch 工况 ADS-3 后 ADS-4 动作延迟";
    parameter Boolean use_ADS4_physical=true
      "启用基于 CMT 库存和 ADS-3 延迟的 ADS-4 触发逻辑";
    parameter Boolean use_IRWST_time_debug=false
      "仅在指定调试时间打开 IRWST 隔离通道";
    parameter SI.Time t_IRWST_debug=1300
      "仅 IRWST 调试开启时间";
    parameter SI.Time IRWST_delay_after_ADS4=482
      "论文给出的 ADS-4 动作到 IRWST 有效注入延迟";
    parameter SI.Time IRWST_delay_after_ADS4_largeBreak=315
      "6 inch 工况 ADS-4 动作后 IRWST 有效注入延迟";
    parameter SI.Time IRWST_delay_after_ADS4_mediumBreak=427
      "4 inch 工况 ADS-4 动作后 IRWST 有效注入延迟";
    parameter SI.Time IRWST_open_time=60
      "等效 IRWST 重力注入通道开启斜坡时间";

    // ============================================================
    // 本地测量输入
    // ============================================================
    Modelica.Blocks.Routing.RealPassThrough Q_total_bus
      "从 sensorBus 读取 Q_total"
      annotation (Placement(transformation(extent={{-72,70},{-52,90}})));

    Modelica.Blocks.Routing.RealPassThrough T_Core_Inlet_bus
      "从 sensorBus 读取堆芯入口温度"
      annotation (Placement(transformation(extent={{-72,52},{-52,72}})));

    Modelica.Blocks.Routing.RealPassThrough T_Core_Outlet_bus
      "从 sensorBus 读取堆芯出口温度"
      annotation (Placement(transformation(extent={{-72,34},{-52,54}})));

    Modelica.Blocks.Routing.RealPassThrough RCS_pressurizer_bus
      "从 sensorBus 读取稳压器压力"
      annotation (Placement(transformation(extent={{-72,16},{-52,36}})));

    Modelica.Blocks.Routing.RealPassThrough CMT_level_bus
      "从 sensorBus 读取 CMT 液位"
      annotation (Placement(transformation(extent={{-72,-2},{-52,18}})));
    Modelica.Blocks.Routing.RealPassThrough CMT_mass_frac_bus
      "从 sensorBus 读取稳健的 CMT 剩余质量比例"
      annotation (Placement(transformation(extent={{-72,-20},{-52,0}})));
    Modelica.Blocks.Routing.RealPassThrough ACC_mass_frac_bus
      "从 sensorBus 读取有限 ACC 剩余质量比例"
      annotation (Placement(transformation(extent={{-72,-38},{-52,-18}})));
    // ============================================================
    // 内部信号
    // ============================================================
    Modelica.Blocks.Sources.RealExpression Tavg_meas(
      y=0.5*(T_Core_Inlet_bus.y + T_Core_Outlet_bus.y))
      annotation (Placement(transformation(extent={{-36,42},{-16,58}})));

    Boolean breakSignal;
    discrete Boolean tripSignal(start=false, fixed=true);
    discrete Boolean S_signal(start=false, fixed=true);

    discrete SI.Time t_trip_actual(start=1e99, fixed=true);
    discrete SI.Time t_S_actual(start=1e99, fixed=true);
    discrete Boolean ADS1_signal(start=false, fixed=true);
    discrete SI.Time t_ADS1_actual(start=1e99, fixed=true);
    discrete Boolean ADS4_signal(start=false, fixed=true);
    discrete SI.Time t_ADS4_actual(start=1e99, fixed=true);
    discrete Boolean largeBreakSignal(start=false, fixed=true);
    discrete Boolean mediumBreakSignal(start=false, fixed=true);

    SI.Time time_after_S;
    Real largeBreakWeight(min=0, max=1)
      "大破口逻辑权重，用于 DVI/ADS 时序插值";
    Real mediumBreakWeight(min=0, max=1)
      "4 inch 中等破口逻辑权重，用于 ADS/IRWST 时序插值";
    Real CMT_opening_during_ACC_effective(min=0, max=1)
      "ACC 注入期间实际使用的 CMT 等效开度";
    SI.PressureDifference dp_ACC_check_effective
      "实际使用的 ACC 止回阀等效开启压差";
    Real ADS123_mass_frac_effective(min=0, max=1)
      "实际使用的 ADS123 CMT 质量触发比例";
    Real ADS4_mass_frac_effective(min=0, max=1)
      "实际使用的 ADS4 CMT 质量触发比例";
    SI.Time ADS2_delay_after_ADS1_effective
      "实际使用的 ADS-1 后 ADS-2 动作延迟";
    SI.Time ADS3_delay_after_ADS2_effective
      "实际使用的 ADS-2 后 ADS-3 动作延迟";
    SI.Time ADS4_delay_after_ADS3_effective
      "实际使用的 ADS-3 后 ADS-4 动作延迟";
    SI.Time IRWST_delay_after_ADS4_effective
      "实际使用的 ADS-4 后 IRWST 注入延迟";
    parameter Real largeBreakWeight_byDiameter(min=0, max=1)=
        min(1, max(0, (data.D_break - D_large_break_start)/
        (D_large_break_full - D_large_break_start)))
      "按 CS.data.D_break 计算的大破口权重";
    parameter Real mediumBreakWeight_byDiameter(min=0, max=1)=max(0, min(1,
        1 - abs(data.D_break - D_large_break_start)/
        (D_large_break_full - D_large_break_start)))
      "按破口直径计算的 4 inch 权重，用于破口开启时间整形";
    parameter SI.Time break_open_time_effective=
        break_open_time + mediumBreakWeight_byDiameter*
        (break_open_time_medium - break_open_time) + largeBreakWeight_byDiameter*
        (break_open_time_large - break_open_time)
      "随破口尺寸变化的冷管段破口开启时间";

    // ============================================================
    // 指令表达式
    // ============================================================

    Modelica.Blocks.Sources.RealExpression coldBreak_opening_cmd(y=if time <
          t_break then 0 else min(1, (time - t_break)/break_open_time_effective))
      annotation (Placement(transformation(extent={{20,76},{42,92}})));

    Modelica.Blocks.Sources.RealExpression reactivity_cmd(
      y=if tripSignal then
          (if shutdown_reactivity_ramp_time <= 0 then
             shutdown_reactivity
           else
             max(shutdown_reactivity,
               reactivity_bias + (shutdown_reactivity - reactivity_bias)*
               min(1, (time - t_trip_actual)/shutdown_reactivity_ramp_time)))
        else
          min(
            reactivity_max,
            max(
              1.50e-3,
              reactivity_bias
              + (if use_CR_control then
                   K_CR*(Q_set - Q_total_bus.y)/Q_set
                 else
                   0))))
      annotation (Placement(transformation(extent={{20,64},{42,80}})));

    Modelica.Blocks.Sources.RealExpression SGpump_cmd(
      y=if S_signal and use_SG_coastdown then
          SGpump_bias*(1 - (1 - SG_coastdown_floor_frac)*min(1,
          time_after_S/SG_coastdown_time))
        else
          min(
            SGpump_max,
            max(
              SGpump_min,
              SGpump_bias
              + (if use_SGpump_control then
                   K_SG*(Tavg_meas.y - Tavg_set)
                 else
                   0))))
      annotation (Placement(transformation(extent={{20,52},{42,68}})));

    Modelica.Blocks.Sources.RealExpression FWpump_cmd(y=if
          use_FW_isolation and S_signal and
          time_after_S >= FW_delay_after_S then FWpump_bias*(1 -
          (1 - FW_flow_frac_min)*min(1, (time_after_S -
          FW_delay_after_S)/FW_close_time)) else min(FWpump_max,
          max(FWpump_min, FWpump_bias)))
      annotation (Placement(transformation(extent={{20,40},{42,56}})));

    Modelica.Blocks.Sources.RealExpression MSIV_opening_cmd(
      y=if use_MS_isolation and S_signal and time_after_S >= MSIV_delay_after_S
        then MSIV_opening_min + (1 - MSIV_opening_min)*max(0,
          1 - (time_after_S - MSIV_delay_after_S)/MSIV_close_time)
        else 1)
      "主蒸汽隔离阀开度指令：正常全开，S 信号后延迟关闭"
      annotation (Placement(transformation(extent={{20,80},{42,96}})));

    Modelica.Blocks.Sources.RealExpression RCPpump_cmd(y=if S_signal and
          time_after_S >= RCP_delay_after_S then data.m_flow_single_nominal*max(
          RCP_flow_frac_min, exp(-(time_after_S - RCP_delay_after_S)/coastdown_tau))
           else data.m_flow_single_nominal)
      annotation (Placement(transformation(extent={{20,28},{42,44}})));

    Modelica.Blocks.Sources.RealExpression PZRheater_cmd(
      y=if S_signal then
          0
        else
          min(
            PZRheater_max,
            max(
              PZRheater_min,
              PZRheater_bias
              + (if use_PZRheater_control and RCS_pressurizer_bus.y < p_pzr_set then
                   K_PZRheater*(p_pzr_set - RCS_pressurizer_bus.y)
                 else
                   0))))
      annotation (Placement(transformation(extent={{20,16},{42,32}})));

    parameter Real CMT_opening_before_ADS1(min=0, max=1)=0.35
      "ADS 前 CMT 等效水力开度，用于保持已校准的约 35 kg/s 阀门能力";
    parameter Real CMT_opening_max=1
      "ADS-1 降压开始后 CMT 注入通道全开";
    parameter SI.Time CMT_post_ADS4_close_time=30
      "ADS-4 动作后 CMT 排空完成的等效斜坡时间";

    Modelica.Blocks.Sources.RealExpression CMT_INJ_opening_cmd(
      y=if not S_signal or time_after_S < CMT_delay_after_S then
          0
        else
          (if ADS1_signal then CMT_opening_max else CMT_opening_before_ADS1)*min(
            1,
            (time_after_S - CMT_delay_after_S)/CMT_open_time)*
            (if ADS1_signal then
               1
             else
               (1 - (1 - CMT_opening_during_ACC_effective)*
                 noEvent(min(1, max(0,
                   (data.p_ACC_start - dp_ACC_check_effective -
                    RCS_pressurizer_bus.y)/dp_ACC_open_band)))*
                 noEvent(min(1, max(0,
                   (ACC_mass_frac_bus.y - ACC_inventory_active_min)/
                   ACC_inventory_transition)))))*
            (if ADS4_signal then
               noEvent(max(0,
                 1 - (time - t_ADS4_actual)/CMT_post_ADS4_close_time))
             else
               1))
      annotation (Placement(transformation(extent={{20,8},{42,24}})));

    Modelica.Blocks.Sources.RealExpression PRHR_opening_cmd(
      y=if not S_signal or time_after_S < PRHR_delay_after_S then
          0
        else
          min(1, (time_after_S - PRHR_delay_after_S)/PRHR_open_time))
      annotation (Placement(transformation(extent={{20,-4},{42,12}})));

    parameter Real ACC_opening_max = 1.0
      "满足止回压差条件后 ACC 隔离通道的正常全开开度";
    parameter Real ACC_opening_max_largeBreak(min=0, max=1)=1.0
      "大破口工况下 ACC 隔离通道开度限值";

    // S 信号打开隔离通道。压力条件表示
    // 安注箱止回阀、等效高差和管线损失。
    Modelica.Blocks.Sources.RealExpression ACC_opening_cmd(
      y=if not S_signal then
          0
        else
          (ACC_opening_max + largeBreakWeight*(ACC_opening_max_largeBreak - ACC_opening_max))*min(1, time_after_S/ACC_open_time)*
            min(1, max(0,
              (data.p_ACC_start - dp_ACC_check_effective -
               RCS_pressurizer_bus.y)/dp_ACC_open_band)))
      annotation (Placement(transformation(extent={{20,-16},{42,0}})));

    Modelica.Blocks.Sources.RealExpression ADS123_relief_opening_cmd(
      y=noEvent(
          if use_ADS_time_debug and S_signal and time >= t_ADS123_debug then
            (1.0/3.0)*(
              min(1, (time - t_ADS123_debug)/ADS_open_time) +
              min(1, max(0, (time - t_ADS123_debug -
                ADS2_delay_after_ADS1_effective)/ADS_open_time)) +
              min(1, max(0, (time - t_ADS123_debug -
                ADS2_delay_after_ADS1_effective - ADS3_delay_after_ADS2_effective)/
                ADS_open_time)))
          else if ADS1_signal then
            (1.0/3.0)*(
              min(1, (time - t_ADS1_actual)/ADS_open_time) +
              min(1, max(0, (time - t_ADS1_actual -
                ADS2_delay_after_ADS1_effective)/ADS_open_time)) +
              min(1, max(0, (time - t_ADS1_actual -
                ADS2_delay_after_ADS1_effective - ADS3_delay_after_ADS2_effective)/
                ADS_open_time)))
          else 0))
      "ADS-1/2/3 等效阀分级开启"
      annotation (Placement(transformation(extent={{20,-36},{42,-20}})));
    Modelica.Blocks.Sources.RealExpression ADS4_opening_cmd(
      y=if ADS4_signal then
          noEvent(min(1, max(0, (time - t_ADS4_actual)/ADS4_open_time)))
        else 0)
      "同时满足库存和 ADS-3 延迟许可后，ADS-4 阀开启"
      annotation (Placement(transformation(extent={{20,-48},{42,-32}})));
    Modelica.Blocks.Sources.RealExpression IRWST_opening_cmd(
      y=if use_IRWST_time_debug and time >= t_IRWST_debug then
          noEvent(min(1, max(0, (time - t_IRWST_debug)/IRWST_open_time)))
        else if ADS4_signal and time >= t_ADS4_actual + IRWST_delay_after_ADS4_effective then
          noEvent(min(1, max(0,
            (time - t_ADS4_actual - IRWST_delay_after_ADS4_effective)/IRWST_open_time)))
        else 0)
      "等效 IRWST 重力注入通道延迟开启"
      annotation (Placement(transformation(extent={{20,-60},{42,-44}})));

  equation
    // 传感器总线连接
    connect(sensorBus.Q_total, Q_total_bus.u)
      annotation (Line(points={{-29.9,-99.9},{-84,-99.9},{-84,80},{-74,80}},
        color={255,204,51}, pattern=LinePattern.Dash));
    connect(sensorBus.T_Core_Inlet, T_Core_Inlet_bus.u)
      annotation (Line(points={{-29.9,-99.9},{-84,-99.9},{-84,62},{-74,62}},
        color={255,204,51}, pattern=LinePattern.Dash));
    connect(sensorBus.T_Core_Outlet, T_Core_Outlet_bus.u)
      annotation (Line(points={{-29.9,-99.9},{-84,-99.9},{-84,44},{-74,44}},
        color={255,204,51}, pattern=LinePattern.Dash));
    connect(sensorBus.RCS_pressurizer, RCS_pressurizer_bus.u)
      annotation (Line(points={{-30,-100},{-84,-100},{-84,26},{-74,26}},
        color={255,204,51}, pattern=LinePattern.Dash));
    connect(sensorBus.CMT_Level, CMT_level_bus.u)
      annotation (Line(points={{-29.9,-99.9},{-50,-99.9},{-50,8},{-74,8}},
                                                  color={255,204,51},
        pattern=LinePattern.Dash));
    connect(sensorBus.CMT_MassFraction, CMT_mass_frac_bus.u)
      annotation (Line(points={{-29.9,-99.9},{-74,-99.9},{-74,-10}},
        color={255,204,51}, pattern=LinePattern.Dash));
    connect(sensorBus.ACC_MassFraction, ACC_mass_frac_bus.u)
      annotation (Line(points={{-29.9,-99.9},{-74,-99.9},{-74,-28}},
        color={255,204,51}, pattern=LinePattern.Dash));
    // 事故逻辑
    breakSignal = time >= t_break;

    when breakSignal and
        (RCS_pressurizer_bus.y <= p_trip or
         (use_S_time_debug and time >= t_S_debug)) then
      tripSignal = true;
      t_trip_actual = time;
    end when;

    when breakSignal and
        (RCS_pressurizer_bus.y <= p_S or (use_S_time_debug and time >= t_S_debug)) then
      S_signal = true;
      t_S_actual = time;
    end when;

    when S_signal and time - t_S_actual <= large_break_detect_window and
        RCS_pressurizer_bus.y <= p_large_break_detect then
      largeBreakSignal = true;
    end when;

    when S_signal and not pre(largeBreakSignal) and
        time - t_S_actual <= medium_break_detect_window and
        RCS_pressurizer_bus.y <= p_medium_break_detect then
      mediumBreakSignal = true;
    end when;

    when not pre(ADS1_signal) and S_signal and (
        CMT_mass_frac_bus.y <= ADS123_mass_frac_effective or
        (mediumBreakSignal and RCS_pressurizer_bus.y <= p_ADS123_mediumBreak)) then
      ADS1_signal = true;
      t_ADS1_actual = time;
    end when;

    when not pre(ADS4_signal) and S_signal and (
        (use_ADS4_physical and ADS1_signal and
         time >= t_ADS1_actual + ADS2_delay_after_ADS1_effective +
           ADS3_delay_after_ADS2_effective + ADS4_delay_after_ADS3_effective and
         CMT_mass_frac_bus.y <= ADS4_mass_frac_effective) or
        (use_ADS_time_debug and time >= t_ADS4_debug)) then
      ADS4_signal = true;
      t_ADS4_actual = time;
    end when;

    time_after_S = if S_signal then time - t_S_actual else 0;
    largeBreakWeight = if largeBreakSignal then 1 else largeBreakWeight_byDiameter;
    mediumBreakWeight = if mediumBreakSignal and not largeBreakSignal then 1 else 0;
    CMT_opening_during_ACC_effective =
      CMT_opening_during_ACC + largeBreakWeight*
      (CMT_opening_during_ACC_largeBreak - CMT_opening_during_ACC);
    dp_ACC_check_effective =
      data.dp_ACC_check + largeBreakWeight*
      (dp_ACC_check_largeBreak - data.dp_ACC_check);
    ADS123_mass_frac_effective =
      data.ADS123_mass_frac + largeBreakWeight*
      (ADS123_mass_frac_largeBreak - data.ADS123_mass_frac) +
      mediumBreakWeight*(ADS123_mass_frac_mediumBreak - data.ADS123_mass_frac);
    ADS4_mass_frac_effective =
      data.ADS4_mass_frac + largeBreakWeight*
      (ADS4_mass_frac_largeBreak - data.ADS4_mass_frac) +
      mediumBreakWeight*(ADS4_mass_frac_mediumBreak - data.ADS4_mass_frac);
    ADS2_delay_after_ADS1_effective =
      ADS2_delay_after_ADS1 + largeBreakWeight*
      (ADS2_delay_after_ADS1_largeBreak - ADS2_delay_after_ADS1);
    ADS3_delay_after_ADS2_effective =
      ADS3_delay_after_ADS2 + largeBreakWeight*
      (ADS3_delay_after_ADS2_largeBreak - ADS3_delay_after_ADS2);
    ADS4_delay_after_ADS3_effective =
      ADS4_delay_after_ADS3 + largeBreakWeight*
      (ADS4_delay_after_ADS3_largeBreak - ADS4_delay_after_ADS3) +
      mediumBreakWeight*(ADS4_delay_after_ADS3_mediumBreak - ADS4_delay_after_ADS3);
    IRWST_delay_after_ADS4_effective =
      IRWST_delay_after_ADS4 + largeBreakWeight*
      (IRWST_delay_after_ADS4_largeBreak - IRWST_delay_after_ADS4) +
      mediumBreakWeight*(IRWST_delay_after_ADS4_mediumBreak - IRWST_delay_after_ADS4);

    // 执行器总线连接
    connect(coldBreak_opening_cmd.y, actuatorBus.coldBreak_opening)
      annotation (Line(points={{43.1,84},{90,84},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(reactivity_cmd.y, actuatorBus.reactivity_ControlRod)
      annotation (Line(points={{43.1,72},{90,72},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(SGpump_cmd.y, actuatorBus.SGpump_m_flow)
      annotation (Line(points={{43.1,60},{90,60},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(FWpump_cmd.y, actuatorBus.FWpump_m_flow)
      annotation (Line(points={{43.1,48},{90,48},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(MSIV_opening_cmd.y, actuatorBus.MSIV_opening)
      annotation (Line(points={{43.1,88},{90,88},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(RCPpump_cmd.y, actuatorBus.RCPpump_m_flow)
      annotation (Line(points={{43.1,36},{90,36},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(PZRheater_cmd.y, actuatorBus.Q_flow_liquidHeater)
      annotation (Line(points={{43.1,24},{90,24},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(CMT_INJ_opening_cmd.y, actuatorBus.CMT_INJ_opening)
      annotation (Line(points={{43.1,16},{30.1,16},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(PRHR_opening_cmd.y, actuatorBus.PRHR_opening)
      annotation (Line(points={{43.1,4},{30.1,4},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(ACC_opening_cmd.y, actuatorBus.ACC_opening)
      annotation (Line(points={{43.1,-8},{30.1,-8},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(ADS123_relief_opening_cmd.y, actuatorBus.ADS123_relief_opening)
      annotation (Line(points={{43.1,-28},{30.1,-28},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(ADS4_opening_cmd.y, actuatorBus.ADS4_relief_opening)
      annotation (Line(points={{43.1,-40},{30.1,-40},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(IRWST_opening_cmd.y, actuatorBus.IRWST_opening)
      annotation (Line(points={{43.1,-52},{30.1,-52},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
  annotation (
    defaultComponentName="PHS_CS",
    Icon(coordinateSystem(extent={{-100,-100},{100,100}}),
      graphics={
        Text(
          extent={{-90,30},{90,-30}},
          textString="SBLOCA 二阶段控制")}),
    Diagram(coordinateSystem(extent={{-100,-100},{100,100}})));
  end CS_SBLOCA_Stage2;

  model breakmodel

    Fluid.FittingsAndResistances.TeeJunctionVolume coldBreakDischargeSplit(
      redeclare package Medium = Medium_PHTS,
      V=V_coldBreakDischargeSplit,
      p_start=p_nominal,
      T_start=T_core_inlet_nominal,
      showName=false) annotation (Placement(transformation(
          extent={{4,4},{-4,-4}},
          rotation=90,
          origin={-38,-46})));
    Fluid.Valves.ValveVaporizing coldBreakValve(
      redeclare package Medium = Medium_PHTS,
      CvData=Modelica.Fluid.Types.CvTypes.Av,
      Av=Av_break_flash_effective,
      allowFlowReversal=false,
      checkValve=true,
      dp_nominal=p_nominal - 101325,
      m_flow_nominal=m_flow_break_regularization,
      Fl_nominal=0.9) annotation (Placement(transformation(
          extent={{-5,5},{5,-5}},
          rotation=-90,
          origin={-48,-65})));
    Fluid.Valves.ValveIncompressible coldBreakValve_twoPhase(
      redeclare package Medium = Medium_PHTS,
      CvData=Modelica.Fluid.Types.CvTypes.Av,
      Av=Av_break_twophase_effective,
      allowFlowReversal=false,
      checkValve=true,
      dp_nominal=p_nominal - 101325,
      m_flow_nominal=m_flow_break_regularization) annotation (Placement(
          transformation(
          extent={{-5,5},{5,-5}},
          rotation=-90,
          origin={-24,-65})));
    Fluid.FittingsAndResistances.TeeJunctionVolume coldBreakTwoPhaseSplit(
      redeclare package Medium = Medium_PHTS,
      V=max(1e-6, 0.1*V_coldBreakDischargeSplit),
      p_start=p_nominal,
      T_start=T_core_inlet_nominal,
      showName=false) if use_late_twophase_branch annotation (Placement(transformation(
          extent={{4,4},{-4,-4}},
          rotation=90,
          origin={-24,-50})));
    Fluid.Valves.ValveIncompressible coldBreakValve_twoPhaseLate(
      redeclare package Medium = Medium_PHTS,
      CvData=Modelica.Fluid.Types.CvTypes.Av,
      Av=max(1e-12, k_break_twophase_late_boost_Av*Av_break),
      allowFlowReversal=false,
      checkValve=true,
      filteredOpening=true,
      riseTime=20,
      leakageOpening=1e-8,
      dp_nominal=p_nominal - 101325,
      m_flow_nominal=m_flow_break_regularization) if use_late_twophase_branch annotation (Placement(
          transformation(
          extent={{-5,5},{5,-5}},
          rotation=-90,
          origin={-6,-65})));
    Modelica.Fluid.Sources.Boundary_pT containmentSink(
      redeclare package Medium = Medium_PHTS,
      p=101325,
      T=322.15,
      nPorts=3) annotation (Placement(transformation(
          extent={{-5,-5},{5,5}},
          rotation=90,
          origin={-34,-99})));
    BaseClasses.RealExpression_NoName breakTwoPhaseWeight
      annotation (Placement(transformation(extent={{-126,-104},{-98,-88}})));
    BaseClasses.RealExpression_NoName breakFlashWeight(y=(1 - twoPhaseWeight)*flashBoost*flashForcedDecay)
      annotation (Placement(transformation(extent={{-126,-90},{-98,-74}})));
    Modelica.Blocks.Math.Product coldBreakVaporizingOpening
      annotation (Placement(transformation(extent={{-70,-68},{-62,-60}})));
    Modelica.Blocks.Math.Product coldBreakTwoPhaseOpening
      annotation (Placement(transformation(extent={{-70,-94},{-62,-86}})));
    Modelica.Blocks.Math.Product coldBreakTwoPhaseLateOpening
      annotation (Placement(transformation(extent={{-70,-114},{-62,-106}})));
    replaceable package Medium_PHTS =
                          Modelica.Media.Water.StandardWater
      "一回路冷却剂介质" annotation (Dialog(enable=false));
    parameter SI.Pressure p_nominal=15.5e6
      "由父模型传入的一回路名义压力";
    parameter SI.Temperature T_core_inlet_nominal=550
      "由父模型传入的堆芯入口名义温度";
    parameter SI.MassFlowRate m_flow_break_regularization=10
      "由父模型传入的破口阀正则化质量流量";
    parameter SI.Area Av_break=1e-4
      "由父模型传入的冷管段破口有效面积";
    parameter SI.Length D_break=0.1016
      "由父模型传入的冷管段破口直径";

    parameter Real k_break_flash_Av_small(min=0)=1
      "由父模型传入的小破口早期闪蒸 Av 倍率";
    parameter Real k_break_flash_Av_medium(min=0)=1
      "由父模型传入的中等破口早期闪蒸 Av 倍率";
    parameter Real k_break_flash_Av_large(min=0)=1
      "由父模型传入的大破口早期闪蒸 Av 倍率";
    parameter Real k_break_twophase_Av_small(min=0)=1
      "由父模型传入的小破口两相 Av 倍率";
    parameter Real k_break_twophase_Av_medium(min=0)=1
      "由父模型传入的中等破口两相 Av 倍率";
    parameter Real k_break_twophase_Av_large(min=0)=1
      "由父模型传入的大破口两相 Av 倍率";
    parameter Real k_break_twophase_Av(min=0)=1
      "由父模型传入的默认两相 Av 倍率";
    parameter Real k_break_twophase_late_boost_Av(min=0)=0
      "由父模型传入的仅 2 inch 后期两相并联阀 Av 倍率";
    parameter Boolean use_late_twophase_branch=false
      "是否启用后期两相物理并联支路";
    parameter Real  V_coldBreakDischargeSplit=0.05
                                                  "冷管段破口排放分流容积";
    parameter Boolean use_flash_forced_decay=false
      "是否在指定时间后强制汽化破口阀开度衰减";
    parameter SI.Time flash_forced_decay_start=520
      "强制汽化阀衰减开始时间";
    parameter SI.Time flash_forced_decay_full=650
      "强制汽化阀衰减完成时间";
    parameter Real flash_forced_decay_floor(min=0, max=1)=0.0
      "强制汽化阀衰减后的最小倍率";

    parameter SI.Area Av_break_flash_effective=k_break_flash_Av_effective*Av_break
      "汽化支路使用的早期闪蒸破口有效 Av";
    parameter SI.Area Av_break_twophase_effective=k_break_twophase_Av_effective*Av_break
      "压力校准支路使用的两相破口有效 Av";
    parameter Real k_break_flash_Av_effective(min=0)=
        breakSmallWeight*k_break_flash_Av_small +
        breakMediumWeight*k_break_flash_Av_medium +
        breakLargeWeight*k_break_flash_Av_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1
      "随破口尺寸变化的早期闪蒸破口倍率";
    parameter Real k_break_twophase_Av_effective(min=0)=
        breakSmallWeight*k_break_twophase_Av_small +
        breakMediumWeight*k_break_twophase_Av_medium +
        breakLargeWeight*k_break_twophase_Av_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*
        k_break_twophase_Av
      "随破口尺寸变化的后期两相破口倍率";
    parameter Real breakSmallWeight(min=0, max=1)=max(0, min(1,
        (0.1016 - D_break)/(0.1016 - 0.0508)))
      "2 inch 压力校准分支权重";
    parameter Real breakMediumWeight(min=0, max=1)=max(0, min(1,
        1 - abs(D_break - 0.1016)/0.0508))
      "以 4 inch 为中心的压力校准分支权重";
    parameter Real breakLargeWeight(min=0, max=1)=max(0, min(1,
        (D_break - 0.1016)/(0.1524 - 0.1016)))
      "6 inch 及以上破口工况权重";
    Real flashForcedDecay
      "用于淡出汽化破口阀支路的倍率";
    Fluid.Interfaces.FluidPort_State port_b(redeclare package Medium =
          Medium_PHTS) annotation (Placement(transformation(rotation=0, extent={{40,91},
              {78,121}}),iconTransformation(extent={{88,-17},{102,-4}})));
    Modelica.Blocks.Interfaces.RealInput u1 annotation (Placement(transformation(
            rotation=0, extent={{-260,45},{-220,75}}), iconTransformation(extent={{-260,45},
              {-220,75}})));
    Modelica.Blocks.Interfaces.RealInput flashBoost
      "由父模型传入的早期闪蒸增强信号"
      annotation (Placement(transformation(rotation=0, extent={{-260,0},{-220,30}}),
          iconTransformation(extent={{-260,0},{-220,30}})));
    Modelica.Blocks.Interfaces.RealInput twoPhaseWeight
      "由父模型传入的两相破口支路权重"
      annotation (Placement(transformation(rotation=0, extent={{-260,-40},{-220,-10}}),
          iconTransformation(extent={{-260,-40},{-220,-10}})));
    Modelica.Blocks.Interfaces.RealInput lateTwoPhaseWeight
      "由父模型传入的额外后期两相破口支路权重"
      annotation (Placement(transformation(rotation=0, extent={{-260,-76},{-220,-46}}),
          iconTransformation(extent={{-260,-76},{-220,-46}})));
    BaseClasses.RealExpression_NoName twoPhaseOpeningWeight(
      y=twoPhaseWeight)
      "两相支路开度指令";
  equation
    flashForcedDecay = noEvent(if not use_flash_forced_decay then 1 else
      if time <= flash_forced_decay_start then 1 else
      if time >= flash_forced_decay_full then flash_forced_decay_floor else
      1 - (1 - flash_forced_decay_floor)*(time - flash_forced_decay_start)/
        max(1.0, flash_forced_decay_full - flash_forced_decay_start));

    connect(coldBreakDischargeSplit.port_2,coldBreakValve. port_a)
      annotation (Line(points={{-38,-50},{-42,-50},{-42,-60},{-48,-60}},
                                                   color={0,127,255}));
    if use_late_twophase_branch then
      connect(coldBreakDischargeSplit.port_3,coldBreakTwoPhaseSplit. port_1)
        annotation (Line(points={{-34,-46},{-24,-46}},   color={0,127,255}));
      connect(coldBreakTwoPhaseSplit.port_2,coldBreakValve_twoPhase. port_a)
        annotation (Line(points={{-24,-54},{-24,-60}},   color={0,127,255}));
      connect(coldBreakTwoPhaseSplit.port_3,coldBreakValve_twoPhaseLate. port_a)
        annotation (Line(points={{-20,-50},{-6,-50},{-6,-60}},  color={0,127,255}));
    else
      connect(coldBreakDischargeSplit.port_3,coldBreakValve_twoPhase. port_a)
        annotation (Line(points={{-34,-46},{-34,-38},{-14,-38},{-14,-56},{-16,-56},
              {-16,-60},{-24,-60}},                             color={0,127,255}));
    end if;
    connect(coldBreakValve.port_b,containmentSink. ports[1])
      annotation (Line(points={{-48,-70},{-48,-88},{-33.3333,-88},{-33.3333,-94}},
                                                   color={0,127,255}));
    connect(coldBreakValve_twoPhase.port_b,containmentSink. ports[2])
      annotation (Line(points={{-24,-70},{-24,-94},{-34,-94}},
        color={0,127,255}));
    if use_late_twophase_branch then
      connect(coldBreakValve_twoPhaseLate.port_b,containmentSink. ports[3])
        annotation (Line(points={{-6,-70},{-6,-88},{-34.6667,-88},{-34.6667,-94}},
                                                                  color={0,127,255}));
    end if;
    connect(breakFlashWeight.y,coldBreakVaporizingOpening. u2) annotation (Line(
        points={{-96.6,-82},{-76,-82},{-76,-66.4},{-70.8,-66.4}},   color={0,0,127},
        pattern=LinePattern.Dash));
    connect(coldBreakVaporizingOpening.y,coldBreakValve. opening) annotation (
        Line(points={{-61.6,-64},{-56.8,-64},{-56.8,-65},{-52,-65}},
                                                                  color={0,0,127},
        pattern=LinePattern.Dash));
    connect(twoPhaseOpeningWeight.y,coldBreakTwoPhaseOpening. u2);
    connect(coldBreakTwoPhaseOpening.y,coldBreakValve_twoPhase. opening)
      annotation (Line(points={{-61.6,-90},{-36,-90},{-36,-65},{-28,-65}},
                                                                color={0,0,127},
        pattern=LinePattern.Dash));
    if use_late_twophase_branch then
      connect(coldBreakTwoPhaseLateOpening.y,coldBreakValve_twoPhaseLate. opening)
        annotation (Line(points={{-61.6,-110},{-18,-110},{-18,-74},{-16,-74},{-16,
              -65},{-10,-65}},                                    color={0,0,127},
          pattern=LinePattern.Dash));
    end if;
    connect(port_b, coldBreakDischargeSplit.port_1) annotation (Line(points={{59,106},
            {59,-36},{-38,-36},{-38,-42}},       color={0,127,255}));
    connect(u1, coldBreakTwoPhaseOpening.u1) annotation (Line(points={{-240,60},{-76,
            60},{-76,-87.6},{-70.8,-87.6}},        color={111,216,99}));
    connect(u1, coldBreakTwoPhaseLateOpening.u1) annotation (Line(points={{-240,60},
            {-76,60},{-76,-107.6},{-70.8,-107.6}},       color={111,216,99}));
    connect(lateTwoPhaseWeight, coldBreakTwoPhaseLateOpening.u2) annotation (Line(
        points={{-240,-61},{-240,-62},{-76,-62},{-76,-112.4},{-70.8,-112.4}},
                                                                    color={0,0,127},
        pattern=LinePattern.Dash));
    connect(u1, coldBreakVaporizingOpening.u1) annotation (Line(points={{-240,60},
            {-76,60},{-76,-61.6},{-70.8,-61.6}},         color={111,216,99}));
  annotation (
    Diagram(coordinateSystem(extent={{-240,-160},{160,140}})),
    Icon(
      coordinateSystem(extent={{-240,-160},{160,140}}, preserveAspectRatio=false),
      graphics={
        Rectangle(
          extent={{-170,50},{90,-80}},
          lineColor={95,95,95},
          fillColor={245,245,245},
          fillPattern=FillPattern.Solid,
          borderPattern=BorderPattern.Raised),
        Rectangle(
          extent={{-150,12},{-18,-28}},
          lineColor={0,85,170},
          fillColor={0,127,255},
          fillPattern=FillPattern.HorizontalCylinder),
        Rectangle(
          extent={{30,12},{78,-28}},
          lineColor={0,85,170},
          fillColor={0,127,255},
          fillPattern=FillPattern.HorizontalCylinder),
        Ellipse(
          extent={{-158,13},{-142,-29}},
          lineColor={0,85,170},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{70,13},{86,-29}},
          lineColor={0,85,170},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Polygon(
          points={{-18,12},{-2,38},{8,5},{30,12},{18,-10},{30,-28},{2,-18},{-18,-28},{-8,-6},{-18,12}},
          lineColor={180,0,0},
          fillColor={255,85,85},
          fillPattern=FillPattern.Solid),
        Line(
          points={{6,-18},{-8,-56}},
          color={0,127,255},
          thickness=0.5),
        Line(
          points={{10,-14},{20,-58}},
          color={0,127,255},
          thickness=0.5),
        Line(
          points={{14,-8},{44,-48}},
          color={0,127,255},
          thickness=0.5),
        Ellipse(
          extent={{-14,-64},{-4,-54}},
          lineColor={0,127,255},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{16,-66},{28,-54}},
          lineColor={0,127,255},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{42,-54},{54,-42}},
          lineColor={0,127,255},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Text(
          extent={{-165,-88},{85,-112}},
          textColor={180,0,0},
            textString="管道破口"),
        Text(
          extent={{-227,18},{-182,-2}},
          textColor={0,128,0},
          textString="开启"),
        Line(
          points={{-230,-10},{-180,-10}},
          color={111,216,99},
          pattern=LinePattern.Dash),
        Polygon(
          points={{-170,-10},{-184,-2},{-184,-18},{-170,-10}},
          lineColor={111,216,99},
          fillColor={111,216,99},
          fillPattern=FillPattern.Solid),
        Text(
          extent={{76,26},{151,6}},
          textColor={0,85,170},
          textString="RCS"),
        Text(
          extent={{-160,75},{80,52}},
          textColor={70,70,70},
          textString="冷管段破裂")}));
  end breakmodel;

  model CriticalTwoPhaseBreak_Lite
    "轻量化破口两相临界流模型：用于替代经验式三阀破口模型"

    import      Modelica.Units.SI;

    replaceable package Medium_PHTS = Modelica.Media.Water.StandardWater
      "一回路介质，默认使用 IF97 水/蒸汽";

    //============================================================
    // 接口
    //============================================================

    TRANSFORM.Fluid.Interfaces.FluidPort_State port_b(
      redeclare package Medium = Medium_PHTS)
      "破口上游端口，连接到冷管段/破口位置"
       annotation (Placement(transformation(rotation=0, extent={{40,91},
              {78,121}}),iconTransformation(extent={{88,-17},{102,-4}})));

    Modelica.Blocks.Interfaces.RealInput u1
      "破口开度命令，0=关闭，1=全开"
      annotation (Placement(transformation(
            rotation=0, extent={{-210,19},{-170,49}}), iconTransformation(extent={{-210,19},
              {-170,49}})));

    Modelica.Blocks.Interfaces.RealInput flashBoost
      "保留原模型接口：早期闪蒸增强信号，本模型中作为早期流量修正"
      annotation (Placement(transformation(rotation=0, extent={{-210,-16},{-170,14}}),
          iconTransformation(extent={{-210,-16},{-170,14}})));

    Modelica.Blocks.Interfaces.RealInput twoPhaseWeight
      "保留原模型接口：两相支路权重，本模型中作为两相过渡辅助权重"
       annotation (Placement(transformation(rotation=0, extent={{-210,-52},{-170,-22}}),
          iconTransformation(extent={{-210,-52},{-170,-22}})));

    Modelica.Blocks.Interfaces.RealInput lateTwoPhaseWeight
      "保留原模型接口：后期两相增强权重，本模型中作为后期等效面积修正"
      annotation (Placement(transformation(rotation=0, extent={{-210,-86},{-170,-56}}),
          iconTransformation(extent={{-210,-86},{-170,-56}})));

    //============================================================
    // 与原 breakmodel 兼容的参数
    // 这些参数名字尽量保留，方便你在 AP1000_SBLOCA 里直接替换模型
    //============================================================

    parameter SI.Pressure p_nominal = 15.5e6
      "名义一回路压力";

    parameter SI.Area Av_break = 1e-4
      "破口等效面积，建议由 data.Av_break 或 pi*D_break^2/4 给出";

    parameter SI.Length D_break = 0.1016
      "破口直径，用于判断小/中/大破口权重";

    parameter Real k_break_flash_Av_small(min=0) = 1
      "小破口早期欠冷/闪蒸流量修正系数";

    parameter Real k_break_flash_Av_medium(min=0) = 1
      "中破口早期欠冷/闪蒸流量修正系数";

    parameter Real k_break_flash_Av_large(min=0) = 1
      "大破口早期欠冷/闪蒸流量修正系数";

    parameter Real k_break_twophase_Av_small(min=0) = 1
      "小破口两相阶段流量修正系数";

    parameter Real k_break_twophase_Av_medium(min=0) = 1
      "中破口两相阶段流量修正系数";

    parameter Real k_break_twophase_Av_large(min=0) = 1
      "大破口两相阶段流量修正系数";

    parameter Real k_break_twophase_Av(min=0) = 1
      "默认两相阶段流量修正系数";

    parameter Real k_break_twophase_late_boost_Av(min=0) = 0
      "后期两相增强等效面积系数，建议先设小或设 0";

    parameter Boolean use_late_twophase_branch = false
      "是否启用后期两相增强，本模型中不再创建真实旁路，只作为面积修正";

    parameter Boolean use_flash_forced_decay = false
      "是否强制早期闪蒸能力后期衰减";

    parameter SI.Time flash_forced_decay_start = 520
      "早期闪蒸衰减开始时间";

    parameter SI.Time flash_forced_decay_full = 650
      "早期闪蒸衰减完成时间";

    parameter Real flash_forced_decay_floor(min=0, max=1) = 0.0
      "早期闪蒸衰减后的最低倍率";


    //============================================================
    // 新增物理/数值参数
    //============================================================
    parameter Boolean use_late_break_taper=false
      "是否启用410s之后的破口后期衰减，用于只修正S信号后的破口流量";

    parameter SI.Time late_break_taper_start=410.5
      "破口后期衰减开始时间，建议略晚于S信号时间";

    parameter SI.Time late_break_taper_full=430
      "破口后期衰减完全生效时间";

    parameter Real late_break_taper_floor(
      min=0,
      max=1) = 0.60
      "后期破口流量面积最低倍率，越小则410s后破口流量越小";

    parameter Boolean use_late_break_recovery=true
      "是否启用破口后期恢复，避免破口流量长期过小导致压力平台或回升";

    parameter SI.Time late_break_recover_start=455
      "后期破口能力开始恢复时间";

    parameter SI.Time late_break_recover_full=570
      "后期破口能力完全恢复时间";

    parameter Real late_break_recover_level(
      min=0,
      max=1) = 0.90 "后期恢复后的破口面积倍率";

    parameter SI.Pressure p_down = 101325
      "安全壳/环境压力，简化为常压；后续可改为输入量";

    parameter SI.Temperature T_sink = 322.15
      "安全壳边界温度，仅用于定义反向流出焓";

    parameter Real Cd_liquid(min=0) = 0.85
      "欠冷液体/早期喷放孔板流量系数";

    parameter Real Cd_twophase(min=0) = 0.55
      "两相临界流阶段孔板流量系数";

    parameter Real Gcrit_liquid_ref = 90000
      "名义压力下欠冷液体临界质量通量上限，kg/(m2.s)";

    parameter Real Gcrit_twophase_ref = 30000
      "名义压力下两相临界质量通量上限，kg/(m2.s)";

    parameter Real p_crit_frac(min=0.01, max=1) = 0.55
      "估算喉部临界压力比例，p_star=max(p_down,p_crit_frac*p_up)";

    parameter Real x_twoPhase_full(min=1e-4, max=1) = 0.03
      "汽相质量分数达到该值后，认为基本进入两相临界流控制";

    parameter Real x_max(min=0, max=1) = 0.95
      "汽相质量分数上限，防止接近纯蒸汽导致数值过激";

    parameter Boolean use_chokedLimit = true
      "是否启用临界质量通量上限，建议保持 true";

    parameter SI.Pressure p_min = 1.0e5
      "物性计算压力下限，避免 IF97 低压越界";

    parameter SI.Pressure p_max_sat = 20.0e6
      "饱和物性计算压力上限，避免接近临界点导致数值困难";

    parameter SI.SpecificEnthalpy h_min = 1.0e5
      "焓下限，用于闪蒸判据中的焓保护";

    parameter SI.SpecificEnthalpy h_max = 4.0e6
      "焓上限，用于闪蒸判据中的焓保护";

    parameter Real opening_eps = 1e-8
      "开度小于该值时强制认为破口关闭，保证破口前无泄漏";

    //============================================================
    // 中间变量：破口尺寸权重
    //============================================================

    parameter Real breakSmallWeight(min=0, max=1) =
      max(0, min(1, (0.1016 - D_break)/(0.1016 - 0.0508)))
      "2 inch 小破口权重";

    parameter Real breakMediumWeight(min=0, max=1) =
      max(0, min(1, 1 - abs(D_break - 0.1016)/0.0508))
      "4 inch 中破口权重";

    parameter Real breakLargeWeight(min=0, max=1) =
      max(0, min(1, (D_break - 0.1016)/(0.1524 - 0.1016)))
      "6 inch 及以上大破口权重";

    parameter Real k_flash_effective(min=0) =
      breakSmallWeight*k_break_flash_Av_small +
      breakMediumWeight*k_break_flash_Av_medium +
      breakLargeWeight*k_break_flash_Av_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1
      "按破口尺寸插值得到的早期喷放修正系数";

    parameter Real k_twophase_effective(min=0) =
      breakSmallWeight*k_break_twophase_Av_small +
      breakMediumWeight*k_break_twophase_Av_medium +
      breakLargeWeight*k_break_twophase_Av_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*k_break_twophase_Av
      "按破口尺寸插值得到的两相阶段修正系数";

    //============================================================
    // 诊断变量：建议你仿真时重点画这些
    //============================================================

    SI.Pressure p_up
      "破口上游压力";

    SI.SpecificEnthalpy h_up_raw
      "破口上游原始焓，由 inStream 读取";

    SI.SpecificEnthalpy h_up
      "经过限幅保护后的上游焓，用于闪蒸判据";

    SI.Pressure p_star
      "估算的破口喉部/临界压力";

    Medium_PHTS.SaturationProperties sat_star
      "p_star 对应的饱和状态";

    SI.SpecificEnthalpy h_lsat
      "p_star 下饱和液体焓";

    SI.SpecificEnthalpy h_vsat
      "p_star 下饱和蒸汽焓";

    SI.Density rho_lsat
      "p_star 下饱和液体密度";

    SI.Density rho_vsat
      "p_star 下饱和蒸汽密度";

    Real x_raw
      "未限幅的闪蒸汽相质量分数";

    Real x_flash(min=0, max=1)
      "闪蒸汽相质量分数，0=未闪蒸，1=接近全汽相";

    Real phi_twoPhase(min=0, max=1)
      "两相临界流控制权重，0=液体喷放，1=两相临界流";

    Real opening(min=0, max=1)
      "经过硬关断处理后的实际破口开度";

    Real flashDecay(min=0, max=1) "早期闪蒸支路后期衰减系数";

    Real lateBreakTaper(min=0, max=1)
      "410s之后的破口后期衰减系数，1=不衰减，越小破口后期流量越小";

    SI.Area A_effective "当前等效破口面积";

    SI.Density rho_mix
      "两相均相混合密度";

    SI.Pressure dp
      "破口上下游压差";

    Real Gcrit
      "当前临界质量通量上限";

    SI.MassFlowRate m_orifice
      "孔板公式得到的未限流质量流量";

    SI.MassFlowRate m_choked
      "临界质量通量限制下的最大质量流量";

    SI.MassFlowRate m_break
      "最终破口质量流量，正值表示从一回路流向安全壳";

  protected
    parameter SI.SpecificEnthalpy h_sink =
      Medium_PHTS.specificEnthalpy_pT(p_down, T_sink)
      "反向流动时给端口的焓值；正常破口外流时基本不用";

  equation
    //============================================================
    // 1. 读取上游状态
    //============================================================

    p_up = noEvent(max(p_min, port_b.p));

    h_up_raw = inStream(port_b.h_outflow);

    // 这里不用 temperature_ph(p,h) 反推温度，避免在非线性迭代中因 h 临时越界导致 IF97 报错。
    h_up = noEvent(max(h_min, min(h_max, h_up_raw)));

    //============================================================
    // 2. 估算喉部压力 p_star
    //    对破口喷放来说，下游是安全壳，但真正发生闪蒸/临界的位置常在破口喉部。
    //    这里用 p_star=max(p_down, p_crit_frac*p_up) 做轻量近似。
    //============================================================

    p_star = noEvent(min(p_max_sat, max(p_min, max(p_down, p_crit_frac*p_up))));

    sat_star = Medium_PHTS.setSat_p(p_star);

    h_lsat = Medium_PHTS.bubbleEnthalpy(sat_star);
    h_vsat = Medium_PHTS.dewEnthalpy(sat_star);

    rho_lsat = noEvent(max(1.0, Medium_PHTS.bubbleDensity(sat_star)));
    rho_vsat = noEvent(max(0.05, Medium_PHTS.dewDensity(sat_star)));

    //============================================================
    // 3. 闪蒸汽相质量分数
    //    若 h_up > h_lsat，说明高压水降到 p_star 后能量超过饱和液体焓，
    //    多出来的能量会使一部分液体汽化。
    //
    //    x = (h_up - h_lsat)/(h_vsat - h_lsat)
    //============================================================

    x_raw = (h_up - h_lsat)/max(1.0e3, h_vsat - h_lsat);

    x_flash = noEvent(max(0, min(x_max, x_raw)));

    //============================================================
    // 4. 两相控制权重
    //    x_flash 越大，越应该受到两相临界流限制。
    //    同时保留外部 twoPhaseWeight，方便沿用你原来的时间/压力门控。
    //============================================================

    phi_twoPhase = noEvent(max(
      max(0, min(1, twoPhaseWeight)),
      max(0, min(1, x_flash/x_twoPhase_full))));

    //============================================================
    // 5. 破口开度硬关断
    //    这是保证 400 s 前绝不泄漏的关键。
    //    只要 u1 小于 opening_eps，m_break 就严格为 0。
    //============================================================

    opening = noEvent(if u1 <= opening_eps then 0 else max(0, min(1, u1)));

    //============================================================
    // 6. 早期闪蒸支路后期衰减
    //    用于模拟早期欠冷液体喷放逐渐转为两相临界流。
    //============================================================

    flashDecay = noEvent(if not use_flash_forced_decay then 1 else if time <=
      flash_forced_decay_start then 1 else if time >= flash_forced_decay_full
       then flash_forced_decay_floor else 1 - (1 - flash_forced_decay_floor)*(
      time - flash_forced_decay_start)/max(1.0, flash_forced_decay_full -
      flash_forced_decay_start));

    lateBreakTaper = noEvent(if not use_late_break_taper then 1 else if time <=
      late_break_taper_start then 1 else if time <= late_break_taper_full then 1 -
      (1 - late_break_taper_floor)*(time - late_break_taper_start)/max(1.0,
      late_break_taper_full - late_break_taper_start) else if (not
      use_late_break_recovery) or time <= late_break_recover_start then
      late_break_taper_floor else if time <= late_break_recover_full then
      late_break_taper_floor + (late_break_recover_level - late_break_taper_floor)
      *(time - late_break_recover_start)/max(1.0, late_break_recover_full -
      late_break_recover_start) else late_break_recover_level);

    // 410s前不影响，保留前期关键点

    // 快速从1降到floor

    // 保持低流量窗口

    // 后期逐渐恢复破口流量，避免压力不再下降

    // 恢复到指定水平

    //============================================================
    // 7. 等效破口面积
    //    早期使用 k_flash_effective；
    //    两相阶段逐渐过渡到 k_twophase_effective；
    //    lateTwoPhaseWeight 只作为小幅面积修正，不再创建实际泄漏旁路。
    //============================================================

    A_effective = noEvent(max(1e-12, lateBreakTaper*Av_break*((1 - phi_twoPhase)*
      k_flash_effective*max(0, min(2, flashBoost))*flashDecay + phi_twoPhase*
      k_twophase_effective + (if use_late_twophase_branch then max(0, min(1,
      lateTwoPhaseWeight))*k_break_twophase_late_boost_Av else 0))));

    //============================================================
    // 8. 两相混合密度
    //    均相平衡近似 HEM：
    //    1/rho_mix = (1-x)/rho_l + x/rho_v
    //============================================================

    rho_mix = noEvent(1/max(1e-6,
      (1 - x_flash)/rho_lsat + x_flash/rho_vsat));

    //============================================================
    // 9. 孔板流量 + 临界流限制
    //============================================================

    dp = noEvent(max(0, p_up - p_down));

    m_orifice = opening*
      ((1 - phi_twoPhase)*Cd_liquid + phi_twoPhase*Cd_twophase)*
      A_effective*
      sqrt(max(0, 2*rho_mix*dp));

    Gcrit =
      ((1 - phi_twoPhase)*Gcrit_liquid_ref + phi_twoPhase*Gcrit_twophase_ref)*
      sqrt(max(0.05, p_up/p_nominal));

    m_choked = opening*A_effective*Gcrit;

    m_break = noEvent(
      if opening <= opening_eps then
        0
      else if use_chokedLimit then
        min(m_orifice, m_choked)
      else
        m_orifice);

    //============================================================
    // 10. 端口方程
    //     Modelica.Fluid 约定：m_flow 为流入组件为正。
    //     这里破口组件吸收来自一回路的流量，所以 port_b.m_flow = m_break。
    //============================================================

    port_b.m_flow = m_break;

    // 正常破口外流时，port_b.h_outflow 不参与实际能量流；
    // 但为了完整定义端口，给一个安全壳边界焓。
    port_b.h_outflow = h_sink;

    annotation (
    Diagram(coordinateSystem(extent={{-240,-160},{160,140}})),
    Icon(
      coordinateSystem(extent={{-240,-160},{160,140}}, preserveAspectRatio=false),
      graphics={
        Rectangle(
          extent={{-170,50},{90,-80}},
          lineColor={95,95,95},
          fillColor={245,245,245},
          fillPattern=FillPattern.Solid,
          borderPattern=BorderPattern.Raised),
        Rectangle(
          extent={{-150,12},{-18,-28}},
          lineColor={0,85,170},
          fillColor={0,127,255},
          fillPattern=FillPattern.HorizontalCylinder),
        Rectangle(
          extent={{30,12},{78,-28}},
          lineColor={0,85,170},
          fillColor={0,127,255},
          fillPattern=FillPattern.HorizontalCylinder),
        Ellipse(
          extent={{-158,13},{-142,-29}},
          lineColor={0,85,170},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{70,13},{86,-29}},
          lineColor={0,85,170},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Polygon(
          points={{-18,12},{-2,38},{8,5},{30,12},{18,-10},{30,-28},{2,-18},{-18,-28},{-8,-6},{-18,12}},
          lineColor={180,0,0},
          fillColor={255,85,85},
          fillPattern=FillPattern.Solid),
        Line(
          points={{6,-18},{-8,-56}},
          color={0,127,255},
          thickness=0.5),
        Line(
          points={{10,-14},{20,-58}},
          color={0,127,255},
          thickness=0.5),
        Line(
          points={{14,-8},{44,-48}},
          color={0,127,255},
          thickness=0.5),
        Ellipse(
          extent={{-14,-64},{-4,-54}},
          lineColor={0,127,255},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{16,-66},{28,-54}},
          lineColor={0,127,255},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{42,-54},{54,-42}},
          lineColor={0,127,255},
          fillColor={170,213,255},
          fillPattern=FillPattern.Solid),
        Text(
          extent={{-165,-88},{85,-112}},
          textColor={180,0,0},
            textString="管道破口"),
        Text(
          extent={{76,26},{151,6}},
          textColor={0,85,170},
          textString="RCS"),
        Text(
          extent={{-160,75},{80,52}},
          textColor={70,70,70},
          textString="冷管段破裂")}));
  end CriticalTwoPhaseBreak_Lite;
  annotation (Documentation(info="<html>
<p>AP1000 small-break LOCA development package with numerically robust
low-pressure steam-generator closure models.</p>
</html>"));
end AP1000_SmallBreak_LOCA_pre_correct;
