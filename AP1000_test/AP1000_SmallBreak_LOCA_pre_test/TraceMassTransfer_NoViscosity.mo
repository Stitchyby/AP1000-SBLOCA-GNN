within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model TraceMassTransfer_NoViscosity
  "Ideal trace-mass boundary without Reynolds or Schmidt property calls"

  extends TRANSFORM.Fluid.ClosureRelations.MassTransfer.Models.DistributedPipe_TraceMass_1D_MultiTransferSurface.PartialMassTransfer_setC(
                             final flagIdeal=1);

equation
  for i in 1:nMT loop
    m_flows[i] = vs[i]*Medium.density(states[i])*crossAreas[i];
    Res[i] = 0;
    Scs[i, :] = zeros(nC);
    for j in 1:nSurfaces loop
      Cs_wall[i, j, :] = Cs_fluid[i, :];
      alphasM[i, j, :] = Modelica.Constants.inf*ones(nC);
      Shs[i, j, :] = Modelica.Constants.inf*ones(nC);
    end for;
  end for;

  annotation (Documentation(info="<html>
<p>The standard ideal trace-mass model evaluates viscosity even when trace
mass transfer is disabled. This equivalent boundary model removes those
unused Reynolds and Schmidt calculations for low-density SBLOCA states.</p>
</html>"));
end TraceMassTransfer_NoViscosity;
