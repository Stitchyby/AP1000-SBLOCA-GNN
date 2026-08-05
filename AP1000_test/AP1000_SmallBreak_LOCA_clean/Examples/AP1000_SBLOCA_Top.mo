within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_clean.Examples;
model AP1000_SBLOCA_Top
  import TRANSFORM;
  extends TRANSFORM.Icons.Example;
  SI.SpecificEnthalpy Ts_tube[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.tube.mediums.T;
  SI.SpecificEnthalpy hs_tube[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.tube.mediums.h;
  SI.SpecificEnthalpy hs_shell[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.shell.mediums.h;

  TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_clean.AP1000_SBLOCA PHS(redeclare
      TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_clean.CS_SBLOCA_Stage2 CS(
      use_CR_control=true,
      use_SGpump_control=true,
      use_PZRheater_control=false,
      RCP_flow_frac_min=0.15,
      t_break=400))
    annotation (Placement(transformation(extent={{-40,-42},{40,38}})));

  TRANSFORM.Utilities.ErrorAnalysis.UnitTests unitTests(n=2, x={PHS.pressurizer.drum2Phase.p,
        PHS.coreSubchannel.kinetics.Q_total})
    annotation (Placement(transformation(extent={{80,80},{100,100}})));
  Modelica.Fluid.Sources.Boundary_ph steam(
    redeclare package Medium = Modelica.Media.Water.StandardWater,
    use_p_in=false,
    p=PHS.data.p_shellSide,
    h=PHS.data.h_vsat,
    nPorts=1) annotation (Placement(transformation(extent={{69,9},{59,19}})));
  Modelica.Fluid.Sources.Boundary_pT feedwater(
    redeclare package Medium = Modelica.Media.Water.StandardWater,
    use_p_in=false,
    use_T_in=false,
    p=PHS.data.p_shellSide - 1e5,
    T=PHS.data.T_inlet_shell,
    nPorts=1) annotation (Placement(transformation(extent={{69,-23},{59,-13}})));
equation
  connect(PHS.port_b, steam.ports[1])
    annotation (Line(points={{30.5,9.42857},{46,9.42857},{46,14},{59,14}},
                                               color={0,127,255}));
  connect(feedwater.ports[1], PHS.port_a)
    annotation (Line(points={{59,-18},{46,-18},{46,-13.4286},{30,-13.4286}},
                                                 color={0,127,255}));
  annotation (
    Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{
            100,100}})),
    experiment(
      StopTime=720,
      __Dymola_NumberOfIntervals=1000,
      __Dymola_Algorithm="Esdirk45a"),
    __Dymola_experimentSetupOutput);
end AP1000_SBLOCA_Top;
