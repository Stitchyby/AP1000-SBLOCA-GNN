within TRANSFORM.AP1000_test.H1970_TimeResponse_Formula;
function evaluateInternalAtU
  "Solve onset and critical equations at prescribed u=l_n/L, then return pressure residual"
  input Modelica.Units.SI.Pressure p0;
  input Modelica.Units.SI.SpecificEnthalpy h0;
  input Modelica.Units.SI.Length diameter;
  input Modelica.Units.SI.Length length;
  input Real K_entry;
  input Modelica.Units.SI.Length epsilon;
  input Modelica.Units.SI.Pressure pDown;
  input Real u;
  output Boolean valid;
  output Real G(unit="kg/(m2.s)");
  output Modelica.Units.SI.Pressure Pc;
  output Modelica.Units.SI.Pressure pressureResidual;
  output Real xCritical;
protected
  Medium.ThermodynamicState state0;
  Real T0;
  Real s0;
  Real rho0;
  Real v0;
  Real mu0;
  Real Pn;
  Real deltaPOnset;
  Real lOnset;
  Real Ldev;
  Real gLo;
  Real gHi;
  Real gMid;
  Real fD;
  Real onsetResidual;
  Real pcLo;
  Real pcHi;
  Real pcA;
  Real pcB;
  Real pcM;
  Real rA;
  Real rB;
  Real rM;
  Real xA;
  Real xB;
  Real xM;
  Real vlA;
  Real vgA;
  Real vlB;
  Real vgB;
  Real vlM;
  Real vgM;
  Real phiA;
  Real phiB;
  Real phiM;
  Boolean okA;
  Boolean okB;
  Boolean okM;
  Boolean bracketFound;
  Real q;
  Real dpEntry;
  Real dpFL;
  Real pStart;
  Real half;
  Real distance;
  Real pLocal;
  Real vl;
  Real vg;
  Real sf;
  Real sg;
  Real muL;
  Real muG;
  Real xE;
  Real NH;
  Real xLocal;
  Real phiLo2;
  Real dpFTP;
  Real vlStart;
  Real vgStart;
  Real sfStart;
  Real sgStart;
  Real muLStart;
  Real muGStart;
  Real vmCritical;
  Real dpAcc;
algorithm
  valid := false;
  G := 0;
  Pc := pDown;
  pressureResidual := 1e30;
  xCritical := 0;
  state0 := Medium.setState_ph(p0, h0);
  T0 := Medium.temperature(state0);
  s0 := Medium.specificEntropy(state0);
  rho0 := Medium.density(state0);
  v0 := 1/rho0;
  mu0 := Medium.dynamicViscosity(state0);
  Pn := Constants.onsetFactor*Medium.saturationPressure(T0);
  deltaPOnset := p0 - Pn;
  lOnset := u*length;
  Ldev := length - lOnset;

  if deltaPOnset > 0 and u > 0 and u < 1 then
    gLo := 1;
    gHi := 2e5;
    for grow in 1:4 loop
      fD := frictionFactor(gHi*diameter/mu0, epsilon/diameter);
      onsetResidual := 0.5*gHi*gHi*v0*(1 + K_entry + fD*lOnset/diameter) - deltaPOnset;
      if onsetResidual < 0 then
        gHi := 2*gHi;
      end if;
    end for;
    for iteration in 1:55 loop
      gMid := 0.5*(gLo + gHi);
      fD := frictionFactor(gMid*diameter/mu0, epsilon/diameter);
      onsetResidual := 0.5*gMid*gMid*v0*(1 + K_entry + fD*lOnset/diameter) - deltaPOnset;
      if onsetResidual > 0 then
        gHi := gMid;
      else
        gLo := gMid;
      end if;
    end for;
    G := 0.5*(gLo + gHi);

    pcLo := max(pDown*1.000001, 701);
    pcHi := min(p0*0.999999, Pn*0.999999);
    bracketFound := false;
    pcA := pcLo;
    (okA,rA,xA,vlA,vgA,phiA) := criticalTerms(s0,v0,G,pcA,diameter,Ldev);
    for i in 2:18 loop
      pcB := exp(log(pcLo) + (i - 1)*(log(pcHi) - log(pcLo))/17);
      (okB,rB,xB,vlB,vgB,phiB) := criticalTerms(s0,v0,G,pcB,diameter,Ldev);
      if not bracketFound and okA and okB and rA*rB <= 0 then
        bracketFound := true;
        for iteration in 1:48 loop
          pcM := 0.5*(pcA + pcB);
          (okM,rM,xM,vlM,vgM,phiM) := criticalTerms(s0,v0,G,pcM,diameter,Ldev);
          if okM then
            if rA*rM <= 0 then
              pcB := pcM;
              rB := rM;
            else
              pcA := pcM;
              rA := rM;
            end if;
          else
            pcA := pcM;
          end if;
        end for;
        Pc := 0.5*(pcA + pcB);
        (okM,rM,xCritical,vlM,vgM,phiM) := criticalTerms(s0,v0,G,Pc,diameter,Ldev);
      end if;
      if not bracketFound then
        pcA := pcB;
        rA := rB;
        okA := okB;
      end if;
    end for;

    if bracketFound and okM then
      fD := frictionFactor(G*diameter/mu0, epsilon/diameter);
      q := 0.5*G*G*v0;
      dpEntry := (1 + K_entry)*q;
      dpFL := fD*lOnset/diameter*q;
      pStart := p0 - dpEntry - dpFL;
      half := 0.5*Ldev;
      dpFTP := 0;
      for j in 1:Constants.nGauss loop
        distance := half*(Constants.gaussX[j] + 1);
        pLocal := pStart + (Pc - pStart)*distance/Ldev;
        (vl,vg,sf,sg,muL,muG) := saturationData(pLocal);
        xE := (s0 - sf)/(sg - sf);
        if xE <= 0 then
          xLocal := 0;
        else
          NH := if xE < 0.05 then 20*xE else 1;
          xLocal := phiM*NH*xE*(1 - exp(-Constants.B_Henry*distance/diameter));
        end if;
        phiLo2 := (1 + xLocal*(vg/vl - 1))*(1 + xLocal*(muL/muG - 1))^(-0.25);
        fD := frictionFactor(G*diameter/muL, epsilon/diameter);
        dpFTP := dpFTP + half*Constants.gaussW[j]*phiLo2*fD*G*G*vl/(2*diameter);
      end for;
      (vlStart,vgStart,sfStart,sgStart,muLStart,muGStart) := saturationData(pStart);
      vmCritical := (1 - xCritical)*vlM + xCritical*vgM;
      dpAcc := G*G*(vmCritical - vlStart);
      pressureResidual := p0 - Pc - (dpEntry + dpFL + dpFTP + dpAcc);
      valid := abs(pStart - Pn) <= max(2, 5e-6*p0) and xCritical >= 0 and xCritical < 1;
    end if;
  end if;
end evaluateInternalAtU;
