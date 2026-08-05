within TRANSFORM.AP1000_test;
package AP1000_SBLOCA_LetfAndRight
  "Light waterreactor based on the Westinhouse 4-Loop PWR"
  extends TRANSFORM.Icons.ExamplesPackage;
  package Examples
    extends TRANSFORM.Icons.ExamplesPackage;
    model AP1000_SBLOCA_Top
      import TRANSFORM;
      extends TRANSFORM.Icons.Example;
      AP1000_SBLOCA PHS(CS(
          t_break=1200,
          use_CR_control=true,
          use_SGpump_control=true,
          use_SG_coastdown=false,
          use_FW_isolation=false,
          use_PZRheater_control=true,
          RCP_flow_frac_min=0.15))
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
      y=PHS.RCS_pressurizer.y/1e6)
      "稳压器压力，单位 MPa";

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
        annotation (Line(points={{24.9231,12.9524},{46,12.9524},{46,14},{59,14}},
                                                   color={0,127,255}));
      connect(feedwater.ports[1], PHS.port_a)
        annotation (Line(points={{59,-18},{46,-18},{46,-2.28571},{24.6154,
              -2.28571}},                            color={0,127,255}));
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
            textString="CS: Basic/Default")}));
  end CS_Default;

  model CS_v2 "Core: Tavg | Boiler Level: dT_avg"
    extends BaseClasses.Partial_ControlSystem;
    parameter SI.Time delayStart_SGpump=0 "Delay SG recirc pump control";
    parameter SI.Time delayStart_CR=0 "Delay control rod reactivity control";
    parameter SI.Time delayStart_PZRheater=0 "Delay pressurizer heater control";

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
      "heat to liquid heater"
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
      yb=data.m_flow_SG_recirc_nominal,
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
            textString="CS: Tavg/CR/Pressure with start lag")}),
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
            textString="ED: Basic/Default")}));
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
      import TRANSFORM.Units.Conversions.Functions.VolumeFlowRate_m3_s.from_gpm;
       extends BaseClasses.Record_Data;
       parameter SI.Length dimension_hotleg = 0.7874 "热管段内径（d1s1）";
       parameter SI.Length dimension_coldleg = 0.559 "冷管段内径（d1s1）";
       parameter SI.Length length_hotleg = 8 "热管段长度";
       parameter SI.Length length_coldleg = 8.8724 "冷管段长度";
       parameter Real nParallel_hotleg=2
                                        "热管段总数";
       parameter Real nParallel_coldleg=4
                                         "冷管段总数";

       parameter SI.Power Q_total_th=3415e6 "DCD 第 5 章给出的总热功率";
       parameter SIadd.NonDim Q_frac = 0.974 "燃料内产生热量占总功率的比例（d2s1）";
       parameter SI.Pressure p_nominal = from_psi(2250)
         "DCD 一回路名义压力 2250 psia（约 15.513 MPa）";
       parameter SI.MassFlowRate m_flow_nominal = from_lbm_hr(120.4e6)
         "DCD 5.1-3 最佳估算压力容器总流量，约 15170.145 kg/s";
       parameter SI.MassFlowRate m_flow_core_nominal = 14275.56
         "DCD加热堆芯名义流量";
       parameter SI.MassFlowRate m_flow_vesselBypass_nominal =
           m_flow_nominal - m_flow_core_nominal
         "压力容器内部等效旁流目标，约占总循环流量 5.9%";
       parameter SI.Length length_vesselBypass = length_fuel
         "论文节点 116A 等效旁流通道长度，第一阶段取燃料有效高度";
       parameter SI.Area crossArea_vesselBypass = 0.35
         "旁流通道等效流通面积初值，后续结合压力容器库存和几何校核";
       parameter SI.Length hydraulicDiameter_vesselBypass = 0.25
         "旁流通道等效水力直径初值";
       parameter SI.Length perimeter_vesselBypass =
           4*crossArea_vesselBypass/hydraulicDiameter_vesselBypass
         "由流通面积和水力直径得到的等效湿周";
       parameter SI.PressureDifference dp_vesselBypass_local_nominal = 9.5e4
         "旁流等效局部压降标定初值；实际旁流需由稳态结果确认";
       parameter Integer nRCP_total=4
         "DCD 5.1-2/5.1.3：全厂共有 4 台主泵，每台 SG 下方 2 台";
       parameter SI.MassFlowRate m_flow_single_nominal = m_flow_nominal/nRCP_total
         "单台主泵名义质量流量，保留旧控制系统引用名";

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

       // 稳压器
       parameter SI.Length dimension_pzr =1.108*2  "稳压器直径（d5s1）";
       parameter SI.Area crossArea_pzr=0.25*Modelica.Constants.pi*dimension_pzr^2;
       parameter SI.Length th_pzr = from_inch(5.688) "稳压器壁厚";
       parameter SI.Length length_pzr =V_pzr/crossArea_pzr  "稳压器高度（d5s1）";
       parameter SI.Volume V_pzr = from_feet3(2100)
         "DCD 5.1-2：稳压器总容积 2100 ft3";
       parameter SI.Volume V_water_pzr_nominal = from_feet3(1000)
         "DCD 5.1-2：满功率稳压器水容积 1000 ft3";
       parameter SI.Volume V_steam_pzr_nominal = V_pzr-V_water_pzr_nominal "稳压器名义蒸汽体积（d5s1）";
      parameter SIadd.NonDim Vfrac_liquid_pzr = V_water_pzr_nominal/V_pzr "稳压器名义液相体积分数";
      parameter SI.VolumeFlowRate V_flow_PZR_spray_nominal=from_gpm(700)
        "DCD 5.1-2：稳压器喷淋能力 700 gpm";
      parameter SI.MassFlowRate m_flow_PZR_spray_nominal=
          V_flow_PZR_spray_nominal*Medium.density(
          Medium.setState_pT(p_nominal,T_core_inlet_nominal))
        "按冷管段名义状态将 DCD 喷淋体积流量换算为质量流量";
      parameter SI.PressureDifference dp_PZR_spray_nominal=1.75e5
        "按最新满功率结果校准的冷管段取水点至稳压器顶部压差，使全开能力约为 DCD 700 gpm";
      parameter SI.Power Q_PZRheater_proportional=370e3
        "比例加热器额定功率；来自用户提供的设计参数表，本地 DCD 5.1-2 未列功率";

       // 蒸汽发生器
       // DCD 5.1-2：AP1000 有 2 台立式 U 形管、给水环型蒸汽发生器。
       // 当前模型中 steamGenerator 和 steamGenerator1 分别代表一台物理 SG。
       parameter Integer nSG_total=2
         "DCD 5.1-2：全厂蒸汽发生器数量";
       parameter Integer nSG_perComponent=1
         "每个 SteamGenerator 组件代表的物理蒸汽发生器数量";
       parameter SI.Power Q_SG_per=1707.5e6
         "DCD 5.1-2：每台蒸汽发生器换热功率";
       parameter String Material_SGtube = "Inconel Alloy 690"
         "DCD 描述：SG 传热管采用 Alloy 690 系材料";
       parameter SI.Area surfaceArea_SG_per=123540*from_feet(1)^2
         "DCD 5.1-2：每台 SG 传热面积";
       parameter SI.Area surfaceArea_SG_component=surfaceArea_SG_per*nSG_perComponent
         "当前 SteamGenerator 组件代表的传热面积";
       parameter SI.Pressure p_shellSide = from_psi(836)
         "DCD 5.1-2：SG 出口蒸汽压力";
       parameter SI.Pressure p_shellDesign = from_psi(1200)
         "DCD 5.1-2：SG 壳侧设计压力";
       parameter SI.Temperature T_SG_zeroLoad = from_degF(557)
         "DCD 5.1-2：SG 零负荷温度";
       parameter SI.Temperature T_inlet_shell = from_degF(440)
         "DCD 5.1-2：给水温度";
       parameter SI.SpecificEnthalpy h_inlet_shell = Medium.specificEnthalpy_pT(p_shellSide,T_inlet_shell)
         "按 DCD 给水温度和出口蒸汽压力估算的给水入口焓";
       parameter SI.MassFlowRate m_flow_shellSide_per = from_lbm_hr(7.49e6)
         "DCD 5.1-2：每台蒸汽发生器蒸汽流量";
       parameter SI.MassFlowRate m_flow_shellSide_plant_total = from_lbm_hr(14.97e6)
         "DCD 5.1-2：全厂总蒸汽流量";
       parameter SI.MassFlowRate m_flow_shellSide_total = m_flow_shellSide_per*nSG_perComponent
         "当前 SteamGenerator 组件代表的二次侧名义流量";
       parameter SI.MassFlowRate m_flow_RCS_perSG = m_flow_nominal/nSG_total
         "每台 SG 一次侧名义流量，由全厂 RCS 流量平均分到两台 SG";
       parameter SI.MassFlowRate m_flow_FW_perSG_nominal=m_flow_shellSide_total
         "每台 SG 的名义给水流量，稳态下等于该 SG 的蒸汽流量";
       parameter Real SG_recircRatio_nominal=2.43
         "当前 SG 壳侧理想流量源的等效循环倍率；每台 SG 先与本台给水/蒸汽名义流量一致";
      parameter SI.MassFlowRate m_flow_SG_recirc_nominal=
          SG_recircRatio_nominal*m_flow_shellSide_total
        "每台 SG 二次侧内部再循环泵名义流量";
      parameter SI.PressureDifference dp_SG_shell_recirc_nominal=1.0e5
        "每台 SG 壳侧内循环等效总压降假设，用于补偿未显式建模的支撑板、分离器和局部阻力";
      parameter Real eta_SG_separator=1.8
        "汽水分离器等效分离参数，使主蒸汽品质接近论文稳态流量所需的干饱和状态";
       parameter Real nTubes = 10025
         "每台 SG 传热管数量；本 DCD 摘录未给出，保留既有资料值";
       parameter SI.Length diameter_outer_SGtube = from_inch(0.688)
         "SG 传热管外径，沿用既有 AP1000 SG 资料值";
       parameter SI.Length th_SGtube = from_inch(0.040)
         "SG 传热管壁厚，沿用既有 AP1000 SG 资料值";
       parameter SI.Length diameter_inner_SGtube = diameter_outer_SGtube-2*th_SGtube
         "SG 传热管内径";
       parameter SI.Length pitch_SGtube = from_inch(1.25)
         "传热管三角形排列等效节距假设，用于反推下部管束直径";
       parameter SI.Area area_SGtubeBundle =
           nTubes*sqrt(3)/2*pitch_SGtube^2
         "按三角形排列估算的传热管束占用面积";
       parameter SI.Length diameter_SGtubeBundle =
           sqrt(4*area_SGtubeBundle/Modelica.Constants.pi)
         "由管数和节距反推的等效管束直径";
       parameter SI.Length radialGap_SGtubeBundleToLowerShell=0.31
         "管束外缘到下壳体内壁的等效环隙假设";
       parameter SI.Length diameter_inner_lowerShell =
           diameter_SGtubeBundle + 2*radialGap_SGtubeBundleToLowerShell
         "由管束直径和外侧环隙反推的下部换热区内径";
       parameter SI.Length length_SGtube =
           surfaceArea_SG_per/(Modelica.Constants.pi*diameter_outer_SGtube*nTubes)
         "由 DCD 传热面积、管外径和管数反算的单根 U 形管等效展开长度";
       parameter SI.Length length_lowerShell = 0.5*length_SGtube
         "U 形管上下行程折半后的等效下部换热区高度";
       parameter SI.Length height_SG_channelHeadHalf=0.68
         "入口/出口联箱半室的等效高度假设";
       parameter SI.Volume V_SG_InletPlenum=
           0.25*Modelica.Constants.pi*diameter_inner_lowerShell^2*
           height_SG_channelHeadHalf
         "热段入口联箱等效体积，由下部壳体截面积和半室高度估算";
       parameter SI.Volume V_SG_OutletPlenum=V_SG_InletPlenum
         "冷段出口联箱等效体积，暂按与入口联箱相同处理";
       parameter SI.Volume V_mainSteamHeader=20
         "主蒸汽隔离阀后的等效蒸汽管道/集管容积，用于缓冲固定压力外边界";
       parameter SI.Pressure p_RCP_suction_min=1.0e5
         "SG 出口/RCP 吸入口压力低于该值时限制 RCP 流量";
       parameter SI.PressureDifference dp_RCP_suction_band=5.0e5
         "低吸入口压力下 RCP 平滑限流的压力带宽";
      parameter Real RCP_suction_flow_floor_frac(min=0, max=1)=0.15
        "一回路低吸入口限流中保留的单泵最小流量比例";
       parameter SI.Length th_shell = from_inch(8) "壳体厚度估算值（参考 s2 图）";
       parameter Real SG_upperToLowerAreaRatio=1.82
         "上部汽水分离区相对下部换热区的等效截面积放大倍数假设";
       parameter SI.Length diameter_inner_upperShell =
           diameter_inner_lowerShell*sqrt(SG_upperToLowerAreaRatio)
         "由下部壳体直径和汽水分离区面积放大倍数估算的上部内径";
       parameter SI.Length r_outer_upperShell_eff =
           0.5*diameter_inner_upperShell*sqrt(nSG_perComponent)
         "按 nSG_perComponent 台蒸汽发生器合并后的上壳体等效外半径";
       parameter Real SG_downcomerAreaFraction(min=0, max=1)=0.85
         "SG 外环形下降通道可用面积系数，考虑支撑件和局部遮挡";
       parameter SI.Area crossArea_SG_downcomer =
           SG_downcomerAreaFraction*nSG_perComponent*0.25*Modelica.Constants.pi*
           (diameter_inner_lowerShell^2 - diameter_SGtubeBundle^2)
         "SG 外环形下降通道流通面积，由下部壳体内径和管束外径估算";
       parameter SI.Volume volume_SG_downcomer =
           crossArea_SG_downcomer*length_lowerShell
         "SG 外环形下降通道等效水库存体积";
       parameter SI.CoefficientOfHeatTransfer alpha_SGtube_nominal=3.7e4
         "SG 一次侧换热系数，由名义详细关联式校准得到";
       parameter SI.CoefficientOfHeatTransfer alpha_SGtube_min=500
         "近零循环流量下保留的 SG 一次侧残余换热系数";
       parameter Real k_SGtube_alpha_min_large(min=0)=1.0
         "大破口工况下 SG 一次侧残余换热系数修正倍率";
       parameter SI.MassFlowRate m_flow_SGtube_single_nominal=
           m_flow_RCS_perSG/nTubes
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
      parameter SI.Density rho_SG_lsat=Medium.density(bubble)
        "SG 壳侧压力下的饱和液体密度";
      parameter SI.Density rho_SG_vsat=Medium.density(dew)
        "SG 壳侧压力下的饱和蒸汽密度";
      parameter Real x_SG_riser_start(min=0, max=1)=0.20
        "SG 壳侧出口初始含汽率假设；显式汽包模型中 U 管出口先按低含汽率汽水混合物初始化";
      parameter SI.SpecificEnthalpy h_SG_riser_start=
          h_lsat + x_SG_riser_start*(h_vsat - h_lsat)
        "由初始含汽率换算的 SG 壳侧出口初始焓";
      parameter Real x_SG_riser_average_start(min=0, max=1)=
          0.5*x_SG_riser_start
        "U 管壳侧入口为饱和水、出口为两相混合物时的平均质量含汽率近似";
      parameter Real alpha_SG_riser_average_start(min=0, max=1)=
          (x_SG_riser_average_start/rho_SG_vsat)/
          (x_SG_riser_average_start/rho_SG_vsat +
          (1 - x_SG_riser_average_start)/rho_SG_lsat)
        "由平均质量含汽率换算的 U 管壳侧平均汽相体积分数";
      parameter SI.Area crossArea_SG_riser_empty=
          0.25*Modelica.Constants.pi*diameter_inner_lowerShell^2 -
          crossArea_SG_downcomer
        "扣除已单独建模下降段后的 U 管壳侧上升流道空截面积";
      parameter SI.Length diameter_SG_riser_eff=
          sqrt(4*crossArea_SG_riser_empty/Modelica.Constants.pi)
        "供 ShellAndTubeHX 使用的等效上升流道直径，避免与下降段重复计容";
      parameter SI.Area crossArea_SG_riser=
          crossArea_SG_riser_empty -
          0.25*Modelica.Constants.pi*diameter_outer_SGtube^2*nTubes*
          length_SGtube/length_lowerShell
        "U 管壳侧上升流道扣除传热管投影后的有效流通面积";
      parameter SI.Volume V_SG_riser=crossArea_SG_riser*length_lowerShell
        "U 管壳侧上升流道的有效二次侧容积";
      parameter SI.Volume V_SG_water_inventory_per_ref=103
        "文献表 2.5：单台 SG 二次侧稳态液相体积";
      parameter SI.Volume V_SG_steam_inventory_per_ref=149
        "文献表 2.5：单台 SG 二次侧稳态汽相体积";
      parameter SI.Volume V_SG_secondary_total_ref=
          V_SG_water_inventory_per_ref + V_SG_steam_inventory_per_ref
        "单台 SG 二次侧稳态总有效容积";
      parameter SI.Volume V_SG_riser_liquid_start=
          (1 - alpha_SG_riser_average_start)*V_SG_riser
        "U 管壳侧上升流道初始液相体积估算";
      parameter SI.Volume V_SG_riser_vapor_start=
          alpha_SG_riser_average_start*V_SG_riser
        "U 管壳侧上升流道初始汽相体积估算";
      parameter SI.Volume V_SG_separator=
          V_SG_secondary_total_ref - volume_SG_downcomer - V_SG_riser
        "上部汽包/分离区有效容积；由单台 SG 总容积扣除下降段和上升流道后得到";
      parameter SI.Volume V_SG_drum_liquid_start=
          V_SG_water_inventory_per_ref - volume_SG_downcomer -
          V_SG_riser_liquid_start
        "上部汽包/分离区初始液相体积，保证单台 SG 液相库存守恒";
      parameter SI.Volume V_SG_drum_vapor_start=
          V_SG_steam_inventory_per_ref - V_SG_riser_vapor_start
        "上部汽包/分离区初始汽相体积，保证单台 SG 汽相库存守恒";
      parameter SI.Length length_upperShell =
          V_SG_separator/(0.25*Modelica.Constants.pi*diameter_inner_upperShell^2)
        "由上部有效容积和上壳体内径反算的汽包等效高度";
      parameter Real SG_drumLiquidFrac_start(min=0, max=1)=
          V_SG_drum_liquid_start/V_SG_separator
        "汽包初始液相体积分数，扣除下降段和上升流道库存后得到";
      parameter SI.Length level_SG_drum_start=
          SG_drumLiquidFrac_start*length_upperShell
        "BoilerDrum 圆筒底部起算的初始液位，不直接采用 RELAP 的全 SG 水位标高";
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
       // CMT
      parameter Integer nCMT_total=2
        "DCD: plant has two core makeup tanks";
      parameter Integer nCMT_perTrain=1
        "Each modeled DVI train represents one physical CMT";
      parameter SI.Volume V_CMT_single=from_feet3(2500)
        "DCD Table 6.3-2: volume of one CMT";
      parameter SI.Length length_CMT=10.0
        "Equivalent straight-cylinder height for one CMT";
      parameter SI.Area crossArea_CMT=V_CMT_single/length_CMT
        "Equivalent cross area for one modeled CMT";
      parameter SI.Temperature T_CMT_start=322.15
        "CMT 初始水温，一阶段简化假设";
      parameter Medium.ThermodynamicState CMT_state_start=
          Medium.setState_pT(p_nominal, T_CMT_start)
        "用于计算 CMT 初始库存的热力状态";
      parameter SI.Mass CMT_m_initial=nCMT_perTrain*V_CMT_single*
          Medium.density(CMT_state_start)
        "Initial water mass represented by one modeled DVI-train CMT";
      parameter SI.Mass CMT_m_initial_total=nCMT_total*V_CMT_single*
          Medium.density(CMT_state_start)
        "Initial water mass in the two physical CMTs";
      parameter Real C_boron_CMT=3400
        "CMT 水中最低硼浓度，单位 ppm";
      parameter SI.Length dheight_CMT_to_DVI=from_feet(7.5)
        "DCD: CMT bottom inside surface is at least 7.5 ft above DVI nozzle centerline";
      parameter SI.Length dheight_CMT_PBL=dheight_CMT_to_DVI + length_CMT
        "Preliminary cold-leg tap to CMT-top elevation rise for the pressure-balance line";
      parameter SI.Length length_CMT_PBL=dheight_CMT_PBL
        "Preliminary CMT pressure-balance-line length; replace with routing data when available";
      parameter SI.Length diameter_CMT_PBL=0.10
        "Preliminary inside diameter of the CMT pressure-balance line";
      parameter SI.Area area_CMT_inlet_diffuser=165*from_inch(1)^2
        "DCD minimum CMT inlet diffuser flow area";
      parameter Units.HydraulicResistance R_CMT_inlet_diffuser=0
        "Placeholder inlet diffuser resistance; DCD gives area but not a loss coefficient";
      parameter SI.MassFlowRate m_flow_CMT_nominal=130
        "Fully open flow capacity of one modeled CMT train after ADS depressurization";
      parameter SI.MassFlowRate m_flow_CMT_isolationValve_nominal=
          0.5*m_flow_CMT_nominal
        "Nominal flow per parallel CMT outlet isolation valve";
      parameter SI.Pressure dp_CMT_nominal=1e5
        "用于确定 CMT 注入阀尺寸的名义压降";
      parameter Units.HydraulicResistance R_CMT_injection=10
        "CMT 注入下游管线等效阻力";
      parameter Units.HydraulicResistance R_CMT_check=Modelica.Constants.eps
        "Small forward resistance for each of the two series CMT outlet check valves";

      // ACC
      parameter SI.Pressure p_ACC_start=4.930e6
        "Paper value: initial absolute nitrogen pressure in each accumulator";
      parameter SI.Pressure p_ACC_injection_start=4.83e6
        "Paper value: RCS pressure at which accumulator injection starts";
      parameter Integer nACC_total=2
        "AP1000 plant has two accumulators";
      parameter Integer nACC_perTrain=1
        "Each modeled DVI train represents one physical accumulator";
      parameter Integer nACC_equiv=nACC_perTrain
        "Compatibility alias: number of physical accumulators represented by one ACC component";
      parameter SI.Volume V_ACC_total_single=56.6
        "Paper value: total internal volume of one accumulator";
      parameter SI.Volume V_ACC_water_start_single=48.1
        "Paper value: initial water volume of one accumulator";
      parameter SI.Temperature T_ACC_start=322.15
        "Initial accumulator water temperature";
      parameter Real n_ACC_polytropic(min=1, max=1.67)=1.4
        "Nitrogen expansion exponent; 1.4 is an adiabatic first-stage assumption";
      parameter SI.Length dheight_ACC=0
        "Equivalent elevation head from accumulator water surface to injection connection";
      parameter SI.MassFlowRate m_flow_ACC_total_nominal=300
        "Legacy total nominal flow capacity for the two plant accumulators";
      parameter SI.MassFlowRate m_flow_ACC_nominal=m_flow_ACC_total_nominal/nACC_total
        "Nominal flow capacity of one modeled accumulator train";
      parameter SI.Pressure dp_ACC_nominal=1e6
        "Nominal pressure drop used to size the equivalent ACC injection valve";
      parameter SI.Pressure dp_ACC_check=4.70e5
        "Legacy equivalent ACC check-valve, elevation, and line-loss pressure difference";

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

      // IRWST gravity injection
      parameter Integer nIRWST_injectionTrains=2
        "Number of modeled IRWST gravity-injection trains";
      parameter SI.Volume V_IRWST_total=2092
        "Paper value: minimum total IRWST water volume";
      parameter SI.Volume V_IRWST=V_IRWST_total/nIRWST_injectionTrains
        "Equivalent IRWST water volume represented by one injection train";
      parameter SI.Area A_IRWST_total=250
        "Equivalent total horizontal pool surface area";
      parameter SI.Area A_IRWST=A_IRWST_total/nIRWST_injectionTrains
        "Equivalent pool surface area represented by one injection train";
      parameter SI.Length level_IRWST_start=V_IRWST/A_IRWST
        "Initial equivalent IRWST water level; unchanged by the train split";
      parameter SI.Length dheight_IRWST=0
        "Additional elevation head from IRWST outlet to DVI; pool level already supplies gravity head";
      parameter SI.Pressure p_IRWST_surface=101325
        "Initial absolute pressure at the IRWST free surface";
      parameter SI.MassFlowRate m_flow_IRWST_total_nominal=160
        "Legacy total nominal flow capacity for the two IRWST gravity-injection trains";
      parameter SI.MassFlowRate m_flow_IRWST_nominal=
          m_flow_IRWST_total_nominal/nIRWST_injectionTrains
        "Nominal flow capacity of one modeled IRWST gravity-injection train";
      parameter SI.Pressure dp_IRWST_nominal=2e5
        "Nominal pressure drop used to size the equivalent IRWST injection valve";
      parameter SI.Length diameter_DVI=from_inch(6)
        "DVI 等效注入管内径假设；用于给新增 DVI 管段提供非零截面和周长";
      parameter SI.Length length_DVI=5.0
        "DVI 等效注入管长度假设，后续可按实际管线长度或压降校准";
      parameter SI.Angle angle_DVI=-1.5707963267949
        "DVI 注入管按从注入阀向下降段向下布置初始化";

      // PRHR one-stage equivalent heat-removal model
      parameter SI.Temperature T_IRWST_start=273.15 + 48.89
        "Paper value: initial IRWST temperature";
        parameter SI.Pressure p_IRWST_injection_start=0.5e6
      "Estimated RCS pressure for sustained IRWST gravity injection based on reference curves";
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
         "Fluid connector a (positive design flow direction is from port_a to port_b)"
         annotation (Placement(transformation(extent={{110,-50},{130,-30}}),
             iconTransformation(extent={{110,-50},{130,-30}})));
       Fluid.Interfaces.FluidPort_Flow       port_b(redeclare package Medium =
             Medium, m_flow(max=if allowFlowReversal then +Constants.inf else 0))
         "Fluid connector b (positive design flow direction is from port_a to port_b)"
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
      Real reactivity_ControlRod "Control Rod Drive Mechanism Reactivity";
      SI.Power Q_flow_liquidHeater "Pressurizer heater in the liquid phase";
      Real PZR_spray_opening "Pressurizer spray control-valve opening";
      SI.MassFlowRate SGpump_m_flow "Flow rate in SG recirculation";
      SI.MassFlowRate FWpump_m_flow "Feed water flow rate";
      SI.MassFlowRate FWpump_m_flow_1 "Feedwater flow command for SG 1";
      SI.MassFlowRate FWpump_m_flow_2 "Feedwater flow command for SG 2";
      SI.MassFlowRate RCPpump_m_flow "Small Break LOCA";
      Real coldBreak_opening "LOCA Signal";
      Real CMT_INJ_opening "CMT";
      Real ACC_opening "ACC";
      Real ADS123_relief_opening "ADS123";
      Real ADS4_relief_opening "ADS4";
      Real IRWST_opening "IRWST gravity-injection isolation-valve opening";
      Real PRHR_opening "Equivalent PRHR isolation-valve opening";
      annotation (
        defaultComponentName="actuatorBus",
        Icon(coordinateSystem(preserveAspectRatio=false)),
        Diagram(coordinateSystem(preserveAspectRatio=false)));
    end SignalSubBus_ActuatorInput;

    expandable connector SignalSubBus_SensorOutput
      extends TRANSFORM.Examples.Interfaces.SignalSubBus_SensorOutput;
      SI.Power Q_total "Total thermal Output of Reactor";
      SI.Temperature T_Core_Inlet "Core inlet temperature";
      SI.Temperature T_Core_Outlet "Core outlet temperature";
      SI.Pressure p_pressurizer "Pressurizer pressure";
      SI.MassFlowRate m_flow_boilerDrum "Steam flow rate from boiler drum";
      SI.MassFlowRate m_flow_feedWater "Feedwater mass flow rate";
      SI.Length SG_drum_level_1 "SG 1 drum liquid level";
      SI.Length SG_drum_level_2 "SG 2 drum liquid level";
      SI.Length CMT_Level "CMT";
      Real CMT_MassFraction(unit="1")
        "CMT current mass divided by its calculated initial water mass";
      Real ACC_MassFraction(unit="1")
        "ACC current water mass divided by its initial water mass";
      annotation (defaultComponentName="sensorBus",
      Icon(coordinateSystem(preserveAspectRatio=false)), Diagram(
            coordinateSystem(preserveAspectRatio=false)));
    end SignalSubBus_SensorOutput;

    partial record Record_SubSystem_A
      extends AP1000_test.AP1000_closeLoop.BaseClasses.Record_SubSystem;
      replaceable package Medium = Modelica.Media.Water.StandardWater
        constrainedby Modelica.Media.Interfaces.PartialMedium
        "Medium at fluid ports" annotation (choicesAllMatching=true);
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
        "= true to allow flow reversal, false restricts to design direction (port_a -> port_b)"
        annotation (Dialog(tab="Assumptions"), Evaluate=true);
      annotation (defaultComponentName="data",
      Icon(coordinateSystem(preserveAspectRatio=false)), Diagram(
            coordinateSystem(preserveAspectRatio=false)));
    end Record_SubSystem_A;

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
  end BaseClasses;

  model CMT_TwoPort
    "Reduced CMT with an explicit top pressure-balance port and bottom discharge port"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter SI.Area A
      "Equivalent tank cross-sectional area";
    parameter SI.Volume V0=0
      "Inactive liquid volume below the measured level";
    parameter SI.Pressure p_start=Medium.p_default
      "Initial pressure at the top pressure-balance connection";
    parameter SI.Length level_start
      "Initial liquid level above V0/A";
    parameter SI.Temperature T_start=Medium.T_default
      "Initial liquid temperature";
    parameter SI.Length dheight_bottom=0
      "Elevation head from the CMT bottom connection to the DVI connection";
    parameter Boolean use_fixed_h=true
      "Use the initial liquid enthalpy for both outflow streams";
    parameter Modelica.Fluid.Types.Dynamics massDynamics=
        Modelica.Fluid.Types.Dynamics.FixedInitial
      "Mass balance formulation";
    parameter Medium.MassFraction X_start[Medium.nX]=Medium.X_default
      "Initial liquid composition";

    final parameter Medium.ThermodynamicState state_start=
        Medium.setState_pTX(p_start, T_start, X_start);
    final parameter SI.Density rho_start=Medium.density(state_start)
      "Reduced-order liquid density";
    final parameter SI.SpecificEnthalpy h_start=
        Medium.specificEnthalpy(state_start);
    final parameter SI.Mass m_start=rho_start*(V0 + A*level_start)
      "Initial liquid inventory";

    TRANSFORM.Fluid.Interfaces.FluidPort_State port_top(
      redeclare package Medium = Medium,
      h_outflow(start=h_start),
      p(start=p_start))
      "CMT pressure-balance-line and inlet-diffuser connection"
      annotation (Placement(transformation(extent={{-10,90},{10,110}}),
        iconTransformation(extent={{-10,90},{10,110}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_State port_bottom(
      redeclare package Medium = Medium,
      h_outflow(start=h_start),
      p(start=p_start + rho_start*Modelica.Constants.g_n*dheight_bottom))
      "CMT bottom discharge connection"
      annotation (Placement(transformation(extent={{-10,-110},{10,-90}}),
        iconTransformation(extent={{-10,-110},{10,-90}})));

    SI.Mass m(start=m_start)
      "Remaining liquid inventory";
    SI.Volume V_liquid
      "Remaining liquid volume";
    SI.Length level(start=level_start)
      "Liquid level above V0/A";
    SI.Pressure p_surface(start=p_start)
      "Pressure at the top pressure-balance connection";
    SI.Pressure p_bottom
      "Pressure at the bottom discharge connection";

  initial equation
    if massDynamics == Modelica.Fluid.Types.Dynamics.FixedInitial then
      m = m_start;
    elseif massDynamics == Modelica.Fluid.Types.Dynamics.SteadyStateInitial then
      der(m) = 0;
    end if;

  equation
    if massDynamics == Modelica.Fluid.Types.Dynamics.SteadyState then
      0 = port_top.m_flow + port_bottom.m_flow;
    else
      der(m) = port_top.m_flow + port_bottom.m_flow;
    end if;

    V_liquid = noEvent(max(0, m/rho_start));
    level = noEvent(max(0, (V_liquid - V0)/A));
    p_surface = port_top.p;
    p_bottom = p_surface + rho_start*Modelica.Constants.g_n*(level + dheight_bottom);
    port_bottom.p = p_bottom;
    // PBL 在当前简化 CMT 中作为压力平衡/取压支路处理，不计入 CMT 主库存交换。
    port_top.m_flow = 0;

    port_top.h_outflow = h_start;
    port_bottom.h_outflow = h_start;
    port_top.Xi_outflow = X_start[1:Medium.nXi];
    port_bottom.Xi_outflow = X_start[1:Medium.nXi];
    port_top.C_outflow = zeros(Medium.nC);
    port_bottom.C_outflow = zeros(Medium.nC);

    assert(m > -0.001*m_start,
      "CMT liquid inventory has been depleted.",
      level=AssertionLevel.warning);

    annotation (
      defaultComponentName="CMT",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Ellipse(
          extent={{-56,100},{56,44}},
          lineColor={0,64,128},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Rectangle(
          extent={{-56,72},{56,-72}},
          lineColor={0,64,128},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{-56,-44},{56,-100}},
          lineColor={0,64,128},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Rectangle(
          extent={{-52,72},{52,-6}},
          lineColor={0,127,255},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Rectangle(
          extent={{-52,70},{52,16}},
          lineColor={255,255,255},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{-52,98},{52,46}},
          lineColor={255,255,255},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{-52,2},{52,-50}},
          lineColor={0,127,255},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Line(points={{0,100},{0,72}}, color={0,127,255}),
        Line(points={{0,-72},{0,-100}}, color={0,127,255}),
        Text(
          extent={{-48,28},{48,-18}},
          textColor={255,255,255},
          textString="CMT"),
        Text(
          extent={{-100,-112},{100,-142}},
          textColor={0,0,255},
          textString="%name")}),
      Diagram(coordinateSystem(preserveAspectRatio=false)),
      Documentation(info="<html>
<p>Reduced AP1000 CMT model used while the pressure-balance line is being
introduced. The top port is connected to the cold-leg pressure-balance line and
sets the CMT surface pressure. The bottom port adds the CMT liquid head and the
specified elevation head to the DVI connection.</p>
<p>The liquid density and outflow enthalpy are held at the initial values. This
keeps the first topology update focused on the DCD pressure-balance/discharge
paths; detailed CMT thermal stratification can be added later.</p>
</html>"));
  end CMT_TwoPort;

  model Accumulator_Nitrogen
    "Finite water inventory pressurized by a nitrogen cushion"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter Integer nTanks(min=1)=2
      "Number of identical physical accumulators represented by this component";
    parameter SI.Volume V_total_single=56.6
      "Total internal volume of one physical accumulator";
    parameter SI.Volume V_water_start_single=48.1
      "Initial water volume of one physical accumulator";
    parameter SI.Pressure p_gas_start=4.93e6
      "Initial absolute nitrogen pressure";
    parameter SI.Temperature T_water_start=322.15
      "Initial accumulator water temperature";
    parameter Real n_polytropic(min=1, max=1.67)=1.4
      "Nitrogen polytropic expansion exponent";
    parameter SI.Length dheight=0
      "Equivalent elevation head from water surface to outlet";
    parameter Medium.MassFraction X_start[Medium.nX]=Medium.X_default
      "Initial water composition";

    final parameter Medium.ThermodynamicState state_start=
        Medium.setState_pTX(p_gas_start, T_water_start, X_start);
    final parameter SI.Density rho_start=Medium.density(state_start)
      "Constant liquid density used by the inventory model";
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
      "Accumulator outlet; port.m_flow < 0 means discharge into the system"
      annotation (Placement(transformation(extent={{-10,-110},{10,-90}}),
        iconTransformation(extent={{-10,-110},{10,-90}})));

    SI.Mass m(start=m_start, fixed=true)
      "Remaining water mass";
    SI.Volume V_water "Remaining water volume";
    SI.Volume V_gas "Nitrogen gas volume";
    SI.Pressure p_gas "Nitrogen gas pressure";
    SI.Pressure p_outlet "Outlet static pressure";
    Real massFraction(min=0, max=1)
      "Remaining water mass divided by initial water mass";

  equation
    der(m) = port.m_flow;

    // A fixed liquid density avoids adding a stiff water energy state. The
    // nitrogen cushion provides the important pressure-inventory coupling.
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
      "Accumulator water inventory has been depleted.",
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
      redeclare package Medium = Medium)
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}}),
        iconTransformation(extent={{-110,-10},{-90,10}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      annotation (Placement(transformation(extent={{90,-10},{110,10}}),
        iconTransformation(extent={{90,-10},{110,10}})));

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

    annotation (
      defaultComponentName="res",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Line(points={{-100,0},{-62,0}}, color={0,127,255}, thickness=0.5),
        Line(points={{62,0},{100,0}}, color={0,127,255}, thickness=0.5),
        Polygon(
          points={{-62,34},{0,0},{-62,-34},{-62,34}},
          lineColor={0,64,128},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Polygon(
          points={{62,34},{0,0},{62,-34},{62,34}},
          lineColor={0,64,128},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{-12,12},{12,-12}},
          lineColor={0,64,128},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Text(
          extent={{-90,-42},{90,-82}},
          textColor={0,0,255},
          textString="%name")}),
      Diagram(coordinateSystem(preserveAspectRatio=false)),
      Documentation(info="<html>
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
      redeclare replaceable CS_SBLOCA_Stage2 CS(data=data),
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
      "6 inch 及以上破口工况权重F";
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
      m_flow_a_start=data.m_flow_core_nominal,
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
          extent={{-11.5,-8},{11.5,8}},
          rotation=90,
          origin={-152,-136.5})));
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
          origin={-152,-90})));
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
          extent={{-17,17},{17,-17}},
          rotation=-90,
          origin={-111,-179})));
    Fluid.FittingsAndResistances.TeeJunctionVolume
                                              PressurizerHeader(
      redeclare package Medium = Medium_PHTS,
      V=1,
      p_start(displayUnit="Pa") = data.p_nominal,
      T_start(displayUnit="K") = data.T_core_outlet_nominal)
      annotation (Placement(transformation(extent={{-74,-6},{-66,2}})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreOutlet(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_core_nominal)
      annotation (Placement(transformation(
          origin={-152,-116.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=90)));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreInlet(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_core_nominal)
      annotation (Placement(transformation(
          extent={{-5.5,-5},{5.5,5}},
          rotation=90,
          origin={-152,-158.5})));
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
      annotation (Placement(transformation(extent={{112,114},{132,134}})));
    Fluid.Sensors.Temperature          T_Core_Inlet(redeclare package Medium =
          Modelica.Media.Water.StandardWater)
      annotation (Placement(transformation(extent={{-156,-210},{-164,-218}})));
    Fluid.Sensors.Temperature          T_Core_Outlet(redeclare package Medium =
          Modelica.Media.Water.StandardWater)
      annotation (Placement(transformation(extent={{-156,-84},{-164,-76}})));
    BaseClasses.RealExpression_NoName RCS_pressurizer(
      y=pressurizer.reliefPort.p)
      "稳压器顶部汽相压力；用于低压停堆与 S 信号，避免浪涌口液柱静压偏差"
      annotation (Placement(transformation(extent={{-132,120},{-102,140}})));
    BaseClasses.RealExpression_NoName SG_drum_level_1(
      y=steamGenerator.drum.level)
      "SG 1 汽包液位"
      annotation (Placement(transformation(extent={{-132,96},{-102,116}})));
    BaseClasses.RealExpression_NoName SG_drum_level_2(
      y=steamGenerator1.drum.level)
      "SG 2 汽包液位"
      annotation (Placement(transformation(extent={{-132,72},{-102,92}})));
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
          origin={-152,-202})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_fromHeader(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=180,
          origin={-56,-2})));

    Blocks.RealExpression CR_reactivity
      annotation (Placement(transformation(extent={{62,106},{88,124}})));
    BaseClasses.RealExpression_NoName Q_total(y=coreSubchannel.kinetics.Q_total)
      "堆芯总热功率"
      annotation (Placement(transformation(extent={{-132,108},{-88,128}})));
    // 三根完整冷管段保留为一个等效并联支路。
    // 为了结果文件兼容性，保留历史组件名 "coldleg"；
    // 现在它只代表三根完整冷管段组。
    Fluid.Pipes.GenericPipe_MultiTransferSurface coldleg(
      nParallel=1,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_single_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      exposeState_b=true,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2)) annotation (Placement(transformation(
          extent={{10,10},{-10,-10}},
          rotation=0,
          origin={24,-218})));
    // 包含破口的一根物理冷管段。
    Fluid.Pipes.GenericPipe_MultiTransferSurface coldlegBroken(
      nParallel=1,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_single_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      exposeState_b=true,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2)) annotation (Placement(transformation(
          extent={{10,10},{-10,-10}},
          rotation=0,
          origin={26,-242})));
    Fluid.Pipes.GenericPipe_MultiTransferSurface hotLeg(
      nParallel=data.nParallel_hotleg/2,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_nominal/2,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      use_HeatTransfer=false,
      exposeState_b=true,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_hotleg,
          length=data.length_hotleg,
          nV=2),
      T_a_start(displayUnit="K") = data.T_core_outlet_nominal)
                 annotation (Placement(transformation(
          extent={{-13,-13},{13,13}},
          rotation=0,
          origin={-27,-3})));

    PRHR_HeatSink PRHR(
      nV=hotLeg.geometry.nV,
      UA=data.UA_PRHR,
      T_sink=data.T_IRWST_start)
      "一阶段等效 PRHR 余热排出"
      annotation (Placement(transformation(extent={{7.33339,-10},{-14.6666,10}},
        origin={-220.667,36})));
    Fluid.FittingsAndResistances.TeeJunctionVolume coldLegSplit(
      redeclare package Medium = Medium_PHTS,
      V=0.05,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal)
      "四台等效主泵出口到各冷管段前的小型物理分流容积" annotation (Placement(transformation(
      extent={{6,-6},{-6,6}},
      rotation=0,
      origin={76,-234})));
    Fluid.FittingsAndResistances.TeeJunctionVolume coldLegMerge(
      redeclare package Medium = Medium_PHTS,
      V=0.05,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal,
      showName=true)
      "破口冷管段和完整冷管段重新汇合的小型物理容积"  annotation (Placement(transformation(
      extent={{-7,7},{7,-7}},
      rotation=-90,
      origin={3,-229})));
    Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegBroken(
        redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      "单根破口冷管段的流量平衡阻力"
      annotation (Placement(transformation(
          origin={56,-242},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegIntact(
        redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      "三根完整冷管段等效支路的流量平衡阻力"
      annotation (Placement(transformation(
          origin={56,-216},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_hotLeg(redeclare
        package
        Medium = Medium_PHTS,
      showName=false,         R=1*p_units/data.m_flow_nominal) annotation (
        Placement(transformation(
          origin={-4,-4},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));

  protected
    final parameter SI.Pressure p_units = 1;
      //============================CMT=======================================
      // The CMT top pressure is now supplied by an explicit cold-leg
      // pressure-balance line. The bottom port feeds the DCD outlet-isolation
      // valves, two series check valves, and the DVI injection line.
  public
    CMT_TwoPort CMT(
      redeclare package Medium = Medium_PHTS,
      A=data.nCMT_perTrain*data.crossArea_CMT,
      V0=0,
      p_start=data.p_nominal,
      level_start=data.length_CMT,
      T_start=data.T_CMT_start,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      use_fixed_h=true,
      dheight_bottom=data.dheight_CMT_to_DVI)
      annotation (Placement(transformation(
          extent={{-13,-11},{13,11}},
          rotation=0,
          origin={-45,-99})));
    Fluid.Pipes.GenericPipe_MultiTransferSurface CMT_PBL(
      redeclare package Medium = Medium_PHTS,
      p_a_start=data.p_nominal,
      p_b_start=data.p_nominal,
      T_a_start=data.T_core_inlet_nominal,
      T_b_start=data.T_CMT_start,
      m_flow_a_start=0,
      exposeState_b=true,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.diameter_CMT_PBL,
          length=data.length_CMT_PBL,
          angle=1.5707963267949,
          nV=2))
      "CMT pressure-balance line from the cold leg to the CMT inlet diffuser"
      annotation (Placement(transformation(
          extent={{-9,-9},{9,9}},
          rotation=90,
          origin={39,-165})));
    SpecifiedResistance_NoState CMT_InletDiffuser(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_inlet_diffuser)
      "Hydraulic placeholder for the CMT inlet diffuser; DCD gives minimum flow area"
      annotation (Placement(transformation(
          extent={{4,-4},{-4,4}},
          rotation=90,
          origin={-44,-80})));
    BaseClasses.RealExpression_NoName CMT_Level(y=noEvent(min(CMT.level, CMT1.level))) "Conservative CMT level signal"
      annotation (Placement(transformation(extent={{-204,124},{-174,144}})));
    BaseClasses.RealExpression_NoName CMT_MassFraction(
      y=noEvent(max(0, min(1, min(CMT.m/data.CMT_m_initial, CMT1.m/
          data.CMT_m_initial)))))
      "Conservative CMT inventory signal for ADS actuation; either draining CMT can trigger"
      annotation (Placement(transformation(extent={{-204,114},{-174,134}})));
    BaseClasses.RealExpression_NoName ACC_MassFraction(
      y=noEvent(min(ACC.massFraction, ACC1.massFraction)))
      "Conservative accumulator inventory signal; either draining accumulator can trigger"
      annotation (Placement(transformation(extent={{-204,104},{-174,124}})));

    Fluid.FittingsAndResistances.MultiPort CMT_DischargeSplit(
      redeclare package Medium = Medium_PHTS, nPorts_b=2)
      "Split one CMT outlet into the two parallel DCD outlet isolation valves"
      annotation (Placement(transformation(
          extent={{2,-4},{-2,4}},
          rotation=90,
          origin={-46,-118})));

    TRANSFORM.Fluid.Valves.ValveIncompressible CMT_OUT_ISO_V014(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      showName=false,
      checkValve=false,
      dp_nominal=data.dp_CMT_nominal,
      m_flow_nominal=data.m_flow_CMT_isolationValve_nominal,
      rho_nominal=Medium_PHTS.density(data.CMT_state_start)) annotation (Placement(transformation(
          extent={{4,4},{-4,-4}},
          rotation=90,
          origin={-56,-138})));

    TRANSFORM.Fluid.Valves.ValveIncompressible CMT_OUT_ISO_V015(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      showName=false,
      checkValve=false,
      dp_nominal=data.dp_CMT_nominal,
      m_flow_nominal=data.m_flow_CMT_isolationValve_nominal,
      rho_nominal=Medium_PHTS.density(data.CMT_state_start)) annotation (Placement(transformation(
          extent={{4,4},{-4,-4}},
          rotation=90,
          origin={-38,-138})));

    Fluid.FittingsAndResistances.MultiPort CMT_DischargeMerge(
      redeclare package Medium = Medium_PHTS,
      nPorts_b=2)
      "Merge the two parallel CMT outlet isolation-valve branches"
      annotation (Placement(transformation(
          extent={{2,-4},{-2,4}},
          rotation=270,
          origin={-48,-148})));

    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_CMT_INJ(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=data.R_CMT_injection)
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=90,
          origin={-47,-159})));

    TRANSFORM.Fluid.Valves.CheckValve CMT_OUT_CV016(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_check)
      "First normally-open series check valve in the CMT discharge line"
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=90,
          origin={-47,-171})));

    TRANSFORM.Fluid.Valves.CheckValve CMT_OUT_CV017(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_check)
      "Second normally-open series check valve in the CMT discharge line"
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=90,
          origin={-47,-185})));

    // The accumulator model contains a finite water inventory pressurized by a
    // nitrogen cushion. Each DVI train represents one physical accumulator.

    Accumulator_Nitrogen ACC(
      redeclare package Medium = Medium_PHTS,
      nTanks=data.nACC_perTrain,
      V_total_single=data.V_ACC_total_single,
      V_water_start_single=data.V_ACC_water_start_single,
      p_gas_start=data.p_ACC_start,
      T_water_start=data.T_ACC_start,
      n_polytropic=data.n_ACC_polytropic,
      dheight=data.dheight_ACC)
      annotation (Placement(transformation(
          extent={{-11,-12},{11,12}},
          rotation=0,
          origin={-17,-104})));

    TRANSFORM.Fluid.Valves.ValveIncompressible ACC_Valve(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      showName=false,
      checkValve=true,
      dp_nominal=data.dp_ACC_nominal,
      m_flow_nominal=data.m_flow_ACC_nominal,
      rho_nominal=ACC.rho_start)
      annotation (Placement(transformation(
          extent={{-7,-7},{7,7}},
          rotation=-90,
          origin={-17,-139})));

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
      "Finite-inventory atmospheric IRWST with gravity head"
      annotation (Placement(transformation(
          extent={{-11,-11},{11,11}},
          rotation=0,
          origin={3,-107})));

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
      "Equivalent IRWST isolation and check-valve injection path"
      annotation (Placement(transformation(
          extent={{-7,-7},{7,7}},
          rotation=-90,
          origin={3,-139})));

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
          origin={-42,48})));

    Modelica.Fluid.Sources.Boundary_pT containment_ADS_sink(
      redeclare package Medium = Medium_PHTS,
      p=101325,
      T=data.T_CMT_start,
      nPorts=1)
      annotation (Placement(transformation(
          extent={{6,-6},{-6,6}},
          rotation=90,
          origin={-42,80})));

    // CMT  actuatorBus.CMT_INJ_opening PBL
    Fluid.FittingsAndResistances.SpecifiedResistance res_downcomer(redeclare
        package Medium = Medium_PHTS,
      showName=false,                 R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          origin={-74,-229},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.Sensors.MassFlowRate FW_massFlowRate(
      redeclare package Medium = Medium,
      use_T_start=false,
      h_start=data.h_inlet_shell) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={88,-24})));
    Fluid.FittingsAndResistances.SpecifiedResistance           res_SGshellOutlet1(
        redeclare package Medium = Medium, R=1*p_units/data.m_flow_shellSide_plant_total)
      "两台 SG 共用主蒸汽出口阻力，按全厂两台 SG 总蒸汽流量定标"
      annotation (Placement(transformation(
          origin={80,14.5},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));
    Fluid.Sensors.MassFlowRate Steam_massFlowRate(
      redeclare package Medium = Medium,
      use_T_start=false,
      h_start=data.h_vsat)
      annotation (Placement(transformation(extent={{96,8},{108,20}})));
    TRANSFORM.Fluid.Valves.ValveLinear MSIV_Valve(
      redeclare package Medium = Medium,
      dp_nominal=1e3,
      m_flow_nominal=data.m_flow_shellSide_plant_total)
      "主蒸汽隔离阀：S 信号后切断二次侧蒸汽出口，避免给水已关而蒸汽边界仍持续抽空汽包"
      annotation (Placement(transformation(extent={{132,8},{144,20}})));
    Fluid.Volumes.SimpleVolume mainSteamHeader(
      redeclare package Medium = Medium,
      p_start=data.p_shellSide,
      use_T_start=false,
      h_start=data.h_vsat - 1e5,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=
            data.V_mainSteamHeader))
      "主蒸汽隔离阀上游的等效蒸汽容积：保留 SG 侧蒸汽缓冲，减少事故后固定压力外边界硬抽汽"
      annotation (Placement(transformation(extent={{112,8},{124,20}})));
    TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow FW_pump(
      redeclare package Medium = Medium,
      use_input=true,
      m_flow_nominal=data.m_flow_FW_perSG_nominal) annotation (Placement(
          transformation(
          extent={{-10,10},{10,-10}},
          rotation=90,
          origin={88,-48})));
    TRANSFORM.Fluid.Machines.Pump_nParallel RCP_pump(
      redeclare package Medium = Medium_PHTS,
      use_input=true,
      m_flow_single_nominal=data.m_flow_single_nominal,
      nParallel=data.nRCP_total/2)
      annotation (Placement(transformation(extent={{132,-244},{112,-224}})));
    Modelica.Blocks.Routing.RealPassThrough RCP_flow_command
      "从 expandable actuatorBus 读取 RCP 请求流量";
    BaseClasses.RealExpression_NoName RCP_flow_suction_limited(
      y=max(
        RCP_flow_command.y,
        data.RCP_suction_flow_floor_frac*data.m_flow_single_nominal)*noEvent(min(
        1,
        max(
          0,
          (steamGenerator.p_outletPlenum - data.p_RCP_suction_min)/
          data.dp_RCP_suction_band))))
      "当吸入口压力接近真空时平滑抑制给定 RCP 流量"  annotation (Placement(transformation(
      extent={{22,-9},{-22,9}},
      rotation=0,
      origin={190,-203})));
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
          origin={10,-242})));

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
      annotation (Placement(transformation(extent={{-348,62},{-320,78}})));

    BaseClasses.RealExpression_NoName subcool_hotLeg(y=
          Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - hotLeg.mediums[
          1].T)
      annotation (Placement(transformation(extent={{-348,46},{-320,62}})));
    BaseClasses.RealExpression_NoName coldLegBrokenFlowUpstream(
      y=coldlegBroken.port_a.m_flow)
      "进入单根破口冷管段的流量"
      annotation (Placement(transformation(extent={{-349,-110},{-319,-94}})));
    BaseClasses.RealExpression_NoName coldLegBrokenFlowToDowncomer(
      y=-coldBreak_Junction.port_2.m_flow)
      "破口排放后继续流向下降段的破口冷管段剩余流量"
      annotation (Placement(transformation(extent={{-349,-132},{-319,-116}})));
    BaseClasses.RealExpression_NoName T_sat_breakInlet(
      y=Medium_PHTS.saturationTemperature(coldBreak_Junction.medium.p) - 273.15)
      annotation (Placement(transformation(extent={{-348,32},{-320,48}})));
    BaseClasses.RealExpression_NoName subcool_breakInlet(
      y=Medium_PHTS.saturationTemperature(coldBreak_Junction.medium.p) -
        coldBreak_Junction.medium.T)
      annotation (Placement(transformation(extent={{-348,16},{-320,32}})));
    BaseClasses.RealExpression_NoName breakFlashWeightSubcool(
      y=noEvent(max(0, min(1,
        (subcool_breakInlet.y - data.break_subcool_low)/
        max(1e-3, data.break_subcool_high - data.break_subcool_low)))))
      annotation (Placement(transformation(extent={{-348,-14},{-320,2}})));
    BaseClasses.RealExpression_NoName breakTwoPhasePressureEnable(
      y=noEvent(max(0, min(1,
        (break_twophase_p_high_effective - RCS_pressurizer.y)/
        max(1.0, break_twophase_p_high_effective - break_twophase_p_low_effective)))))
      annotation (Placement(transformation(extent={{-348,-26},{-320,-10}})));
    BaseClasses.RealExpression_NoName breakTwoPhaseTimeEnable(
      y=noEvent(if break_twophase_time_full_effective <=
          break_twophase_time_start_effective then 1 else max(0, min(1,
          (time - break_twophase_time_start_effective)/max(1.0,
          break_twophase_time_full_effective -
          break_twophase_time_start_effective)))))
      annotation (Placement(transformation(extent={{-348,-36},{-320,-20}})));
    BaseClasses.RealExpression_NoName breakTwoPhaseLateTaper(
      y=noEvent(if time <= break_twophase_decay_start_effective then 1 else
          break_twophase_decay_floor_effective + (1 - break_twophase_decay_floor_effective)*
          max(0, min(1, 1 - (time - break_twophase_decay_start_effective)/
          max(1.0, break_twophase_decay_full_effective -
          break_twophase_decay_start_effective)))))
      annotation (Placement(transformation(extent={{-348,-58},{-320,-42}})));
    BaseClasses.RealExpression_NoName breakTwoPhaseWeight(
      y=(1 - breakFlashWeightSubcool.y)*breakTwoPhasePressureEnable.y*
        breakTwoPhaseTimeEnable.y*breakTwoPhaseLateTaper.y)
      annotation (Placement(transformation(extent={{-124,-274},{-96,-258}})));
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
      annotation (Placement(transformation(extent={{-124,-284},{-96,-268}})));
    BaseClasses.RealExpression_NoName breakFlashLargeBoost(
      y=noEvent(1 + break_flash_boost_effective*max(0, min(1,
          1 - (time - break_flash_boost_decay_start_effective)/
          max(1.0, break_flash_boost_decay_full_effective -
          break_flash_boost_decay_start_effective)))))
      annotation (Placement(transformation(extent={{-124,-264},{-96,-248}})));
    BaseClasses.RealExpression_NoName coldLegIntactFlowTotal(
      y=coldleg.port_a.m_flow)
      "三根完整冷管段的总流量"
      annotation (Placement(transformation(extent={{-349,-80},{-319,-64}})));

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
    TRANSFORM.Fluid.Valves.ValveIncompressible PZR_sprayControlValve(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      dp_nominal=data.dp_PZR_spray_nominal,
      m_flow_nominal=data.m_flow_PZR_spray_nominal,
      rho_nominal=data.m_flow_PZR_spray_nominal/
        data.V_flow_PZR_spray_nominal,
      opening_nominal=1,
      checkValve=true)
      "DCD 700 gpm 稳压器喷淋控制阀；采用不可压缩液体平方根压差特性"
      annotation (Placement(transformation(
          extent={{-4,4},{4,-4}},
          rotation=-90,
          origin={-84,63})));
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
            rotation=0, extent={{-70,-284},{-28,-246}})));
    SteamGenerator steamGenerator(
      redeclare package Medium_PHTS = Medium_PHTS,
      redeclare package Medium = Medium,
      data=data,
      breakLargeWeight=breakLargeWeight,
      p_units=p_units)
          annotation (
       Placement(transformation(rotation=0, extent={{0,-28},{56,30}})));
    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface
                                                 hotLeg1(
      nParallel=data.nParallel_hotleg/2,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_nominal/2,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      use_HeatTransfer=true,
      exposeState_b=true,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_hotleg,
          length=data.length_hotleg,
          nV=2),
      T_a_start(displayUnit="K") = data.T_core_outlet_nominal)
                 annotation (Placement(transformation(
          extent={{13,-13},{-13,13}},
          rotation=0,
          origin={-181,-1})));

    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_toHeader1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=180,
          origin={-148,-2})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance
                                                     res_hotLeg1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)                         annotation (
        Placement(transformation(
          origin={-208,-2},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));
    TRANSFORM.Fluid.Valves.ValveVaporizing ADS4_Valve1(
      redeclare package Medium = Medium_PHTS,
      CvData=Modelica.Fluid.Types.CvTypes.Av,
      Av=data.Av_ADS4,
      allowFlowReversal=false,
      checkValve=true,
      dp_nominal=data.dp_ADS4_nominal,
      m_flow_nominal=data.m_flow_ADS4_nominal,
      filteredOpening=true,
      riseTime=data.ADS4_riseTime + breakLargeWeight*(data.ADS4_riseTime_large
           - data.ADS4_riseTime),
      leakageOpening=data.ADS4_leakageOpening + breakLargeWeight*(data.ADS4_leakageOpening_large
           - data.ADS4_leakageOpening)) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={-160,38})));
    Modelica.Fluid.Sources.Boundary_pT containment_ADS_sink1(
      redeclare package Medium = Medium_PHTS,
      p=101325,
      T=data.T_CMT_start,
      nPorts=1)
      annotation (Placement(transformation(
          extent={{6,-6},{-6,6}},
          rotation=90,
          origin={-160,78})));
    SteamGenerator steamGenerator1(
      redeclare package Medium_PHTS = Medium_PHTS,
      redeclare package Medium = Medium,
      data=data,
      breakLargeWeight=breakLargeWeight,
      p_units=p_units)
          annotation (
       Placement(transformation(rotation=0, extent={{-226,-26},{-276,28}})));

    TRANSFORM.Fluid.Machines.Pump_nParallel RCP_pump1(
      redeclare package Medium = Medium_PHTS,
      use_input=true,
      m_flow_single_nominal=data.m_flow_single_nominal,
      nParallel=data.nRCP_total/2)
      annotation (Placement(transformation(extent={{-286,-224},{-266,-244}})));
    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface
                                                 coldleg1(
      nParallel=2,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_single_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      exposeState_b=true,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2)) annotation (Placement(transformation(
          extent={{-12,12},{12,-12}},
          rotation=0,
          origin={-202,-234})));

    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance
                                                     res_coldLegIntact1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      "三根完整冷管段等效支路的流量平衡阻力"
      annotation (Placement(transformation(
          origin={-232,-234},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.TeeJunctionVolume PZR_sprayTakeoffLeft(
      redeclare package Medium = Medium_PHTS,
      V=0.02,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal)
      "左侧冷管段稳压器喷淋取水三通"
      annotation (Placement(transformation(extent={{-6,-6},{6,6}},
          origin={-252,-234})));
    CMT_TwoPort CMT1(
      redeclare package Medium = Medium_PHTS,
      A=data.nCMT_perTrain*data.crossArea_CMT,
      V0=0,
      p_start=data.p_nominal,
      level_start=data.length_CMT,
      T_start=data.T_CMT_start,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      use_fixed_h=true,
      dheight_bottom=data.dheight_CMT_to_DVI)
      annotation (Placement(transformation(
          extent={{-14,-12},{14,12}},
          rotation=0,
          origin={-240,-96})));
    Fluid.Pipes.GenericPipe_MultiTransferSurface CMT1_PBL(
      redeclare package Medium = Medium_PHTS,
      p_a_start=data.p_nominal,
      p_b_start=data.p_nominal,
      T_a_start=data.T_core_inlet_nominal,
      T_b_start=data.T_CMT_start,
      m_flow_a_start=0,
      exposeState_b=true,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.diameter_CMT_PBL,
          length=data.length_CMT_PBL,
          angle=1.5707963267949,
          nV=2))
      "CMT pressure-balance line from the cold leg to the CMT inlet diffuser"
      annotation (Placement(transformation(
          extent={{-8,-8},{8,8}},
          rotation=90,
          origin={54,-132})));
    SpecifiedResistance_NoState CMT1_InletDiffuser(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_inlet_diffuser)
      "Hydraulic placeholder for the CMT inlet diffuser; DCD gives minimum flow area"
      annotation (Placement(transformation(
          extent={{5,-6},{-5,6}},
          rotation=90,
          origin={-240,-73})));
    Fluid.FittingsAndResistances.MultiPort CMT1_DischargeSplit(
      redeclare package Medium = Medium_PHTS,
      nPorts_b=2)
      "Split one CMT outlet into the two parallel DCD outlet isolation valves"
      annotation (Placement(transformation(
          extent={{2,-4},{-2,4}},
          rotation=90,
          origin={-240,-118})));

    TRANSFORM.Fluid.Valves.ValveIncompressible CMT1_OUT_ISO_V014(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      showName=false,
      checkValve=false,
      dp_nominal=data.dp_CMT_nominal,
      m_flow_nominal=data.m_flow_CMT_isolationValve_nominal,
      rho_nominal=Medium_PHTS.density(data.CMT_state_start)) annotation (Placement(transformation(
          extent={{6,6},{-6,-6}},
          rotation=90,
          origin={-248,-130})));

    TRANSFORM.Fluid.Valves.ValveIncompressible CMT1_OUT_ISO_V015(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      showName=false,
      checkValve=false,
      dp_nominal=data.dp_CMT_nominal,
      m_flow_nominal=data.m_flow_CMT_isolationValve_nominal,
      rho_nominal=Medium_PHTS.density(data.CMT_state_start)) annotation (Placement(transformation(
          extent={{6,6},{-6,-6}},
          rotation=90,
          origin={-234,-130})));

    Fluid.FittingsAndResistances.MultiPort CMT1_DischargeMerge(
      redeclare package Medium = Medium_PHTS,
      nPorts_b=2)
      "Merge the two parallel CMT outlet isolation-valve branches"
      annotation (Placement(transformation(
          extent={{2,-4},{-2,4}},
          rotation=270,
          origin={-240,-144})));

    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_CMT_INJ1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=data.R_CMT_injection)
      annotation (Placement(transformation(
          extent={{4,-4},{-4,4}},
          rotation=90,
          origin={-240,-152})));

    TRANSFORM.Fluid.Valves.CheckValve CMT1_OUT_CV016(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_check)
      "First normally-open series check valve in the CMT discharge line"
      annotation (Placement(transformation(
          extent={{6,-5},{-6,5}},
          rotation=90,
          origin={-241,-170})));

    TRANSFORM.Fluid.Valves.CheckValve CMT1_OUT_CV017(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_check)
      "Second normally-open series check valve in the CMT discharge line"
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=90,
          origin={-241,-187})));
    TRANSFORM.AP1000_test.AP1000_SBLOCA_LetfAndRight.Accumulator_Nitrogen
                         ACC1(
      redeclare package Medium = Medium_PHTS,
      nTanks=data.nACC_perTrain,
      V_total_single=data.V_ACC_total_single,
      V_water_start_single=data.V_ACC_water_start_single,
      p_gas_start=data.p_ACC_start,
      T_water_start=data.T_ACC_start,
      n_polytropic=data.n_ACC_polytropic,
      dheight=data.dheight_ACC)
      annotation (Placement(transformation(
          extent={{-10,-13},{10,13}},
          rotation=0,
          origin={-218,-103})));
    TRANSFORM.Fluid.Valves.ValveIncompressible ACC_Valve1(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      showName=false,
      checkValve=true,
      dp_nominal=data.dp_ACC_nominal,
      m_flow_nominal=data.m_flow_ACC_nominal,
      rho_nominal=ACC1.rho_start)
      annotation (Placement(transformation(
          extent={{-7,7},{7,-7}},
          rotation=-90,
          origin={-217,-161})));
    TRANSFORM.Fluid.Volumes.ExpansionTank_1Port IRWST1(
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
      "Finite-inventory atmospheric IRWST with gravity head"
      annotation (Placement(transformation(
          extent={{-13,-13},{13,13}},
          rotation=0,
          origin={-193,-109})));
    TRANSFORM.Fluid.Valves.ValveIncompressible IRWST_Valve1(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=false,
      checkValve=true,
      dp_nominal=data.dp_IRWST_nominal,
      m_flow_nominal=data.m_flow_IRWST_nominal,
      rho_nominal=Medium_PHTS.density(Medium_PHTS.setState_pT(data.p_IRWST_surface,
          data.T_IRWST_start)))
      "Equivalent IRWST isolation and check-valve injection path"
      annotation (Placement(transformation(
          extent={{-8,8},{8,-8}},
          rotation=-90,
          origin={-194,-160})));
    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface DVI1(
      redeclare package Medium = Medium_PHTS,
      p_a_start=data.p_nominal,
      p_b_start=data.p_nominal,
      T_a_start=data.T_core_inlet_nominal,
      T_b_start=data.T_core_inlet_nominal,
      m_flow_a_start=0,
      exposeState_b=true,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.diameter_DVI,
          length=data.length_DVI,
          angle=data.angle_DVI,
          nV=2))
      "右侧 DVI 注入管初始充满一回路冷段水，事故前注入流量为 0" annotation (
        Placement(transformation(
          extent={{-7,-7},{7,7}},
          rotation=-90,
          origin={-171,-209})));
    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface DVI(
      redeclare package Medium = Medium_PHTS,
      p_a_start=data.p_nominal,
      p_b_start=data.p_nominal,
      T_a_start=data.T_core_inlet_nominal,
      T_b_start=data.T_core_inlet_nominal,
      m_flow_a_start=0,
      exposeState_b=true,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.diameter_DVI,
          length=data.length_DVI,
          angle=data.angle_DVI,
          nV=2))
      "左侧 DVI 注入管初始充满一回路冷段水，事故前注入流量为 0" annotation (
        Placement(transformation(
          extent={{-8,-8},{8,8}},
          rotation=-90,
          origin={-22,-214})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance
                                                     res_downcomer1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          origin={-174,-234.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.Volumes.MixingVolume DVIColdLegDowncomerMerge(
      redeclare package Medium = Medium_PHTS,
      nPorts_a=4,
      nPorts_b=1,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=0.1))
      "两个 DVI 和两条冷管段在下降段入口前的等效混合容积"
      annotation (Placement(transformation(
          extent={{-9.5,-10},{9.5,10}},
          rotation=-90,
          origin={-111.5,-148})));
    TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow FW_pump1(
      redeclare package Medium = Medium,
      use_input=true,
      m_flow_nominal=data.m_flow_FW_perSG_nominal) annotation (Placement(
          transformation(
          extent={{-10,-10},{10,10}},
          rotation=90,
          origin={-288,-34})));

    TRANSFORM.Fluid.Sensors.MassFlowRate
                               FW_massFlowRate1(
      redeclare package Medium = Medium,
      use_T_start=false,
      h_start=data.h_inlet_shell) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={-286,-4})));

    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface vesselBypassPipe(
      nParallel=1,
      redeclare package Medium = Medium_PHTS,
      energyDynamics=system.energyDynamics,
      momentumDynamics=system.momentumDynamics,
      allowFlowReversal=true,
      use_HeatTransfer=false,
      p_a_start=data.p_nominal,
      p_b_start=data.p_nominal - 1.43e5,
      T_a_start=data.T_core_inlet_nominal,
      T_b_start=data.T_core_inlet_nominal,
      m_flow_a_start=data.m_flow_vesselBypass_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          nV=2,
          length=data.length_vesselBypass,
          crossArea=data.crossArea_vesselBypass,
          perimeter=data.perimeter_vesselBypass,
          angle=Modelica.Constants.pi/2))
      "论文节点 116A 的两节点动态旁流通道"
      annotation (Placement(transformation(
          extent={{-10,-10},{10,10}},
          rotation=90,
          origin={-136,-136})));
    TRANSFORM.Fluid.FittingsAndResistances.NominalLoss res_vesselBypass(
      redeclare package Medium = Medium_PHTS,
      from_dp=true,
      p_nominal=data.p_nominal,
      T_nominal=data.T_core_inlet_nominal,
      dp_nominal=data.dp_vesselBypass_local_nominal,
      m_flow_nominal=data.m_flow_vesselBypass_nominal)
      "论文节点 116A 旁流入口、结构和出口的等效局部阻力"
      annotation (Placement(transformation(
          extent={{-8,-8},{8,8}},
          rotation=90,
          origin={-136,-162})));
  equation
    der(M_break_loss) = breakmodel1.m_break;//算累计破口流量的

    connect(coreSubchannel.port_a, res_coreInlet.port_b)
      annotation (Line(points={{-152,-148},{-152,-154.65}},
                                                        color={0,127,255}));
    connect(PressurizerHeader.port_1, res_toHeader.port_b)
      annotation (Line(points={{-74,-2},{-84.5,-2}}, color={0,127,255}));
    // 本 SBLOCA 调试配置中稳压器喷淋系统关闭。
    connect(PressurizerHeader.port_2, res_fromHeader.port_a)
      annotation (Line(points={{-66,-2},{-62.75,-2},{-62.75,-2},{-59.5,-2}},
                                                     color={0,127,255}));
    connect(coreSubchannel.port_b, res_coreOutlet.port_a)
      annotation (Line(points={{-152,-125},{-152,-120.35}},
                                                        color={0,127,255}));
    connect(core_outletPlenum.port_a, res_coreOutlet.port_b)
      annotation (Line(points={{-152,-96},{-152,-112.65}},
                                                       color={0,127,255}));
    connect(res_coreInlet.port_a, core_inletPlenum.port_b)
      annotation (Line(points={{-152,-162.35},{-152,-197.2}},color={0,127,255}));
    connect(core_outletPlenum.port_b, res_toHeader.port_a) annotation (Line(
          points={{-152,-84},{-152,-12},{-104,-12},{-104,-2},{-91.5,-2}},
                                                   color={0,127,255}));
    connect(res_fromHeader.port_b, hotLeg.port_a)
      annotation (Line(points={{-52.5,-2},{-52.5,-3},{-40,-3}},
                                                    color={0,127,255}));
    connect(res_SGshellOutlet1.port_a,steamGenerator.steamPort)
                                                       annotation (Line(points={{76.15,
            14.5},{70,14.5},{70,34},{52.08,34},{52.08,28.84}},
                                        color={0,127,255}));
    connect(FW_massFlowRate.port_b,steamGenerator.feedwaterPort)
      annotation (Line(points={{88,-18},{88,-6},{68,-6},{68,24},{57.12,24},{
            57.12,24.2}},                             color={0,127,255}));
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
      annotation (Line(points={{88,-30},{88,-38}}, color={0,127,255}));
    connect(FW_pump.port_a, port_a) annotation (Line(points={{88,-58},{88,-66},
            {106,-66},{106,-40},{120,-40}},
                        color={0,127,255}));
    connect(res_hotLeg.port_b,steamGenerator.port_a)  annotation (Line(points={{-0.15,
            -4},{-0.15,-27.42},{0,-27.42}},                         color={0,127,255}));
    connect(steamGenerator.port_b,  RCP_pump.port_a) annotation (Line(points={{56,-28},
            {56,-118},{74,-118},{74,-162},{138,-162},{138,-234},{132,-234}},
                                            color={0,127,255}));
    connect(RCP_pump.port_b, coldLegSplit.port_1)
      annotation (Line(points={{112,-234},{82,-234}},color={0,127,255}));
    connect(coldLegSplit.port_2, res_coldLegBroken.port_a)
      annotation (Line(points={{70,-234},{66,-234},{66,-242},{59.85,-242}},
        color={0,127,255}));
    connect(res_coldLegBroken.port_b, coldlegBroken.port_a)
      annotation (Line(points={{52.15,-242},{36,-242}}, color={0,127,255}));
    connect(coldlegBroken.port_b, coldBreak_Junction.port_1)
      annotation (Line(points={{16,-242},{14,-242}},
        color={0,127,255}));
    connect(coldLegSplit.port_3, res_coldLegIntact.port_a)
      annotation (Line(points={{76,-228},{76,-216},{59.85,-216}},
        color={0,127,255}));
    connect(res_coldLegIntact.port_b, coldleg.port_a)
      annotation (Line(points={{52.15,-216},{52.15,-218},{34,-218}},
                                                      color={0,127,255}));
    connect(CMT_PBL.port_b, CMT_InletDiffuser.port_a)
      annotation (Line(points={{39,-156},{39,-66},{-44,-66},{-44,-76}},
                                                               color={0,127,255}));
    connect(CMT_InletDiffuser.port_b, CMT.port_top)
      annotation (Line(points={{-44,-84},{-44,-86},{-45,-86},{-45,-88}},
                                                     color={0,127,255}));
    connect(CMT.port_bottom, CMT_DischargeSplit.port_a)
      annotation (Line(points={{-45,-110},{-45,-116},{-46,-116}},
                                                     color={0,127,255}));
    connect(CMT_OUT_ISO_V014.port_b, CMT_DischargeMerge.ports_b[1])
      annotation (Line(points={{-56,-142},{-56,-146},{-48.4,-146}},
                                                               color={0,127,255}));
    connect(CMT_OUT_ISO_V015.port_b, CMT_DischargeMerge.ports_b[2])
      annotation (Line(points={{-38,-142},{-38,-146},{-47.6,-146}},
                                                               color={0,127,255}));
    connect(CMT_DischargeMerge.port_a, res_CMT_INJ.port_a)
      annotation (Line(points={{-48,-150},{-48,-155.5},{-47,-155.5}},
                                                       color={0,127,255}));
    connect(coldleg.port_b, coldLegMerge.port_1)
      annotation (Line(points={{14,-218},{4,-218},{4,-222},{3,-222}},
        color={0,127,255}));
    connect(coldBreak_Junction.port_2, coldLegMerge.port_2)
      annotation (Line(points={{6,-242},{3,-242},{3,-236}},
        color={0,127,255}));
    connect(coldLegMerge.port_3, res_downcomer.port_a)
      annotation (Line(points={{-4,-229},{-70.15,-229}},
        color={0,127,255}));
    connect(coldBreak_Junction.port_3, breakmodel1.port_b)
      annotation (Line(points={{10,-246},{10,-265.063},{-34.825,-265.063}},
                                                                  color={0,127,255}));
    connect(Temp_walLiquid.port,pressurizer. heatTransfer_wall)
      annotation (Line(points={{-56,43},{-70,43}},          color={191,0,0}));
    connect(pressurizer.surgePort,pzrLiquidSurgeValve.port_a)
      annotation (Line(points={{-76,36},{-76,24},{-70,24}},
                                                     color={0,127,255}));
    connect(vaporHeater.port,pressurizer. vaporHeater) annotation (Line(points={{-90,47},
            {-85,47},{-85,45.8},{-82,45.8}},     color={191,0,0}));
    connect(liquidHeater.port,pressurizer. liquidHeater) annotation (Line(points={{-90,35},
            {-88,35},{-88,38},{-82,38},{-82,40.2}},          color={191,0,0}));
    connect(PZR_sprayControlValve.port_b,pressurizer. sprayPort) annotation (Line(points={{-84,59},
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
    connect(hotLeg.port_b, res_hotLeg.port_a)
      annotation (Line(points={{-14,-3},{-14,-4},{-7.85,-4}},
                                                    color={0,127,255}));
    connect(containment_ADS_sink.ports[1], ADS4_Valve.port_b)
      annotation (Line(points={{-42,74},{-42,54}},
                                                 color={0,127,255}));
    connect(ACC.port, ACC_Valve.port_a)
      annotation (Line(points={{-17,-116},{-17,-132}},
                                                     color={0,127,255}));
    connect(IRWST.port, IRWST_Valve.port_a)
      annotation (Line(points={{3,-116.24},{3,-124.12},{3,-124.12},{3,-132}},
                                                      color={0,127,255}));
    connect(actuatorBus.FWpump_m_flow_1, FW_pump.in_m_flow) annotation (Line(
        points={{30.1,100.1},{30.1,90},{186,90},{186,-48},{95.3,-48}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(RCP_flow_suction_limited.y, RCP_pump.in_m_flow) annotation (Line(
        points={{165.8,-203},{165.8,-160},{122,-160},{122,-226.7}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.SGpump_m_flow,steamGenerator.in_m_flow)
                                                          annotation (Line(
        points={{30.1,100.1},{30.1,38},{58.8,38},{58.8,12.6}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.reactivity_ControlRod, CR_reactivity.u) annotation (Line(
        points={{30.1,100.1},{59.4,100.1},{59.4,115}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));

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
    connect(sensorBus.CMT_Level, CMT_Level.y) annotation (Line(
        points={{-29.9,100.1},{-29.9,134},{-172.5,134}},
        color={239,82,82},
        pattern=LinePattern.Dash,
             thickness=0.5));
    connect(sensorBus.CMT_MassFraction, CMT_MassFraction.y)
      annotation (Line(points={{-29.9,100.1},{-29.9,134},{-164,134},{-164,124},
            {-172.5,124}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.ACC_MassFraction, ACC_MassFraction.y)
      annotation (Line(points={{-29.9,100.1},{-160,100.1},{-160,114},{-172.5,
            114}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.m_flow_boilerDrum, Steam_massFlowRate.m_flow) annotation (
       Line(
        points={{-29.9,100.1},{156,100.1},{156,26},{102,26},{102,16.16}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.m_flow_feedWater, FW_massFlowRate.m_flow) annotation (
        Line(
        points={{-29.9,100.1},{-29.9,90},{178,90},{178,-24},{90.16,-24}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.SG_drum_level_1, SG_drum_level_1.y)
      annotation (Line(points={{-29.9,100.1},{-80,100.1},{-80,106},{-100.5,106}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.SG_drum_level_2, SG_drum_level_2.y)
      annotation (Line(points={{-29.9,100.1},{-82,100.1},{-82,82},{-100.5,82}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(PZR_sprayTakeoffLeft.port_3, PZR_sprayControlValve.port_a)
      annotation (Line(points={{-252,-228},{-252,-200},{-170,-200},{-170,-44},{-80,
            -44},{-80,34},{-84,34},{-84,56},{-92,56},{-92,67},{-84,67}},
                            color={0,127,255}));
    connect(actuatorBus.PZR_spray_opening, PZR_sprayControlValve.opening)
      annotation (Line(points={{30.1,100.1},{44,100.1},{44,63},{-87.2,63}},
        color={111,216,99}, pattern=LinePattern.Dash));
    connect(ADS4_Valve.port_a, hotLeg.port_a) annotation (Line(points={{-42,42},{-42,
            -3},{-40,-3}},                          color={0,127,255}));
    connect(pzrLiquidSurgeValve.opening, pzrLiquidSurgeOpening.y) annotation (
        Line(points={{-74,19},{-82,19},{-82,18},{-86.5,18}}, color={0,0,127}));
    connect(actuatorBus.RCPpump_m_flow, RCP_flow_command.u);
    connect(t_after_trip_ANS.y, ANS1971_plus20_table.u);
    connect(DownComer.port_b, core_inletPlenum.port_a) annotation (Line(points={{-111,
            -196},{-112,-196},{-112,-216},{-152,-216},{-152,-206.8}},
                                                          color={0,127,255}));
    connect(res_downcomer.port_b, DVIColdLegDowncomerMerge.port_a[1])
      annotation (Line(points={{-77.85,-229},{-77.85,-230},{-84,-230},{-84,-132},
            {-111.875,-132},{-111.875,-142.3}},
                    color={0,127,255}));
    connect(res_downcomer1.port_a, DVIColdLegDowncomerMerge.port_a[2])
      annotation (Line(points={{-170.15,-234.5},{-138,-234.5},{-138,-236},{-84,
            -236},{-84,-132},{-111.625,-132},{-111.625,-142.3}},
                           color={0,127,255}));
    connect(DVI1.port_b, DVIColdLegDowncomerMerge.port_a[3]) annotation (Line(
        points={{-171,-216},{-172,-216},{-172,-226},{-164,-226},{-164,-234},{
            -138,-234},{-138,-236},{-84,-236},{-84,-132},{-111.375,-132},{
            -111.375,-142.3}},
        color={0,127,255}));
    connect(DVI.port_b, DVIColdLegDowncomerMerge.port_a[4]) annotation (Line(
        points={{-22,-222},{-22,-228},{-62,-228},{-62,-146},{-84,-146},{-84,
            -132},{-111.125,-132},{-111.125,-142.3}}, color={0,127,255}));
    connect(DVIColdLegDowncomerMerge.port_b[1], DownComer.port_a) annotation (
       Line(points={{-111.5,-153.7},{-110,-153.7},{-110,-162},{-111,-162}},
                                                            color={0,127,255}));
    connect(actuatorBus.MSIV_opening, MSIV_Valve.opening) annotation (Line(
        points={{30,100},{148,100},{148,28},{138,28},{138,18.8}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));

    connect(sensorBus.T_Core_Outlet, T_Core_Outlet.T) annotation (Line(
        points={{-29.9,100.1},{-29.9,-72},{-168,-72},{-168,-80},{-162.4,-80}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.T_Core_Inlet, T_Core_Inlet.T) annotation (Line(
        points={{-29.9,100.1},{-29.9,14},{-30,14},{-30,-72},{-168,-72},{-168,
            -214},{-162.4,-214}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));

    connect(breakFlashLargeBoost.y, breakmodel1.flashBoost) annotation (Line(
          points={{-94.6,-256},{-84,-256},{-84,-263.86},{-64.75,-263.86}},
          color={0,0,127}));
    connect(breakTwoPhaseWeight.y, breakmodel1.twoPhaseWeight) annotation (Line(
          points={{-94.6,-266},{-88,-266},{-88,-268.42},{-64.75,-268.42}},
          color={0,0,127}));
    connect(breakTwoPhaseLateBoostWeight.y, breakmodel1.lateTwoPhaseWeight)
      annotation (Line(points={{-94.6,-276},{-86,-276},{-86,-272.727},{-64.75,
            -272.727}}, color={0,0,127}));
    connect(pzrLiquidSurgeValve.port_b, PressurizerHeader.port_3)
      annotation (Line(points={{-70,14},{-70,2}}, color={0,127,255}));

    connect(res_toHeader1.port_b, res_toHeader.port_a)
      annotation (Line(points={{-144.5,-2},{-91.5,-2}}, color={0,127,255}));
    connect(res_toHeader1.port_a, hotLeg1.port_a)
      annotation (Line(points={{-151.5,-2},{-156,-2},{-156,-1},{-168,-1}},
                                                       color={0,127,255}));
    connect(res_hotLeg1.port_b, hotLeg1.port_b)
      annotation (Line(points={{-204.15,-2},{-194,-2},{-194,-1}},
                                                        color={0,127,255}));
    connect(containment_ADS_sink1.ports[1], ADS4_Valve1.port_b)
      annotation (Line(points={{-160,72},{-160,44}}, color={0,127,255}));
    connect(ADS4_Valve1.port_a, hotLeg1.port_a) annotation (Line(points={{-160,32},
            {-160,6},{-158,6},{-158,-2},{-156,-2},{-156,-1},{-168,-1}},
                                      color={0,127,255}));
    connect(res_hotLeg1.port_a, steamGenerator1.port_a) annotation (Line(points={{-211.85,
            -2},{-212,-2},{-212,-25.46},{-226,-25.46}},          color={0,127,
            255}));
    connect(steamGenerator1.port_b, RCP_pump1.port_a) annotation (Line(points={{-276,
            -26},{-276,-180},{-290,-180},{-290,-234},{-286,-234}},
                                                            color={0,127,255}));
    connect(res_coldLegIntact1.port_a, coldleg1.port_a) annotation (Line(points={{-228.15,
            -234},{-214,-234}},
                         color={0,127,255}));
    connect(RCP_pump1.port_b, PZR_sprayTakeoffLeft.port_1)
      annotation (Line(points={{-266,-234},{-258,-234}},
        color={0,127,255}));
    connect(PZR_sprayTakeoffLeft.port_2, res_coldLegIntact1.port_b)
      annotation (Line(points={{-246,-234},{-235.85,-234}},
        color={0,127,255}));
    connect(CMT1_PBL.port_b, CMT1_InletDiffuser.port_a)
      annotation (Line(points={{54,-124},{54,-66},{-240,-66},{-240,-68}},
                                                                  color={0,127,255}));
    connect(CMT1_InletDiffuser.port_b, CMT1.port_top)
      annotation (Line(points={{-240,-78},{-240,-84}}, color={0,127,255}));
    connect(CMT1.port_bottom, CMT1_DischargeSplit.port_a)
      annotation (Line(points={{-240,-108},{-240,-116}},
                                                       color={0,127,255}));
    connect(CMT1_DischargeSplit.ports_b[1], CMT1_OUT_ISO_V014.port_a)
      annotation (Line(points={{-239.6,-120},{-244,-120},{-244,-124},{-248,-124}},
                                                                  color={0,127,255}));
    connect(CMT1_DischargeSplit.ports_b[2], CMT1_OUT_ISO_V015.port_a)
      annotation (Line(points={{-240.4,-120},{-238,-120},{-238,-124},{-234,-124}},
                                                                  color={0,127,255}));
    connect(CMT1_OUT_ISO_V014.port_b, CMT1_DischargeMerge.ports_b[1])
      annotation (Line(points={{-248,-136},{-248,-142},{-240.4,-142}},
                                                                  color={0,127,255}));
    connect(CMT1_OUT_ISO_V015.port_b, CMT1_DischargeMerge.ports_b[2])
      annotation (Line(points={{-234,-136},{-239.6,-136},{-239.6,-142}},
                                                                  color={0,127,255}));
    connect(CMT1_DischargeMerge.port_a, res_CMT_INJ1.port_a)
      annotation (Line(points={{-240,-146},{-240,-149.2}},
                                                         color={0,127,255}));
    connect(ACC1.port, ACC_Valve1.port_a)
      annotation (Line(points={{-218,-116},{-217,-116},{-217,-154}},
                                                       color={0,127,255}));
    connect(IRWST1.port, IRWST_Valve1.port_a)
      annotation (Line(points={{-193,-119.92},{-194,-119.92},{-194,-152}},
                                                          color={0,127,255}));
    connect(res_CMT_INJ1.port_b, CMT1_OUT_CV016.port_a)
      annotation (Line(points={{-240,-154.8},{-240,-159.4},{-241,-159.4},{-241,
            -164}},                                      color={0,127,255}));
    connect(CMT1_OUT_CV016.port_b, CMT1_OUT_CV017.port_a)
      annotation (Line(points={{-241,-176},{-241,-182}},
                                                       color={0,127,255}));
    connect(CMT1_OUT_CV017.port_b, DVI1.port_a) annotation (Line(points={{-241,
            -192},{-242,-192},{-242,-198},{-184,-198},{-184,-196},{-171,-196},{
            -171,-202}},                               color={0,127,255}));
    connect(ACC_Valve1.port_b, DVI1.port_a) annotation (Line(points={{-217,-168},
            {-218,-168},{-218,-196},{-171,-196},{-171,-202}},
                                               color={0,127,255}));
    connect(IRWST_Valve1.port_b, DVI1.port_a) annotation (Line(points={{-194,
            -168},{-194,-196},{-171,-196},{-171,-202}},
                                                    color={0,127,255}));
    connect(res_CMT_INJ.port_b, CMT_OUT_CV016.port_a)
      annotation (Line(points={{-47,-162.5},{-47,-166}},
                                                       color={0,127,255}));
    connect(CMT_OUT_CV016.port_b, CMT_OUT_CV017.port_a)
      annotation (Line(points={{-47,-176},{-47,-180}},
                                                     color={0,127,255}));
    connect(CMT_OUT_CV017.port_b, DVI.port_a) annotation (Line(points={{-47,
            -190},{-48,-190},{-48,-194},{-22,-194},{-22,-206}},
                                            color={0,127,255}));
    connect(ACC_Valve.port_b, DVI.port_a)
      annotation (Line(points={{-17,-146},{-18,-146},{-18,-194},{-22,-194},{-22,
            -206}},                                  color={0,127,255}));
    connect(IRWST_Valve.port_b, DVI.port_a) annotation (Line(points={{3,-146},{
            2,-146},{2,-194},{-22,-194},{-22,-206}},
                                  color={0,127,255}));
    connect(coldleg1.port_b, res_downcomer1.port_b) annotation (Line(points={{-190,
            -234},{-183.925,-234},{-183.925,-234.5},{-177.85,-234.5}},
          color={0,127,255}));
    connect(port_a, port_a)
      annotation (Line(points={{120,-40},{120,-40}}, color={0,127,255}));
    connect(port_a, FW_pump1.port_a) annotation (Line(points={{120,-40},{64,-40},
            {64,-46},{-288,-46},{-288,-44}},   color={0,127,255}));
    connect(FW_massFlowRate1.port_a, FW_pump1.port_b)
      annotation (Line(points={{-286,-10},{-288,-10},{-288,-24}},
                                                       color={0,127,255}));
    connect(FW_massFlowRate1.port_b, steamGenerator1.feedwaterPort) annotation (
       Line(points={{-286,2},{-286,22.6},{-277,22.6}},  color={0,127,255}));
    connect(PRHR.ports, hotLeg1.heatPorts[:, 1]) annotation (Line(points={{
            -213.334,36},{-181,36},{-181,5.5}}, color={191,0,0}));
    connect(actuatorBus.PRHR_opening, PRHR.opening) annotation (Line(
        points={{30.1,100.1},{-248,100.1},{-248,36},{-237.534,36}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(CMT_PBL.port_a, coldlegBroken.port_a) annotation (Line(points={{39,
            -174},{39,-206},{40,-206},{40,-226},{42,-226},{42,-242},{36,-242}},
          color={0,127,255}));
    connect(CMT1_PBL.port_a, coldleg.port_a) annotation (Line(points={{54,-140},
            {54,-208},{42,-208},{42,-218},{34,-218}}, color={0,127,255}));
    connect(CMT_OUT_ISO_V014.port_a, CMT_DischargeSplit.ports_b[1]) annotation (
       Line(points={{-56,-134},{-56,-120},{-45.6,-120}}, color={0,127,255}));
    connect(CMT_DischargeSplit.ports_b[2], CMT_OUT_ISO_V015.port_a) annotation (
       Line(points={{-46.4,-120},{-38,-120},{-38,-134}}, color={0,127,255}));
    connect(actuatorBus.ADS4_relief_opening, ADS4_Valve1.opening) annotation (
        Line(
        points={{30.1,100.1},{-112,100.1},{-112,38},{-155.2,38}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ADS4_relief_opening, ADS4_Valve.opening) annotation (
        Line(
        points={{30.1,100.1},{30.1,74},{30,74},{30,48},{-37.2,48}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.CMT_INJ_opening, CMT1_OUT_ISO_V014.opening) annotation (
       Line(
        points={{30.1,100.1},{30.1,36},{-12,36},{-12,-48},{-172,-48},{-172,-130},
            {-243.2,-130}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.CMT_INJ_opening, CMT1_OUT_ISO_V015.opening) annotation (
       Line(
        points={{30.1,100.1},{30.1,36},{-12,36},{-12,-48},{-172,-48},{-172,-130},
            {-229.2,-130}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ACC_opening, ACC_Valve1.opening) annotation (Line(
        points={{30.1,100.1},{30.1,36},{-12,36},{-12,-48},{-174,-48},{-174,-146},
            {-230,-146},{-230,-161},{-222.6,-161}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.IRWST_opening, IRWST_Valve1.opening) annotation (Line(
        points={{30.1,100.1},{30.1,36},{-12,36},{-12,-48},{-172,-48},{-172,-144},
            {-200.4,-144},{-200.4,-160}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ACC_opening, ACC_Valve.opening) annotation (Line(
        points={{30.1,100.1},{30,100.1},{30,100},{188,100},{188,-138},{-11.4,
            -138},{-11.4,-139}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.IRWST_opening, IRWST_Valve.opening) annotation (Line(
        points={{30.1,100.1},{30.1,100},{188,100},{188,-138},{20,-138},{20,-139},
            {8.6,-139}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.FWpump_m_flow_2, FW_pump1.in_m_flow) annotation (Line(
        points={{30.1,100.1},{30,100.1},{30,100},{-298,100},{-298,-34},{-295.3,
            -34}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.SGpump_m_flow, steamGenerator1.in_m_flow) annotation (
       Line(
        points={{30.1,100.1},{30,100.1},{30,100},{-298,100},{-298,11.8},{-278.5,11.8}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ADS123_relief_opening, ADS123_Valve.opening)
      annotation (Line(
        points={{30.1,100.1},{30.1,64},{-66.8,64}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.Q_flow_liquidHeater, liquidHeater.Q_flow_ext)
      annotation (Line(
        points={{30.1,100.1},{30.1,100},{-300,100},{-300,34},{-94.2,34},{-94.2,
            35}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(RCP_flow_suction_limited.y, RCP_pump1.in_m_flow) annotation (Line(
          points={{165.8,-203},{165.8,-204},{-12,-204},{-12,-228},{-64,-228},{
            -64,-236},{-166,-236},{-166,-248},{-276,-248},{-276,-241.3}},
                           color={0,0,127}));
    connect(actuatorBus.CMT_INJ_opening, CMT_OUT_ISO_V014.opening) annotation (
        Line(
        points={{30.1,100.1},{30,100.1},{30,100},{188,100},{188,-138},{-52.8,
            -138}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.CMT_INJ_opening, CMT_OUT_ISO_V015.opening) annotation (
        Line(
        points={{30.1,100.1},{30,100.1},{30,100},{188,100},{188,-138},{-34.8,
            -138}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.coldBreak_opening, breakmodel1.u1) annotation (Line(
        points={{30.1,100.1},{30,100.1},{30,102},{-298,102},{-298,-262},{-182,
            -262},{-182,-259.427},{-64.75,-259.427}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(steamGenerator1.steamPort, res_SGshellOutlet1.port_a) annotation (
        Line(points={{-272.5,26.92},{-98,26.92},{-98,26},{76,26},{76,20},{76.15,
            20},{76.15,14.5}}, color={0,127,255}));
    connect(vesselBypassPipe.port_a, res_vesselBypass.port_b)
      annotation (Line(points={{-136,-146},{-136,-156.4}}, color={0,127,255}));
    connect(res_vesselBypass.port_a, core_inletPlenum.port_b) annotation (Line(
          points={{-136,-167.6},{-136,-188},{-152,-188},{-152,-197.2}}, color={
            0,127,255}));
    connect(vesselBypassPipe.port_b, core_outletPlenum.port_a) annotation (Line(
          points={{-136,-126},{-136,-106},{-152,-106},{-152,-96}}, color={0,127,
            255}));
    connect(T_Core_Outlet.port, core_outletPlenum.port_b)
      annotation (Line(points={{-160,-84},{-152,-84}}, color={0,127,255}));
    connect(T_Core_Inlet.port, core_inletPlenum.port_a) annotation (Line(points
          ={{-160,-210},{-152,-210},{-152,-206.8}}, color={0,127,255}));
    annotation (
      defaultComponentName="PHS",
      Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-300,-280},{
              220,140}})),
      Icon(coordinateSystem(extent={{-300,-280},{220,140}}), graphics={
          Text(
            extent={{-90,74},{98,66}},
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

  model CS_SBLOCA_Stage2
    extends BaseClasses.Partial_ControlSystem;

    import Modelica.Units.SI;

    parameter Data.Data_CMT data
      annotation (Placement(transformation(extent={{-10,-90},{10,-70}})));

    // ============================================================
    // 启用开关
    // ============================================================
    parameter Boolean use_CR_control = true;
    parameter Boolean use_SGpump_control = true;
    parameter Boolean use_PZRheater_control = true
      "启用稳压器加热与喷淋双向压力控制";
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

     parameter Real ADS4_mass_frac=0.20
    "Paper logic: ADS-4 is enabled when CMT inventory/level reaches 20%";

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
    parameter Real reactivity_bias = 2.02e-3;
    parameter SI.MassFlowRate SGpump_bias =
        data.m_flow_SG_recirc_nominal;
    parameter SI.MassFlowRate FWpump_bias =
        data.m_flow_FW_perSG_nominal;
    parameter SI.HeatFlowRate PZRheater_bias = 7.2e4
      "低压侧加热过渡带的最大维持加热功率；高于压力定值时降为零";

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
    parameter Real K_PZRheater = 2
      "低于加热过渡带后的附加比例加热增益；提高恢复速度";
    parameter SI.PressureDifference dp_PZRheater_transition=1.0e4
      "低于压力定值时，维持加热从零增加到 PZRheater_bias 的过渡压力带";
    parameter SI.PressureDifference dp_PZR_spray_full=1.0e6
      "超过死区后达到全喷淋的压力带宽；增大至 1 MPa 以降低启动超压时的喷淋控制增益";
    parameter Real PZR_spray_opening_normal_max(min=0, max=1)=0.05
      "稳态及正常压力控制阶段喷淋最大开度；在抑制过量喷淋的同时降低初始化压力峰值";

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
        0.6*data.m_flow_SG_recirc_nominal;

    parameter SI.MassFlowRate SGpump_max =
        1.2*data.m_flow_SG_recirc_nominal;

    parameter SI.MassFlowRate FWpump_min = 0;
    parameter SI.MassFlowRate FWpump_max =
        1.5*data.m_flow_FW_perSG_nominal;
    parameter Real K_FW_level(unit="kg/(s.m)")=100
      "汽包液位P控制增益；低液位增加给水";
    parameter SI.MassFlowRate FW_level_correction_max=
        0.1*data.m_flow_FW_perSG_nominal
      "正常液位控制对名义给水的最大正负修正量";

    parameter SI.HeatFlowRate PZRheater_min = 0;
    parameter SI.HeatFlowRate PZRheater_max = data.Q_PZRheater_proportional;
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
    parameter SI.Time ADS4_open_time=5
      "等效 ADS-4 通道开启斜坡时间";
    parameter SI.Time ADS2_delay_after_ADS1=48
      "ADS-1 后 ADS-2 动作延迟";
    parameter SI.Time ADS3_delay_after_ADS2=120
      "ADS-2 后 ADS-3 动作延迟";
    parameter SI.Time ADS4_delay_after_ADS3=120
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

    Modelica.Blocks.Routing.RealPassThrough SG_drum_level_1_bus
      "从 sensorBus 读取 SG 1 汽包液位"
      annotation (Placement(transformation(extent={{-72,-56},{-52,-36}})));
    Modelica.Blocks.Routing.RealPassThrough SG_drum_level_2_bus
      "从 sensorBus 读取 SG 2 汽包液位"
      annotation (Placement(transformation(extent={{-72,-74},{-52,-54}})));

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

    Modelica.Blocks.Sources.RealExpression FWpump_cmd_1(y=if
          use_FW_isolation and S_signal and
          time_after_S >= FW_delay_after_S then FWpump_bias*(1 -
          (1 - FW_flow_frac_min)*min(1, (time_after_S -
          FW_delay_after_S)/FW_close_time)) else min(FWpump_max, max(FWpump_min,
          FWpump_bias + max(-FW_level_correction_max,
          min(FW_level_correction_max, K_FW_level*(data.level_SG_drum_start -
          SG_drum_level_1_bus.y))))))
      "SG 1 名义给水加有限幅汽包液位P修正；S 信号后隔离逻辑优先"
      annotation (Placement(transformation(extent={{20,40},{42,56}})));

    Modelica.Blocks.Sources.RealExpression FWpump_cmd_2(y=if
          use_FW_isolation and S_signal and
          time_after_S >= FW_delay_after_S then FWpump_bias*(1 -
          (1 - FW_flow_frac_min)*min(1, (time_after_S -
          FW_delay_after_S)/FW_close_time)) else min(FWpump_max, max(FWpump_min,
          FWpump_bias + max(-FW_level_correction_max,
          min(FW_level_correction_max, K_FW_level*(data.level_SG_drum_start -
          SG_drum_level_2_bus.y))))))
      "SG 2 名义给水加有限幅汽包液位P修正；S 信号后隔离逻辑优先"
      annotation (Placement(transformation(extent={{20,28},{42,44}})));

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
      y=if (S_signal and time_after_S >= CMT_delay_after_S) then
          0
        else if not use_PZRheater_control then
          PZRheater_bias
        else
          noEvent(min(
            PZRheater_max,
            max(
              PZRheater_min,
              PZRheater_bias*max(0, min(1,
                (p_pzr_set - RCS_pressurizer_bus.y)/
                 dp_PZRheater_transition))
              + K_PZRheater*max(0,
                  p_pzr_set - dp_PZRheater_transition -
                  RCS_pressurizer_bus.y)))))
      "压力低于定值时启用加热；定值以上加热为零"
      annotation (Placement(transformation(extent={{20,16},{42,32}})));

    Modelica.Blocks.Sources.RealExpression PZR_spray_cmd(
      y=if not use_PZRheater_control then 1e-6 else noEvent(max(
        1e-6, min(PZR_spray_opening_normal_max,
        PZR_spray_opening_normal_max*
        (RCS_pressurizer_bus.y - p_pzr_set)/
        dp_PZR_spray_full))))
      "当前模型不模拟硼浓度输运，取消小连续喷淋；仅在压力高于定值时开启调压喷淋"
      annotation (Placement(transformation(extent={{20,4},{42,20}})));

    parameter Real CMT_opening_before_ADS1(min=0, max=1)=0.35
      "ADS 前 CMT 等效水力开度，用于保持已校准的约 35 kg/s 阀门能力";
    parameter Real CMT_opening_max=1
      "ADS-1 降压开始后 CMT 注入通道全开";
    parameter SI.Time CMT_post_ADS4_close_time=30
      "ADS-4 动作后 CMT 排空完成的等效斜坡时间";

  //   Modelica.Blocks.Sources.RealExpression CMT_INJ_opening_cmd(
  //     y=if not S_signal or time_after_S < CMT_delay_after_S then
  //         0
  //       else
  //         (if ADS1_signal then CMT_opening_max else CMT_opening_before_ADS1)*min(
  //           1,
  //           (time_after_S - CMT_delay_after_S)/CMT_open_time)*
  //           (if ADS1_signal then
  //              1
  //            else
  //              (1 - (1 - CMT_opening_during_ACC_effective)*
  //                noEvent(min(1, max(0,
  //                  (data.p_ACC_start - dp_ACC_check_effective -
  //                   RCS_pressurizer_bus.y)/dp_ACC_open_band)))*
  //                noEvent(min(1, max(0,
  //                  (ACC_mass_frac_bus.y - ACC_inventory_active_min)/
  //                  ACC_inventory_transition)))))*
  //           (if ADS4_signal then
  //              noEvent(max(0,
  //                1 - (time - t_ADS4_actual)/CMT_post_ADS4_close_time))
  //            else
  //              1))
    Modelica.Blocks.Sources.RealExpression CMT_INJ_opening_cmd(
    y=if not S_signal or time_after_S < CMT_delay_after_S
      then 0
      else 1)
      annotation (Placement(transformation(extent={{20,8},{42,24}})));

    Modelica.Blocks.Sources.RealExpression PRHR_opening_cmd(
      y=if not S_signal or time_after_S < PRHR_delay_after_S then
          0
        else
          min(1, (time_after_S - PRHR_delay_after_S)/PRHR_open_time))
      annotation (Placement(transformation(extent={{20,-4},{42,12}})));

    parameter Real ACC_opening_max = 1.0
      "Normal fully-open command for the accumulator isolation path";
    parameter Real ACC_opening_max_largeBreak(min=0, max=1)=1.0
      "Accumulator isolation-path opening limit for large-break cases";

    // The isolation path is enabled by the safeguards signal. The pressure
    // permissive follows the paper value: accumulator injection starts when
    // the RCS pressure falls to 4.83 MPa.
  //   Modelica.Blocks.Sources.RealExpression ACC_opening_cmd(
  //     y=if not S_signal then
  //         0
  //       else
  //         (ACC_opening_max + largeBreakWeight*(ACC_opening_max_largeBreak - ACC_opening_max))*min(1, time_after_S/ACC_open_time)*
  //           min(1, max(0,
  //             (data.p_ACC_injection_start -
  //              RCS_pressurizer_bus.y)/dp_ACC_open_band)))
  //     annotation (Placement(transformation(extent={{20,-16},{42,0}})));
    Modelica.Blocks.Sources.RealExpression ACC_opening_cmd(y=if not S_signal
           then 0 else min(1, max(0, (data.p_ACC_injection_start -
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
  //   Modelica.Blocks.Sources.RealExpression IRWST_opening_cmd(
  //     y=if use_IRWST_time_debug and time >= t_IRWST_debug then
  //         noEvent(min(1, max(0, (time - t_IRWST_debug)/IRWST_open_time)))
  //       else if ADS4_signal and time >= t_ADS4_actual + IRWST_delay_after_ADS4_effective then
  //         noEvent(min(1, max(0,
  //           (time - t_ADS4_actual - IRWST_delay_after_ADS4_effective)/IRWST_open_time)))
  //       else 0)
  //     "等效 IRWST 重力注入通道延迟开启"
  //     annotation (Placement(transformation(extent={{20,-60},{42,-44}})));
    parameter SI.PressureDifference dp_IRWST_open_band=1e5
      "Pressure smoothing band for sustained IRWST gravity-injection permissive";
    Modelica.Blocks.Sources.RealExpression IRWST_opening_cmd(y=if ADS4_signal
           and RCS_pressurizer_bus.y <= data.p_IRWST_injection_start then noEvent(
           min(1, max(0, (data.p_IRWST_injection_start - RCS_pressurizer_bus.y)/
          dp_IRWST_open_band))) else 0)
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
    connect(sensorBus.SG_drum_level_1, SG_drum_level_1_bus.u)
      annotation (Line(points={{-29.9,-99.9},{-84,-99.9},{-84,-46},{-74,-46}},
        color={255,204,51}, pattern=LinePattern.Dash));
    connect(sensorBus.SG_drum_level_2, SG_drum_level_2_bus.u)
      annotation (Line(points={{-29.9,-99.9},{-86,-99.9},{-86,-64},{-74,-64}},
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

  //   when not pre(ADS4_signal) and S_signal and (
  //       (use_ADS4_physical and ADS1_signal and
  //        time >= t_ADS1_actual + ADS2_delay_after_ADS1_effective +
  //          ADS3_delay_after_ADS2_effective + ADS4_delay_after_ADS3_effective and
  //        CMT_mass_frac_bus.y <= ADS4_mass_frac_effective) or
  //       (use_ADS_time_debug and time >= t_ADS4_debug)) then
  //     ADS4_signal = true;
  //     t_ADS4_actual = time;
    //   end when;
    when not pre(ADS4_signal) and S_signal and ADS1_signal and time >=
        t_ADS1_actual + ADS2_delay_after_ADS1 + ADS3_delay_after_ADS2 +
        ADS4_delay_after_ADS3 and CMT_mass_frac_bus.y <= data.ADS4_mass_frac then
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
    connect(FWpump_cmd_1.y, actuatorBus.FWpump_m_flow_1)
      annotation (Line(points={{43.1,48},{90,48},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(FWpump_cmd_2.y, actuatorBus.FWpump_m_flow_2)
      annotation (Line(points={{43.1,36},{88,36},{88,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(MSIV_opening_cmd.y, actuatorBus.MSIV_opening)
      annotation (Line(points={{43.1,88},{90,88},{90,-100},{30,-100}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(RCPpump_cmd.y, actuatorBus.RCPpump_m_flow)
      annotation (Line(points={{43.1,36},{90,36},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(PZRheater_cmd.y, actuatorBus.Q_flow_liquidHeater)
      annotation (Line(points={{43.1,24},{90,24},{90,-99.9},{30.1,-99.9}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(PZR_spray_cmd.y, actuatorBus.PZR_spray_opening)
      annotation (Line(points={{43.1,12},{90,12},{90,-99.9},{30.1,-99.9}},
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
    Icon(coordinateSystem(extent={{-100,-100},{100,100}})),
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
          origin={-28,-120})));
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
          origin={-42,-135})));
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
          origin={-18,-135})));
    Fluid.FittingsAndResistances.TeeJunctionVolume coldBreakTwoPhaseSplit(
      redeclare package Medium = Medium_PHTS,
      V=max(1e-6, 0.1*V_coldBreakDischargeSplit),
      p_start=p_nominal,
      T_start=T_core_inlet_nominal,
      showName=false) if use_late_twophase_branch annotation (Placement(transformation(
          extent={{4,4},{-4,-4}},
          rotation=90,
          origin={-18,-120})));
    Fluid.Valves.ValveIncompressible coldBreakValve_twoPhaseLate(
      redeclare package Medium = Medium_PHTS,
      CvData=Modelica.Fluid.Types.CvTypes.Av,
      Av=max(1e-12, k_break_twophase_late_boost_Av*Av_break),
      allowFlowReversal=false,
      checkValve=true,
      filteredOpening=true,
      riseTime=20,
      leakageOpening=0,
      dp_nominal=p_nominal - 101325,
      m_flow_nominal=m_flow_break_regularization) if use_late_twophase_branch annotation (Placement(
          transformation(
          extent={{-5,5},{5,-5}},
          rotation=-90,
          origin={0,-135})));
    Modelica.Fluid.Sources.Boundary_pT containmentSink(
      redeclare package Medium = Medium_PHTS,
      p=101325,
      T=322.15,
      nPorts=3) annotation (Placement(transformation(
          extent={{-5,-5},{5,5}},
          rotation=90,
          origin={-28,-169})));
    BaseClasses.RealExpression_NoName breakTwoPhaseWeight
      annotation (Placement(transformation(extent={{-120,-174},{-92,-158}})));
    BaseClasses.RealExpression_NoName breakFlashWeight(y=(1 - twoPhaseWeight)*flashBoost*flashForcedDecay)
      annotation (Placement(transformation(extent={{-120,-160},{-92,-144}})));
    Modelica.Blocks.Math.Product coldBreakVaporizingOpening
      annotation (Placement(transformation(extent={{-64,-138},{-56,-130}})));
    Modelica.Blocks.Math.Product coldBreakTwoPhaseOpening
      annotation (Placement(transformation(extent={{-64,-164},{-56,-156}})));
    Modelica.Blocks.Math.Product coldBreakTwoPhaseLateOpening
      annotation (Placement(transformation(extent={{-64,-184},{-56,-176}})));
    replaceable package Medium_PHTS =
                          Modelica.Media.Water.StandardWater
      "Primary heat transport system medium" annotation (Dialog(enable=false));
    parameter SI.Pressure p_nominal=15.5e6
      "Nominal primary pressure passed from parent model";
    parameter SI.Temperature T_core_inlet_nominal=550
      "Nominal core inlet temperature passed from parent model";
    parameter SI.MassFlowRate m_flow_break_regularization=10
      "Break-valve regularization mass flow rate passed from parent model";
    parameter SI.Area Av_break=1e-4
      "Cold-leg break effective area passed from parent model";
    parameter SI.Length D_break=0.1016
      "Cold-leg break diameter passed from parent model";

    parameter Real k_break_flash_Av_small(min=0)=1
      "Small-break early flashing Av multiplier passed from parent model";
    parameter Real k_break_flash_Av_medium(min=0)=1
      "Medium-break early flashing Av multiplier passed from parent model";
    parameter Real k_break_flash_Av_large(min=0)=1
      "Large-break early flashing Av multiplier passed from parent model";
    parameter Real k_break_twophase_Av_small(min=0)=1
      "Small-break two-phase Av multiplier passed from parent model";
    parameter Real k_break_twophase_Av_medium(min=0)=1
      "Medium-break two-phase Av multiplier passed from parent model";
    parameter Real k_break_twophase_Av_large(min=0)=1
      "Large-break two-phase Av multiplier passed from parent model";
    parameter Real k_break_twophase_Av(min=0)=1
      "Default two-phase Av multiplier passed from parent model";
    parameter Real k_break_twophase_late_boost_Av(min=0)=0
      "2-inch-only late two-phase parallel valve Av multiplier passed from parent model";
    parameter Boolean use_late_twophase_branch=false
      "Enable the physical late two-phase parallel branch";
    parameter Real  V_coldBreakDischargeSplit=0.05
                                                  "Volume of cold break discharge split";
    parameter Boolean use_flash_forced_decay=false
      "Force vaporizing break valve opening to decay after a specified time";
    parameter SI.Time flash_forced_decay_start=520
      "Start time of forced vaporizing valve decay";
    parameter SI.Time flash_forced_decay_full=650
      "Time when forced vaporizing valve decay is complete";
    parameter Real flash_forced_decay_floor(min=0, max=1)=0.0
      "Minimum multiplier after forced vaporizing valve decay";

    parameter SI.Area Av_break_flash_effective=k_break_flash_Av_effective*Av_break
      "Effective early flashing break Av used by the vaporizing branch";
    parameter SI.Area Av_break_twophase_effective=k_break_twophase_Av_effective*Av_break
      "Effective two-phase break Av used by the pressure-calibrated branch";
    parameter Real k_break_flash_Av_effective(min=0)=
        breakSmallWeight*k_break_flash_Av_small +
        breakMediumWeight*k_break_flash_Av_medium +
        breakLargeWeight*k_break_flash_Av_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1
      "Size-dependent early flashing break multiplier";
    parameter Real k_break_twophase_Av_effective(min=0)=
        breakSmallWeight*k_break_twophase_Av_small +
        breakMediumWeight*k_break_twophase_Av_medium +
        breakLargeWeight*k_break_twophase_Av_large +
        max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*
        k_break_twophase_Av
      "Size-dependent late-stage two-phase break multiplier";
    parameter Real breakSmallWeight(min=0, max=1)=max(0, min(1,
        (0.1016 - D_break)/(0.1016 - 0.0508)))
      "Weight for the 2-inch pressure-calibration branch";
    parameter Real breakMediumWeight(min=0, max=1)=max(0, min(1,
        1 - abs(D_break - 0.1016)/0.0508))
      "Weight centered on the 4-inch pressure-calibration branch";
    parameter Real breakLargeWeight(min=0, max=1)=max(0, min(1,
        (D_break - 0.1016)/(0.1524 - 0.1016)))
      "Weight for 6-inch and larger break cases";
    Real flashForcedDecay
      "Multiplier used to fade out the vaporizing break valve branch";
    Fluid.Interfaces.FluidPort_State port_b(redeclare package Medium =
          Medium_PHTS) annotation (Placement(transformation(rotation=0, extent={{46,21},
              {84,51}}), iconTransformation(extent={{88,-17},{102,-4}})));
    Modelica.Blocks.Interfaces.RealInput u1 annotation (Placement(transformation(
            rotation=0, extent={{-254,-25},{-214,5}}), iconTransformation(extent={
              {-254,-25},{-214,5}})));
    Modelica.Blocks.Interfaces.RealInput flashBoost
      "Early flashing boost signal passed from parent model"
      annotation (Placement(transformation(rotation=0, extent={{-254,-70},{-214,-40}}),
          iconTransformation(extent={{-254,-70},{-214,-40}})));
    Modelica.Blocks.Interfaces.RealInput twoPhaseWeight
      "Two-phase break branch weight passed from parent model"
      annotation (Placement(transformation(rotation=0, extent={{-254,-110},{-214,-80}}),
          iconTransformation(extent={{-254,-110},{-214,-80}})));
    Modelica.Blocks.Interfaces.RealInput lateTwoPhaseWeight
      "Extra late two-phase break branch weight passed from parent model"
      annotation (Placement(transformation(rotation=0, extent={{-254,-146},{-214,-116}}),
          iconTransformation(extent={{-254,-146},{-214,-116}})));
    BaseClasses.RealExpression_NoName twoPhaseOpeningWeight(
      y=twoPhaseWeight)
      "Two-phase opening command";
  equation
    flashForcedDecay = noEvent(if not use_flash_forced_decay then 1 else
      if time <= flash_forced_decay_start then 1 else
      if time >= flash_forced_decay_full then flash_forced_decay_floor else
      1 - (1 - flash_forced_decay_floor)*(time - flash_forced_decay_start)/
        max(1.0, flash_forced_decay_full - flash_forced_decay_start));

    connect(coldBreakDischargeSplit.port_2,coldBreakValve. port_a)
      annotation (Line(points={{-28,-124},{-42,-124},{-42,-130}},
                                                   color={0,127,255}));
    if use_late_twophase_branch then
      connect(coldBreakDischargeSplit.port_3,coldBreakTwoPhaseSplit. port_1)
        annotation (Line(points={{-24,-120},{-22,-120},{-22,-116},{-18,-116}},
                                                         color={0,127,255}));
      connect(coldBreakTwoPhaseSplit.port_2,coldBreakValve_twoPhase. port_a)
        annotation (Line(points={{-18,-124},{-18,-130}}, color={0,127,255}));
      connect(coldBreakTwoPhaseSplit.port_3,coldBreakValve_twoPhaseLate. port_a)
        annotation (Line(points={{-14,-120},{0,-120},{0,-130}}, color={0,127,255}));
    else
      connect(coldBreakDischargeSplit.port_3,coldBreakValve_twoPhase. port_a)
        annotation (Line(points={{-24,-120},{-24,-124},{-18,-124},{-18,-130}},
                                                                color={0,127,255}));
    end if;
    connect(coldBreakValve.port_b,containmentSink. ports[1])
      annotation (Line(points={{-42,-140},{-42,-164},{-27.3333,-164}},
                                                   color={0,127,255}));
    connect(coldBreakValve_twoPhase.port_b,containmentSink. ports[2])
      annotation (Line(points={{-18,-140},{-18,-164},{-28,-164}},
        color={0,127,255}));
    if use_late_twophase_branch then
      connect(coldBreakValve_twoPhaseLate.port_b,containmentSink. ports[3])
        annotation (Line(points={{0,-140},{0,-164},{-28.6667,-164}},
                                                                  color={0,127,255}));
    end if;
    connect(breakFlashWeight.y,coldBreakVaporizingOpening. u2) annotation (Line(
        points={{-90.6,-152},{-70,-152},{-70,-136.4},{-64.8,-136.4}},
                                                                    color={0,0,127},
        pattern=LinePattern.Dash));
    connect(coldBreakVaporizingOpening.y,coldBreakValve. opening) annotation (
        Line(points={{-55.6,-134},{-50.8,-134},{-50.8,-135},{-46,-135}},
                                                                  color={0,0,127},
        pattern=LinePattern.Dash));
    connect(twoPhaseOpeningWeight.y,coldBreakTwoPhaseOpening. u2) annotation (Line(
        points={{0,0},{-70,0},{-70,-162.4},{-64.8,-162.4}},         color={0,0,127},
        pattern=LinePattern.Dash));
    connect(coldBreakTwoPhaseOpening.y,coldBreakValve_twoPhase. opening)
      annotation (Line(points={{-55.6,-160},{-30,-160},{-30,-135},{-22,-135}},
                                                                color={0,0,127},
        pattern=LinePattern.Dash));
    if use_late_twophase_branch then
      connect(coldBreakTwoPhaseLateOpening.y,coldBreakValve_twoPhaseLate. opening)
        annotation (Line(points={{-55.6,-180},{-8,-180},{-8,-135},{-4,-135}},
                                                                  color={0,0,127},
          pattern=LinePattern.Dash));
    end if;
    connect(port_b, coldBreakDischargeSplit.port_1) annotation (Line(points={{65,36},
            {46,36},{46,-116},{-28,-116}},       color={0,127,255}));
    connect(u1, coldBreakTwoPhaseOpening.u1) annotation (Line(points={{-234,-10},{
            -234,-157.6},{-152,-157.6},{-64.8,-157.6}},
                                                   color={111,216,99}));
    connect(u1, coldBreakTwoPhaseLateOpening.u1) annotation (Line(points={{-234,-10},
            {-234,-177.6},{-152,-177.6},{-64.8,-177.6}}, color={111,216,99}));
    connect(lateTwoPhaseWeight, coldBreakTwoPhaseLateOpening.u2) annotation (Line(
        points={{-234,-131},{-142,-131},{-142,-182.4},{-64.8,-182.4}},
                                                                    color={0,0,127},
        pattern=LinePattern.Dash));
    connect(u1, coldBreakVaporizingOpening.u1) annotation (Line(points={{-234,-10},
            {-234,-131.6},{-152,-131.6},{-64.8,-131.6}}, color={111,216,99}));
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
            textString="Pipe break"),
        Text(
          extent={{-227,18},{-182,-2}},
          textColor={0,128,0},
          textString="open"),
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
          textString="cold-leg rupture")}));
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

  model SteamGenerator
   replaceable package Medium_PHTS =
                          Modelica.Media.Water.StandardWater
      "一回路冷却剂介质" annotation (Dialog(enable=false));
      replaceable package Medium =
                          Modelica.Media.Water.StandardWater
      "一回路冷却剂介质" annotation (Dialog(enable=false));
    parameter Data.Data_CMT data
      "蒸汽发生器几何、初值和名义工况数据";
    parameter Real breakLargeWeight(min=0, max=1)=0
      "大破口工况权重，用于修正 SG 管侧残余换热";
      parameter SI.Pressure p_units = 1;
    Modelica.Blocks.Interfaces.RealOutput p_outletPlenum
    "SG 出口联箱压力，用于父模型 RCP 吸入口保护";

    Fluid.FittingsAndResistances.SpecifiedResistance res_SGtubeOutlet(redeclare
        package Medium = Medium_PHTS, R=1*p_units/data.m_flow_RCS_perSG)
      annotation (Placement(transformation(
          origin={52,-38.5},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_SGtubeInlet(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_RCS_perSG) annotation (Placement(transformation(
          origin={29.25,-77.25},
          extent={{4.75,-4.75},{-4.75,4.75}},
          rotation=0)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_SGshellInlet(redeclare
        package Medium = Medium, R=0.5*data.dp_SG_shell_recirc_nominal/
        data.m_flow_SG_recirc_nominal)
      annotation (Placement(transformation(
          origin={36,-24.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=0)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_SGshellOutlet(redeclare
        package Medium = Medium, R=0.5*data.dp_SG_shell_recirc_nominal/
        data.m_flow_SG_recirc_nominal)
      annotation (Placement(transformation(
          origin={18,-21.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=90)));
    Fluid.Volumes.SimpleVolume SG_InletPlenum(
      redeclare package Medium = Medium_PHTS,
      p_start=data.p_nominal,
      T_start=data.T_core_outlet_nominal,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=
              data.V_SG_InletPlenum))
      annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=0,
          origin={14,-77.25})));
    Fluid.Volumes.SimpleVolume SG_OutletPlenum(
      redeclare package Medium = Medium_PHTS,
      p_start=data.p_nominal,
      T_start=data.T_core_inlet_nominal,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=
              data.V_SG_OutletPlenum))
      annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=-90,
          origin={62,-78})));
    Fluid.Volumes.MixingVolume downcomer_SG(
      redeclare package Medium = Medium,
      energyDynamics=system.energyDynamics,
      p_start=data.p_shellSide,
      T_start=data.sat.Tsat,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=
              data.volume_SG_downcomer),
      nPorts_a=1,
      nPorts_b=1) annotation (Placement(transformation(
          extent={{6,6},{-6,-6}},
          rotation=180,
          origin={50,-24.5})));
    HeatExchangers.GenericDistributed_HX U_tube(
      redeclare package Material_tubeWall = Media.Solids.Inconel690,
      energyDynamics={system.energyDynamics,system.energyDynamics,system.energyDynamics},
      exposeState_b_shell=true,
      exposeState_b_tube=true,
      redeclare package Medium_shell = Medium,
      redeclare package Medium_tube = Medium_PHTS,
      redeclare model HeatTransfer_shell =
          Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.Alphas_TwoPhase_3Region,
      redeclare model HeatTransfer_tube = SGTubeHeatTransfer_NoViscosity (
          alpha_nominal=data.alpha_SGtube_nominal,
          alpha_min=data.alpha_SGtube_min*(1 + breakLargeWeight*(data.k_SGtube_alpha_min_large
               - 1)),
          m_flow_single_nominal=data.m_flow_SGtube_single_nominal,
          flowExponent=data.SGtube_flowExponent),
      redeclare model FlowModel_tube =
          Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (use_mu_nominal=true),
      tube(redeclare model TraceMassTransfer = TraceMassTransfer_NoViscosity),
      p_a_start_shell(displayUnit="bar") = data.p_shellSide,
      p_b_start_shell(displayUnit="bar") = data.p_shellSide,
      Ts_start_shell(displayUnit="K"),
      T_a_start_shell(displayUnit="K"),
      T_b_start_shell(displayUnit="K"),
      use_Ts_start_shell=false,
      p_a_start_tube(displayUnit="Pa") = data.p_nominal,
      p_b_start_tube(displayUnit="Pa") = data.p_nominal,
      T_a_start_tube=data.T_core_outlet_nominal,
      T_b_start_tube=data.T_core_inlet_nominal,
      m_flow_a_start_tube=data.m_flow_RCS_perSG,
      nParallel=data.nSG_perComponent,
      m_flow_a_start_shell=data.m_flow_SG_recirc_nominal,
      h_b_start_shell=data.h_SG_riser_start,
      h_a_start_shell=data.h_lsat,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.HeatExchanger.ShellAndTubeHX
          (
          nV=20,
          nR=3,
          D_o_shell=data.diameter_SG_riser_eff,
          length_shell=data.length_lowerShell,
          nTubes=data.nTubes,
          dimension_tube=data.diameter_inner_SGtube,
          length_tube=data.length_SGtube,
          th_wall=data.th_SGtube)) annotation (Placement(transformation(
          extent={{13,11},{-13,-11}},
          rotation=-90,
          origin={34,-51})));

    Fluid.Volumes.BoilerDrum drum(
      redeclare package Medium = Medium,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      eta_sep=data.eta_SG_separator,
      p_vapor_start=data.p_shellSide,
      h_liquid_start=Medium.bubbleEnthalpy(Medium.setSat_p(data.p_shellSide)),
      h_vapor_start=data.h_vsat,
      level_start=data.level_SG_drum_start,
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
    Fluid.Machines.Pump_SimpleMassFlow SG_pump(
      redeclare package Medium = Medium,
      m_flow_nominal=data.m_flow_SG_recirc_nominal,
      use_input=true) annotation (Placement(transformation(
          extent={{8,8},{-8,-8}},
          rotation=90,
          origin={66,-16})));

    outer Fluid.System   system
      annotation (Placement(transformation(extent={{-10,86},{10,106}})));
    Fluid.Interfaces.FluidPort_State port_a(redeclare package Medium =
          Medium_PHTS) annotation (Placement(transformation(rotation=0, extent={{-50,-98},
              {-30,-78}}), iconTransformation(extent={{-50,-98},{-30,-78}})));
    Fluid.Interfaces.FluidPort_Flow port_b(redeclare package Medium =
          Medium_PHTS) annotation (Placement(transformation(rotation=0, extent={{150,
              -100},{170,-80}})));
    Modelica.Blocks.Interfaces.RealInput in_m_flow annotation (Placement(
          transformation(rotation=0, extent={{160,40},{180,60}}),
          iconTransformation(extent={{160,40},{180,60}})));
    Fluid.Interfaces.FluidPort_State feedwaterPort(
      redeclare package Medium = Medium,
      h_outflow(start=data.h_inlet_shell),
      p(start=data.p_shellSide)) annotation (Placement(transformation(rotation=0, extent={{154,80},
              {174,100}}), iconTransformation(extent={{154,80},{174,100}})));
    Fluid.Interfaces.FluidPort_State steamPort(
      redeclare package Medium = Medium,
      h_outflow(start=data.h_vsat),
      p(start=data.p_shellSide))
      annotation (Placement(transformation(rotation=0, extent={{136,96},{156,
              116}}), iconTransformation(extent={{136,96},{156,116}})));
  equation
    p_outletPlenum = SG_OutletPlenum.medium.p;
    connect(drum.riserPort,res_SGshellOutlet. port_b) annotation (Line(points={{29.9,
            -7.2},{29.9,-10},{18,-10},{18,-17.65}},  color={0,127,255}));
    connect(SG_pump.port_a,drum. downcomerPort) annotation (Line(points={{66,-8},
            {66,-7.2},{48.1,-7.2}}, color={0,127,255}));
    connect(SG_InletPlenum.port_b,res_SGtubeInlet. port_b) annotation (Line(
          points={{17.6,-77.25},{25.925,-77.25}},                        color={0,
            127,255}));
    connect(downcomer_SG.port_a[1],res_SGshellInlet. port_b) annotation (Line(
          points={{46.4,-24.5},{39.85,-24.5}},        color={0,127,255}));
    connect(res_SGshellInlet.port_a, U_tube.port_a_shell) annotation (Line(points
          ={{32.15,-24.5},{32.15,-24},{28.94,-24},{28.94,-38}}, color={0,127,255}));
    connect(SG_OutletPlenum.port_a,res_SGtubeOutlet. port_b) annotation (Line(
          points={{62,-74.4},{62,-38.5},{55.85,-38.5}},                  color={0,
            127,255}));
    connect(U_tube.port_b_tube, res_SGtubeOutlet.port_a) annotation (Line(points={
            {34,-38},{42.075,-38},{42.075,-38.5},{48.15,-38.5}}, color={0,127,255}));
    connect(U_tube.port_a_tube, res_SGtubeInlet.port_a) annotation (Line(points={{
            34,-64},{34,-78},{32.575,-78},{32.575,-77.25}}, color={0,127,255}));
    connect(res_SGshellOutlet.port_a, U_tube.port_b_shell) annotation (Line(
          points={{18,-25.35},{18,-64},{28.94,-64}}, color={0,127,255}));
    connect(downcomer_SG.port_b[1],SG_pump. port_b) annotation (Line(points={{
            53.6,-24.5},{53.6,-24},{66,-24}}, color={0,127,255}));
    connect(port_a, SG_InletPlenum.port_a) annotation (Line(points={{-40,-88},{
            -4,-88},{-4,-77.25},{10.4,-77.25}},
                                             color={0,127,255}));
    connect(port_b, SG_OutletPlenum.port_b) annotation (Line(points={{160,-90},{160,
            -86},{62,-86},{62,-81.6}}, color={0,127,255}));
    connect(in_m_flow, SG_pump.in_m_flow) annotation (Line(points={{170,50},{
            126,50},{126,-16},{71.84,-16}},
                                    color={111,216,99}));
    connect(feedwaterPort, drum.feedwaterPort) annotation (Line(points={{164,90},
            {116,90},{116,4},{52,4}},color={0,127,255}));
    connect(steamPort, drum.steamPort) annotation (Line(points={{146,106},{52,
            106},{52,14.64},{48.1,14.64}},
                                      color={0,127,255}));
     annotation (
      Diagram(coordinateSystem(extent={{-40,-90},{160,110}}, preserveAspectRatio=false),
        graphics={
          Line(points={{34,-42},{40,-42}}, color={0,92,176})}),
      Icon(coordinateSystem(extent={{-40,-90},{160,110}}, preserveAspectRatio=false),
        graphics={
          Rectangle(extent={{16,56},{94,-62}}, lineColor={0,92,176}, fillColor={235,248,255}, fillPattern=FillPattern.Solid),
          Ellipse(extent={{16,92},{94,20}}, lineColor={0,92,176}, fillColor={235,248,255}, fillPattern=FillPattern.Solid),
          Rectangle(extent={{16,56},{94,20}}, lineColor={235,248,255}, fillColor={235,248,255}, fillPattern=FillPattern.Solid),
          Polygon(
            points={{0,-6},{0,-30},{0,50},{16,60},{94,60},{110,50},{110,-30},{
                94,-48},{94,-58},{16,-58},{16,-48},{0,-30},{0,-6}},
            lineColor={0,92,176},
            fillColor={235,248,255},
            fillPattern=FillPattern.Solid),
          Ellipse(extent={{16,-44},{94,-80}}, lineColor={0,92,176}, fillColor={235,248,255}, fillPattern=FillPattern.Solid),
          Rectangle(extent={{16,-44},{94,-62}}, lineColor={235,248,255}, fillColor={235,248,255}, fillPattern=FillPattern.Solid),
          Line(points={{56,-62},{56,-80}}, color={0,92,176}),
          Rectangle(extent={{20,46},{92,30}}, lineColor={0,92,176}, fillColor={210,236,255}, fillPattern=FillPattern.Solid),
          Rectangle(extent={{34,-18},{76,-60}}, lineColor={235,248,255}, fillColor={235,248,255}, fillPattern=FillPattern.Solid),
          Line(points={{44,-28},{66,-28}}, color={0,92,176}),
          Line(points={{44,-42},{66,-42}}, color={0,92,176}),
          Rectangle(extent={{24,-16},{30,-58}}, lineColor={0,92,176}, fillColor={221,243,255}, fillPattern=FillPattern.Solid),
          Line(points={{24,-38},{30,-38}}, color={0,92,176}),
          Line(points={{74,-58},{78,-58}}, color={0,92,176}),
          Line(points={{34,-42},{38,-42}}, color={0,92,176}),
          Line(points={{16,-62},{94,-62}}, color={0,92,176}),
          Line(points={{55,92},{55,106},{140,106}}, color={0,127,255}),
          Text(extent={{90,106},{134,96}}, textColor={0,76,153},
            textString="steam",
            fontSize=18),
          Line(points={{154,90},{118,90},{118,26},{110,26}},color={0,127,255}),
          Text(extent={{114,88},{162,76}}, textColor={0,76,153},
            textString="feedwater",
            fontSize=18),
          Line(points={{-40,-90},{16,-90},{16,-62}}, color={0,127,255}),
          Text(extent={{-46,-62},{14,-74}}, textColor={0,76,153}, textString="hot leg"),
          Line(points={{94,-62},{94,-90},{150,-90}}, color={0,127,255}),
          Text(extent={{90,-58},{146,-70}}, textColor={0,76,153}, textString="cold leg"),
          Line(points={{160,50},{124,50},{124,-16},{110,-16}},color={111,216,99}, pattern=LinePattern.Dash),
          Text(extent={{116,40},{174,28}},textColor={0,110,0},
            fontSize=18,
            textString="SG pump"),
          Text(extent={{18,74},{92,60}}, textColor={0,76,153},
            fontSize=20,
            textString="Steam Generator"),
          Line(points={{16,-52},{16,-62},{16,-58},{16,-48}}, color={28,108,200}),
          Line(points={{94,-52},{94,-62},{94,-58},{94,-48}}, color={28,108,200}),
          Ellipse(
            extent={{34,-30},{78,12}},
            lineColor={28,108,200},
            startAngle=0,
            endAngle=180),
          Ellipse(
            extent={{38,-26},{74,8}},
            lineColor={28,108,200},
            startAngle=0,
            endAngle=180),
          Line(points={{34,-8},{34,-58},{34,-56}}, color={28,108,200}),
          Line(points={{38,-8},{38,-58},{38,-56}}, color={28,108,200}),
          Line(points={{34,-58},{38,-58}}, color={0,92,176}),
          Line(points={{34,-24},{38,-24}}, color={0,92,176}),
          Line(points={{74,-8},{74,-58},{74,-56}}, color={28,108,200}),
          Line(points={{78,-8},{78,-58},{78,-56}}, color={28,108,200}),
          Line(points={{74,-24},{78,-24}}, color={0,92,176}),
          Line(points={{74,-42},{78,-42}}, color={0,92,176}),
          Rectangle(extent={{24,8},{30,-16}},   lineColor={0,92,176}, fillColor={221,243,255}, fillPattern=FillPattern.Solid),
          Rectangle(extent={{82,8},{88,-16}},   lineColor={0,92,176}, fillColor={221,243,255}, fillPattern=FillPattern.Solid),
          Rectangle(extent={{82,-16},{88,-58}}, lineColor={0,92,176}, fillColor={221,243,255}, fillPattern=FillPattern.Solid),
          Line(points={{82,-38},{88,-38}}, color={0,92,176}),
          Rectangle(extent={{44,0},{66,-42}},   lineColor={0,92,176}, fillColor={221,243,255}, fillPattern=FillPattern.Solid),
          Line(
            points={{54,28},{54,14}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Rectangle(extent={{44,-18},{66,-58}}, lineColor={0,92,176}, fillColor={221,243,255}, fillPattern=FillPattern.Solid),
          Line(points={{44,-38},{66,-38}}, color={0,92,176}),
          Line(
            points={{54,4},{54,-10}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Line(
            points={{54,-30},{54,-44}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Line(
            points={{26,14},{26,28}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Line(
            points={{86,14},{86,28}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Line(
            points={{26,-10},{26,4}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Line(
            points={{26,-44},{26,-30}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Line(
            points={{86,-44},{86,-30}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Line(
            points={{86,-10},{86,4}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None},
            thickness=0.5),
          Line(
            points={{36,-30},{36,-44}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None}),
          Line(
            points={{36,-6},{36,-20}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None}),
          Line(
            points={{76,-18},{76,-4}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None}),
          Line(
            points={{76,-44},{76,-30}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None}),
          Line(
            points={{36,-52},{36,-66}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None}),
          Line(
            points={{76,-66},{76,-52}},
            color={0,76,153},
            arrow={Arrow.Filled,Arrow.None}),
          Text(
            extent={{34,42},{76,32}},
            textColor={0,76,153},
            textString="SEP")}));
  end SteamGenerator;
  annotation (Documentation(info="<html>
<p>AP1000 small-break LOCA development package with numerically robust
low-pressure steam-generator closure models.</p>
</html>"));
end AP1000_SBLOCA_LetfAndRight;
