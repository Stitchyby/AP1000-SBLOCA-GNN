# AP1000 SBLOCA 1+3 cold-leg calibration

## Current baseline

All subsequent model changes and comparisons shall use the 1+3 asymmetric
cold-leg model in this directory as the baseline:

```text
Examples.AP1000_SBLOCA_Top
result file: SBLOCA_asymmetric_2400.mat
```

Results from `SBLOCA_RCP10_ADS4_2400.mat` and
`SBLOCA_ADS4_IRWST_cross2351_2400.mat` are time-triggered ADS debug cases.
They must not be reported as the default physical-trigger baseline.

## Topology

- `coldlegBroken`: one physical cold leg (`nParallel=1`).
- `coldleg`: three intact cold legs represented in parallel (`nParallel=3`).
- The 2-inch break is connected only to `coldlegBroken`.
- `coldLegSplit` and `coldLegMerge` are 0.05 m3 physical junction volumes.
- The existing four-pump prescribed total-flow model is retained upstream.

## Resistance preservation

The original common cold-leg resistance produced a nominal pressure drop of
approximately 1 Pa at the total primary flow. The split branches retain the
same pressure drop:

```text
R_broken = dp_nominal / (m_total/4)
R_intact = dp_nominal / (3*m_total/4)
```

Therefore the parallel equivalent resistance and the nominal 1:3 flow split
are preserved. Calibration multipliers are available in `Data_CMT.mo`:

```modelica
k_coldleg_broken_resistance
k_coldleg_intact_resistance
```

Both remain at 1.0 because the nominal flow split is exactly 1:3 and the
system pressure response remains consistent with the previous baseline.

## Break calibration

`Cd_break=1.0` is retained. The 1+3 model gives:

- maximum early break flow: 231.4 kg/s;
- previous lumped model: 231.8 kg/s;
- difference: about -0.17%;
- reactor trip: 456 s absolute, unchanged;
- ACC first flow: 1037 s, versus 1036 s previously.

Changing the break coefficient is not justified by the topology change.

## Dymola verification

- `checkModel`: successful, 17695 equations before diagnostic expressions.
- 700 s simulation: successful.
- 1100 s simulation: successful.
- 2400 s simulation: successful in about 99 s wall-clock time.

## Recommended result variables

```modelica
PHS.coldLegBrokenFlowUpstream.y
PHS.coldLegBrokenFlowToDowncomer.y
PHS.coldLegIntactFlowTotal.y
PHS.coldLegPerLegFlowDifference.y
PHS.coldBreakValve.m_flow
```

## Paper-trigger ADS baseline

The current physical-trigger milestone is:

```text
result file: SBLOCA_asymmetric_physical_4900.mat
extracted data: asymmetric_physical_4900.csv
solver: Esdirk45a
stop time: 4900 s
simulation status: successful
```

The break occurs at 400 s. Event times below are relative to the break:

| Event | Current model | Paper | Difference |
|---|---:|---:|---:|
| Reactor trip | about 52 s | 52.035 s | about 0 s |
| S/CMT actuation | about 62 s | 61.765/63.770 s | within 2 s |
| RCP trip | about 69 s | 69.070 s | about 0 s |
| ACC first injection | 637 s | 635.120 s | +1.9 s |
| ADS-1 | 3980 s | 4011.701 s | -31.7 s |
| ADS-2 | 4030 s | 4059.701 s | -29.7 s |
| ADS-3 | 4150 s | 4179.701 s | -29.7 s |
| ADS-4 | 4394 s | 4396.723 s | -2.7 s |

The following calibrated simplifications are required because the current
`ExpansionTank_1Port` CMT does not resolve a geometric liquid level or gas
breakthrough:

```modelica
m_flow_CMT_nominal = 100;
ADS4_mass_frac = 0.27;
Av_ADS4 = 3.0e-3;
ADS4_open_time = 30;
CMT_post_ADS4_close_time = 30;
```

