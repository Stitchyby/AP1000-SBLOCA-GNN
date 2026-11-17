within TRANSFORM.AP1000_test.H1970_TimeResponse_Formula;
function frictionFactor "Darcy factor with the frozen Colebrook transition rule"
  input Real Re;
  input Real relativeRoughness;
  output Real f;
protected
  Real laminar;
  Real turbulent;
  Real updated;
  Real fraction;
  Real weight;
algorithm
  laminar := 64/max(Re, 1e-12);
  turbulent := (-1.8*Modelica.Math.log10((max(relativeRoughness, 0)/3.7)^1.11
    + 6.9/max(Re, 1e-12)))^(-2);
  for i in 1:50 loop
    updated := (-2*Modelica.Math.log10(max(relativeRoughness, 0)/3.7
      + 2.51/(max(Re, 1e-12)*sqrt(turbulent))))^(-2);
    turbulent := updated;
  end for;
  if Re <= 2300 then
    f := laminar;
  elseif Re >= 4000 then
    f := turbulent;
  else
    fraction := (Re - 2300)/1700;
    weight := fraction*fraction*(3 - 2*fraction);
    f := (1 - weight)*laminar + weight*turbulent;
  end if;
end frictionFactor;
