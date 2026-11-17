within ;
package H1SolverAwareBenchmarks
  "Minimal solver-aware tests for the frozen pure-Modelica H1 MLP"

  model PrescribedReplay
    import Modelica.Units.SI;
    SI.Pressure p_up;
    SI.SpecificEnthalpy h_up;
    Real Gc(unit="kg/(m2.s)");
    SI.Pressure Pc;
    Real insideTrainingBox;
  equation
    p_up = 15.5e6 - 4.5e6*time/100;
    h_up = 1.20e6 - 0.08e6*time/100 + 0.01e6*sin(2*Modelica.Constants.pi*time/100);
    (Gc, Pc, insideTrainingBox) = TRANSFORM.AP1000_test.H1970_HYD_MLP.predict(
      p_up, h_up, 0.1524, 0.2, 1.0, 2.5e-5);
    assert(insideTrainingBox > 0.5, "Replay left the frozen training box");
    annotation(experiment(StopTime=100, Interval=0.1, Tolerance=1e-8));
  end PrescribedReplay;

  model ClosedVolumeMLP
    "Adiabatic rigid water volume discharging through the frozen H1 MLP break"
    replaceable package Medium = Modelica.Media.Water.StandardWater;
    inner Modelica.Fluid.System system(
      p_start=15.5e6,
      T_start=500,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      allowFlowReversal=false);
    Modelica.Fluid.Vessels.ClosedVolume vessel(
      redeclare package Medium=Medium,
      V=100,
      nPorts=1,
      use_portsData=false,
      p_start=15.5e6,
      T_start=500,
      energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
      massDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial);
    TRANSFORM.AP1000_test.H1970_HYD_MLP.AdaptiveH1Break h1Break(
      redeclare package Medium=Medium,
      diameter=0.0508,
      length=0.2,
      K_entry=1.0,
      epsilon=2.5e-5,
      Cd=1.0,
      p_down=101325,
      limitInputs=true);
    Modelica.Blocks.Sources.Constant opening(k=1);
    Modelica.Units.SI.Mass storedMass = vessel.V*vessel.medium.d;
    Modelica.Units.SI.Energy storedInternalEnergy = storedMass*vessel.medium.u;
  equation
    connect(vessel.ports[1], h1Break.port_b);
    connect(opening.y, h1Break.opening);
    assert(noEvent(vessel.medium.phase == 1), "Closed-volume benchmark left the single-phase branch");
    assert(noEvent(h1Break.inputClamped < 0.5), "Closed-volume benchmark hit MLP input clamping");
    annotation(experiment(StopTime=4, Interval=0.004, Tolerance=1e-6));
  end ClosedVolumeMLP;
end H1SolverAwareBenchmarks;
