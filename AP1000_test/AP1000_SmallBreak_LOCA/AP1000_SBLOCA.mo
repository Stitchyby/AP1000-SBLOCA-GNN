within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA;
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
        TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable,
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
        Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.Nus_SinglePhase_2Region,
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
        origin={-84,-26})));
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
        origin={-84,14})));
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
        origin={-84,-64})));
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
        origin={-66,-62})));
  Fluid.FittingsAndResistances.TeeJunctionVolume
                                            PressurizerHeader(
    redeclare package Medium = Medium_PHTS,
    V=1,
    p_start(displayUnit="Pa") = data.p_nominal,
    T_start(displayUnit="K") = data.T_core_outlet_nominal)
    annotation (Placement(transformation(extent={{-62,48},{-54,56}})));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_toPzr(R=1,
      redeclare package Medium = Medium_PHTS) annotation (Placement(
        transformation(
        extent={{5,-5},{-5,5}},
        rotation=90,
        origin={-58,61})));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreOutlet(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        origin={-84,-4.5},
        extent={{-5.5,-5},{5.5,5}},
        rotation=90)));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_coreInlet(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        extent={{-5.5,-5},{5.5,5}},
        rotation=90,
        origin={-84,-46.5})));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_toHeader(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        extent={{5,-5},{-5,5}},
        rotation=180,
        origin={-74,52})));
  Fluid.Volumes.Pressurizer_withWall
                                 pressurizer(
    cp_wall=600,
    redeclare package Medium = Medium_PHTS,
    redeclare model BulkEvaporation =
        Fluid.Volumes.BaseClasses.BaseDrum.Evaporation.ConstantTimeDelay (tau=
            15),
    redeclare model BulkCondensation =
        Fluid.Volumes.BaseClasses.BaseDrum.Condensation.ConstantTimeDelay (tau=
            15),
    redeclare model MassTransfer_VL =
        Fluid.Volumes.BaseClasses.BaseDrum.PhaseInterface.ConstantMassTransportCoefficient
        (alphaD0=0.001),
    redeclare model HeatTransfer_VL =
        Fluid.Volumes.BaseClasses.BaseDrum.PhaseInterface.ConstantHeatTransferCoefficient
        (alpha0=100),
    redeclare model HeatTransfer_WL =
        Fluid.Volumes.BaseClasses.BaseDrum.HeatTransfer.ConstantHeatTransferCoefficient,
    redeclare model HeatTransfer_WV =
        Fluid.Volumes.BaseClasses.BaseDrum.HeatTransfer.ConstantHeatTransferCoefficient,
    redeclare model DrumType =
        Fluid.Volumes.BaseClasses.BaseDrum.DrumTypes.SimpleCylinder (r_1=0.5*
            data.dimension_pzr, h_1=data.length_pzr),
    V_wall=Modelica.Constants.pi*((0.5*data.dimension_pzr + data.th_pzr)^2 - (0.5
        *data.dimension_pzr)^2)*data.length_pzr,
    rho_wall=7000,
    Vfrac_liquid_start=data.Vfrac_liquid_pzr,
    p_start(displayUnit="Pa") = data.p_nominal)
    annotation (Placement(transformation(extent={{-36,70},{-24,84}})));
  HeatAndMassTransfer.BoundaryConditions.Heat.Temperature Temp_walLiquid(T=data.T_core_avg)
    annotation (Placement(transformation(extent={{-10,73},{-18,81}})));
  HeatAndMassTransfer.BoundaryConditions.Heat.HeatFlow liquidHeater(use_port=
        true) annotation (Placement(transformation(extent={{-46,68},{-40,74}})));
  Modelica.Blocks.Sources.Constant vaporHeaterSource(k=0)
    annotation (Placement(transformation(extent={{-59,79},{-51,87}})));
  HeatAndMassTransfer.BoundaryConditions.Heat.HeatFlow vaporHeater(use_port=
        true) annotation (Placement(transformation(extent={{-46,80},{-40,86}})));
  // Pressurizer spray system is kept physically present but forced closed for SBLOCA debugging.
  // The closed block prevents the spray source from participating in the late-time nonlinear
  // pressure/enthalpy iterations while preserving a clear spray-system placeholder in the diagram.
  Modelica.Fluid.Sources.MassFlowSource_h spray(
    h=400e3,
    m_flow=0,
    nPorts=1,
    redeclare package Medium = Medium_PHTS,
    use_m_flow_in=false)
    annotation (Placement(transformation(extent={{-60,116},{-54,122}})));

  TRANSFORM.Fluid.Valves.ValveLinear PZR_sprayBlockValve(
    redeclare package Medium = Medium_PHTS,
    dp_nominal=1e5,
    m_flow_nominal=1e-3)
    "Numerically closed isolation valve for the pressurizer spray line"
    annotation (Placement(transformation(
        extent={{-4,-4},{4,4}},
        rotation=0,
        origin={-44,119})));

  Modelica.Blocks.Sources.Constant PZR_spray_closed(k=1e-6)
    "Near-zero command signal: keep pressurizer spray valve numerically closed without singular zero opening"
    annotation (Placement(transformation(extent={{-62,128},{-50,140}})));

  Modelica.Fluid.Sources.MassFlowSource_h relief(
    redeclare package Medium = Medium_PHTS,
    h=relief.Medium.dewEnthalpy(relief.Medium.setSat_p(system.p_start)),
    nPorts=1,
    use_m_flow_in=true)
    annotation (Placement(transformation(extent={{-16,116},{-22,122}})));
  Modelica.Blocks.Sources.RealExpression relief_m_flow(
    y=max(-85,
        max(-80, if pressurizer.drum2Phase.p > data.p_nominal then
          -8e-6*(pressurizer.drum2Phase.p - data.p_nominal) else 0)
        + ADS123_relief_m_flow.y))
    "Total pressurizer relief flow, including simplified ADS-1/2/3 sink";
  inner Fluid.System   system(
    m_flow_start=4712,
    p_start(displayUnit="MPa") = data.p_nominal,
    energyDynamics=Modelica.Fluid.Types.Dynamics.DynamicFreeInitial,
    T_start=565.15)
    annotation (Placement(transformation(extent={{80,110},{100,130}})));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_SGtubeOutlet(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        origin={40,-36.5},
        extent={{5.5,-5},{-5.5,5}},
        rotation=180)));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_SGtubeInlet(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        origin={17.25,-35.25},
        extent={{4.75,-4.75},{-4.75,4.75}},
        rotation=0)));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_SGshellInlet(
      redeclare package Medium = Medium, R=1*p_units/data.m_flow_shellSide_total)
    annotation (Placement(transformation(
        origin={22,13.5},
        extent={{-5.5,-5},{5.5,5}},
        rotation=0)));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_SGshellOutlet(
      redeclare package Medium = Medium, R=1*p_units/data.m_flow_shellSide_total)
    annotation (Placement(transformation(
        origin={44,28.5},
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
        origin={4,-35.25})));
  Fluid.Volumes.SimpleVolume    SG_OutletPlenum(
    redeclare package Medium = Medium_PHTS,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal,
    redeclare model Geometry =
        Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=1))
                                           annotation (Placement(transformation(
        extent={{-6,6},{6,-6}},
        rotation=0,
        origin={54,-36})));
  Fluid.Volumes.MixingVolume downcomer_SG(
    redeclare package Medium = Medium,
    energyDynamics=system.energyDynamics,
    p_start=data.p_shellSide,
    T_start=data.T_inlet_shell,
    redeclare model Geometry =
        Fluid.ClosureRelations.Geometry.Models.LumpedVolume.GenericVolume (V=
            data.volume_SG_downcomer),
    nPorts_b=1,
    nPorts_a=1) annotation (Placement(transformation(
        extent={{6,6},{-6,-6}},
        rotation=180,
        origin={34,14})));
  Fluid.Sensors.Temperature          T_Core_Inlet(redeclare package Medium =
        Modelica.Media.Water.StandardWater)
    annotation (Placement(transformation(extent={{-92,-36},{-100,-44}})));
  Fluid.Sensors.Temperature          T_Core_Outlet(redeclare package Medium =
        Modelica.Media.Water.StandardWater)
    annotation (Placement(transformation(extent={{-92,-16},{-100,-8}})));
  Modelica.Blocks.Sources.RealExpression p_pressurizer(y=pressurizer.drum2Phase.p)
    "pressurizer pressure"
    annotation (Placement(transformation(extent={{-96,128},{-84,140}})));
  Modelica.Blocks.Sources.RealExpression W_balance
    "Electricity loss/gain not accounted for in connections (e.g., heating/cooling, pumps, etc.) [W]"
    annotation (Placement(transformation(extent={{-96,118},{-84,130}})));
  Modelica.Blocks.Sources.RealExpression FuelConsumption(y=(1 + 0.169)*
        Q_total.y/(200*1.6e-13*6.022e23/0.235))
    "Approximate nuclear fuel consumption [kg/s]"
    annotation (Placement(transformation(extent={{-96,108},{-84,120}})));
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_fromHeader(
      redeclare package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        extent={{5,-5},{-5,5}},
        rotation=180,
        origin={-46,52})));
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
        Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.Nus_SinglePhase_2Region,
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
        origin={20,-9})));
  Blocks.RealExpression CR_reactivity
    annotation (Placement(transformation(extent={{-54,128},{-42,140}})));
  Modelica.Blocks.Sources.RealExpression Q_total(y=coreSubchannel.kinetics.Q_total)
    "total thermal power"
    annotation (Placement(transformation(extent={{-76,118},{-64,130}})));
  Fluid.Pipes.GenericPipe_MultiTransferSurface coldleg(
    nParallel=data.nParallel_coldleg,
    redeclare package Medium = Medium_PHTS,
    p_a_start(displayUnit="Pa") = data.p_nominal,
    p_b_start(displayUnit="Pa"),
    T_a_start(displayUnit="K") = data.T_core_inlet_nominal,
    T_b_start(displayUnit="K"),
    m_flow_a_start=data.m_flow_nominal,
    exposeState_b=true,
    redeclare model Geometry =
        Fluid.ClosureRelations.Geometry.Models.DistributedVolume_1D.StraightPipe
        (
        dimension=data.dimension_coldleg,
        length=data.length_coldleg,
        nV=2)) annotation (Placement(transformation(
        extent={{6,6},{-6,-6}},
        rotation=0,
        origin={-34,-58})));
  Fluid.Pipes.GenericPipe_MultiTransferSurface hotLeg(
    nParallel=data.nParallel_hotleg,
    redeclare package Medium = Medium_PHTS,
    p_a_start(displayUnit="Pa") = data.p_nominal,
    p_b_start(displayUnit="Pa"),
    T_b_start(displayUnit="K"),
    m_flow_a_start=data.m_flow_nominal,
    redeclare model FlowModel =
        TRANSFORM.Fluid.ClosureRelations.PressureLoss.Models.DistributedPipe_1D.TwoPhase_Developed_2Region_NumStable,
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
        origin={-30,52})));
  Fluid.FittingsAndResistances.SpecifiedResistance res_coldLeg(redeclare
      package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        origin={10,-58.5},
        extent={{-5.5,-5},{5.5,5}},
        rotation=180)));
  Fluid.FittingsAndResistances.SpecifiedResistance res_hotLeg(redeclare package
      Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal) annotation (
      Placement(transformation(
        origin={-16,52.5},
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
  Fluid.FittingsAndResistances.TeeJunctionVolume CMT_INJ_Junction(
    redeclare package Medium = Medium_PHTS,
    V=0.1,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal)
    annotation (Placement(transformation(extent={{4,-4},{-4,4}},
        rotation=0,
        origin={-82,-48})));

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
    dheight=15)
    annotation (Placement(transformation(
        extent={{-6,-6},{6,6}},
        rotation=0,
        origin={-126,20})));

  // 注射管线阀门（稳态关闭）
  TRANSFORM.Fluid.Valves.ValveLinear INJ_Valve(
    redeclare package Medium = Medium_PHTS,
    dp_nominal=1e5,
    m_flow_nominal=data.nCMT_equiv*2.5) annotation (Placement(transformation(
        extent={{4,4},{-4,-4}},
        rotation=90,
        origin={-126,2})));

  // 注射管线阻力
  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_INJ(redeclare
      package Medium = Medium_PHTS, R=(100*p_units/10)/data.nCMT_equiv) annotation (
      Placement(transformation(
        extent={{4,-4},{-4,4}},
        rotation=90,
        origin={-126,-18})));
  parameter SI.Time CMT_INJ_open_time=120
    "Ramp time for CMT injection valve opening";
  Modelica.Blocks.Sources.RealExpression CMT_INJ_opening_smooth(y=noEvent(if
        actuatorBus.CMT_INJ_opening > 0.5 then min(1, max(0, (time - 400)/
        CMT_INJ_open_time)) else 0))
    annotation (Placement(transformation(extent={{-154,-6},{-140,6}})));

  // ============================
  // ACC simplified injection model
  // ============================
  // ACC parameters are read from Data_CMT. In your current Data_CMT, p_ACC_start=9.0e6
  // is used as an early-debug pressure to let the ACC branch act before the full ADS
  // depressurization sequence is calibrated.

  // CMT and ACC share one safety injection connection to CMT_INJ_Junction.
  // ports_b[1]: CMT injection branch
  // ports_b[2]: ACC injection branch
  // port_a    : common injection point to the original CMT_INJ_Junction
  TRANSFORM.Fluid.FittingsAndResistances.MultiPort SI_MultiPort(
    redeclare package Medium = Medium_PHTS, nPorts_b=2)
    annotation (Placement(transformation(
        extent={{-4,-8},{4,8}},
        rotation=90,
        origin={-126,-42})));

  // First-stage ACC model: constant-pressure borated water source.
  // Later this can be replaced by an ExpansionTank/Drum accumulator with gas cushion.
  Modelica.Fluid.Sources.Boundary_pT ACC_source(
    redeclare package Medium = Medium_PHTS,
    p=data.p_ACC_start,
    T=data.T_CMT_start,
    nPorts=1)
    annotation (Placement(transformation(
        extent={{-6,-6},{6,6}},
        rotation=0,
        origin={-134,-86})));

  TRANSFORM.Fluid.Valves.ValveLinear ACC_Valve(
    redeclare package Medium = Medium_PHTS,
    dp_nominal=1e5,
    m_flow_nominal=data.nACC_equiv*2.5)
    annotation (Placement(transformation(
        extent={{-4,-4},{4,4}},
        rotation=0,
        origin={-116,-86})));

  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_ACC(
    redeclare package Medium = Medium_PHTS,
    R=1e4/data.nACC_equiv)
    annotation (Placement(transformation(
        extent={{-4,-4},{4,4}},
        rotation=0,
        origin={-98,-86})));

  // ACC is opened when the RCS pressure falls below the simplified ACC pressure.
  parameter SI.Pressure dp_ACC_band=2.0e6
    "Pressure band for smooth ACC valve opening";

  Modelica.Blocks.Sources.RealExpression ACC_opening(
    y=noEvent(
      if actuatorBus.CMT_INJ_opening > 0.5 then
        min(1, max(0,
          (data.p_ACC_start - SI_MultiPort.port_a.p - data.dp_ACC_check)
          / dp_ACC_band))
      else 0))
    annotation (Placement(transformation(extent={{-154,-78},{-140,-64}})));
  // ============================
  // ADS simplified depressurization model
  // ============================
  // ADS-1/2/3 equivalent path:
  //   pressurizer relief/vapor space -> ADS123_Valve -> res_ADS123 -> IRWST_ADS_sink
  // ADS-4 equivalent path:
  //   hot leg -> ADS4_Valve -> res_ADS4 -> containment_ADS_sink
  // The time trigger is only for debugging before the CMT level logic is fully calibrated.
  parameter Boolean use_ADS_time_debug=true
    "Use time trigger to debug ADS before final CMT level triggering";
  parameter SI.Time t_ADS123_debug=650
    "Debug opening time for ADS-1/2/3 equivalent valve";
  parameter SI.Time t_ADS4_debug=760
    "Debug opening time for ADS-4 equivalent valve";
  parameter Real ADS123_level_frac=0.675
    "CMT level fraction for ADS-1/2/3 equivalent actuation";
  parameter Real ADS4_level_frac=0.20
    "CMT level fraction for ADS-4 equivalent actuation";

  parameter SI.MassFlowRate ADS123_m_flow_nominal=0.5
    "Conservative equivalent ADS-1/2/3 relief mass flow for stable debugging";
  parameter SI.Time ADS_open_time=120
    "Opening ramp time for simplified ADS mass-flow sink";

  Modelica.Blocks.Sources.RealExpression ADS123_opening(
    y=noEvent(
        if actuatorBus.CMT_INJ_opening > 0.5 and
           ((CMT.level/data.length_CMT < ADS123_level_frac) or
            (use_ADS_time_debug and time >= t_ADS123_debug))
        then 1 else 0))
    annotation (Placement(transformation(extent={{-104,132},{-88,144}})));

  Modelica.Blocks.Sources.RealExpression ADS123_relief_m_flow(
    y=noEvent(
        if actuatorBus.CMT_INJ_opening > 0.5 and use_ADS_time_debug and
           time >= t_ADS123_debug then
          -ADS123_m_flow_nominal*min(1, (time - t_ADS123_debug)/ADS_open_time)
        else if actuatorBus.CMT_INJ_opening > 0.5 and
           CMT.level/data.length_CMT < ADS123_level_frac then
          -ADS123_m_flow_nominal
        else 0))
    "Simplified ADS-1/2/3 discharge represented by existing relief MassFlowSource_h"
    annotation (Placement(transformation(extent={{-104,116},{-88,128}})));

  parameter Boolean use_ADS4_physical=false
    "Enable physical ADS-4 branch after ADS-1/2/3 sink has been verified";

  TRANSFORM.Fluid.Valves.ValveLinear ADS4_Valve(
    redeclare package Medium = Medium_PHTS,
    dp_nominal=1e6,
    m_flow_nominal=2)
    annotation (Placement(transformation(
        extent={{-4,-4},{4,4}},
        rotation=90,
        origin={-36,66})));

  TRANSFORM.Fluid.FittingsAndResistances.SpecifiedResistance res_ADS4(
    redeclare package Medium = Medium_PHTS,
    R=5e5)
    annotation (Placement(transformation(
        extent={{-4,-4},{4,4}},
        rotation=90,
        origin={-36,82})));

  Modelica.Fluid.Sources.Boundary_pT containment_ADS_sink(
    redeclare package Medium = Medium_PHTS,
    p=101325,
    T=data.T_CMT_start,
    nPorts=1)
    annotation (Placement(transformation(
        extent={{6,-6},{-6,6}},
        rotation=90,
        origin={-36,100})));

  Modelica.Blocks.Sources.RealExpression ADS4_opening(
    y=noEvent(
        if use_ADS4_physical and actuatorBus.CMT_INJ_opening > 0.5 and
           ((CMT.level/data.length_CMT < ADS4_level_frac) or
            (use_ADS_time_debug and time >= t_ADS4_debug))
        then min(1, max(0, (time - t_ADS4_debug)/ADS_open_time)) else 0))
    annotation (Placement(transformation(extent={{-88,60},{-72,72}})));

  // CMT 注入阀由 actuatorBus.CMT_INJ_opening 控制；PBL 已简化为压力信号。
  Fluid.FittingsAndResistances.SpecifiedResistance res_downcomer(redeclare
      package Medium = Medium_PHTS, R=1*p_units/data.m_flow_nominal)
    annotation (Placement(transformation(
        origin={-48,-58.5},
        extent={{-5.5,-5},{5.5,5}},
        rotation=180)));
  Fluid.Sensors.MassFlowRate massFlowRate(redeclare package Medium = Medium)
    annotation (Placement(transformation(extent={{-6,6},{6,-6}},
        rotation=90,
        origin={74,20})));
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
    annotation (Placement(transformation(extent={{40,34},{60,54}})));
  Fluid.FittingsAndResistances.SpecifiedResistance           res_SGshellOutlet1(
      redeclare package Medium = Medium, R=1*p_units/data.m_flow_shellSide_total)
    annotation (Placement(transformation(
        origin={64,54.5},
        extent={{5.5,-5},{-5.5,5}},
        rotation=180)));
  Fluid.Sensors.MassFlowRate massFlowRate1(redeclare package Medium = Medium)
    annotation (Placement(transformation(extent={{74,48},{86,60}})));
  Fluid.Machines.Pump_SimpleMassFlow pump_SimpleMassFlow(
    redeclare package Medium = Medium,
    m_flow_nominal=data.m_flow_shellSide_total,
    use_input=true)                                 annotation (Placement(
        transformation(
        extent={{10,10},{-10,-10}},
        rotation=90,
        origin={58,14})));
  TRANSFORM.Fluid.Machines.Pump_SimpleMassFlow pump_SimpleMassFlow1(redeclare
      package Medium = Medium,
    use_input=true,
    m_flow_nominal=data.m_flow_shellSide_total)
                                               annotation (Placement(
        transformation(
        extent={{-10,10},{10,-10}},
        rotation=90,
        origin={74,-30})));
  TRANSFORM.Fluid.Machines.Pump_nParallel Pump(
    redeclare package Medium = Medium_PHTS,
    use_input=true,
    m_flow_single_nominal=data.m_flow_single_nominal,
    nParallel=data.nParallel_pump)
    annotation (Placement(transformation(extent={{36,-68},{16,-48}})));
  // ============================
  // Cold leg small break model
  // ============================
  parameter SI.Length D_break=0.0508
    "Cold leg break diameter, 2 inch for first SBLOCA test";

  parameter SI.Area A_break=Modelica.Constants.pi/4*D_break^2
    "Equivalent break area";

  Fluid.FittingsAndResistances.TeeJunctionVolume coldBreak_Junction(
    redeclare package Medium = Medium_PHTS,
    V=0.1,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal)
    annotation (Placement(transformation(extent={{-10,-54},{-2,-62}})));

  TRANSFORM.Fluid.Valves.ValveLinear coldBreakValve(
    redeclare package Medium = Medium_PHTS,
    dp_nominal=data.p_nominal - 101325,
    m_flow_nominal=10) annotation (Placement(transformation(
        extent={{-4,4},{4,-4}},
        rotation=-90,
        origin={-6,-72})));

  Modelica.Fluid.Sources.Boundary_pT containmentSink(
    redeclare package Medium = Medium_PHTS,
    p=101325,
    T=322.15,
    nPorts=1)
    annotation (Placement(transformation(extent={{-5,-5},{5,5}},
        rotation=90,
        origin={-6,-89})));
  Modelica.Blocks.Sources.RealExpression T_sat_hotLeg(y=
        Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - 273.15);

  Modelica.Blocks.Sources.RealExpression subcool_hotLeg(y=
        Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - hotLeg.mediums[
        1].T);
equation


  connect(res_toPzr.port_b, PressurizerHeader.port_3) annotation (Line(points={{-58,
          57.5},{-58,56}},                color={0,0,255}));
  connect(coreSubchannel.port_a, res_coreInlet.port_b)
    annotation (Line(points={{-84,-33},{-84,-42.65}}, color={0,127,255}));
  connect(PressurizerHeader.port_1, res_toHeader.port_b)
    annotation (Line(points={{-62,52},{-70.5,52}}, color={0,127,255}));
  connect(Temp_walLiquid.port,pressurizer. heatTransfer_wall)
    annotation (Line(points={{-18,77},{-24,77}},          color={191,0,0}));
  connect(pressurizer.surgePort, res_toPzr.port_a)
    annotation (Line(points={{-30,70},{-30,62},{-50,62},{-50,70},{-58,70},{-58,64.5}},
                                                   color={0,127,255}));
  connect(vaporHeater.port,pressurizer. vaporHeater) annotation (Line(points={{-40,83},
          {-38,83},{-38,79.8},{-36,79.8}},     color={191,0,0}));
  connect(liquidHeater.port,pressurizer. liquidHeater) annotation (Line(points={{-40,71},
          {-38,71},{-38,74.2},{-36,74.2}},                 color={191,0,0}));
  // Pressurizer spray system closed for this SBLOCA debug configuration.
  connect(spray.ports[1], PZR_sprayBlockValve.port_a) annotation (Line(points={{-54,119},
          {-48,119}}, color={0,127,255}));
  connect(PZR_sprayBlockValve.port_b, pressurizer.sprayPort) annotation (Line(points={{-40,119},
          {-34,119},{-34,86},{-33.6,84}}, color={0,127,255}));
  connect(PZR_spray_closed.y, PZR_sprayBlockValve.opening) annotation (Line(points={{-49.4,134},
          {-44,134},{-44,122.2}}, color={0,0,127}));
  connect(pressurizer.reliefPort,relief. ports[1]) annotation (Line(points={{-26.4,
          84},{-24,84},{-24,119},{-22,119}}, color={0,127,255}));
  connect(sensorBus.p_pressurizer, p_pressurizer.y) annotation (Line(
      points={{-29.9,100.1},{-80,100.1},{-80,134},{-83.4,134}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.T_Core_Inlet, T_Core_Inlet.T) annotation (Line(
      points={{-29.9,100.1},{-29.9,94},{-104,94},{-104,-40},{-98.4,-40}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.T_Core_Outlet, T_Core_Outlet.T) annotation (Line(
      points={{-29.9,100.1},{-29.9,94},{-104,94},{-104,-12},{-98.4,-12}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(PressurizerHeader.port_2, res_fromHeader.port_a)
    annotation (Line(points={{-54,52},{-49.5,52}}, color={0,127,255}));
  connect(coreSubchannel.port_b, res_coreOutlet.port_a)
    annotation (Line(points={{-84,-19},{-84,-8.35}},  color={0,127,255}));
  connect(T_Core_Outlet.port, res_coreOutlet.port_a) annotation (Line(points={{-96,-16},
          {-92,-16},{-92,-8.35},{-84,-8.35}},
                                        color={0,127,255}));
  connect(vaporHeaterSource.y, vaporHeater.Q_flow_ext) annotation (Line(points=
          {{-50.6,83},{-47.3,83},{-47.3,83},{-44.2,83}}, color={0,0,127}));
  connect(actuatorBus.Q_flow_liquidHeater, liquidHeater.Q_flow_ext) annotation (
     Line(
      points={{30.1,100.1},{30.1,98},{30,98},{30,94},{-104,94},{-104,71},{-44.2,
          71}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.Q_total, Q_total.y) annotation (Line(
      points={{-29.9,100.1},{-60,100.1},{-60,124},{-63.4,124}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(core_outletPlenum.port_a, res_coreOutlet.port_b)
    annotation (Line(points={{-84,10.4},{-84,-0.65}},color={0,127,255}));
  connect(res_coreInlet.port_a, core_inletPlenum.port_b)
    annotation (Line(points={{-84,-50.35},{-84,-60.4}}, color={0,127,255}));
  connect(DownComer.port_b, core_inletPlenum.port_a) annotation (Line(points={{-66,-68},
          {-75,-68},{-75,-67.6},{-84,-67.6}},    color={0,127,255}));
  connect(core_outletPlenum.port_b, res_toHeader.port_a) annotation (Line(
        points={{-84,17.6},{-84,52},{-77.5,52}}, color={0,127,255}));
  connect(res_fromHeader.port_b, hotLeg.port_a)
    annotation (Line(points={{-42.5,52},{-36,52}},color={0,127,255}));
  connect(res_SGshellOutlet1.port_a, drum.steamPort) annotation (Line(points={{60.15,
          54.5},{57,54.5},{57,51.6}}, color={0,127,255}));
  connect(drum.riserPort, res_SGshellOutlet.port_b) annotation (Line(points={{43,36},
          {44,36},{44,32.35}},                     color={0,127,255}));
  connect(pump_SimpleMassFlow.port_a, drum.downcomerPort)
    annotation (Line(points={{58,24},{58,36},{57,36}},color={0,127,255}));
  connect(massFlowRate.port_b, drum.feedwaterPort)
    annotation (Line(points={{74,26},{74,44},{60,44}},  color={0,127,255}));
  connect(actuatorBus.reactivity_ControlRod, CR_reactivity.u) annotation (Line(
      points={{30.1,100.1},{-2,100.1},{-2,102},{-55.2,102},{-55.2,134}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(res_SGshellOutlet1.port_b, massFlowRate1.port_a) annotation (Line(
        points={{67.85,54.5},{74,54.5},{74,54}}, color={0,127,255}));
  connect(massFlowRate1.port_b, port_b) annotation (Line(points={{86,54},{92,54},
          {92,40},{100,40}}, color={0,127,255}));
  connect(sensorBus.m_flow_boilerDrum, massFlowRate1.m_flow) annotation (Line(
      points={{-29.9,100.1},{8,100.1},{8,100},{80,100},{80,56.16}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.m_flow_feedWater, massFlowRate.m_flow) annotation (Line(
      points={{-29.9,100.1},{12,100.1},{12,100},{102,100},{102,20},{76.16,20}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(massFlowRate.port_a, pump_SimpleMassFlow1.port_b)
    annotation (Line(points={{74,14},{74,-20}}, color={0,127,255}));
  connect(pump_SimpleMassFlow1.port_a, port_a)
    annotation (Line(points={{74,-40},{100,-40}}, color={0,127,255}));
  connect(SG_InletPlenum.port_b, res_SGtubeInlet.port_b) annotation (Line(
        points={{7.6,-35.25},{13.925,-35.25}},                         color={0,
          127,255}));
  connect(pump_SimpleMassFlow.port_b, downcomer_SG.port_b[1]) annotation (Line(
        points={{58,4},{58,-8},{48,-8},{48,14},{37.6,14}}, color={0,0,0}));
  connect(downcomer_SG.port_a[1], res_SGshellInlet.port_b) annotation (Line(
        points={{30.4,14},{25.85,14},{25.85,13.5}}, color={0,127,255}));
  connect(res_SGshellInlet.port_a, steamGenerator.port_a_shell) annotation (
      Line(points={{18.15,13.5},{18.15,14},{14.94,14},{14.94,4}}, color={0,127,255}));
  connect(steamGenerator.port_b_shell, res_SGshellOutlet.port_a) annotation (
      Line(points={{14.94,-22},{6,-22},{6,24},{44,24},{44,24.65}}, color={0,127,
          255}));
  connect(SG_OutletPlenum.port_a, res_SGtubeOutlet.port_b) annotation (Line(
        points={{50.4,-36},{46.125,-36},{46.125,-36.5},{43.85,-36.5}}, color={0,
          127,255}));
  connect(steamGenerator.port_b_tube, res_SGtubeOutlet.port_a) annotation (Line(
        points={{20,4},{36,4},{36,-30},{36.15,-30},{36.15,-36.5}}, color={0,127,
          255}));
  connect(res_hotLeg.port_a, hotLeg.port_b) annotation (Line(points={{-19.85,52.5},
          {-19.925,52.5},{-19.925,52},{-24,52}}, color={0,127,255}));
  connect(res_hotLeg.port_b, SG_InletPlenum.port_a) annotation (Line(points={{-12.15,
          52.5},{0,52.5},{0,52},{-2,52},{-2,-35.25},{0.4,-35.25}},color={0,127,255}));
  connect(T_Core_Inlet.port, res_coreInlet.port_b) annotation (Line(points={{-96,
          -36},{-92,-36},{-92,-42.65},{-84,-42.65}}, color={0,127,255}));
  connect(SG_OutletPlenum.port_b, Pump.port_a) annotation (Line(points={{57.6,-36},
          {57.6,-58},{36,-58}}, color={0,127,255}));
  connect(Pump.port_b, res_coldLeg.port_a) annotation (Line(points={{16,-58},{13.85,
          -58},{13.85,-58.5}},               color={0,0,0}));
  connect(coldleg.port_a, coldBreak_Junction.port_1)
    annotation (Line(points={{-28,-58},{-10,-58}}, color={0,127,255}));
  connect(CMT.port, INJ_Valve.port_a) annotation (Line(points={{-126,14.96},{-126,6}},
      color={0,127,255}));
  connect(res_INJ.port_a, INJ_Valve.port_b)
    annotation (Line(points={{-126,-15.2},{-126,-2}},  color={0,127,255}));
  connect(ACC_source.ports[1], ACC_Valve.port_a)
    annotation (Line(points={{-128,-86},{-120,-86}}, color={0,127,255}));
  connect(ACC_Valve.port_b, res_ACC.port_a)
    annotation (Line(points={{-112,-86},{-100.8,-86}},
                                                   color={0,127,255}));
  connect(ACC_opening.y, ACC_Valve.opening)
    annotation (Line(points={{-139.3,-71},{-116,-71},{-116,-82.8}},
      color={0,0,127}));
  connect(hotLeg.port_a, ADS4_Valve.port_a)
    annotation (Line(points={{-36,52},{-36,62}}, color={0,127,255}));
  connect(ADS4_Valve.port_b, res_ADS4.port_a)
    annotation (Line(points={{-36,70},{-36,79.2}},
                                                 color={0,127,255}));
  connect(res_ADS4.port_b, containment_ADS_sink.ports[1])
    annotation (Line(points={{-36,84.8},{-36,94}},
                                                 color={0,127,255}));
  connect(ADS4_opening.y, ADS4_Valve.opening)
    annotation (Line(points={{-71.2,66},{-68,66},{-68,70},{-50,70},{-50,66},{
          -39.2,66}},                                           color={0,0,127}));
  connect(CMT_INJ_Junction.port_2, DownComer.port_a)
    annotation (Line(points={{-86,-48},{-86,-56},{-66,-56}}, color={0,127,255}));
  connect(coldleg.port_b, res_downcomer.port_a) annotation (Line(points={{-40,-58},
          {-44.15,-58},{-44.15,-58.5}}, color={0,127,255}));
  connect(steamGenerator.port_a_tube, res_SGtubeInlet.port_a) annotation (Line(
        points={{20,-22},{20.575,-22},{20.575,-35.25}}, color={0,127,255}));
  connect(actuatorBus.SGpump_m_flow, pump_SimpleMassFlow.in_m_flow) annotation (
     Line(
      points={{30.1,100.1},{30.1,100},{102,100},{102,14},{65.3,14}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5), Text(
      string="%first",
      index=-1,
      extent={{-6,3},{-6,3}},
      horizontalAlignment=TextAlignment.Right));
  connect(actuatorBus.FWpump_m_flow, pump_SimpleMassFlow1.in_m_flow)
    annotation (Line(
      points={{30.1,100.1},{102,100.1},{102,-30},{81.3,-30}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5), Text(
      string="%first",
      index=-1,
      extent={{-6,3},{-6,3}},
      horizontalAlignment=TextAlignment.Right));
  connect(relief_m_flow.y, relief.m_flow_in);
  connect(coldBreak_Junction.port_3, coldBreakValve.port_a)
    annotation (Line(points={{-6,-62},{-6,-68}}, color={0,127,255}));
  connect(coldBreakValve.port_b, containmentSink.ports[1])
    annotation (Line(points={{-6,-76},{-6,-84}}, color={0,127,255}));
  connect(coldBreak_Junction.port_2, res_coldLeg.port_b)
    annotation (Line(
        points={{-2,-58},{2.075,-58},{2.075,-58.5},{6.15,-58.5}}, color={0,127,255}));
  connect(actuatorBus.coldBreak_opening, coldBreakValve.opening);
  connect(actuatorBus.RCPpump_m_flow, Pump.in_m_flow) annotation (Line(
      points={{30.1,100.1},{30,100.1},{30,100},{102,100},{102,-52},{26,-52},{26,
          -50.7}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5), Text(
      string="%first",
      index=-1,
      extent={{6,3},{6,3}},
      horizontalAlignment=TextAlignment.Left));
  connect(CMT_INJ_Junction.port_1, res_downcomer.port_b) annotation (Line(
        points={{-78,-48},{-60,-48},{-60,-58.5},{-51.85,-58.5}}, color={0,127,255}));
  connect(SI_MultiPort.port_a, CMT_INJ_Junction.port_3)
    annotation (Line(points={{-126,-46},{-126,-48},{-82,-48},{-82,-44}}, color={0,127,255}));
  connect(res_INJ.port_b, SI_MultiPort.ports_b[1]) annotation (Line(points={{
          -126,-20.8},{-126,-34},{-125.2,-38}}, color={0,127,255}));
  connect(INJ_Valve.opening, CMT_INJ_opening_smooth.y)
    annotation (Line(points={{-122.8,2},{-132,2},{-132,0},{-139.3,0}},
                                                     color={0,0,127}));
  connect(SI_MultiPort.ports_b[2], res_ACC.port_b) annotation (Line(points={{
          -126.8,-38},{-126.8,-72},{-94,-72},{-94,-86},{-95.2,-86}}, color={0,127,255}));
          annotation (
    defaultComponentName="PHS",
    Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-160,-110},{
            120,160}})),
    Icon(coordinateSystem(extent={{-160,-110},{120,160}}), graphics={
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
