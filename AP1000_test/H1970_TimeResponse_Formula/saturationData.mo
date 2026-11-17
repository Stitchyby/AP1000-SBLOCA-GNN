within TRANSFORM.AP1000_test.H1970_TimeResponse_Formula;
function saturationData "Saturated liquid/vapor properties at pressure"
  input Modelica.Units.SI.Pressure p;
  output Modelica.Units.SI.SpecificVolume vl;
  output Modelica.Units.SI.SpecificVolume vg;
  output Modelica.Units.SI.SpecificEntropy sf;
  output Modelica.Units.SI.SpecificEntropy sg;
  output Modelica.Units.SI.DynamicViscosity muL;
  output Modelica.Units.SI.DynamicViscosity muG;
protected
  Medium.SaturationProperties sat;
  Medium.ThermodynamicState stateL;
  Medium.ThermodynamicState stateG;
algorithm
  sat := Medium.setSat_p(p);
  stateL := Medium.setBubbleState(sat);
  stateG := Medium.setDewState(sat);
  vl := 1/Medium.density(stateL);
  vg := 1/Medium.density(stateG);
  sf := Medium.specificEntropy(stateL);
  sg := Medium.specificEntropy(stateG);
  muL := Medium.dynamicViscosity(stateL);
  muG := Medium.dynamicViscosity(stateG);
end saturationData;
