within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA_pre_test;
model CoreHeatTransfer_NoViscosity
  "Single-phase two-region core heat transfer with nominal viscosity"
  extends TRANSFORM.Fluid.ClosureRelations.HeatTransfer.Models.DistributedPipe_1D_MultiTransferSurface.PartialHeatTransfer_setQ_flows;

  parameter SI.DynamicViscosity mu_nominal=1.0e-4
    "Nominal primary-water viscosity used in Reynolds and Prandtl numbers";

  SI.Density ds[nHT]=Medium.density(states);
  SI.ThermalConductivity lambdas[nHT]=Medium.thermalConductivity(states);
  SI.SpecificHeatCapacity cps[nHT]=Medium.specificHeatCapacityCp(states);

  input SI.NusseltNumber Nus_lam[nHT,nSurfaces]=
    {{4.36 for j in 1:nSurfaces} for i in 1:nHT};
  input SI.NusseltNumber Nus_turb[nHT,nSurfaces]=
    {{TRANSFORM.HeatAndMassTransfer.ClosureRelations.HeatTransfer.Functions.SinglePhase.InternalFlow.Nu_DittusBoelter(
      Res[i],
      Prs[i]) for j in 1:nSurfaces} for i in 1:nHT};
  input SI.Length L_char[nHT,nSurfaces]=
    transpose({dimensions for i in 1:nSurfaces});
  input SI.ThermalConductivity lambda[nHT,nSurfaces]=
    transpose({lambdas for i in 1:nSurfaces});

equation
  m_flows = vs .* ds .* crossAreas;
  Res = ds .* dimensions .* abs(vs) ./ mu_nominal;
  Prs = TRANSFORM.Math.smoothMax_exponential(
    0,
    mu_nominal .* cps ./ lambdas,
    1e-8);

  for i in 1:nHT loop
    for j in 1:nSurfaces loop
      Nus[i, j] = TRANSFORM.Math.spliceTanh(
        Nus_turb[i, j],
        Nus_lam[i, j],
        Res[i] - Re_center,
        Re_width);
    end for;
  end for;
  alphas = Nus .* lambda ./ L_char;
  annotation (
    defaultComponentName="heatTransfer",
    Icon(coordinateSystem(preserveAspectRatio=false), graphics={
      Rectangle(
        extent={{-100,100},{100,-100}},
        lineColor={28,108,200},
        fillColor={230,240,255},
        fillPattern=FillPattern.Solid,
        radius=12),
      Line(points={{-78,-58},{-52,58},{-24,-58},{4,58},{32,-58},{60,58},{82,-58}},
        color={238,46,47},
        thickness=2),
      Text(
        extent={{-90,92},{90,60}},
        textColor={0,0,0},
        textString="Core HT"),
      Text(
        extent={{-90,-62},{90,-90}},
        textColor={28,108,200},
        textString="mu_nom")}),
    Diagram(coordinateSystem(preserveAspectRatio=false)));
end CoreHeatTransfer_NoViscosity;
