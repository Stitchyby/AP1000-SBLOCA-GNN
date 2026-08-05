# AP1000 SBLOCA 2/4/6 inch Comparison

This report compares the current Modelica/TRANSFORM 1+3 asymmetric cold-leg model with the paper results.

## 1. Event-time comparison

| Size | Event | Paper (s) | Model (s) | Delta (s) |
|---|---|---:|---:|---:|
| 2inch | break_start | 0.000 | n/a | n/a |
| 2inch | reactor_trip | 52.035 | 56.000 | +3.965 |
| 2inch | S_signal | 61.765 | 59.000 | -2.765 |
| 2inch | CMT_injection | 63.770 | 61.000 | -2.770 |
| 2inch | RCP_coastdown | 69.070 | n/a | n/a |
| 2inch | ACC_injection | 635.120 | 637.000 | +1.880 |
| 2inch | ADS1_open | 4011.701 | 3988.000 | -23.701 |
| 2inch | ADS2_open | 4059.701 | 4036.000 | -23.701 |
| 2inch | ADS3_open | 4179.701 | 4156.000 | -23.701 |
| 2inch | ADS4_open | 4396.723 | 4360.000 | -36.723 |
| 2inch | IRWST_injection | 4878.310 | 4842.000 | -36.310 |
| 4inch | break_start | 0.000 | n/a | n/a |
| 4inch | reactor_trip | 7.770 | 14.000 | +6.230 |
| 4inch | S_signal | 16.110 | 16.000 | -0.110 |
| 4inch | CMT_injection | 18.115 | 18.000 | -0.115 |
| 4inch | RCP_coastdown | 23.415 | n/a | n/a |
| 4inch | ACC_injection | 406.635 | 413.000 | +6.365 |
| 4inch | ADS1_open | 2762.555 | n/a | n/a |
| 4inch | ADS2_open | 2810.556 | n/a | n/a |
| 4inch | ADS3_open | 2930.556 | n/a | n/a |
| 4inch | ADS4_open | 3205.674 | n/a | n/a |
| 4inch | IRWST_injection | 3632.664 | n/a | n/a |
| 6inch | break_start | 0.000 | n/a | n/a |
| 6inch | reactor_trip | 3.610 | 7.000 | +3.390 |
| 6inch | S_signal | 10.275 | 8.000 | -2.275 |
| 6inch | CMT_injection | 12.280 | 10.000 | -2.280 |
| 6inch | RCP_coastdown | 17.580 | n/a | n/a |
| 6inch | ACC_injection | 176.643 | 251.000 | +74.357 |
| 6inch | ADS1_open | 1350.590 | n/a | n/a |
| 6inch | ADS2_open | 1498.590 | n/a | n/a |
| 6inch | ADS3_open | 1518.590 | n/a | n/a |
| 6inch | ADS4_open | 1667.185 | n/a | n/a |
| 6inch | IRWST_injection | 1981.870 | n/a | n/a |

## 2. RCS pressure comparison

Paper figure:
![paper pressure](C:\Users\Lenovo\AppData\Local\Temp\codex-clipboard-ef382f50-9154-4427-9a14-a639ee9fa69d.png)

Current model:
![model pressure](D:\桌面2\yby_modelica\TRANSFORM-Library-master\TRANSFORM\AP1000_test\AP1000_SmallBreak_LOCA_clean\paper_compare_outputs\model_pressure_246.png)

## 3. Break-flow comparison

Paper figure:
![paper break](C:\Users\Lenovo\AppData\Local\Temp\codex-clipboard-3d2fb1a3-1ef7-4ea9-8d88-326a7d78a77f.png)

Current model:
![model break](D:\桌面2\yby_modelica\TRANSFORM-Library-master\TRANSFORM\AP1000_test\AP1000_SmallBreak_LOCA_clean\paper_compare_outputs\model_breakflow_246.png)

## 4. CMT / ACC / IRWST flow comparison

The paper curve is a screenshot, so this section is qualitative unless the paper is digitized.

### 2 inch
![paper inject 2inch](D:\桌面2\yby_modelica\TRANSFORM-Library-master\TRANSFORM\AP1000_test\AP1000_SmallBreak_LOCA_clean\paper_compare_outputs\paper_injection_2inch.png)
![model inject 2inch](D:\桌面2\yby_modelica\TRANSFORM-Library-master\TRANSFORM\AP1000_test\AP1000_SmallBreak_LOCA_clean\paper_compare_outputs\model_injection_2inch.png)

### 4 inch
![paper inject 4inch](D:\桌面2\yby_modelica\TRANSFORM-Library-master\TRANSFORM\AP1000_test\AP1000_SmallBreak_LOCA_clean\paper_compare_outputs\paper_injection_4inch.png)
![model inject 4inch](D:\桌面2\yby_modelica\TRANSFORM-Library-master\TRANSFORM\AP1000_test\AP1000_SmallBreak_LOCA_clean\paper_compare_outputs\model_injection_4inch.png)

### 6 inch
![paper inject 6inch](D:\桌面2\yby_modelica\TRANSFORM-Library-master\TRANSFORM\AP1000_test\AP1000_SmallBreak_LOCA_clean\paper_compare_outputs\paper_injection_6inch.png)
![model inject 6inch](D:\桌面2\yby_modelica\TRANSFORM-Library-master\TRANSFORM\AP1000_test\AP1000_SmallBreak_LOCA_clean\paper_compare_outputs\model_injection_6inch.png)

## 5. Current judgement

- `2 inch`: event sequence is close to the paper; long-term pressure remains somewhat higher than the paper curve.
- `4 inch`: early timing is close, and the pressure trend now matches the paper order better, but the model still depressurizes a bit slowly in the middle window.
- `6 inch`: the revised break model improves late depressurization substantially, but ADS/IRWST still do not trigger on the paper schedule, so the safety-injection sequence is still mismatched.
