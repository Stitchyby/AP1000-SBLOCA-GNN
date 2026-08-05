# AP1000 SBLOCA 主泵惰转模型第一版实现记录

## 修改边界

本轮只修改 `AP1000_SBLOCA_LetfAndRight_PumpCorrect`，原稳态包
`AP1000_SBLOCA_LetfAndRight` 未修改。四根冷管段继续分别保留；每个环路使用
一个 `nParallel=2` 的等效泵组代表两台相同并联主泵，共两个等效泵组。

## 组件与控制逻辑

- 包装模型：`RCP_Coastdown`
- 控制器：`RCP_CoastdownControl`
- 水力泵：`TRANSFORM.Fluid.Machines.Pump(nParallel=2, controlType="RPM")`
- 泵后串联：`TRANSFORM.Fluid.FittingsAndResistances.NominalLoss`
- 额定转速：`N_nominal = 1800 rpm`
- S 信号后延迟：`tripDelay = 7.3 s`
- 首轮惰转函数：`nRel = 1/(1 + tau/T_coast)`，`T_coast = 5.6 s`
- 单泵额定质量流量：`3792.5332 kg/s`；每组端口总额定流量约 `7585.07 kg/s`
- 原模型 1200 s 稳态反算净压升：`dp_net_nominal = 534697 Pa`
- 首轮停泵被动阻力：`dp_loss_nominal = 50000 Pa`
- 泵主动额定压升：`584697 Pa = dp_net_nominal + dp_loss_nominal`
- 不设置止回阀，允许停泵后的自然循环和反向流动

两个等效泵组避免了四台库泵同时引入四组零容积内部介质状态，同时仍保留库泵
随转速和流量变化的扬程曲线。四根冷管段独立存在，因此破口支路和完整支路的
流量仍由各自管路状态分配；泵组本身使用两根冷管段的环路合计流量。

`T_coast=5.6 s` 和 `dp_loss_nominal=50 kPa` 都是可调首轮参数。金高俊论文
图 1 给出的是厂家归一化流量曲线，不是转速曲线，因此没有把图中 Q/Q0
直接作为 N/N0。后续应由完整事故计算得到 Q/Q0，再与图像读取近似值校准。

## 稳态回归（1200 s，无破口）

| 量 | 原模型 | PumpCorrect | 相对偏差 |
|---|---:|---:|---:|
| 环路 1 流量 (kg/s) | 7585.066 | 7578.496 | -0.0866% |
| 环路 2 流量 (kg/s) | 7585.066 | 7578.497 | -0.0866% |
| 主泵净压升 (Pa) | 534697 | 533846.7 | -0.1590% |
| RCS 压力 (Pa) | 15512227 | 15511411 | -0.0053% |
| 堆芯流量 (kg/s) | 14269.236 | 14256.842 | -0.0869% |
| 堆芯入口温度 (K) | 554.422 | 554.490 | +0.0123% |
| 堆芯出口温度 (K) | 594.987 | 595.038 | +0.0086% |
| 堆芯功率 (W) | 3.414073e9 | 3.410736e9 | -0.0977% |

所有回归量均满足任务书提出的 0.5% 原则性门槛。新泵额定状态下主动压升
约 583717 Pa、被动压降约 49871 Pa、净扬程约 71.47 m。

## 2/4/6 inch 惰转时序单元测试

| 工况 | S 信号 (s) | 计算 tTrip (s) | 论文表中四舍五入值 (s) |
|---|---:|---:|---:|
| 2 inch | 61.765 | 69.065 | 69.07 |
| 4 inch | 16.110 | 23.410 | 23.415（论文原表） |
| 6 inch | 10.275 | 17.575 | 17.58 |

控制器在 tTrip 时的转速仍为 1800 rpm，随后连续下降，不存在跳泵瞬间转速归零。
4 inch 的算术值 `16.110 + 7.3 = 23.410 s`，与任务书引用的 `23.415 s`
相差 0.005 s，属于原论文时刻取样/显示精度差异。

## 已生成验证文件

- `check_pumpcorrect.mos` / `check_pumpcorrect_final.log`
- `sim_steady_PumpCorrect.mos` / `Steady_PumpCorrect.mat`
- `sim_rcp_timing_PumpCorrect.mos` / `RCP_Timing_PumpCorrect.mat`

## 后续标定

