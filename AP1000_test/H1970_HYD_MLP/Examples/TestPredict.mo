within TRANSFORM.AP1000_test.H1970_HYD_MLP.Examples;
model TestPredict "Compare the integrated Modelica MLP with a frozen reference point"
  import Modelica.Units.SI;

  parameter SI.Pressure P0=15.5e6;
  parameter SI.SpecificEnthalpy h0=1.20e6;
  parameter SI.Length D=0.1524;
  parameter SI.Length L=0.2;
  parameter Real K_entry=1.0;
  parameter SI.Length epsilon=2.5e-5;
  Real Gc(unit="kg/(m2.s)");
  SI.Pressure Pc;
  Real insideTrainingBox;

equation
  (Gc, Pc, insideTrainingBox) =
    TRANSFORM.AP1000_test.H1970_HYD_MLP.predict(
      P0, h0, D, L, K_entry, epsilon);

initial algorithm
  assert(abs(Gc - 88127.57751368065) < 0.1,
    "Integrated Modelica Gc differs from the frozen Python export");
  assert(abs(Pc - 5397535.679370782) < 1,
    "Integrated Modelica Pc differs from the frozen Python export");
  assert(insideTrainingBox > 0.5,
    "The fixed verification point must be inside the training box");

  annotation (experiment(StopTime=1, Tolerance=1e-8),
    Documentation(info="<html><p>Success verifies the 6-64-64-2 Modelica network at the nominal 6-inch integration point.</p></html>"));
end TestPredict;
