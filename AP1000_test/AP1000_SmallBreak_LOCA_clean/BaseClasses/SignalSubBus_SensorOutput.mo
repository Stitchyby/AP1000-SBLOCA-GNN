within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_clean.BaseClasses;
expandable connector SignalSubBus_SensorOutput
  extends TRANSFORM.Examples.Interfaces.SignalSubBus_SensorOutput;
  SI.Power Q_total "Total thermal Output of Reactor";
  SI.Temperature T_Core_Inlet "Core inlet temperature";
  SI.Temperature T_Core_Outlet "Core outlet temperature";
  SI.Pressure p_pressurizer "Pressurizer pressure";
  SI.MassFlowRate m_flow_boilerDrum "Steam flow rate from boiler drum";
  SI.MassFlowRate m_flow_feedWater "Feedwater mass flow rate";
  SI.Length CMT_Level "CMT注水箱液位";
  Real CMT_MassFraction(unit="1")
    "CMT current mass divided by its calculated initial water mass";
  Real ACC_MassFraction(unit="1")
    "ACC current water mass divided by its initial water mass";
  annotation (defaultComponentName="sensorBus",
  Icon(coordinateSystem(preserveAspectRatio=false)), Diagram(
        coordinateSystem(preserveAspectRatio=false)));
end SignalSubBus_SensorOutput;
