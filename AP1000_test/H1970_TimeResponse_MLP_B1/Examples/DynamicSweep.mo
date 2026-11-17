within TRANSFORM.AP1000_test.H1970_TimeResponse_MLP_B1.Examples;
model DynamicSweep "Continuous-input numerical stability smoke test"
  import Modelica.Units.SI;
  SI.Pressure P0;
  SI.SpecificEnthalpy h0;
  SI.Length D;
  SI.Length L;
  Real K_entry;
  SI.Length epsilon;
  Real Gc(unit="kg/(m2.s)");
  SI.Pressure Pc;
  Real insideTrainingBox(min=0, max=1);

equation
  P0 = 10.525e6 + 5.475e6*sin(2*Modelica.Constants.pi*time/10);
  h0 = 1.24e6 + 0.35e6*cos(2*Modelica.Constants.pi*time/10);
  D = 0.1016 + 0.045*sin(2*Modelica.Constants.pi*time/7);
  L = D*(2.8 + 1.8*cos(2*Modelica.Constants.pi*time/9));
  K_entry = 1 + 0.9*sin(2*Modelica.Constants.pi*time/8);
  epsilon = D*(0.0008 + 0.0007*cos(2*Modelica.Constants.pi*time/6));
  (Gc, Pc, insideTrainingBox) = TRANSFORM.AP1000_test.H1970_TimeResponse_MLP_B1.predict(P0, h0, D, L, K_entry, epsilon);

  annotation (experiment(StopTime=10, Interval=0.01, Tolerance=1e-8));
end DynamicSweep;
