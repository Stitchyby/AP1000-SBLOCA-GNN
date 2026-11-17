within TRANSFORM.AP1000_test.H1970_HYD_MLP.Examples;
model TestSweep "Continuous in-domain input sweep for DASSL stability"
  import Modelica.Units.SI;

  SI.Pressure P0;
  SI.SpecificEnthalpy h0;
  SI.Length D;
  SI.Length L;
  Real K_entry;
  SI.Length epsilon;
  Real Gc(unit="kg/(m2.s)");
  SI.Pressure Pc;
  Real insideTrainingBox;

equation
  P0 = 15.5e6 - 9.5e6*time/10;
  h0 = 1.20e6 + 0.20e6*sin(2*Modelica.Constants.pi*time/10);
  D = 0.1524 - 0.08*time/10;
  L = D*(1.0 + 3.0*time/10);
  K_entry = 0.2 + 1.6*time/10;
  epsilon = D*(0.00005 + 0.0008*time/10);
  (Gc, Pc, insideTrainingBox) =
    TRANSFORM.AP1000_test.H1970_HYD_MLP.predict(
      P0, h0, D, L, K_entry, epsilon);
  assert(insideTrainingBox > 0.5,
    "TestSweep was designed to remain inside the frozen training box");

  annotation (experiment(StopTime=10, Interval=0.01, Tolerance=1e-8),
    Documentation(info="<html><p>Checks for NaN, excessive events, or integration failures under continuously changing in-domain inputs.</p></html>"));
end TestSweep;
