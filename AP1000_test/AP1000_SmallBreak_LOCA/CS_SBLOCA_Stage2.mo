within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA;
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

  // ============================================================
  // Accident timing
  // ============================================================
  parameter SI.Time t_break = 400
    "Cold leg break opening time";
  parameter SI.Time FW_close_time = 10;
  parameter SI.Time break_open_time = 20;
  parameter SI.Time CMT_open_time = 60;

  parameter SI.Time RCP_delay_after_S = 7.3
    "RCP coastdown delay after S signal";

  parameter SI.Time FW_delay_after_S = 2.0
    "Feedwater isolation delay after S signal";

  parameter SI.Time coastdown_tau = 20
    "RCP coastdown time constant";

  // ============================================================
  // Protection setpoints
  // ============================================================
  parameter SI.Pressure p_trip = 12.421e6
    "Low pressurizer pressure reactor trip setpoint";

  parameter SI.Pressure p_S = 14.8e6
    "Low pressurizer pressure S-signal setpoint";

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
  // Local measured inputs
  // ============================================================
  Modelica.Blocks.Routing.RealPassThrough Q_total_bus
    "Read Q_total from sensorBus";

  Modelica.Blocks.Routing.RealPassThrough T_Core_Inlet_bus
    "Read core inlet temperature from sensorBus";

  Modelica.Blocks.Routing.RealPassThrough T_Core_Outlet_bus
    "Read core outlet temperature from sensorBus";

  Modelica.Blocks.Routing.RealPassThrough p_pressurizer_bus
    "Read pressurizer pressure from sensorBus";

  // ============================================================
  // Internal signals
  // ============================================================
  Modelica.Blocks.Sources.RealExpression Tavg_meas(
    y=0.5*(T_Core_Inlet_bus.y + T_Core_Outlet_bus.y));

  Boolean breakSignal;
  discrete Boolean tripSignal(start=false, fixed=true);
  discrete Boolean S_signal(start=false, fixed=true);

  discrete SI.Time t_trip_actual(start=1e99, fixed=true);
  discrete SI.Time t_S_actual(start=1e99, fixed=true);

  SI.Time time_after_S;

  // ============================================================
  // Command expressions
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
                 K_CR*(Q_set - Q_total_bus.y)/Q_set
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
            + (if use_PZRheater_control and p_pressurizer_bus.y < p_pzr_set then
                 K_PZRheater*(p_pzr_set - p_pressurizer_bus.y)
               else
                 0))));

  Modelica.Blocks.Sources.RealExpression CMT_INJ_opening_cmd(y=if not S_signal
         then 0 else min(1, time_after_S/CMT_open_time));

  // ACC is opened when the RCS pressure falls below the simplified ACC pressure.
  Modelica.Blocks.Sources.RealExpression ACC_opening_cmd(y=noEvent(if p_pressurizer_bus.y
         < data.p_ACC_start then 1 else 0));

equation
  // Sensor bus connections
  connect(sensorBus.Q_total, Q_total_bus.u);
  connect(sensorBus.T_Core_Inlet, T_Core_Inlet_bus.u);
  connect(sensorBus.T_Core_Outlet, T_Core_Outlet_bus.u);
  connect(sensorBus.p_pressurizer, p_pressurizer_bus.u);

  // Accident logic
  breakSignal = time >= t_break;

  when breakSignal and p_pressurizer_bus.y <= p_trip then
    tripSignal = true;
    t_trip_actual = time;
  end when;

  when breakSignal and p_pressurizer_bus.y <= p_S then
    S_signal = true;
    t_S_actual = time;
  end when;

  time_after_S = if S_signal then time - t_S_actual else 0;

  // Actuator bus connections
  connect(coldBreak_opening_cmd.y, actuatorBus.coldBreak_opening);
  connect(reactivity_cmd.y, actuatorBus.reactivity_ControlRod);
  connect(SGpump_cmd.y, actuatorBus.SGpump_m_flow);
  connect(FWpump_cmd.y, actuatorBus.FWpump_m_flow);
  connect(RCPpump_cmd.y, actuatorBus.RCPpump_m_flow);
  connect(PZRheater_cmd.y, actuatorBus.Q_flow_liquidHeater);
  connect(CMT_INJ_opening_cmd.y, actuatorBus.CMT_INJ_opening);
  connect(ACC_opening_cmd.y, actuatorBus.ACC_opening);

annotation (
  defaultComponentName="PHS_CS",
  Icon(coordinateSystem(extent={{-100,-100},{100,100}}),
    graphics={
      Text(
        extent={{-90,30},{90,-30}},
        textString="CS SBLOCA Stage2")}),
  Diagram(coordinateSystem(extent={{-100,-100},{100,100}})));
end CS_SBLOCA_Stage2;
