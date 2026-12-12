within TRANSFORM.AP1000_test;
package H1970_TimeResponse_MLP_B1 "Henry time-response raw-input MLP-A"
  extends Modelica.Icons.Package;
  annotation (Documentation(info="<html>
<p>Pure-Modelica export of <code>MLP_FEATURE_A_UPDATED9518_12000_20261207</code>.</p>
<p>Response parameters: p=2, tau*=2.00 ms; Ponset=0.95 Psat(T0).
9518 database labels were recomputed with the current local-time M11 solver;
2482 original internal-flashing labels were retained.</p>
<p>Features: P0, h0, D, L, K_entry, epsilon. Raw engineering inputs from MLP-A. Outputs: Gc and Pc.</p>
<p>The fluid-port component applies Cd to mass flow separately from Gc.
Monitor inputClamped for inputs outside the training bounds.</p>
</html>"));
end H1970_TimeResponse_MLP_B1;
