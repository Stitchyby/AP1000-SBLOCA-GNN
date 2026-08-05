within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_clean;
model AP1000_SBLOCA "Nuclear steam supply system"
  import TRANSFORM;
  extends BaseClasses.Partial_SubSystem_A(
    redeclare package Medium = Modelica.Media.Water.StandardWater,
    allowFlowReversal=system.allowFlowReversal,
    redeclare replaceable CS_Default CS,
    redeclare replaceable ED_Default ED,
    port_a_nominal(
      p=data.p_shellSide,
      h=Medium.specificEnthalpy_pT(port_a_nominal.p, data.T_inlet_shell),
      m_flow=data.m_flow_shellSide_total),
    port_b_nominal(p=data.p_shellSide, h=data.h_vsat),
    redeclare TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_clean.Data.Data_CMT data);
  package Medium_PHTS = Modelica.Media.Water.StandardWater
    "Primary heat transport system medium" annotation (Dialog(enable=false));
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
    Q_nominal=data.Q_total_th,
    redeclare model HeatTransfer =
        TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_clean.CoreHeatTransfer_NoViscosity,
    T_start_1=data.T_core_avg + 400,
    T_start_2=data.T_core_avg + 130,
    T_start_3=data.T_core_avg + 30,
    redeclare record Data_DH =
        TRANSFORM.Nuclear.ReactorKinetics.Data.DecayHeat.decayHeat_11_TRACEdefault,
    redeclare record Data_FP =
        TRANSFORM.Nuclear.ReactorKinetics.Data.FissionProducts.fissionProducts_TeIXe_U235,
    SigmaF_start=1,
    rho_input=CR_reactivity.y,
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
        extent={{6,-6},{-6,6}},
        rotation=-90,
        origin={-126,-28})));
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
        extent={{-6,6},{6,-6}},
        rotation=90,
        origin={-126,-106})));
  Fluid.Pipes.GenericPipe_MultiTransferSurface
                          DownComer(
    redeclare package Medium = Medium_PHTS,
    energyDynamics=system.energyDynamics,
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
        origin={-102,-102})));
  Fluid.FittingsAndResistances.TeeJunctionVolume
                                            PressurizerHeader(
    redeclare package Medium = Medium_PHTS,
    V=1,
    p_start(displayUnit="Pa") = data.p_nominal,
    T_start(displayUnit="K") = data.T_core_outlet_nominal)
    annotation (Placement(transformation(extent={{-50,6},{-42,14}})));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreOutlet(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        origin={-126,-46.5},
        extent={{-5.5,-5},{5.5,5}},
        rotation=90)));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreInlet(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        extent={{-5.5,-5},{5.5,5}},
        rotation=90,
        origin={-126,-88.5})));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_toHeader(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        extent={{5,-5},{-5,5}},
        rotation=180,
        origin={-60,10})));
  // Pressurizer spray system is kept physically present but forced closed for SBLOCA debugging.
  // The closed block prevents the spray source from participating in the late-time nonlinear
  // pressure/enthalpy iterations while preserving a clear spray-system placeholder in the diagram.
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
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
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
    annotation (Placement(transformation(extent={{-134,-78},{-142,-86}})));
  Fluid.Sensors.Temperature          T_Core_Outlet(redeclare package Medium =
        Modelica.Media.Water.StandardWater)
    annotation (Placement(transformation(extent={{-134,-58},{-142,-50}})));
  Modelica.Blocks.Sources.RealExpression p_pressurizer(
    y=pressurizer.drum2Phase.p)
    "pressurizer pressure"
    annotation (Placement(transformation(extent={{-132,114},{-102,134}})));

  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_fromHeader(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        extent={{5,-5},{-5,5}},
        rotation=180,
        origin={-32,10})));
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
            alpha_min=data.alpha_SGtube_min,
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
  Modelica.Blocks.Sources.RealExpression Q_total(y=coreSubchannel.kinetics.Q_total)
    "total thermal power"
    annotation (Placement(transformation(extent={{-132,98},{-88,118}})));
  // Three intact cold legs are retained as one equivalent parallel branch.
  // The historical component name "coldleg" is kept for result-file
  // compatibility; it now represents only the intact 3-leg group.
  Fluid.Pipes.GenericPipe_MultiTransferSurface coldleg(
    nParallel=data.nParallel_coldleg_intact,
    redeclare package Medium = Medium_PHTS,
    p_a_start(displayUnit="Pa") = data.p_nominal,
    p_b_start(displayUnit="Pa"),
    T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
    T_b_start(displayUnit="K"),
    m_flow_a_start=data.m_flow_coldleg_intact_start,
    exposeState_b=true,
    redeclare model Geometry =
        Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
        (
        dimension=data.dimension_coldleg,
        length=data.length_coldleg,
        nV=2)) annotation (Placement(transformation(
        extent={{6,6},{-6,-6}},
        rotation=0,
        origin={-20,-94})));
  // One physical cold leg containing the 2-inch break.
  Fluid.Pipes.GenericPipe_MultiTransferSurface coldlegBroken(
    nParallel=data.nParallel_coldleg_broken,
    redeclare package Medium = Medium_PHTS,
    p_a_start(displayUnit="Pa") = data.p_nominal,
    p_b_start(displayUnit="Pa"),
    T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
    T_b_start(displayUnit="K"),
    m_flow_a_start=data.m_flow_coldleg_broken_start,
    exposeState_b=true,
    redeclare model Geometry =
        Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
        (
        dimension=data.dimension_coldleg,
        length=data.length_coldleg,
        nV=2)) annotation (Placement(transformation(
        extent={{6,6},{-6,-6}},
        rotation=0,
        origin={-20,-106})));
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
        extent={{-6,6},{6,-6}},
        rotation=0,
        origin={-14,10})));
  PRHR_HeatSink PRHR(
    nV=hotLeg.geometry.nV,
    UA=data.UA_PRHR,
    T_sink=data.T_IRWST_start)
    "First-stage equivalent PRHR heat removal"
    annotation (Placement(transformation(extent={{-4,-6},{8,6}},
      origin={2,0})));
  Fluid.FittingsAndResistances.TeeJunctionVolume coldLegSplit(
    redeclare package Medium = Medium_PHTS,
    V=0.05,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal)
    "Small physical split volume from the equivalent four-pump discharge";
  Fluid.FittingsAndResistances.TeeJunctionVolume coldLegMerge(
    redeclare package Medium = Medium_PHTS,
    V=0.05,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal)
    "Small physical merge volume for the broken and intact cold-leg branches";
  Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegBroken(
      redeclare package Medium = Medium_PHTS, R=data.R_coldleg_broken)
    "Balancing resistance for the single broken cold leg"
    annotation (Placement(transformation(
        origin={8,-106},
        extent={{-5.5,-5},{5.5,5}},
        rotation=180)));
  Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegIntact(
      redeclare package Medium = Medium_PHTS, R=data.R_coldleg_intact)
    "Balancing resistance for the three intact cold legs"
    annotation (Placement(transformation(
        origin={8,-94},
        extent={{-5.5,-5},{5.5,5}},
        rotation=180)));
  Fluid.FittingsAndResistances.SpecifiedResistance res_hotLeg(redeclare package
      Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal) annotation (
      Placement(transformation(
        origin={2,10},
        extent={{5.5,-5},{-5.5,5}},
        rotation=180)));

