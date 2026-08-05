within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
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
