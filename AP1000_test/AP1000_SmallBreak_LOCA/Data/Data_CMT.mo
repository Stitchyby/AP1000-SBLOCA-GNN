within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA.Data;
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
   extends BaseClasses.Record_Data;
   parameter SI.Length dimension_hotleg = 0.7874 "Hot leg inner diameter (d1s1)";
   parameter SI.Length dimension_coldleg = 0.559 "Hot leg inner diameter (d1s1)";
   parameter SI.Length length_hotleg = from_feet(50) "Hot leg length";
   parameter SI.Length length_coldleg = from_feet(50) "Cold leg length";
   parameter Real nParallel_hotleg=2
                                    "number of hot leg";
   parameter Real nParallel_coldleg=4
                                     "number of cold leg";
   parameter SI.Power Q_total_th=3415e6 "DCD Chapter 5";
   parameter SIadd.NonDim Q_frac = 0.974 "Fraction of heat generatated in fuel (d2s1)";
   parameter SI.Pressure p_nominal = from_psi(2250) "15.513Mpa";
   parameter SI.MassFlowRate m_flow_nominal = 15185.6 "hot leg 7592.8kg/s Cold leg 3796.4kg/s";
   parameter Real nParallel_pump=4
                                  "泵的数量";
   parameter SI.MassFlowRate m_flow_single_nominal = m_flow_nominal/nParallel_pump
                                                                     "单台泵的流量";
   parameter SI.Temperature T_core_inlet_nominal = from_degF(535) "280.7℃";
   parameter SI.Temperature T_core_outlet_nominal = from_degF(612.2) "321.1℃";
   parameter SI.TemperatureDifference T_core_avgRise_nominal = T_core_outlet_nominal - T_core_inlet_nominal "Average rise in vessel（整个压力容器的温升）77.2℉ 300.9℃";
   parameter SI.Temperature T_core_avg = 0.5*(T_core_outlet_nominal+T_core_inlet_nominal) "Average temperature of core";
   parameter SI.Length dimension_core = from_feet(11.06) "Equivalent core diameter (d2s1)";
   parameter SI.Length length_fuel = from_inch(168) "Core length between fuel ends 4.2672m";
   parameter SI.Mass m_uranium_1 = 84590 "Fuel weight of uranium (first core) (d2s1)";
   parameter SIadd.NonDim nAssembly = 157 "Number of assemblies - 17x17 (d2s1)";
   parameter String Material_fuel = "Uranium Oxide" "Fuel pellet material";
   parameter String Material_cladding = "Zircaloy-4" "Cladding material";
   parameter SI.Length r_outer_fuelRod = 0.5*from_inch(0.374) "Outside diameter of fuel rod (d3s1)";
   parameter SI.Length th_clad_fuelRod = from_inch(0.0225) "Cladding thickness of fuel rod (d3s1)";
   parameter SI.Length th_gap_fuelRod = 0.5*from_inch(0.0065) "Gap thickness between pellet and cladding (d3s1)";
   parameter SI.Length r_pellet_fuelRod = 0.5*from_inch(0.3225) "Pellet radius (d3s1)";
   parameter SI.Length pitch_fuelRod = from_inch(0.496) "Fuel rod pitch (d3s1)";
   parameter SIadd.NonDim sizeAssembly = 17 "square size of assembly (e.g., 17 = 17x17)";
   parameter SIadd.NonDim nRodFuel_assembly = 264 "# of fuel rods per assembly (d3s1)";
   parameter SIadd.NonDim nRodNonFuel_assembly = sizeAssembly^2 - 264 "# of non-fuel rods per assembly (d3s1)";
   parameter SI.Temperature T_ref_fuel=T_core_avg+400
                                          "燃料负反应性反馈（多普勒）参考温度 892℃ 995.384K";
   parameter SI.Temperature T_ref_coolant=T_core_avg
                                         "慢化剂温度负反应性反馈参考温度 292℃ 291.85原来温度";
   parameter Units.TempFeedbackCoeff alpha_fuel=-9.44e-6
                                                        "多普勒系数";
   parameter Units.TempFeedbackCoeff alpha_coolant=-9.72e-5
                                                           "慢化剂温度反应性系数";
   parameter SI.Length length_inlet_plenum = length_fuel "Length of core inlet plenum";
   parameter SI.Area crossArea_inlet_plenum = 0.25*Modelica.Constants.pi*dimension_core^2 "Cross area of inlet plenum";
   parameter SI.Length length_outlet_plenum = length_fuel "Length of core outlet plenum";
   parameter SI.Area crossArea_outlet_plenum = 0.25*Modelica.Constants.pi*dimension_core^2 "Cross area of outlet plenum";
   parameter SI.Length length_downcomer = length_inlet_plenum + length_fuel + length_outlet_plenum "Downcomer length";
   parameter SI.Area crossArea_downcomer = Modelica.Constants.pi*0.56^2 "下降管等效半径0.56m ";
   parameter SI.Length perimeter_downcomer = Modelica.Constants.pi*0.56*2 "Estimated perimeter of downcomer";
   //parameter SI.Height pressurizer_level=1.68 "nominal pressurizer level";
   //parameter Units.NonDim pressurizer_Vfrac_liquid=0.34"nominal fraction of liquid in pressurizer";
   // Pressurizer
   parameter SI.Length dimension_pzr =1.108*2  "Pressurizer diameter (d5s1)";
   parameter SI.Area crossArea_pzr=0.25*Modelica.Constants.pi*dimension_pzr^2;
   parameter SI.Length th_pzr = from_inch(5.688) "pressurizer wall thickness";
   parameter SI.Length length_pzr =V_pzr/crossArea_pzr  "Pressurizer height (d5s1)";
   parameter SI.Volume V_pzr = from_feet3(2100) "Empty volume of pressurizer (d5s1)";
   parameter SI.Volume V_water_pzr_nominal = from_feet3(700) "Pressurizer nominal water volume (d5s1)1300";
   parameter SI.Volume V_steam_pzr_nominal = V_pzr-V_water_pzr_nominal "Pressurizer nominal steam volume (d5s1)";
   parameter SIadd.NonDim Vfrac_liquid_pzr = V_water_pzr_nominal/V_pzr "Nominal volume fraction of pressurizer";
   // Steam Generator
   // 2 sections: lower section with tubes and upper section with moisture sepeartor/boiler level
   // 1 SG per loop: 2 loops
   parameter Real nSG = 2 "Total number of steam generators (i.e., 2 loops and 1 per loop)";
   parameter String Material_SGtube = "Inconel Alloy 690";
   parameter SI.Pressure p_shellSide = from_psi(836) "Shell side full load pressure 5.76 MPa";
   parameter SI.Temperature T_inlet_shell = 500.15 "给水温度 440℉=227℃";
   parameter SI.SpecificEnthalpy h_inlet_shell = Medium.specificEnthalpy_pT(p_shellSide,T_inlet_shell) "inlet shell temperature from FWH";
   parameter SI.MassFlowRate m_flow_shellSide_per = from_lbm_hr(7.49e6) "Steam flow per steam generator (d6s1)";
   parameter SI.MassFlowRate m_flow_shellSide_total = m_flow_shellSide_per*nSG "Total Steam flow to steam generators";
   parameter SI.Length length_lowerShell = 10.42 "换热区等效高度";
   parameter SI.Length length_upperShell = 6.62 "气液分离区等效高度";
   parameter SI.Volume V_SG_InletPlenum=8.32
                                            "蒸汽发生器进水室体积";
   parameter SI.Volume V_SG_OutletPlenum=8.32
                                             "蒸汽发生器出水室体积";
   parameter SI.Length r_outer_upperShell_eff = 0.5*diameter_inner_upperShell*sqrt(nSG) "Upper shell outer radius effective based on nSG steam generators lumped together";
   parameter SI.Length th_shell = from_inch(8) "Estimate of shell thickness (s2 picture)";
   parameter SI.Length diameter_inner_lowerShell = 3.96 "Lower shell inner diameter (d6s1)";
   parameter SI.Length diameter_inner_upperShell = 5.334 "Upper shell inner diameter (d6s1)";
   parameter SI.Area crossArea_SG_downcomer = 0.2*nSG*0.25*Modelica.Constants.pi*(diameter_inner_lowerShell^2 - diameter_outer_SGtube^2*nTubes*2) "Estimate of SG downcomer cross area (0.2 of available)";
   parameter SI.Volume volume_SG_downcomer = crossArea_SG_downcomer*length_lowerShell "Estimate of volume for SG downcomer 103.2m3/3646ft3";
   parameter Real nTubes = 10025 "# of tubes in SG, estimate based on available area";
   parameter SI.Length length_SGtube = 2*length_lowerShell "Estimate of SG tube length";
   parameter SI.Length diameter_outer_SGtube = 0.01748 "SG tube outer diameter 0.688inch";
   parameter SI.Length th_SGtube = 0.001016 "SG tube thickness 0.040inch";
   parameter SI.Length diameter_inner_SGtube = diameter_outer_SGtube-2*th_SGtube "SG tube inner diameter";
   // For SG conditions
   package Medium=Modelica.Media.Water.StandardWater;
  parameter Medium.SaturationProperties sat=Medium.setSat_p(p_shellSide) "壳侧对应压力下的饱和状态";
   parameter Medium.ThermodynamicState bubble=Medium.setBubbleState(sat, 1) "饱和液体的热力学状态";
   parameter Medium.ThermodynamicState dew=Medium.setDewState(sat, 1) "饱和蒸汽的热力学状态";
   parameter Medium.SpecificEnthalpy h_lsat=bubble.h "饱和液体比焓值";
   parameter Medium.SpecificEnthalpy h_vsat=dew.h "饱和蒸汽比焓";
   //CMT
  parameter Real nCMT_equiv=2
                           "CMT总台数";
  parameter SI.Volume V_CMT=70.8;
  parameter SI.Length length_CMT=10.0;
  parameter SI.Area crossArea_CMT=V_CMT/length_CMT;
  parameter Integer nCMT=2 "Number of CMTs";
  parameter SI.Temperature T_CMT_start=322.15
    "Initial CMT water temperature, first-stage assumption";
  parameter Real C_boron_CMT=3400
    "Minimum boron concentration in CMT water, ppm目前没用";

  //ACC
  parameter SI.Pressure p_ACC_start=14.5e6
    "Simplified accumulator pressure setpoint/initial pressure";
  parameter Integer nACC_equiv=2
    "Equivalent number of accumulators represented by the simplified ACC branch";
  parameter SI.Pressure dp_ACC_check=5e4
    "ACC 出口止回阀开启所需的最小压差";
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
