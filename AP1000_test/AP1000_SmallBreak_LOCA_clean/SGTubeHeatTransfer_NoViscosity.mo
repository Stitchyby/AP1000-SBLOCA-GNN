within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_clean;
model SGTubeHeatTransfer_NoViscosity
  "Robust SG primary-side heat transfer without viscosity evaluation"
  import Modelica.Units.SI;

  extends TRANSFORM.Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.PartialHeatTransfer_setQ_flows;

  parameter SI.CoefficientOfHeatTransfer alpha_nominal=3.7e4
    "Primary-side coefficient at nominal single-tube flow";
  parameter SI.CoefficientOfHeatTransfer alpha_min=500
    "Residual coefficient as circulation approaches zero";
  parameter SI.MassFlowRate m_flow_single_nominal=0.757
    "Nominal mass flow represented by one SG tube";
  parameter Real flowExponent(min=0)=0.8
    "Turbulent forced-convection flow exponent";
  parameter SI.MassFlowRate m_flow_regularization=1e-4
    "Regularization for flow reversal and zero flow";

protected
  SI.MassFlowRate m_flow_abs_regularized[nHT];
  Real flowRatio[nHT];

equation
  for i in 1:nHT loop
    // Density remains well behaved in the depressurization range; viscosity
    // is deliberately excluded because it becomes singular near phase limits.
    m_flows[i] = vs[i]*Medium.density(states[i])*crossAreas[i];
    m_flow_abs_regularized[i] =
      sqrt(m_flows[i]^2 + m_flow_regularization^2);
    flowRatio[i] = noEvent(min(
      1,
      m_flow_abs_regularized[i]/m_flow_single_nominal));
    Res[i] = 0;
    Prs[i] = 0;
    for j in 1:nSurfaces loop
      alphas[i, j] = alpha_min + (alpha_nominal - alpha_min)*
        flowRatio[i]^flowExponent;
      Nus[i, j] = 0;
    end for;
  end for;

  annotation (Documentation(info="<html>
<p>This AP1000-specific steam-generator primary-side model replaces the
Reynolds/Prandtl property correlation with a calibrated mass-flow power law.
It avoids calls to dynamic viscosity when a depressurization transient drives
the primary fluid close to phase-property limits.</p>
</html>"));
end SGTubeHeatTransfer_NoViscosity;
