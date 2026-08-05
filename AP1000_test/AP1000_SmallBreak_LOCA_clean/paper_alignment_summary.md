# Paper Alignment Snapshot

Baseline result: `asymmetric_physical_5400.csv`.

## 2-inch event timing

| Event | Paper (s) | Model (s) | Delta (s) |
|---|---:|---:|---:|
| break_start | 0.000 | 0.000 | +0.000 |
| reactor_trip | 52.035 | 56.000 | +3.965 |
| S_signal | 61.765 | 59.000 | -2.765 |
| CMT_injection | 63.770 | 61.000 | -2.770 |
| RCP_coastdown | 69.070 | 66.300 | -2.770 |
| ACC_injection | 635.120 | 637.000 | +1.880 |
| ADS1_open | 4011.701 | 4018.000 | +6.299 |
| ADS2_open | 4059.701 | 4066.000 | +6.299 |
| ADS3_open | 4179.701 | 4186.000 | +6.299 |
| ADS4_open | 4396.723 | 4396.000 | -0.723 |
| IRWST_injection | 4878.310 | 4878.000 | -0.310 |

## Curve-level checks from current model

- Pressurizer pressure at 1600 s absolute time: 4.302 MPa.
- Pressurizer pressure at 2400 s absolute time: 3.985 MPa.
- Pressurizer pressure at 5400 s absolute time: 2.135 MPa.
- Peak absolute break flow after break: 231.319 kg/s.
- Peak ACC injection after break: 73.765 kg/s.
- Peak IRWST injection after break: 3.457 kg/s.

## Interpretation

- Table 4.2 can be compared exactly because event times are numeric.
- Figures 4.2-4.4 are bitmap curves in the provided screenshots; rigorous curve matching still needs digitized paper data.
- The current ADS4 is one hydraulic equivalent valve for ADS4 A/B total flow area. This is acceptable for pressure/event comparison, but a diagram label or two half-area parallel valves would be clearer for reporting.
