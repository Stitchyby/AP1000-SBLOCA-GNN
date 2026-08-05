within TRANSFORM.Fluid.ClosureRelations.InternalTraceGeneration.Models.DistributedVolume_Trace_1D;
partial model PartialInternalTraceGeneration
  replaceable package Medium = Modelica.Media.Water.StandardWater
    constrainedby Modelica.Media.Interfaces.PartialMedium "介质属性"
    annotation (choicesAllMatching=true, Dialog(tab="内部接口"));

  parameter Integer nV(min=1) = 1 "离散控制体数量"
    annotation (Dialog(tab="内部接口"));

  input Medium.ThermodynamicState[nV] states "各控制体热力学状态"
    annotation (Dialog(tab="内部接口", group="输入"));

  input TRANSFORM.Units.ExtraProperty Cs[nV,Medium.nC]
    "各控制体中示踪组分的质量比值"
    annotation (Dialog(group="输入", tab="内部接口"));

  input SI.Volume Vs[nV]
    "各控制体体积"
    annotation (Dialog(tab="内部接口", group="输入"));

  input SI.Diameter dimensions[nV]
    "特征尺寸（例如水力直径）"
    annotation (Dialog(tab="内部接口", group="输入"));

  input SI.Area crossAreas[nV] "各控制体横截面积"
    annotation (Dialog(tab="内部接口", group="输入"));

  input SI.Length dlengths[nV]
    "各控制体长度"
    annotation (Dialog(tab="内部接口", group="输入"));

  // 由具体模型定义的输出变量
  output TRANSFORM.Units.ExtraPropertyFlowRate mC_flows[nV,Medium.nC]
    "内部示踪组分质量生成率"
    annotation (Dialog(
      group="输出",
      tab="内部接口",
      enable=false));

  annotation (
    Icon(coordinateSystem(preserveAspectRatio=false), graphics={
      Bitmap(extent={{-120,-100},{120,100}},
      fileName="modelica://TRANSFORM/Resources/Images/Icons/ClosureModel_Ngen.jpg")}),
    Diagram(coordinateSystem(preserveAspectRatio=false)));
end PartialInternalTraceGeneration;
