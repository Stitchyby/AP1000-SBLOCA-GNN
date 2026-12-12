within TRANSFORM.AP1000_test;
package AP1000_SBLOCA_LetfAndRight_PumpCorrect
  "Light waterreactor based on the Westinhouse 4-Loop PWR"
  extends TRANSFORM.Icons.ExamplesPackage;

  package Examples
    extends TRANSFORM.Icons.ExamplesPackage;
    model PreTest_2inch_520_Comparison
      "旧版AP1000_SmallBreak_LOCA_pre_test的明确2-inch速度对照"
      extends TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.Examples.AP1000_SBLOCA_Top(
        PHS(data(D_break=0.0508)));
      annotation (experiment(
        StopTime=520,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end PreTest_2inch_520_Comparison;

    model RCP_CoastdownTiming_Test
      "用肖玲论文 2/4/6 inch S 信号时刻验证统一的 7.3 s 惰转延迟"
      RCP_CoastdownControl rcp2(S_signal=S2.y);
      RCP_CoastdownControl rcp4(S_signal=S4.y);
      RCP_CoastdownControl rcp6(S_signal=S6.y);
      Modelica.Blocks.Sources.BooleanExpression S2(y=time >= 61.765);
      Modelica.Blocks.Sources.BooleanExpression S4(y=time >= 16.110);
      Modelica.Blocks.Sources.BooleanExpression S6(y=time >= 10.275);
      annotation (experiment(StopTime=80, Interval=0.05));
    end RCP_CoastdownTiming_Test;

    model RCP_CoastdownHydraulic_Test
      "独立验证两台并联等效主泵组的延迟触发、惰转及水力相似律"
      import Modelica.Units.SI;
      replaceable package Medium = Modelica.Media.Water.StandardWater;

      parameter SI.Pressure p_loop=15.156344e6 "试验回路基准压力";
      parameter SI.Temperature T_loop=554.355 "主泵入口额定温度";
      parameter SI.Time t_S=20 "独立试验的 S 信号时刻";
      parameter SI.Time T_coast_test=6.2 "候选惰转时间尺度";
      parameter Real coastExponent_test=1.136 "候选惰转形状指数";
      parameter SI.PressureDifference dp_loop_nominal=5.34697e5
        "除泵内被动阻力外的额定管网压降";
      parameter SI.MassFlowRate m_flow_group_nominal=2*3792.5332
        "两台并联泵组的额定总质量流量";

      inner Modelica.Fluid.System system(
        p_start=p_loop,
        T_start=T_loop,
        m_flow_start=m_flow_group_nominal);
      inner TRANSFORM.Fluid.SystemTF systemTF(
        p_start=p_loop,
        T_start=T_loop,
        m_flow_start=m_flow_group_nominal);

      Modelica.Blocks.Sources.BooleanExpression S_signal(y=time >= t_S)
        "只用于独立泵试验，不包含破口与保护系统";
      RCP_CoastdownControl coastdownControl(
        N_nominal=1800,
        tripDelay=7.3,
        T_coast=T_coast_test,
        coastExponent=coastExponent_test,
        S_signal=S_signal.y);
      Modelica.Blocks.Sources.CombiTimeTable qRelReference(
        tableOnFile=true,
        tableName="pumpQRel",
        fileName=Modelica.Utilities.Files.loadResource(
          "modelica://TRANSFORM/Resources/Data/AP1000/RCP_Coastdown_QRel_Reference.txt"),
        columns={2},
        smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
        extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint,
        shiftTime=t_S + 7.3)
        "金高俊论文图1红色修正归一化流量曲线，仅用于比较，不作为转速输入";
      RCP_Coastdown pumpGroup(
        redeclare package Medium = Medium,
        nParallel=2,
        N_nominal=1800,
        m_flow_single_nominal=3792.5332,
        dp_net_nominal=dp_loop_nominal,
        dp_loss_nominal=5e4,
        p_in_nominal=p_loop,
        T_in_nominal=T_loop);
      TRANSFORM.Fluid.FittingsAndResistances.NominalLoss loopResistance(
        redeclare package Medium = Medium,
        from_dp=true,
        dp_nominal=dp_loop_nominal,
        m_flow_nominal=m_flow_group_nominal,
        p_nominal=p_loop,
        T_nominal=T_loop)
        "额定工况下与泵组净压升匹配的等效一回路阻力";
      Modelica.Fluid.Sources.Boundary_pT inletBoundary(
        redeclare package Medium = Medium,
        p=p_loop,
        T=T_loop,
        nPorts=1);
      Modelica.Fluid.Sources.Boundary_pT outletBoundary(
        redeclare package Medium = Medium,
        p=p_loop,
        T=T_loop,
        nPorts=1);

      Boolean S=coastdownControl.S_signal "S 信号状态";
      Boolean trip=coastdownControl.trip "主泵惰转状态";
      SI.Time tTrip=coastdownControl.tTrip "主泵开始惰转时刻";
      SI.Time tau=coastdownControl.tau "惰转后的时间";
      Real nRel=coastdownControl.nRel "控制器归一化转速";
      Modelica.Units.NonSI.AngularVelocity_rpm N_command=
        coastdownControl.N_command "控制器转速指令";
      Modelica.Units.NonSI.AngularVelocity_rpm N_actual=pumpGroup.RCP_N_rpm
        "泵组实际转速";
      Real qRel=pumpGroup.RCP_qRel "泵组归一化总流量";
      Real qRel_ref=qRelReference.y[1] "论文厂家修正归一化流量参考值";
      Real qRel_error=qRel - qRel_ref "模型流量减论文参考流量";
      SI.MassFlowRate m_flow=pumpGroup.RCP_m_flow "泵组总质量流量";
      SI.PressureDifference dp_active=pumpGroup.RCP_dp_active
        "主泵主动压升";
      SI.PressureDifference dp_passive=pumpGroup.RCP_dp_loss
        "主泵内部被动压降";
      SI.PressureDifference dp_net=pumpGroup.RCP_dp "泵组净压升";
      Real qRel_over_nRel=if nRel > 1e-6 then qRel/nRel else 0
        "二次阻力回路中流量与转速相似性诊断";

    equation
      connect(coastdownControl.N_command, pumpGroup.N_command);
      connect(inletBoundary.ports[1], pumpGroup.port_a);
      connect(pumpGroup.port_b, loopResistance.port_a);
      connect(loopResistance.port_b, outletBoundary.ports[1]);
      annotation (experiment(
        StopTime=80,
        Interval=0.05,
        Tolerance=1e-6,
        __Dymola_Algorithm="Esdirk45a"));
    end RCP_CoastdownHydraulic_Test;

    model AP1000_SBLOCA_Top
      import TRANSFORM;
      extends TRANSFORM.Icons.Example;
      AP1000_SBLOCA PHS(CS(
          t_break=1e9,
          use_CR_control=true,
          use_SGpump_control=true,
          use_SG_trip_coastdown=false,
          use_FW_isolation=false,
          use_PZRheater_control=true))
        annotation (Placement(transformation(extent={{-40,-48},{40,32}})));

      TRANSFORM.Utilities.ErrorAnalysis.UnitTests unitTests(n=2, x={PHS.pressurizer.drum2Phase.p,
            PHS.coreSubchannel.kinetics.Q_total})
        annotation (Placement(transformation(extent={{80,80},{100,100}})));
      Modelica.Fluid.Sources.MassFlowSource_h steam(
        redeclare package Medium = Modelica.Media.Water.StandardWater,
        use_m_flow_in=true,
        use_h_in=false,
        m_flow=0,
        h=PHS.data.h_vsat,
        nPorts=1) annotation (Placement(transformation(extent={{69,9},{59,19}})));
      Modelica.Blocks.Sources.RealExpression turbineSteamDemand(
        y=-PHS.CS.steamMassFlow_cmd.y)
        "不建模汽轮机时的等效总抽汽；由SG传热前馈、压力PI和隔离逻辑共同给定"
        annotation (Placement(transformation(extent={{96,30},{74,46}})));
      Modelica.Fluid.Sources.Boundary_pT feedwater(
        redeclare package Medium = Modelica.Media.Water.StandardWater,
        use_p_in=false,
        use_T_in=false,
        p=PHS.data.p_shellSide - 1e5,
        T=PHS.data.T_inlet_shell,
        nPorts=1) annotation (Placement(transformation(extent={{69,-23},{59,-13}})));
    equation
      connect(PHS.port_b, steam.ports[1])
        annotation (Line(points={{24.9231,12.9524},{46,12.9524},{46,14},{59,14}},
                                                   color={0,127,255}));
      connect(turbineSteamDemand.y, steam.m_flow_in)
        annotation (Line(points={{72.9,38},{64,38},{64,18},{69,18}},
          color={0,0,127}, pattern=LinePattern.Dash));
      connect(feedwater.ports[1], PHS.port_a)
        annotation (Line(points={{59,-18},{46,-18},{46,-2.28571},{24.6154,
              -2.28571}},                            color={0,127,255}));
      annotation (
        Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{
                100,100}})),
        experiment(
          StopTime=1200,
          __Dymola_NumberOfIntervals=1200,
          __Dymola_Algorithm="Esdirk45a"),
        __Dymola_experimentSetupOutput);
    end AP1000_SBLOCA_Top;

    model AP1000_SBLOCA_Accident_Top
      "PumpCorrect 正式事故入口：400 s 破口，保护动作仅由物理信号触发"
      import Modelica.Units.SI;
      extends AP1000_SBLOCA_Top(PHS(CS(
        t_break=400,
        use_CR_control=true,
        use_SGpump_control=true,
        use_SG_trip_coastdown=true,
        use_FW_isolation=true,
        use_MS_isolation=true,
        use_PZRheater_control=true,
        use_S_time_debug=false,
        use_RCP_only_time_debug=false,
        use_RCP_calibration_reactor_trip=false,
        use_ADS_time_debug=false,
        use_IRWST_time_debug=false)));

      // 事故离散信号与动作时刻
      Boolean break_signal=PHS.CS.breakSignal "破口开启信号";
      Boolean reactor_trip=PHS.CS.tripSignal "停堆信号";
      Boolean S_signal=PHS.CS.S_signal "专设安全设施驱动信号";
      Boolean RCP_trip=PHS.CS.RCP_coastdown.trip "主泵开始惰转信号";
      Boolean ADS1_signal=PHS.CS.ADS1_signal "ADS-1 触发信号";
      Boolean ADS4_signal=PHS.CS.ADS4_signal "ADS-4 触发信号";
      SI.Time t_break_event=PHS.CS.t_break "破口设定时刻";
      SI.Time t_reactor_trip=PHS.CS.t_trip_actual "实际停堆时刻";
      SI.Time t_S=PHS.CS.t_S_actual "实际 S 信号时刻";
      SI.Time t_RCP_coastdown=PHS.CS.RCP_coastdown.tTrip
        "实际主泵开始惰转时刻";
      SI.Time t_ADS1=PHS.CS.t_ADS1_actual "实际 ADS-1 时刻";
      SI.Time t_ADS2=if ADS1_signal then t_ADS1 +
        PHS.CS.ADS2_delay_after_ADS1_effective else 1e99
        "按 ADS-1 和有效延迟计算的 ADS-2 时刻";
      SI.Time t_ADS3=if ADS1_signal then t_ADS2 +
        PHS.CS.ADS3_delay_after_ADS2_effective else 1e99
        "按 ADS-2 和有效延迟计算的 ADS-3 时刻";
      SI.Time t_ADS4=PHS.CS.t_ADS4_actual "实际 ADS-4 时刻";

      // 分位置压力，禁止用一条稳压器压力代表整个 RCS
      SI.Pressure p_pressurizer=PHS.pressurizer.reliefPort.p
        "稳压器顶部汽相压力";
      SI.Pressure p_hotLeg_right=PHS.hotLeg.mediums[1].p
        "右侧热管段局部压力";
      SI.Pressure p_hotLeg_left=PHS.hotLeg1.mediums[1].p
        "左侧热管段局部压力";
      SI.Pressure p_break_inlet=PHS.coldlegBroken.port_b.p
        "破口冷管段入口局部压力";
      SI.Pressure p_DVI_left=PHS.DVI.port_b.p
        "左侧 DVI/下降段接入口局部压力";
      SI.Pressure p_DVI_right=PHS.DVI1.port_b.p
        "右侧 DVI/下降段接入口局部压力";
      SI.MassFlowRate m_PZR_surge=
        -PHS.PZR_surgeEquivalent.port_a.m_flow -
        PHS.PZR_surgeVaporEqualization.port_a.m_flow
        "稳压器浪涌管流量；正值表示从稳压器流向热管段";
      SI.MassFlowRate m_PZR_surge_liquid=
        -PHS.PZR_surgeEquivalent.port_a.m_flow
        "浪涌管液相通道流量，正值表示从稳压器流向热管段";
      SI.MassFlowRate m_PZR_surge_vapor=
        -PHS.PZR_surgeVaporEqualization.port_a.m_flow
        "低液位后汽相均压通道流量，正值表示从稳压器流向热管段";
      SI.Velocity v_PZR_surge_liquid_approx=
        m_PZR_surge_liquid/
        (PHS.data.rho_PZR_surge_nominal*PHS.data.area_PZR_surge)
        "按18 inch截面和名义液体密度估算的浪涌管平均速度";
      SI.Volume V_PZR_liquid=PHS.pressurizer.drum2Phase.V_liquid
        "稳压器液相体积，用于监视低液位相态切换";
      Real PZR_surge_liquidGate=PHS.PZR_surgeEquivalent.liquidGate
        "液相外排门控，1为完全开放、0为液相已经排空";
      Real PZR_surge_vaporGate=PHS.PZR_surgeVaporEqualization.vaporGate
        "汽相均压门控，0为液体充足、1为液相已经排空";
      SI.PressureDifference dp_PZR_surge=
        PHS.pressurizer.surgePort.p-PHS.PressurizerHeader.medium.p
        "浪涌管两端压差；用于核对稳压器与热管段压力耦合";
      SI.Pressure p_PZR_surge_bottom=PHS.pressurizer.surgePort.p
        "稳压器底部浪涌口压力，包含稳压器内部液柱静压";
      SI.Pressure p_PZR_surge_header=PHS.PressurizerHeader.medium.p
        "热管段侧浪涌管入口压力";
      SI.PressureDifference dp_PZR_surge_static=
        PHS.PZR_surgeEquivalent.dp_static
        "等效浪涌连接的固定高度静压偏置";
      SI.PressureDifference dp_PZR_surge_resistive=
        PHS.PZR_surgeEquivalent.dp-PHS.PZR_surgeEquivalent.dp_static
        "等效浪涌连接中由双向流动产生的线性阻力压差";
      SI.Power Q_PZR_liquidHeater=PHS.pressurizer.liquidHeater.Q_flow
        "稳压器液相加热器实际功率；用于区分加热和流动混合对浪涌管温度的影响";

      // SG二次侧停堆隔离与超压泄放诊断
      SI.Pressure p_mainSteamHeader=PHS.mainSteamHeader.medium.p
        "两台SG汇合后的主蒸汽母管压力";
      Real turbineStop_opening=PHS.CS.MSIV_opening_cmd.y
        "等效汽轮机截止/负荷边界的归一化抽汽指令";
      SI.MassFlowRate m_turbineSteam=
        PHS.turbineSteamOutletResistance.m_flow
        "流向等效汽轮机负荷边界的主蒸汽流量";
      Real MSSV_opening=PHS.MSSV_opening_cmd.y
        "主蒸汽安全阀等效开度";
      SI.MassFlowRate m_MSSV=PHS.MSSV_Valve.port_a.m_flow
        "主蒸汽安全阀泄放流量，正值表示由SG二次侧排向大气";

      // 主泵和破口诊断
      Real RCP_nRel=PHS.CS.RCP_coastdown.nRel "主泵归一化转速";
      Real RCP_qRel_right=PHS.RCP_pump.RCP_qRel
        "右环路泵组相对额定流量";
      Real RCP_qRel_left=PHS.RCP_pump1.RCP_qRel
        "左环路泵组相对额定流量";
      SI.MassFlowRate m_break=PHS.breakmodel.m_break
        "破口瞬时质量流量，正值表示流出 RCS";
      Real break_Gcrit=PHS.breakmodel.G_ideal
        "为兼容旧绘图名称而保留；现表示HF-RBF预测的不含Cd理想质量通量，单位kg/(m2.s)";
      Real break_confidence=PHS.breakmodel.confidence
        "HF-RBF数据库覆盖可信度，越接近1说明越靠近训练状态";
      SI.Pressure break_Pc=PHS.breakmodel.Pc
        "HF-RBF预测的理论临界压力";
      Real break_chokedFlag=PHS.breakmodel.chokedFlag
        "HF-RBF阻塞流诊断量，1为阻塞、0为非阻塞";

      SI.MassFlowRate m_coldLeg_broken_upstream=
        PHS.coldlegBroken.port_a.m_flow
        "破损冷管段上游流量；包含继续进入压力容器和流向破口的两部分";
      SI.MassFlowRate m_coldLeg_intact_upstream=PHS.coldleg.port_a.m_flow
        "同一等效泵组下完整冷管段上游流量";
      SI.MassFlowRate m_coldLeg_broken_to_vessel=noEvent(max(0,
        -PHS.coldBreak_Junction.ports_b[1].m_flow))
        "破损冷管段扣除破口喷放后继续进入压力容器的净流量";
      SI.MassFlowRate break_node_mass_error=
        m_coldLeg_broken_upstream-m_coldLeg_broken_to_vessel-m_break
        "破口三通质量守恒误差，正常应接近0";

      // 主泵事故交叉检验：参考曲线的横坐标必须从本工况实际惰转时刻起算
      SI.Time tau_RCP_coastdown=if RCP_trip then
        max(0, time - t_RCP_coastdown) else 0
        "实际主泵惰转后的相对时间";
      Modelica.Blocks.Tables.CombiTable1Ds qRelReferenceAccident(
        tableOnFile=true,
        tableName="pumpQRel",
        fileName=Modelica.Utilities.Files.loadResource(
          "modelica://TRANSFORM/Resources/Data/AP1000/RCP_Coastdown_QRel_Reference.txt"),
        columns={2},
        smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
        extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint)
        "按 tau_RCP_coastdown 查询的厂家修正归一化流量曲线";
      Real RCP_qRel_ref=if RCP_trip then qRelReferenceAccident.y[1] else 1
        "事故工况中按实际惰转时刻对齐的厂家参考流量比";
      Real RCP_qRel_error_right=RCP_qRel_right - RCP_qRel_ref
        "右环路等效泵组相对厂家曲线的误差";
      Real RCP_qRel_error_left=RCP_qRel_left - RCP_qRel_ref
        "左环路等效泵组相对厂家曲线的误差";

      // 左右被动注入流量；正值统一表示流入 RCS
      SI.MassFlowRate m_CMT_left=noEvent(max(0,
        PHS.CMT_OUT_Equivalent.m_flow)) "左侧 CMT 注入流量";
      SI.MassFlowRate m_CMT_right=noEvent(max(0,
        PHS.CMT1_OUT_Equivalent.m_flow)) "右侧 CMT 注入流量";
      Real CMT_opening=PHS.actuatorBus.CMT_INJ_opening
        "CMT 底部隔离阀实际指令开度";
      SI.MassFlowRate m_CMT_PBL_left=PHS.CMT_PBL.port_a.m_flow
        "左侧 PBL 流量；正值表示冷管段经 PBL 进入 CMT";
      SI.MassFlowRate m_CMT_PBL_right=PHS.CMT1_PBL.port_a.m_flow
        "右侧 PBL 流量；正值表示冷管段经 PBL 进入 CMT";
      SI.MassFlowRate m_CMT_bottom_left=-PHS.CMT.port_bottom.m_flow
        "左侧 CMT 底部流出量；正值表示由 CMT 流向 DVI";
      SI.MassFlowRate m_CMT_bottom_right=-PHS.CMT1.port_bottom.m_flow
        "右侧 CMT 底部流出量；正值表示由 CMT 流向 DVI";
      SI.MassFlowRate dm_CMT_left=PHS.CMT.port_top.m_flow +
        PHS.CMT.port_bottom.m_flow
        "左侧 CMT 总库存变化率；负值表示正在净排空";
      SI.MassFlowRate dm_CMT_right=PHS.CMT1.port_top.m_flow +
        PHS.CMT1.port_bottom.m_flow
        "右侧 CMT 总库存变化率；负值表示正在净排空";
      Real CMT_x_left=PHS.CMT.x_abs
        "左侧CMT顶部PBL置换区热力学干度；过冷全液态时为0";
      Real CMT_x_right=PHS.CMT1.x_abs
        "右侧CMT顶部PBL置换区热力学干度；过冷全液态时为0";
      Real CMT_void_left=PHS.CMT.voidFraction
        "左侧CMT由库存减少得到的等效空容积比例";
      Real CMT_void_right=PHS.CMT1.voidFraction
        "右侧CMT由库存减少得到的等效空容积比例";
      SI.Length CMT_level_left=PHS.CMT.level "左侧 CMT 估算液位";
      SI.Length CMT_level_right=PHS.CMT1.level "右侧 CMT 估算液位";
      SI.Length CMT_borated_inventory_height_est_left=
          PHS.CMT.boratedInventoryHeight_est
        "左侧CMT按底部累计排量估算的原始冷硼水库存高度；不是仪表液位";
      SI.Length CMT_borated_inventory_height_est_right=
          PHS.CMT1.boratedInventoryHeight_est
        "右侧CMT按底部累计排量估算的原始冷硼水库存高度；不是仪表液位";
      Real CMT_borated_inventory_fraction_est_left=
          PHS.CMT.boratedInventoryFraction_est
        "左侧CMT原始冷硼水剩余比例估算值；仅作置换诊断";
      Real CMT_borated_inventory_fraction_est_right=
          PHS.CMT1.boratedInventoryFraction_est
        "右侧CMT原始冷硼水剩余比例估算值；仅作置换诊断";
      SI.Mass CMT_cold_mass_left=PHS.CMT.m_cold
        "左侧CMT下部冷硼水分层区质量";
      SI.Mass CMT_cold_mass_right=PHS.CMT1.m_cold
        "右侧CMT下部冷硼水分层区质量";
      SI.Volume CMT_upper_volume_left=PHS.CMT.V_upper
        "左侧CMT顶部PBL置换/汽相区体积";
      SI.Volume CMT_upper_volume_right=PHS.CMT1.V_upper
        "右侧CMT顶部PBL置换/汽相区体积";
      SI.Temperature CMT_upper_temperature_left=PHS.CMT.T_upper
        "左侧CMT顶部置换区温度";
      SI.Temperature CMT_upper_temperature_right=PHS.CMT1.T_upper
        "右侧CMT顶部置换区温度";
      SI.MassFlowRate m_ACC_left=noEvent(max(0,
        -PHS.ACC_Valve.port_b.m_flow)) "左侧 ACC 注入流量";
      SI.MassFlowRate m_ACC_right=noEvent(max(0,
        -PHS.ACC_Valve1.port_b.m_flow)) "右侧 ACC 注入流量";
      SI.MassFlowRate m_IRWST_left=noEvent(max(0,
        -PHS.IRWST_Valve.port_b.m_flow)) "左侧 IRWST 注入流量";
      SI.MassFlowRate m_IRWST_right=noEvent(max(0,
        -PHS.IRWST_Valve1.port_b.m_flow)) "右侧 IRWST 注入流量";
      SI.Mass M_CMT_injected(start=0, fixed=true) "CMT 累计注入质量";
      SI.Mass M_ACC_injected(start=0, fixed=true) "ACC 累计注入质量";
      SI.Mass M_IRWST_injected(start=0, fixed=true) "IRWST 累计注入质量";
      SI.Mass M_PZR_surge_out(start=0, fixed=true)
        "稳压器经浪涌连接累计流向RCS的质量";
      SI.Mass M_break_released(start=0, fixed=true)
        "破口累计排出质量";
      //=======================================================================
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

      Modelica.Blocks.Sources.RealExpression p_pzr_MPa(y=PHS.RCS_pressurizer.y/1e6)
        "稳压器压力，单位 MPa";

      Modelica.Blocks.Sources.RealExpression p_ref_2inch(y=refPressure2inch.y[1])
        "论文 2 inch 破口参考压力，时间平移 +400 s，单位 MPa";

      Modelica.Blocks.Sources.RealExpression p_ref_4inch(y=refPressure4inch.y[1])
        "论文 4 inch 破口参考压力，时间平移 +400 s，单位 MPa";
      Modelica.Blocks.Sources.RealExpression p_ref_6inch(y=refPressure6inch.y[1])
        "论文 6 inch 破口参考压力，时间平移 +400 s，单位 MPa";
      Modelica.Blocks.Sources.RealExpression err_2inch(y=p_pzr_MPa.y - p_ref_2inch.y)
        "Dymola 结果减论文参考值，单位 MPa";
    equation
      qRelReferenceAccident.u=tau_RCP_coastdown;
      der(M_CMT_injected)=m_CMT_left + m_CMT_right;
      der(M_ACC_injected)=m_ACC_left + m_ACC_right;
      der(M_IRWST_injected)=m_IRWST_left + m_IRWST_right;
      der(M_PZR_surge_out)=noEvent(max(0, m_PZR_surge));
      der(M_break_released)=noEvent(max(0, m_break));
      annotation (experiment(
        StopTime=600,
        Interval=0.05,
        Tolerance=1e-6,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_Accident_Top;

    model AP1000_RCP_IntegratedCalibration_Top
      "完整一回路、无破口、停堆与水力主泵长惰转集成校准"
      extends AP1000_SBLOCA_Top(PHS(CS(
        t_break=1e9,
        use_MS_isolation=false,
        use_RCP_only_time_debug=true,
        use_RCP_calibration_reactor_trip=true,
        t_RCP_only_debug=400,
        RCP_T_coast=6.2,
        RCP_coastExponent=1.136)));

      Boolean reactor_trip=PHS.CS.tripSignal
        "400 s起应为true";
      Boolean S_signal=PHS.CS.S_signal
        "本校准工况应始终为false";
      Boolean RCP_trip=PHS.CS.RCP_coastdown.trip
        "407.3 s起应为true";

      Modelica.Blocks.Sources.CombiTimeTable qRelReference(
        tableOnFile=true,
        tableName="pumpQRel",
        fileName=Modelica.Utilities.Files.loadResource(
          "modelica://TRANSFORM/Resources/Data/AP1000/RCP_Coastdown_QRel_Reference.txt"),
        columns={2},
        smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
        extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint,
        shiftTime=407.3)
        "厂家修正归一化流量曲线，时间零点对齐主泵开始惰转时刻";
      Real qRel_ref=qRelReference.y[1] "厂家修正归一化流量参考";
      Real qRel_right=PHS.RCP_pump.RCP_qRel "右环路泵组归一化流量";
      Real qRel_left=PHS.RCP_pump1.RCP_qRel "左环路泵组归一化流量";
      Real qRel_error_right=qRel_right - qRel_ref;
      Real qRel_error_left=qRel_left - qRel_ref;
      Real nRel=PHS.CS.RCP_coastdown.nRel "主泵控制器归一化转速";
      Modelica.Units.NonSI.AngularVelocity_rpm N_command=
        PHS.CS.RCP_coastdown.N_command;
      annotation (experiment(
        StopTime=600,
        Interval=0.05,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_RCP_IntegratedCalibration_Top;

    model AP1000_SBLOCA_6inch_Top
      "冷管段 6 inch 破口，对标肖玲论文表 4.2；破口在 t=400 s 开启"
      extends AP1000_SBLOCA_Accident_Top(PHS(data(D_break=0.1524)));
      annotation (experiment(
        StopTime=2400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_6inch_Top;

    model AP1000_SBLOCA_4inch_Top
      "冷管段 4 inch 破口，对标肖玲论文表 4.2；破口在 t=400 s 开启"
      extends AP1000_SBLOCA_Accident_Top(PHS(data(D_break=0.1016)));
      annotation (experiment(
        StopTime=4100,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_4inch_Top;

    model AP1000_SBLOCA_2inch_Top
      "冷管段 2 inch 破口，对标肖玲论文表 4.2；破口在 t=400 s 开启"
      extends AP1000_SBLOCA_Accident_Top(PHS(data(D_break=0.0508)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_Top;

    model AP1000_SBLOCA_2inch_SGPrescribedFlow_AB_Top
      "SG prescribed-flow A/B：仅将两台SG壳侧自然循环路径改为规定再循环流量"
      extends AP1000_SBLOCA_2inch_Top(PHS(
        steamGenerator(use_prescribed_recirculation=true),
        steamGenerator1(use_prescribed_recirculation=true)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"),
        Documentation(info="<html>
<p>SG A/B diagnostic only. Both primary-side RCP groups retain the hydraulic
<code>RCP_Coastdown</code> model. The two steam generators retain the same
geometry, inventories, heat-transfer models, drum, feedwater, steam boundary,
break, controls and safety systems. Only the shell-side recirculation closure
is changed from the buoyancy/pressure-driven natural-circulation path to
<code>Pump_SimpleMassFlow</code> driven by a smooth reference extracted from
the hydraulic baseline shell-side recirculation flow.</p>
</html>"));
    end AP1000_SBLOCA_2inch_SGPrescribedFlow_AB_Top;

    model AP1000_SBLOCA_2inch_FW120_AB_Top
      "A3单因素：采用pre_test的120 s主给水缓慢隔离，其余保持当前模型"
      extends AP1000_SBLOCA_2inch_Top(PHS(CS(FW_close_time=120)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"),
        Documentation(info="<html>
<p>A3 timing diagnostic. The only parameter changed from the current 2-inch
baseline is <code>FW_close_time</code>: 5 s -&gt; 120 s, matching
<code>AP1000_SmallBreak_LOCA_pre_test</code>. RCP, SG natural circulation,
CMT, PRHR, MSIV, break and all other controls remain unchanged.</p>
</html>"));
    end AP1000_SBLOCA_2inch_FW120_AB_Top;

    model AP1000_SBLOCA_2inch_MSOpen_AB_Top
      "A3单因素：参考pre_test保留主蒸汽热阱，不执行当前6 s主蒸汽隔离"
      extends AP1000_SBLOCA_2inch_Top(PHS(CS(use_MS_isolation=false)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"),
        Documentation(info="<html>
<p>A3 timing diagnostic. The only changed switch is
<code>use_MS_isolation=false</code>. Feedwater isolation remains at the current
5 s setting; RCP, SG, CMT, PRHR, break and all other controls are unchanged.</p>
</html>"));
    end AP1000_SBLOCA_2inch_MSOpen_AB_Top;

    model AP1000_SBLOCA_2inch_CMT035_AB_Top
      "A3单因素：ADS-1前把CMT通道限制为已有参数0.35开度"
      extends AP1000_SBLOCA_2inch_Top(PHS(CS(use_CMT_preADS_limit=true)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_CMT035_AB_Top;

    model AP1000_SBLOCA_2inch_CMTSimple_AB_Top
      "CMT性能A/B：左右CMT改为定温常密度单库存，外部PBL/DVI路径保持不变"
      extends AP1000_SBLOCA_2inch_Top(PHS(
        CMT(use_simplified_inventory_model=true),
        CMT1(use_simplified_inventory_model=true)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"),
        Documentation(info="<html>
<p>CMT performance A/B diagnostic. Both tanks retain the same top PBL, bottom
DVI injection path, initial inventory, cold-water enthalpy, hydrostatic head,
control signal and diagnostic interface. Only the internal two-zone p-h,
saturation, phase-transition and energy equations are replaced by a constant-
temperature, constant-density single-inventory balance.</p>
</html>"));
    end AP1000_SBLOCA_2inch_CMTSimple_AB_Top;

    model AP1000_SBLOCA_2inch_PreTestSecondary_AB_Top
      "A3组合：参考pre_test保留主蒸汽热阱并用120 s关闭主给水"
      extends AP1000_SBLOCA_2inch_Top(PHS(CS(
        use_MS_isolation=false,
        FW_close_time=120)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_PreTestSecondary_AB_Top;

    model AP1000_SBLOCA_2inch_PRHR30_AB_Top
      "A3单因素：把PRHR开始动作由S+2 s移到S+30 s"
      extends AP1000_SBLOCA_2inch_Top(PHS(CS(PRHR_delay_after_S=30)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_PRHR30_AB_Top;

    model AP1000_SBLOCA_2inch_PreTestTimingCombined_AB_Top
      "A3组合：旧版二回路时序加ADS前CMT 0.35开度"
      extends AP1000_SBLOCA_2inch_Top(PHS(CS(
        use_MS_isolation=false,
        FW_close_time=120,
        use_CMT_preADS_limit=true)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_PreTestTimingCombined_AB_Top;

    model AP1000_SBLOCA_2inch_RCPSimple_TimingRelaxed_AB_Top
      "累加A/B：规定流量RCP + 旧版二回路时序 + ADS前CMT限流"
      extends AP1000_SBLOCA_2inch_Top(PHS(
        RCP_pump(use_prescribed_flow=true),
        RCP_pump1(use_prescribed_flow=true),
        CS(
          use_MS_isolation=false,
          FW_close_time=120,
          use_CMT_preADS_limit=true)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_RCPSimple_TimingRelaxed_AB_Top;

    model AP1000_SBLOCA_2inch_RCPSimple_SGSimple_TimingRelaxed_AB_Top
      "累加A/B：规定流量RCP + 规定流量SG循环 + 放宽事件时序"
      extends AP1000_SBLOCA_2inch_Top(PHS(
        RCP_pump(use_prescribed_flow=true),
        RCP_pump1(use_prescribed_flow=true),
        steamGenerator(use_prescribed_recirculation=true),
        steamGenerator1(use_prescribed_recirculation=true),
        CS(
          use_MS_isolation=false,
          FW_close_time=120,
          use_CMT_preADS_limit=true)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_RCPSimple_SGSimple_TimingRelaxed_AB_Top;

    model AP1000_SBLOCA_2inch_AllSimple_TimingRelaxed_AB_Top
      "最终累加A/B：规定流量RCP/SG + 简化CMT + 放宽事件时序"
      extends AP1000_SBLOCA_2inch_RCPSimple_SGSimple_TimingRelaxed_AB_Top(
        PHS(
          CMT(use_simplified_inventory_model=true),
          CMT1(use_simplified_inventory_model=true)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_AllSimple_TimingRelaxed_AB_Top;

    model AP1000_SBLOCA_2inch_PZRGate6_AB_Top
      "B1单因素：把PZR排空液相/汽相Gate过渡体积由2扩大到6 m3"
      extends AP1000_SBLOCA_2inch_Top(PHS(data(V_PZR_empty_transition=6)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_PZRGate6_AB_Top;

    model AP1000_SBLOCA_2inch_SGZeroStaticHead_AB_Top
      "B2诊断：仅将两台SG U管壳侧分布静压高度设为0"
      extends AP1000_SBLOCA_2inch_Top(PHS(
        steamGenerator(use_zero_shell_static_head=true),
        steamGenerator1(use_zero_shell_static_head=true)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_SGZeroStaticHead_AB_Top;

    model AP1000_SBLOCA_2inch_SG10_AB_Top
      "性能A/B：两台SG一次侧、管壁和壳侧由20段守恒聚合为10段"
      extends AP1000_SBLOCA_2inch_Top(PHS(
        steamGenerator(nV_SG=10),
        steamGenerator1(nV_SG=10)));
      annotation (experiment(
        StopTime=5400,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"));
    end AP1000_SBLOCA_2inch_SG10_AB_Top;

    // ============================================================
    // 方案 C：分阶段验证
    // ============================================================

    model Step1_SteadyState_Verification
      "阶段1：满功率稳态验证 - 无任何扰动，验证热平衡与初始化"
      extends AP1000_SBLOCA_Top;
      // 完全继承默认设置：无破口、无停堆、无事故
      // t_break=1e9, use_CR_control=true, use_SGpump_control=true
      // use_SG_trip_coastdown=false, use_FW_isolation=false

      // 监控关键稳态指标
      SI.Pressure p_pressurizer = PHS.pressurizer.drum2Phase.p "稳压器压力应稳定在15.51 MPa";
      SI.Power Q_core = PHS.coreSubchannel.kinetics.Q_total "堆芯功率应稳定在3400 MW";
      SI.Temperature T_hotleg = PHS.hotLeg.mediums[2].T "热管段出口温度应稳定在595.5 K";
      SI.Temperature T_coldleg = PHS.coldleg.mediums[2].T "冷管段入口温度应稳定在552.6 K";
      SI.Length level_SG1 = PHS.steamGenerator.drum.level "SG1汽包液位";
      SI.Length level_SG2 = PHS.steamGenerator1.drum.level "SG2汽包液位";
      SI.MassFlowRate m_RCP1 = PHS.RCP_pump.RCP_m_flow "右环路主泵流量";
      SI.MassFlowRate m_RCP2 = PHS.RCP_pump1.RCP_m_flow "左环路主泵流量";

      annotation (experiment(
        StopTime=600,
        Interval=0.05,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"),
        Documentation(info="<html>
<p><b>验证目标</b>：</p>
<ul>
<li>所有状态变量在600秒内收敛到稳态（变化率 &lt; 0.1%/min）</li>
<li>稳压器压力稳定在15.51 MPa ± 0.1 MPa</li>
<li>堆芯功率稳定在3400 MW ± 10 MW</li>
<li>热管段-冷管段温差稳定在43 K ± 1 K</li>
<li>SG汽包液位稳定在设计值 ± 0.1 m</li>
<li>主泵流量稳定在8950 kg/s/台 ± 100 kg/s</li>
</ul>
<p><b>判定标准</b>：</p>
<p>若上述指标在600秒后仍持续漂移或出现振荡，说明初始化或基础组件建模有问题。</p>
</html>"));
    end Step1_SteadyState_Verification;

    model Step2_RCP_Coastdown_FixedSecondary
      "阶段2：主泵惰转验证 - 同步停堆，单独验证主泵水力模型"
      extends AP1000_SBLOCA_Top(PHS(CS(
        t_break=1e9,
        use_RCP_only_time_debug=true,
        t_RCP_only_debug=400,
        use_RCP_calibration_reactor_trip=true,
        RCP_T_coast=6.2,
        RCP_coastExponent=1.136,
        use_MS_isolation=false,
        use_FW_isolation=false,
        use_secondary_isolation_on_trip=false,
        use_SG_trip_coastdown=false)));

      // 二回路不投隔离，蒸汽由传热前馈+压力PI自动减载，给水由蒸汽前馈+
      // 液位PI自动调节。419.3 s只结束厂家qRel定量对比，模型继续运行到
      // 2000 s，用于确认CMT/ACC/ADS/IRWST投入前基础系统不会数值卡滞。

      // 监控主泵惰转特性
      Boolean RCP_trip = PHS.CS.RCP_coastdown.trip "主泵惰转触发信号";
      Real nRel = PHS.CS.RCP_coastdown.nRel "归一化转速";
      Real qRel_right = PHS.RCP_pump.RCP_qRel "右环路归一化流量";
      Real qRel_left = PHS.RCP_pump1.RCP_qRel "左环路归一化流量";

      Modelica.Blocks.Sources.CombiTimeTable qRelReference(
        tableOnFile=true,
        tableName="pumpQRel",
        fileName=Modelica.Utilities.Files.loadResource(
          "modelica://TRANSFORM/Resources/Data/AP1000/RCP_Coastdown_QRel_Reference.txt"),
        columns={2},
        smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
        extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint,
        shiftTime=407.3)
        "厂家修正归一化流量曲线，时间零点对齐主泵开始惰转时刻（400+7.3）";
      Real qRel_ref = qRelReference.y[1] "厂家参考值";
      Real qRel_error_right = qRel_right - qRel_ref "右环路误差";
      Real qRel_error_left = qRel_left - qRel_ref "左环路误差";

      annotation (experiment(
        StopTime=2000,
        Interval=0.05,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"),
        Documentation(info="<html>
<p><b>验证目标</b>：标定主泵水力模型的两个参数 RCP_T_coast=6.2 与 RCP_coastExponent=1.136，
判据是归一化流量 qRel 与厂家曲线误差 &lt; 5%。</p>
<ul>
<li>有效对比窗口只有 12 秒：407.3 → 419.3 s（厂家曲线 RCP_Coastdown_QRel_Reference.txt 的 tau 范围是 0 到 12.0 s，qRel 从 1.0 降到 0.327）</li>
<li>419.3 s 之后 qRelReference 按 HoldLastPoint 恒定输出 0.327，qRel_error 不再有意义</li>
<li>二回路不投隔离；蒸汽/给水由协调PI控制自动减载，继续考察长期可积分性</li>
</ul>
<p><b>时序</b>：0–400 s 满功率稳态 → 400 s 停堆 → 407.3 s 主泵开始惰转（S 信号后 7.3 s 延迟）
 → 407.3–419.3 s 对比厂家曲线 → 419.3 s 后只继续长期可积分性验证。</p>
<p><b>不验证什么</b>：转速 nRel 是纯时间代数式 1/(1+(tau/T_coast)^n)，与热工水力无关，不需要建模即可验证。
本工况要验证的是流量 qRel——它由泵扬程、回路阻力、流体密度共同决定，因此必须保证一回路全程单相。</p>
<p><b>预期现象</b>：</p>
<p>400 s停堆后蒸汽和给水随SG实际负荷自动减载但不隔离。407.3 s主泵开始惰转；419.3 s时两侧qRel相对厂家参考值误差应小于5%，此后不再评价厂家误差，但必须继续积分到2000 s以检查基础系统长期稳定性。</p>
<p><b>为什么必须同步停堆</b>：</p>
<p>15.51 MPa 下堆芯出口过冷度只有约 22 K，额定温升 42.9 K。若停堆不投而仅让主泵惰转，流量降到约 66%（惰转后约 3.5 s，绝对时刻约 410.8 s）堆芯出口即达饱和，全环路进入两相。IF97 在 phase=0 下反复跨区，Newton 迭代会探出 h&lt;0、p&lt;0、p&gt;800 MPa 等非物理试探值，步长被无限压缩——表现为仿真在 413 s 附近既不报错也不推进。停堆是让本工况可积分的前提，不是可选项。</p>
</html>"));
    end Step2_RCP_Coastdown_FixedSecondary;

    model Step2_RCP_Coastdown_SG10_Diagnostic
      "阶段2数值诊断：SG一次侧、管壁和壳侧由20段守恒聚合为10段"
      extends Step2_RCP_Coastdown_FixedSecondary(PHS(
        steamGenerator(nV_SG=10),
        steamGenerator1(nV_SG=10)));

      annotation (experiment(
        StopTime=2000,
        Interval=0.5,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"), Documentation(info="<html>
<p>该分支只把每台SG的相邻两个轴向换热段守恒聚合为一个计算段。总管长、总壳侧
上升高程、总容积、管数、总换热面积和名义流量均不变；局部壳侧换热系数取原相邻
两段的算术平均，因此等长网格上的积分换热能力保持不变。</p>
<p>正式Step2默认仍为20段。只有本分支能明显改善长期推进速度，并且稳态与瞬态总量
误差均满足要求后，才讨论是否把10段作为完整事故模型的工程离散。</p>
</html>"));
    end Step2_RCP_Coastdown_SG10_Diagnostic;

    model StepNC_A_SyncTrip_RCPBlackout_SGHeatSink
      "自然循环方案A：400 s同步停堆与RCP失电，SG保持受控热阱"
      extends AP1000_SBLOCA_Top(PHS(CS(
        t_break=1e9,
        use_RCP_only_time_debug=true,
        use_RCP_calibration_reactor_trip=true,
        t_RCP_only_debug=400,
        RCP_delay_after_S=0,
        RCP_T_coast=6.2,
        RCP_coastExponent=1.136,
        use_MS_isolation=false,
        use_FW_isolation=false,
        use_secondary_isolation_on_trip=false,
        use_SG_trip_coastdown=false)));

      // 事件和安全系统边界确认
      Boolean reactorTrip=PHS.CS.tripSignal "400 s起为true";
      Boolean RCPTrip=PHS.CS.RCP_coastdown.trip "400 s起为true";
      Boolean SSignal=PHS.CS.S_signal "无破口，应始终为false";
      Real CMTOpening=PHS.actuatorBus.CMT_INJ_opening "应始终为0";
      Real ACCOpening=PHS.actuatorBus.ACC_opening "应始终为0";
      Real PRHROpening=PHS.actuatorBus.PRHR_opening "应始终为0";
      Real ADS123Opening=PHS.actuatorBus.ADS123_relief_opening "应始终为0";
      Real ADS4Opening=PHS.actuatorBus.ADS4_relief_opening "应始终为0";

      // 主泵退出主动驱动和两环路循环方向
      Real nRel=PHS.CS.RCP_coastdown.nRel;
      Real qRelRight=PHS.RCP_pump.RCP_qRel;
      Real qRelLeft=PHS.RCP_pump1.RCP_qRel;
      SI.PressureDifference RCPDpRight=PHS.RCP_pump.RCP_dp;
      SI.PressureDifference RCPDpLeft=PHS.RCP_pump1.RCP_dp;
      SI.PressureDifference RCPActiveDpRight=PHS.RCP_pump.RCP_dp_active;
      SI.PressureDifference RCPActiveDpLeft=PHS.RCP_pump1.RCP_dp_active;
      SI.PressureDifference RCPPassiveDpRight=PHS.RCP_pump.RCP_dp_loss;
      SI.PressureDifference RCPPassiveDpLeft=PHS.RCP_pump1.RCP_dp_loss;
      SI.MassFlowRate coreFlow=PHS.coreSubchannel.port_a.m_flow;

      // 一回路热力状态和SG排热
      SI.Power corePower=PHS.coreSubchannel.kinetics.Q_total;
      SI.Power SGHeatRight=PHS.SG_primary_heat_1.y;
      SI.Power SGHeatLeft=PHS.SG_primary_heat_2.y;
      SI.Power RCSEnergyImbalance=corePower - SGHeatRight - SGHeatLeft
        "正值表示一次侧净蓄热，未计小功率加热器和环境散热";
      SI.Temperature coreInletTemperature=PHS.T_Core_Inlet.T;
      SI.Temperature coreOutletTemperature=PHS.T_Core_Outlet.T;
      SI.Temperature coreOutletSaturationTemperature=
        PHS.Medium_PHTS.saturationTemperature(PHS.core_outletPlenum.medium.p);
      SI.TemperatureDifference coreOutletSubcooling=
        coreOutletSaturationTemperature - coreOutletTemperature;
      SI.Pressure pressurizerPressure=PHS.pressurizer.drum2Phase.p;

      // 二回路受控热阱与PI积分隐患的只读诊断
      SI.Pressure SGPressureRight=PHS.steamGenerator.drum.medium_vapor.p;
      SI.Pressure SGPressureLeft=PHS.steamGenerator1.drum.medium_vapor.p;
      SI.Length SGLevelRight=PHS.steamGenerator.drum.level;
      SI.Length SGLevelLeft=PHS.steamGenerator1.drum.level;
      SI.Velocity SGLevelRateRight=der(PHS.steamGenerator.drum.level);
      SI.Velocity SGLevelRateLeft=der(PHS.steamGenerator1.drum.level);
      SI.MassFlowRate steamFlowTotal=PHS.CS.steamFlowControlled;
      SI.MassFlowRate feedwaterRawRight=PHS.CS.FWFlowRaw_1;
      SI.MassFlowRate feedwaterRawLeft=PHS.CS.FWFlowRaw_2;
      SI.MassFlowRate feedwaterCommandRight=PHS.CS.FWFlowControlled_1;
      SI.MassFlowRate feedwaterCommandLeft=PHS.CS.FWFlowControlled_2;
      SI.MassFlowRate feedwaterIntegralRight=PHS.CS.FWLevelIntegral_1;
      SI.MassFlowRate feedwaterIntegralLeft=PHS.CS.FWLevelIntegral_2;
      SI.MassFlowRate steamPressureIntegral=PHS.CS.steamPressureIntegral;
      SI.MassFlowRate feedwaterLimitMarginRight=noEvent(min(
        PHS.CS.FWpump_max - feedwaterRawRight,
        feedwaterRawRight - PHS.CS.FWpump_min))
        "距最近给水限幅的连续余量；小于等于0表示已到限幅";
      SI.MassFlowRate feedwaterLimitMarginLeft=noEvent(min(
        PHS.CS.FWpump_max - feedwaterRawLeft,
        feedwaterRawLeft - PHS.CS.FWpump_min))
        "距最近给水限幅的连续余量；小于等于0表示已到限幅";

      annotation (experiment(
        StopTime=600,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"), Documentation(info="<html>
<p><b>目标：</b>不引入破口、安注、ADS或PRHR，验证400 s同步停堆和RCP失电后，
一次侧能否经仍受控的SG热阱从强迫循环平稳过渡到自然循环。</p>
<p><b>保持不变：</b>两台SG各20个轴向换热控制体；二次侧壳程总上升高程保持
<code>dheight_shell=length_lowerShell</code>；一次侧U形管仍使用现有零净高程简化。
首轮不通过预改高程掩盖原模型能力。</p>
<p><b>控制边界：</b>蒸汽压力PI和给水液位PI继续工作；蒸汽、给水不隔离；
CMT、ACC、ADS、IRWST和PRHR因无S信号保持关闭。给水和蒸汽PI积分量只监控，
首轮不修改控制方程。</p>
<p><b>600 s检查点：</b>检查循环方向、主泵主动压头、堆芯出口过冷度、SG排热、
汽包液位及PI积分趋势。确认后才续算到2000 s。</p>
</html>"));
    end StepNC_A_SyncTrip_RCPBlackout_SGHeatSink;

    model StepRestore1_Trip_RCP_SecondaryIsolation
      "事故逻辑恢复阶段1：停堆+RCP惰转+二回路隔离，无破口及安全系统动作"
      extends AP1000_SBLOCA_Top(PHS(CS(
        t_break=1e9,
        use_RCP_only_time_debug=true,
        t_RCP_only_debug=400,
        use_RCP_calibration_reactor_trip=true,
        RCP_delay_after_S=7.3,
        RCP_T_coast=6.2,
        RCP_coastExponent=1.136,
        use_MS_isolation=true,
        use_FW_isolation=true,
        use_secondary_isolation_on_trip=true,
        use_SG_trip_coastdown=false)));

      // 事件与隔离时序：本阶段使用停堆作为二回路隔离的测试替代信号。
      Boolean reactorTrip=PHS.CS.tripSignal "400 s起为true";
      Boolean RCPTrip=PHS.CS.RCP_coastdown.trip "407.3 s起为true";
      Boolean SSignal=PHS.CS.S_signal "无破口，本阶段应始终为false";
      Boolean steamIsolation=PHS.CS.steamIsolationSignal
        "由停堆测试信号触发，不代表最终物理S信号来源";
      Boolean feedwaterIsolation=PHS.CS.FWIsolationSignal
        "由停堆测试信号触发，不代表最终物理S信号来源";
      Real MSIVOpening=PHS.CS.MSIV_opening_cmd.y
        "400--406 s由1平滑关闭至0";
      Real FWIsolationProgress=PHS.CS.FW_isolation_progress
        "402 s开始、407 s完成的给水隔离进度";

      // 主泵及一次侧自然循环连续性诊断
      Real nRel=PHS.CS.RCP_coastdown.nRel;
      Real qRelRight=PHS.RCP_pump.RCP_qRel;
      Real qRelLeft=PHS.RCP_pump1.RCP_qRel;
      SI.PressureDifference RCPDpRight=PHS.RCP_pump.RCP_dp
        "小于等于0表示右侧主泵组不再提供净正压头";
      SI.PressureDifference RCPDpLeft=PHS.RCP_pump1.RCP_dp
        "小于等于0表示左侧主泵组不再提供净正压头";
      SI.MassFlowRate coreFlow=PHS.coreSubchannel.port_a.m_flow;
      SI.Power corePower=PHS.coreSubchannel.kinetics.Q_total;
      SI.Power SGHeatRemoval=PHS.CS.Q_SG_filtered;
      SI.Temperature coreInletTemperature=PHS.CS.T_Core_Inlet_bus.y;
      SI.Temperature coreOutletTemperature=PHS.CS.T_Core_Outlet_bus.y;
      SI.TemperatureDifference hotLegSubcooling=PHS.subcool_hotLeg.y;
      SI.Pressure pressurizerPressure=PHS.pressurizer.drum2Phase.p;
      SI.Pressure outletHeaderPressure=PHS.PressurizerHeader.medium.p;

      // 二回路隔离及库存诊断
      SI.MassFlowRate steamCommand=PHS.CS.steamMassFlow_cmd.y;
      SI.MassFlowRate feedwaterCommandRight=PHS.CS.FWpump_cmd_1.y;
      SI.MassFlowRate feedwaterCommandLeft=PHS.CS.FWpump_cmd_2.y;
      SI.MassFlowRate feedwaterIntegralRight=PHS.CS.FWLevelIntegral_1;
      SI.MassFlowRate feedwaterIntegralLeft=PHS.CS.FWLevelIntegral_2;
      SI.MassFlowRate steamPressureIntegral=PHS.CS.steamPressureIntegral;
      SI.Length SGLevelRight=PHS.steamGenerator.drum.level;
      SI.Length SGLevelLeft=PHS.steamGenerator1.drum.level;
      SI.Pressure SGPressureRight=PHS.steamGenerator.drum.medium_vapor.p;
      SI.Pressure SGPressureLeft=PHS.steamGenerator1.drum.medium_vapor.p;

      // 安全系统隔离性检查：无破口、无S信号时应全部保持关闭。
      Real PRHROpening=PHS.actuatorBus.PRHR_opening;
      Real CMTOpening=PHS.actuatorBus.CMT_INJ_opening;
      Real ACCOpening=PHS.actuatorBus.ACC_opening;
      Real ADS123Opening=PHS.actuatorBus.ADS123_relief_opening;
      Real ADS4Opening=PHS.actuatorBus.ADS4_relief_opening;
      Real IRWSTOpening=PHS.actuatorBus.IRWST_opening;

      annotation (experiment(
        StopTime=600,
        Interval=0.1,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"), Documentation(info="<html>
<p><b>事故逻辑恢复阶段1：</b>在已经证明等效自然循环存在的Step2基础上，
仅恢复主蒸汽和主给水隔离执行机构，不加入破口、CMT、ACC、ADS、PRHR或IRWST。</p>
<p><b>测试时序：</b>400 s停堆并触发阶段测试用二回路隔离；主蒸汽阀在400--406 s
以S形曲线关闭；给水在402 s开始关闭并于407 s完成；RCP按既定7.3 s延迟在407.3 s
开始惰转。</p>
<p><b>重要边界：</b><code>use_secondary_isolation_on_trip=true</code>只用于先验证隔离执行机构，
不是最终事故信号定义。后续阶段将恢复由破口降压产生的物理S信号，并把该参数恢复为false。</p>
<p><b>保持不变：</b>沿用当前正式PI参数、20节点SG、现有U形管几何和RCP惰转参数；
不采用旧Step3/Step4中的增强给水增益。</p>
<p><b>通过判据：</b>隔离开度按时序连续关闭；SG压力和液位保持物理有效；一次侧压力、温度和
过冷度连续；RCP净压升消失后堆芯仍保持正向等效自然循环；所有安全系统开度始终为0；
模型能够积分至600 s且不出现新的步长停滞。</p>
</html>"));
    end StepRestore1_Trip_RCP_SecondaryIsolation;

    model Step3_ReactorTrip_FixedRCP
      "阶段3：停堆验证 - 固定主泵转速，单独验证二回路液位控制"
      extends AP1000_SBLOCA_Top(PHS(CS(
        t_break=1e9,
        use_RCP_calibration_reactor_trip=true,
        t_RCP_only_debug=400,
        use_RCP_only_time_debug=false,
        use_MS_isolation=true,
        use_FW_isolation=true,
        use_SG_trip_coastdown=false)));

      // 监控停堆后二回路响应
      Boolean reactor_trip = PHS.CS.tripSignal "反应堆停堆信号";
      SI.Power Q_core = PHS.coreSubchannel.kinetics.Q_total "堆芯功率（停堆后降至衰变热）";
      SI.Length level_SG1 = PHS.steamGenerator.drum.level "SG1汽包液位";
      SI.Length level_SG2 = PHS.steamGenerator1.drum.level "SG2汽包液位";
      SI.MassFlowRate m_FW1 = PHS.FW_massFlowRate.m_flow "SG1给水流量";
      SI.MassFlowRate m_FW2=PHS.FW_massFlowRate1.m_flow "SG2给水流量";
      SI.MassFlowRate m_RCP1=PHS.RCP_pump.RCP_m_flow
        "右环路主泵流量";
      SI.MassFlowRate m_RCP2=PHS.RCP_pump1.RCP_m_flow
        "左环路主泵流量";
      Real MSIV_opening=PHS.CS.MSIV_opening_cmd.y "主蒸汽隔离阀开度";

      annotation (experiment(
          StopTime=600,
          Interval=0.05,
          Tolerance=1e-4,
          __Dymola_Algorithm="Esdirk45a"), Documentation(info="<html>
<p><b>验证目标</b>：</p>
<ul>
<li>400秒停堆后，堆芯功率在30秒内降至衰变热水平（约200 MW）</li>
<li>主蒸汽隔离阀在6秒内关闭（400-406秒）</li>
<li>给水流量在S信号后逐渐隔离</li>
<li>汽包液位在±0.5 m范围内稳定，不满溢</li>
</ul>
<p><b>关键测试</b>：</p>
<p>主泵保持额定转速（不惰转），验证二回路给水/蒸汽控制能否追随一次侧功率变化。若此工况通过，说明二回路控制逻辑正确。</p>
<p><b>已知问题</b>：</p>
<p style=\"color:red;\">此工况在527秒因汽包满溢而失败，证明二回路给水控制存在根本缺陷。需要使用 Step3_Fixed 修复版本。</p>
</html>"));
    end Step3_ReactorTrip_FixedRCP;

    model Step3_Fixed_EnhancedControl_Decoupled
      "阶段3修复版（增强控制+解耦架构）：独立二回路隔离信号"
      extends AP1000_SBLOCA_Top(PHS(CS(
        t_break=1e9,
        use_RCP_calibration_reactor_trip=true,
        t_RCP_only_debug=400,
        use_RCP_only_time_debug=false,
        use_MS_isolation=true,
        use_FW_isolation=true,
        use_secondary_isolation_on_trip=true,
        use_SG_trip_coastdown=false,
        K_FW_level=500,
        FW_level_correction_max=470)));

      Boolean reactor_trip = PHS.CS.tripSignal;
      Boolean S_signal = PHS.CS.S_signal "应始终为 false（无破口）";
      SI.Power Q_core = PHS.coreSubchannel.kinetics.Q_total;
      SI.Length level_SG1 = PHS.steamGenerator.drum.level;
      SI.Length level_SG2 = PHS.steamGenerator1.drum.level;
      SI.MassFlowRate m_FW1 = PHS.FW_massFlowRate.m_flow;
      SI.MassFlowRate m_FW2 = PHS.FW_massFlowRate1.m_flow;
      SI.MassFlowRate m_RCP1 = PHS.RCP_pump.RCP_m_flow;
      SI.MassFlowRate m_RCP2 = PHS.RCP_pump1.RCP_m_flow;
      Real MSIV_opening = PHS.CS.MSIV_opening_cmd.y;
      Real CMT_opening = PHS.actuatorBus.CMT_INJ_opening "应始终为 0";
      Real ACC_opening = PHS.actuatorBus.ACC_opening "应始终为 0";

      annotation (experiment(
          StopTime=600,
          Interval=0.05,
          Tolerance=1e-4,
          __Dymola_Algorithm="Esdirk45a"),
        Documentation(info="<html>
<p><b>增强控制+解耦架构修复方案</b>：</p>
<p>在增强控制基础上，添加独立停堆隔离信号，与被动安全系统解耦。</p>
<ul>
<li><b>K_FW_level</b>：100 → 500 kg/(s·m)（提高5倍）</li>
<li><b>FW_level_correction_max</b>：0.1 → 0.5 倍额定流量（±94 → ±470 kg/s）</li>
<li><b>use_secondary_isolation_on_trip=true</b>：停堆后立即触发给水隔离，不依赖S信号</li>
</ul>
<p><b>关键验证点</b>：</p>
<ul>
<li>400 s 停堆，堆芯功率降至约 200 MW（衰变热）</li>
<li>400 s 主蒸汽隔离阀关闭（S型曲线，6 s完成）</li>
<li>400 s 给水开始隔离（通过独立停堆信号触发）</li>
<li>汽包液位稳定在 ±1.0 m 范围内，不满溢</li>
<li><b>CMT/ACC/PRHR/ADS/IRWST 全部保持关闭</b>（不依赖S信号）</li>
</ul>
<p><b>未来破口实验的兼容性</b>：</p>
<p>将 use_secondary_isolation_on_trip 设为 false，恢复原始 S 信号主导逻辑，
所有被动安全系统按设计时序动作。</p>
</html>"));
    end Step3_Fixed_EnhancedControl_Decoupled;

    model Step4_Integrated_ReactorTrip_RCP_Coastdown
      "阶段4：停堆+主泵惰转集成验证 - 前三步通过后的完整工况"
      extends AP1000_SBLOCA_Top(PHS(CS(
        t_break=1e9,
        use_RCP_only_time_debug=true,
        use_RCP_calibration_reactor_trip=true,
        t_RCP_only_debug=400,
        RCP_T_coast=6.2,
        RCP_coastExponent=1.136,
        use_MS_isolation=true,
        use_FW_isolation=true,
        use_secondary_isolation_on_trip=true,
        use_SG_trip_coastdown=false,
        K_FW_level=500,
        FW_level_correction_max=470)));

      // 综合监控
      Boolean reactor_trip = PHS.CS.tripSignal "400 s起应为true";
      Boolean RCP_trip = PHS.CS.RCP_coastdown.trip "407.3 s起应为true";
      SI.Power Q_core = PHS.coreSubchannel.kinetics.Q_total;
      Real nRel = PHS.CS.RCP_coastdown.nRel;
      Real qRel_right = PHS.RCP_pump.RCP_qRel;
      Real qRel_left = PHS.RCP_pump1.RCP_qRel;
      SI.Length level_SG1 = PHS.steamGenerator.drum.level;
      SI.Length level_SG2 = PHS.steamGenerator1.drum.level;
      SI.MassFlowRate m_flow_core = PHS.coreSubchannel.port_a.m_flow "堆芯流量（自然循环建立指标）";

      Modelica.Blocks.Sources.CombiTimeTable qRelReference(
        tableOnFile=true,
        tableName="pumpQRel",
        fileName=Modelica.Utilities.Files.loadResource(
          "modelica://TRANSFORM/Resources/Data/AP1000/RCP_Coastdown_QRel_Reference.txt"),
        columns={2},
        smoothness=Modelica.Blocks.Types.Smoothness.LinearSegments,
        extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint,
        shiftTime=407.3);
      Real qRel_ref = qRelReference.y[1];

      annotation (experiment(
        StopTime=600,
        Interval=0.05,
        Tolerance=1e-4,
        __Dymola_Algorithm="Esdirk45a"),
        Documentation(info="<html>
<p><b>验证目标</b>：</p>
<ul>
<li>这是你原始想跑的工况，但需要前三步都通过才能运行</li>
<li>停堆（400 s）+ 主泵惰转（407.3 s）+ 二回路联动</li>
<li>验证一回路自然循环能否建立（堆芯流量应稳定在2000-3000 kg/s）</li>
<li>验证二回路能否在低功率下维持热平衡</li>
</ul>
<p><b>成功标准</b>：</p>
<p>600秒内无数值崩溃，汽包液位稳定，堆芯流量收敛到自然循环值。</p>
</html>"));
    end Step4_Integrated_ReactorTrip_RCP_Coastdown;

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
       parameter SI.PressureDifference dp_RCS_loop_calibration_nominal=4.9e4
         "每个两泵等效泵组额定流量下的附加一回路局部压降，用于恢复DCD总流量工作点";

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
      parameter SI.Height dheight_PZR_surge=from_feet(4 + 2/12)
        "DCD图5.1-4：热管段约EL103 ft至稳压器底部约EL107 ft 2 in的净高差";
      parameter SI.Length level_PZR_liquid_nominal=
          V_water_pzr_nominal/crossArea_pzr
        "按当前简化圆柱稳压器几何计算的名义液位";
      parameter SI.Density rho_PZR_liquid_nominal=Medium.bubbleDensity(
          Medium.setSat_p(p_nominal))
        "当前稳压器名义压力下的饱和液体密度";
      parameter SI.PressureDifference dp_PZR_liquidHead_nominal=
          rho_PZR_liquid_nominal*Modelica.Constants.g_n*level_PZR_liquid_nominal
        "与Pressurizer_withWall内部surgePort方程一致的液柱压差；DCD约6 psi仅作校核";
      parameter SI.Density rho_PZR_surge_nominal=Medium.density(
          Medium.setState_pT(p_nominal,T_core_outlet_nominal))
        "浪涌管热管段侧名义密度";
      parameter SI.Diameter diameter_PZR_surge=from_inch(18)
        "DCD RCS 18 inch BTA L003稳压器浪涌管公称直径";
      parameter SI.Area area_PZR_surge=
          Modelica.Constants.pi*diameter_PZR_surge^2/4
        "18 inch浪涌管截面积，用于质量流量换算平均速度";
      parameter SI.PressureDifference dp_PZR_surge_static_nominal=
          rho_PZR_surge_nominal*Modelica.Constants.g_n*dheight_PZR_surge
        "按DCD净高差计算的浪涌管端点静压差";
      parameter SI.Pressure p_PZR_surge_bottom_start=
          p_nominal + dp_PZR_liquidHead_nominal
        "稳压器底部浪涌口初始压力猜值";
      parameter SI.Pressure p_PZR_surge_header_start=
          p_PZR_surge_bottom_start + dp_PZR_surge_static_nominal
        "热管段浪涌管入口初始压力猜值，包含向上管段静压头";
      parameter SI.MassFlowRate m_flow_PZR_surge_calibration=100
        "浪涌管摩阻标定流量";
      parameter SI.PressureDifference dp_PZR_surge_calibration=2e5
        "浪涌管在标定流量下除静压头外的摩阻压降";
      parameter Units.HydraulicResistance R_PZR_surge_linear_regularization=100
        "浪涌管零流量附近的线性正则阻力";
      parameter SI.MassFlowRate m_flow_PZR_surge_regularization=1
        "浪涌管二次摩阻在零流量附近的平滑尺度";
      parameter Real K_PZR_surge_quadratic(unit="Pa.s2/kg2")=
          (dp_PZR_surge_calibration -
           R_PZR_surge_linear_regularization*m_flow_PZR_surge_calibration)/
          (m_flow_PZR_surge_calibration*
           sqrt(m_flow_PZR_surge_calibration^2+
             m_flow_PZR_surge_regularization^2))
        "二次摩阻系数；保持100 kg/s时总摩阻压降为0.2 MPa，并限制大压差下的非物理线性流量";
      parameter SI.Volume V_PZR_empty_transition=2
        "低液位相态切换体积；用于避免两区域稳压器模型跨越零液相体积";
      parameter Units.HydraulicResistance R_PZR_surge_vapor=2e4
        "稳压器排空后的汽相均压等效阻力；当前为数值稳定的工程初值，待事故试验数据校准";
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
      parameter SI.PressureDifference dp_SG_shell_external_NC_nominal=3.5e4
        "自然循环改造的首轮外部回路压降估计；待按事故前额定循环流量校准";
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
       parameter SI.Pressure p_MSSV_set=8.515e6
         "论文给出的主蒸汽安全阀开启压力";
       parameter SI.PressureDifference dp_MSSV_open_band=5e4
         "主蒸汽安全阀由关到全开的平滑压力带宽";
       parameter SI.MassFlowRate m_flow_MSSV_nominal=
           m_flow_shellSide_plant_total
         "两台SG共用等效安全阀的全开能力；暂按全厂额定主蒸汽流量，待试验数据校准";
       parameter SI.Density rho_MSSV_nominal=Medium.density(
           Medium.setState_ph(p_MSSV_set,
             Medium.dewEnthalpy(Medium.setSat_p(p_MSSV_set))))
         "主蒸汽安全阀定标点的饱和蒸汽密度";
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
      parameter Real x_SG_riser_start(min=0, max=1)=
          m_flow_shellSide_total/m_flow_SG_recirc_nominal
        "SG壳侧出口初始质量含汽率；按额定蒸汽流量除以自然循环流量确定，使汽包初始分离蒸汽量与主蒸汽流量闭合";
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
      parameter SI.Density rho_CMT_start=Medium.density(CMT_state_start)
        "CMT 初始硼水密度，用于库存和静压初始化";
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
      parameter SI.Pressure p_CMT_top_start=p_nominal -
          rho_CMT_start*Modelica.Constants.g_n*dheight_CMT_PBL
        "与冷管段取压点静压一致的 CMT 顶部/PBL 出口初始压力";
      parameter SI.Length length_CMT_PBL=dheight_CMT_PBL
        "Preliminary CMT pressure-balance-line length; replace with routing data when available";
      parameter SI.Length diameter_CMT_PBL=0.10
        "Preliminary inside diameter of the CMT pressure-balance line";
      parameter SI.PressureDifference dp_CMT_PBL_static=
          rho_CMT_start*Modelica.Constants.g_n*dheight_CMT_PBL
        "冷管段取压点至CMT顶部的固定静压头";
      parameter SI.PressureDifference dp_CMT_PBL_nominal=1e5
        "PBL在名义CMT流量下采用的等效摩擦压降；用于事故复现的工程近似";
      parameter SI.Area area_CMT_inlet_diffuser=165*from_inch(1)^2
        "DCD minimum CMT inlet diffuser flow area";
      parameter SI.MassFlowRate m_flow_CMT_nominal=130
        "Fully open flow capacity of one modeled CMT train after ADS depressurization";
      parameter Units.HydraulicResistance R_CMT_PBL=
          dp_CMT_PBL_nominal/m_flow_CMT_nominal
        "无内部状态PBL的双向线性等效阻力";
      parameter SI.PressureDifference dp_CMT_inlet_diffuser_nominal=1e4
        "CMT入口扩散器在名义流量下采用的数值正则压降；DCD只给出面积，未给出损失系数";
      parameter Units.HydraulicResistance R_CMT_inlet_diffuser=
          dp_CMT_inlet_diffuser_nominal/m_flow_CMT_nominal
        "CMT入口扩散器的非零线性阻力，避免PBL允许流动后出现0/0奇异方程";
      parameter SI.MassFlowRate m_flow_CMT_isolationValve_nominal=
          0.5*m_flow_CMT_nominal
        "Nominal flow per parallel CMT outlet isolation valve";
      parameter SI.Pressure dp_CMT_nominal=1e5
        "用于确定 CMT 注入阀尺寸的名义压降";
      parameter Units.HydraulicResistance R_CMT_injection=10
        "CMT 注入下游管线等效阻力";
      parameter SI.PressureDifference dp_CMT_check_nominal=1e4
        "每只CMT出口止回阀在名义单列流量下的正向压降";
      parameter Units.HydraulicResistance R_CMT_check=
          dp_CMT_check_nominal/m_flow_CMT_nominal
        "每只CMT出口止回阀的无状态线性正向阻力";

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

      parameter SI.MassFlowRate m_flow_ADS123_valve_nominal=200
        "ADS-1/2/3 等效泄压阀在名义压降下的标定流量";
      parameter SI.Pressure dp_ADS123_nominal=2e6
        "ADS-1/2/3 等效泄压阀的名义压降";
      parameter SI.MassFlowRate m_flow_ADS4_nominal=280
        "ADS-4 等效泄压阀在名义压降下的标定流量";
      parameter SI.Pressure dp_ADS4_nominal=2e6
        "ADS-4 等效泄压阀的名义压降";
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
      parameter Units.HydraulicResistance R_DVI=100
        "无状态DVI等效线性阻力；约5 kPa@50 kg/s的工程初值";
      parameter SI.PressureDifference dp_DVI_static=
          -rho_CMT_start*Modelica.Constants.g_n*length_DVI
        "DVI自上而下5 m的静压增益，定义为port_a.p-port_b.p";
      parameter Real C_DVI_hydraulic(unit="kg/Pa")=1e-5
        "DVI关闭支路的液压顺应性；只提供压力记忆，不构造IF97物性状态";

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
      SI.MassFlowRate steam_m_flow_cmd_total
        "两台SG汇合后的等效主蒸汽总抽取指令";
      Real MSIV_opening "等效主蒸汽隔离阀归一化开度";
      Modelica.Units.NonSI.AngularVelocity_rpm RCP_N_command
        "两台环路等效主泵共用的转速指令";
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
      SI.MassFlowRate m_flow_steam_1
        "SG 1流向主蒸汽母管的蒸汽流量，正值表示流出SG";
      SI.MassFlowRate m_flow_steam_2
        "SG 2流向主蒸汽母管的蒸汽流量，正值表示流出SG";
      SI.MassFlowRate m_flow_feedWater_1 "SG 1给水流量";
      SI.MassFlowRate m_flow_feedWater_2 "SG 2给水流量";
      SI.Pressure p_SG_1 "SG 1汽包蒸汽压力";
      SI.Pressure p_SG_2 "SG 2汽包蒸汽压力";
      SI.Power Q_SG_1
        "SG 1由一次侧实际焓降得到的瞬时传热功率";
      SI.Power Q_SG_2
        "SG 2由一次侧实际焓降得到的瞬时传热功率";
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
    "Two-zone stratified CMT with a top PBL replacement zone and a lower cold-borated-water zone"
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
    parameter Real upperZoneVolumeFraction_start(min=0.01, max=0.25)=0.05
      "初始顶部置换区体积分数；用于避免把进入PBL的热水立即与整罐冷硼水均混";
    parameter SI.QualityFactor phaseTransitionQuality=0.01
      "顶部区从全液态体积关系平滑过渡到两相体积关系的干度范围";
    parameter SI.Pressure p_property_min=1e5
      "仅用于限制Newton临时试探值的饱和物性最低压力";
    parameter SI.Pressure p_property_max=50e6
      "仅用于限制Newton临时试探值的饱和物性最高压力";
    parameter SI.SpecificEnthalpy h_property_min=1e4
      "仅用于限制Newton临时试探值的最低比焓";
    parameter SI.SpecificEnthalpy h_property_max=3.5e6
      "仅用于限制Newton临时试探值的最高比焓";
    parameter SI.Temperature T_property_min=275
      "构造与压力匹配的IF97最低安全焓时使用的温度";
    parameter SI.Temperature T_property_max=1000
      "构造与压力匹配的IF97最高安全焓时使用的温度";
    parameter Real C_CMT_pressure(unit="kg/Pa")=1e-4
      "顶部区附加压力顺应性；缓和小置换容积与低阻PBL形成的极短时间尺度";
    parameter Boolean use_fixed_h=true
      "兼容旧修改器而保留的参数，当前两相CMT方程不再使用固定焓假设";
    parameter Boolean use_simplified_inventory_model=false
      "A/B诊断开关：用定温常密度单库存模型替代顶部两相/分层CMT方程";
    parameter Modelica.Fluid.Types.Dynamics energyDynamics=
        Modelica.Fluid.Types.Dynamics.FixedInitial
      "能量守恒方程的初始化方式";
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
    final parameter SI.Volume V_tank=V0 + A*level_start
      "均相热平衡模型所代表的CMT固定内部总容积";
    final parameter SI.Mass m_start=rho_start*V_tank
      "Initial liquid inventory";
    final parameter SI.Volume V_upper_min=
        upperZoneVolumeFraction_start*V_tank
      "顶部置换区的最小控制容积";
    final parameter SI.Mass m_cold_start=
        rho_start*(V_tank - V_upper_min)
      "下部冷硼水分层区初始质量";
    final parameter SI.SpecificInternalEnergy u_cold=
        Medium.specificInternalEnergy(state_start)
      "下部冷硼水区采用的降阶定温比内能";

    function safePropertyState_ph
      "把CMT的p-h限幅与IF97状态构造封装为不可拆分的原子计算"
      input SI.Pressure p_raw;
      input SI.SpecificEnthalpy h_raw;
      input SI.Pressure p_min;
      input SI.Pressure p_max;
      input SI.SpecificEnthalpy h_min;
      input SI.SpecificEnthalpy h_max;
      input SI.Temperature T_min;
      input SI.Temperature T_max;
      output Medium.ThermodynamicState state;
      output SI.Pressure p_safe;
      output SI.SpecificEnthalpy h_safe;
      output SI.SpecificEnthalpy h_domain_min;
      output SI.SpecificEnthalpy h_domain_max;
    algorithm
      p_safe := max(p_min, min(p_max, p_raw));
      h_domain_min := Medium.specificEnthalpy(
        Medium.setState_pT(p_safe, T_min));
      h_domain_max := Medium.specificEnthalpy(
        Medium.setState_pT(p_safe, T_max));
      h_safe := max(max(h_min, h_domain_min),
        min(min(h_max, h_domain_max), h_raw));
      state := Medium.setState_ph(p_safe, h_safe);
      annotation(Inline=false, __Dymola_InlineAfterIndexReduction=false,
        __Dymola_generateEvents=false);
    end safePropertyState_ph;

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

    SI.Pressure p_upper(start=p_start)
      "由PBL/RCS水力网络决定的顶部置换区压力";
    SI.SpecificEnthalpy h_upper(start=h_start)
      "顶部PBL置换/汽相区比焓状态";
    Medium.ThermodynamicState state_upper
      "由有效域内p-h构造的顶部区热力状态";
    SI.Density rho_upper
      "顶部区混合密度";
    SI.SpecificInternalEnergy u_upper
      "顶部区比内能";
    SI.Temperature T_upper
      "顶部区温度";
    Medium.SaturationProperties sat;
    SI.SpecificEnthalpy h_lsat;
    SI.SpecificEnthalpy h_vsat;
    SI.Density rho_liquid;
    SI.Pressure p_property
      "饱和物性计算使用的有效范围压力";
    SI.SpecificEnthalpy h_property
      "顶部区物性计算使用的有效范围比焓";
    SI.SpecificEnthalpy h_property_domain_min
      "当前安全压力下由最低安全温度确定的IF97焓下限";
    SI.SpecificEnthalpy h_property_domain_max
      "当前安全压力下由最高安全温度确定的IF97焓上限";
    Real x_raw
      "顶部区未经限幅的热力学干度";
    Real phaseRatio(min=0, max=1);
    Real phaseGate(min=0, max=1)
      "全液态到两相体积关系的三次平滑权重";
    SI.QualityFactor x_abs(min=0, max=1)
      "CMT顶部PBL置换区的热力学汽相质量分数";
    SI.Mass m(start=m_start)
      "CMT内部流体总库存";
    SI.Mass m_cold(start=m_cold_start, fixed=true)
      "下部冷硼水分层区质量；底部注入优先从该区排出";
    SI.Mass m_upper
      "顶部PBL置换/汽相区质量";
    Real m_pressure_compliance(unit="kg")=
        C_CMT_pressure*(p_upper - p_start)
      "顶部区附加压力顺应性对应的等效质量变化";
    Real boratedInventoryFraction_est(min=0, max=1)
      "下部冷硼水分层区剩余比例估算值，仅用于置换诊断";
    SI.Length boratedInventoryHeight_est(min=0)
      "下部冷硼水分层区等效高度，不是差压仪表总液位";
    SI.Energy U(start=m_start*Medium.specificInternalEnergy(state_start));
    SI.Volume V_cold
      "下部冷硼水分层区体积";
    SI.Volume V_upper
      "顶部PBL置换/汽相区控制体积";
    SI.Volume V_upper_liquid
      "顶部置换区内的液相体积";
    SI.Volume V_liquid
      "根据均相干度估算的CMT液相体积";
    SI.Length level(start=level_start)
      "CMT含硼水液位";
    Real voidFraction(min=0, max=1)
      "由液相体积计算的CMT等效空泡体积分数";
    Real liquidVolumeFraction(min=0, max=1)
      "CMT真实液相体积占固定罐容积比例；用于ADS液位触发";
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
    if not use_simplified_inventory_model then
      if energyDynamics == Modelica.Fluid.Types.Dynamics.FixedInitial then
        h_upper = h_start;
      elseif energyDynamics == Modelica.Fluid.Types.Dynamics.SteadyStateInitial then
        der(h_upper) = 0;
      end if;
    end if;

  equation
    if not use_simplified_inventory_model then
      (state_upper, p_property, h_property, h_property_domain_min,
      h_property_domain_max)=safePropertyState_ph(
      p_upper,
      h_upper,
      p_property_min,
      p_property_max,
      h_property_min,
      h_property_max,
      T_property_min,
      T_property_max);
    rho_upper=Medium.density(state_upper);
    u_upper=Medium.specificInternalEnergy(state_upper);
    T_upper=Medium.temperature(state_upper);
    sat = Medium.setSat_p(p_property);
    h_lsat = Medium.specificEnthalpy(Medium.setBubbleState(sat));
    h_vsat = Medium.specificEnthalpy(Medium.setDewState(sat));
    rho_liquid = Medium.density(Medium.setBubbleState(sat));
    x_raw=(h_property - h_lsat)/max(h_vsat - h_lsat, 1e-6);
    x_abs=noEvent(max(0, min(1, x_raw)));
    phaseRatio=noEvent(max(0, min(1, x_abs/phaseTransitionQuality)));
    phaseGate=phaseRatio*phaseRatio*(3 - 2*phaseRatio);
    V_cold = noEvent(max(0, min(V_tank - V_upper_min,
      m_cold/rho_start)));
    V_upper = V_tank - V_cold;
    m_upper = m - m_cold;
    m_upper = V_upper*rho_upper + m_pressure_compliance;
    U = m_cold*u_cold + m_upper*u_upper;

    // 底部外排首先消耗下部冷硼水区；冷硼水排尽后，后续底部外排由顶部
    // 置换区承担。底部反向流只在下部区尚未充满时补入下部区。
    der(m_cold) = noEvent(
      if port_bottom.m_flow < 0 then
        (if m_cold > 1e-6*m_cold_start then port_bottom.m_flow else 0)
      else
        (if V_cold < V_tank - V_upper_min then port_bottom.m_flow else 0));
    boratedInventoryFraction_est =
      noEvent(max(0, min(1, m_cold/m_cold_start)));
    boratedInventoryHeight_est =
      (V_tank - V_upper_min)/A*boratedInventoryFraction_est;

    if massDynamics == Modelica.Fluid.Types.Dynamics.SteadyState then
      0 = port_top.m_flow + port_bottom.m_flow;
    else
      der(m) = port_top.m_flow + port_bottom.m_flow;
    end if;
    if energyDynamics == Modelica.Fluid.Types.Dynamics.SteadyState then
      0 = port_top.m_flow*actualStream(port_top.h_outflow) +
          port_bottom.m_flow*actualStream(port_bottom.h_outflow);
    else
      der(U) = port_top.m_flow*actualStream(port_top.h_outflow) +
          port_bottom.m_flow*actualStream(port_bottom.h_outflow);
    end if;

    // PBL进入液态水时只扩大顶部置换液态区，总液位保持满罐；PBL进入蒸汽/
    // 两相流后，顶部区空泡体积增长，差压仪表所对应的总液相体积开始下降。
    V_upper_liquid = noEvent(max(0, min(V_upper,
      (1 - phaseGate)*V_upper +
      phaseGate*m_upper*(1 - x_abs)/rho_liquid)));
    V_liquid = noEvent(max(0, min(V_tank, V_cold + V_upper_liquid)));
    level = noEvent(max(0, (V_liquid - V0)/A));
    voidFraction = noEvent(max(0, min(1, 1 - V_liquid/V_tank)));
    liquidVolumeFraction = noEvent(max(0, min(1, V_liquid/V_tank)));
    p_surface = p_upper;
    port_top.p = p_surface;
    p_bottom = p_surface + Modelica.Constants.g_n*(
      rho_start*(V_cold/A + dheight_bottom) +
      rho_liquid*V_upper_liquid/A);
    port_bottom.p = p_bottom;
    // PBL必须与CMT交换质量。冷管段蒸汽到达PBL入口之前，冷管段水可由顶部
    // port_top进入CMT，同时冷硼水由底部port_bottom流向DVI，由此形成论文所述
    // 的重力自然循环。旧模型把顶部流量强制为零，使PBL退化成死端取压管，并在
    // CMT底部隔离阀开启时产生人为的水力冲击。

      port_top.h_outflow = noEvent(if x_abs > 1e-8 then h_vsat else h_upper);
      port_bottom.h_outflow = noEvent(
      if m_cold > 1e-6*m_cold_start then h_start
      else if x_abs > 1e-8 then h_lsat else h_upper);
    else
      // 性能A/B使用的旧版风格降阶：CMT只保留单一冷硼水库存、液柱静压、
      // 顶部PBL和底部DVI两个水力端口。删除逐步IF97 p-h/饱和态计算、
      // 顶部两相能量状态、相变平滑和分层区交换方程。
      state_upper = state_start;
      h_upper = h_start;
      p_property = p_start;
      h_property = h_start;
      h_property_domain_min = h_start;
      h_property_domain_max = h_start;
      rho_upper = rho_start;
      u_upper = u_cold;
      T_upper = T_start;
      sat = Medium.setSat_p(p_start);
      h_lsat = h_start;
      h_vsat = h_start;
      rho_liquid = rho_start;
      x_raw = 0;
      x_abs = 0;
      phaseRatio = 0;
      phaseGate = 0;
      m_cold = m_cold_start*m/m_start;
      m_upper = m - m_cold;
      V_cold = noEvent(max(0, min(V_tank - V_upper_min,
        m_cold/rho_start)));
      V_upper = V_tank - V_cold;
      m_upper = V_upper*rho_start + m_pressure_compliance;
      U = m*u_cold;
      boratedInventoryFraction_est = noEvent(max(0, min(1, m/m_start)));
      boratedInventoryHeight_est = level_start*boratedInventoryFraction_est;

      if massDynamics == Modelica.Fluid.Types.Dynamics.SteadyState then
        0 = port_top.m_flow + port_bottom.m_flow;
      else
        der(m) = port_top.m_flow + port_bottom.m_flow;
      end if;

      V_upper_liquid = V_upper;
      V_liquid = noEvent(max(0, min(V_tank, m/rho_start)));
      level = noEvent(max(0, (V_liquid - V0)/A));
      voidFraction = noEvent(max(0, min(1, 1 - V_liquid/V_tank)));
      liquidVolumeFraction = noEvent(max(0, min(1, V_liquid/V_tank)));
      p_surface = p_upper;
      port_top.p = p_surface;
      p_bottom = p_surface + rho_start*Modelica.Constants.g_n*
        (level + dheight_bottom);
      port_bottom.p = p_bottom;
      port_top.h_outflow = h_start;
      port_bottom.h_outflow = h_start;
    end if;
    port_top.Xi_outflow = X_start[1:Medium.nXi];
    port_bottom.Xi_outflow = X_start[1:Medium.nXi];
    port_top.C_outflow = zeros(Medium.nC);
    port_bottom.C_outflow = zeros(Medium.nC);

    assert(m > -0.001*m_start,
      "CMT liquid inventory has been depleted.",
      level=AssertionLevel.warning);
    assert(m_cold > -0.001*m_cold_start,
      "CMT lower cold-borated-water zone has been depleted.",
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
        Line(points={{0,-72},{0,-100}}, color={0,127,255}),
        Text(
          extent={{-48,16},{48,-30}},
          textColor={255,255,255},
          textString="CMT"),
        Text(
          extent={{-100,-112},{100,-142}},
          textColor={0,0,255},
          textString="%name")}),
      Diagram(coordinateSystem(preserveAspectRatio=false)),
      Documentation(info="<html>
<p>用于AP1000小破口事故系统级复现的降阶CMT模型。顶部端口通过PBL与冷管段
连通并传递压力、质量和能量；底部端口连接DVI注入支路，并叠加CMT液柱及
安装高度产生的静压。</p>
<p>CMT采用移动界面的两区降阶模型：下部为定温冷硼水区，顶部为接收PBL来流
并独立计算压力、焓和汽液相态的置换区。底部注入首先降低下部冷硼水质量，同时
PBL液态水扩大顶部液态置换区，因此在蒸汽进入前总液位仍保持满罐。PBL出现蒸汽
或两相来流后，顶部区空泡体积增长，总液相体积分数和差压等效液位才下降。</p>
<p>模型仍未解析扩散器射流、连续轴向温度剖面和局部蒸汽冷凝；顶部区初始体积
比例upperZoneVolumeFraction_start是需要用CMT试验或系统参考曲线做敏感性分析的
降阶参数。ADS只使用总液相体积分数，不使用冷硼水分层界面。</p>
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
    "不额外计算介质状态的线性水力阻力，可选固定静压偏置"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter Units.HydraulicResistance R
      "压降除以质量流量得到的阻力";
    parameter SI.PressureDifference dp_static=0
      "零流量时port_a.p-port_b.p，用于表示高度静压头";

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
    m_flow*R = dp - dp_static;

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
during nonlinear iterations. The optional <code>dp_static</code> represents a
fixed hydrostatic pressure offset without adding a fluid-property state.</p>
</html>"));
  end SpecifiedResistance_NoState;

  model DVI_CompliantResistance_NoState
    "无内部物性状态、带单一压力顺应性的DVI等效管段"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter Units.HydraulicResistance R
      "DVI总等效线性阻力";
    parameter SI.PressureDifference dp_static=0
      "稳态port_a.p-port_b.p中的高度静压项";
    parameter Real C_hydraulic(unit="kg/Pa")=1e-5
      "压力顺应性；避免全部隔离阀关闭时DVI压力悬空";
    parameter SI.Pressure p_start=Medium.p_default
      "DVI中点初始压力";

    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium)
      "CMT/ACC/IRWST汇合侧"
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}}),
        iconTransformation(extent={{-110,-10},{-90,10}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      "压力容器下降段侧"
      annotation (Placement(transformation(extent={{90,-10},{110,10}}),
        iconTransformation(extent={{90,-10},{110,10}})));

    SI.Pressure p(start=p_start, fixed=true)
      "不调用介质物性的DVI中点压力状态";
    SI.Mass m_compliance=C_hydraulic*(p-p_start)
      "相对于初态的等效顺应性库存变化，仅作数值/守恒诊断";

  equation
    C_hydraulic*der(p)=port_a.m_flow + port_b.m_flow;
    port_a.p - p=0.5*R*port_a.m_flow + 0.5*dp_static;
    port_b.p - p=0.5*R*port_b.m_flow - 0.5*dp_static;

    port_a.h_outflow=inStream(port_b.h_outflow);
    port_b.h_outflow=inStream(port_a.h_outflow);
    port_a.Xi_outflow=inStream(port_b.Xi_outflow);
    port_b.Xi_outflow=inStream(port_a.Xi_outflow);
    port_a.C_outflow=inStream(port_b.C_outflow);
    port_b.C_outflow=inStream(port_a.C_outflow);

    annotation (
      defaultComponentName="DVI",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Line(points={{-100,0},{-58,0}}, color={0,127,255}, thickness=1),
        Line(points={{58,0},{100,0}}, color={0,127,255}, thickness=1),
        Polygon(points={{-58,30},{0,0},{-58,-30},{-58,30}},
          lineColor={0,64,128}, fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Polygon(points={{58,30},{0,0},{58,-30},{58,30}},
          lineColor={0,64,128}, fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Ellipse(extent={{-18,74},{18,38}}, lineColor={0,127,255},
          fillColor={170,213,255}, fillPattern=FillPattern.Solid),
        Line(points={{0,38},{0,0}}, color={0,127,255}),
        Text(extent={{-100,-42},{100,-72}}, textColor={0,0,255},
          textString="%name")}),
      Diagram(coordinateSystem(preserveAspectRatio=false)));
  end DVI_CompliantResistance_NoState;

  model PZRSprayValve_NoState
    "不额外求介质状态的单向稳压器喷淋阀，避免关闭附近反向Newton试探触发IF97越界"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter SI.PressureDifference dp_nominal(min=Modelica.Constants.small);
    parameter SI.MassFlowRate m_flow_nominal(min=0);
    parameter SI.PressureDifference dp_regularization=100
      "零压差附近平方根特性的正则化压力";

    Modelica.Blocks.Interfaces.RealInput opening(min=0, max=1)
      annotation (Placement(transformation(
        extent={{-20,-20},{20,20}}, rotation=270, origin={0,100})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium)
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      annotation (Placement(transformation(extent={{90,-10},{110,10}})));

    SI.PressureDifference dp=port_a.p-port_b.p;
    SI.MassFlowRate m_flow=port_a.m_flow;
    SI.PressureDifference dp_forward;

  equation
    port_a.m_flow + port_b.m_flow = 0;
    dp_forward = noEvent(max(0, dp));
    m_flow = opening*m_flow_nominal*
      (sqrt(dp_forward + dp_regularization) - sqrt(dp_regularization))/
      (sqrt(dp_nominal + dp_regularization) - sqrt(dp_regularization));

    port_a.h_outflow = inStream(port_b.h_outflow);
    port_b.h_outflow = inStream(port_a.h_outflow);
    port_a.Xi_outflow = inStream(port_b.Xi_outflow);
    port_b.Xi_outflow = inStream(port_a.Xi_outflow);
    port_a.C_outflow = inStream(port_b.C_outflow);
    port_b.C_outflow = inStream(port_a.C_outflow);

    annotation (defaultComponentName="sprayValve",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Polygon(points={{-100,50},{100,-50},{100,50},{0,0},{-100,-50},
          {-100,50}}, lineColor={0,0,0}, fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Line(points={{0,80},{0,0}}, color={0,0,0})}));
  end PZRSprayValve_NoState;


  model CMTDischargePath_NoState
    "解析合并并联隔离阀、公共注入管阻和CV016/CV017的两端口无状态关系"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter SI.PressureDifference dp_isolation_nominal(
      min=Modelica.Constants.small)
      "每只全开隔离阀的名义压降";
    parameter SI.MassFlowRate m_flow_isolation_nominal(min=0)
      "每只并联隔离阀的名义流量";
    parameter SI.PressureDifference dp_isolation_regularization=100
      "隔离阀平方根关系的零压差正则化压力";
    parameter Real V014_leakageOpening(
      min=Modelica.Constants.small, max=1)=1e-6;
    parameter Boolean V014_fault_stuckClosed=false;
    parameter Boolean V014_fault_stuckOpen=false;
    parameter Real V014_fault_maxOpening(min=0, max=1)=1;
    parameter Real V014_fault_flowAreaFraction(min=0, max=1)=1;
    parameter Real V015_leakageOpening(
      min=Modelica.Constants.small, max=1)=1e-6;
    parameter Boolean V015_fault_stuckClosed=false;
    parameter Boolean V015_fault_stuckOpen=false;
    parameter Real V015_fault_maxOpening(min=0, max=1)=1;
    parameter Real V015_fault_flowAreaFraction(min=0, max=1)=1;
    parameter Units.HydraulicResistance R_injection
      "公共注入管阻";
    parameter Units.HydraulicResistance R_CV016
      "CV016正向线性阻力";
    parameter Units.HydraulicResistance R_CV017
      "CV017正向线性阻力";
    parameter Real downstreamResistanceMultiplier(min=1)=1
      "F3：CMT隔离阀下游等效注入路径总阻力倍率";
    parameter Boolean CV016_fault_stuckClosed=false;
    parameter Boolean CV016_fault_stuckOpen=false
      "保留独立卡开故障接口；当前上游隔离阀仍阻止整条支路反流";
    parameter Real CV016_fault_flowAreaFraction(min=0, max=1)=1;
    parameter Boolean CV017_fault_stuckClosed=false;
    parameter Boolean CV017_fault_stuckOpen=false
      "保留独立卡开故障接口；当前上游隔离阀仍阻止整条支路反流";
    parameter Real CV017_fault_flowAreaFraction(min=0, max=1)=1;

    Modelica.Blocks.Interfaces.RealInput opening(min=0, max=1)
      "保护系统给出的公共正常开度指令"
      annotation (Placement(transformation(
        extent={{-20,-20},{20,20}}, rotation=270, origin={0,100})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium)
      "CMT底部侧"
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      "DVI侧"
      annotation (Placement(transformation(extent={{90,-10},{110,10}})));

    SI.PressureDifference dp=port_a.p - port_b.p;
    SI.PressureDifference dp_forward=noEvent(max(0, dp));
    SI.MassFlowRate m_flow=port_a.m_flow
      "正值表示CMT向DVI注入";
    Real V014_opening_effective(min=0, max=1);
    Real V015_opening_effective(min=0, max=1);
    Real V014_hydraulicOpening(
      min=Modelica.Constants.small, max=1);
    Real V015_hydraulicOpening(
      min=Modelica.Constants.small, max=1);
    Real isolationDenominator;
    Real isolationFlowGain
      "并联隔离阀总流量相对于sqrt(dp)的增益";
    Real quadraticCoefficient(unit="Pa.s2/kg2")
      "解析总压降关系中的m_flow平方项系数";
    Units.HydraulicResistance linearCoefficient
      "解析总压降关系中的m_flow一次项系数";
    Units.HydraulicResistance R_check_total
      "两只止回阀按各自故障面积折算后的串联阻力";
    Units.HydraulicResistance R_downstream_base
      "正常状态下隔离阀下游注入路径总阻力";
    Units.HydraulicResistance R_downstream_effective
      "F3作用后的隔离阀下游等效总阻力";
    Boolean pathBlocked
      "任一止回阀卡关或完全堵塞时为true";

  equation
    V014_opening_effective =
      if V014_fault_stuckClosed then 0
      else if V014_fault_stuckOpen then 1
      else noEvent(min(V014_fault_maxOpening, max(0, opening)));
    V015_opening_effective =
      if V015_fault_stuckClosed then 0
      else if V015_fault_stuckOpen then 1
      else noEvent(min(V015_fault_maxOpening, max(0, opening)));
    V014_hydraulicOpening=noEvent(min(
      1,
      V014_leakageOpening +
        V014_fault_flowAreaFraction*V014_opening_effective));
    V015_hydraulicOpening=noEvent(min(
      1,
      V015_leakageOpening +
        V015_fault_flowAreaFraction*V015_opening_effective));

    isolationDenominator=
      sqrt(dp_isolation_nominal + dp_isolation_regularization) -
      sqrt(dp_isolation_regularization);
    isolationFlowGain=m_flow_isolation_nominal*
      (V014_hydraulicOpening + V015_hydraulicOpening)/
      isolationDenominator;
    quadraticCoefficient=1/(isolationFlowGain*isolationFlowGain);
    pathBlocked=CV016_fault_stuckClosed or CV017_fault_stuckClosed or
      CV016_fault_flowAreaFraction <= Modelica.Constants.small or
      CV017_fault_flowAreaFraction <= Modelica.Constants.small;
    R_check_total=
      R_CV016/max(Modelica.Constants.small, CV016_fault_flowAreaFraction) +
      R_CV017/max(Modelica.Constants.small, CV017_fault_flowAreaFraction);
    R_downstream_base=R_injection + R_check_total;
    R_downstream_effective=downstreamResistanceMultiplier*R_downstream_base;
    linearCoefficient=R_downstream_effective +
      2*sqrt(dp_isolation_regularization)/isolationFlowGain;

    // dp = quadraticCoefficient*m_flow^2 + linearCoefficient*m_flow.
    // 使用稳定的正根解析式，完全消去隔离阀、管阻和两只止回阀之间的压力。
    m_flow=noEvent(
      if pathBlocked or dp_forward <= 0 then 0
      else 2*dp_forward/
        (linearCoefficient + sqrt(
          linearCoefficient*linearCoefficient +
          4*quadraticCoefficient*dp_forward)));
    port_a.m_flow + port_b.m_flow = 0;

    port_a.h_outflow=inStream(port_b.h_outflow);
    port_b.h_outflow=inStream(port_a.h_outflow);
    port_a.Xi_outflow=inStream(port_b.Xi_outflow);
    port_b.Xi_outflow=inStream(port_a.Xi_outflow);
    port_a.C_outflow=inStream(port_b.C_outflow);
    port_b.C_outflow=inStream(port_a.C_outflow);

    annotation (defaultComponentName="CMT_OUT_Equivalent",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Line(points={{-100,0},{100,0}}, color={0,127,255}),
        Line(points={{-86,0},{-70,34},{-42,34}}, color={0,127,255}),
        Line(points={{-86,0},{-70,-34},{-42,-34}}, color={0,127,255}),
        Line(points={{-42,34},{-26,0}}, color={0,127,255}),
        Line(points={{-42,-34},{-26,0}}, color={0,127,255}),
        Ellipse(
          extent={{-74,44},{-38,24}},
          lineColor={0,0,0},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Ellipse(
          extent={{-74,-24},{-38,-44}},
          lineColor={0,0,0},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Rectangle(
          extent={{-18,20},{10,-20}},
          lineColor={0,127,255},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Polygon(
          points={{20,24},{48,0},{20,-24},{20,24}},
          lineColor={0,0,0},
          fillColor={0,0,0},
          fillPattern=FillPattern.Solid),
        Line(points={{50,26},{50,-26}}, color={0,0,0}),
        Polygon(
          points={{60,24},{88,0},{60,-24},{60,24}},
          lineColor={0,0,0},
          fillColor={0,0,0},
          fillPattern=FillPattern.Solid),
        Line(points={{90,26},{90,-26}}, color={0,0,0}),
        Text(
          extent={{-22,18},{14,-18}},
          textColor={0,0,255},
          textString="R")}),
      Documentation(info="<html>
<p>该元件在一个两端口无状态方程中保留原两只并联隔离阀、公共注入管阻、
CV016和CV017的正向水力特性。并联隔离阀平方根关系先解析反解为压降，
再与三个线性串联压降相加，最终用二次方程稳定正根直接计算总流量。</p>
<p>顶层不再实例化V014、V015、独立注入管阻、CV016和CV017。它们的名义
水力参数和独立故障参数直接作为本等效件参数保留，例如
V014_fault_stuckClosed、CV016_fault_flowAreaFraction和R_injection。
图标仍显示两只并联隔离阀、公共管阻和两只串联止回阀的原物理含义。</p>
</html>"));
  end CMTDischargePath_NoState;

  model InjectionCheckValve_NoState
    "无内部物性状态、受开度控制的安注单向阀"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter SI.PressureDifference dp_nominal(min=Modelica.Constants.small)
      "全开额定压降";
    parameter SI.MassFlowRate m_flow_nominal(min=0)
      "全开额定质量流量";
    parameter Real b(min=Modelica.Constants.small, max=1)=0.01
      "零压差附近的正则范围占额定压降的比例";
    final parameter SI.PressureDifference dp_small=b*dp_nominal;

    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium)
      "库存容器侧端口"
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      "DVI公共注入联箱侧端口"
      annotation (Placement(transformation(extent={{90,-10},{110,10}})));
    Modelica.Blocks.Interfaces.RealInput opening(min=0, max=1)
      "阀门开度指令"
      annotation (Placement(transformation(
        extent={{-20,-20},{20,20}},
        rotation=270,
        origin={0,100})));

    SI.PressureDifference dp=port_a.p-port_b.p;
    SI.MassFlowRate m_flow=port_a.m_flow;
    Real opening_effective(min=0, max=1);

  equation
    opening_effective=noEvent(min(1, max(0, opening)));
    m_flow=opening_effective*m_flow_nominal*
      Modelica.Fluid.Utilities.regRoot2(
        x=dp,
        x_small=dp_small,
        k1=1,
        k2=0,
        use_yd0=true,
        yd0=0)/
      Modelica.Fluid.Utilities.regRoot(dp_nominal, dp_small);
    port_a.m_flow + port_b.m_flow = 0;

    port_a.h_outflow = inStream(port_b.h_outflow);
    port_b.h_outflow = inStream(port_a.h_outflow);
    port_a.Xi_outflow = inStream(port_b.Xi_outflow);
    port_b.Xi_outflow = inStream(port_a.Xi_outflow);
    port_a.C_outflow = inStream(port_b.C_outflow);
    port_b.C_outflow = inStream(port_a.C_outflow);

    annotation (
      defaultComponentName="injectionCheckValve",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Polygon(
          points={{-100,50},{100,-50},{100,50},{0,0},{-100,-50},{-100,50}},
          lineColor={0,0,0},
          fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Line(points={{0,100},{0,0}}, color={0,0,127}),
        Polygon(
          points={{-82,36},{-18,0},{-82,-36},{-82,36}},
          lineColor={0,64,128},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Line(points={{-16,42},{-16,-42}}, color={0,64,128}),
        Text(
          extent={{-100,-56},{100,-92}},
          textColor={0,0,255},
          textString="%name")}),
      Documentation(info="<html>
<p>This component retains the pressure-driven, regularized check-valve
relation of <code>ValveIncompressible</code> at the nominal density, but does
not construct thermodynamic states inside a closed or near-zero-flow valve.
Inventory and thermodynamic states remain in the connected ACC or IRWST
volume. Reverse flow is blocked and the external opening command is retained.</p>
</html>"));
  end InjectionCheckValve_NoState;

  model ADSReliefValve_NoState
    "不在关闭或小开度时构造IF97端口状态的单向等效ADS泄压阀"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter SI.PressureDifference dp_nominal(min=Modelica.Constants.small)
      "名义压降";
    parameter SI.MassFlowRate m_flow_nominal(min=0)
      "全开且处于名义压降时的标定流量";
    parameter SI.PressureDifference dp_regularization=100
      "零压差附近平方根特性的正则化压力";
    parameter Boolean filteredOpening=true
      "是否在阀内保留一阶开度执行器";
    parameter SI.Time riseTime(min=Modelica.Constants.small)=5
      "一阶开度执行器时间常数";
    parameter Real leakageOpening(min=0, max=1)=0
      "关闭时的等效泄漏开度";
    parameter Boolean fault_stuckClosed=false
      "故障：ADS阀拒绝开启";
    parameter Boolean fault_stuckOpen=false
      "故障：ADS阀卡在全开位置；与拒开同时设置时拒开优先";
    parameter Real fault_maxOpening(min=0, max=1)=1
      "故障：限制阀门最大有效开度";
    parameter Real fault_flowAreaFraction(min=0, max=1)=1
      "故障：剩余流通面积比例";

    Modelica.Blocks.Interfaces.RealInput opening(min=0, max=1)
      annotation (Placement(transformation(
        extent={{-20,-20},{20,20}}, rotation=270, origin={0,100})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium)
      "RCS高压侧端口"
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      "低压接收边界端口"
      annotation (Placement(transformation(extent={{90,-10},{110,10}})));

    SI.PressureDifference dp=port_a.p-port_b.p;
    SI.PressureDifference dp_forward;
    SI.MassFlowRate m_flow=port_a.m_flow;
    Real opening_command(min=0, max=1);
    Real opening_filtered(min=0, max=1, start=0, fixed=true);
    Real opening_effective(min=0, max=1);

  equation
    opening_command =
      if fault_stuckClosed then 0
      else if fault_stuckOpen then 1
      else noEvent(min(fault_maxOpening, max(leakageOpening, opening)));
    if filteredOpening then
      der(opening_filtered)=(opening_command-opening_filtered)/riseTime;
    else
      opening_filtered=opening_command;
    end if;
    opening_effective=opening_filtered;
    dp_forward=noEvent(max(0, dp));
    m_flow=opening_effective*fault_flowAreaFraction*m_flow_nominal*
      (sqrt(dp_forward+dp_regularization)-sqrt(dp_regularization))/
      (sqrt(dp_nominal+dp_regularization)-sqrt(dp_regularization));
    port_a.m_flow+port_b.m_flow=0;

    port_a.h_outflow=inStream(port_b.h_outflow);
    port_b.h_outflow=inStream(port_a.h_outflow);
    port_a.Xi_outflow=inStream(port_b.Xi_outflow);
    port_b.Xi_outflow=inStream(port_a.Xi_outflow);
    port_a.C_outflow=inStream(port_b.C_outflow);
    port_b.C_outflow=inStream(port_a.C_outflow);

    annotation (defaultComponentName="ADSReliefValve",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Polygon(points={{-100,50},{100,-50},{100,50},{0,0},{-100,-50},
          {-100,50}}, lineColor={0,0,0}, fillColor={255,255,255},
          fillPattern=FillPattern.Solid),
        Line(points={{0,80},{0,0}}, color={0,0,0})}));
  end ADSReliefValve_NoState;

  model PZRSurgeLiquidPath_NoState
    "稳压器接近排空时平滑停止液体外排、但始终允许一回路向稳压器回灌的无状态浪涌通道"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter Units.HydraulicResistance R_linear
      "零流量附近的线性正则阻力";
    parameter Real K_quadratic(unit="Pa.s2/kg2")
      "双向二次摩阻系数";
    parameter SI.MassFlowRate m_flow_regularization=1
      "二次摩阻绝对值函数的平滑流量尺度";
    parameter SI.PressureDifference dp_static=0
      "port_a到port_b方向的固定静压偏置";
    parameter SI.Volume V_transition=2
      "从纯液体外排平滑过渡到汽相连通的低液位体积范围";

    input SI.Volume liquidVolume
      "稳压器当前液体体积";
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium)
      "热管段侧端口"
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}}),
        iconTransformation(extent={{-110,-10},{-90,10}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      "稳压器底部端口"
      annotation (Placement(transformation(extent={{90,-10},{110,10}}),
        iconTransformation(extent={{90,-10},{110,10}})));

    SI.PressureDifference dp=port_a.p - port_b.p;
    SI.MassFlowRate m_flow=port_a.m_flow
      "正值为热管段流向稳压器，负值为稳压器流向热管段";
    SI.MassFlowRate m_flow_unlimited
      "不考虑液体库存时的候选流量";
    Real liquidGate(min=0, max=1)
      "液体外排门控：1为液体充足，0为稳压器液相已排空";
    Real levelRatio(min=0, max=1);

  equation
    levelRatio = noEvent(max(0, min(1, liquidVolume/V_transition)));
    liquidGate = levelRatio*levelRatio*(3 - 2*levelRatio);
    R_linear*m_flow_unlimited+
      K_quadratic*m_flow_unlimited*
        sqrt(m_flow_unlimited*m_flow_unlimited+
          m_flow_regularization*m_flow_regularization)=
      dp-dp_static;
    m_flow = noEvent(if m_flow_unlimited >= 0 then
        m_flow_unlimited
      else
        liquidGate*m_flow_unlimited);
    port_a.m_flow + port_b.m_flow = 0;

    port_a.h_outflow = inStream(port_b.h_outflow);
    port_b.h_outflow = inStream(port_a.h_outflow);
    port_a.Xi_outflow = inStream(port_b.Xi_outflow);
    port_b.Xi_outflow = inStream(port_a.Xi_outflow);
    port_a.C_outflow = inStream(port_b.C_outflow);
    port_b.C_outflow = inStream(port_a.C_outflow);

    annotation (
      defaultComponentName="PZR_surgeEquivalent",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Line(
          points={{-100,0},{-66,0}},
          color={0,127,255},
          thickness=1),
        Line(
          points={{66,0},{100,0}},
          color={0,127,255},
          thickness=1),
        Line(
          points={{-66,0},{-54,0},{-44,24},{-28,-24},{-12,24},{4,-24},
              {20,24},{36,-24},{48,0},{66,0}},
          color={0,127,255},
          thickness=1),
        Polygon(
          points={{-82,8},{-66,0},{-82,-8},{-82,8}},
          lineColor={0,127,255},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Polygon(
          points={{82,8},{66,0},{82,-8},{82,8}},
          lineColor={0,127,255},
          fillColor={0,127,255},
          fillPattern=FillPattern.Solid),
        Line(
          points={{26,-38},{26,-76}},
          color={127,0,255},
          thickness=0.5),
        Polygon(
          points={{26,-38},{20,-50},{32,-50},{26,-38}},
          lineColor={127,0,255},
          fillColor={127,0,255},
          fillPattern=FillPattern.Solid),
        Text(
          extent={{30,-40},{96,-70}},
          textColor={127,0,255},
          textString="dp_static"),
        Text(
          extent={{-94,-42},{18,-70}},
          textColor={0,0,127},
          textString="R*m + K*m|m|"),
        Text(
          extent={{-96,88},{104,62}},
          textColor={0,0,255},
          textString="%name")}),
      Diagram(coordinateSystem(preserveAspectRatio=false)));
  end PZRSurgeLiquidPath_NoState;

  model PZRSurgeVaporPath_NoState
    "稳压器液相排空后表示18英寸浪涌管汽相连通的无状态等效通道"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter Units.HydraulicResistance R
      "汽相压力均衡等效阻力；当前为未校准的数值稳定工程初值";
    parameter SI.Volume V_transition=2
      "与液体浪涌通道相同的相态过渡体积范围";

    input SI.Volume liquidVolume
      "稳压器当前液体体积";
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium)
      "热管段侧端口";
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      "稳压器汽相侧端口";

    SI.PressureDifference dp=port_a.p - port_b.p;
    SI.MassFlowRate m_flow=port_a.m_flow
      "正值为热管段流向稳压器，负值为稳压器汽相流向热管段";
    Real vaporGate(min=0, max=1)
      "汽相连通门控：0为液体充足，1为稳压器液相已排空";
    Real levelRatio(min=0, max=1);

  equation
    levelRatio = noEvent(max(0, min(1, liquidVolume/V_transition)));
    vaporGate = 1 - levelRatio*levelRatio*(3 - 2*levelRatio);
    m_flow = vaporGate*dp/R;
    port_a.m_flow + port_b.m_flow = 0;

    port_a.h_outflow = inStream(port_b.h_outflow);
    port_b.h_outflow = inStream(port_a.h_outflow);
    port_a.Xi_outflow = inStream(port_b.Xi_outflow);
    port_b.Xi_outflow = inStream(port_a.Xi_outflow);
    port_a.C_outflow = inStream(port_b.C_outflow);
    port_b.C_outflow = inStream(port_a.C_outflow);
  end PZRSurgeVaporPath_NoState;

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

  model SGShellHeatTransfer_Bounded
    "使用额定换热系数剖面的稳健 SG 二次侧换热模型"
    import Modelica.Units.SI;

    extends
      TRANSFORM.Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.PartialHeatTransfer_setQ_flows;

    parameter SI.CoefficientOfHeatTransfer alpha_profile[nHT]=
      fill(1.856e4, nHT)
      "原两相关联在额定稳态下得到的轴向换热系数剖面";
    parameter SI.CoefficientOfHeatTransfer alpha_floor=500
      "防止用户给定非正换热系数的下限";

  equation
    // 壳侧质量、能量和动量状态仍由 U_tube.shell 求解；这里仅替换换热闭合关系。
    // 不调用饱和压力、黏度、导热率或 Chen 沸腾关联，避免两相前沿在
    // Newton 临时试探状态下把物性函数带出 IF97 定义域。
    m_flows = zeros(nHT);
    Res = zeros(nHT);
    Prs = zeros(nHT);
    for i in 1:nHT loop
      for j in 1:nSurfaces loop
        alphas[i, j] = max(alpha_floor, alpha_profile[i]);
        Nus[i, j] = 0;
      end for;
    end for;

    annotation (Documentation(info="<html>
<p>This AP1000-specific shell-side closure preserves the distributed shell
fluid, drum, downcomer and natural-circulation balances. It replaces only the
local Chen/Dittus-Boelter heat-transfer property calls with the coefficient
profile calculated by the former correlation at the accepted nominal state.</p>
<p>The approximation removes phase-front calls to saturation pressure,
viscosity and thermal conductivity during Newton trial iterations. It therefore
does not model transient dryout enhancement or deterioration explicitly.</p>
</html>"));
  end SGShellHeatTransfer_Bounded;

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

  model RCP_CoastdownControl
    "S 信号延迟触发的 AP1000 主泵非线性惰转控制器"
    import Modelica.Units.SI;
    import Modelica.Units.NonSI;

    parameter NonSI.AngularVelocity_rpm N_nominal=1800
      "额定转速；AP1000 公开设计值";
    parameter SI.Time tripDelay=7.3
      "S 信号至主泵开始惰转的延迟；肖玲论文事故逻辑";
    parameter SI.Time T_coast=5.6
      "双曲线惰转时间常数；按厂家归一化流量图像读取范围给出的首轮标定值";
    parameter Real coastExponent(min=0.5, max=2)=1
      "广义双曲线形状指数；1保持原双曲线，候选拟合值为1.136";
    input Boolean S_signal "保护与安全监测系统 S 信号";
    Modelica.Blocks.Interfaces.RealOutput N_command(unit="rev/min")
      "主泵转速指令";
    output Real nRel(min=0, max=1) "归一化转速 N/N_nominal";
    output Boolean trip "达到延迟时间、正在惰转";
    output SI.Time tTrip "主泵开始惰转的绝对时刻；未触发时为 -1";
    output SI.Time tau "从主泵开始惰转起计时";

  protected
    discrete SI.Time t_S(start=-1, fixed=true) "首次 S 信号时刻";
  equation
    when edge(S_signal) then
      t_S = time;
    end when;
    tTrip = if S_signal then t_S + tripDelay else -1;
    trip = S_signal and time >= tTrip;
    tau = if trip then time - tTrip else 0;
    nRel = if trip then 1/(1 + (tau/T_coast)^coastExponent) else 1;
    N_command = N_nominal*nRel;
    annotation (Documentation(info="<html><p>第一版采用可调双曲线转速函数。金高俊论文图 1 为归一化流量而非转速，故 T_coast=5.6 s 仅是图像读取范围对应的初始标定值，后续必须通过完整一回路计算得到 Q/Q0 后再校准。</p></html>"));
  end RCP_CoastdownControl;

  model RCP_Coastdown
    "带外部转速和停泵被动流阻的 AP1000 两泵并联等效泵组"
    import Modelica.Units.SI;
    import Modelica.Units.NonSI;
    replaceable package Medium = Modelica.Media.Interfaces.PartialMedium
      annotation (choicesAllMatching=true);

    parameter Integer nParallel(min=1)=2
      "等效泵组内并联的实际主泵台数";
    parameter NonSI.AngularVelocity_rpm N_nominal=1800 "单泵额定转速";
    parameter SI.MassFlowRate m_flow_single_nominal=3792.5332
      "单台主泵额定质量流量";
    parameter SI.PressureDifference dp_net_nominal=5.34697e5
      "原理想流量源稳态结果反算的泵组净压升";
    parameter SI.PressureDifference dp_loss_nominal=5e4
      "额定流量下停泵仍保留的单向被动压降初值";
    parameter SI.Pressure p_in_nominal=15.156344e6 "泵入口额定绝对压力";
    parameter SI.Temperature T_in_nominal=554.355 "泵入口额定温度";
    parameter SI.Volume V_single=0.1
      "单台等效泵的内部流体容积";
    parameter Boolean use_prescribed_flow=false
      "性能A/B：用无内部库存的规定流量泵替代水力泵和被动阻力";
    final parameter SI.MassFlowRate m_flow_group_nominal=
      nParallel*m_flow_single_nominal "泵组额定总流量";
    final parameter SI.PressureDifference dp_active_nominal=
      dp_net_nominal + dp_loss_nominal "额定工作点主动压升";
    final parameter SI.SpecificEnthalpy h_in_nominal=
      Medium.specificEnthalpy(Medium.setState_pT(
        p_in_nominal,T_in_nominal));

    Modelica.Fluid.Interfaces.FluidPort_a port_a(redeclare package Medium=Medium)
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}})));
    Modelica.Fluid.Interfaces.FluidPort_b port_b(redeclare package Medium=Medium)
      annotation (Placement(transformation(extent={{90,-10},{110,10}})));
    Modelica.Blocks.Interfaces.RealInput N_command(unit="rev/min")
      "外部转速指令" annotation (Placement(
        transformation(
          extent={{-10,-10},{10,10}},
          rotation=270,
          origin={-60,80}),
        iconTransformation(
          extent={{-10,-10},{10,10}},
           rotation=270,
           origin={0,70})));

    TRANSFORM.Fluid.Machines.Pump hydraulicPump(
      redeclare package Medium = Medium,
      controlType="RPM",
      use_port=true,
      nParallel=nParallel,
      N_nominal=N_nominal,
      m_flow_nominal=m_flow_single_nominal,
      dp_nominal=dp_active_nominal,
      V=nParallel*V_single,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      massDynamics=Modelica.Fluid.Types.Dynamics.DynamicFreeInitial,
      checkValve=false,
      exposeState_a=false,
      exposeState_b=false,
      p_a_start=p_in_nominal,
      p_b_start=p_in_nominal + dp_active_nominal,
      T_start=T_in_nominal,
      m_flow_start=m_flow_group_nominal,
      redeclare model EfficiencyChar =
          TRANSFORM.Fluid.ClosureRelations.PumpCharacteristics.Models.Efficiency.Constant
          (eta_constant=1.0)) if not use_prescribed_flow
      "随外部转速变化的两台并联等效主动泵";
    TRANSFORM.Fluid.FittingsAndResistances.NominalLoss passiveLoss(
      redeclare package Medium = Medium,
      from_dp=true,
      dp_nominal=dp_loss_nominal,
      m_flow_nominal=m_flow_group_nominal,
      p_nominal=p_in_nominal + dp_active_nominal,
      T_nominal=T_in_nominal) if not use_prescribed_flow
      "主泵惰转和停泵后仍保留的被动水力阻力";

    TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow prescribedFlowPump(
      redeclare package Medium=Medium,
      use_input=true,
      allowFlowReversal=false,
      port_a(
        p(start=p_in_nominal, nominal=p_in_nominal),
        m_flow(start=m_flow_group_nominal),
        h_outflow(start=h_in_nominal)),
      port_b(
        p(start=p_in_nominal + dp_net_nominal, nominal=p_in_nominal),
        m_flow(start=-m_flow_group_nominal),
        h_outflow(start=h_in_nominal))) if use_prescribed_flow
      "A/B诊断用无内部库存规定流量泵";
  //   Modelica.Blocks.Sources.RealExpression prescribedFlowCommand(
  //     y=m_flow_group_nominal*N_command/N_nominal) if use_prescribed_flow
  //     "将惰转曲线换算为泵组规定质量流量";
    Modelica.Blocks.Sources.RealExpression prescribedFlowCommand(y=
          m_flow_group_nominal*max(0.15, N_command/N_nominal))
      if use_prescribed_flow
      "按惰转曲线规定泵组质量流量，最低保持15%额定流量";

    NonSI.AngularVelocity_rpm RCP_N_rpm=N_command;
    Real RCP_nRel=RCP_N_rpm/N_nominal;
    Boolean RCP_trip=RCP_nRel < 1 - 1e-8;
    SI.MassFlowRate RCP_m_flow=port_a.m_flow
      "泵组总质量流量";
    Real RCP_qRel=RCP_m_flow/m_flow_group_nominal;
    SI.Pressure RCP_p_in=port_a.p;
    SI.Pressure RCP_p_out=port_b.p;
    SI.PressureDifference RCP_dp=RCP_p_out - RCP_p_in;
    SI.PressureDifference RCP_dp_active=
      RCP_dp + RCP_dp_loss
      "库泵模型计算的主动压升";
    SI.PressureDifference RCP_dp_loss=if use_prescribed_flow then 0 else
      dp_loss_nominal*RCP_qRel*abs(RCP_qRel)
      "泵后被动压降";
    final parameter SI.Density RCP_rho_nominal=Medium.density(
      Medium.setState_pT(p_in_nominal,T_in_nominal));
    SI.Height RCP_head=RCP_dp_active/
      (RCP_rho_nominal*Modelica.Constants.g_n);

  equation
    if use_prescribed_flow then
      connect(port_a, prescribedFlowPump.port_a);
      connect(prescribedFlowPump.port_b, port_b);
      connect(prescribedFlowCommand.y, prescribedFlowPump.in_m_flow);
    else
      connect(N_command, hydraulicPump.inputSignal);
      connect(port_a, hydraulicPump.port_a);
      connect(hydraulicPump.port_b, passiveLoss.port_a);
      connect(passiveLoss.port_b, port_b);
    end if;
    annotation (
      Icon(coordinateSystem(preserveAspectRatio=true, extent={{-100,-100},{100,100}}), graphics={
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
        Text(
          extent={{-100,-64},{100,-88}},
          lineColor={0,0,127},
          textString="%name"),
        Text(
          extent={{-42,98},{42,74}},
          lineColor={0,0,127},
          textString="N")}),
      Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{100,100}}), graphics={
        Text(extent={{-94,-46},{90,-66}},                                                        lineColor={0,0,127},
            textString="两台并联等效泵 + 停泵被动流阻")}),
      Documentation(info="<html>
<p>Each instance represents two identical parallel reactor coolant pumps in
one loop. The TRANSFORM pump retains its internal fluid inventory and hydraulic
similarity characteristic. A nominal loss is connected in series to represent
the passive pump-flow-path resistance after coastdown.</p>
<p>Reverse flow remains enabled. The active nominal pressure rise is the former
calibrated net loop rise plus the series passive loss.</p>
</html>"));
  end RCP_Coastdown;

  model RCP_PrescribedCoastdownFlow
    "按既有惰转曲线直接规定流量的 AP1000 两泵并联等效泵组"
    import Modelica.Units.SI;
    import Modelica.Units.NonSI;
    replaceable package Medium = Modelica.Media.Interfaces.PartialMedium
      annotation (choicesAllMatching=true);

    parameter Integer nParallel(min=1)=2
      "等效泵组内并联的实际主泵台数";
    parameter NonSI.AngularVelocity_rpm N_nominal=1800
      "控制接口的额定转速标度；仅用于把N_command换算为归一化流量";
    parameter SI.MassFlowRate m_flow_single_nominal=3792.5332
      "单台主泵额定质量流量";
    parameter SI.PressureDifference dp_net_nominal=5.34697e5
      "仅用于规定流量泵出口压力初始猜测的额定净压升";
    parameter SI.Pressure p_in_nominal=15.156344e6
      "额定入口压力；仅用于诊断密度和扬程";
    parameter SI.Temperature T_in_nominal=554.355
      "额定入口温度；仅用于诊断密度和扬程";
    final parameter SI.MassFlowRate m_flow_group_nominal=
      nParallel*m_flow_single_nominal
      "泵组额定总质量流量";
    final parameter SI.Density RCP_rho_nominal=Medium.density(
      Medium.setState_pT(p_in_nominal,T_in_nominal))
      "额定入口状态密度；只用于把所需压升换算为扬程";
    final parameter SI.SpecificEnthalpy h_in_nominal=
      Medium.specificEnthalpy(Medium.setState_pT(
        p_in_nominal,T_in_nominal))
      "额定入口比焓；用于两端流股初始猜测";

    Modelica.Fluid.Interfaces.FluidPort_a port_a(
      redeclare package Medium=Medium,
      p(start=p_in_nominal, nominal=p_in_nominal),
      m_flow(start=m_flow_group_nominal),
      h_outflow(start=h_in_nominal))
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}})));
    Modelica.Fluid.Interfaces.FluidPort_b port_b(
      redeclare package Medium=Medium,
        p(start=p_in_nominal + dp_net_nominal,
          nominal=p_in_nominal),
      m_flow(start=-m_flow_group_nominal),
      h_outflow(start=h_in_nominal))
      annotation (Placement(transformation(extent={{90,-10},{110,10}})));
    Modelica.Blocks.Interfaces.RealInput N_command(unit="rev/min")
      "兼容原RCP接口；N_command/N_nominal在本组件中直接作为流量份额"
      annotation (Placement(
        transformation(
          extent={{-10,-10},{10,10}},
          rotation=270,
          origin={-60,80}),
        iconTransformation(
          extent={{-10,-10},{10,10}},
          rotation=270,
          origin={0,70})));

    TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow prescribedFlowPump(
      redeclare package Medium=Medium,
      use_input=true,
      allowFlowReversal=false,
      port_a(
        p(start=p_in_nominal, nominal=p_in_nominal),
        m_flow(start=m_flow_group_nominal),
        h_outflow(start=h_in_nominal)),
      port_b(
        p(start=p_in_nominal + dp_net_nominal,
          nominal=p_in_nominal),
        m_flow(start=-m_flow_group_nominal),
        h_outflow(start=h_in_nominal)))
      "无内部流体库存、无泵特性方程的理想泵组总流量源";
    NonSI.AngularVelocity_rpm RCP_N_rpm=N_command
      "保留原结果变量名；当前仅是输入曲线的转速标度";
    Real RCP_nRel=N_command/N_nominal
      "原控制器归一化曲线，直接作为规定流量份额";
    Boolean RCP_trip=RCP_nRel < 1 - 1e-8;
    Real RCP_qRel_command=RCP_nRel
      "A/B实验规定流量份额；不增加限幅、平台或其他分段点";
    SI.MassFlowRate m_flow_command=
      m_flow_group_nominal*RCP_qRel_command
      "输入给库组件的泵组总规定流量";
    SI.MassFlowRate RCP_m_flow=port_a.m_flow
      "泵组总质量流量";
    Real RCP_qRel=RCP_m_flow/m_flow_group_nominal
      "泵组归一化质量流量";
    SI.Pressure RCP_p_in=port_a.p;
    SI.Pressure RCP_p_out=port_b.p;
    SI.PressureDifference RCP_dp=RCP_p_out - RCP_p_in
      "为维持规定流量而由理想流量源承担的净压升";
    SI.PressureDifference RCP_dp_active=RCP_dp
      "兼容原诊断变量；规定流量模式下等于泵组净压升";
    SI.PressureDifference RCP_dp_loss=0
      "规定流量组件内部不再设置独立被动阻力";
    SI.Height RCP_head=RCP_dp/(RCP_rho_nominal*Modelica.Constants.g_n)
      "按额定密度换算的等效扬程，仅供诊断";

  equation
    prescribedFlowPump.in_m_flow = m_flow_command;
    connect(port_a, prescribedFlowPump.port_a);
    connect(prescribedFlowPump.port_b, port_b);

    annotation (
      Icon(coordinateSystem(preserveAspectRatio=true, extent={{-100,-100},{100,100}}), graphics={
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
          fillColor={85,170,255},
          fillPattern=FillPattern.Sphere),
        Polygon(
          points={{-20,20},{-20,-22},{30,0},{-20,20}},
          lineColor={0,0,0},
          pattern=LinePattern.None,
          fillPattern=FillPattern.HorizontalCylinder,
          fillColor={255,255,255}),
        Text(
          extent={{-100,-64},{100,-88}},
          lineColor={0,0,127},
          textString="%name"),
        Text(
          extent={{-68,96},{68,72}},
          lineColor={0,0,127},
          textString="m_flow")}),
      Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{100,100}})),
      Documentation(info="<html>
<p>This diagnostic RCP model directly prescribes the pump-group mass flow as
<code>nParallel*m_flow_single_nominal*N_command/N_nominal</code>. It introduces
no additional clipping, residual-flow floor or piecewise transition.</p>
<p>The prescribed-flow pump has no internal fluid inventory. Primary-side
pipes, plenums, pressurizer, core, steam generators, break and
safety-injection inventories remain dynamic. Only the pump-head/closed-loop-flow
feedback is removed.</p>
<p>The original <code>RCP_Coastdown</code> model is retained unchanged and can be
restored by changing the two plant instance types back to that class.</p>
</html>"));
  end RCP_PrescribedCoastdownFlow;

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
    final parameter SI.DynamicViscosity mu_PHTS_cold_nominal=
      Medium_PHTS.dynamicViscosity(Medium_PHTS.setState_pT(
        data.p_nominal,
        data.T_core_inlet_nominal))
      "额定冷管温压下的一回路名义黏度";
    final parameter SI.DynamicViscosity mu_PHTS_hot_nominal=
      Medium_PHTS.dynamicViscosity(Medium_PHTS.setState_pT(
        data.p_nominal,
        data.T_core_outlet_nominal))
      "额定热管温压下的一回路名义黏度";
    final parameter SI.DynamicViscosity mu_PHTS_mean_nominal=
      Medium_PHTS.dynamicViscosity(Medium_PHTS.setState_pT(
        data.p_nominal,
        0.5*(data.T_core_inlet_nominal + data.T_core_outlet_nominal)))
      "额定冷热管平均温度下的一回路名义黏度";

    parameter Real breakLargeWeight(min=0, max=1)=max(0, min(1,
        (data.D_break - 0.1016)/(0.1524 - 0.1016)))
      "6 inch 及以上破口工况权重F";
    //==========================引入 ANS-1971 +20% 衰变热模型========================

    parameter SI.Time t_decay_switch=2
      "停堆后从 TRACE 衰变热切换到 ANS 衰变热的过渡时间";

    Modelica.Blocks.Sources.RealExpression t_after_trip_ANS(y=if CS.tripSignal
           then max(0, time - CS.t_trip_actual) else 0)
      "ANS-1971 衰变热表使用的停堆后时间";

    Modelica.Blocks.Tables.CombiTable1Ds ANS1971_plus20_table(
      tableOnFile=true,
      tableName="ANS1971plus20",
      fileName=Modelica.Utilities.Files.loadResource(
        "modelica://TRANSFORM/Resources/Data/AP1000/ANS1971_decay_heat_plus20.txt"),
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
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_mean_nominal),
      specifyPower=false,
      kineticDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      precursorDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      decayheatDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      fissionProductDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      exposeState_b=false,
      useInnerPortProperties=true,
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
      Q_nominal=data.Q_total_th,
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
          extent={{-11,-10},{11,10}},
          rotation=90,
          origin={-136,-137})));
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
          origin={-136,-90})));
    Fluid.Pipes.GenericPipe_MultiTransferSurface
                            DownComer(
      redeclare package Medium = Medium_PHTS,
      energyDynamics=system.energyDynamics,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_cold_nominal),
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
          origin={-95,-179})));
    Fluid.FittingsAndResistances.TeeJunctionVolume
                                              PressurizerHeader(
      redeclare package Medium = Medium_PHTS,
      V=1,
      p_start(displayUnit="Pa") = data.p_PZR_surge_header_start,
      T_start(displayUnit="K") = data.T_core_outlet_nominal)
      annotation (Placement(transformation(extent={{-58,-6},{-50,2}})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreOutlet(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_core_nominal)
      annotation (Placement(transformation(
          origin={-136,-116.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=90)));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreInlet(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_core_nominal)
      annotation (Placement(transformation(
          extent={{-5.5,-5},{5.5,5}},
          rotation=90,
          origin={-136,-158.5})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_toHeader(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=180,
          origin={-72,-2})));
    // 稳压器喷淋系统保留物理占位，但在 SBLOCA 调试中强制关闭。
    // 关闭阀阻止喷淋源参与后期非线性
    // 压力/焓迭代，同时在图中保留清晰的喷淋系统占位。
    inner Fluid.System   system(
      m_flow_start=4712,
      p_start(displayUnit="MPa") = data.p_nominal,
      energyDynamics=Modelica.Fluid.Types.Dynamics.DynamicFreeInitial,
      T_start=565.15)
      annotation (Placement(transformation(extent={{114,114},{134,134}})));
    inner TRANSFORM.Fluid.SystemTF systemTF
      "TRANSFORM 流体组件的全局数值设置"
      annotation (Placement(transformation(extent={{162,114},{182,134}})));
    Fluid.Sensors.Temperature          T_Core_Inlet(redeclare package Medium =
          Modelica.Media.Water.StandardWater)
      annotation (Placement(transformation(extent={{-140,-210},{-148,-218}})));
    Fluid.Sensors.Temperature          T_Core_Outlet(redeclare package Medium =
          Modelica.Media.Water.StandardWater)
      annotation (Placement(transformation(extent={{-140,-84},{-148,-76}})));
    BaseClasses.RealExpression_NoName RCS_pressurizer(
      y=pressurizer.reliefPort.p)
      "稳压器顶部汽相压力；用于低压停堆与 S 信号，避免浪涌口液柱静压偏差"
      annotation (Placement(transformation(extent={{-116,120},{-86,140}})));
    BaseClasses.RealExpression_NoName SG_drum_level_1(
      y=steamGenerator.drum.level)
      "SG 1 汽包液位"
      annotation (Placement(transformation(extent={{-116,96},{-86,116}})));
    BaseClasses.RealExpression_NoName SG_drum_level_2(
      y=steamGenerator1.drum.level)
      "SG 2 汽包液位"
      annotation (Placement(transformation(extent={{-234,122},{-196,144}})));
    BaseClasses.RealExpression_NoName SG_pressure_1(
      y=steamGenerator.drum.medium_vapor.p)
      "SG 1 汽包蒸汽压力";
    BaseClasses.RealExpression_NoName SG_pressure_2(
      y=steamGenerator1.drum.medium_vapor.p)
      "SG 2 汽包蒸汽压力";
    BaseClasses.RealExpression_NoName SG_steam_flow_1(
      y=noEvent(max(0, -steamGenerator.steamPort.m_flow)))
      "SG 1 流向主蒸汽母管的蒸汽流量";
    BaseClasses.RealExpression_NoName SG_steam_flow_2(
      y=noEvent(max(0, -steamGenerator1.steamPort.m_flow)))
      "SG 2 流向主蒸汽母管的蒸汽流量";
    BaseClasses.RealExpression_NoName SG_primary_heat_1(
      y=noEvent(max(0, steamGenerator.port_a.m_flow*(
        actualStream(steamGenerator.port_a.h_outflow) -
        actualStream(steamGenerator.port_b.h_outflow)))))
      "SG 1 一次侧实际焓降所给出的传热功率";
    BaseClasses.RealExpression_NoName SG_primary_heat_2(
      y=noEvent(max(0, steamGenerator1.port_a.m_flow*(
        actualStream(steamGenerator1.port_a.h_outflow) -
        actualStream(steamGenerator1.port_b.h_outflow)))))
      "SG 2 一次侧实际焓降所给出的传热功率";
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
          origin={-136,-198})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_fromHeader(
        redeclare package Medium = Medium_PHTS,
      showName=false,                           R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=180,
          origin={-40,-2})));

    Blocks.RealExpression CR_reactivity
      annotation (Placement(transformation(extent={{78,106},{104,124}})));
    BaseClasses.RealExpression_NoName Q_total(y=coreSubchannel.kinetics.Q_total)
      "堆芯总热功率"
      annotation (Placement(transformation(extent={{-116,108},{-86,128}})));
    // 右侧完整冷管段；与破口冷管段分别由一台显式主泵驱动。
    // 为了结果文件兼容性，保留历史组件名 "coldleg"。
    Fluid.Pipes.GenericPipe_MultiTransferSurface coldleg(
      nParallel=1,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_single_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_cold_nominal),
      exposeState_b=true,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2))
      annotation (Placement(transformation(
          extent={{10,10},{-10,-10}},
          rotation=0,
          origin={40,-218})));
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
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_cold_nominal),
      exposeState_b=true,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2))
      annotation (Placement(transformation(
          extent={{10,10},{-10,-10}},
          rotation=0,
          origin={42,-242})));
    Fluid.Pipes.GenericPipe_MultiTransferSurface hotLeg(
      nParallel=data.nParallel_hotleg/2,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_nominal/2,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_hot_nominal),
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
          origin={-11,-3})));

    PRHR_HeatSink PRHR(
      nV=hotLeg.geometry.nV,
      UA=data.UA_PRHR,
      T_sink=data.T_IRWST_start)
      "一阶段等效 PRHR 余热排出"
      annotation (Placement(transformation(extent={{7.33339,-10},{-14.6666,10}},
        origin={-180.667,50})));
    Fluid.FittingsAndResistances.MultiPort coldLegMerge(
      redeclare package Medium = Medium_PHTS,
      nPorts_b=2)
      "无内部物性状态的破口侧两根冷管段汇合点"  annotation (Placement(transformation(
      extent={{-3,7},{3,-7}},
      rotation=0,
      origin={13,-229})));
    Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegBroken(
        redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      "单根破口冷管段的流量平衡阻力"
      annotation (Placement(transformation(
          origin={76,-242},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegIntact(
        redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      "右侧完整冷管段的流量平衡阻力"
      annotation (Placement(transformation(
          origin={76,-218},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.SpecifiedResistance res_hotLeg(redeclare
        package Medium =
                 Medium_PHTS,
      showName=false,         R=1*p_units/data.m_flow_nominal) annotation (
        Placement(transformation(
          origin={12,-4},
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
      p_start=data.p_CMT_top_start,
      level_start=data.length_CMT,
      T_start=data.T_CMT_start,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      use_fixed_h=true,
      dheight_bottom=data.dheight_CMT_to_DVI)
      annotation (Placement(transformation(
          extent={{-13,-11},{13,11}},
          rotation=0,
          origin={-29,-99})));
    SpecifiedResistance_NoState CMT_PBL(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_PBL,
      dp_static=data.dp_CMT_PBL_static)
      "从冷管段到CMT入口扩散器的无状态双向等效压力平衡管"
      annotation (Placement(transformation(
          extent={{-9,-9},{9,9}},
          rotation=90,
          origin={55,-165})));
    SpecifiedResistance_NoState CMT_InletDiffuser(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_inlet_diffuser)
      "Hydraulic placeholder for the CMT inlet diffuser; DCD gives minimum flow area"
      annotation (Placement(transformation(
          extent={{4,-4},{-4,4}},
          rotation=90,
          origin={-28,-80})));
    BaseClasses.RealExpression_NoName CMT_Level(
      y=noEvent(min(CMT.level, CMT1.level)))
      "保守CMT真实液相高度信号；对应差压液位仪表的降阶表示"
      annotation (Placement(transformation(extent={{-188,124},{-158,144}})));
    BaseClasses.RealExpression_NoName CMT_MassFraction(
      y=noEvent(min(CMT.liquidVolumeFraction, CMT1.liquidVolumeFraction)))
      "ADS使用的保守CMT液相体积分数；任一CMT到达液位阈值均可触发"
      annotation (Placement(transformation(extent={{-188,114},{-158,134}})));
    BaseClasses.RealExpression_NoName ACC_MassFraction(
      y=noEvent(min(ACC.massFraction, ACC1.massFraction)))
      "Conservative accumulator inventory signal; either draining accumulator can trigger"
      annotation (Placement(transformation(extent={{-188,104},{-158,124}})));

    CMTDischargePath_NoState CMT_OUT_Equivalent(
      redeclare package Medium = Medium_PHTS,
      dp_isolation_nominal=data.dp_CMT_nominal,
      m_flow_isolation_nominal=data.m_flow_CMT_isolationValve_nominal,
      R_injection=data.R_CMT_injection,
      R_CV016=data.R_CMT_check,
      R_CV017=data.R_CMT_check)
      "左列CMT出口两端口无状态等效水力路径；无内部FluidPort压力"
      annotation (Placement(transformation(
          extent={{-18,-12.5},{18,12.5}},
          rotation=-90,
          origin={-29.5,-148})));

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
          origin={-7,-100})));

    InjectionCheckValve_NoState ACC_Valve(
      redeclare package Medium = Medium_PHTS,
      dp_nominal=data.dp_ACC_nominal,
      m_flow_nominal=data.m_flow_ACC_nominal)
      annotation (Placement(transformation(
          extent={{-7,-7},{7,7}},
          rotation=-90,
          origin={-7,-153})));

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
          origin={17,-103})));

    InjectionCheckValve_NoState IRWST_Valve(
      redeclare package Medium = Medium_PHTS,
      dp_nominal=data.dp_IRWST_nominal,
      m_flow_nominal=data.m_flow_IRWST_nominal)
      "Equivalent IRWST isolation and check-valve injection path"
      annotation (Placement(transformation(
          extent={{-7,-7},{7,7}},
          rotation=-90,
          origin={17,-153})));

  //=============================ADS4==================================
    ADSReliefValve_NoState ADS4_Valve(
      redeclare package Medium = Medium_PHTS,
      dp_nominal=data.dp_ADS4_nominal,
      m_flow_nominal=data.m_flow_ADS4_nominal,
      filteredOpening=true,
      riseTime=data.ADS4_riseTime,
      leakageOpening=data.ADS4_leakageOpening) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={-26,48})));

    Modelica.Fluid.Sources.Boundary_pT containment_ADS_sink(
      redeclare package Medium = Medium_PHTS,
      p=101325,
      T=data.T_CMT_start,
      nPorts=1)
      annotation (Placement(transformation(
          extent={{6,-6},{-6,6}},
          rotation=90,
          origin={-26,80})));

    // CMT  actuatorBus.CMT_INJ_opening PBL
    Fluid.FittingsAndResistances.SpecifiedResistance res_downcomer(redeclare
        package Medium = Medium_PHTS,
      showName=false,                 R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          origin={-58,-229},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.Sensors.MassFlowRate FW_massFlowRate(
      redeclare package Medium = Medium,
      use_T_start=false,
      h_start=data.h_inlet_shell) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={104,-24})));
    Fluid.FittingsAndResistances.SpecifiedResistance           res_SGshellOutlet1(
        redeclare package Medium = Medium, R=1*p_units/data.m_flow_shellSide_plant_total)
      "两台 SG 共用主蒸汽出口阻力，按全厂两台 SG 总蒸汽流量定标"
      annotation (Placement(transformation(
          origin={96,14.5},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));
    Fluid.Sensors.MassFlowRate Steam_massFlowRate(
      redeclare package Medium = Medium,
      use_T_start=false,
      h_start=data.h_vsat)
      annotation (Placement(transformation(extent={{112,8},{124,20}})));
    SpecifiedResistance_NoState turbineSteamOutletResistance(
      redeclare package Medium = Medium,
      R=1e3/data.m_flow_shellSide_plant_total)
      "等效汽轮机抽汽出口的小阻力连接；抽汽量由顶层质量流量汇直接给定"
      annotation (Placement(transformation(extent={{148,8},{160,20}})));
    TRANSFORM.Fluid.Valves.ValveCompressible MSSV_Valve(
      redeclare package Medium = Medium,
      allowFlowReversal=false,
      checkValve=true,
      p_nominal=data.p_MSSV_set,
      dp_nominal=data.p_MSSV_set - 101325,
      m_flow_nominal=data.m_flow_MSSV_nominal,
      rho_nominal=data.rho_MSSV_nominal)
      "两台SG共用的等效主蒸汽安全阀；达到8.515 MPa后向大气泄放"
      annotation (Placement(transformation(extent={{148,28},{160,40}})));
    Modelica.Fluid.Sources.Boundary_pT MSSV_sink(
      redeclare package Medium = Medium,
      p=101325,
      T=373.15,
      nPorts=1)
      "主蒸汽安全阀大气泄放边界"
      annotation (Placement(transformation(extent={{188,30},{178,42}})));
    Modelica.Blocks.Sources.RealExpression MSSV_opening_cmd(
      y=noEvent(min(1, max(0,
        (mainSteamHeader.medium.p - data.p_MSSV_set)/
        data.dp_MSSV_open_band))))
      "压力达到设定值后平滑开启的等效安全阀指令"
      annotation (Placement(transformation(extent={{120,52},{140,68}})));
    Fluid.Volumes.SimpleVolume mainSteamHeader(
      redeclare package Medium = Medium,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      massDynamics=system.massDynamics,
      p_start=data.p_shellSide,
      use_T_start=false,
      h_start=data.h_vsat,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=
            data.V_mainSteamHeader))
      "主蒸汽隔离阀上游的等效蒸汽容积：保留 SG 侧蒸汽缓冲，减少事故后固定压力外边界硬抽汽"
      annotation (Placement(transformation(extent={{128,8},{140,20}})));
    TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow FW_pump(
      redeclare package Medium = Medium,
      use_input=true,
      m_flow_nominal=data.m_flow_FW_perSG_nominal) annotation (Placement(
          transformation(
          extent={{-10,10},{10,-10}},
          rotation=90,
          origin={104,-70})));
    RCP_Coastdown RCP_pump(
      redeclare package Medium = Medium_PHTS,
      m_flow_single_nominal=data.m_flow_single_nominal,
      nParallel=2,
      use_prescribed_flow=true)
      "右侧环路两台主泵的水力特性并联等效泵组；惰转后允许自然循环决定流量"
      annotation (Placement(transformation(extent={{148,-244},{128,-224}})));
    Fluid.FittingsAndResistances.NominalLoss
      RCS_loopCalibrationLoss_right(
      redeclare package Medium = Medium_PHTS,
      from_dp=true,
      dp_nominal=data.dp_RCS_loop_calibration_nominal,
      m_flow_nominal=2*data.m_flow_single_nominal,
      p_nominal=data.p_nominal,
      T_nominal=data.T_core_inlet_nominal)
      "右侧泵组出口的无状态二次回路校准阻力"
      annotation (Placement(transformation(
          extent={{-6,-6},{6,6}},
          rotation=180,
          origin={112,-234})));
    // ============================
    // 冷管段小破口模型
    // ============================

    Fluid.FittingsAndResistances.MultiPort coldBreak_Junction(
      redeclare package Medium = Medium_PHTS,
      nPorts_b=2)
      "无状态破口分流节点；压力与热力学状态由上游冷段端部承担，避免额外5 m3节点状态并入冷段导数级非线性环。
       ports_b[1] 去 coldLegMerge（继续流向下降段），ports_b[2] 去 breakmodel（破口排放）。
       MultiPort 内部强制 ports_b.p 全部等于 port_a.p，因此每个 ports_b[i] 只能接一个组件，
       否则并联零阻力路径上的流量分配不唯一，方程组奇异。"
      annotation (Placement(transformation(extent={{2,6},{-2,-6}},
          rotation=0,
          origin={22,-242})));

    // HF-RBF零维破口模型：
    // 1. 从冷管段破口节点读取上游压力和inStream比焓；
    // 2. 双层RBF预测Henry-Fauske理想质量通量；
    // 3. 使用m_flow=opening*Cd*pi*D_break^2/4*G_ideal计算排放流量；
    // 4. 当前数据库固定采用101325 Pa大气背压。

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
      y=-coldBreak_Junction.ports_b[1].m_flow)
      "破口排放后继续流向下降段的破口冷管段剩余流量"
      annotation (Placement(transformation(extent={{-349,-132},{-319,-116}})));
    BaseClasses.RealExpression_NoName T_sat_breakInlet(
      y=Medium_PHTS.saturationTemperature(
        coldlegBroken.mediums[2].p) - 273.15)
      annotation (Placement(transformation(extent={{-348,32},{-320,48}})));
    BaseClasses.RealExpression_NoName subcool_breakInlet(
      y=Medium_PHTS.saturationTemperature(
        coldlegBroken.mediums[2].p) - coldlegBroken.mediums[2].T)
      annotation (Placement(transformation(extent={{-348,16},{-320,32}})));

    BaseClasses.RealExpression_NoName coldLegIntactFlowTotal(
      y=coldleg.port_a.m_flow)
      "右侧完整冷管段流量"
      annotation (Placement(transformation(extent={{-349,-80},{-319,-64}})));

    PZRSurgeLiquidPath_NoState PZR_surgeEquivalent(
      redeclare package Medium = Medium_PHTS,
      R_linear=data.R_PZR_surge_linear_regularization,
      K_quadratic=data.K_PZR_surge_quadratic,
      m_flow_regularization=data.m_flow_PZR_surge_regularization,
      dp_static=data.dp_PZR_surge_static_nominal,
      V_transition=data.V_PZR_empty_transition,
      liquidVolume=pressurizer.drum2Phase.V_liquid)
      "带固定静压头和双向二次摩阻的零容积浪涌连接；限制大压差下线性关系产生的过大流量"
      annotation (Placement(transformation(
          extent={{-6,-6},{6,6}},
          rotation=90,
          origin={-54,18})));
    PZRSurgeVaporPath_NoState PZR_surgeVaporEqualization(
      redeclare package Medium = Medium_PHTS,
      R=data.R_PZR_surge_vapor,
      V_transition=data.V_PZR_empty_transition,
      liquidVolume=pressurizer.drum2Phase.V_liquid)
      "稳压器液相排空后接替压力传播的汽相均压通道"
      annotation (Placement(transformation(
          extent={{-6,-6},{6,6}},
          rotation=90,
          origin={-40,18})));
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
      annotation (Placement(transformation(extent={{-66,36},{-54,50}})));

    TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.Temperature
                                                            Temp_walLiquid(T=data.T_core_avg)
      annotation (Placement(transformation(extent={{-32,39},{-40,47}})));
    TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.HeatFlow
                                                         liquidHeater(use_port=true)
                annotation (Placement(transformation(extent={{-80,32},{-74,38}})));
    Modelica.Blocks.Sources.Constant vaporHeaterSource(k=0)
      annotation (Placement(transformation(extent={{-92,42},{-83,51}})));
    TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.HeatFlow
                                                         vaporHeater(use_port=true)
                annotation (Placement(transformation(extent={{-80,44},{-74,50}})));
    PZRSprayValve_NoState PZR_sprayControlValve(
      redeclare package Medium = Medium_PHTS,
      dp_nominal=data.dp_PZR_spray_nominal,
      m_flow_nominal=data.m_flow_PZR_spray_nominal)
      "DCD 700 gpm稳压器喷淋控制阀；由独立定压冷水边界供水，不再耦合RCS冷管段"
      annotation (Placement(transformation(
          extent={{-4,4},{4,-4}},
          rotation=-90,
          origin={-68,63})));
    Modelica.Fluid.Sources.Boundary_pT PZR_sprayWaterSource(
      redeclare package Medium = Medium_PHTS,
      p=data.p_nominal,
      T=data.T_core_inlet_nominal,
      nPorts=1)
      "SBLOCA降阶边界：喷淋不是研究对象，使用独立冷水源避免引入一次侧取水支路"
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=90,
          origin={-68,80})));
    ADSReliefValve_NoState ADS123_Valve(
      redeclare package Medium = Medium_PHTS,
      dp_nominal=data.dp_ADS123_nominal,
      m_flow_nominal=data.m_flow_ADS123_valve_nominal,
      filteredOpening=true,
      riseTime=10,
      leakageOpening=1e-5)
      annotation (Placement(transformation(extent={{4,-4},{-4,4}},
          rotation=-90,
          origin={-54,64})));
    Modelica.Fluid.Sources.Boundary_pT IRWST_ADS_sink(
      redeclare package Medium = Medium_PHTS,
      p=data.p_IRWST_surface,
      T=data.T_IRWST_start,
      nPorts=1)
      "ADS-1/2/3 排放的低压接收边界"
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=90,
          origin={-54,80})));

    SteamGenerator steamGenerator(
      redeclare package Medium_PHTS = Medium_PHTS,
      redeclare package Medium = Medium,
      data=data,
      breakLargeWeight=breakLargeWeight,
      p_units=p_units)
          annotation (
       Placement(transformation(rotation=0, extent={{16,-28},{72,30}})));
    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface
                                                 hotLeg1(
      nParallel=data.nParallel_hotleg/2,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_nominal/2,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_hot_nominal),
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
          origin={-165,-1})));

    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_toHeader1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          extent={{5,-5},{-5,5}},
          rotation=180,
          origin={-132,-2})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance
                                                     res_hotLeg1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)                         annotation (
        Placement(transformation(
          origin={-192,-2},
          extent={{5.5,-5},{-5.5,5}},
          rotation=180)));
    ADSReliefValve_NoState ADS4_Valve1(
      redeclare package Medium = Medium_PHTS,
      dp_nominal=data.dp_ADS4_nominal,
      m_flow_nominal=data.m_flow_ADS4_nominal,
      filteredOpening=true,
      riseTime=data.ADS4_riseTime + breakLargeWeight*(data.ADS4_riseTime_large
           - data.ADS4_riseTime),
      leakageOpening=data.ADS4_leakageOpening + breakLargeWeight*(data.ADS4_leakageOpening_large
           - data.ADS4_leakageOpening)) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={-144,38})));
    Modelica.Fluid.Sources.Boundary_pT containment_ADS_sink1(
      redeclare package Medium = Medium_PHTS,
      p=101325,
      T=data.T_CMT_start,
      nPorts=1)
      annotation (Placement(transformation(
          extent={{6,-6},{-6,6}},
          rotation=90,
          origin={-144,78})));
    SteamGenerator steamGenerator1(
      redeclare package Medium_PHTS = Medium_PHTS,
      redeclare package Medium = Medium,
      data=data,
      breakLargeWeight=breakLargeWeight,
      p_units=p_units)
          annotation (
       Placement(transformation(rotation=0, extent={{-210,-26},{-260,28}})));

    RCP_Coastdown RCP_pump1(
      redeclare package Medium = Medium_PHTS,
      m_flow_single_nominal=data.m_flow_single_nominal,
      nParallel=2,
      use_prescribed_flow=true)
      "左侧环路两台主泵的水力特性并联等效泵组；惰转后允许自然循环决定流量"
      annotation (Placement(transformation(extent={{-270,-244},{-250,-224}})));
    Fluid.FittingsAndResistances.NominalLoss
      RCS_loopCalibrationLoss_left(
      redeclare package Medium = Medium_PHTS,
      from_dp=true,
      dp_nominal=data.dp_RCS_loop_calibration_nominal,
      m_flow_nominal=2*data.m_flow_single_nominal,
      p_nominal=data.p_nominal,
      T_nominal=data.T_core_inlet_nominal)
      "左侧泵组出口的无状态二次回路校准阻力"
      annotation (Placement(transformation(
          extent={{-6,-6},{6,6}},
          rotation=0,
          origin={-234,-234})));
    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface
                                                 coldleg1(
      nParallel=1,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_single_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_cold_nominal),
      exposeState_b=true,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2)) annotation (Placement(transformation(
          extent={{-12,12},{12,-12}},
          rotation=0,
          origin={-194,-222})));

    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance
                                                     res_coldLegIntact1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      "左侧上方冷管段的流量平衡阻力"
      annotation (Placement(transformation(
          origin={-216,-222},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    CMT_TwoPort CMT1(
      redeclare package Medium = Medium_PHTS,
      A=data.nCMT_perTrain*data.crossArea_CMT,
      V0=0,
      p_start=data.p_CMT_top_start,
      level_start=data.length_CMT,
      T_start=data.T_CMT_start,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      use_fixed_h=true,
      dheight_bottom=data.dheight_CMT_to_DVI)
      annotation (Placement(transformation(
          extent={{-14,-12},{14,12}},
          rotation=0,
          origin={-232,-98})));
    SpecifiedResistance_NoState CMT1_PBL(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_PBL,
      dp_static=data.dp_CMT_PBL_static)
      "从冷管段到CMT入口扩散器的无状态双向等效压力平衡管"
      annotation (Placement(transformation(
          extent={{-8,-8},{8,8}},
          rotation=90,
          origin={70,-132})));
    SpecifiedResistance_NoState CMT1_InletDiffuser(
      redeclare package Medium = Medium_PHTS,
      R=data.R_CMT_inlet_diffuser)
      "Hydraulic placeholder for the CMT inlet diffuser; DCD gives minimum flow area"
      annotation (Placement(transformation(
          extent={{5,-6},{-5,6}},
          rotation=90,
          origin={-232,-71})));
    CMTDischargePath_NoState CMT1_OUT_Equivalent(
      redeclare package Medium = Medium_PHTS,
      dp_isolation_nominal=data.dp_CMT_nominal,
      m_flow_isolation_nominal=data.m_flow_CMT_isolationValve_nominal,
      R_injection=data.R_CMT_injection,
      R_CV016=data.R_CMT_check,
      R_CV017=data.R_CMT_check)
      "右列CMT出口两端口无状态等效水力路径；无内部FluidPort压力"
      annotation (Placement(transformation(
          extent={{-17,-11.5},{17,11.5}},
          rotation=-90,
          origin={-232,-151})));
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
          origin={-202,-103})));
    InjectionCheckValve_NoState ACC_Valve1(
      redeclare package Medium = Medium_PHTS,
      dp_nominal=data.dp_ACC_nominal,
      m_flow_nominal=data.m_flow_ACC_nominal)
      annotation (Placement(transformation(
          extent={{-7,7},{7,-7}},
          rotation=-90,
          origin={-201,-161})));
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
          origin={-177,-109})));
    InjectionCheckValve_NoState IRWST_Valve1(
      redeclare package Medium = Medium_PHTS,
      dp_nominal=data.dp_IRWST_nominal,
      m_flow_nominal=data.m_flow_IRWST_nominal)
      "Equivalent IRWST isolation and check-valve injection path"
      annotation (Placement(transformation(
          extent={{-8,8},{8,-8}},
          rotation=-90,
          origin={-178,-160})));
    DVI_CompliantResistance_NoState DVI1(
      redeclare package Medium = Medium_PHTS,
      R=data.R_DVI,
      dp_static=data.dp_DVI_static,
      C_hydraulic=data.C_DVI_hydraulic,
      p_start=data.p_nominal + 0.5*data.dp_DVI_static)
      "右侧无物性状态DVI；保留压力顺应性、5 m向下静压增益和等效摩阻" annotation (
        Placement(transformation(
          extent={{-7,-7},{7,7}},
          rotation=-90,
          origin={-203,-201})));
    DVI_CompliantResistance_NoState DVI(
      redeclare package Medium = Medium_PHTS,
      R=data.R_DVI,
      dp_static=data.dp_DVI_static,
      C_hydraulic=data.C_DVI_hydraulic,
      p_start=data.p_nominal + 0.5*data.dp_DVI_static)
      "左侧无物性状态DVI；保留压力顺应性、5 m向下静压增益和等效摩阻" annotation (
        Placement(transformation(
          extent={{-8,-8},{8,8}},
          rotation=-90,
          origin={-8,-200})));
    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance
                                                     res_downcomer1(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      annotation (Placement(transformation(
          origin={-156,-232.5},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    Fluid.FittingsAndResistances.MultiPort DVIColdLegDowncomerMerge(
      redeclare package Medium = Medium_PHTS,
      nPorts_b=4)
      "无内部物性状态的两个DVI/两条冷管段至下降段汇合节点；混合状态移入DownComer"
      annotation (Placement(transformation(
          extent={{2.75,-7.25},{-2.75,7.25}},
          rotation=-90,
          origin={-92.75,-148.75})));
    TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow FW_pump1(
      redeclare package Medium = Medium,
      use_input=true,
      m_flow_nominal=data.m_flow_FW_perSG_nominal) annotation (Placement(
          transformation(
          extent={{-10,-10},{10,10}},
          rotation=90,
          origin={-270,-32})));

    TRANSFORM.Fluid.Sensors.MassFlowRate
                               FW_massFlowRate1(
      redeclare package Medium = Medium,
      use_T_start=false,
      h_start=data.h_inlet_shell) annotation (Placement(transformation(
          extent={{-6,6},{6,-6}},
          rotation=90,
          origin={-270,-4})));

    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface vesselBypassPipe(
      nParallel=1,
      redeclare package Medium = Medium_PHTS,
      energyDynamics=system.energyDynamics,
      momentumDynamics=system.momentumDynamics,
      allowFlowReversal=true,
      useInnerPortProperties=true,
      use_HeatTransfer=false,
      p_a_start=data.p_nominal,
      p_b_start=data.p_nominal - 1.43e5,
      T_a_start=data.T_core_inlet_nominal,
      T_b_start=data.T_core_inlet_nominal,
      m_flow_a_start=data.m_flow_vesselBypass_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_cold_nominal),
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
          origin={-120,-136})));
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
          origin={-120,-162})));
    TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface
                                                 coldleg2(
      nParallel=1,
      redeclare package Medium = Medium_PHTS,
      p_a_start(displayUnit="Pa") = data.p_nominal,
      p_b_start(displayUnit="Pa"),
      T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
      T_b_start(displayUnit="K"),
      m_flow_a_start=data.m_flow_single_nominal,
      redeclare model FlowModel =
          TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_cold_nominal),
      exposeState_b=true,
      redeclare model Geometry =
          TRANSFORM.Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
          (
          dimension=data.dimension_coldleg,
          length=data.length_coldleg,
          nV=2)) annotation (Placement(transformation(
          extent={{-12,12},{12,-12}},
          rotation=0,
          origin={-194,-244})));

    TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance
                                                     res_coldLegIntact2(
      redeclare package Medium = Medium_PHTS,
      showName=false,
      R=1*p_units/data.m_flow_nominal)
      "左侧下方冷管段的流量平衡阻力"
      annotation (Placement(transformation(
          origin={-216,-244},
          extent={{-5.5,-5},{5.5,5}},
          rotation=180)));
    TRANSFORM.Fluid.FittingsAndResistances.MultiPort
                                                   coldLegMerge1(
      redeclare package Medium = Medium_PHTS,
      nPorts_b=2)
      "无内部物性状态的完整侧两根冷管段汇合点。
       ports_b[1] 接 coldleg1.port_b，ports_b[2] 接 coldleg2.port_b，一一对应。
       同 coldBreak_Junction：MultiPort 强制 ports_b 全等压，一个组件不可接多个 ports_b。"
                                                annotation (Placement(transformation(
      extent={{-2.5,-5.5},{2.5,5.5}},
      rotation=180,
      origin={-169.5,-232.5})));

  initial equation
    // 主蒸汽联箱在事故前不应靠瞬时库存变化吸收两台SG的巨大流量差。
    // 仅在初始化时令总进入蒸汽流量等于汽轮机抽汽与MSSV泄放总流量。
    mainSteamHeader.port_a.m_flow + mainSteamHeader.port_b.m_flow = 0;

  equation

    connect(coreSubchannel.port_a, res_coreInlet.port_b)
      annotation (Line(points={{-136,-148},{-136,-154.65}},
                                                        color={0,127,255}));
    connect(PressurizerHeader.port_1, res_toHeader.port_b)
      annotation (Line(points={{-58,-2},{-68.5,-2}}, color={0,127,255}));
    // 本 SBLOCA 调试配置中稳压器喷淋系统关闭。
    connect(PressurizerHeader.port_2, res_fromHeader.port_a)
      annotation (Line(points={{-50,-2},{-43.5,-2}}, color={0,127,255}));
    connect(coreSubchannel.port_b, res_coreOutlet.port_a)
      annotation (Line(points={{-136,-126},{-136,-120.35}},
                                                        color={0,127,255}));
    connect(core_outletPlenum.port_a, res_coreOutlet.port_b)
      annotation (Line(points={{-136,-96},{-136,-112.65}},
                                                       color={0,127,255}));
    connect(res_coreInlet.port_a, core_inletPlenum.port_b)
      annotation (Line(points={{-136,-162.35},{-136,-193.2}},color={0,127,255}));
    connect(core_outletPlenum.port_b, res_toHeader.port_a) annotation (Line(
          points={{-136,-84},{-136,-12},{-88,-12},{-88,-2},{-75.5,-2}},
                                                   color={0,127,255}));
    connect(res_fromHeader.port_b, hotLeg.port_a)
      annotation (Line(points={{-36.5,-2},{-36.5,-3},{-24,-3}},
                                                    color={0,127,255}));
    connect(res_SGshellOutlet1.port_a,steamGenerator.steamPort)
                                                       annotation (Line(points={{92.15,
            14.5},{86,14.5},{86,28},{68.08,28},{68.08,28.84}},
                                        color={0,127,255}));
    connect(FW_massFlowRate.port_b,steamGenerator.feedwaterPort)
      annotation (Line(points={{104,-18},{104,-6},{84,-6},{84,24},{73.12,24},{
            73.12,24.2}},                             color={0,127,255}));
    connect(res_SGshellOutlet1.port_b, Steam_massFlowRate.port_a) annotation (
        Line(points={{99.85,14.5},{100.925,14.5},{100.925,14},{112,14}},
                                                                      color={0,
            127,255}));
    connect(Steam_massFlowRate.port_b, mainSteamHeader.port_a)
      annotation (Line(points={{124,14},{130.4,14}}, color={0,127,255}));
    connect(mainSteamHeader.port_b, turbineSteamOutletResistance.port_a)
      annotation (Line(points={{137.6,14},{148,14}}, color={0,127,255}));
    connect(mainSteamHeader.port_b, MSSV_Valve.port_a)
      annotation (Line(points={{137.6,14},{142,14},{142,34},{148,34}},
        color={0,127,255}));
    connect(MSSV_Valve.port_b, MSSV_sink.ports[1])
      annotation (Line(points={{160,34},{160,36},{178,36}},
                                                   color={0,127,255}));
    connect(MSSV_opening_cmd.y, MSSV_Valve.opening)
      annotation (Line(points={{141,60},{154,60},{154,38.8}},
        color={0,0,127}, pattern=LinePattern.Dash));
    connect(turbineSteamOutletResistance.port_b, port_b) annotation (Line(points={{160,14},
            {166,14},{166,40},{122,40}}, color={0,127,255}));
    connect(FW_massFlowRate.port_a, FW_pump.port_b)
      annotation (Line(points={{104,-30},{104,-60}},
                                                   color={0,127,255}));
    connect(FW_pump.port_a, port_a) annotation (Line(points={{104,-80},{104,
            -100},{140,-100},{140,-40},{120,-40}},
                        color={0,127,255}));
    connect(res_hotLeg.port_b,steamGenerator.port_a)  annotation (Line(points={{15.85,
            -4},{15.85,-27.42},{16,-27.42}},                        color={0,127,255}));
    connect(steamGenerator.port_b, RCP_pump.port_a) annotation (Line(points={{72,-28},
            {72,-26},{84,-26},{84,-160},{166,-160},{166,-234},{148,-234}},
                                            color={0,127,255}));
    connect(RCP_pump.port_b, RCS_loopCalibrationLoss_right.port_a)
      annotation (Line(points={{128,-234},{116.2,-234}},
                                                       color={0,127,255}));
    connect(RCS_loopCalibrationLoss_right.port_b,
        res_coldLegBroken.port_a) annotation (Line(points={{107.8,-234},{104,
            -234},{104,-242},{79.85,-242}},
                                     color={0,127,255}));
    connect(RCS_loopCalibrationLoss_right.port_b,
        res_coldLegIntact.port_a) annotation (Line(points={{107.8,-234},{104,
            -234},{104,-218},{79.85,-218}},
                                     color={0,127,255}));
    connect(res_coldLegBroken.port_b, coldlegBroken.port_a)
      annotation (Line(points={{72.15,-242},{52,-242}}, color={0,127,255}));
    connect(coldlegBroken.port_b, coldBreak_Junction.port_a)
      annotation (Line(points={{32,-242},{24,-242}},
        color={0,127,255}));
    connect(res_coldLegIntact.port_b, coldleg.port_a)
      annotation (Line(points={{72.15,-218},{50,-218}},
                                                      color={0,127,255}));
    connect(CMT_PBL.port_b, CMT_InletDiffuser.port_a)
      annotation (Line(points={{55,-156},{55,-70},{-28,-70},{-28,-76}},
                                                               color={0,127,255}));
    connect(CMT_InletDiffuser.port_b, CMT.port_top)
      annotation (Line(points={{-28,-84},{-28,-86},{-29,-86},{-29,-88}},
                                                     color={0,127,255}));
    connect(CMT.port_bottom, CMT_OUT_Equivalent.port_a)
      annotation (Line(points={{-29,-110},{-29.5,-110},{-29.5,-130}},
                                                     color={0,127,255}));
    connect(coldleg.port_b, coldLegMerge.ports_b[1])
      annotation (Line(points={{30,-218},{16,-218},{16,-228.3}},
        color={0,127,255}));
    connect(coldBreak_Junction.ports_b[1], coldLegMerge.ports_b[2])
      annotation (Line(points={{20,-241.4},{16,-241.4},{16,-229.7}},
        color={0,127,255}));
    connect(coldLegMerge.port_a, res_downcomer.port_a)
      annotation (Line(points={{10,-229},{-54.15,-229}},
        color={0,127,255}));
    connect(Temp_walLiquid.port,pressurizer. heatTransfer_wall)
      annotation (Line(points={{-40,43},{-54,43}},          color={191,0,0}));
    connect(PZR_surgeEquivalent.port_b,pressurizer.surgePort)
      annotation (Line(points={{-54,24},{-54,34},{-60,34},{-60,36}},
                                                     color={0,127,255}));
    connect(PZR_surgeVaporEqualization.port_b,pressurizer.reliefPort)
      annotation (Line(points={{-40,24},{-40,56},{-56.4,56},{-56.4,50}},
        color={0,127,255}));
    connect(vaporHeater.port,pressurizer. vaporHeater) annotation (Line(points={{-74,47},
            {-69,47},{-69,45.8},{-66,45.8}},     color={191,0,0}));
    connect(liquidHeater.port,pressurizer. liquidHeater) annotation (Line(points={{-74,35},
            {-72,35},{-72,38},{-66,38},{-66,40.2}},          color={191,0,0}));
    connect(PZR_sprayControlValve.port_b,pressurizer. sprayPort) annotation (Line(points={{-68,59},
            {-68,52.5},{-63.6,52.5},{-63.6,50}},
                                            color={0,127,255}));
    connect(pressurizer.reliefPort, ADS123_Valve.port_a)
      annotation (Line(points={{-56.4,50},{-56.4,56},{-54,56},{-54,60}},
        color={0,127,255}));
    connect(ADS123_Valve.port_b, IRWST_ADS_sink.ports[1])
      annotation (Line(points={{-54,68},{-54,75}},
        color={0,127,255}));
    connect(vaporHeaterSource.y,vaporHeater. Q_flow_ext) annotation (Line(points={{-82.55,
            46.5},{-82.55,47},{-78.2,47}},                 color={0,0,127}));
    connect(hotLeg.port_b, res_hotLeg.port_a)
      annotation (Line(points={{2,-3},{2,-4},{8.15,-4}},
                                                    color={0,127,255}));
    connect(containment_ADS_sink.ports[1], ADS4_Valve.port_b)
      annotation (Line(points={{-26,74},{-26,54}},
                                                 color={0,127,255}));
    connect(ACC.port, ACC_Valve.port_a)
      annotation (Line(points={{-7,-112},{-7,-146}}, color={0,127,255}));
    connect(IRWST.port, IRWST_Valve.port_a)
      annotation (Line(points={{17,-112.24},{17,-146}},
                                                      color={0,127,255}));
    connect(actuatorBus.FWpump_m_flow_1, FW_pump.in_m_flow) annotation (Line(
        points={{30.1,100.1},{30.1,100},{202,100},{202,-70},{111.3,-70}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.SGpump_m_flow,steamGenerator.in_m_flow)
                                                          annotation (Line(
        points={{30.1,100.1},{30.1,38},{74.8,38},{74.8,12.6}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.reactivity_ControlRod, CR_reactivity.u) annotation (Line(
        points={{30.1,100.1},{75.4,100.1},{75.4,115}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));

    connect(sensorBus.RCS_pressurizer, RCS_pressurizer.y) annotation (Line(
        points={{-30,100},{-30,130},{-84.5,130}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.Q_total, Q_total.y) annotation (Line(
        points={{-29.9,100.1},{-62,100.1},{-62,118},{-84.5,118}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.CMT_Level, CMT_Level.y) annotation (Line(
        points={{-29.9,100.1},{-29.9,136},{-144,136},{-144,134},{-156.5,134}},
        color={239,82,82},
        pattern=LinePattern.Dash,
             thickness=0.5));
    connect(sensorBus.CMT_MassFraction, CMT_MassFraction.y)
      annotation (Line(points={{-29.9,100.1},{-29.9,136},{-144,136},{-144,124},
            {-156.5,124}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.ACC_MassFraction, ACC_MassFraction.y)
      annotation (Line(points={{-29.9,100.1},{-30,100.1},{-30,136},{-144,136},{
            -144,114},{-156.5,114}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.m_flow_boilerDrum, Steam_massFlowRate.m_flow) annotation (
       Line(
        points={{-29.9,100.1},{202,100.1},{202,24},{118,24},{118,16.16}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.m_flow_feedWater, FW_massFlowRate.m_flow) annotation (
        Line(
        points={{-29.9,100.1},{-29.9,100},{202,100},{202,-24},{106.16,-24}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.SG_drum_level_1, SG_drum_level_1.y)
      annotation (Line(points={{-29.9,100.1},{-64,100.1},{-64,106},{-84.5,106}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.SG_drum_level_2, SG_drum_level_2.y)
      annotation (Line(points={{-29.9,100.1},{-194.1,100.1},{-194.1,133}},
        color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
    connect(sensorBus.p_SG_1, SG_pressure_1.y);
    connect(sensorBus.p_SG_2, SG_pressure_2.y);
    connect(sensorBus.m_flow_steam_1, SG_steam_flow_1.y);
    connect(sensorBus.m_flow_steam_2, SG_steam_flow_2.y);
    connect(sensorBus.m_flow_feedWater_1, FW_massFlowRate.m_flow);
    connect(sensorBus.m_flow_feedWater_2, FW_massFlowRate1.m_flow);
    connect(sensorBus.Q_SG_1, SG_primary_heat_1.y);
    connect(sensorBus.Q_SG_2, SG_primary_heat_2.y);
    connect(PZR_sprayWaterSource.ports[1], PZR_sprayControlValve.port_a)
      annotation (Line(points={{-68,75},{-68,67}}, color={0,127,255}));
    connect(actuatorBus.PZR_spray_opening, PZR_sprayControlValve.opening)
      annotation (Line(points={{30.1,100.1},{60,100.1},{60,63},{-72,63}},
        color={111,216,99}, pattern=LinePattern.Dash));
    connect(ADS4_Valve.port_a, hotLeg.port_a) annotation (Line(points={{-26,42},
            {-26,-3},{-24,-3}},                     color={0,127,255}));
    connect(t_after_trip_ANS.y, ANS1971_plus20_table.u);
    connect(DownComer.port_b, core_inletPlenum.port_a) annotation (Line(points={{-95,
            -196},{-94,-196},{-94,-210},{-136,-210},{-136,-202.8}},
                                                          color={0,127,255}));
    connect(res_downcomer.port_b, DVIColdLegDowncomerMerge.ports_b[1])
      annotation (Line(points={{-61.85,-229},{-61.85,-228},{-66,-228},{-66,-130},
            {-94,-130},{-94,-146},{-93.8375,-146}},
                    color={0,127,255}));
    connect(res_downcomer1.port_a, DVIColdLegDowncomerMerge.ports_b[2])
      annotation (Line(points={{-152.15,-232.5},{-66,-232.5},{-66,-130},{
            -93.1125,-130},{-93.1125,-146}},
                           color={0,127,255}));
    connect(DVI1.port_b, DVIColdLegDowncomerMerge.ports_b[3]) annotation (Line(
        points={{-203,-208},{-66,-208},{-66,-130},{-92.3875,-130},{-92.3875,
            -146}},
        color={0,127,255}));
    connect(DVI.port_b, DVIColdLegDowncomerMerge.ports_b[4]) annotation (Line(
        points={{-8,-208},{-8,-212},{-66,-212},{-66,-130},{-90,-130},{-90,-146},
            {-91.6625,-146}},                         color={0,127,255}));
    connect(DVIColdLegDowncomerMerge.port_a, DownComer.port_a) annotation (
       Line(points={{-92.75,-151.5},{-92.75,-162},{-95,-162}},
                                                            color={0,127,255}));
    connect(sensorBus.T_Core_Outlet, T_Core_Outlet.T) annotation (Line(
        points={{-29.9,100.1},{-29.9,100},{-286,100},{-286,-46},{-154,-46},{
            -154,-80},{-146.4,-80}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(sensorBus.T_Core_Inlet, T_Core_Inlet.T) annotation (Line(
        points={{-29.9,100.1},{-29.9,100},{-286,100},{-286,-236},{-146,-236},{
            -146,-214},{-146.4,-214}},
        color={239,82,82},
        pattern=LinePattern.Dash,
        thickness=0.5));

    connect(PressurizerHeader.port_3,PZR_surgeEquivalent.port_a)
      annotation (Line(points={{-54,2},{-54,12}}, color={0,127,255}));

    connect(PZR_surgeEquivalent.port_a,PZR_surgeVaporEqualization.port_a)
      annotation (Line(points={{-54,12},{-54,8},{-40,8},{-40,12}}, color={0,127,255}));

    connect(res_toHeader1.port_b, res_toHeader.port_a)
      annotation (Line(points={{-128.5,-2},{-75.5,-2}}, color={0,127,255}));
    connect(res_toHeader1.port_a, hotLeg1.port_a)
      annotation (Line(points={{-135.5,-2},{-140,-2},{-140,-1},{-152,-1}},
                                                       color={0,127,255}));
    connect(res_hotLeg1.port_b, hotLeg1.port_b)
      annotation (Line(points={{-188.15,-2},{-178,-2},{-178,-1}},
                                                        color={0,127,255}));
    connect(containment_ADS_sink1.ports[1], ADS4_Valve1.port_b)
      annotation (Line(points={{-144,72},{-144,44}}, color={0,127,255}));
    connect(ADS4_Valve1.port_a, hotLeg1.port_a) annotation (Line(points={{-144,32},
            {-144,6},{-142,6},{-142,-2},{-140,-2},{-140,-1},{-152,-1}},
                                      color={0,127,255}));
    connect(res_hotLeg1.port_a, steamGenerator1.port_a) annotation (Line(points={{-195.85,
            -2},{-196,-2},{-196,-25.46},{-210,-25.46}},          color={0,127,
            255}));
    connect(steamGenerator1.port_b, RCP_pump1.port_a) annotation (Line(points={{-260,
            -26},{-260,-180},{-274,-180},{-274,-234},{-270,-234}},
                                                            color={0,127,255}));
    connect(RCP_pump1.port_b, RCS_loopCalibrationLoss_left.port_a)
      annotation (Line(points={{-250,-234},{-238.2,-234}},
                                                         color={0,127,255}));
    connect(RCS_loopCalibrationLoss_left.port_b,
        res_coldLegIntact1.port_b) annotation (Line(points={{-229.8,-234},{-224,
            -234},{-224,-222},{-219.85,-222}},       color={0,127,255}));
    connect(RCS_loopCalibrationLoss_left.port_b,
        res_coldLegIntact2.port_b) annotation (Line(points={{-229.8,-234},{-224,
            -234},{-224,-244},{-219.85,-244}},      color={0,127,255}));
    connect(res_coldLegIntact1.port_a, coldleg1.port_a) annotation (Line(points={{-212.15,
            -222},{-206,-222}},
                         color={0,127,255}));
    connect(CMT1_PBL.port_b, CMT1_InletDiffuser.port_a)
      annotation (Line(points={{70,-124},{70,-66},{-232,-66}},    color={0,127,255}));
    connect(CMT1_InletDiffuser.port_b, CMT1.port_top)
      annotation (Line(points={{-232,-76},{-232,-86}}, color={0,127,255}));
    connect(CMT1.port_bottom, CMT1_OUT_Equivalent.port_a)
      annotation (Line(points={{-232,-110},{-232,-134}},
                                                       color={0,127,255}));
    connect(ACC1.port, ACC_Valve1.port_a)
      annotation (Line(points={{-202,-116},{-201,-116},{-201,-154}},
                                                       color={0,127,255}));
    connect(IRWST1.port, IRWST_Valve1.port_a)
      annotation (Line(points={{-177,-119.92},{-178,-119.92},{-178,-152}},
                                                          color={0,127,255}));
    connect(CMT1_OUT_Equivalent.port_b, DVI1.port_a) annotation (Line(points={{-232,
            -168},{-232,-190},{-203,-190},{-203,-194}},color={0,127,255}));
    connect(ACC_Valve1.port_b, DVI1.port_a) annotation (Line(points={{-201,-168},
            {-202,-168},{-202,-190},{-203,-190},{-203,-194}},
                                               color={0,127,255}));
    connect(IRWST_Valve1.port_b, DVI1.port_a) annotation (Line(points={{-178,
            -168},{-178,-190},{-203,-190},{-203,-194}},
                                                    color={0,127,255}));
    connect(CMT_OUT_Equivalent.port_b, DVI.port_a) annotation (Line(points={{-29.5,
            -166},{-29.5,-184},{-8,-184},{-8,-192}},
                                            color={0,127,255}));
    connect(ACC_Valve.port_b, DVI.port_a)
      annotation (Line(points={{-7,-160},{-8,-160},{-8,-192}},
                                                     color={0,127,255}));
    connect(IRWST_Valve.port_b, DVI.port_a) annotation (Line(points={{17,-160},
            {16,-160},{16,-184},{-8,-184},{-8,-192}},
                                  color={0,127,255}));
    connect(port_a, port_a)
      annotation (Line(points={{120,-40},{120,-40}}, color={0,127,255}));
    connect(port_a, FW_pump1.port_a) annotation (Line(points={{120,-40},{120,
            -46},{-270,-46},{-270,-42}},       color={0,127,255}));
    connect(FW_massFlowRate1.port_a, FW_pump1.port_b)
      annotation (Line(points={{-270,-10},{-270,-22}}, color={0,127,255}));
    connect(FW_massFlowRate1.port_b, steamGenerator1.feedwaterPort) annotation (
       Line(points={{-270,2},{-270,22.6},{-261,22.6}},  color={0,127,255}));
    connect(PRHR.ports, hotLeg1.heatPorts[:, 1]) annotation (Line(points={{
            -173.334,50},{-165,50},{-165,5.5}}, color={191,0,0}));
    connect(actuatorBus.PRHR_opening, PRHR.opening) annotation (Line(
        points={{30.1,100.1},{-136,100.1},{-136,100},{-218,100},{-218,50},{
            -197.534,50}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(CMT_PBL.port_a, coldlegBroken.port_a) annotation (Line(points={{55,-174},
            {55,-206},{56,-206},{56,-226},{58,-226},{58,-242},{52,-242}},
          color={0,127,255}));
    connect(CMT1_PBL.port_a, coldleg.port_a) annotation (Line(points={{70,-140},
            {70,-208},{58,-208},{58,-218},{50,-218}}, color={0,127,255}));
    connect(actuatorBus.ADS4_relief_opening, ADS4_Valve1.opening) annotation (
        Line(
        points={{30.1,100.1},{-96,100.1},{-96,38},{-138,38}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ADS4_relief_opening, ADS4_Valve.opening) annotation (
        Line(
        points={{30.1,100.1},{30.1,74},{30,74},{30,48},{-20,48}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.CMT_INJ_opening, CMT1_OUT_Equivalent.opening)
      annotation (Line(
        points={{30.1,100.1},{30.1,38},{6,38},{6,-46},{-220.5,-46},{-220.5,-151}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ACC_opening, ACC_Valve1.opening) annotation (Line(
        points={{30.1,100.1},{30.1,38},{6,38},{6,-46},{-154,-46},{-154,-144},{
            -212,-144},{-212,-161},{-208,-161}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.IRWST_opening, IRWST_Valve1.opening) annotation (Line(
        points={{30.1,100.1},{30.1,38},{6,38},{6,-46},{-154,-46},{-154,-144},{
            -186,-144},{-186,-160}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ACC_opening, ACC_Valve.opening) annotation (Line(
        points={{30.1,100.1},{30.1,70},{30,70},{30,38},{6,38},{6,-46},{18,-46},
            {18,-153},{1.77636e-15,-153}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.IRWST_opening, IRWST_Valve.opening) annotation (Line(
        points={{30.1,100.1},{30.1,38},{6,38},{6,-46},{34,-46},{34,-153},{24,
            -153}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.FWpump_m_flow_2, FW_pump1.in_m_flow) annotation (Line(
        points={{30.1,100.1},{42,100.1},{42,100},{-286,100},{-286,-32},{-277.3,
            -32}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.SGpump_m_flow, steamGenerator1.in_m_flow) annotation (
       Line(
        points={{30.1,100.1},{42,100.1},{42,100},{-286,100},{-286,11.8},{-262.5,
            11.8}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.ADS123_relief_opening, ADS123_Valve.opening)
      annotation (Line(
        points={{30.1,100.1},{30.1,64},{-50,64}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.Q_flow_liquidHeater, liquidHeater.Q_flow_ext)
      annotation (Line(
        points={{30.1,100.1},{30.1,100},{-286,100},{-286,36},{-78.2,36},{-78.2,
            35}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.CMT_INJ_opening, CMT_OUT_Equivalent.opening)
      annotation (Line(
        points={{30.1,100.1},{30.1,38},{6,38},{6,-148},{-17,-148}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(steamGenerator1.steamPort, res_SGshellOutlet1.port_a) annotation (
        Line(points={{-256.5,26.92},{-88,26.92},{-88,26},{86,26},{86,14},{92.15,
            14},{92.15,14.5}}, color={0,127,255}));
    connect(vesselBypassPipe.port_a, res_vesselBypass.port_b)
      annotation (Line(points={{-120,-146},{-120,-156.4}}, color={0,127,255}));
    connect(res_vesselBypass.port_a, core_inletPlenum.port_b) annotation (Line(
          points={{-120,-167.6},{-120,-188},{-136,-188},{-136,-193.2}}, color={
            0,127,255}));
    connect(vesselBypassPipe.port_b, core_outletPlenum.port_a) annotation (Line(
          points={{-120,-126},{-120,-106},{-136,-106},{-136,-96}}, color={0,127,
            255}));
    connect(T_Core_Outlet.port, core_outletPlenum.port_b)
      annotation (Line(points={{-144,-84},{-136,-84}}, color={0,127,255}));
    connect(T_Core_Inlet.port, core_inletPlenum.port_a) annotation (Line(points={{-144,
            -210},{-136,-210},{-136,-202.8}},       color={0,127,255}));
    connect(res_coldLegIntact2.port_a, coldleg2.port_a) annotation (Line(points={{-212.15,
            -244},{-206,-244}},          color={0,127,255}));
    connect(coldleg1.port_b, coldLegMerge1.ports_b[1]) annotation (Line(points={{-182,
            -222},{-172,-222},{-172,-231.95}},               color={0,127,255}));
    connect(coldleg2.port_b, coldLegMerge1.ports_b[2]) annotation (Line(points={{-182,
            -244},{-172,-244},{-172,-233.05}},               color={0,127,255}));
    connect(coldLegMerge1.port_a, res_downcomer1.port_b) annotation (Line(
          points={{-167,-232.5},{-159.85,-232.5}},             color={0,127,255}));
    connect(actuatorBus.RCP_N_command, RCP_pump1.N_command) annotation (Line(
        points={{30.1,100.1},{-126,100.1},{-126,100},{-286,100},{-286,-227},{
            -260,-227}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
    connect(actuatorBus.RCP_N_command, RCP_pump.N_command) annotation (Line(
        points={{30.1,100.1},{138,100.1},{138,100},{202,100},{202,-227},{138,
            -227}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));

    connect(breakmodel.port_b, coldBreak_Junction.ports_b[2]) annotation (Line(points={{-8.28,
            -262.52},{20,-262.52},{20,-242.6}},       color={0,127,255}));
    connect(actuatorBus.coldBreak_opening, breakmodel.opening) annotation (Line(
        points={{30.1,100.1},{-70,100.1},{-70,100},{-286,100},{-286,-264},{
            -41.34,-264},{-41.34,-262.52}},
        color={111,216,99},
        pattern=LinePattern.Dash,
        thickness=0.5));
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
    parameter Boolean use_SG_trip_coastdown=false
      "停堆后撤去 SG 壳侧人为强制循环，仅保留等效自然循环尾流";
    parameter Boolean use_FW_isolation=true
      "启用 S 信号后的给水逐渐隔离；隔离前仍由蒸汽前馈+液位PI控制";
    parameter Boolean use_MS_isolation=true
      "启用 S 信号后的等效主蒸汽隔离；普通停堆由压力PI自动卸载";
    parameter Boolean use_secondary_PI_control=true
      "不建模汽轮机/凝给水系统时，启用二回路等效边界的协调控制";

    // ============================================================
    // 事故时序
    // ============================================================
    parameter SI.Time t_break = 400
      "冷管段破口开启时间";
    parameter SI.Time FW_close_time(min=Modelica.Constants.small) = 5
      "S信号后延迟2 s开始关闭，并在随后5 s完成，匹配论文给出的2--7 s窗口";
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
    parameter SI.Time CMT_open_time(min=Modelica.Constants.small) = 2
      "CMT隔离阀线性开启时间；文献未给定全开时间，2 s为当前敏感性假设";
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
    parameter Boolean use_RCP_only_time_debug=false
      "无破口主泵校准时仅触发 RCP 惰转，不触发全厂 S 信号及其他安全系统";
    parameter Boolean use_RCP_calibration_reactor_trip=false
      "主泵集成校准时同步触发停堆；不产生破口、S 信号、安注或隔离";
    parameter SI.Time t_RCP_only_debug=400
      "仅主泵惰转调试信号时刻";

    parameter SI.Time RCP_delay_after_S = 7.3
      "S 信号后 RCP 惰转延迟时间";

    parameter SI.Time FW_delay_after_S = 2.0
      "S 信号后给水隔离延迟时间";

    parameter Modelica.Units.NonSI.AngularVelocity_rpm RCP_N_nominal=1800
      "AP1000 主泵额定转速";
    parameter SI.Time RCP_T_coast=6.2
      "经厂家修正归一化流量曲线和完整回路验证的惰转时间尺度";
    parameter Real RCP_coastExponent(min=0.5, max=2)=1.136
      "经完整回路验证的广义双曲线形状指数";
    parameter SI.Time SG_trip_coastdown_time=6
      "停堆后撤去 SG 壳侧人为强制循环的时间；与汽轮机负荷隔离完成时间一致";
    parameter Real SG_natural_circulation_frac(min=0, max=1)=0.40
      "强制循环撤去后保留的等效自然循环流量比例；避免把真实自然循环误设为零";
    parameter SI.Time turbineStop_close_duration(min=Modelica.Constants.small)=6.0
      "隔离信号后等效主蒸汽阀的S形关闭时间";
    parameter Real MSIV_opening_min(min=0, max=1)=0
      "等效汽轮机截止阀关断后的开度；主蒸汽联箱有容积且另接MSSV，可采用物理全关断";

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
        data.m_flow_FW_perSG_nominal
      "兼容旧算例的名义给水参数；新控制中仅用于初始化尺度";
    parameter SI.HeatFlowRate PZRheater_bias = 7.2e4
      "低压侧加热过渡带的最大维持加热功率；高于压力定值时降为零";

    // ============================================================
    // 控制定值
    // ============================================================
    parameter SI.Power Q_set = data.Q_total_th;
    parameter SI.Temperature Tavg_set =
        0.5*(data.T_core_inlet_nominal + data.T_core_outlet_nominal);
    parameter SI.Pressure p_pzr_set = data.p_nominal;
    parameter SI.Pressure p_SG_set = data.p_shellSide
      "等效汽轮机负荷控制维持的SG平均蒸汽压力";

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
    parameter Real K_FW_level(unit="kg/(s.m)")=200
      "给水液位PI的比例增益；低液位增加给水";
    parameter SI.Time Ti_FW_level(min=Modelica.Constants.small)=30
      "给水液位PI积分时间";
    parameter SI.MassFlowRate FW_level_correction_max=
        0.1*data.m_flow_FW_perSG_nominal
      "兼容旧算例保留，新PI使用总给水上下限和抗饱和代替此修正限幅";
    parameter SI.Time tau_secondary_heat(min=Modelica.Constants.small)=2
      "一次侧传热功率前馈的滤波时间，避免直接把数值噪声送到蒸汽边界";
    parameter SI.SpecificEnthalpy delta_h_secondary_nominal=
        data.h_vsat - data.h_inlet_shell
      "每千克给水变为名义饱和蒸汽所需的等效焓升";
    parameter Real K_steam_pressure(unit="kg/(s.Pa)")=
        0.20*data.m_flow_shellSide_plant_total/1e5
      "主蒸汽压力PI比例增益；平均压力高于定值时增加抽汽";
    parameter SI.Time Ti_steam_pressure(min=Modelica.Constants.small)=20
      "主蒸汽压力PI积分时间";
    parameter SI.MassFlowRate steamFlow_min=0;
    parameter SI.MassFlowRate steamFlow_max=
        1.2*data.m_flow_shellSide_plant_total;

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
    parameter Boolean use_secondary_isolation_on_trip=false
      "停堆后立即触发给水和主蒸汽隔离，不依赖 S 信号；仅用于明确要求隔离的无破口工况";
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
    Modelica.Blocks.Routing.RealPassThrough SG_pressure_1_bus
      "从 sensorBus 读取 SG 1 蒸汽压力";
    Modelica.Blocks.Routing.RealPassThrough SG_pressure_2_bus
      "从 sensorBus 读取 SG 2 蒸汽压力";
    Modelica.Blocks.Routing.RealPassThrough SG_steam_flow_1_bus
      "从 sensorBus 读取 SG 1 蒸汽流量";
    Modelica.Blocks.Routing.RealPassThrough SG_steam_flow_2_bus
      "从 sensorBus 读取 SG 2 蒸汽流量";
    Modelica.Blocks.Routing.RealPassThrough SG_primary_heat_1_bus
      "从 sensorBus 读取 SG 1 一次侧传热功率";
    Modelica.Blocks.Routing.RealPassThrough SG_primary_heat_2_bus
      "从 sensorBus 读取 SG 2 一次侧传热功率";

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
    SI.Time time_after_trip;
    SI.Time time_after_steam_isolation;
    SI.Time time_after_FW_isolation;
    Boolean steamIsolationSignal;
    Boolean FWIsolationSignal;
    Real turbineStop_progress(min=0, max=1)
      "主蒸汽隔离行程，隔离开始时为0、关闭完成时为1";
    Real FW_isolation_progress(min=0, max=1)
      "主给水隔离行程";
    SI.Power Q_SG_filtered(start=data.Q_total_th, fixed=true)
      "两台SG从一次侧获得的滤波传热功率";
    SI.Pressure p_SG_average "两台SG平均蒸汽压力";
    SI.PressureDifference steamPressureError
      "SG平均压力减去压力定值；为正时增加抽汽";
    SI.MassFlowRate steamFlowFeedForward
      "按SG传热功率和二次侧名义焓升计算的蒸汽流量前馈";
    SI.MassFlowRate steamPressureIntegral(start=0, fixed=true)
      "主蒸汽压力PI积分项";
    SI.MassFlowRate steamFlowRaw "主蒸汽未限幅指令";
    SI.MassFlowRate steamFlowControlled "主蒸汽隔离阀前的受控流量";
    SI.Length FWLevelError_1 "SG 1液位误差（定值-测量）";
    SI.Length FWLevelError_2 "SG 2液位误差（定值-测量）";
    SI.MassFlowRate FWLevelIntegral_1(start=0, fixed=true)
      "SG 1给水液位PI积分项";
    SI.MassFlowRate FWLevelIntegral_2(start=0, fixed=true)
      "SG 2给水液位PI积分项";
    SI.MassFlowRate FWFlowRaw_1 "SG 1未限幅给水指令";
    SI.MassFlowRate FWFlowRaw_2 "SG 2未限幅给水指令";
    SI.MassFlowRate FWFlowControlled_1 "SG 1隔离前给水指令";
    SI.MassFlowRate FWFlowControlled_2 "SG 2隔离前给水指令";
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
      y=if tripSignal and use_SG_trip_coastdown then
          SGpump_bias*(1 - (1 - SG_natural_circulation_frac)*
            noEvent(
              min(1, max(0, time_after_trip/SG_trip_coastdown_time))^2*
              (3 - 2*min(1, max(0,
                time_after_trip/SG_trip_coastdown_time)))))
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
      "停堆后以端点斜率为零的 S 形曲线撤去人为强制循环"
      annotation (Placement(transformation(extent={{20,52},{42,68}})));

    Modelica.Blocks.Sources.RealExpression FWpump_cmd_1(
      y=FWFlowControlled_1*(1 - (1 - FW_flow_frac_min)*
        FW_isolation_progress*FW_isolation_progress*
        (3 - 2*FW_isolation_progress)))
      "SG 1：本SG蒸汽流量前馈+汽包液位PI，隔离时以S形曲线关闭"
      annotation (Placement(transformation(extent={{20,40},{42,56}})));

    Modelica.Blocks.Sources.RealExpression FWpump_cmd_2(
      y=FWFlowControlled_2*(1 - (1 - FW_flow_frac_min)*
        FW_isolation_progress*FW_isolation_progress*
        (3 - 2*FW_isolation_progress)))
      "SG 2：本SG蒸汽流量前馈+汽包液位PI，隔离时以S形曲线关闭"
      annotation (Placement(transformation(extent={{20,28},{42,44}})));

    Modelica.Blocks.Sources.RealExpression MSIV_opening_cmd(
      y=MSIV_opening_min + (1 - MSIV_opening_min)*
        (1 - turbineStop_progress*turbineStop_progress*
          (3 - 2*turbineStop_progress)))
      "等效主蒸汽隔离阀；正常调节与隔离动作分层"
      annotation (Placement(transformation(extent={{20,80},{42,96}})));

    Modelica.Blocks.Sources.RealExpression steamMassFlow_cmd(
      y=steamFlowControlled*MSIV_opening_cmd.y)
      "两台SG汇合后的等效抽汽：传热前馈+压力PI，再乘隔离阀开度"
      annotation (Placement(transformation(extent={{20,88},{42,104}})));

    RCP_CoastdownControl RCP_coastdown(
      N_nominal=RCP_N_nominal,
      tripDelay=RCP_delay_after_S,
      T_coast=RCP_T_coast,
      coastExponent=RCP_coastExponent,
      S_signal=S_signal or (use_RCP_only_time_debug and
        time >= t_RCP_only_debug))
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
    parameter Boolean use_CMT_preADS_limit=false
      "诊断开关：ADS-1前是否采用CMT_opening_before_ADS1限制CMT通道"
      annotation(Evaluate=true);
    parameter Real CMT_opening_max=1
      "ADS-1 降压开始后 CMT 注入通道全开";
    parameter SI.Time CMT_post_ADS4_close_time=30
      "ADS-4 动作后 CMT 排空完成的等效斜坡时间";


    Modelica.Blocks.Sources.RealExpression CMT_INJ_opening_cmd(
      y=if not S_signal or time_after_S < CMT_delay_after_S then
          0
        else
          (if use_CMT_preADS_limit and not ADS1_signal then
             CMT_opening_before_ADS1
           else
             CMT_opening_max)*
          noEvent(min(1, max(0,
            (time_after_S - CMT_delay_after_S)/CMT_open_time))))
      "S信号后延迟2 s，再按可调时间由0线性开启至1"
      annotation (Placement(transformation(extent={{20,8},{42,24}})));

    Modelica.Blocks.Sources.RealExpression PRHR_opening_cmd(
      y=if not S_signal or time_after_S < PRHR_delay_after_S then
          0
        else
          noEvent(min(1, max(0,
            (time_after_S - PRHR_delay_after_S)/PRHR_open_time))))
      annotation (Placement(transformation(extent={{20,-4},{42,12}})));

    parameter Real ACC_opening_max = 1.0
      "Normal fully-open command for the accumulator isolation path";
    parameter Real ACC_opening_max_largeBreak(min=0, max=1)=1.0
      "Accumulator isolation-path opening limit for large-break cases";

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
    connect(sensorBus.p_SG_1, SG_pressure_1_bus.u);
    connect(sensorBus.p_SG_2, SG_pressure_2_bus.u);
    connect(sensorBus.m_flow_steam_1, SG_steam_flow_1_bus.u);
    connect(sensorBus.m_flow_steam_2, SG_steam_flow_2_bus.u);
    connect(sensorBus.Q_SG_1, SG_primary_heat_1_bus.u);
    connect(sensorBus.Q_SG_2, SG_primary_heat_2_bus.u);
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

    when (breakSignal and
        (RCS_pressurizer_bus.y <= p_trip or
         (use_S_time_debug and time >= t_S_debug))) or
        (use_RCP_calibration_reactor_trip and
         time >= t_RCP_only_debug) then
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

    when not pre(ADS4_signal) and S_signal and ADS1_signal and time >=
        t_ADS1_actual + ADS2_delay_after_ADS1 + ADS3_delay_after_ADS2 +
        ADS4_delay_after_ADS3 and CMT_mass_frac_bus.y <= data.ADS4_mass_frac then
      ADS4_signal = true;
      t_ADS4_actual = time;
    end when;

    time_after_S = if S_signal then time - t_S_actual else 0;
    time_after_trip = if tripSignal then time - t_trip_actual else 0;
    steamIsolationSignal = (use_MS_isolation and S_signal) or
      (use_secondary_isolation_on_trip and tripSignal);
    FWIsolationSignal = (use_FW_isolation and S_signal) or
      (use_secondary_isolation_on_trip and tripSignal);
    time_after_steam_isolation = if use_secondary_isolation_on_trip and
      tripSignal then time_after_trip else if use_MS_isolation and S_signal then
      time_after_S else 0;
    time_after_FW_isolation = if use_secondary_isolation_on_trip and
      tripSignal then time_after_trip else if use_FW_isolation and S_signal then
      time_after_S else 0;
    turbineStop_progress = if steamIsolationSignal then noEvent(min(1,
      max(0, time_after_steam_isolation/turbineStop_close_duration))) else 0;
    FW_isolation_progress = if FWIsolationSignal then noEvent(min(1, max(0,
      (time_after_FW_isolation - FW_delay_after_S)/FW_close_time))) else 0;

    // 等效二回路正常调节：蒸汽侧由SG传热负荷前馈，压力PI只消除边界误差。
    der(Q_SG_filtered) = (noEvent(max(0, SG_primary_heat_1_bus.y +
      SG_primary_heat_2_bus.y)) - Q_SG_filtered)/tau_secondary_heat;
    p_SG_average = 0.5*(SG_pressure_1_bus.y + SG_pressure_2_bus.y);
    steamPressureError = p_SG_average - p_SG_set;
    steamFlowFeedForward = if use_secondary_PI_control then
      noEvent(max(steamFlow_min, min(steamFlow_max,
        Q_SG_filtered/delta_h_secondary_nominal))) else
      data.m_flow_shellSide_plant_total;
    steamFlowRaw = steamFlowFeedForward + (if use_secondary_PI_control then
      K_steam_pressure*steamPressureError + steamPressureIntegral else 0);
    steamFlowControlled = noEvent(max(steamFlow_min,
      min(steamFlow_max, steamFlowRaw)));
    der(steamPressureIntegral) = if use_secondary_PI_control and
      not steamIsolationSignal and not ((steamFlowRaw >= steamFlow_max and
      steamPressureError > 0) or (steamFlowRaw <= steamFlow_min and
      steamPressureError < 0)) then
      K_steam_pressure/Ti_steam_pressure*steamPressureError else 0;

    // 三冲量控制的简化形式：本SG蒸汽流量是质量前馈，汽包液位PI负责库存修正。
    FWLevelError_1 = data.level_SG_drum_start - SG_drum_level_1_bus.y;
    FWLevelError_2 = data.level_SG_drum_start - SG_drum_level_2_bus.y;
    FWFlowRaw_1 = (if use_secondary_PI_control then
      SG_steam_flow_1_bus.y + K_FW_level*FWLevelError_1 +
      FWLevelIntegral_1 else FWpump_bias + K_FW_level*FWLevelError_1);
    FWFlowRaw_2 = (if use_secondary_PI_control then
      SG_steam_flow_2_bus.y + K_FW_level*FWLevelError_2 +
      FWLevelIntegral_2 else FWpump_bias + K_FW_level*FWLevelError_2);
    FWFlowControlled_1 = noEvent(max(FWpump_min, min(FWpump_max,
      FWFlowRaw_1)));
    FWFlowControlled_2 = noEvent(max(FWpump_min, min(FWpump_max,
      FWFlowRaw_2)));
    der(FWLevelIntegral_1) = if use_secondary_PI_control and not FWIsolationSignal and
        not ((FWFlowRaw_1 >= FWpump_max and FWLevelError_1 > 0) or
        (FWFlowRaw_1 <= FWpump_min and FWLevelError_1 < 0)) then
        K_FW_level/Ti_FW_level*FWLevelError_1 else 0;
    der(FWLevelIntegral_2) = if use_secondary_PI_control and not FWIsolationSignal and
        not ((FWFlowRaw_2 >= FWpump_max and FWLevelError_2 > 0) or
        (FWFlowRaw_2 <= FWpump_min and FWLevelError_2 < 0)) then
        K_FW_level/Ti_FW_level*FWLevelError_2 else 0;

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
    connect(steamMassFlow_cmd.y, actuatorBus.steam_m_flow_cmd_total);
    connect(RCP_coastdown.N_command, actuatorBus.RCP_N_command)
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

  model SGNaturalCirculationPath
    "SG二次侧自然循环的单流量状态两端口动量关系；不保存独立介质热力学状态"
    extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

    parameter SI.MassFlowRate m_flow_nominal(
      min=Modelica.Constants.small)
      "额定自然循环质量流量，用于阻力归一化";
    parameter SI.MassFlowRate m_flow_start=m_flow_nominal
      "初始化时固定的正向自然循环质量流量";
    parameter SI.PressureDifference dp_external_nominal(min=0)
      "额定流量下U形管壳侧以外的循环回路压降";
    parameter Real hydraulicInertance(
      final unit="1/m",
      min=Modelica.Constants.small)
      "整个SG二次侧循环回路的等效水力惯性系数";
    parameter SI.MassFlowRate m_flow_small(
      min=Modelica.Constants.small)=1
      "零流量附近有符号二次阻力的光滑尺度";

    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
      redeclare package Medium = Medium)
      "汽包下降段出口侧"
      annotation (Placement(transformation(extent={{-110,-10},{-90,10}}),
        iconTransformation(extent={{-110,-10},{-90,10}})));
    TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
      redeclare package Medium = Medium)
      "下降段入口侧"
      annotation (Placement(transformation(extent={{90,-10},{110,10}}),
        iconTransformation(extent={{90,-10},{110,10}})));

    SI.MassFlowRate m_flow(
      start=m_flow_start,
      fixed=false,
      stateSelect=StateSelect.prefer)
      "从port_a流向port_b的自然循环质量流量，也是本组件唯一动态状态";
    SI.PressureDifference dp=port_a.p - port_b.p
      "组件两端总压差";
    SI.PressureDifference dp_external
      "光滑、有符号的外部循环阻力压降";

  initial equation
    m_flow = m_flow_start;

  equation
    port_a.m_flow + port_b.m_flow = 0;
    m_flow = port_a.m_flow;

    dp_external =
      dp_external_nominal*m_flow*
      sqrt(m_flow*m_flow + m_flow_small*m_flow_small)/
      (m_flow_nominal*
       sqrt(m_flow_nominal*m_flow_nominal +
            m_flow_small*m_flow_small));

    dp = hydraulicInertance*der(m_flow) + dp_external;

    port_a.h_outflow = inStream(port_b.h_outflow);
    port_b.h_outflow = inStream(port_a.h_outflow);
    port_a.Xi_outflow = inStream(port_b.Xi_outflow);
    port_b.Xi_outflow = inStream(port_a.Xi_outflow);
    port_a.C_outflow = inStream(port_b.C_outflow);
    port_b.C_outflow = inStream(port_a.C_outflow);

    annotation (
      defaultComponentName="SG_naturalCirculation",
      Icon(coordinateSystem(preserveAspectRatio=false), graphics={
        Line(points={{-100,0},{100,0}}, color={0,127,255}, thickness=0.5),
        Ellipse(
          extent={{-55,55},{55,-55}},
          lineColor={0,64,128},
          fillColor={230,240,255},
          fillPattern=FillPattern.Solid),
        Line(
          points={{-34,-6},{-8,24},{22,24},{38,8}},
          color={0,64,128},
          thickness=0.8),
        Polygon(
          points={{38,8},{22,12},{30,-4},{38,8}},
          lineColor={0,64,128},
          fillColor={0,64,128},
          fillPattern=FillPattern.Solid),
        Text(
          extent={{-90,-60},{90,-92}},
          textColor={0,0,255},
          textString="%name")}),
      Diagram(coordinateSystem(preserveAspectRatio=false)),
      Documentation(info="<html>
<p>This two-port component represents one lumped momentum state for the complete
steam-generator secondary recirculation loop. It contains no independent fluid
volume, pressure, enthalpy, density, or phase state.</p>
<p>The component only supplies hydraulic inertia and a smooth signed quadratic
external loss. Buoyancy must be generated by the hydrostatic pressure equations
of the downcomer and riser geometries. It must not be added again here.</p>
</html>"));
  end SGNaturalCirculationPath;

  function SGAlphaProfile
    "把既有20段SG壳侧换热系数原样保留或按相邻段守恒聚合为10段"
    input Integer nV(min=10, max=20);
    output SI.CoefficientOfHeatTransfer alpha[nV];
  protected
    constant SI.CoefficientOfHeatTransfer alpha20[20]={
      6420,7930,11480,16490,26600,
      27320,28130,29000,29920,30900,
      31930,33020,34170,23220,8520,
      5670,5430,5220,5020,4850};
  algorithm
    assert(nV == 10 or nV == 20,
      "SGAlphaProfile当前只支持已验证的20段基线或相邻守恒聚合的10段诊断");
    if nV == 20 then
      for i in 1:20 loop
        alpha[i] := alpha20[i];
      end for;
    else
      for i in 1:10 loop
        alpha[i] := 0.5*(alpha20[2*i - 1] + alpha20[2*i]);
      end for;
    end if;
  end SGAlphaProfile;

  model SteamGenerator
    final parameter SI.DynamicViscosity mu_SG_shell_nominal=
      Medium.dynamicViscosity(Medium.setState_ph(
        data.p_shellSide,
        data.h_lsat))
      "SG二次侧额定压力下饱和液体的名义黏度；仅用于壳侧流阻";
   replaceable package Medium_PHTS =
                          Modelica.Media.Water.StandardWater
      "一回路冷却剂介质" annotation (Dialog(enable=false));
      replaceable package Medium =
                          Modelica.Media.Water.StandardWater
      "一回路冷却剂介质" annotation (Dialog(enable=false));
    parameter Data.Data_CMT data
      "蒸汽发生器几何、初值和名义工况数据";
    final parameter SI.DynamicViscosity mu_PHTS_mean_nominal=
      Medium_PHTS.dynamicViscosity(Medium_PHTS.setState_pT(
        data.p_nominal,
        0.5*(data.T_core_inlet_nominal + data.T_core_outlet_nominal)))
      "SG一次侧额定平均温压下的名义黏度";
    parameter Real breakLargeWeight(min=0, max=1)=0
      "大破口工况权重，用于修正 SG 管侧残余换热";
    parameter Integer nV_SG(min=10, max=20)=20
      "SG一次侧、管壁和壳侧的共同轴向离散数（当前支持10或20）";
    parameter Boolean use_prescribed_recirculation=false
      "仅用于A/B诊断：true时以基线自然循环结果的平滑参考曲线规定壳侧流量"
      annotation(Evaluate=true);
    parameter Boolean use_zero_shell_static_head=false
      "仅用于B2诊断：true时取消U管壳侧分布静压高度"
      annotation(Evaluate=true);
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
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      massDynamics=system.massDynamics,
      p_start=data.p_shellSide,
      T_start=data.sat.Tsat,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (
            V=data.volume_SG_downcomer,
            dheight=data.length_lowerShell),
      nPorts_a=1,
      nPorts_b=1) annotation (Placement(transformation(
          extent={{6,6},{-6,-6}},
          rotation=180,
          origin={50,-24.5})));
    HeatExchangers.GenericDistributed_HX U_tube(
      redeclare package Material_tubeWall = Media.Solids.Inconel690,
      energyDynamics={
        Modelica.Fluid.Types.Dynamics.FixedInitial,
        system.energyDynamics,
        system.energyDynamics},
      massDynamics={system.massDynamics,system.massDynamics},
      exposeState_a_shell=true,
      exposeState_b_shell=false,
      exposeState_b_tube=true,
      port_a_shell(m_flow(start=data.m_flow_SG_recirc_nominal)),
      port_b_shell(m_flow(start=-data.m_flow_SG_recirc_nominal)),
      redeclare package Medium_shell = Medium,
      redeclare package Medium_tube = Medium_PHTS,
      redeclare model HeatTransfer_shell = SGShellHeatTransfer_Bounded (
          alpha_profile=SGAlphaProfile(nV_SG)),
      redeclare model HeatTransfer_tube = SGTubeHeatTransfer_NoViscosity (
          alpha_nominal=data.alpha_SGtube_nominal,
          alpha_min=data.alpha_SGtube_min*(1 + breakLargeWeight*(data.k_SGtube_alpha_min_large
               - 1)),
          m_flow_single_nominal=data.m_flow_SGtube_single_nominal,
          flowExponent=data.SGtube_flowExponent),
      redeclare model FlowModel_shell =
          Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_SG_shell_nominal),
      redeclare model FlowModel_tube =
          Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable_Fast
          (
          use_mu_nominal=true,
          mu_nominal=mu_PHTS_mean_nominal),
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
      m_flow_b_start_shell=-data.m_flow_SG_recirc_nominal,
      h_b_start_shell=data.h_SG_riser_start,
      h_a_start_shell=data.h_lsat,
      redeclare model Geometry =
          Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.HeatExchanger.ShellAndTubeHX
          (
          nV=nV_SG,
          nR=3,
          D_o_shell=data.diameter_SG_riser_eff,
          length_shell=data.length_lowerShell,
          dheight_shell=if use_zero_shell_static_head then 0 else
            data.length_lowerShell,
          nTubes=data.nTubes,
          dimension_tube=data.diameter_inner_SGtube,
          length_tube=data.length_SGtube,
          th_wall=data.th_SGtube)) annotation (Placement(transformation(
          extent={{13,11},{-13,-11}},
          rotation=-90,
          origin={34,-51})));

    Fluid.Volumes.BoilerDrum drum(
      redeclare package Medium = Medium,
      riserPort(m_flow(start=data.m_flow_SG_recirc_nominal)),
      downcomerPort(m_flow(start=-data.m_flow_SG_recirc_nominal)),
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      eta_sep=data.eta_SG_separator,
      p_vapor_start=data.p_shellSide,
      h_liquid_start=Medium.bubbleEnthalpy(Medium.setSat_p(data.p_shellSide)),
      h_vapor_start=data.h_vsat,
      level_start=data.level_SG_drum_start,
      portPosition_downcomer=0,
      portPosition_riser=0,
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
    SGNaturalCirculationPath SG_naturalCirculation(
      redeclare package Medium = Medium,
      m_flow_nominal=data.m_flow_SG_recirc_nominal,
      m_flow_start=data.m_flow_SG_recirc_nominal,
      dp_external_nominal=data.dp_SG_shell_external_NC_nominal,
      hydraulicInertance=
        data.length_lowerShell/data.crossArea_SG_downcomer +
        data.length_lowerShell/data.crossArea_SG_riser) if not
        use_prescribed_recirculation
      annotation (Placement(transformation(
          extent={{8,8},{-8,-8}},
          rotation=90,
          origin={66,-16})));
    TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow SG_prescribedPump(
      redeclare package Medium = Medium,
      use_input=true,
      m_flow_nominal=data.m_flow_SG_recirc_nominal)
     if use_prescribed_recirculation
      "SG A/B诊断：使用既有控制器命令直接规定壳侧再循环流量"
      annotation (Placement(transformation(
          extent={{8,8},{-8,-8}},
          rotation=90,
          origin={84,-16})));
    Modelica.Blocks.Sources.CombiTimeTable SG_prescribedFlowReference(
      table=[0,2293.25;
             400,2272.99;
             450,2275.405;
             455,2275.485;
             460,2278.975;
             465,2326.01;
             470,2274.90;
             472,2127.77;
             474,1902.93;
             476,1674.015;
             478,1457.55;
             480,1264.16;
             482,1100.6385;
             484,969.2535;
             486,872.5505;
             488,815.9325;
             490,774.029;
             492,748.143],
      columns={2},
      smoothness=Modelica.Blocks.Types.Smoothness.ContinuousDerivative,
      extrapolation=Modelica.Blocks.Types.Extrapolation.HoldLastPoint)
     if use_prescribed_recirculation
      "从真实SG自然循环基线提取的左右外循环流量平均趋势";

    outer Fluid.System   system
      annotation (Placement(transformation(extent={{-10,86},{10,106}})));
    Fluid.Interfaces.FluidPort_State port_a(redeclare package Medium =
          Medium_PHTS) annotation (Placement(transformation(rotation=0, extent={{-50,-98},
              {-30,-78}}), iconTransformation(extent={{-50,-98},{-30,-78}})));
    Fluid.Interfaces.FluidPort_Flow port_b(redeclare package Medium =
          Medium_PHTS) annotation (Placement(transformation(rotation=0, extent={{150,
              -100},{170,-80}})));
    Modelica.Blocks.Interfaces.RealInput in_m_flow
      "兼容保留的旧SG泵流量指令；当前自然循环与正式A/B参考曲线均不使用它"
      annotation (Placement(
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
  initial equation
    // 下降段是单控制体，初始化时显式消除其质量库存突变。
    // U形管壳侧必须逐个控制体消除初始质量库存突变；
    // 仅令两个外部端口流量之和为零不能约束19个内部流动面。
    downcomer_SG.port_a[1].m_flow + downcomer_SG.port_b[1].m_flow = 0;
    for i in 1:nV_SG loop
      U_tube.shell.m_flows[i] = U_tube.shell.m_flows[i + 1];
    end for;
  equation
    p_outletPlenum = SG_OutletPlenum.medium.p;
    connect(drum.riserPort, U_tube.port_b_shell) annotation (Line(points={{29.9,
            -7.2},{18,-7.2},{18,-64},{28.94,-64}}, color={0,127,255}));
    connect(SG_naturalCirculation.port_a, drum.downcomerPort) annotation (Line(points={{66,-8},
            {66,-7.2},{48.1,-7.2}}, color={0,127,255}));
    connect(SG_prescribedPump.port_a, drum.downcomerPort);
    connect(SG_InletPlenum.port_b,res_SGtubeInlet. port_b) annotation (Line(
          points={{17.6,-77.25},{25.925,-77.25}},                        color={0,
            127,255}));
    connect(downcomer_SG.port_a[1], U_tube.port_a_shell) annotation (Line(
          points={{46.4,-24.5},{32.15,-24.5},{32.15,-24},{28.94,-24},
            {28.94,-38}}, color={0,127,255}));
    connect(SG_OutletPlenum.port_a,res_SGtubeOutlet. port_b) annotation (Line(
          points={{62,-74.4},{62,-38.5},{55.85,-38.5}},                  color={0,
            127,255}));
    connect(U_tube.port_b_tube, res_SGtubeOutlet.port_a) annotation (Line(points={
            {34,-38},{42.075,-38},{42.075,-38.5},{48.15,-38.5}}, color={0,127,255}));
    connect(U_tube.port_a_tube, res_SGtubeInlet.port_a) annotation (Line(points={{
            34,-64},{34,-78},{32.575,-78},{32.575,-77.25}}, color={0,127,255}));
    connect(downcomer_SG.port_b[1], SG_naturalCirculation.port_b) annotation (Line(points={{
            53.6,-24.5},{53.6,-24},{66,-24}}, color={0,127,255}));
    connect(downcomer_SG.port_b[1], SG_prescribedPump.port_b);
    connect(SG_prescribedFlowReference.y[1], SG_prescribedPump.in_m_flow);
    connect(port_a, SG_InletPlenum.port_a) annotation (Line(points={{-40,-88},{
            -4,-88},{-4,-77.25},{10.4,-77.25}},
                                             color={0,127,255}));
    connect(port_b, SG_OutletPlenum.port_b) annotation (Line(points={{160,-90},{160,
            -86},{62,-86},{62,-81.6}}, color={0,127,255}));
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
end AP1000_SBLOCA_LetfAndRight_PumpCorrect;
