within TRANSFORM.AP1000_test.AP1000_SmallBreak_LOCA.BaseClasses;
partial model Partial_SubSystem_A
  extends Partial_SubSystem;
  extends Record_SubSystem_A;
  import Modelica.Constants;
   Fluid.Interfaces.FluidPort_State      port_a(redeclare package Medium =
         Medium, m_flow(min=if allowFlowReversal then -Constants.inf else 0))
     "Fluid connector a (positive design flow direction is from port_a to port_b)"
     annotation (Placement(transformation(extent={{150,-50},{170,-30}}),
         iconTransformation(extent={{150,-50},{170,-30}})));
   Fluid.Interfaces.FluidPort_Flow       port_b(redeclare package Medium =
         Medium, m_flow(max=if allowFlowReversal then +Constants.inf else 0))
     "Fluid connector b (positive design flow direction is from port_a to port_b)"
     annotation (Placement(transformation(extent={{150,30},{170,50}}),
        iconTransformation(extent={{150,30},{170,50}})));
  annotation (
    defaultComponentName="PHS",
    Icon(coordinateSystem(preserveAspectRatio=false, extent={{-160,-140},{160,
            140}})),
    Diagram(coordinateSystem(preserveAspectRatio=false, extent={{-160,-140},{
            160,140}})));
end Partial_SubSystem_A;
