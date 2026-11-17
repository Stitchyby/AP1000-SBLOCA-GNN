within TRANSFORM.AP1000_test.H1970_TimeResponse_Formula;
function solve "Enumerate admissible internal roots; otherwise use outlet branch"
  input Modelica.Units.SI.Pressure p0;
  input Modelica.Units.SI.SpecificEnthalpy h0;
  input Modelica.Units.SI.Length diameter;
  input Modelica.Units.SI.Length length;
  input Real K_entry;
  input Modelica.Units.SI.Length epsilon;
  input Modelica.Units.SI.Pressure pDown=101325;
  input Boolean enabled=true
    "Skip the expensive root search when the break is closed or has no pressure drop";
  output Real Gc(unit="kg/(m2.s)");
  output Modelica.Units.SI.Pressure Pc;
  output Real l_n_over_L;
  output Real regime "0 failed, 1 internal flash, 2 outlet flash";
  output Real solverValid "0 failed, 1 valid";
protected
  Boolean okA;
  Boolean okB;
  Boolean okM;
  Boolean okGrid;
  Real gA;
  Real gB;
  Real gM;
  Real pcA;
  Real pcB;
  Real pcM;
  Real rA;
  Real rB;
  Real rM;
  Real xA;
  Real xB;
  Real xM;
  Real gGrid;
  Real pcGrid;
  Real rGrid;
  Real xGrid;
  Real uA;
  Real uB;
  Real uM;
  Medium.ThermodynamicState state0;
  Real T0;
  Real v0;
  Real mu0;
  Real Pn;
  Real pExit;
  Real deltaP;
  Real gLo;
  Real gHi;
  Real fD;
  Real q;
  Real balance;
  Real lRaw;
algorithm
  Gc := 0;
  Pc := pDown;
  l_n_over_L := 1;
  regime := 0;
  solverValid := 0;

  if enabled then
  uA := Constants.uGrid[1];
  (okA,gA,pcA,rA,xA) := evaluateInternalAtU(
    p0,h0,diameter,length,K_entry,epsilon,pDown,uA);
  for i in 2:Constants.nU loop
    uB := Constants.uGrid[i];
    (okB,gB,pcB,rB,xB) := evaluateInternalAtU(
      p0,h0,diameter,length,K_entry,epsilon,pDown,uB);
    okGrid := okB;
    gGrid := gB;
    pcGrid := pcB;
    rGrid := rB;
    xGrid := xB;
    if okA and okB and rA*rB <= 0 then
      for iteration in 1:42 loop
        uM := 0.5*(uA + uB);
        (okM,gM,pcM,rM,xM) := evaluateInternalAtU(
          p0,h0,diameter,length,K_entry,epsilon,pDown,uM);
        if okM then
          if rA*rM <= 0 then
            uB := uM;
            gB := gM;
            pcB := pcM;
            rB := rM;
          else
            uA := uM;
            gA := gM;
            pcA := pcM;
            rA := rM;
          end if;
        else
          uA := uM;
        end if;
      end for;
      uM := 0.5*(uA + uB);
      (okM,gM,pcM,rM,xM) := evaluateInternalAtU(
        p0,h0,diameter,length,K_entry,epsilon,pDown,uM);
      if okM and (solverValid < 0.5 or gM > Gc) then
        Gc := gM;
        Pc := pcM;
        l_n_over_L := uM;
        regime := 1;
        solverValid := 1;
      end if;
    end if;
    uA := Constants.uGrid[i];
    okA := okGrid;
    gA := gGrid;
    pcA := pcGrid;
    rA := rGrid;
    xA := xGrid;
  end for;

  if solverValid < 0.5 then
    state0 := Medium.setState_ph(p0, h0);
    T0 := Medium.temperature(state0);
    v0 := 1/Medium.density(state0);
    mu0 := Medium.dynamicViscosity(state0);
    Pn := Constants.onsetFactor*Medium.saturationPressure(T0);
    pExit := max(pDown, Pn);
    deltaP := p0 - pExit;
    if deltaP > 0 then
      gLo := 1e-9;
      gHi := sqrt(2*deltaP/(v0*(1 + K_entry)));
      for iteration in 1:60 loop
        gM := 0.5*(gLo + gHi);
        fD := frictionFactor(gM*diameter/mu0, epsilon/diameter);
        q := 0.5*gM*gM*v0;
        balance := q*(1 + K_entry + fD*length/diameter) - deltaP;
        if balance > 0 then
          gHi := gM;
        else
          gLo := gM;
        end if;
      end for;
      gM := 0.5*(gLo + gHi);
      fD := frictionFactor(gM*diameter/mu0, epsilon/diameter);
      lRaw := diameter/fD*(2*(p0 - Pn)/(gM*gM*v0) - (1 + K_entry));
      if lRaw >= length - max(1e-9, 1e-8*length) then
        Gc := gM;
        Pc := pExit;
        l_n_over_L := lRaw/length;
        regime := 2;
        solverValid := 1;
      end if;
    end if;
  end if;
  end if;
end solve;
