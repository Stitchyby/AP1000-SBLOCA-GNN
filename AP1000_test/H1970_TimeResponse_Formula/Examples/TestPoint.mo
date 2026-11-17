within TRANSFORM.AP1000_test.H1970_TimeResponse_Formula.Examples;
model TestPoint "Static compilation and numerical check"
  Real G(unit="kg/(m2.s)");
  Modelica.Units.SI.Pressure Pc;
  Real u;
  Real regime;
  Real valid;
equation
  (G,Pc,u,regime,valid) = H1970_TimeResponse_Formula.solve(
    13.388974e6,1247071.0,0.0508,0.1,0.5,25e-6,101325);
  annotation(experiment(StopTime=1,Tolerance=1e-6));
end TestPoint;
