within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model CS_SBLOCA_Stage2
  extends BaseClasses.Partial_ControlSystem;

  import Modelica.Units.SI;

  Data.Data_CMT data
    annotation (Placement(transformation(extent={{-10,-90},{10,-70}})));

  // ============================================================
  // Enable switches
  // ============================================================
  parameter Boolean use_CR_control = true;
  parameter Boolean use_SGpump_control = true;
  parameter Boolean use_PZRheater_control = false;
  parameter Boolean use_SG_coastdown=false
    "Enable SG recirculation-pump coastdown after S signal";
  parameter Boolean use_FW_isolation=true
    "Enable gradual feedwater reduction after S signal";

  // ============================================================
  // Accident timing
  // ============================================================
  parameter SI.Time t_break = 400
    "Cold leg break opening time";
  parameter SI.Time FW_close_time = 120;
  parameter Real FW_flow_frac_min=0
    "Main feedwater is fully isolated after the S signal";
  parameter SI.Time break_open_time = 1
    "Near-instantaneous break opening used by the RELAP5 accident setup";
  parameter SI.Time break_open_time_medium = break_open_time
    "4-inch-only equivalent cold-leg break opening time";
  parameter SI.Time break_open_time_large = break_open_time
    "6-inch-only equivalent cold-leg break opening time";
  parameter SI.Time CMT_delay_after_S = 2
    "Conservative CMT isolation-valve delay after the S signal";
  parameter SI.Time CMT_open_time = 1
    "CMT isolation-valve opening time";
  parameter Real CMT_opening_during_ACC(min=0, max=1)=0.073
    "ACC  DVI  CMT ";
  parameter Real CMT_opening_during_ACC_largeBreak(min=0, max=1)=0.16
    "ACC  CMT ";
  parameter Real ACC_inventory_active_min(min=0, max=1)=0.02
    "Remaining ACC inventory below which CMT shared-line suppression is removed";
  parameter Real ACC_inventory_transition(min=1e-4, max=1)=0.02
    "Smooth inventory band for releasing CMT shared-line suppression";
  parameter SI.Time PRHR_delay_after_S = 2
    "Conservative delay before the PRHR isolation valve starts opening";
  parameter SI.Time PRHR_open_time = 20
    "Equivalent PRHR isolation-valve opening time";
  parameter SI.Time ACC_open_time = 1
    "ACC isolation path opening time after the safety signal";
  parameter SI.PressureDifference dp_ACC_open_band=1e5
    "Pressure band used to open the equivalent ACC check path smoothly";
  parameter SI.Length D_large_break_start=0.1016
    " 4 inch";
  parameter SI.Length D_large_break_full=0.1524
    " 6 inch";
  parameter SI.PressureDifference dp_ACC_check_largeBreak=2.60e5
    "6 inch  ACC /";
  parameter SI.Time large_break_detect_window=220
    "S ";
  parameter SI.Pressure p_large_break_detect=4.75e6
    "";
  parameter SI.Time medium_break_detect_window=260
    "S  4 inch ";
  parameter SI.Pressure p_medium_break_detect=4.75e6
    "";
  parameter SI.Pressure p_ADS123_mediumBreak=1.785e6
    "4 inch  ADS123 ";
  parameter Real ADS123_mass_frac_largeBreak(min=0, max=1)=0.89735
    "6 inch  lumped CMT  ADS123 ";
  parameter Real ADS123_mass_frac_mediumBreak(min=0, max=1)=0.8005
    "4 inch  CMT  ADS123 ";
  parameter Real ADS4_mass_frac_largeBreak(min=0, max=1)=0.86
    "6 inch  lumped CMT  ADS4 ";
  parameter Real ADS4_mass_frac_mediumBreak(min=0, max=1)=0.8005
    "4 inch  CMT  ADS4 ";
  parameter Boolean use_S_time_debug=false
    "Use a time-triggered S signal while the stable break model is being calibrated";
  parameter SI.Time t_S_debug=650
    "Debug S-signal time; disable use_S_time_debug for pressure-only actuation";

  parameter SI.Time RCP_delay_after_S = 7.3
    "RCP coastdown delay after S signal";

  parameter SI.Time FW_delay_after_S = 2.0
    "Feedwater isolation delay after S signal";

  parameter SI.Time coastdown_tau = 20
    "RCP coastdown time constant";
  parameter Real RCP_flow_frac_min=0.15
    "Residual forced-flow fraction retained by the current simplified pump model";
  parameter SI.Time SG_coastdown_time=60
    "Secondary-side recirculation pump ramp time after S signal";

  // ============================================================
  // Protection setpoints
  // ============================================================
  parameter SI.Pressure p_trip=12.421e6
    "Low pressurizer pressure reactor trip setpoint";
  parameter SI.Pressure p_S=11.721e6
    "Low pressurizer pressure S-signal setpoint from the paper";

  // ============================================================
  // Steady-state biases
  // ============================================================
  parameter Real reactivity_bias = 1.85e-3;
  parameter SI.MassFlowRate SGpump_bias =
      2.5*data.m_flow_shellSide_total;
  parameter SI.MassFlowRate FWpump_bias =
      data.m_flow_shellSide_total;
  parameter SI.HeatFlowRate PZRheater_bias = 5e4;

  // ============================================================
  // Setpoints
  // ============================================================
  parameter SI.Power Q_set = data.Q_total_th;
  parameter SI.Temperature Tavg_set =
      0.5*(data.T_core_inlet_nominal + data.T_core_outlet_nominal);
  parameter SI.Pressure p_pzr_set = data.p_nominal;

  // ============================================================
  // Controller gains
  // ============================================================
  parameter Real K_CR = 2e-3;
  parameter Real K_SG = 40;
  parameter Real K_PZRheater = 0.5;

  // ============================================================
  // Output limits
  // ============================================================
  parameter Real reactivity_min = -0.08;
  parameter Real reactivity_max = 3.2e-3;

  parameter Real shutdown_reactivity = -0.03
    "Negative reactivity insertion after reactor trip";
  parameter SI.Time shutdown_reactivity_ramp_time = 0
    "Time used to ramp the post-trip reactivity insertion; zero preserves the original step insertion";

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
  // ADS simplified depressurization model
  // ============================
  // ADS-1/2/3 equivalent path:
  //   pressurizer relief/vapor space -> ADS123_Valve -> res_ADS123 -> IRWST_ADS_sink
  // ADS-4 equivalent path:
  //   hot leg -> ADS4_Valve -> res_ADS4 -> containment_ADS_sink
  // The time trigger is only for debugging before the CMT level logic is fully calibrated.
  parameter Boolean use_ADS_time_debug=false
    "Use time trigger to debug ADS before final CMT level triggering";
  parameter SI.Time t_ADS123_debug=650
    "Debug opening time for ADS-1/2/3 equivalent valve";
  parameter SI.Time t_ADS4_debug=760
    "Debug opening time for ADS-4 equivalent valve";
  parameter SI.Time ADS_open_time=5
    "Opening ramp time for each equivalent ADS stage";
  parameter SI.Time ADS4_open_time=30
    "Opening ramp time for the equivalent ADS-4 path";
  parameter SI.Time ADS2_delay_after_ADS1=48
    "ADS-2 actuation delay after ADS-1";
  parameter SI.Time ADS3_delay_after_ADS2=120
    "ADS-3 actuation delay after ADS-2";
  parameter SI.Time ADS4_delay_after_ADS3=128
    "Minimum ADS-3 operating time before ADS-4 is permitted";
  parameter SI.Time ADS2_delay_after_ADS1_largeBreak=148
    "6 inch  ADS-2 ";
  parameter SI.Time ADS3_delay_after_ADS2_largeBreak=20
    "6 inch  ADS-3 ";
  parameter SI.Time ADS4_delay_after_ADS3_largeBreak=149
    "6 inch  ADS-4 ";
  parameter SI.Time ADS4_delay_after_ADS3_mediumBreak=275
    "4 inch  ADS-4 ";
  parameter Boolean use_ADS4_physical=true
    "Enable the CMT-inventory and ADS-3-delay ADS-4 trigger";
  parameter Boolean use_IRWST_time_debug=false
    "Open only the IRWST isolation path at a prescribed debug time";
  parameter SI.Time t_IRWST_debug=1300
    "IRWST-only debug opening time";
  parameter SI.Time IRWST_delay_after_ADS4=482
    "Paper-based delay from ADS-4 actuation to effective IRWST injection";
  parameter SI.Time IRWST_delay_after_ADS4_largeBreak=315
    "6 inch  IRWST  ADS-4 ";
  parameter SI.Time IRWST_delay_after_ADS4_mediumBreak=427
    "4 inch  IRWST  ADS-4 ";
  parameter SI.Time IRWST_open_time=60
    "Opening ramp for the equivalent IRWST gravity-injection path";

  // ============================================================
  // Local measured inputs
  // ============================================================
  Modelica.Blocks.Routing.RealPassThrough Q_total_bus
    "Read Q_total from sensorBus"
    annotation (Placement(transformation(extent={{-72,70},{-52,90}})));

  Modelica.Blocks.Routing.RealPassThrough T_Core_Inlet_bus
    "Read core inlet temperature from sensorBus"
    annotation (Placement(transformation(extent={{-72,52},{-52,72}})));

  Modelica.Blocks.Routing.RealPassThrough T_Core_Outlet_bus
    "Read core outlet temperature from sensorBus"
    annotation (Placement(transformation(extent={{-72,34},{-52,54}})));

  Modelica.Blocks.Routing.RealPassThrough p_pressurizer_bus
    "Read pressurizer pressure from sensorBus"
    annotation (Placement(transformation(extent={{-72,16},{-52,36}})));

  Modelica.Blocks.Routing.RealPassThrough CMT_level_bus
    "Read CMT level from sensorBus"
    annotation (Placement(transformation(extent={{-72,-2},{-52,18}})));
  Modelica.Blocks.Routing.RealPassThrough CMT_mass_frac_bus
    "Read robust CMT remaining-mass fraction from sensorBus"
    annotation (Placement(transformation(extent={{-72,-20},{-52,0}})));
  Modelica.Blocks.Routing.RealPassThrough ACC_mass_frac_bus
    "Read finite ACC remaining-mass fraction from sensorBus"
    annotation (Placement(transformation(extent={{-72,-38},{-52,-18}})));
  // ============================================================
  // Internal signals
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
    " DVI/ADS ";
  Real mediumBreakWeight(min=0, max=1)
    " 4 inch  ADS/IRWST ";
  Real CMT_opening_during_ACC_effective(min=0, max=1)
    " ACC  CMT ";
  SI.PressureDifference dp_ACC_check_effective
    " ACC ";
  Real ADS123_mass_frac_effective(min=0, max=1)
    " ADS123  CMT ";
  Real ADS4_mass_frac_effective(min=0, max=1)
    " ADS4  CMT ";
  SI.Time ADS2_delay_after_ADS1_effective
    " ADS-2  ADS-1 ";
  SI.Time ADS3_delay_after_ADS2_effective
    " ADS-3  ADS-2 ";
  SI.Time ADS4_delay_after_ADS3_effective
    " ADS-4  ADS-3 ";
  SI.Time IRWST_delay_after_ADS4_effective
    " IRWST  ADS-4 ";
  parameter Real largeBreakWeight_byDiameter(min=0, max=1)=
      min(1, max(0, (data.D_break - D_large_break_start)/
      (D_large_break_full - D_large_break_start)))
    " CS.data.D_break ";
  parameter Real mediumBreakWeight_byDiameter(min=0, max=1)=max(0, min(1,
      1 - abs(data.D_break - D_large_break_start)/
      (D_large_break_full - D_large_break_start)))
    "Diameter-based 4-inch weight used for break-opening shaping";
  parameter SI.Time break_open_time_effective=
      break_open_time + mediumBreakWeight_byDiameter*
      (break_open_time_medium - break_open_time) + largeBreakWeight_byDiameter*
      (break_open_time_large - break_open_time)
    "Size-dependent cold-leg break opening time";

  // ============================================================
  // Command expressions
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
        SGpump_bias*(1 - 0.8*min(1, time_after_S/SG_coastdown_time))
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
            + (if use_PZRheater_control and p_pressurizer_bus.y < p_pzr_set then
                 K_PZRheater*(p_pzr_set - p_pressurizer_bus.y)
               else
                 0))))
    annotation (Placement(transformation(extent={{20,16},{42,32}})));

  parameter Real CMT_opening_before_ADS1(min=0, max=1)=0.35
    "Equivalent pre-ADS CMT hydraulic opening; preserves the calibrated 35 kg/s valve capacity";
  parameter Real CMT_opening_max=1
    "Fully open CMT injection path after ADS-1 depressurization begins";
  parameter SI.Time CMT_post_ADS4_close_time=30
    "Equivalent CMT drain-completion ramp after ADS-4 actuation";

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
                  p_pressurizer_bus.y)/dp_ACC_open_band)))*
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
    "Normally open ACC isolation path after the check-pressure condition";
  parameter Real ACC_opening_max_largeBreak(min=0, max=1)=1.0
    "Large-break limiter for ACC isolation path opening";

  // S opens the isolation path. The pressure condition represents the
  // accumulator check valve plus equivalent elevation and line losses.
  Modelica.Blocks.Sources.RealExpression ACC_opening_cmd(
    y=if not S_signal then
        0
      else
        (ACC_opening_max + largeBreakWeight*(ACC_opening_max_largeBreak - ACC_opening_max))*min(1, time_after_S/ACC_open_time)*
          min(1, max(0,
            (data.p_ACC_start - dp_ACC_check_effective -
             p_pressurizer_bus.y)/dp_ACC_open_band)))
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
    "Staged ADS-1/2/3 equivalent valve opening"
    annotation (Placement(transformation(extent={{20,-36},{42,-20}})));
  Modelica.Blocks.Sources.RealExpression ADS4_opening_cmd(
    y=if ADS4_signal then
        noEvent(min(1, max(0, (time - t_ADS4_actual)/ADS4_open_time)))
      else 0)
    "ADS-4 valve opening after both inventory and ADS-3 delay permissives"
    annotation (Placement(transformation(extent={{20,-48},{42,-32}})));
  Modelica.Blocks.Sources.RealExpression IRWST_opening_cmd(
    y=if use_IRWST_time_debug and time >= t_IRWST_debug then
        noEvent(min(1, max(0, (time - t_IRWST_debug)/IRWST_open_time)))
      else if ADS4_signal and time >= t_ADS4_actual + IRWST_delay_after_ADS4_effective then
        noEvent(min(1, max(0,
          (time - t_ADS4_actual - IRWST_delay_after_ADS4_effective)/IRWST_open_time)))
      else 0)
    "Delayed opening of the equivalent IRWST gravity-injection path"
    annotation (Placement(transformation(extent={{20,-60},{42,-44}})));