下一轮应分别运行完整 2/4/6 inch 事故，输出 N/N0、Q/Q0、泵压差和堆芯流量，
并对 `T_coast = 0.8/1.0/1.2 倍` 与 `dp_loss_nominal = 0.5/1/2 倍`
做灵敏度分析。厂家曲线的安全校核量应使用完整模型算出的 Q/Q0，重点检查
跳泵后约 5-6 s 是否不早于半流量、约 12 s 是否处于 0.30-0.35 附近。

## 2026-07-13 独立水力验证与校准状态更新

- 新增 `Examples.RCP_CoastdownHydraulic_Test` 和
  `simulate_rcp_coastdown_hydraulic.mos`，独立验证结果 `success=true`。
- `S=20 s`，`tTrip=27.3 s`；`tau=5.6/11.2/28 s` 时实际转速分别为
  `900/600/300 rpm`，`qRel` 分别为 `0.49965/0.33310/0.16655`。
- 独立平方阻力回路中 `qRel/nRel` 约为 `0.9993`，主动压升满足转速平方相似律，
  说明泵组结构与控制方程正确。
- 库泵内部初始化现使用 `V_single=0.1 m3`、`energyDynamics=FixedInitial`、
  `massDynamics=DynamicFreeInitial`，已解决完整模型 `t=0` 的 IF97 负温度失败。
- 当前 `T_coast=5.6 s` 仍未按厂家 `Q/Q0` 曲线正式校准。下一步不直接调破口，
  而是先运行完整 AP1000 无破口强制 S 的集成试验，以完整回路 `RCP_qRel`
  对厂家曲线做 `T_coast=0.8/1.0/1.2` 倍灵敏度；参数固定后再用 2/4/6 inch
  事故交叉验证。

### 厂家曲线数据接入与候选函数

- 用户提供的 `pump.csv` 含46个红色修正曲线数字化点，数据本身严格单调，未做
  人为平滑；仅补充 `(0,1)` 后保存为
  `Resources/Data/AP1000/RCP_Coastdown_QRel_Reference.txt`。
- 单参数双曲线最佳时间尺度约 `6.2295 s`，但 RMSE 仍约 `0.01914`；因此控制器
  增加可调指数，形式为
  `nRel=1/(1+(tau/T_coast)^coastExponent)`。
- 候选 `T_coast=6.2 s`、`coastExponent=1.136` 在独立平方阻力回路中得到
  `Q/Q0` RMSE约 `0.00927`、最大绝对误差约 `0.02662`。该参数尚未写成完整
  AP1000 生产默认值。
- 新增完整一回路无破口、仅主泵触发的
  `Examples.AP1000_RCP_IntegratedCalibration_Top` 和
  `simulate_rcp_integrated_calibration.mos`；已 `checkModel=true`，待用户运行
  420 s 集成校准后决定是否冻结候选参数。

### 2026-07-13 集成校准失败诊断与停堆修正

- 首次集成结果 `RCP_IntegratedCalibration_T6p2_n1p136.mat` 在 `415.35 s` 停止。泵流量比仍良好跟随参考曲线，失败来自原测试未停堆：约 `3.41 GW` 满功率下主泵流量降至约 `43%`，堆芯出口升温、一回路热膨胀增压，最终在堆芯壁面 IF97 状态求解处失败。
- 新增默认关闭的 `use_RCP_calibration_reactor_trip`。校准模型在 `400 s` 触发停堆、`407.3 s` 开始泵惰转，但保持无破口、无全厂 S、无安注和无隔离，用于隔离验证主泵曲线。
- 仿真仍使用 `simulate_rcp_integrated_calibration.mos`；新结果名为 `RCP_IntegratedCalibration_Trip_T6p2_n1p136.mat`。修改后 `checkModel=true`，完整仿真留给用户执行。

### 2026-07-13 完整回路校准通过

- 停堆修正后的模型已成功计算至 `420 s`。功率由 `400 s` 的约 `3411.3 MW` 降至 `420 s` 的 `183.5 MW`，稳压器压力由 `15.494 MPa` 平滑降至 `14.952 MPa`，温度同步下降，热工响应正常。
- 厂家曲线应以 `407.3 s` 惰转开始时的实际流量归一化，而不是额定流量。按该定义处理后，右/左泵组 RMSE 为 `0.01069/0.00993`，最大绝对误差为 `0.03050/0.02880`；左右泵组最大差为 `0.00428`。
- `T_coast=6.2 s`、`coastExponent=1.136` 暂时冻结为事故交叉验证候选值。下一步进入 2/4/6 inch SBLOCA 时验证实际事故信号时序、流量曲线与低速自然循环，不再仅凭无破口校准继续微调惰转参数。

