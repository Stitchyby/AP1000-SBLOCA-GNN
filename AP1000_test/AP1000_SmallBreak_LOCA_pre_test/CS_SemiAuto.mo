within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model CS_SemiAuto "Semi-automatic control system based on tuned steady-state biases"
  extends BaseClasses.Partial_ControlSystem;

  import      Modelica.Units.SI;

  Data.Data_CMT data
    annotation (Placement(transformation(extent={{-10,-90},{10,-70}})));

  // ============================================================
  // 1. Enable switches
  // ============================================================
  parameter Boolean use_CR_control = false
    "Enable reactor power/reactivity correction";

  parameter Boolean use_SGpump_control = false
    "Enable SG recirculation pump temperature correction";

  parameter Boolean use_PZRheater_control = false
    "Enable pressurizer heater low-pressure correction";

  // ============================================================
  // 2. Tuned open-loop bias values
  // ============================================================
  parameter Real reactivity_bias = 1.9e-3
    "Base control rod reactivity bias from manual tuning";

  parameter SI.MassFlowRate SGpump_bias =
      2.5*data.m_flow_shellSide_total
    "Base SG recirculation pump flow from manual tuning";

  parameter SI.MassFlowRate FWpump_bias =
      data.m_flow_shellSide_total
    "Base feedwater pump flow from manual tuning";

  parameter SI.HeatFlowRate PZRheater_bias = 5e4
    "Base pressurizer liquid heater power";

  // ============================================================
  // 3. Setpoints
  // ============================================================
  parameter SI.Power Q_set = data.Q_total_th
    "Target reactor thermal power";

  parameter SI.Temperature Tavg_set =
      0.5*(data.T_core_inlet_nominal + data.T_core_outlet_nominal)
    "Target primary-side average core temperature";

  parameter SI.Pressure p_pzr_set = data.p_nominal
    "Target pressurizer pressure";

  // ============================================================
  // 4. Controller gains
  // ============================================================
  parameter Real K_CR = 2e-3
    "Reactivity correction per normalized power error";

  parameter Real K_SG = 40
    "SG pump flow correction [kg/s/K]";

  parameter Real K_PZRheater = 0.5
    "PZR heater correction [W/Pa]";

  // ============================================================
  // 5. Output limits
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
  // 6. Local measured inputs
  //
  // Important:
  // Do NOT use sensorBus.xxx directly inside equations/expressions.
  // First connect expandable connector signals to local RealInput.
  // ============================================================
  Modelica.Blocks.Interfaces.RealInput Q_total_meas
    "Measured reactor thermal power";

  Modelica.Blocks.Interfaces.RealInput T_Core_Inlet_meas
    "Measured core inlet temperature";

  Modelica.Blocks.Interfaces.RealInput T_Core_Outlet_meas
    "Measured core outlet temperature";

  Modelica.Blocks.Interfaces.RealInput p_pressurizer_meas
    "Measured pressurizer pressure";

  // ============================================================
  // 7. Internal measured expressions
  // ============================================================
  Modelica.Blocks.Sources.RealExpression Tavg_meas(
    y=0.5*(T_Core_Inlet_meas + T_Core_Outlet_meas))
    "Measured primary-side average core temperature";

  // ============================================================
  // 8. Semi-auto command expressions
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
  // Sensor bus connections
  connect(sensorBus.Q_total, Q_total_meas);
  connect(sensorBus.T_Core_Inlet, T_Core_Inlet_meas);
  connect(sensorBus.T_Core_Outlet, T_Core_Outlet_meas);
  connect(sensorBus.p_pressurizer, p_pressurizer_meas);

  // Actuator bus connections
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
        textString="CS SemiAuto")}),
  Diagram(coordinateSystem(extent={{-100,-100},{100,100}})));
end CS_SemiAuto;
