# 压力曲线问题与下一步改进说明

## 当前结论

事件时间已经基本对齐，尤其是 4 inch 和 6 inch 的 ADS/IRWST 序列已经能按论文时间出现。但压力曲线仍然没有同步对齐，这说明当前模型主要误差已经不在控制逻辑，而在热工水力平衡：

- 破口泄放能力；
- 低压两相/临界流模型；
- ACC/CMT/DVI 补水对 RCS 压力的支撑；
- 简化 lumped 容腔和管段对压力传播、汽液分离、两相滞留的表达能力。

## 为什么之前压力拟合不好

1. 破口模型偏“平滑泄放”

   当前破口由早期 `ValveVaporizing` 加后期 `ValveIncompressible` 两相补偿支路组成。这个结构解决了 6 inch 后期流量塌缩问题，但整体仍是平滑阀模型，缺少 RELAP5 里可能出现的两相临界流、间歇喷放、汽液相含率快速变化等特征。

2. 2 inch 和 4 inch 中后期泄放偏弱

   压力检查点显示，2 inch 和 4 inch 在 800-1600 s 明显偏高。尤其 4 inch，模型压力从 800 s 到 1600 s 明显高于论文，说明中后期破口泄放不足，或者 ACC/CMT 补水把压力托得过高。

3. 6 inch 虽然事件时间对齐，但 1600 s 前压力仍偏高

   6 inch 的 ACC/ADS/IRWST 已经对齐，但 400-1600 s 压力仍高于论文。因为 ADS1 目标在破口后约 1350 s，ADS4 更晚，所以 1600 s 前的压力偏差不能只靠继续调 ADS 解决。

4. 单一 `k_break_twophase_Av` 不能同时修好 2/4/6 inch

   参数扫描表明：
   - 2 inch 对 `k_break_twophase_Av` 几乎不敏感；
   - 4 inch 对它很敏感，提高到 0.50 时 1600 s 压力偏差明显改善；
   - 6 inch 提高该系数会显著增加数值负担。

   所以压力修正不能用一个全局破口倍率完成，必须按破口尺寸或热工状态分区处理。

## 已完成的压力扫描

见：

- `pressure_sweep_break_twophase_1600.md`
- `pressure_sweep_break_twophase_1600.csv`

关键结果：

| 工况 | 方案 | 1600 s 压力偏差 |
|---|---|---:|
| 2 inch | k=0.20 | +2.216 MPa |
| 2 inch | k=0.50 | +2.196 MPa |
| 4 inch | k=0.20 | +1.884 MPa |
| 4 inch | k=0.35 | +1.039 MPa |
| 4 inch | k=0.50 | +0.335 MPa |
| 6 inch | k=0.20 | +0.830 MPa |

这个结果说明：4 inch 可以通过增强低压两相泄放改善压力，但 2 inch 需要另找机理，6 inch 需要避免粗暴增强。

## 为什么没有直接把 k=0.50 写入主模型

我尝试把 4 inch 附近的两相破口有效面积写成尺寸相关修正，但 4 inch 长窗口在 409-410 s 附近出现 IF97 物性越界，说明该正式写法在当前模型结构里数值裕度不足。

因此我已回退这部分正式改动，保留稳定主模型，并保留扫描结果作为下一步调参依据。

## 建议下一步

1. 优先改 4 inch 压力，但采用更稳的方式：

   不直接增大阀 `Av`，而是调整两相支路启用权重，例如：

   - 提前或加宽 `break_twophase_p_high / break_twophase_p_low` 的启用区间；
   - 调整 `break_subcool_high / break_subcool_low`，让两相支路更平滑进入；
   - 只对中等破口使用更平缓的权重，而不是硬切面积倍率。

2. 4 inch 每次只跑到 2000 s 做压力短窗筛选。

   只有压力改善且没有物性越界后，再跑 4100 s 长窗检查 ADS/IRWST。

3. 2 inch 单独处理。

   2 inch 对两相破口面积倍率不敏感，说明后期压力平台可能来自：

   - 小破口后期论文流量尖峰/间歇流没有被模型捕捉；
   - CMT/ACC/DVI 补水支撑压力；
   - PRHR/SG 残余换热或 lumped 容积导致降压慢。

   2 inch 不建议和 4 inch 用同一个破口系数一起调。

4. 6 inch 暂时不要继续加强破口。

   6 inch 事件链已经很好，压力仍偏高但幅度小于 4 inch；粗暴增强两相支路会带来数值负担。更合理的是等 4 inch 压力机理稳定后，再做 6 inch 小幅、单独验证。

## 2026-06-17 后续尝试

新增了 4 inch 两相支路“启用压力区间”扫描脚本：

- `simulate_pressure_sweep_4inch_activation_2000.mos`
- `extract_pressure_sweep_4inch_activation_2000.mos`
- `analyze_pressure_sweep_4inch_activation.py`

还新增了单案例脚本：

- `simulate_4inch_activation_p50_40_2000.mos`
- `extract_4inch_activation_p50_40_2000.mos`

目标是保持 `k_break_twophase_Av=0.20` 不变，只把两相支路启用区间从 `4.5/3.5 MPa` 提前到 `5.0/4.0 MPa`。这条路线比直接增大 `Av` 更温和，理论上更适合做正式模型修正。

当前批处理运行没有留下可用 MAT/CSV，因此还不能确认该方案的压力改善量。下一次建议用 Dymola GUI 或一个已知稳定的单工况脚本模板单独跑 `simulate_4inch_activation_p50_40_2000.mos`，确认可运行后再继续扩展扫描。