`ADS4_mass_frac=0.27` is an equivalent remaining-mass trigger calibrated to
represent the paper's 20% geometric-level signal. It must not be interpreted
as a claim that 27% mass equals 20% level for a real CMT.

After ADS-4, the simplified CMT injection path closes over 30 s. This
represents drain completion and gas breakthrough that are absent from the
single-port expansion-tank model. Without this closure, the model continues
to withdraw pure liquid below the valid inventory range and drives IF97 trial
states outside its thermodynamic domain.

At 4900 s:

- pressurizer pressure is about 1.417 MPa;
- ADS-4 discharge is about 17.4 kg/s;
- the CMT injection path is closed;
- the IRWST isolation command is open, but gravity injection has not started
  because the RCS pressure is still above the available gravity head.

The next verification target is the paper's IRWST injection time, about
5278.31 s absolute (4878.31 s after the break). A direct 5400 s run remains
solver-path sensitive in the low-pressure two-phase region even though the
same model completes at 4900 s.

## Pressure-driven ADS and IRWST milestone

This section supersedes the prescribed-mass-flow ADS description above.
The verified result is:

```text
result file: SBLOCA_asymmetric_physical_5400.mat
extracted data: asymmetric_physical_5400.csv
solver: Esdirk45a
stop time: 5400 s
simulation status: successful
wall-clock time: about 223 s
```

ADS-1/2/3 now use a pressure-driven `ValveVaporizing` connected to the
pressurizer vapor space. The three stages command one third, two thirds, and
the full equivalent flow area. The old `MassFlowBoundary_NoState` prescribed
discharge is no longer used.

The low-pressure critical-region robustness changes are local to this AP1000
package:

- the core pressure-loss model uses nominal viscosity;
- `CoreHeatTransfer_NoViscosity` uses nominal viscosity only in Reynolds and
  Prandtl numbers;
- density, heat capacity, and thermal conductivity remain state dependent;
- no shared TRANSFORM library model was modified.

Latest paper comparison, with the break at 400 s:

| Event | Current absolute time | Current after break | Paper after break | Difference |
|---|---:|---:|---:|---:|
| ACC injection | 1037 s | 637 s | 635.120 s | +1.880 s |
| ADS-1 | 4418 s | 4018 s | 4011.701 s | +6.299 s |
| ADS-2 | 4466 s | 4066 s | 4059.701 s | +6.299 s |
| ADS-3 | 4586 s | 4186 s | 4179.701 s | +6.299 s |
| ADS-4 | 4796 s | 4396 s | 4396.723 s | -0.723 s |
| IRWST first flow | 5278 s | 4878 s | 4878.310 s | -0.310 s |

Current equivalent parameters are:

```modelica
ADS4_mass_frac = 0.31;
Av_ADS123 = 2.25e-2;
dheight_IRWST = 230;
m_flow_IRWST_nominal = 3;
IRWST_delay_after_ADS4 = 482;
IRWST_open_time = 60;
```

`dheight_IRWST=230 m` is a calibrated effective hydraulic head for the
lumped IRWST-to-DVI path. It is not an AP1000 geometric elevation and must be
reported as an equivalent parameter.

The current IRWST check-valve flow starts at 5278 s and remains active through
5400 s. It peaks at about 3.46 kg/s near 5338 s, injects about 270 kg by
5400 s, and the pressurizer pressure is about 2.14 MPa at 5400 s. Matching
longer-term IRWST inventory delivery and the late pressure trend remains the
next physical calibration task.

PRHR is still represented by `PRHR_HeatSink`, an equivalent heat-removal path
from the hot leg to the initially cold IRWST. In the 5270--5400 s window it
removes about 48--50 MW, comparable with the decay-heat level, so the current
comparison error is dominated more by the lumped ADS/IRWST hydraulic paths
than by PRHR heat removal. A resolved PRHR natural-circulation loop should be
added only if later comparisons require PRHR flow or IRWST temperature
stratification, not just the system-pressure and event-time trends.
