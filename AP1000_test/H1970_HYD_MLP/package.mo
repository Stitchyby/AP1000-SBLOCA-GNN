within TRANSFORM.AP1000_test;
package H1970_HYD_MLP "Henry1970 + explicit hydraulic-loss MLP break model"
  extends Modelica.Icons.Package;

  annotation (Documentation(info="<html>
<p>Pure-Modelica AP1000 integration of the frozen H1 MLP model
<code>MLP_H1_BASELINE_V1_20261019</code>.</p>
<p>The six internal features are P0, h0, D, L/D, K and epsilon/D. The model
predicts the choked critical mass flux Gc and critical pressure Pc.</p>
<p>Default hydraulic parameters L=0.2 m and K=1.0 are database-domain
engineering nominal values, not experimentally established AP1000 geometry.
The default epsilon=2.5e-5 m is the standard absolute roughness used by other
TRANSFORM pipe models. All three remain explicit component parameters.</p>
<p>The default discharge coefficient is 1.0 because explicit hydraulic losses
are already included in the H1 labels.</p>
</html>"));
end H1970_HYD_MLP;
