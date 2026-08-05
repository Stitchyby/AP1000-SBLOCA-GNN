within TRANSFORM.AP1000_test.AP1000_closeLoop.Examples;
model AP1000_closeLoop
  import TRANSFORM;
  extends TRANSFORM.Icons.Example;
  SI.SpecificEnthalpy Ts_tube[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.tube.mediums.T;
  SI.SpecificEnthalpy hs_tube[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.tube.mediums.h;
  SI.SpecificEnthalpy hs_shell[PHS.steamGenerator.geometry.nV] = PHS.steamGenerator.shell.mediums.h;

  TRANSFORM.AP1000_test.AP1000_closeLoop.AP1000_closeLoop PHS(redeclare
      TRANSFORM.AP1000_test.AP1000_closeLoop.CS_SemiAuto CS(
      use_CR_control=true,
      use_SGpump_control=true,
      use_PZRheater_control=true))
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
    annotation (Line(points={{33.3333,1.07692},{46,1.07692},{46,14},{59,14}},
                                               color={0,127,255}));
  connect(feedwater.ports[1], PHS.port_a)
    annotation (Line(points={{59,-18},{46,-18},{46,-23.5385},{33.3333,-23.5385}},
                                                 color={0,127,255}));
  annotation (
    Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-100,-100},{
            100,100}})),
    experiment(
      StopTime=200,
      __Dymola_NumberOfIntervals=1000,
      __Dymola_Algorithm="Esdirk45a"),
    __Dymola_experimentSetupOutput);
end AP1000_closeLoop;