### 2026-07-13 事故入口接入

- 主泵事故生产默认值已正式改为 `T_coast=6.2 s`、`coastExponent=1.136`；新增无时间调试旁路的 `Examples.AP1000_SBLOCA_Accident_Top` 和 2/4/6 inch、600 s短时脚本。
- 活跃破口两相许可已改用 `coldBreak_Junction.medium.p`，并清除绝对时间 two-phase gate/boost/decay/taper/recovery。1200 s无破口回归成功，主泵稳态未被破坏。
- 首次 2 inch短试验在约 `552.4 s` 前仍未产生停堆、S或主泵惰转，因为稳压器压力仍约 `13.19 MPa`，而破口局部压力已降至约 `9.14 MPa`。下一阶段应先修正事故压力传播/保护响应，不能用主泵时间调试信号绕过该问题。

### 2026-07-13 2 inch 重跑后的浪涌管压力耦合修正

- 重跑仍在 `552.413 s` 因全回路非线性失稳终止。事故期间没有停堆和 S 信号，因此破口入口降温产生的正慢化剂反馈与仍在工作的功率控制使总功率升至约 `3.554 GW`；这不是泵惰转参数问题。
- 保留稳压器顶部压力作为正式低压保护测点。依据 NRC NUREG-1793 的 `18 inch` AP1000 稳压器浪涌管资料，删除原组件内部无来源的 `2 MPa@30 kg/s` 常数，改由数据参数 `dp_PZR_surge_nominal=0.05 MPa`、`m_flow_PZR_surge_nominal=300 kg/s` 提供首轮低阻力等效值。
- 下一次仍运行 `simulate_pumpcorrect_sbloca_2inch_600.mos`。重点比较 `p_pressurizer`、`p_hotLeg_right/left`、`m_PZR_surge`、`dp_PZR_surge`、`reactor_trip`、`S_signal`、`Q_total` 和 `RCP_nRel`；先确认保护和功率方向正确，再用论文 S 时刻交叉校准。

### 2026-07-14 浪涌管低阻力试改回退

- `0.05 MPa@300 kg/s` 试改使模型在破口前 `20.880 s` 失败；初始浪涌管流量约 `256.7 kg/s`，说明无高度项线性阀不能直接按 18 inch 真实管径降低阻力。现已回退到原稳态验证值 `2 MPa@30 kg/s`。
- 主泵代码和惰转参数未改。下一阶段需要先校准破口模型：当前轻量模型不是论文的 Henry-Fauske 模型，而且 2 inch 两相面积倍率 `9.20` 可能造成后期破口流量过大，从而影响降压、保护动作和主泵惰转触发时刻。

### 2026-07-14 稳压器压力传播4倍导纳试验

- 为优先恢复实际低压停堆/S信号，浪涌管线性导纳仅由原值温和放大4倍：`m_flow_PZR_surge_nominal=120 kg/s`、`dp_PZR_surge_nominal=2 MPa`。不再采用此前会破坏初始化的400倍导纳。
- 主泵仍为每侧两台物理泵的单一并联等效泵组。两根右侧冷管段上游流量相同是该等效结构和对称支路阻力的结果；破口流量在末端三通分走，因此破损支路实际进入压力容器的净流量更低。新增净流量和三通质量守恒诊断，主泵模型本身未改。

### 2026-07-14 DCD物理浪涌管接入

- 本地DCD第5.1.3.5节及图5.1-3/5.1-4确认浪涌管从热管段连接稳压器底封头，标识为 `RCS 18" BTA L003`；端点净高差按图取 `4 ft 2 in`。DCD未直接给总中心线长度，当前 `40 ft` 仅为显式工程初值。
- 删除无容积 `ValveLinear` 等效，接入18 inch、两段、有质量/能量库存、动态动量、重力项和两相摩阻的 `PZR_surgeLine`，并把弯头/接管局部损失独立为 `PZR_surgeLocalLoss(20 kPa@100 kg/s)`。本次没有修改主泵结构、惰转曲线或2/4/6 inch事故脚本。
- 由于Dymola GUI实例正在运行，本轮独立 `checkModel` 尚未实际完成；下一次运行前必须先重新加载模型并检查方程平衡。
