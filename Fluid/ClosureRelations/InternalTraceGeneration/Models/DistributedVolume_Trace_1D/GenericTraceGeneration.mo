within TRANSFORM.Fluid.ClosureRelations.InternalTraceGeneration.Models.DistributedVolume_Trace_1D;
model GenericTraceGeneration
  import TRANSFORM.Math.fillArray_1D;

  extends
    TRANSFORM.Fluid.ClosureRelations.InternalTraceGeneration.Models.DistributedVolume_Trace_1D.PartialInternalTraceGeneration;

  input TRANSFORM.Units.ExtraPropertyFlowRate mC_gen[Medium.nC]=zeros(Medium.nC)
    "组分质量生成率"
    annotation (Dialog(group="输入"));

  input TRANSFORM.Units.ExtraPropertyFlowRate mC_gens[nV,Medium.nC]=
      fillArray_1D(mC_gen, nV) "若各控制体不均匀，则直接设置 mC_gens"
    annotation (Dialog(group="输入"));

equation
  for ic in 1:Medium.nC loop
    for i in 1:nV loop
      mC_flows[i, ic] = mC_gens[i, ic];
    end for;
  end for;

  annotation (
    Icon(coordinateSystem(preserveAspectRatio=false)),
    Diagram(coordinateSystem(preserveAspectRatio=false)));
end GenericTraceGeneration;