protected
  final parameter SI.Pressure p_units = 1;
    //============================CMT=======================================
    // ===== CMT 系统组件 =====

  // CMT 顶部压力平衡不再使用真实 PBL 质量流动支路。
  // 调试稳定版：CMT.p_surface 使用带上下限的稳压器压力信号，避免在破口/ADS强瞬态中
  // coldBreak_Junction 的求解迭代值进入负压或过高压力，导致 IF97 物性越界。
  // CMT 注射管线分支点（接下降段）
public
  Fluid.FittingsAndResistances.TeeJunctionVolume Mix_INJ_Junction(
    redeclare package Medium = Medium_PHTS,
    V=5,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal) annotation (Placement(transformation(
        extent={{4,-4},{-4,4}},
        rotation=0,
        origin={-72,-88})));

  // CMT 本体：简化稳妥版单端口高位水箱
  //
  // ExpansionTank_1Port 使用 p_surface 作为上部气空间/液面压力。
  // 底部端口压力为：
  //   port.p = p_surface + rho*g*level + rho*g*dheight
  // 这里 level_start=data.length_CMT 表示 CMT 初始充满水；
  // dheight=32.6-data.length_CMT 表示 CMT 安装标高中除罐内水位之外的等效高差。
  TRANSFORM.Fluid.Volumes.ExpansionTank_1Port CMT(
    redeclare package Medium = Medium_PHTS,
    A=data.nCMT_equiv*data.crossArea_CMT,
    V0=0,
    p_start=data.p_nominal,
    p_surface=noEvent(min(data.p_nominal, max(1e5, p_pressurizer.y))),
    level_start=data.length_CMT,
    T_start=data.T_CMT_start,
    massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
    use_fixed_h=true,
    dheight=15)
    annotation (Placement(transformation(
        extent={{-6,-6},{6,6}},
        rotation=0,
        origin={-80,-26})));
  Modelica.Blocks.Sources.RealExpression CMT_Level(y=CMT.level) "CMT Level"
    annotation (Placement(transformation(extent={{-128,74},{-98,94}})));
  Modelica.Blocks.Sources.RealExpression CMT_MassFraction(
    y=noEvent(max(0, min(1, CMT.m/data.CMT_m_initial))))
    "Robust CMT inventory signal for ADS actuation"
    annotation (Placement(transformation(extent={{-128,52},{-98,72}})));
  Modelica.Blocks.Sources.RealExpression ACC_MassFraction(
    y=ACC.massFraction)
    "Finite accumulator remaining-water fraction"
    annotation (Placement(transformation(extent={{-128,30},{-98,50}})));

  // 注射管线阀门（稳态关闭）
  TRANSFORM.Fluid.Valves.ValveIncompressible CMT_INJ_Valve(
    redeclare package Medium = Medium_PHTS,
    allowFlowReversal=false,
    checkValve=true,
    dp_nominal=data.dp_CMT_nominal,
    m_flow_nominal=data.m_flow_CMT_nominal,
    rho_nominal=Medium_PHTS.density(data.CMT_state_start)) annotation (Placement(transformation(
        extent={{4,-4},{-4,4}},
        rotation=90,
        origin={-80,-42})));

  // 注射管线阻力
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_CMT_INJ(
      redeclare package Medium = Medium_PHTS, R=data.R_CMT_injection)
    annotation (Placement(transformation(
        extent={{4,-4},{-4,4}},
        rotation=90,
        origin={-80,-58})));

  // ============================
  // ACC finite-inventory injection model
  // ============================
  // The two paper accumulators are represented by one equivalent component.
  // Water inventory is finite and nitrogen pressure follows a polytropic law.

  // CMT, ACC, and IRWST share one safety injection connection.
  // ports_b[1]: CMT injection branch
  // ports_b[2]: ACC injection branch
  // ports_b[3]: IRWST gravity-injection branch
  // port_a    : common injection point to the original CMT_INJ_Junction
  TRANSFORM.Fluid.FittingsAndResistances.MultiPort SI_MultiPort(
    redeclare package Medium = Medium_PHTS, nPorts_b=3)
    annotation (Placement(transformation(
        extent={{-4,-8},{4,8}},
        rotation=90,
        origin={-72,-74})));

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
        rotation=-90,
        origin={-64,-16})));

  TRANSFORM.Fluid.Valves.ValveIncompressible ACC_Valve(
    redeclare package Medium = Medium_PHTS,
    allowFlowReversal=false,
    checkValve=true,
    dp_nominal=data.dp_ACC_nominal,
    m_flow_nominal=data.m_flow_ACC_nominal,
    rho_nominal=ACC.rho_start)
    annotation (Placement(transformation(
        extent={{-4,4},{4,-4}},
        rotation=-90,
        origin={-64,-34})));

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
    "Finite atmospheric IRWST inventory with gravity head"
    annotation (Placement(transformation(
        extent={{-6,-6},{6,6}},
        rotation=-90,
        origin={-52,-54})));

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
    "Equivalent parallel IRWST isolation and check-valve paths"
    annotation (Placement(transformation(
        extent={{-4,4},{4,-4}},
        rotation=-90,
        origin={-52,-70})));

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
    riseTime=20,
    leakageOpening=1e-5)
    annotation (Placement(transformation(
        extent={{-6,6},{6,-6}},
        rotation=90,
        origin={-2,38})));

  Modelica.Fluid.Sources.Boundary_pT containment_ADS_sink(
    redeclare package Medium = Medium_PHTS,
    p=101325,
    T=data.T_CMT_start,
    nPorts=1)
    annotation (Placement(transformation(
        extent={{6,-6},{-6,6}},
        rotation=90,
        origin={-2,70})));

  // CMT 注入阀由 actuatorBus.CMT_INJ_opening 控制；PBL 已简化为压力信号。
  Fluid.FittingsAndResistances.SpecifiedResistance res_downcomer(redeclare
      package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        origin={-34,-100.5},
        extent={{-5.5,-5},{5.5,5}},
        rotation=180)));
  Fluid.Sensors.MassFlowRate massFlowRate(redeclare package Medium = Medium)
    annotation (Placement(transformation(extent={{-6,6},{6,-6}},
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
  Fluid.Sensors.MassFlowRate massFlowRate1(redeclare package Medium = Medium)
    annotation (Placement(transformation(extent={{96,8},{108,20}})));
  Fluid.Machines.Pump_SimpleMassFlow pump_SimpleMassFlow(
    redeclare package Medium = Medium,
    m_flow_nominal=data.m_flow_shellSide_total,
    use_input=true)                                 annotation (Placement(
        transformation(
        extent={{8,8},{-8,-8}},
        rotation=90,
        origin={66,-16})));
  TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow pump_SimpleMassFlow1(redeclare
      package Medium = Medium,
    use_input=true,
    m_flow_nominal=data.m_flow_shellSide_total)
                                               annotation (Placement(
        transformation(
        extent={{-10,10},{10,-10}},
        rotation=90,
        origin={88,-26})));
  TRANSFORM.Fluid.Machines.Pump_nParallel Pump(
    redeclare package Medium = Medium_PHTS,
    use_input=true,
    m_flow_single_nominal=data.m_flow_single_nominal,
    nParallel=data.nParallel_pump)
    annotation (Placement(transformation(extent={{50,-110},{30,-90}})));
  Modelica.Blocks.Routing.RealPassThrough RCP_flow_command
    "Read the requested RCP flow from the expandable actuator bus";
  Modelica.Blocks.Sources.RealExpression RCP_flow_suction_limited(
    y=max(
      RCP_flow_command.y,
      0.15*data.m_flow_single_nominal)*noEvent(min(
      1,
      max(
        0,
        (SG_OutletPlenum.medium.p - data.p_RCP_suction_min)/
        data.dp_RCP_suction_band))))
    "Smoothly suppress prescribed RCP flow as suction pressure approaches vacuum";
  // ============================
  // Cold leg small break model
  // ============================

  Fluid.FittingsAndResistances.TeeJunctionVolume coldBreak_Junction(
    redeclare package Medium = Medium_PHTS,
    V=5,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal)
    annotation (Placement(transformation(extent={{4,4},{-4,-4}},
        rotation=-90,
        origin={0,-100})));
  Fluid.FittingsAndResistances.TeeJunctionVolume coldBreakDischargeSplit(
    redeclare package Medium = Medium_PHTS,
    V=0.05,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal)
    annotation (Placement(transformation(extent={{4,4},{-4,-4}},
        rotation=-90,
        origin={4,-110})));

  // First physical break model:
  //   m_flow ~= Cd*A_break*sqrt(2*rho*dpEff)
  // ValveVaporizing limits dpEff when flashing at the vena contracta causes
  // choked discharge. This is suitable for the initial subcooled-liquid and
  // flashing stages. A dedicated two-phase critical-flow correlation is still
  // required once the break inlet itself contains appreciable vapor.
  // A blended parallel branch keeps the early flashing model but prevents the
  // break flow from collapsing unrealistically after the inlet approaches
  // saturation.
  TRANSFORM.Fluid.Valves.ValveVaporizing coldBreakValve(
    redeclare package Medium = Medium_PHTS,
    CvData=Modelica.Fluid.Types.CvTypes.Av,
    Av=data.Av_break,
    allowFlowReversal=false,
    checkValve=true,
    dp_nominal=data.p_nominal - 101325,
    m_flow_nominal=data.m_flow_break_regularization,
    Fl_nominal=0.9) annotation (Placement(transformation(
        extent={{-5,5},{5,-5}},
        rotation=-90,
        origin={0,-121})));
  TRANSFORM.Fluid.Valves.ValveIncompressible coldBreakValve_twoPhase(
    redeclare package Medium = Medium_PHTS,
    CvData=Modelica.Fluid.Types.CvTypes.Av,
    Av=data.k_break_twophase_Av*data.Av_break,
    allowFlowReversal=false,
    checkValve=true,
    dp_nominal=data.p_nominal - 101325,
    m_flow_nominal=data.m_flow_break_regularization) annotation (Placement(
        transformation(
        extent={{-5,5},{5,-5}},
        rotation=-90,
        origin={10,-121})));

  Modelica.Fluid.Sources.Boundary_pT containmentSink(
    redeclare package Medium = Medium_PHTS,
    p=101325,
    T=322.15,
    nPorts=2)
    annotation (Placement(transformation(extent={{-5,-5},{5,5}},
        rotation=180,
        origin={24,-129})));
  Modelica.Blocks.Sources.RealExpression T_sat_hotLeg(y=
        Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - 273.15)
    annotation (Placement(transformation(extent={{-150,8},{-122,24}})));

  Modelica.Blocks.Sources.RealExpression subcool_hotLeg(y=
        Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - hotLeg.mediums[
        1].T)
    annotation (Placement(transformation(extent={{-150,-10},{-122,6}})));
  Modelica.Blocks.Sources.RealExpression coldLegBrokenFlowUpstream(
    y=coldlegBroken.port_a.m_flow)
    "Flow entering the single broken cold leg"
    annotation (Placement(transformation(extent={{92,-106},{122,-90}})));
  Modelica.Blocks.Sources.RealExpression coldLegBrokenFlowToDowncomer(
    y=-coldBreak_Junction.port_2.m_flow)
    "Flow remaining in the broken leg after break discharge"
    annotation (Placement(transformation(extent={{92,-126},{122,-110}})));
  Modelica.Blocks.Sources.RealExpression T_sat_breakInlet(
    y=Medium_PHTS.saturationTemperature(coldBreak_Junction.medium.p) - 273.15)
    annotation (Placement(transformation(extent={{-150,-28},{-122,-12}})));
  Modelica.Blocks.Sources.RealExpression subcool_breakInlet(
    y=Medium_PHTS.saturationTemperature(coldBreak_Junction.medium.p) -
      coldBreak_Junction.medium.T)
    annotation (Placement(transformation(extent={{-150,-46},{-122,-30}})));
  Modelica.Blocks.Sources.RealExpression breakFlashWeightSubcool(
    y=noEvent(max(0, min(1,
      (subcool_breakInlet.y - data.break_subcool_low)/
      max(1e-3, data.break_subcool_high - data.break_subcool_low)))))
    annotation (Placement(transformation(extent={{-110,-46},{-82,-30}})));
  Modelica.Blocks.Sources.RealExpression breakTwoPhasePressureEnable(
    y=noEvent(max(0, min(1,
      (data.break_twophase_p_high - p_pressurizer.y)/
      max(1.0, data.break_twophase_p_high - data.break_twophase_p_low)))))
    annotation (Placement(transformation(extent={{-110,-64},{-82,-48}})));
  Modelica.Blocks.Sources.RealExpression breakTwoPhaseWeight(
    y=(1 - breakFlashWeightSubcool.y)*breakTwoPhasePressureEnable.y)
    annotation (Placement(transformation(extent={{-76,-64},{-48,-48}})));
  Modelica.Blocks.Sources.RealExpression breakFlashWeight(
    y=1 - breakTwoPhaseWeight.y)
    annotation (Placement(transformation(extent={{-76,-46},{-48,-30}})));
  Modelica.Blocks.Math.Product coldBreakVaporizingOpening
    annotation (Placement(transformation(extent={{-36,-118},{-28,-110}})));
  Modelica.Blocks.Math.Product coldBreakTwoPhaseOpening
    annotation (Placement(transformation(extent={{-36,-130},{-28,-122}})));
  Modelica.Blocks.Sources.RealExpression coldLegIntactFlowTotal(
    y=coldleg.port_a.m_flow)
    "Total flow through the three intact cold legs"
    annotation (Placement(transformation(extent={{126,-106},{156,-90}})));
  Modelica.Blocks.Sources.RealExpression coldLegPerLegFlowDifference(
    y=coldleg.port_a.m_flow/data.nParallel_coldleg_intact +
      coldBreak_Junction.port_2.m_flow/data.nParallel_coldleg_broken)
    "Intact per-leg flow minus broken-leg downstream flow"
    annotation (Placement(transformation(extent={{126,-126},{156,-110}})));
  TRANSFORM.Fluid.Valves.ValveLinear pzrLiquidSurgeValve(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=true,
      dp_nominal=1e5,
      m_flow_nominal=1e5) annotation (Placement(
        transformation(
        extent={{5,-5},{-5,5}},
        rotation=90,
        origin={-46,23})));
  TRANSFORM.Fluid.Valves.ValveLinear pzrVaporEqualizationValve(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=true,
      dp_nominal=1e5,
      m_flow_nominal=2e4)
    "Vapor-space pressure communication after the liquid surge inventory is depleted"
    annotation (Placement(transformation(
        extent={{5,-5},{-5,5}},
        rotation=90,
        origin={-38,23})));
  TRANSFORM.Fluid.FittingsAndResistances.MultiPort pzrPhaseSelector(
    redeclare package Medium = Medium_PHTS,
    nPorts_b=2)
    "Combines the mutually complementary liquid and vapor pressurizer paths"
    annotation (Placement(transformation(
        extent={{-4,-7},{4,7}},
        rotation=90,
        origin={-42,10})));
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
        TRANSFORM.Fluid.Volumes.BaseClasses.BaseDrum.DrumTypes.SimpleCylinder (
          r_1=0.5*data.dimension_pzr, h_1=data.length_pzr),
    V_wall=Modelica.Constants.pi*((0.5*data.dimension_pzr + data.th_pzr)^2 - (0.5
        *data.dimension_pzr)^2)*data.length_pzr,
    rho_wall=7000,
    Vfrac_liquid_start=data.Vfrac_liquid_pzr,
    p_start(displayUnit="Pa") = data.p_nominal)
    annotation (Placement(transformation(extent={{-52,34},{-40,48}})));

  TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.Temperature
                                                          Temp_walLiquid(T=data.T_core_avg)
    annotation (Placement(transformation(extent={{-26,37},{-34,45}})));
  TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.HeatFlow
                                                       liquidHeater(use_port=true)
              annotation (Placement(transformation(extent={{-66,32},{-60,38}})));
  Modelica.Blocks.Sources.Constant vaporHeaterSource(k=0)
    annotation (Placement(transformation(extent={{-80,42},{-71,51}})));
  TRANSFORM.HeatAndMassTransfer.BoundaryConditions.Heat.HeatFlow
                                                       vaporHeater(use_port=true)
              annotation (Placement(transformation(extent={{-66,44},{-60,50}})));
  Modelica.Fluid.Sources.MassFlowSource_h spray(
    h=400e3,
    m_flow=0,
    redeclare package Medium = Medium_PHTS,
    use_m_flow_in=false,
    nPorts=1)
    annotation (Placement(transformation(extent={{-4,-4},{4,4}},
        rotation=-90,
        origin={-50,80})));
  TRANSFORM.Fluid.Valves.ValveLinear PZR_sprayBlockValve(
    redeclare package Medium = Medium_PHTS,
    dp_nominal=1e5,
    m_flow_nominal=1e-3)
    "Numerically closed isolation valve for the pressurizer spray line"
    annotation (Placement(transformation(
        extent={{-4,4},{4,-4}},
        rotation=-90,
        origin={-49,67})));
  Modelica.Blocks.Sources.Constant PZR_spray_closed(k=1e-6)
    "Near-zero command signal: keep pressurizer spray valve numerically closed without singular zero opening"
    annotation (Placement(transformation(extent={{-70,61},{-58,73}})));
  TRANSFORM.Fluid.Valves.ValveVaporizing ADS123_Valve(
    redeclare package Medium = Medium_PHTS,
    CvData=Modelica.Fluid.Types.CvTypes.Av,
    Av=data.Av_ADS123,
    allowFlowReversal=false,
    checkValve=true,
    dp_nominal=data.dp_ADS123_nominal,
    m_flow_nominal=data.m_flow_ADS123_valve_nominal,
    filteredOpening=true,
    riseTime=10,
    leakageOpening=1e-5)
    annotation (Placement(transformation(extent={{-28,64},{-36,72}})));
  Modelica.Fluid.Sources.Boundary_pT IRWST_ADS_sink(
    redeclare package Medium = Medium_PHTS,
    p=data.p_IRWST_surface,
    T=data.T_IRWST_start,
    nPorts=1)
    "Low-pressure sink for ADS-1/2/3 discharge"
    annotation (Placement(transformation(
        extent={{5,-5},{-5,5}},
        rotation=90,
        origin={-32,84})));
  final parameter SI.Mass pzr_m_liquid_initial=data.V_water_pzr_nominal*
      Medium_PHTS.bubbleDensity(Medium_PHTS.setSat_p(data.p_nominal));
  Modelica.Blocks.Sources.RealExpression pzrLiquidInventoryFraction(
    y=noEvent(pressurizer.drum2Phase.m_liquid/pzr_m_liquid_initial))
    annotation (Placement(transformation(extent={{-118,72},{-88,88}})));
  Modelica.Blocks.Sources.RealExpression pzrLiquidGuardRaw(
    y=noEvent(max(0, min(1,
      (pzrLiquidInventoryFraction.y - data.pzr_liquid_guard_close_frac)/
      (data.pzr_liquid_guard_open_frac - data.pzr_liquid_guard_close_frac)))))
    annotation (Placement(transformation(extent={{-84,72},{-54,88}})));
  Modelica.Blocks.Sources.RealExpression pzrLiquidSurgeOpening(
    y=pzrLiquidGuardRaw.y*pzrLiquidGuardRaw.y*
      (3 - 2*pzrLiquidGuardRaw.y))
    annotation (Placement(transformation(extent={{-50,56},{-20,72}})));
  Modelica.Blocks.Sources.RealExpression pzrVaporEqualizationOpening(
    y=1 - pzrLiquidSurgeOpening.y)
    annotation (Placement(transformation(extent={{-50,76},{-20,92}})));
equation

  connect(coreSubchannel.port_a, res_coreInlet.port_b)
    annotation (Line(points={{-126,-75},{-126,-84.65}},
                                                      color={0,127,255}));
  connect(PressurizerHeader.port_1, res_toHeader.port_b)
    annotation (Line(points={{-50,10},{-56.5,10}}, color={0,127,255}));
  // Pressurizer spray system closed for this SBLOCA debug configuration.
  connect(PressurizerHeader.port_2, res_fromHeader.port_a)
    annotation (Line(points={{-42,10},{-35.5,10}}, color={0,127,255}));
  connect(coreSubchannel.port_b, res_coreOutlet.port_a)
    annotation (Line(points={{-126,-61},{-126,-50.35}},
                                                      color={0,127,255}));
  connect(T_Core_Outlet.port, res_coreOutlet.port_a) annotation (Line(points={{-138,
          -58},{-134,-58},{-134,-50.35},{-126,-50.35}},
                                        color={0,127,255}));
  connect(core_outletPlenum.port_a, res_coreOutlet.port_b)
    annotation (Line(points={{-126,-31.6},{-126,-42.65}},
                                                     color={0,127,255}));
  connect(res_coreInlet.port_a, core_inletPlenum.port_b)
    annotation (Line(points={{-126,-92.35},{-126,-102.4}},
                                                        color={0,127,255}));
  connect(DownComer.port_b, core_inletPlenum.port_a) annotation (Line(points={{-102,
          -108},{-102,-116},{-126,-116},{-126,-109.6}},
                                                 color={0,127,255}));
  connect(core_outletPlenum.port_b, res_toHeader.port_a) annotation (Line(
        points={{-126,-24.4},{-126,10},{-63.5,10}},
                                                 color={0,127,255}));
  connect(res_fromHeader.port_b, hotLeg.port_a)
    annotation (Line(points={{-28.5,10},{-20,10}},color={0,127,255}));
  connect(res_SGshellOutlet1.port_a, drum.steamPort) annotation (Line(points={{76.15,
          14.5},{52,14.5},{52,14.64},{48.1,14.64}},
                                      color={0,127,255}));
  connect(drum.riserPort, res_SGshellOutlet.port_b) annotation (Line(points={{29.9,
          -7.2},{29.9,-10},{18,-10},{18,-17.65}},  color={0,127,255}));
  connect(pump_SimpleMassFlow.port_a, drum.downcomerPort)
    annotation (Line(points={{66,-8},{66,-7.2},{48.1,-7.2}},
                                                      color={0,127,255}));
  connect(massFlowRate.port_b, drum.feedwaterPort)
    annotation (Line(points={{88,0},{88,4},{52,4}},     color={0,127,255}));
  connect(res_SGshellOutlet1.port_b, massFlowRate1.port_a) annotation (Line(
        points={{83.85,14.5},{84.925,14.5},{84.925,14},{96,14}},
                                                 color={0,127,255}));
  connect(massFlowRate1.port_b, port_b) annotation (Line(points={{108,14},{122,14},
          {122,40}},         color={0,127,255}));
  connect(massFlowRate.port_a, pump_SimpleMassFlow1.port_b)
    annotation (Line(points={{88,-12},{88,-16}},color={0,127,255}));
  connect(pump_SimpleMassFlow1.port_a, port_a)
    annotation (Line(points={{88,-36},{88,-40},{120,-40}},
                                                  color={0,127,255}));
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
  connect(res_hotLeg.port_b, SG_InletPlenum.port_a) annotation (Line(points={{5.85,10},
          {8,10},{8,-77.25},{10.4,-77.25}},                       color={0,127,255}));
  connect(T_Core_Inlet.port, res_coreInlet.port_b) annotation (Line(points={{-138,
          -78},{-134,-78},{-134,-84.65},{-126,-84.65}},
                                                     color={0,127,255}));
  connect(SG_OutletPlenum.port_b, Pump.port_a) annotation (Line(points={{62,-81.6},
          {62,-100},{50,-100}}, color={0,127,255}));
  connect(Pump.port_b, coldLegSplit.port_1)
    annotation (Line(points={{30,-100},{20,-100}}, color={0,127,255}));
  connect(coldLegSplit.port_2, res_coldLegBroken.port_a)
    annotation (Line(points={{16,-102},{8,-102},{8,-106},{4.5,-106}},
      color={0,127,255}));
  connect(res_coldLegBroken.port_b, coldlegBroken.port_a)
    annotation (Line(points={{4.15,-106},{-14,-106}}, color={0,127,255}));
  connect(coldlegBroken.port_b, coldBreak_Junction.port_1)
    annotation (Line(points={{-26,-106},{-26,-104},{-8.88178e-16,-104}},
      color={0,127,255}));
  connect(coldLegSplit.port_3, res_coldLegIntact.port_a)
    annotation (Line(points={{16,-98},{8,-98},{8,-94},{4.5,-94}},
      color={0,127,255}));
  connect(res_coldLegIntact.port_b, coldleg.port_a)
    annotation (Line(points={{4.15,-94},{-14,-94}}, color={0,127,255}));
  connect(CMT.port, CMT_INJ_Valve.port_a)
    annotation (Line(points={{-80,-31.04},{-80,-38}}, color={0,127,255}));
  connect(res_CMT_INJ.port_a, CMT_INJ_Valve.port_b)
    annotation (Line(points={{-80,-55.2},{-80,-46}}, color={0,127,255}));
  connect(hotLeg.port_a, ADS4_Valve.port_a)
    annotation (Line(points={{-20,10},{-24,10},{-24,26},{-2,26},{-2,32}},
                                                 color={0,127,255}));
  connect(Mix_INJ_Junction.port_2, DownComer.port_a) annotation (Line(points={{-76,
          -88},{-102,-88},{-102,-96}}, color={0,127,255}));
  connect(coldleg.port_b, coldLegMerge.port_1)
    annotation (Line(points={{-26,-94},{-30,-94},{-30,-98}},
      color={0,127,255}));
  connect(coldBreak_Junction.port_2, coldLegMerge.port_2)
    annotation (Line(points={{8.88178e-16,-96},{-30,-96},{-30,-102}},
      color={0,127,255}));
  connect(coldLegMerge.port_3, res_downcomer.port_a)
    annotation (Line(points={{-34,-100},{-30.15,-100},{-30.15,-100.5}},
      color={0,127,255}));
  connect(steamGenerator.port_a_tube, res_SGtubeInlet.port_a) annotation (Line(
        points={{34,-64},{34,-78},{32.575,-78},{32.575,-77.25}},
                                                        color={0,127,255}));
  connect(coldBreak_Junction.port_3, coldBreakDischargeSplit.port_1)
    annotation (Line(points={{-4,-100},{-4,-104},{4,-104},{4,-110}},
      color={0,127,255}));
  connect(coldBreakDischargeSplit.port_2, coldBreakValve.port_a)
    annotation (Line(points={{0,-112},{0,-116}}, color={0,127,255}));
  connect(coldBreakDischargeSplit.port_3, coldBreakValve_twoPhase.port_a)
    annotation (Line(points={{8,-112},{10,-112},{10,-116}}, color={0,127,255}));
  connect(coldBreakValve.port_b, containmentSink.ports[1])
    annotation (Line(points={{-8.88178e-16,-126},{0,-126},{0,-129},{19,-129}},
                                                 color={0,127,255}));
  connect(coldBreakValve_twoPhase.port_b, containmentSink.ports[2])
    annotation (Line(points={{10,-126},{10,-128},{19,-128},{19,-129}},
      color={0,127,255}));
  connect(Mix_INJ_Junction.port_1, res_downcomer.port_b) annotation (Line(
        points={{-68,-88},{-44,-88},{-44,-100.5},{-37.85,-100.5}}, color={0,127,
          255}));
  connect(res_CMT_INJ.port_b, SI_MultiPort.ports_b[1]) annotation (Line(points={{-80,
          -60.8},{-80,-70},{-70.9333,-70}},   color={0,127,255}));
  connect(Temp_walLiquid.port,pressurizer. heatTransfer_wall)
    annotation (Line(points={{-34,41},{-40,41}},          color={191,0,0}));
  connect(pressurizer.surgePort,pzrLiquidSurgeValve.port_a)
    annotation (Line(points={{-46,34},{-46,28}},   color={0,127,255}));
  connect(vaporHeater.port,pressurizer. vaporHeater) annotation (Line(points={{-60,47},
          {-60,43.8},{-52,43.8}},              color={191,0,0}));
  connect(liquidHeater.port,pressurizer. liquidHeater) annotation (Line(points={{-60,35},
          {-60,38.2},{-52,38.2}},                          color={191,0,0}));
  connect(PZR_sprayBlockValve.port_b,pressurizer. sprayPort) annotation (Line(points={{-49,63},
          {-49,48.5},{-49.6,48.5},{-49.6,48}},
                                          color={0,127,255}));
  connect(pressurizer.reliefPort, ADS123_Valve.port_a)
    annotation (Line(points={{-42.4,48},{-42.4,68},{-28,68}},
      color={0,127,255}));
  connect(ADS123_Valve.port_b, IRWST_ADS_sink.ports[1])
    annotation (Line(points={{-36,68},{-24,68},{-24,79},{-32,79}},
      color={0,127,255}));
  connect(vaporHeaterSource.y,vaporHeater. Q_flow_ext) annotation (Line(points={{-70.55,
          46.5},{-70.55,47},{-64.2,47}},                 color={0,0,127}));
  connect(PZR_spray_closed.y, PZR_sprayBlockValve.opening)
    annotation (Line(points={{-57.4,67},{-52.2,67}}, color={0,0,127}));
  connect(PZR_sprayBlockValve.port_a, spray.ports[1])
    annotation (Line(points={{-49,71},{-49,76},{-50,76}}, color={0,127,255}));
  connect(pzrLiquidSurgeValve.port_b, pzrPhaseSelector.ports_b[1])
    annotation (Line(points={{-46,18},{-46,14},{-41.3,14}},
      color={0,127,255}));
  connect(pressurizer.reliefPort, pzrVaporEqualizationValve.port_a)
    annotation (Line(points={{-42.4,48},{-38,48},{-38,28}},
      color={0,127,255}));
  connect(pzrVaporEqualizationValve.port_b, pzrPhaseSelector.ports_b[2])
    annotation (Line(points={{-38,18},{-38,14},{-42.7,14}},
      color={0,127,255}));
  connect(pzrPhaseSelector.port_a, PressurizerHeader.port_3)
    annotation (Line(points={{-42,6},{-42,10},{-42,14},{-46,14}},
                                                color={0,127,255}));
  connect(pzrLiquidSurgeOpening.y, pzrLiquidSurgeValve.opening)
    annotation (Line(points={{-18.5,64},{-12,64},{-12,23},{-50,23}},
      color={0,0,127}, pattern=LinePattern.Dash));
  connect(pzrVaporEqualizationOpening.y, pzrVaporEqualizationValve.opening)
    annotation (Line(points={{-18.5,84},{-8,84},{-8,30},{-42,30},{-42,23}},
      color={0,0,127}, pattern=LinePattern.Dash));
  connect(hotLeg.port_b, res_hotLeg.port_a)
    annotation (Line(points={{-8,10},{-1.85,10}}, color={0,127,255}));
  connect(hotLeg.heatPorts[:, 1], PRHR.ports)
    annotation (Line(points={{-14,7},{-14,0},{-2,0}},
      color={191,0,0}));
  connect(actuatorBus.PRHR_opening, PRHR.opening)
    annotation (Line(points={{30.1,100.1},{150,100.1},{150,0},{11.2,0}},
      color={111,216,99}, pattern=LinePattern.Dash, thickness=0.5));
  connect(containment_ADS_sink.ports[1], ADS4_Valve.port_b)
    annotation (Line(points={{-2,64},{-2,44}}, color={0,127,255}));
  connect(SI_MultiPort.port_a, Mix_INJ_Junction.port_3)
    annotation (Line(points={{-72,-78},{-72,-84}}, color={0,127,255}));
  connect(ACC.port, ACC_Valve.port_a)
    annotation (Line(points={{-70,-16},{-70,-24},{-64,-24},{-64,-30}},
                                                   color={0,127,255}));
  connect(ACC_Valve.port_b, SI_MultiPort.ports_b[2]) annotation (Line(points={{-64,-38},
          {-64,-70},{-72,-70}},        color={0,127,255}));
  connect(IRWST.port, IRWST_Valve.port_a)
    annotation (Line(points={{-57.04,-54},{-57.04,-60},{-52,-60},{-52,-66}},
                                                   color={0,127,255}));
  connect(IRWST_Valve.port_b, SI_MultiPort.ports_b[3])
    annotation (Line(points={{-52,-74},{-60,-74},{-60,-70},{-73.0667,-70}},
      color={0,127,255}));
  connect(res_SGshellOutlet.port_a, steamGenerator.port_b_shell) annotation (
      Line(points={{18,-25.35},{18,-64},{28.94,-64}}, color={0,127,255}));
  connect(downcomer_SG.port_b[1], pump_SimpleMassFlow.port_b) annotation (Line(
        points={{53.6,-24.5},{53.6,-24},{66,-24}}, color={0,127,255}));
  connect(actuatorBus.FWpump_m_flow, pump_SimpleMassFlow1.in_m_flow)
    annotation (Line(
      points={{30.1,100.1},{156,100.1},{156,-26},{95.3,-26}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.RCPpump_m_flow, RCP_flow_command.u)
    annotation (Line(points={{30.1,100.1},{146,100.1},{146,-84},{42,-84}},
      color={111,216,99}, pattern=LinePattern.Dash, thickness=0.5));
  connect(RCP_flow_suction_limited.y, Pump.in_m_flow) annotation (Line(
      points={{40,-88},{40,-92.7}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.SGpump_m_flow, pump_SimpleMassFlow.in_m_flow) annotation (
     Line(
      points={{30.1,100.1},{30.1,100},{156,100},{156,-16},{71.84,-16}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.reactivity_ControlRod, CR_reactivity.u) annotation (Line(
      points={{30.1,100.1},{59.4,100.1},{59.4,115}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.Q_flow_liquidHeater, liquidHeater.Q_flow_ext) annotation (
     Line(
      points={{30.1,100.1},{-150,100.1},{-150,35},{-64.2,35}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.CMT_INJ_opening, CMT_INJ_Valve.opening) annotation (Line(
      points={{30.1,100.1},{-150,100.1},{-150,-42},{-83.2,-42}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.ACC_opening, ACC_Valve.opening) annotation (Line(
      points={{30.1,100.1},{30.1,100},{-150,100},{-150,-34},{-67.2,-34}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.IRWST_opening, IRWST_Valve.opening)
    annotation (Line(points={{30.1,100.1},{-154,100.1},{-154,-70},{-55.2,-70}},
      color={111,216,99}, pattern=LinePattern.Dash, thickness=0.5));
  connect(actuatorBus.ADS123_relief_opening, ADS123_Valve.opening) annotation (Line(
      points={{30.1,100.1},{36,100.1},{36,100},{156,100},{156,78},{-32,78},{-32,
          71.2}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.ADS4_relief_opening, ADS4_Valve.opening) annotation (Line(
      points={{30.1,100.1},{30,100.1},{30,100},{156,100},{156,38},{2.8,38}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.coldBreak_opening, coldBreakVaporizingOpening.u1)
    annotation (Line(points={{30.1,100.1},{30,100.1},{30,100},{-150,100},{-150,
          -112},{-36.8,-112}}, color={111,216,99},
      pattern=LinePattern.Dash, thickness=0.5));
  connect(breakFlashWeight.y, coldBreakVaporizingOpening.u2) annotation (Line(
      points={{-80.6,-38},{-58,-38},{-58,-116.4},{-36.8,-116.4}}, color={0,0,127},
      pattern=LinePattern.Dash));
  connect(coldBreakVaporizingOpening.y, coldBreakValve.opening) annotation (
      Line(points={{-27.6,-114},{-8,-114},{-8,-121},{-4,-121}}, color={0,0,127},
      pattern=LinePattern.Dash));
  connect(actuatorBus.coldBreak_opening, coldBreakTwoPhaseOpening.u1)
    annotation (Line(points={{30.1,100.1},{30,100.1},{30,100},{-150,100},{-150,
          -124},{-36.8,-124}}, color={111,216,99},
      pattern=LinePattern.Dash, thickness=0.5));
  connect(breakTwoPhaseWeight.y, coldBreakTwoPhaseOpening.u2) annotation (Line(
      points={{-80.6,-56},{-54,-56},{-54,-128.4},{-36.8,-128.4}}, color={0,0,127},
      pattern=LinePattern.Dash));
  connect(coldBreakTwoPhaseOpening.y, coldBreakValve_twoPhase.opening)
    annotation (Line(points={{-27.6,-126},{6,-126},{6,-121}}, color={0,0,127},
      pattern=LinePattern.Dash));

  connect(sensorBus.p_pressurizer, p_pressurizer.y) annotation (Line(
      points={{-29.9,100.1},{-29.9,124},{-100.5,124}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.Q_total, Q_total.y) annotation (Line(
      points={{-29.9,100.1},{-76,100.1},{-76,108},{-85.8,108}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.T_Core_Inlet, T_Core_Inlet.T) annotation (Line(
      points={{-29.9,100.1},{-150,100.1},{-150,-82},{-140.4,-82}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.T_Core_Outlet, T_Core_Outlet.T) annotation (Line(
      points={{-29.9,100.1},{-150,100.1},{-150,-54},{-140.4,-54}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.CMT_Level, CMT_Level.y) annotation (Line(
      points={{-29.9,100.1},{-76,100.1},{-76,84},{-96.5,84}},
      color={239,82,82},
      pattern=LinePattern.Dash,
           thickness=0.5));
  connect(sensorBus.CMT_MassFraction, CMT_MassFraction.y)
    annotation (Line(points={{-29.9,100.1},{-82,100.1},{-82,62},{-96.5,62}},
      color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
  connect(sensorBus.ACC_MassFraction, ACC_MassFraction.y)
    annotation (Line(points={{-29.9,100.1},{-88,100.1},{-88,40},{-96.5,40}},
      color={239,82,82}, pattern=LinePattern.Dash, thickness=0.5));
  connect(sensorBus.m_flow_boilerDrum, massFlowRate1.m_flow) annotation (Line(
      points={{-29.9,100.1},{156,100.1},{156,16.16},{102,16.16}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.m_flow_feedWater, massFlowRate.m_flow) annotation (Line(
      points={{-29.9,100.1},{156,100.1},{156,-6},{90.16,-6}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
          annotation (
    defaultComponentName="PHS",
    Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-160,-140},{160,
            140}})),
    Icon(coordinateSystem(extent={{-160,-140},{160,140}}), graphics={
        Text(
          extent={{-94,82},{94,74}},
          lineColor={0,0,0},
          lineThickness=1,
          fillColor={255,255,237},
          fillPattern=FillPattern.Solid,
          textString="AP1000 Primary Loop"),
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
