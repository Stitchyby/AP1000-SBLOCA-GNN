within TRANSFORM.AP1000_test.H1970_TimeResponse_MLP_B1.Examples;
model TestPoints "LOFT L3-1 experimental time-series comparison set"
  constant Integer n = 21;
  parameter String runId[n] = {
    "L3-1_t023s","L3-1_t024s","L3-1_t025s","L3-1_t026s",
    "L3-1_t027s","L3-1_t028s","L3-1_t029s","L3-1_t030s",
    "L3-1_t031s","L3-1_t032s","L3-1_t033s","L3-1_t034s",
    "L3-1_t035s","L3-1_t036s","L3-1_t037s","L3-1_t038s",
    "L3-1_t039s","L3-1_t040s","L3-1_t041s","L3-1_t042s",
    "L3-1_t043s"};
  parameter Modelica.Units.SI.Pressure P0[n] = {
    8259004.739336492,8167671.755725189,8098010.267869016,
    8038558.056692434,7964469.592552287,7908426.066981016,
    7851538.914534297,7794308.618757241,7752596.442904319,
    7714747.582448501,7681430.935981631,7656519.835549147,
    7631608.735116663,7609284.188034187,7588466.88034188,
    7606167.627835448,7569107.335490829,7560815.696649028,
    7523806.566320813,7527975.610222296,7523279.240017583};
  parameter Modelica.Units.SI.SpecificEnthalpy h0[n] = {
    1253865.191408577,1253293.7668611188,1253481.1819600365,
    1256044.6202712173,1256149.5036052845,1256466.7661260956,
    1256500.899565147,1257422.5726682614,1261628.6361830868,
    1262917.9798494503,1264291.3957077884,1264776.2479302192,
    1265852.3607271628,1266818.043020904,1267524.485343664,
    1270247.7337909036,1269647.916322367,1269974.7697923314,
    1270971.4817777453,1270764.689628254,1271875.4855161111};
  parameter Modelica.Units.SI.Length D[n] = fill(0.016191356405841,n);
  parameter Modelica.Units.SI.Length L[n] = fill(0.054,n);
  parameter Real K_entry[n] = fill(0.23,n);
  parameter Modelica.Units.SI.Length epsilon[n] = fill(2.5e-05,n);
  parameter Real G_exp[n](each unit="kg/(m2.s)") = {
    81160.92547465015,80605.32595017248,80049.72642569483,
    79518.98753091774,79012.30671277748,78505.62589463723,
    77980.71055919322,77425.11103471552,76869.51151023782,
    76351.19290887292,75964.97837208275,75578.76383529259,
    75192.54929850242,74806.33476171225,74035.81757385423,
    72986.19269900337,72331.37412103899,71715.3719256264,
    71099.36973021382,70585.05811826065,70107.16191964071};

  parameter Modelica.Units.SI.Pressure pDown[n] = {
    151474.62039430102,151720.02991811055,151965.43944192005,
    152210.8489657296,152456.2584895391,152701.66801334862,
    152947.07753715813,153172.46974495036,153367.5727752534,
    153562.6758055564,153757.77883585944,153952.88186616247,
    154147.9848964655,154343.08792676852,154538.19095707155,
    154733.29398737458,154928.3970176776,155123.50004798063,
    155318.60307828366,155513.7061085867,155708.80913888972};
  Modelica.Units.SI.Pressure pEval[n];
  Real Gc[n](each unit="kg/(m2.s)");
  Modelica.Units.SI.Pressure Pc[n];
  Real insideTrainingBox[n](each min=0, each max=1);
  Real absPctError[n];
  Real meanAbsPctError;
  Real meanAbsPctErrorInsideTrainingBox;
  Real rmse(unit="kg/(m2.s)");
  Real maxAbsPctError;
  Real nInsideTrainingBox;
equation
  for i in 1:n loop
    pEval[i] = P0[i]*(1 + 1e-10*sin(2*Modelica.Constants.pi*time));
    (Gc[i], Pc[i], insideTrainingBox[i]) = predict(
      pEval[i], h0[i], D[i], L[i], K_entry[i], epsilon[i]);
    absPctError[i] = 100*abs(Gc[i] - G_exp[i])/G_exp[i];
  end for;
  meanAbsPctError = sum(absPctError)/n;
  meanAbsPctErrorInsideTrainingBox =
    sum(absPctError .* insideTrainingBox)/max(1, nInsideTrainingBox);
  rmse = sqrt(sum((Gc - G_exp).^2)/n);
  maxAbsPctError = max(absPctError);
  nInsideTrainingBox = sum(insideTrainingBox);
  annotation (experiment(StopTime=1, Interval=0.005, Tolerance=1e-8));
end TestPoints;
