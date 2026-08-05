within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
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
    redeclare TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.Data.Data_CMT data);
  package Medium_PHTS = Modelica.Media.Water.StandardWater
    "Primary heat transport system medium" annotation (Dialog(enable=false));
  parameter Real breakSmallWeight(min=0, max=1)=max(0, min(1,
      (0.1016 - data.D_break)/(0.1016 - 0.0508)))
    "Weight for the 2-inch pressure-calibration branch";
  parameter Real breakMediumWeight(min=0, max=1)=max(0, min(1,
      1 - abs(data.D_break - 0.1016)/0.0508))
    "Weight centered on the 4-inch pressure-calibration branch";
  parameter Real breakLargeWeight(min=0, max=1)=max(0, min(1,
      (data.D_break - 0.1016)/(0.1524 - 0.1016)))
    "Weight for 6-inch and larger break cases";
  parameter Real k_break_flash_Av_effective(min=0)=
      breakSmallWeight*data.k_break_flash_Av_small +
      breakMediumWeight*data.k_break_flash_Av_medium +
      breakLargeWeight*data.k_break_flash_Av_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1
    "Size-dependent early flashing break multiplier";
  parameter SI.Area Av_break_flash_effective=k_break_flash_Av_effective*data.Av_break
    "Effective early flashing break Av used by the vaporizing branch";
  parameter Real k_break_twophase_Av_effective(min=0)=
      breakSmallWeight*data.k_break_twophase_Av_small +
      breakMediumWeight*data.k_break_twophase_Av_medium +
      breakLargeWeight*data.k_break_twophase_Av_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*
      data.k_break_twophase_Av
    "Size-dependent late-stage two-phase break multiplier";
  parameter SI.Area Av_break_twophase_effective=k_break_twophase_Av_effective*data.Av_break
    "Effective two-phase break Av used by the pressure-calibrated branch";
  parameter SI.Pressure break_twophase_p_high_effective=
      breakSmallWeight*data.break_twophase_p_high_small +
      breakMediumWeight*data.break_twophase_p_high_medium +
      breakLargeWeight*data.break_twophase_p_high_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*
      data.break_twophase_p_high
    "Size-dependent pressure where the two-phase branch starts blending in";
  parameter SI.Pressure break_twophase_p_low_effective=
      breakSmallWeight*data.break_twophase_p_low_small +
      breakMediumWeight*data.break_twophase_p_low_medium +
      breakLargeWeight*data.break_twophase_p_low_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*
      data.break_twophase_p_low
    "Size-dependent pressure where the two-phase branch is fully enabled";
  parameter SI.Time break_twophase_time_start_effective=
      breakSmallWeight*data.break_twophase_time_start_small +
      breakMediumWeight*data.break_twophase_time_start_medium +
      breakLargeWeight*data.break_twophase_time_start_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*0
    "Size-dependent time gate start for the late two-phase branch";
  parameter SI.Time break_twophase_time_full_effective=
      breakSmallWeight*data.break_twophase_time_full_small +
      breakMediumWeight*data.break_twophase_time_full_medium +
      breakLargeWeight*data.break_twophase_time_full_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*0
    "Size-dependent time gate full-opening time for the late two-phase branch";
  parameter SI.Time break_twophase_decay_start_effective=
      breakSmallWeight*data.break_twophase_decay_start_small +
      breakMediumWeight*data.break_twophase_decay_start_medium +
      breakLargeWeight*data.break_twophase_decay_start_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1e9
    "Size-dependent taper start for the late two-phase branch";
  parameter SI.Time break_twophase_decay_full_effective=
      breakSmallWeight*data.break_twophase_decay_full_small +
      breakMediumWeight*data.break_twophase_decay_full_medium +
      breakLargeWeight*data.break_twophase_decay_full_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1e9
    "Size-dependent taper full time for the late two-phase branch";
  parameter Real break_twophase_decay_floor_effective(min=0, max=1)=
      breakSmallWeight*data.break_twophase_decay_floor_small +
      breakMediumWeight*data.break_twophase_decay_floor_medium +
      breakLargeWeight*data.break_twophase_decay_floor_large +
      max(0, 1 - breakSmallWeight - breakMediumWeight - breakLargeWeight)*1
    "Size-dependent remaining fraction after the late two-phase taper";
  parameter Real break_flash_boost_effective(min=0)=
      breakSmallWeight*data.break_flash_boost_small +
      breakLargeWeight*data.break_flash_boost_large
    "Size-dependent temporary early flashing boost";
  parameter SI.Time break_flash_boost_decay_start_effective=
      breakSmallWeight*data.break_flash_boost_decay_start_small +
      breakLargeWeight*data.break_flash_boost_decay_start_large +
      max(0, 1 - breakSmallWeight - breakLargeWeight)*1e9
    "Size-dependent start time for removing the early flashing boost";
  parameter SI.Time break_flash_boost_decay_full_effective=
      breakSmallWeight*data.break_flash_boost_decay_full_small +
      breakLargeWeight*data.break_flash_boost_decay_full_large +
      max(0, 1 - breakSmallWeight - breakLargeWeight)*1e9
    "Size-dependent full removal time for the early flashing boost";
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
        TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.CoreHeatTransfer_NoViscosity,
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
        extent={{10,-10},{-10,10}},
        rotation=-90,
        origin={-126,-22})));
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
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName p_pressurizer(
    y=pressurizer.drum2Phase.p)
    "pressurizer pressure"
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
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName Q_total(y=coreSubchannel.kinetics.Q_total)
    "total thermal power"
    annotation (Placement(transformation(extent={{-132,108},{-88,128}})));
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
        extent={{8,8},{-8,-8}},
        rotation=0,
        origin={-16,-90})));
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
    "First-stage equivalent PRHR heat removal"
    annotation (Placement(transformation(extent={{-7.33339,-10},{14.6666,10}},
      origin={-2.66661,28})));
  Fluid.FittingsAndResistances.TeeJunctionVolume coldLegSplit(
    redeclare package Medium = Medium_PHTS,
    V=0.05,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal)
    "Small physical split volume from the equivalent four-pump discharge" annotation (Placement(transformation(
    extent={{6,-6},{-6,6}},
    rotation=0,
    origin={22,-106})));
  Fluid.FittingsAndResistances.TeeJunctionVolume coldLegMerge(
    redeclare package Medium = Medium_PHTS,
    V=0.05,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal,
    showName=true)
    "Small physical merge volume for the broken and intact cold-leg branches"  annotation (Placement(transformation(
    extent={{-6,6},{6,-6}},
    rotation=-90,
    origin={-38,-96})));
  Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegBroken(
      redeclare package Medium = Medium_PHTS,
    showName=false,                           R=data.R_coldleg_broken)
    "Balancing resistance for the single broken cold leg"
    annotation (Placement(transformation(
        origin={6,-106},
        extent={{-5.5,-5},{5.5,5}},
        rotation=180)));
  Fluid.FittingsAndResistances.SpecifiedResistance res_coldLegIntact(
      redeclare package Medium = Medium_PHTS,
    showName=false,                           R=data.R_coldleg_intact)
    "Balancing resistance for the three intact cold legs"
    annotation (Placement(transformation(
        origin={6,-90},
        extent={{-5.5,-5},{5.5,5}},
        rotation=180)));
  Fluid.FittingsAndResistances.SpecifiedResistance res_hotLeg(redeclare package
      Medium = Medium_PHTS,
    showName=false,         R=1*p_units/data.m_flow_nominal) annotation (
      Placement(transformation(
        origin={-6,-2},
        extent={{5.5,-5},{-5.5,5}},
        rotation=180)));

