within TRANSFORM.AP1000_test;
package H1970_TimeResponse_MLP_B1 "Henry 1970 time-response derivative-aware B1 surrogate"
  extends Modelica.Icons.Package;
  annotation (Documentation(info="<html>
<p>Pure-Modelica export of <code>MLP_H1970_TIME_RESPONSE_DERIVATIVE_LAMBDA_0.01_V1_20261101</code>.</p>
<p>Frozen physics: p=3, tau*=1.79 ms and Ponset=0.95 Psat(T0). The six network
features are P0, h0, D, L/D, K_entry and epsilon/D. Outputs are Gc and Pc.</p>
<p>The AP1000 component defaults are L=0.1 m, K_entry=0.5, epsilon=25 um and
Cd=1.0. The surrogate training domain contains saturated/subcooled liquid
upstream states only; <code>inputClamped</code> must be monitored.</p>
</html>"));
end H1970_TimeResponse_MLP_B1;
