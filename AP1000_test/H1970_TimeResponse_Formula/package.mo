within TRANSFORM.AP1000_test;
package H1970_TimeResponse_Formula "Pure-Modelica Henry-1970 time-response formula (p=2, tau*=2.00 ms)"
  extends Modelica.Icons.Package;

  package Medium = Modelica.Media.Water.StandardWater;

  annotation (Documentation(info="<html>
<p>Pure Modelica port of the physical reference solver used to generate the
B1 training database. No Python, external DLL, table interpolation, or neural
network is used.</p>
<p>The constitutive model is Henry-1970 + segmented hydraulics with
 Ponset=0.95 Psat(T0), rational time response p=2 and tau*=2.00 ms,
Colebrook Darcy friction, and 24-point Gauss-Legendre two-phase integration.</p>
</html>"));
end H1970_TimeResponse_Formula;