protected
  final parameter SI.Pressure p_units = 1;
    //============================CMT=======================================
    // ===== CMT  =====

  // CMT  PBL
  // CMT.p_surface /ADS
  // coldBreak_Junction  IF97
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
  // ExpansionTank_1Port  p_surface /
  //
  //   port.p = p_surface + rho*g*level + rho*g*dheight
  //  level_start=data.length_CMT  CMT
  // dheight=32.6-data.length_CMT  CMT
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
        origin={-96,-32})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName CMT_Level(y=CMT.level) "CMT Level"
    annotation (Placement(transformation(extent={{-148,78},{-118,98}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName CMT_MassFraction(
    y=noEvent(max(0, min(1, CMT.m/data.CMT_m_initial))))
    "Robust CMT inventory signal for ADS actuation"
    annotation (Placement(transformation(extent={{-148,66},{-118,86}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName ACC_MassFraction(
    y=ACC.massFraction)
    "Finite accumulator remaining-water fraction"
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
    "Finite atmospheric IRWST inventory with gravity head"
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
    "Equivalent parallel IRWST isolation and check-valve paths"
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
    annotation (Placement(transformation(extent={{56,-116},{36,-96}})));
  Modelica.Blocks.Routing.RealPassThrough RCP_flow_command
    "Read the requested RCP flow from the expandable actuator bus";
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName RCP_flow_suction_limited(
    y=max(
      RCP_flow_command.y,
      data.RCP_suction_flow_floor_frac*data.m_flow_single_nominal)*noEvent(min(
      1,
      max(
        0,
        (SG_OutletPlenum.medium.p - data.p_RCP_suction_min)/
        data.dp_RCP_suction_band))))
    "Smoothly suppress prescribed RCP flow as suction pressure approaches vacuum"  annotation (Placement(transformation(
    extent={{22,-9},{-22,9}},
    rotation=0,
    origin={134,-89})));
  // ============================
  // Cold leg small break model
  // ============================

  Fluid.FittingsAndResistances.TeeJunctionVolume coldBreak_Junction(
    redeclare package Medium = Medium_PHTS,
    V=5,
    p_start=data.p_nominal,
    T_start=data.T_core_inlet_nominal)
    annotation (Placement(transformation(extent={{4,4},{-4,-4}},
        rotation=0,
        origin={-28,-106})));

  // First physical break model:
  //   m_flow ~= Cd*A_break*sqrt(2*rho*dpEff)
  // ValveVaporizing limits dpEff when flashing at the vena contracta causes
  // choked discharge. This is suitable for the initial subcooled-liquid and
  // flashing stages. A dedicated two-phase critical-flow correlation is still
  // required once the break inlet itself contains appreciable vapor.
  // A blended parallel branch keeps the early flashing model but prevents the
  // break flow from collapsing unrealistically after the inlet approaches
  // saturation.

  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName T_sat_hotLeg(y=
        Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - 273.15)
    annotation (Placement(transformation(extent={{-204,64},{-176,80}})));

  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName subcool_hotLeg(y=
        Medium_PHTS.saturationTemperature(hotLeg.mediums[1].p) - hotLeg.mediums[
        1].T)
    annotation (Placement(transformation(extent={{-204,48},{-176,64}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName coldLegBrokenFlowUpstream(
    y=coldlegBroken.port_a.m_flow)
    "Flow entering the single broken cold leg"
    annotation (Placement(transformation(extent={{-205,-108},{-175,-92}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName coldLegBrokenFlowToDowncomer(
    y=-coldBreak_Junction.port_2.m_flow)
    "Flow remaining in the broken leg after break discharge"
    annotation (Placement(transformation(extent={{-205,-130},{-175,-114}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName T_sat_breakInlet(
    y=Medium_PHTS.saturationTemperature(coldBreak_Junction.medium.p) - 273.15)
    annotation (Placement(transformation(extent={{-204,34},{-176,50}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName subcool_breakInlet(
    y=Medium_PHTS.saturationTemperature(coldBreak_Junction.medium.p) -
      coldBreak_Junction.medium.T)
    annotation (Placement(transformation(extent={{-204,18},{-176,34}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName breakFlashWeightSubcool(
    y=noEvent(max(0, min(1,
      (subcool_breakInlet.y - data.break_subcool_low)/
      max(1e-3, data.break_subcool_high - data.break_subcool_low)))))
    annotation (Placement(transformation(extent={{-204,-12},{-176,4}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName breakTwoPhasePressureEnable(
    y=noEvent(max(0, min(1,
      (break_twophase_p_high_effective - p_pressurizer.y)/
      max(1.0, break_twophase_p_high_effective - break_twophase_p_low_effective)))))
    annotation (Placement(transformation(extent={{-204,-24},{-176,-8}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName breakTwoPhaseTimeEnable(
    y=noEvent(if break_twophase_time_full_effective <=
        break_twophase_time_start_effective then 1 else max(0, min(1,
        (time - break_twophase_time_start_effective)/max(1.0,
        break_twophase_time_full_effective -
        break_twophase_time_start_effective)))))
    annotation (Placement(transformation(extent={{-204,-34},{-176,-18}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName breakTwoPhaseLateTaper(
    y=noEvent(if time <= break_twophase_decay_start_effective then 1 else
        break_twophase_decay_floor_effective + (1 - break_twophase_decay_floor_effective)*
        max(0, min(1, 1 - (time - break_twophase_decay_start_effective)/
        max(1.0, break_twophase_decay_full_effective -
        break_twophase_decay_start_effective)))))
    annotation (Placement(transformation(extent={{-204,-56},{-176,-40}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName breakTwoPhaseWeight(
    y=(1 - breakFlashWeightSubcool.y)*breakTwoPhasePressureEnable.y*
      breakTwoPhaseTimeEnable.y*breakTwoPhaseLateTaper.y)
    annotation (Placement(transformation(extent={{-138,-160},{-110,-144}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName breakTwoPhaseLateBoostWeight(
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
    annotation (Placement(transformation(extent={{-138,-178},{-110,-162}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName breakFlashLargeBoost(
    y=noEvent(1 + break_flash_boost_effective*max(0, min(1,
        1 - (time - break_flash_boost_decay_start_effective)/
        max(1.0, break_flash_boost_decay_full_effective -
        break_flash_boost_decay_start_effective)))))
    annotation (Placement(transformation(extent={{-138,-150},{-110,-134}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName coldLegIntactFlowTotal(
    y=coldleg.port_a.m_flow)
    "Total flow through the three intact cold legs"
    annotation (Placement(transformation(extent={{-205,-78},{-175,-62}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName coldLegPerLegFlowDifference(
    y=coldleg.port_a.m_flow/data.nParallel_coldleg_intact +
      coldBreak_Junction.port_2.m_flow/data.nParallel_coldleg_broken)
    "Intact per-leg flow minus broken-leg downstream flow"
    annotation (Placement(transformation(extent={{-205,-90},{-175,-74}})));
  TRANSFORM.Fluid.Valves.ValveLinear pzrLiquidSurgeValve(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=true,
    showName=false,
    dp_nominal=100000,
      m_flow_nominal=1e5) annotation (Placement(
        transformation(
        extent={{5,-5},{-5,5}},
        rotation=90,
        origin={-76,25})));
  TRANSFORM.Fluid.Valves.ValveLinear pzrVaporEqualizationValve(
      redeclare package Medium = Medium_PHTS,
      allowFlowReversal=true,
    showName=false,
    dp_nominal=100000,
      m_flow_nominal=2e4)
    "Vapor-space pressure communication after the liquid surge inventory is depleted"
    annotation (Placement(transformation(
        extent={{5,-5},{-5,5}},
        rotation=90,
        origin={-60,25})));
  TRANSFORM.Fluid.FittingsAndResistances.MultiPort pzrPhaseSelector(
    redeclare package Medium = Medium_PHTS,
    nPorts_b=2)
    "Combines the mutually complementary liquid and vapor pressurizer paths"
    annotation (Placement(transformation(
        extent={{-3,-7.5},{3,7.5}},
        rotation=90,
        origin={-68.5,9})));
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
    "Numerically closed isolation valve for the pressurizer spray line"
    annotation (Placement(transformation(
        extent={{-4,4},{4,-4}},
        rotation=-90,
        origin={-84,63})));
  Modelica.Blocks.Sources.Constant PZR_spray_closed(k=1e-6)
    "Near-zero command signal: keep pressurizer spray valve numerically closed without singular zero opening"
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
    "Low-pressure sink for ADS-1/2/3 discharge"
    annotation (Placement(transformation(
        extent={{5,-5},{-5,5}},
        rotation=90,
        origin={-70,80})));
  final parameter SI.Mass pzr_m_liquid_initial=data.V_water_pzr_nominal*
      Medium_PHTS.bubbleDensity(Medium_PHTS.setSat_p(data.p_nominal));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName pzrLiquidInventoryFraction(
    y=noEvent(pressurizer.drum2Phase.m_liquid/pzr_m_liquid_initial))
    annotation (Placement(transformation(extent={{-205,96},{-175,112}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName pzrLiquidGuardRaw(
    y=noEvent(max(0, min(1,
      (pzrLiquidInventoryFraction.y - data.pzr_liquid_guard_close_frac)/
      (data.pzr_liquid_guard_open_frac - data.pzr_liquid_guard_close_frac)))))
    annotation (Placement(transformation(extent={{-205,82},{-175,98}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName pzrLiquidSurgeOpening(
    y=pzrLiquidGuardRaw.y*pzrLiquidGuardRaw.y*
      (3 - 2*pzrLiquidGuardRaw.y))
    annotation (Placement(transformation(extent={{-120,18},{-90,34}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.BaseClasses.RealExpression_NoName pzrVaporEqualizationOpening(
    y=1 - pzrLiquidSurgeOpening.y)
    annotation (Placement(transformation(extent={{-120,7},{-90,23}})));
  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test.breakmodel breakmodel1(
      redeclare package Medium_PHTS = Medium_PHTS,
  p_nominal=data.p_nominal,
  T_core_inlet_nominal=data.T_core_inlet_nominal,
  m_flow_break_regularization=data.m_flow_break_regularization,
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
  V_coldBreakDischargeSplit=0.05 + breakSmallWeight*(data.V_coldBreakDischargeSplit_small - 0.05),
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

  connect(coreSubchannel.port_a, res_coreInlet.port_b)
    annotation (Line(points={{-126,-75},{-126,-84.65}},
                                                      color={0,127,255}));
  connect(PressurizerHeader.port_1, res_toHeader.port_b)
    annotation (Line(points={{-74,-2},{-84.5,-2}}, color={0,127,255}));
  // Pressurizer spray system closed for this SBLOCA debug configuration.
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
  connect(res_hotLeg.port_b, SG_InletPlenum.port_a) annotation (Line(points={{-2.15,
          -2},{4,-2},{4,-77.25},{10.4,-77.25}},                   color={0,127,255}));
  connect(T_Core_Inlet.port, res_coreInlet.port_b) annotation (Line(points={{-138,
          -86},{-134,-86},{-134,-84.65},{-126,-84.65}},
                                                     color={0,127,255}));
  connect(SG_OutletPlenum.port_b, Pump.port_a) annotation (Line(points={{62,-81.6},
          {62,-106},{56,-106}}, color={0,127,255}));
  connect(Pump.port_b, coldLegSplit.port_1)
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
    annotation (Line(points={{-76,36},{-76,30}},   color={0,127,255}));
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
  connect(pzrLiquidSurgeValve.port_b, pzrPhaseSelector.ports_b[1])
    annotation (Line(points={{-76,20},{-76,12},{-67.75,12}},
      color={0,127,255}));
  connect(pressurizer.reliefPort, pzrVaporEqualizationValve.port_a)
    annotation (Line(points={{-72.4,50},{-60,50},{-60,30}},
      color={0,127,255}));
  connect(pzrVaporEqualizationValve.port_b, pzrPhaseSelector.ports_b[2])
    annotation (Line(points={{-60,20},{-60,12},{-69.25,12}},
      color={0,127,255}));
  connect(pzrPhaseSelector.port_a, PressurizerHeader.port_3)
    annotation (Line(points={{-68.5,6},{-68.5,4},{-70,4},{-70,2}},
                                                color={0,127,255}));
  connect(hotLeg.port_b, res_hotLeg.port_a)
    annotation (Line(points={{-14,-2},{-9.85,-2}},color={0,127,255}));
  connect(hotLeg.heatPorts[:, 1], PRHR.ports)
    annotation (Line(points={{-20,1},{-20,28},{-10,28}},
      color={191,0,0}));
  connect(actuatorBus.PRHR_opening, PRHR.opening)
    annotation (Line(points={{30.1,100.1},{30.1,100},{148,100},{148,28},{14.2,
          28}},
      color={111,216,99}, pattern=LinePattern.Dash, thickness=0.5));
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
  connect(downcomer_SG.port_b[1], pump_SimpleMassFlow.port_b) annotation (Line(
        points={{53.6,-24.5},{53.6,-24},{66,-24}}, color={0,127,255}));
  connect(actuatorBus.FWpump_m_flow, pump_SimpleMassFlow1.in_m_flow)
    annotation (Line(
      points={{30.1,100.1},{148,100.1},{148,-26},{95.3,-26}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(RCP_flow_suction_limited.y, Pump.in_m_flow) annotation (Line(
      points={{109.8,-89},{109.8,-90},{46,-90},{46,-98.7}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.SGpump_m_flow, pump_SimpleMassFlow.in_m_flow) annotation (
     Line(
      points={{30.1,100.1},{30.1,100},{148,100},{148,-16},{71.84,-16}},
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
          -98,-132},{-98,-145},{-83.37,-145}},
                               color={111,216,99},
      pattern=LinePattern.Dash, thickness=0.5));

  connect(sensorBus.p_pressurizer, p_pressurizer.y) annotation (Line(
      points={{-29.9,100.1},{-29.9,130},{-100.5,130}},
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
  connect(sensorBus.m_flow_boilerDrum, massFlowRate1.m_flow) annotation (Line(
      points={{-29.9,100.1},{156,100.1},{156,26},{102,26},{102,16.16}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(sensorBus.m_flow_feedWater, massFlowRate.m_flow) annotation (Line(
      points={{-29.9,100.1},{156,100.1},{156,-6},{90.16,-6}},
      color={239,82,82},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(spray.ports[1], PZR_sprayBlockValve.port_a)
    annotation (Line(points={{-84,76},{-84,67}}, color={0,127,255}));
  connect(ADS4_Valve.port_a, hotLeg.port_a) annotation (Line(points={{-30,42},{-30,
          -2},{-26,-2}},                          color={0,127,255}));
  connect(pzrLiquidSurgeValve.opening, pzrLiquidSurgeOpening.y) annotation (
      Line(points={{-80,25},{-82,25},{-82,26},{-88.5,26}}, color={0,0,127}));
  connect(pzrVaporEqualizationValve.opening, pzrVaporEqualizationOpening.y)
    annotation (Line(points={{-64,25},{-64,24},{-70,24},{-70,14},{-88.5,14},{-88.5,
          15}}, color={0,0,127}));
  connect(actuatorBus.Q_flow_liquidHeater, liquidHeater.Q_flow_ext) annotation (
     Line(
      points={{30.1,100.1},{-158,100.1},{-158,35},{-94.2,35}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));
  connect(actuatorBus.RCPpump_m_flow, RCP_flow_command.u);
  connect(DownComer.port_b, core_inletPlenum.port_a) annotation (Line(points={{-102,
          -116},{-102,-124},{-126,-124},{-126,-110.8}}, color={0,127,255}));
  connect(actuatorBus.IRWST_opening, IRWST_Valve.opening) annotation (Line(
      points={{30.1,100.1},{22,100.1},{22,100},{-158,100},{-158,-54},{-69.2,-54}},
      color={111,216,99},
      pattern=LinePattern.Dash,
      thickness=0.5));

  connect(T_Core_Outlet.port, res_coreOutlet.port_a) annotation (Line(points={{-138,
          -50},{-132,-50},{-132,-50.35},{-126,-50.35}}, color={0,127,255}));

  connect(breakFlashLargeBoost.y, breakmodel1.flashBoost) annotation (Line(
        points={{-108.6,-142},{-102.985,-142},{-102.985,-150.7},{-83.37,-150.7}},
        color={0,0,127}));
  connect(breakTwoPhaseWeight.y, breakmodel1.twoPhaseWeight) annotation (Line(
        points={{-108.6,-152},{-104,-152},{-104,-155.767},{-83.37,-155.767}},
        color={0,0,127}));
  connect(breakTwoPhaseLateBoostWeight.y, breakmodel1.lateTwoPhaseWeight)
    annotation (Line(points={{-108.6,-170},{-100,-170},{-100,-160.327},{-83.37,
          -160.327}}, color={0,0,127}));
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