equation
  // Sensor bus connections
  connect(sensorBus.Q_total, Q_total_bus.u)
    annotation (Line(points={{-29.9,-99.9},{-84,-99.9},{-84,80},{-74,80}},
      color={255,204,51}, pattern=LinePattern.Dash));
  connect(sensorBus.T_Core_Inlet, T_Core_Inlet_bus.u)
    annotation (Line(points={{-29.9,-99.9},{-84,-99.9},{-84,62},{-74,62}},
      color={255,204,51}, pattern=LinePattern.Dash));
  connect(sensorBus.T_Core_Outlet, T_Core_Outlet_bus.u)
    annotation (Line(points={{-29.9,-99.9},{-84,-99.9},{-84,44},{-74,44}},
      color={255,204,51}, pattern=LinePattern.Dash));
  connect(sensorBus.p_pressurizer, p_pressurizer_bus.u)
    annotation (Line(points={{-29.9,-99.9},{-84,-99.9},{-84,26},{-74,26}},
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
  // Accident logic
  breakSignal = time >= t_break;

  when breakSignal and
      (p_pressurizer_bus.y <= p_trip or
       (use_S_time_debug and time >= t_S_debug)) then
    tripSignal = true;
    t_trip_actual = time;
  end when;

  when breakSignal and
      (p_pressurizer_bus.y <= p_S or (use_S_time_debug and time >= t_S_debug)) then
    S_signal = true;
    t_S_actual = time;
  end when;

  when S_signal and time - t_S_actual <= large_break_detect_window and
      p_pressurizer_bus.y <= p_large_break_detect then
    largeBreakSignal = true;
  end when;

  when S_signal and not pre(largeBreakSignal) and
      time - t_S_actual <= medium_break_detect_window and
      p_pressurizer_bus.y <= p_medium_break_detect then
    mediumBreakSignal = true;
  end when;

  when not pre(ADS1_signal) and S_signal and (
      CMT_mass_frac_bus.y <= ADS123_mass_frac_effective or
      (mediumBreakSignal and p_pressurizer_bus.y <= p_ADS123_mediumBreak)) then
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

  // Actuator bus connections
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
        textString="CS SBLOCA Stage2")}),
  Diagram(coordinateSystem(extent={{-100,-100},{100,100}})));
end CS_SBLOCA_Stage2;
