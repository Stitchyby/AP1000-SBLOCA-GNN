# AP1000 PumpCorrect 模型交接说明

更新时间：2026-07-27

## 1. 交接范围

当前工作模型为：

`TRANSFORM.AP1000_test.AP1000_SBLOCA_LetfAndRight_PumpCorrect`

所有新改动均应限制在：

`D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\AP1000_SBLOCA_LetfAndRight_PumpCorrect.mo`

原模型 `AP1000_SBLOCA_LetfAndRight` 是已经建立的稳态基线，不应被本任务修改。

本handoff只保留下一段对话继续工作时必须知道的模型状态、精度风险、数值失稳风险和调试入口。旧的稳态调参流水账已经删除。后续破口模型的具体改造方案不在本文展开，由用户另行补充。

## 2. 正式文件与运行入口

主模型：

`D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\AP1000_SBLOCA_LetfAndRight_PumpCorrect.mo`

正式无破口/稳态脚本：

`D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\simulate_pumpcorrect.mos`

正式事故脚本：

- `D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\simulate_pumpcorrect_sbloca_2inch_600.mos`
- `D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\simulate_pumpcorrect_sbloca_4inch_600.mos`
- `D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\simulate_pumpcorrect_sbloca_6inch_600.mos`

当前2 inch结果文件：

`D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\PumpCorrect_SBLOCA_2inch_600.mat`

主泵惰转参考数据：

`D:\TRANSFORM_Codex\TRANSFORM\Resources\Data\AP1000\RCP_Coastdown_QRel_Reference.txt`

不要删除或改写用户为其他模型保留的MOS。临时检查脚本在使用后应删除，但正式脚本必须保留。

## 3. 已接受的稳态基线（简写）

稳态验收主要参考AP1000 DCD，而不是用某一篇论文的单个表格覆盖全部测点。

当前可接受量级及其参考依据为：

| 指标 | 当前量级/状态 | 参考指标 | 参考指标来源 |
|---|---:|---:|---|
| 反应堆总功率 | 约3.41 GW | 3415 MWt（NSSS功率） | AP1000 DCD Tier 2 Rev.19，Table 5.1-3 `THERMAL-HYDRAULIC PARAMETERS` |
| 稳压器/RCS压力 | 约15.51 MPa，启动阶段有超调和慢恢复 | 2250 psia = 15.513 MPa | AP1000 DCD Tier 2 Rev.19，Table 5.1-3，`Reactor coolant pressure` |
| 堆芯入口温度 | 约281 degC | 537.2 degF = 280.667 degC | AP1000 DCD Tier 2 Rev.19，Table 5.1-3，`Vessel/core inlet temperature` |
| 压力容器混合出口温度 | 约321.8 degC | 610.0 degF = 321.111 degC | AP1000 DCD Tier 2 Rev.19，Table 5.1-3，`Vessel outlet temperature`；不是混合前的614 degF平均堆芯出口温度 |
| 一回路总流量 | 约15157 kg/s | 120.4e6 lb/h = 15170.15 kg/s | AP1000 DCD Tier 2 Rev.19，Table 5.1-3，`Best-Estimate vessel flow` |
| 两个等效主泵组流量 | 各约7578.4 kg/s | 各约7585.07 kg/s | 由DCD最佳估算压力容器总流量15170.15 kg/s按两个环路/两个等效泵组平均分配得到，不是DCD直接列出的单泵值 |
| 主泵转速 | 1800 rpm | 模型额定值1800 rpm；文献试验初始值1789 rpm | `RCP_Coastdown.N_nominal`；金高俊《关于AP1000机组主泵在役惰转试验取消的研究》图1（SN4主泵厂家惰转曲线） |
| 单泵组主动压升 | 约5.84 bar | 5.84697 bar（模型校准基准） | `RCP_Coastdown.dp_net_nominal + dp_loss_nominal`；其中净压升5.34697 bar由原理想流量源稳态结果反算。该值不是DCD独立设计指标 |
| 单泵组被动压降 | 约0.50 bar | 0.50 bar（工程初值） | `RCP_Coastdown.dp_loss_nominal=5e4 Pa`；用于表示停泵后仍存在的流道阻力，不是DCD给定验收值 |
| 主泵稳态归一化流量 | 约0.9991 | 1.000 | 归一化定义 `qRel=m_flow/m_flow_nominal`；金高俊论文图1及模型资源 `RCP_Coastdown_QRel_Reference.txt` 的初始锚点 |

说明：

- 当前功率、温度、压力和总流量已达到进入事故计算的工程基线，不应为追求最后几个千分点重新联动调整SG、稳压器、反应性和主泵。
- 表中的功率、RCS压力、堆芯入口温度、压力容器出口温度和一回路总流量是外部DCD参考指标；泵组主动压升和被动压降是为了替代理想流量源而建立的模型内部校准量，不能作为DCD符合性结论。
- `coreSubchannel.specifyPower=false`，事故计算继续使用核动力学与ANS衰变热，不得在MOS中改回固定功率。
- `reactivity_bias` 已由用户确定，现有小静差可接受。
- 事故顶层已成功运行到破口设定时刻 `400 s`，说明当前版本能够跨过事故前稳态段；但最新2 inch计算尚未完成600 s，不能称为完整事故基线。

## 4. 当前主泵结构与已验证范围

### 4.1 两个等效并联泵组

当前保留两个 `RCP_Coastdown(nParallel=2)` 实例，每个实例等效同一环路中两台并联主泵；四根冷管段仍是独立流体支路。

采用两个等效泵组的原因是：直接拆成四个库内 `TRANSFORM.Fluid.Machines.Pump` 后，每个泵的零容积内部介质状态进入同一个大规模初始化非线性系统，曾导致IF97负压力/负温度试探和初始化失败。不要在没有独立小模型验证的情况下重新拆成四个泵。

该等效方式能保持总流量、总压升和惰转响应，但不能表示同一环路中两台物理泵的不同工作点、单泵故障或单根冷管段与对应泵之间的完全非对称反馈。

### 4.2 惰转模型

- 厂家修正后的归一化流量曲线已写入资源文件。
- 独立水力试验中，流量与转速比基本满足 `qRel/nRel约0.9993`，压升按 `nRel^2` 衰减。
- 事故顶层已有动态对时量：`tau_RCP_coastdown`、`RCP_qRel_ref`、`RCP_qRel_error_right/left`、`RCP_qRel_right/left`、`RCP_nRel`。
- `RCP_qRel_ref` 在惰转开始前保持1是正确行为，不代表参考表失效。
- 厂家曲线的相对时间范围仅为 `0～12.0019 s`，末点为 `qRel=0.32670`。表格采用 `HoldLastPoint` 外推，所以超过该范围后 `RCP_qRel_ref` 的水平线只是末值保持，不是厂家给出的长期惰转曲线。

### 4.3 2026-07-23事故工况验证结论

- 最新2 inch事故结果中，主泵实际开始惰转时刻为 `t_RCP_coastdown=466.4791 s`。因此厂家数据的有效绝对时间区间约为 `466.479～478.481 s`；从图上可近似理解为“约480 s以前”。
- 在上述有效区间内，`RCP_qRel_right`、`RCP_qRel_left` 与 `RCP_qRel_ref` 基本重合，两组等效泵之间也保持良好一致，未观察到非物理跳变或明显振荡。结合额定稳态流量已校准的结果，可以认为当前主泵模型对“额定工况 + 停泵后前12 s流量惰转”的复现效果较好，这一部分可以接受。
- `RCP_nRel` 是归一化转速，而厂家参考曲线是归一化流量；二者接近是合理的，但不要求逐点完全相等。评价曲线贴合时应以 `RCP_qRel_right/left` 对 `RCP_qRel_ref` 为主。
- 约 `478.481 s` 以后，参考线保持在约0.327是数据表外推造成的，不能据此认为模型流量继续下降就是偏离参考。模型在后续仍平滑衰减只能说明数值响应连续，不能构成厂家数据验证。
- 因而当前结论应限定为：**前12 s主泵惰转特性验证通过；12 s以后低转速尾段、停泵后的被动流阻及长期自然循环能力仍未被现有厂家曲线验证。**

## 5. 历史事故运行记录（已被后续结果取代）

以下记录对应早期2 inch计算，用于保留数值失稳排查背景；它不再代表最新主泵验证状态。破口设定时刻为 `400 s`，该轮计算在：

`T = 461.629 s`

因求解器步长过小终止，未完成600 s。

最近一次能够明确提取的事件时序量级为：

| 事件 | 绝对时刻（约） | 破口后时间（约） |
|---|---:|---:|
| 破口开启 | 400.0 s | 0 s |
| 低压停堆 | 452.95 s | 52.95 s |
| S信号 | 457.09 s | 57.09 s |
| CMT底部阀开始开启 | 459.09 s | 59.09 s |
| 主泵计划开始惰转 | 464.39 s | 64.39 s |

该轮历史运行在主泵实际惰转前失败，所以当时不能判断惰转曲线优劣；后续结果已经越过完整厂家参考区间，最新主泵结论以第4.3节为准。

## 6. 当前最重要的数值失败链

最新日志中最先出现的明确异常不是最终显示的主泵负压，而是约457 s以后多个热工状态进入非法Newton试探：

1. `PHS.T_Core_Outlet` 出现正压力、负焓的IF97区域错误；
2. `PHS.PressurizerHeader.medium` 随后出现负焓；
3. 非线性系统持续缩步并把异常扩散到主泵、热管段、DVI和SG；
4. 约461 s时Newton试探出现负压力或极高压力；
5. 最终求解器无法再减小步长，于 `461.629 s` 终止。

日志里的负压力、负焓、上万K温度通常是失败Newton迭代的试探值，不是已接受的物理解。判断方法是：

- 单条IF97警告后仿真继续并最终 `SUCCESSFUL`：通常是被求解器拒绝的试探步；
- IF97错误开始密集重复、伴随非线性系统失败和连续缩步：说明系统已经进入真实数值失稳区；
- 必须以最后一个已接受结果点和最终积分状态为准，不能只看错误栈中最后出现的组件名。

当前失败发生在S信号、CMT开启、PBL换向和破口流型快速变化相互接近的时段，属于多子系统耦合失稳，不能仅凭最后一个报错对象修改主泵或喷淋阀。

## 7. 会影响模型精度的现有简化

### 7.1 浪涌管为无状态等效阻力

当前浪涌连接使用 `SpecifiedResistance_NoState PZR_surgeEquivalent`，主要参数为：

- `R_PZR_surge_equivalent = 2000 Pa/(kg/s)`；
- 静压项约8 kPa；
- 允许双向流动和焓输运。

它解决了旧高阻连接造成的稳压器与热管段数MPa压力隔离，也避免了18 inch有容积管道在大模型中产生高频惯性振荡。但它不表示真实浪涌管的质量库存、能量储存、惯性、轴向温度分层和局部两相行为。

流量换向时上下游压力大小随流向交换是正常现象，不应人为禁止反向流。保护逻辑仍应使用稳压器顶部压力，不要为对齐时序改用冷管压力。

### 7.2 CMT采用均相固定容积近似

当前CMT能够接收顶部PBL与底部注入管的质量和能量流，压力和焓共同决定总库存；但它仍是均相热平衡模型，不是RELAP5式液相区、汽相区和界面分层模型。

因此：

- CMT仍为全液态且 `CMT_x=0` 时，少量质量变化可能主要表现为液体压缩/膨胀，`CMT_level` 暂时保持10 m；这不等于质量守恒失效。
- 只有出现汽相空间后，`CMT_void` 和几何液位才会明显变化。
- 当前不能高精度复现蒸汽进入后的冷凝、冷硼水置换和热分层。

### 7.3 CMT压力平衡管PBL为无状态阻力

动态两格PBL曾在近零流量稳态阶段反复触发IF97和非线性失败，现已改为 `SpecifiedResistance_NoState`：

- `dp_CMT_PBL_nominal = 0.1 MPa`；
- `R_CMT_PBL = dp_CMT_PBL_nominal/m_flow_CMT_nominal`；
- 保留竖直静压头；
- 允许双向质量/焓输运；
- 没有内部压力、温度、空泡和惯性状态。

PBL在实际系统中正常保持常通，不受CMT底部注入隔离阀控制。因此CMT底阀开启前出现小流量或短时换向并不必然错误。但事故前长期数kg/s流量或大尖峰仍说明静压头、阻力或初始状态需要审计。

当前没有HSE（水平分层夹带）模型。冷管段进入PBL的相态直接取均匀混合连接口状态，无法区分水平冷管上层蒸汽和下层液水。这会影响CMT循环/排空时刻、PBL流量和后续ADS液位逻辑的精度。

### 7.4 SG二次侧人工循环

每台SG内部的 `SG_pump` 是为了建立二次侧循环倍率而设置的 `Pump_SimpleMassFlow`，不是真实AP1000设备。真实SG主要依靠密度差形成自然循环。

当前风险：

- 若人工循环在低液位或二次侧接近干涸时仍维持流量，会高估事故换热；
- `use_SG_coastdown=false` 时没有事故退化；
- 即使开启按时间衰减，也只是数值近似，不是自然循环物理模型。

SG壳侧摩阻已改为两相数值稳定模型并使用名义黏度。若恢复默认单相分布阻力，SG壳侧Newton试探可能再次出现黏度为零/除零并导致早期失稳。

### 7.5 给水与主蒸汽隔离时序

- 当前 `FW_delay_after_S=2 s`；
- 当前 `FW_close_time=1 s`；
- 当前 `MSIV_delay_after_S=2 s`；
- 当前 `MSIV_close_time=5 s`。

肖玲论文描述主给水在S信号后2—7 s线性关闭，即关闭历时约5 s。当前给水1 s关闭属于模型时序偏差，会影响SG库存、一次侧冷却和压力平台。主蒸汽隔离的5 s关闭不能与主给水关闭混为一谈。

### 7.6 稳压器控制

- 稳压器压力控制已改为加热/喷淋双向逻辑；高压时不会继续保持固定72 kW加热。
- S信号后液相加热器应闭锁，事故结果中应检查 `PHS.actuatorBus.Q_flow_liquidHeater` 是否降到0。
- 正常喷淋保留极小数值开度以避免奇异；不要把该极小流量当作真实连续喷淋物理模型。
- 稳压器顶部、底部浪涌口、热管段和冷管段压力本来就不完全相同，事故阶段必须分位置判断。

### 7.7 ACC

已对照的资料值：

- 两台ACC；
- 单台总容积约56.6 m3；
- 单台初始水容积约48.1 m3；
- 初始氮气绝对压力约4.930 MPa；
- 论文中约4.83 MPa开始注入。

仍属于建模假设或未充分验证的项目：

- `T_ACC_start=322.15 K`；
- 氮气多变指数1.4；
- 名义流量和管路压降；
- `dheight_ACC=0`；
- 当前控制仍可能使用稳压器压力许可，而真实流量应由ACC内压、对应DVI局部背压、标高、管阻和止回阀共同决定。

最新2 inch计算尚未降到ACC投入压力，因此ACC还没有经过事故动态验证，也不是461.6 s失败的直接原因。

### 7.8 IRWST

当前已实际使用：

- 总容积 `2092 m3`；
- 总截面积 `250 m2`；
- 初温 `48.89 degC`；
- 自由液面压力 `0.101325 MPa(abs)`。

由 `V/A` 得到的初始池深约8.368 m已经在 `ExpansionTank_1Port` 内形成静水头。`dheight_IRWST=0` 表示没有额外叠加池出口到DVI的标高差，不表示模型没有重力头。

目前缺少DVI喷嘴和IRWST出口的精确相对标高；经验参数 `p_IRWST_injection_start` 也不能代替真实的自由液面压力、液位、DVI背压、管阻和止回关系。长时IRWST注入尚未由当前PumpCorrect事故结果验证。

### 7.9 压力测点不可混用

| 用途 | 应观察的局部压力 |
|---|---|
| 低稳压器压力停堆、S信号 | 稳压器顶部汽相压力 |
| ADS 1—3上游 | 稳压器侧局部压力 |
| ADS-4上游 | 对应热管段局部压力 |
| 破口状态 | 破口冷管段/破口三通局部压力与焓 |
| ACC、CMT、IRWST注入背压 | 对应DVI/下降环腔局部压力 |

禁止把一个 `RCS_pressurizer` 信号当作所有设备的共同局部压力，也不要为了对齐论文时刻随意替换保护测点。

### 7.10 文献基准并不唯一

肖玲论文应作为2/4/6 inch统一事故序列的主要对比来源。Xie和He的2 inch RELAP5/NOTRUMP论文可用于机理交叉检查，但两者的临界流模型、PBL/HSE、停堆/S/CMT时序、衰变热标准和压力测点不完全相同。

初始功率100%与102%、ANS-1971与ANS-1973的差异不足以单独解释两篇论文的巨大压力/流量差异。更敏感的因素是临界流关联式、局部过冷度/焓、破口节点布置、PBL相选择和被动系统投入时序。比较曲线时必须先统一“破口后相对时间”，当前模型横轴应使用 `time-400 s`。

## 8. 当前破口组件仅需知道的风险

本节只记录会影响精度或稳定性的现状，不给出后续改造方案。

- 当前破口组件是轻量近似，并非完整Henry-Fauske实现。
- 2 inch几何倍率已经取消旧的0.5到9.2倍面积跳变；早期和两相阶段均使用1倍基准面积。
- 当前初始破口流量约257 kg/s，量级接近肖玲论文。
- 当前流量由约257 kg/s平缓降到约230 kg/s后，在破口后约55—60 s快速降到约145 kg/s；这一段仍明显过陡。
- `x_twoPhase_full` 已由0.03改为0.15，`phi_flash`改为三次平滑函数，孔板候选流量与临界上限采用平滑较小值。
- 但混合密度仍直接使用HEM关系 `1/rho=(1-x)/rho_l+x/rho_v`。少量闪蒸质量分数也会显著降低混合密度，所以前述平滑没有彻底消除流量陡降。
- 陡降时段与S信号、CMT开启和全回路IF97拒绝步密集出现的时段重合，可能是数值失稳的重要激励之一；末端曲线处于失败区，不能全部视为可信物理解。

## 9. 必须保留的调试变量

### 9.1 全局与事件

- `t_break_event`
- `t_reactor_trip`
- `t_S`
- `t_RCP_coastdown`
- `tau_RCP_coastdown`
- CMT、ACC、ADS 1/2/3/4、IRWST、FW和MSIV开度/触发时刻

### 9.2 主泵

- `RCP_nRel`
- `RCP_qRel_right/left/ref`
- `RCP_qRel_error_right/left`
- 两个泵组的转速、质量流量、主动压升、被动压降和入口温度/压力

### 9.3 浪涌管与压力场

- 稳压器顶部、液相、`surgePort`压力
- `PZR_surgeEquivalent.port_a.p/port_b.p`
- `m_PZR_surge`
- 热管段、完整冷管段、破损冷管段、DVI/下降环腔压力

`m_PZR_surge`的正负必须结合模型中端口定义解释，不能仅凭负号判定反流错误。

### 9.4 CMT/PBL

- `CMT_opening`
- `m_CMT_PBL_left/right`（正值定义为冷管流向CMT）
- `m_CMT_bottom_left/right`（正值定义为CMT流向DVI）
- `dm_CMT_left/right`
- `CMT_x_left/right`
- `CMT_void_left/right`
- `CMT_level_left/right`
- 两台CMT的 `medium.p/h/T` 与两侧DVI压力

### 9.5 破口与守恒

- `breakmodel1.m_break` 或 `breakmodel1.port_b.m_flow`
- `break_phi_flash`
- `break_phi_twoPhase`
- `break_x_flash`
- `break_rho_mix`
- `break_Gcrit`
- `break_m_orifice`
- `break_m_choked`
- `break_A_effective`
- 累计破口失水、RCS总质量、各安全注入源累计注入和质量守恒残差

### 9.6 堆芯、SG和稳压器控制

- `Q_total`
- 堆芯入口/出口温度、密度和流量
- 两台SG库存、液位、壳侧循环流量、给水和蒸汽流量
- 稳压器喷淋流量、加热功率和液位

## 10. 已验证的失败陷阱，不要重复

1. 不要把两个等效泵组未经小模型验证直接拆成四个零容积库泵；曾导致初始化非线性耦合失败。
2. 不要把浪涌管阻力降到极小同时保留动态惯性管；曾引起数百kg/s双向高频振荡和IF97失稳。
3. 不要把浪涌管换向或入口压力交叉直接判断为方程写反；流向变化本来就会交换压力高低关系。
4. 不要恢复SG壳侧默认单相、实时黏度摩阻；两相区域中的无效Newton试探曾引起除零和早期失败。
5. CMT/PBL阻力不能为0；`m_flow=(dp-dp_static)/R` 会在初始化形成 `0/0` 奇异。
6. 不要只延长 `CMT_open_time` 试图绕过461 s失败。1 s、2 s和10 s试验没有改变核心失败时刻；当前正式值为2 s。
7. 不要看到错误栈最后是主泵、喷淋阀或某个IF97函数就单独修改该组件；先找第一条持续出现的物性越界和最后接受状态。
8. 不要同时修改破口、CMT、SG循环、稳压器和主泵参数，否则无法辨别失稳来源。
9. 不要在事故MOS中重复覆盖 `PHS.data` 与 `PHS.CS.data`。控制系统应保持 `CS(data=data)`同步，避免同一物理参数出现两套值。
10. 不要用按绝对时间的调试旁路替代压力、液位和系统信号；正式结果必须能说明每个事件的触发依据。
11. 不要删除用户原有MOS、MAT或其他模型的脚本。只清理本轮新增且已确认无用的临时文件。

## 11. 下一段Codex对话的接手要求

接手后应先阅读本文件和主模型实际代码，再以最新正式2 inch日志/结果为准，不要从旧稳态调参记录重新开始。

必须遵守：

- 只修改PumpCorrect模型，不影响原 `AP1000_SBLOCA_LetfAndRight`；
- 修改前确认正式MOS中的顶层类名、破口尺寸、`t_break=400 s`和结果文件名；
- 每次只处理一个可辨识问题；
- 代码注释使用中文；
- 新增诊断量要写明物理意义和正负号；
- 模型有进展或确认新的失败根因后及时更新本handoff；
- 完成代码后说明具体改动、可能影响、不会影响的部分和用户应查看的变量；
- 长仿真可由用户运行，不需要为了等待结果持续占用对话；
- 用户将在其他补充中说明后续破口建模安排，本handoff不预设该部分工作计划。

## 12. 主要参考资料

- `D:\各种文件夹\AP1000建模相关文件夹\相关文献\基于RELAP5程序的AP1000小破口失水事故数值模拟研究_肖玲(1).pdf`
- `D:\各种文件夹\AP1000建模相关文件夹\相关文献\The_RELAP5_3.2_model_of_AP1000_on_SBLOCA和CMT的PBL.pdf`
- `D:\各种文件夹\AP1000建模相关文件夹\相关文献\DCD_REACTOR COOLANT SYSTEM AND CONNECTED SYSTEMS.pdf`

本文件是2026-07-21时点的有效交接摘要，覆盖此前handoff中的旧“下一步”和历史调参建议。

## 13. 2026-07-21 稳压器压力与零液位失败的定界结论

### 13.1 实际 AP1000 的稳态压力差

查阅 AP1000 DCD Rev.19 第5章表5.1-1和图5.1-4后确认：

- 满功率热段和浪涌管入口均为2248 psig；
- 稳压器入口为2241 psig，稳压器液相/汽相均为2235 psig；
- 因此热段至稳压器汽相的名义总压差约13 psi，即0.0896 MPa；浪涌管入口至稳压器入口约7 psi，即0.0483 MPa；
- 浪涌管公称直径18 inch，热段至稳压器底部的净高差约4 ft 2 in；当前模型的固定静压项约8.39 kPa与该高差一致。

结论：真实机组稳态下不存在MPa级的稳压器—热段压差。当前模型在破口前的稳压器顶部至热段压差约0.051 MPa，数量级合理；不能为了强制两处压力完全相等而删除静压头。

### 13.2 462.9 s 原失败的直接原因

对正式2 inch结果逐时检查后确认：

- 破口在400 s开启；稳压器液体体积从450 s的约12.29 m3下降到462.8 s的约0.8 m3；
- 原模型按当时外排速率外推，液体体积恰好在约462.9 s跨越0；
- `TRANSFORM.Fluid.Volumes.Pressurizer`始终令底部`surgePort.h_outflow=h_liquid`，且液相质量/能量方程要求非零液相区域；它没有“液相排空后改为汽相出口”的拓扑切换；
- 因而负焓、负密度和IF97越界是零液相体积附近Newton迭代的后果，而不是HF-RBF破口、CMT、PRHR、给水或主蒸汽隔离的首因；延迟CMT或整体延迟S后动作均未改变原失败时刻。

### 13.3 已实施的低液位数值边界处理

只在`AP1000_SBLOCA_LetfAndRight_PumpCorrect.mo`中实施：

- 将原液相浪涌连接改为`PZRSurgeLiquidPath_NoState`；液体充足时完全保持原`R=2e3 Pa/(kg/s)`关系；
- 在最后2 m3内用三次平滑门控限制“稳压器继续向热段排液”，但始终允许一回路回灌；
- 同时用`PZRSurgeVaporPath_NoState`逐步接替压力传播，避免液相区域被数学上抽成负体积；
- 新增液相/汽相分流、两门控和液体体积诊断量。

470 s定界验证脚本运行成功。关键结果：

- 462.8 s：液体约0.808 m3，液相/汽相外排约334/59.6 kg/s；
- 465 s：液体约0.246 m3，液相/汽相外排约41.4/94.9 kg/s；
- 470 s：液体约0.154 m3，未进入负体积，液相/汽相外排约12.4/71.5 kg/s；
- 原462.9 s失败点已被越过。

验证日志保留为`verify_pumpcorrect_pzr_empty_transition_470.log`；临时MOS、MAT和分析脚本已在结论写入handoff后删除。

### 13.4 不能据此宣称“65 s排空符合实际”

当前工况从400 s开破口到约463—470 s进入近排空状态，即破口后约63—70 s。公开资料只能确认稳压器在SBLOCA降压中会作为初始补水源发生outsurge、闪蒸和排水，不能确认本模型的具体排空时刻。

NRC NUREG-1826的APEX-AP1000试验总结显示，稳压器排水强烈受热段液位、液体夹带、ADS4出口布置以及浪涌管两相/逆流现象影响；相近事故中既可能随降压排水，也可能被热段夹带显著延迟。2 inch试验的具体稳压器液位曲线在公开版中被删节，不能拿来直接标定。

当前模型在460 s附近给出约900 kg/s瞬时外排和约1.8 MPa浪涌管两端压差。该段是无惯性线性等效关系在强瞬态下的结果，尚未经过APEX/NOTRUMP数据校准。因此：低液位切换是数值边界修复，不是排空时间的物理校准；不得通过任意增大阻力来人为拖慢排空并称为真实结果。

### 13.5 后续工作边界

- 正式600 s试算越过原失败点并推进至约538 s，但483 s以后喷淋取水三通、DVI/冷段混合节点出现大量反流Newton试探，计算极慢，手动停止并保留部分结果；这属于下一处理想混合/反流数值问题。
- 下一步应先用公开或用户可提供的APEX/NOTRUMP时序校准浪涌管瞬态排水；建议替换为具有容积、惯性、几何摩阻和两相能力的浪涌管，而不是继续仅调线性`R`。
- 在数据不足时，必须把`V_PZR_empty_transition=2 m3`和`R_PZR_surge_vapor=2e4 Pa/(kg/s)`标记为工程数值参数并做敏感性分析。

## 14. 2026-07-23 SG汽轮机截止边界与MSSV修正

### 14.1 建模含义

本模型不需要建立完整汽轮机。原有`MSIV_Valve`现作为“SG主蒸汽联箱至汽轮机负荷边界”的等效截止阀使用，保留旧组件名仅为兼容已有结果变量。它代表汽轮机截止阀关闭后切断正常满功率蒸汽汇，而不是AP1000主蒸汽隔离阀的完整设备模型。

按肖珊论文“停堆信号产生后6 s二次侧因汽轮机截止阀关闭而隔离”的终点时序，等效截止阀从实际停堆触发时刻开始线性关闭，并在停堆后6.0 s完全关闭。这样既满足6 s隔离终点，也反映汽轮机跳闸后正常蒸汽流量立即开始下降；论文未给出RELAP5输入卡和详细阀门行程，因此6 s线性行程属于当前用于兼顾论文指标与物理合理性的明确假设。事故顶层仍保持`use_SG_coastdown=false`，没有借本次修改人为削弱SG二次侧循环换热。

主蒸汽联箱同时新增等效MSSV支路：

- 开启定值`p_MSSV_set=8.515 MPa(abs)`；
- 采用50 kPa连续开启带，超过定值后逐渐开到全开；
- 下游为0.101325 MPa大气边界；
- 当前全开额定流量暂取两台SG满功率总蒸汽流量，只是工程初值，尚未按12只实际安全阀的容量曲线校准。

### 14.2 必须全关，不能保留旧最小开度

`MSIV_Valve`是线性阀，关系为`m_flow=opening*(m_flow_nominal/dp_nominal)*dp`。在联箱与原5.765 MPa蒸汽边界出现数百kPa压差后，旧的`MSIV_opening_min=0.0002`并非可忽略泄漏；验证中它仍产生约194—369 kg/s蒸汽流量，使联箱最高压力只有6.77 MPa。

由于主蒸汽联箱本身有容积，并且另接MSSV压力释放支路，完全关闭不会造成无方程边界。因此正式值已改为`MSIV_opening_min=0`。不得为了数值方便恢复0.0002而仍将其称为“二次侧隔离”。

### 14.3 旧“延迟5.8 s、0.2 s快关”逻辑的520 s历史验证

本节表格对应已经废止的旧逻辑，仅用于保留对比，不代表当前正式控制。

2 inch、400 s开破口、Esdirk45a、容差`1e-6`的520 s验证成功；模型检查为33496个未知量/33496个方程。采样结果为：

| 绝对时刻 | 堆功率 | 两台SG总换热 | 稳压器压力 | 2 inch参考压力 | 主蒸汽联箱压力 | 汽轮机侧蒸汽流量 |
|---:|---:|---:|---:|---:|---:|---:|
| 455 s | 3.407 GW | 3.447 GW | 12.423 MPa | 12.424 MPa | 5.765 MPa | 1907 kg/s |
| 461 s | 0.254 GW | 2.684 GW | 11.124 MPa | 11.880 MPa | 5.769 MPa | 1283 kg/s（阀正在关闭） |
| 462 s | 0.245 GW | 1.428 GW | 10.762 MPa | 11.796 MPa | 6.333 MPa | 0 |
| 470 s | 0.199 GW | 0.470 GW | 8.820 MPa | 11.418 MPa | 7.399 MPa | 0 |
| 500 s | 0.143 GW | 0.199 GW | 7.268 MPa | 10.239 MPa | 7.443 MPa | 0 |
| 520 s | 0.128 GW | 0.064 GW | 7.046 MPa | 9.584 MPa | 7.465 MPa | 0 |

实际停堆首次采样为455.028 s，截止阀全关首次输出采样为461.104 s。该轮在停堆后前5.8 s保持全开，只在最后0.2 s快关；此解释现已被从停堆开始的6 s线性关闭替代。联箱在520 s内最高仅7.465 MPa，未达到8.515 MPa，所以该轮MSSV未开启。

### 14.4 对压力偏差的判断

完全隔离相较保留0.0002开度的试算，把520 s稳压器压力从约6.612 MPa提高到7.046 MPa，说明SG正常蒸汽汇确实是过快降压的一个因素，但不是全部原因。

最显著的不平衡发生在停堆后最初数秒：461 s堆功率已降至0.254 GW，而两台SG仍从一次侧移除2.684 GW；即使462 s截止阀已经全关，SG管壁、一次侧和二次侧库存的热惯性仍使换热为1.428 GW。这个阶段会强烈冷却一次侧并推动稳压器outsurge。随后SG换热衰减，但破口仍以约80—100 kg/s排放，浪涌连接仍持续向一回路补水，所以压力继续低于参考曲线。

结论：汽轮机截止边界现已按论文物理隔离，不能再通过改安全阀定值或恢复蒸汽泄漏来对齐一次侧压力。下一步应分别核查SG事故后瞬态换热/二次侧库存，以及无惯性浪涌管给出的约900 kg/s尖峰；两者需要独立敏感性分析，不能同时调参。

验证结果保留为`PumpCorrect_TurbineStop_MSSV_2inch_520.mat`，日志为`verify_pumpcorrect_turbine_stop_mssv_520.log`。

### 14.5 中间验证：“6 s线性开度”仍不能代表汽轮机抽汽

在缺少RELAP5输入卡的条件下，曾先把原线性阀开度改为：

`opening=max(0, 1-time_after_trip/6 s)`

480 s验证检查与仿真均成功。新旧结果对比如下：

| 时刻 | 新逻辑开度 | 新逻辑汽轮机侧流量 | 旧逻辑汽轮机侧流量 | 新逻辑稳压器压力 | 旧逻辑稳压器压力 |
|---:|---:|---:|---:|---:|---:|
| 456 s | 0.835 | 1891 kg/s | 1892 kg/s | 12.335 MPa | 12.338 MPa |
| 458 s | 0.502 | 1841 kg/s | 1844 kg/s | 12.014 MPa | 12.018 MPa |
| 460 s | 0.168 | 1625 kg/s | 1640 kg/s | 11.463 MPa | 11.469 MPa |
| 461 s | 0.00163 | 216 kg/s | 1283 kg/s | 11.118 MPa | 11.124 MPa |
| 470 s | 0 | 0 | 0 | 8.825 MPa | 8.820 MPa |
| 480 s | 0 | 0 | 0 | 7.749 MPa | 7.737 MPa |

这说明控制开度已经按预期立即下降，但原`ValveLinear`的`dp_nominal=1 kPa`使联箱只需建立很小的附加压差就能在大部分行程中继续维持接近额定蒸汽流量。因此“改开度时序”几乎没有改变456—460 s的真实流量和一次侧压力；该组件不能把开度曲线等同为汽轮机负荷流量曲线。

若后续目标是使汽轮机跳闸后正常蒸汽负荷真正立即衰减，应单独把固定压力边界改成受控蒸汽质量流量汇，或建立有可信容量系数的可压缩汽轮机阀。不得继续仅靠调整线性阀的6 s开度曲线来校准一次侧压力。

本节方案随后已被14.6节的受控质量流量汇替代，不再是正式结构。

### 14.6 当前正式结构：受控汽轮机抽汽汇

为避免固定压力边界通过增大阀门压差继续抽走接近额定的蒸汽，事故顶层的固定压力蒸汽边界已替换为`MassFlowSource_h`受控质量流量汇。停堆前按全厂额定蒸汽流量抽汽；停堆后使用端点斜率为0的三次S形函数衰减，停堆后6 s降到0：

`f=1-x^2(3-2x), x=min(1,max(0,time_after_trip/6 s))`

原`MSIV_Valve`低压降线性阀已删除，主蒸汽联箱通过一个固定小阻力连接到受控抽汽汇。`turbineStop_opening`现在表示归一化抽汽指令，不再解释为真实阀杆几何开度；`m_turbineSteam`是实际规定的负荷抽汽流量。

这一结构在456/458/460/462 s给出约1835/1134/262/0 kg/s，真正实现了汽轮机跳闸后正常蒸汽负荷逐步消失。相应主蒸汽联箱压力由约5.88 MPa升到7.65 MPa，并在本轮480 s内最高达到8.168 MPa，仍未达到8.515 MPa，因此MSSV保持关闭。

受控抽汽使一次侧压力明显提高：

| 时刻 | 受控抽汽压力 | 旧固定压力边界 | 论文参考 |
|---:|---:|---:|---:|
| 460 s | 11.661 MPa | 11.463 MPa | 11.976 MPa |
| 462 s | 11.138 MPa | 10.759 MPa | 11.796 MPa |
| 470 s | 10.002 MPa | 8.825 MPa | 11.418 MPa |
| 480 s | 8.552 MPa | 7.749 MPa | 10.945 MPa |

说明正常蒸汽负荷持续抽汽确实是原模型过快失压的重要来源，但仍不能解释全部偏差。480 s时稳压器液相体积约0.186 m3，浪涌管瞬态排水仍是后续主要校准对象。

取消固定压力边界后，事故前主蒸汽联箱压力会自行建立：0 s为5.764 MPa，100 s短时升至5.937 MPa，400 s稳定在约5.789 MPa。相对设计值约高0.024 MPa；后续若继续精调稳态，应通过额定抽汽量/SG能量平衡校准，而不是重新固定联箱压力。

受控抽汽使原稳压器喷淋取水支路的零流量/反向Newton问题提前暴露在约462 s。`PZR_sprayControlValve`已替换为`PZRSprayValve_NoState`：保留700 gpm额定能力、1.75e5 Pa名义压降、单向平方根流量特性和原控制指令，但不在阀门关闭附近构造无效IF97密度状态。该处理使470 s和480 s验证均成功，最终模型检查为33468个未知量/33468个方程。

正式结果保留为`PumpCorrect_ControlledTurbineSink_Scurve_2inch_480.mat`，日志为`verify_controlled_turbine_sink_scurve_480.log`。

### 14.7 当前正式结构：停堆后撤去SG壳侧人为强制循环

`SteamGenerator.SG_pump`是`Pump_SimpleMassFlow`理想质量流量泵，用来强制建立每台SG的壳侧循环流量；它不是AP1000实际存在的电动二次侧循环泵。若事故后仍由正常温度控制维持较大规定流量，就会把本应由密度差和库存状态决定的自然循环误建模为强迫循环。

旧试验逻辑为“S信号后60 s线性下降到5%”。该逻辑已删除，原因是它在事故早期比原温度控制降流更慢，460—470 s反而增加累计SG换热。当前正式逻辑改为：

- 由反应堆停堆`tripSignal`触发，不再等待S信号；
- 在6 s内使用端点斜率为0的三次S形曲线撤去人为强制循环；
- 完成后保留40%名义壳侧循环流量，作为尚未显式建立自然循环水头模型时的等效尾流；
- 正常运行阶段仍保留原SG平均温度控制。

10%尾流敏感性在约460.3 s引发SG管束/CMT/热管段的强烈IF97无效试探，计算几乎停止，说明5%—10%会过度削弱循环且不数值稳健，因此未保留。40%尾流的2 inch、480 s验证成功：

| 时刻 | 原SG循环流量（每台） | 新SG循环流量（每台） | 原两台SG总换热 | 新两台SG总换热 | 原稳压器压力 | 新稳压器压力 | 论文参考 |
|---:|---:|---:|---:|---:|---:|---:|---:|
|460 s|2023 kg/s|1109 kg/s|1.964 GW|1.708 GW|11.661 MPa|11.668 MPa|11.976 MPa|
|462 s|1943 kg/s|917 kg/s|1.427 GW|1.107 GW|11.138 MPa|11.227 MPa|11.796 MPa|
|465 s|1933 kg/s|917 kg/s|0.873 GW|0.599 GW|10.677 MPa|10.914 MPa|11.654 MPa|
|470 s|1890 kg/s|917 kg/s|0.550 GW|0.286 GW|10.002 MPa|10.659 MPa|11.418 MPa|
|480 s|1745 kg/s|917 kg/s|0.490 GW|0.319 GW|8.552 MPa|9.586 MPa|10.945 MPa|

实际停堆时刻约455.407 s，S信号约459.792 s。新逻辑没有提前改变400—455 s的稳态/破口早期结果。480 s稳压器液相体积由原0.186 m3提高到0.237 m3，说明过强SG冷却确实促进了浪涌管排水，但它并不是排空的唯一原因。

本轮仿真成功，但仍有3245个接受步、1897个拒绝步和1283次Jacobian计算；因此SG修正改善了物理压力曲线，却没有解决CMT/DVI/ADS反流和IF97试探造成的长时计算性能问题。

正式验证结果为`PumpCorrect_SGTripCoastdown40_2inch_480.mat`，脚本和日志分别为`verify_pumpcorrect_sg_trip_coastdown40_480.mos`、`verify_pumpcorrect_sg_trip_coastdown40_480.log`。

### 14.8 重要限制：40%不是长时自然循环定律

当前`SG_natural_circulation_frac=0.40`只是在现有`Pump_SimpleMassFlow`结构不变的条件下，为削弱事故后人为强迫换热而采用的中间参数。它已验证到480 s，但尚未验证到600、1200或2000 s，不能表述为AP1000真实自然循环流量，也不能据此断言长时计算已经稳定。

必须注意：`SG_pump`是理想质量流量源。6 s降流完成后，它会持续强制每台SG循环约917 kg/s，不会随着以下状态自行衰减：

- SG二次侧压力下降；
- 汽包液体库存减少或液位接近下限；
- 管束壳侧空泡率上升、两相压降增加；
- 降液管与上升段密度差减小；
- 给水隔离后可循环液体逐渐减少。

因此用户提出的担心成立：在480 s之后，如果二次侧库存继续下降，固定40%流量可能再次成为不合理的强迫循环。它可能造成两类问题：

1. **物理偏差**：已经缺水的SG仍被强制循环，持续高估一次侧向二次侧的换热，使一次侧压力再次下降过快。
2. **数值失败**：理想质量流量源要求模型在低库存/高含汽率下仍满足917 kg/s，可能迫使管束单元进入负压力、越界焓值或强烈反流Newton试探，引发IF97报错和极小时间步。

所以当前40%方案的适用结论只能写为：“在2 inch事故的455—480 s阶段，比原正常温度控制更合理且能够完成仿真。”不得把它直接当成2000 s正式方案。

#### 长时计算前的验证顺序

不要直接开始2000 s计算。应按以下顺序推进：

1. 先运行到600 s，确认480 s之后是否仍能正常推进；
2. 600 s成功后再运行到800或1200 s；
3. 每一级都检查SG库存、循环流量、总换热和`dslog.txt`，不能只看稳压器压力；
4. 如果计算在480 s之后明显变慢或失败，不要通过提高40%尾流来强行收敛，应先判断是否为固定质量流量源与低库存冲突。

每台SG至少监控：

- `PHS.steamGenerator.SG_pump.m_flow`
- `PHS.steamGenerator1.SG_pump.m_flow`
- `PHS.steamGenerator.drum.level`
- `PHS.steamGenerator1.drum.level`
- `PHS.steamGenerator.drum.V_liquid`
- `PHS.steamGenerator1.drum.V_liquid`
- `PHS.steamGenerator.drum.m_liquid`
- `PHS.steamGenerator1.drum.m_liquid`
- `PHS.steamGenerator.U_tube.shell.mediums[1,10,20].p/h/d/T`
- `PHS.steamGenerator1.U_tube.shell.mediums[1,10,20].p/h/d/T`
- 两台SG全部`counterFlow.port_a[i].Q_flow`之和
- 主蒸汽联箱压力、MSSV流量以及一次侧热管/冷管压力

出现以下现象时，应判定40%固定尾流已经失效：

- 汽包`V_liquid`或`m_liquid`持续接近零，但`SG_pump.m_flow`仍固定约917 kg/s；
- SG管束壳侧压力、焓或密度出现非物理尖峰；
- `dslog.txt`反复报告SG壳侧/管束的负压力、越界焓值或IF97区域错误；
- 汽轮机抽汽和MSSV均为零后，SG换热仍长期显著高于衰变热；
- 循环流量被固定，而管束出口状态出现强烈振荡或大幅反流。

#### 后续更物理的最终方向

最终方案不应继续用一个固定百分比代表自然循环，而应让循环流量由浮升力与回路阻力自行决定：

`Δp_buoyancy ≈ g H (ρ_downcomer - ρ_riser) = Δp_loss(m_flow,p,h)`

也就是用压降/阻力元件和降液管—上升段密度差替代理想`Pump_SimpleMassFlow`。当前模型已经显式具有汽包、降液管、管束和壳侧阻力，后续可在稳态额定循环流量下校准总阻力，然后检查事故后流量能否随库存、含汽率和密度差自然变化。

如果暂时不能完成上述结构改造，次优方案是让等效尾流同时随汽包液体库存和热驱动力平滑衰减，而不是永久固定40%；但该库存反馈逻辑目前尚未实现，也必须单独做稳态和事故敏感性验证。

### 14.9 CMT/ADS无状态水力元件与浪涌管二次摩阻

用户在启用14.7节SG修正后报告计算长期停在约462.2 s。实时`dslog.txt`首先反复出现`PHS.CMT.medium.sat.psat`负压Newton试探；仅替换CMT出口元件后，原CMT阀门物性错误消失，但下一阻塞点变为尚未开启的`ADS4_Valve.port_a`负焓试探。这证明原问题不是最终物理解真实为负压，而是关闭/近零流量元件仍构造IF97端口状态，污染全系统非线性迭代。

#### CMT出口改造

左右两列CMT的以下元件已替换：

- 四只`ValveIncompressible`隔离阀改为`CMTIsolationValve_NoState`；
- 两条普通`SpecifiedResistance`公共注入阻力改为现有`SpecifiedResistance_NoState`；
- 四只原`CheckValve`改为零压差平滑的`CMTCheckValve_NoState`。

新元件仍传递端口质量、焓、组分和示踪物，只删除阀门/阻力内部不必要的`Medium.setState_phX()`。V014、V015、CV016和CV017拓扑没有合并，因此仍能分别设置故障。每只隔离阀具有：

- `fault_stuckClosed`：拒绝开启；
- `fault_stuckOpen`：卡开；
- `fault_maxOpening`：最大开度受限；
- `fault_flowAreaFraction`：阀门部分/完全堵塞。

每只止回阀具有`fault_stuckClosed`、`fault_stuckOpen`和`fault_flowAreaFraction`。公共注入管堵塞可通过单独增大`res_CMT_INJ.R`或`res_CMT_INJ1.R`设置。当前控制系统仍用一个公共`CMT_INJ_opening`指令驱动所有隔离阀，但物理元件的独立故障参数已经保留。

每只串联止回阀采用`10 kPa @ 130 kg/s`的正向正则压降。1 kPa敏感性在约466.997 s失去收敛；10 kPa版本成功到480 s。该10 kPa不是为了任意降低CMT注入，而是避免两只串联止回阀与DVI形成近似零压差奇异连接。后续若重新标定CMT流量，必须与隔离阀、公共管阻力和DVI背压一起校准，不能单独把该压降恢复为`Modelica.Constants.eps`。

#### ADS关闭支路改造

`ADS123_Valve`和两只`ADS4_Valve`由`ValveVaporizing`替换为`ADSReliefValve_NoState`。新模型使用标定点下的单向平方根压差—流量关系，并保留一阶开度滤波、泄漏开度及拒开/卡开/部分堵塞故障参数。这样阀门关闭时不再为了计算温度、饱和压力和密度而调用IF97。

重要限制：新ADS模型目前没有显式计算闪蒸、缩流断面和临界流。480 s内ADS尚未成为主要排放支路，因此本轮只能证明关闭支路数值问题被移除；以后ADS-1/2/3或ADS-4实际开启的长时事故必须重新校准泄放能力，不能仅凭本轮成功认为ADS物理模型已经完成。

#### 浪涌管改造

旧液相浪涌关系为：

`m_flow=(dp-dp_static)/2000`

因此约1.56 MPa阻力压差会直接产生约778 kg/s外排。新关系保持原`100 kg/s @ 0.2 MPa`标定点，但改为双向二次摩阻：

`dp-dp_static=R_linear*m+K_quadratic*m*sqrt(m^2+m_reg^2)`

其中`R_linear=100 Pa/(kg/s)`、`m_reg=1 kg/s`、`K_quadratic≈19 Pa/(kg/s)^2`。低流量压力耦合仍然保留，但大压差下流量不再与压差线性增长。稳压器低液位外排门控和一回路向稳压器回灌能力保持不变。

该模型仍是无容积、无惯性的工程等效，并不是最终18 inch两相浪涌管。它只修正了线性模型的大流量标度。曾试过把二次关系改写为显式解析式以减少一个Newton未知量，但该消元路径在466.96 s导致SG壳侧传热迭代失败，因此已回退到成功的隐式平滑关系。

#### 480 s验证结果

基线为14.7节仅含SG 40%尾流的结果；新结果同时包含CMT/ADS无状态元件和浪涌二次摩阻：

|时刻|基线稳压器压力|新压力|论文参考|基线浪涌外排|新浪涌外排|基线稳压器液体体积|新液体体积|
|---:|---:|---:|---:|---:|---:|---:|---:|
|455 s|12.443 MPa|12.546 MPa|12.424 MPa|180 kg/s|179 kg/s|11.10 m3|11.69 m3|
|460 s|11.668 MPa|12.254 MPa|11.976 MPa|767 kg/s|269 kg/s|7.12 m3|9.86 m3|
|462 s|11.227 MPa|12.068 MPa|11.796 MPa|399 kg/s|338 kg/s|4.81 m3|8.83 m3|
|465 s|10.914 MPa|11.727 MPa|11.654 MPa|196 kg/s|378 kg/s|3.00 m3|6.99 m3|
|470 s|10.659 MPa|11.104 MPa|11.418 MPa|125 kg/s|298 kg/s|1.50 m3|3.56 m3|
|475 s|10.278 MPa|10.738 MPa|11.182 MPa|65 kg/s|152 kg/s|0.53 m3|1.50 m3|
|480 s|9.586 MPa|10.210 MPa|10.945 MPa|17 kg/s|53 kg/s|0.24 m3|0.60 m3|

最大浪涌外排由约778 kg/s降到约383 kg/s，但峰值从460.4 s后移到约466.2 s，说明二次摩阻把短促排水变成了更长的缓释过程，而不是凭空消除质量流动。

由于新模型保持更高RCS/DVI压力，CMT开启后早期注入被背压自然推迟：462和465 s总CMT注入接近0，470 s约34.3 kg/s；到475和480 s分别约49.0和42.9 kg/s，已接近基线的48.6和40.4 kg/s。这不是隔离阀拒开，而是CMT与DVI压差改变的物理结果。

正式模型检查为33302个未知量/33302个方程，较改造前33468个减少166个。最终480 s积分成功，但仍有4556个接受步、2698个拒绝步、80671次动态方程计算和1912次Jacobian计算，CPU积分时间约499 s。因此：

- 原462.2 s CMT/ADS关闭支路卡点已越过；
- 浪涌峰值和稳压器排空速度得到改善；
- 长时运行仍可能被堆芯、SG管侧、喷淋取水混合容积等IF97试探拖慢；
- 600、1200和2000 s尚未验证，不能宣称长时稳定。

正式验证结果为`PumpCorrect_CMTADSNoState_SurgeQuad_2inch_480.mat`，脚本和日志分别为`verify_pumpcorrect_cmt_ads_nostate_surgequad_480.mos`和`verify_pumpcorrect_cmt_ads_nostate_surgequad_480.log`。

如果用户的Dymola窗口在本节修改前已经开始仿真，该进程仍使用旧的已编译模型，不会自动应用源文件变化。必须停止旧仿真、重新加载/翻译模型后再运行正式脚本。

### 14.10 2026-07-26：CMT 出口最终合并结构（覆盖 14.9 的逐件结构）

14.9 记录的是过渡方案：把 V014、V015、公共注入阻力、CV016 和 CV017 分别改成无状态元件，但仍保留多个串并联端口和中间压力。该方案现已被每列一个 `CMTDischargePath_NoState` 的最终结构替代。

每列 CMT 现在只有：

```modelica
CMTDischargePath_NoState CMT_OUT_Equivalent(
  redeclare package Medium = Medium_PHTS,
  dp_isolation_nominal=data.dp_CMT_nominal,
  m_flow_isolation_nominal=data.m_flow_CMT_isolationValve_nominal,
  R_injection=data.R_CMT_injection,
  R_CV016=data.R_CMT_check,
  R_CV017=data.R_CMT_check);
```

右列同理使用 `CMT1_OUT_Equivalent`。顶层不再实例化 V014、V015、独立注入管阻、CV016 和 CV017，原来连接这些组件的流体连接也已删除。等效件的图标仍显示“两只并联隔离阀—公共管阻—两只串联止回阀”的物理外观。

独立故障能力没有因为合并而丢失。`CMTDischargePath_NoState` 内分别保留：

- V014/V015：`fault_stuckClosed`、`fault_stuckOpen`、`fault_maxOpening`、`fault_flowAreaFraction`；
- CV016/CV017：`fault_stuckClosed`、`fault_stuckOpen`、`fault_flowAreaFraction`；
- 公共注入管阻：`R_injection`。

合并前需要求解并联阀出口、公共注入管出口和两只止回阀之间的中间压力；左右两列一共形成四个关键 CMT 出口中间压力，并进入 `simulation.nonlinear[3]`。合并后只使用总压差：

```modelica
dp = port_a.p - port_b.p;
```

两只并联隔离阀先合并为流量增益 `K=isolationFlowGain`。将隔离阀平方根关系反解，再与注入管和两只止回阀的线性阻力串联，得到：

```text
dp = A*m_flow^2 + B*m_flow
A = 1/K^2
B = R_injection + R_check_total
    + 2*sqrt(dp_isolation_regularization)/K
```

代码使用数值稳定的正根：

```modelica
m_flow = 2*dp_forward/
  (linearCoefficient +
   sqrt(linearCoefficient^2 +
        4*quadraticCoefficient*dp_forward));
```

该写法避免普通二次方程正根在小压差下发生两个接近数相减。等效件没有内部流体容积、压力、焓或介质状态；焓、组分和示踪物通过 stream 方程从另一端透传。反向压差时流量为 0；任一串联止回阀卡关或有效面积为 0 时整条路径关闭。

用户删除旧 CMT 阀门实例后，首次检查曾出现等效件修改器引用已删除实例的问题，例如引用 `CMT_OUT_ISO_V014`、`res_CMT_INJ` 和 `CMT_OUT_CV016`。现已全部改为直接引用公共 `data` 记录。修复后的检查结果为：

- `checkModel=true`；
- `translateModel=true`；
- `stopTime=0` 初始化成功；
- 已删除实例名的剩余引用为 0。

三段不再使用的接口类 `CMTIsolationValve_Interface`、`CMTCheckValve_Interface` 和 `CMTInjectionResistance_Interface` 已从源文件删除。`CMTDischargePath_NoState` 的 Documentation 也已改为“顶层不再实例化旧组件”，不再保留“顶层仍有原实例名”的过期描述。

同一轮中撤销了已证明不是根因的 `SGShellHeatTransfer_Regularized`。SG 壳侧恢复原来的 `Alphas_TwoPhase_3Region`。不要仅根据全系统牛顿试探中的 SG 壳侧 IF97 越界重新加入该模型。

### 14.11 2026-07-26：破口三通重复状态消除

#### 487 s 极慢推进的定位

CMT 合并后，用户报告仿真仍在 480–490 s 区间越来越慢。实时日志表明旧仿真不是固定停在 487.3 s，而是满 CPU、以极小步长推进到至少 489.4996 s。主要现象为：

- `coldlegBroken.mediums[1]` 反复出现负压力或无效 p-h 牛顿试探；
- `coldBreak_Junction.medium` 曾被试探到约 72 MPa、7.1 MJ/kg；
- CMT、SG 壳侧和堆芯也出现 IF97 越界，但时刻和组件不断变化；
- 旧 CMT 出口中间压力已经不再出现在生成方程中。

生成代码显示原关键导数级系统同时求解：

```text
coldleg.mediums[2].der(h)
coldBreak_Junction.medium.der(h)
coldBreak_Junction.medium.der(p)
coldlegBroken.mediums[2].der(h)
```

因此问题是冷段末端状态与额外 5 m3 动态三通状态组成的耦合环；日志最后报错的单个 IF97 函数不是稳定不变的根因。

#### 修改前

```modelica
Fluid.FittingsAndResistances.TeeJunctionVolume coldBreak_Junction(
  redeclare package Medium = Medium_PHTS,
  V=5,
  p_start=data.p_nominal,
  T_start=data.T_core_inlet_nominal);

connect(coldlegBroken.port_b, coldBreak_Junction.port_1);
connect(coldBreak_Junction.port_2, coldLegMerge.ports_b[2]);
connect(breakmodel.port_b, coldBreak_Junction.port_3);
```

`TeeJunctionVolume` 自身保存 `medium.p` 和 `medium.h`，其 5 m3 质量、内能守恒又与两根冷段端部的压力和焓导数同时求解。

#### 修改后

```modelica
Fluid.FittingsAndResistances.MultiPort coldBreak_Junction(
  redeclare package Medium = Medium_PHTS,
  nPorts_b=2)
  "无状态破口分流节点；压力与热力学状态由上游冷段端部承担，避免额外5 m3节点状态并入冷段导数级非线性环";

connect(coldlegBroken.port_b, coldBreak_Junction.port_a);
connect(coldBreak_Junction.ports_b[1], coldLegMerge.ports_b[2]);
connect(breakmodel.port_b, coldBreak_Junction.ports_b[2]);
```

`MultiPort` 只执行质量守恒、公共节点压力和 stream 变量传播，不保存自己的质量、能量、压力或焓状态。破损冷段 `coldlegBroken` 的两个离散容积均未删除，因此冷段的物理库存和端部状态仍在；删除的只是额外、重复的 5 m3 三通库存。

相关诊断量同步修改：

- `p_break_inlet`：由 `coldBreak_Junction.medium.p` 改读 `coldlegBroken.port_b.p`；
- 破口入口饱和温度和过冷度：改读 `coldlegBroken.mediums[2].p/T`；
- 流向压力容器的剩余流量：由 `-coldBreak_Junction.port_2.m_flow` 改为 `-coldBreak_Junction.ports_b[1].m_flow`；
- `break_node_mass_error` 的物理含义和正负号保持不变。

#### 验证结果

只进行了编译和零时刻初始化，没有运行新的长时仿真：

- Dymosim 成功生成；
- `stopTime=0` 初始化成功；
- 0 个接受步、0 个拒绝步；
- 初始化 CPU 时间约 0.02 s；
- 原 `coldBreak_Junction.medium.der(p/h)` 在生成代码和变量表中均为 0 个引用；
- 修改后的对应非线性系统为 3 个未知量：

```text
coldleg.mediums[2].der(h)
coldleg.mediums[2].der(p)
coldlegBroken.mediums[2].der(h)
```

这证明三通自身的两个热力学导数状态已经从耦合环中删除。尚未证明 480–500 s 长时积分速度已经恢复；下一次正式仿真必须重新翻译模型，并重点比较 480–500 s 的拒绝步、Jacobian 次数和 `simulation.nonlinear[13]`。

旧的 489 s 仿真使用修改前的已编译代码，已停止。没有删除用户原有的正式 MOS、历史 MAT 或历史验证日志；只清理 Codex 本轮生成的零时刻 MAT、检查日志和隔离检查目录。

### 14.12 2026-07-26：破口三通去状态后的新卡点——一回路跨相界离散切换

#### 新仿真的实际表现

用户重新翻译并仿真后再次报告卡住。实时结果推进到约 489.9 s，主导错误已经改变：

- 不再出现 `coldBreak_Junction.medium`；
- 不再出现旧 CMT 出口中间压力；
- 486–490 s 的无效牛顿试探主要出现在堆芯、热管段、SG 一次侧入口联箱，以及 SG 壳侧第 17–20 单元；
- 第一台 SG 一次侧入口联箱是出现次数最多的位置。

直接读取正在生成的 MAT，而不是读取被拒绝的牛顿试探值，得到以下最后接受状态：

|变量|480 s|485 s|489.63 s|
|---|---:|---:|---:|
|堆芯单元1压力|9.789 MPa|8.730 MPa|8.537 MPa|
|堆芯单元1焓|1.300 MJ/kg|1.290 MJ/kg|1.283 MJ/kg|
|热管段1压力|9.702 MPa|8.658 MPa|8.470 MPa|
|热管段1焓|1.333 MJ/kg|1.344 MJ/kg|1.344 MJ/kg|
|SG入口联箱压力|9.697 MPa|8.656 MPa|8.468 MPa|
|SG入口联箱焓|1.331 MJ/kg|1.338 MJ/kg|1.344 MJ/kg|
|稳压器液相体积|0.961 m3|0.459 m3|0.329 m3|
|SG1汽包液体体积|49.82 m3|45.26 m3|42.51 m3|
|SG2汽包液体体积|50.03 m3|45.20 m3|41.84 m3|
|每台SG壳侧强制循环|917.3 kg/s|917.3 kg/s|917.3 kg/s|

这些接受状态均在有效物性范围内。日志中的负压、上 GPa 压力和负焓是隐式积分器/牛顿求解器的拒绝试探，不是模型已经接受的物理解。

关键变化发生在约 488.6 s：热管段和第一台 SG 一次侧入口由 `phase=1` 切换为 `phase=2`，第二台仍为单相。卡点随饱和边界移动，而不是固定在某个阀门或三通。这说明前一节的破口三通修改有效，新瓶颈是 `StandardWater` 默认离散相区判定在一回路多个状态同时接近饱和线时制造的大量事件和拒绝步。

#### 已实施修改

修改前：

```modelica
package Medium_PHTS = Modelica.Media.Water.StandardWater
  "一回路冷却剂介质";
```

`StandardWater` 是 `WaterIF97_ph` 的别名，默认：

```modelica
smoothModel=false;
onePhase=false;
```

因此每个 BaseProperties 都显式计算：

```modelica
phase = if outsideTwoPhaseDome then 1 else 2;
```

修改后：

```modelica
package Medium_PHTS = Modelica.Media.Water.WaterIF97_ph(
  smoothModel=true,
  onePhase=false)
  "一回路冷却剂介质；使用IF97的连续相区判定，避免热管段跨饱和线时产生离散phase切换";
```

该修改仍然：

- 使用同一套 IAPWS-IF97 p-h 物性；
- 允许单相和两相；
- 不把一回路强制设置为单相；
- 不裁剪压力、焓、温度或密度；
- 不恢复已撤销的 SG 壳侧正则传热模型。

区别是 BaseProperties 的 `phase` 设为 0，表示相区由每次 IF97 物性调用根据 p、h 自动确定，而不是把 `phase=1/2` 作为离散切换变量。生成代码已经确认热管段等一回路物性调用使用：

```text
waterBaseProp_ph(p, h, 0, 0)
```

而不再把离散 `medium.phase` 作为相区输入。

必须注意结果变量含义变化：一回路各组件的 `medium.phase` 将显示 0，含义是“未预先指定相区/由物性函数自动判断”，不能再用 `phase==2` 判断两相。后续两相诊断应使用压力下的泡点/露点焓、品质 `x` 或现有过冷度变量。热力学计算本身仍区分单相和两相。

#### 验证

本轮仍只做编译和零时刻初始化，没有运行新的长时仿真：

- `checkModel=true`；
- `translateModel=true`；
- `stopTime=0` 初始化成功；
- 初始化 CPU 时间约 0.018 s；
- 0 个接受步、0 个拒绝步；
- 生成代码确认一回路 IF97 调用的相区参数为 0。

用户的新 489 s 旧编译仿真已停止。下一次仿真必须重新翻译后运行。应首先观察能否平稳越过 488–500 s，并比较拒绝步和 Jacobian 次数。

该修改只处理一回路跨相界的离散事件，不解决事故后 SG 壳侧仍被理想质量流量泵固定为每台 917.3 kg/s 的物理简化。当前 489 s 时汽包仍有约 42 m3 液体，尚不能把本次卡点归因于 SG 汽包干涸；如果平滑相区后仍在相近时段极慢，应下一步评估固定 40% SG 循环是否造成过强冷却，而不是继续给单个 IF97 报错组件加限幅。

### 14.13 2026-07-26：受控仿真否定全局 IF97 `smoothModel=true`，当前源码已回退

14.12 中的 `smoothModel=true` 只通过了零时刻初始化，不能据此判定动态可用。用户随后授权受控仿真和卡滞时主动终止。使用 2 inch 破口、520 s 终点、Esdirk45a、`tolerance=1e-4` 的诊断仿真得到：

- 只推进到 `T=0.905437 s`；
- 885 个接受步、500 个拒绝步；
- 12381 次动态方程计算；
- 360 次 Jacobian；
- CPU 积分时间约 83.3 s；
- 最终因步长过小而失败。

失败原因不是初始物理解越界，而是 `phase=0` 使每一次牛顿试探都必须重新执行 `region_ph/tsat`。积分器在正常工况最初一秒中的无效试探压力和焓因此直接进入完整 IF97 区域搜索，反而比原离散相区提示更容易触发负压、无效 p-h 和步长耗尽。

所以全局平滑相区方案已被证明不适用于当前大型耦合模型，正式源码已回退为：

```modelica
package Medium_PHTS = Modelica.Media.Water.StandardWater
  "一回路冷却剂介质";
```

不要再次恢复 14.12 的 `smoothModel=true`，除非以后先建立小型一回路组件级验证并解决无效牛顿试探的物性区域搜索问题。14.12 的“已实施修改”只作为失败试验历史保留，不代表当前代码。

#### 对原 489 s 卡点的因果链，而不是最后报错组件

读取原 `StandardWater` 仿真的最后接受状态并做能量对比：

|时刻|堆芯功率|两台 SG 总换热|SG-堆芯功率差|
|---:|---:|---:|---:|
|455 s|3386 MW|3418 MW|32 MW|
|460 s|402 MW|3412 MW|3011 MW|
|470 s|221 MW|421 MW|201 MW|
|480 s|181 MW|328 MW|147 MW|
|485 s|170 MW|310 MW|140 MW|
|489.63 s|161 MW|309 MW|148 MW|

完整因果链为：

1. 400 s 破口开启，约 455 s 停堆；
2. 停堆后堆芯功率快速下降，但 SG 管壁、一次侧和二次侧库存仍保有大量热量；
3. 两台壳侧 `SG_pump` 在 6 s 衰减后永久固定为每台 917.3 kg/s，即额定循环的 40%；
4. 460 s 时堆芯只产生约 402 MW，而 SG 瞬时移除约 3412 MW；此后到 489.6 s，SG 换热仍长期高于堆芯约 140–200 MW；
5. 破口质量损失与持续净冷却共同使一回路压力和饱和裕量下降；
6. 约 488.6 s 第一条热管段/SG 入口先跨越饱和线，另一条仍为单相，形成非对称相界；
7. 大量分布式一回路状态、两台 SG 和 IF97 离散相区在同一隐式积分步中切换，导致拒绝步激增；
8. 日志中堆芯、热管段、SG 入口、SG 壳侧或稳压器轮流出现的无效 IF97 数值，是该全局牛顿试探发散的连带症状，不是多个独立根因。

因此当前最有证据的上游结构问题不是破口三通，也不是某个 IF97 函数，而是“事故后固定 40% 的理想 SG 壳侧循环”与快速下降的堆芯功率、破口失压共同造成的持续过强换热。汽包在 489 s 仍各有约 42 m3 液体，所以此时还不是汽包干涸问题。

下一步不应简单把 40% 改为另一个固定百分比。应单独设计 SG 循环关系，使循环流量随热驱动力、上下行段密度差和可用库存连续变化；在完整压力驱动自然循环结构完成前，至少要用可解释的热驱动力/库存反馈替代永久固定流量。该修改必须作为独立结构试验，不应同时再改 IF97、堆芯或破口。

### 14.14 2026-07-27：SG 自然循环改造步骤1——只新增单流量状态两端口组件，尚未接入

用户同意将 SG 二次侧从“理想质量流量泵永久强制 40% 额定流量”逐步改为压力驱动的自然循环。为避免一次修改过多内容，本步只在 `SteamGenerator` 类之前新增 `SGNaturalCirculationPath`，没有在任何 SG 中实例化或连接它。

#### 修改前

`CS_SBLOCA_Stage2` 结束后立即开始 `SteamGenerator`，不存在自然循环动量组件：

```modelica
  end CS_SBLOCA_Stage2;

  model SteamGenerator
```

此时每台 SG 仍由：

```modelica
Fluid.Machines.Pump_SimpleMassFlow SG_pump(
  redeclare package Medium = Medium,
  m_flow_nominal=data.m_flow_SG_recirc_nominal,
  use_input=true);

connect(in_m_flow, SG_pump.in_m_flow);
```

直接指定壳侧循环流量。

#### 修改后：新增的计算代码

```modelica
model SGNaturalCirculationPath
  "SG二次侧自然循环的单流量状态两端口动量关系；不保存独立介质热力学状态"
  extends TRANSFORM.Fluid.Interfaces.Records.Medium_fluid;

  parameter SI.MassFlowRate m_flow_nominal(
    min=Modelica.Constants.small);
  parameter SI.MassFlowRate m_flow_start=m_flow_nominal;
  parameter SI.PressureDifference dp_external_nominal(min=0);
  parameter Real hydraulicInertance(
    final unit="1/m",
    min=Modelica.Constants.small);
  parameter SI.MassFlowRate m_flow_small(
    min=Modelica.Constants.small)=1;

  TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_a(
    redeclare package Medium = Medium);
  TRANSFORM.Fluid.Interfaces.FluidPort_Flow port_b(
    redeclare package Medium = Medium);

  SI.MassFlowRate m_flow(
    start=m_flow_start,
    fixed=false,
    stateSelect=StateSelect.prefer);
  SI.PressureDifference dp=port_a.p - port_b.p;
  SI.PressureDifference dp_external;

initial equation
  der(m_flow) = 0;

equation
  port_a.m_flow + port_b.m_flow = 0;
  m_flow = port_a.m_flow;

  dp_external =
    dp_external_nominal*m_flow*
    sqrt(m_flow*m_flow + m_flow_small*m_flow_small)/
    (m_flow_nominal*
     sqrt(m_flow_nominal*m_flow_nominal +
          m_flow_small*m_flow_small));

  dp = hydraulicInertance*der(m_flow) + dp_external;

  port_a.h_outflow = inStream(port_b.h_outflow);
  port_b.h_outflow = inStream(port_a.h_outflow);
  port_a.Xi_outflow = inStream(port_b.Xi_outflow);
  port_b.Xi_outflow = inStream(port_a.Xi_outflow);
  port_a.C_outflow = inStream(port_b.C_outflow);
  port_b.C_outflow = inStream(port_a.C_outflow);
end SGNaturalCirculationPath;
```

#### 代码物理含义

- `m_flow` 是唯一动态状态；组件不实例化 `BaseProperties`、`MixingVolume` 或任何额外流体体积，因此不会新增压力、焓、密度或相区状态。
- `der(m_flow)=0` 是稳态初始化条件；`m_flow_start` 只是牛顿求解的起始猜值，不会像理想泵一样强制流量。
- `hydraulicInertance*der(m_flow)` 表示整个 SG 二次侧循环液柱的动量惯性；预计将按 `H/A_downcomer + H/A_riser` 确定，当前几何初算约为 `5.78 1/m`。
- `dp_external` 使用 `m_flow*sqrt(m_flow^2 + m_flow_small^2)` 形成光滑、有符号的近似二次阻力。它在正向和反向流动时都能正确改变压降符号，并避免在零流量附近引入硬切换。
- `dp = hydraulicInertance*der(m_flow) + dp_external` 只包含惯性和回路外部阻力，故意不写 `g*H*(rho_down-rho_riser)`。后续浮升压头必须由下降段和 U 形管壳侧的 `dheight` 静压方程自动产生，否则会重复计算浮升力。
- 六条 `h_outflow/Xi_outflow/C_outflow` stream 方程使焓、组分和示踪物在两端口间双向透传；组件本身不储存质量或能量。

#### 对现有 SG 的影响

本步对现有仿真方程为零影响：

- `SGNaturalCirculationPath` 定义数为 1，实例数为 0；
- `SG_pump` 定义和 `connect(in_m_flow, SG_pump.in_m_flow)` 仍各为 1；
- `res_SGshellInlet` 和 `res_SGshellOutlet` 尚未修改；
- `downcomer_SG.dheight`、`U_tube.dheight_shell` 和汽包循环接口位置尚未修改；
- `SGpump_cmd` 和固定 40% 控制尚未修改。

#### 核对与验证状态

已完成文本结构核对：

- 类定义和 `end SGNaturalCirculationPath` 各 1 处；
- 类体内没有 `BaseProperties`、`MixingVolume` 或 `SimpleVolume`；
- `der(m_flow)` 只出现在稳态初始条件和单一动量方程中，对应同一个流量状态；
- 没有任何现有模型实例引用该类。

原计划的 Dymola 检查未完成：上次无窗口检查被中断，没有产生日志，也没有遗留运行中的 Dymola/dymosim 进程。用户于 2026-07-27 明确要求后续翻译、初始化和仿真由用户执行，因此不得把本步记录为 `checkModel=true`。

下一步尚未开始。必须先由用户在 Dymola 中重新加载源码，确认本组件没有语法或平衡错误，再进入“加入上下行段高度并将新组件接入两台 SG”。

### 14.15 2026-07-27：SG 自然循环改造步骤2源码已接入，但 Dymola 检查尚未完成

用户确认步骤1的 `SGNaturalCirculationPath` 检查成功后，已开始步骤2并将新组件实际接入 `SteamGenerator`。当前源码已经完成以下结构修改：

- 新增首轮待校准参数 `data.dp_SG_shell_external_NC_nominal=3.5e4 Pa`；
- `downcomer_SG` 的几何增加 `dheight=data.length_lowerShell`；
- `U_tube` 壳侧几何增加 `dheight_shell=data.length_lowerShell`；
- 汽包循环接口显式统一为 `portPosition_downcomer=0`、`portPosition_riser=0`；
- 删除 SG 内部的 `res_SGshellInlet` 和 `res_SGshellOutlet`；
- 删除理想质量流量源 `SG_pump`；
- 实例化 `SGNaturalCirculationPath SG_naturalCirculation`；
- 将汽包下降段出口、新自然循环动量组件、下降段、U 型管壳侧和汽包上升段入口连接成闭合回路；
- `SteamGenerator.in_m_flow` 暂时保留为上层兼容接口，但已不再参与 SG 内部方程；
- 上层 `SGpump_cmd` 和 actuator bus 信号暂未清理，留待新结构验证通过后统一收尾。

新组件使用的首轮参数为：

```modelica
SGNaturalCirculationPath SG_naturalCirculation(
  redeclare package Medium = Medium,
  m_flow_nominal=data.m_flow_SG_recirc_nominal,
  m_flow_start=data.m_flow_SG_recirc_nominal,
  dp_external_nominal=data.dp_SG_shell_external_NC_nominal,
  hydraulicInertance=
    data.length_lowerShell/data.crossArea_SG_downcomer +
    data.length_lowerShell/data.crossArea_SG_riser);
```

其中 `3.5e4 Pa` 只是依据现有额定工况密度差和 U 型管内部摩擦压降得到的首轮外部阻力估计，不是已经校准的最终参数。后续必须根据事故前自然循环流量重新校准。

本轮 Dymola 自动检查没有完成，不得记为 `checkModel=true` 或 `translateModel=true`。执行环境诊断结果为：

- Codex 当前 PowerShell 正常；
- 子 PowerShell、`cmd.exe` 和 `where.exe` 均能启动并以退出码 0 返回；
- `Dymola.exe /nowindow ...mos` 确实创建了新的 Dymola 进程 PID 13032；
- PID 13032 长期不退出，也没有生成 MOS 中指定的结果日志；
- 同时存在一个更早由用户环境持有的 Dymola 进程 PID 8672；
- 推断卡滞位于 Dymola 无窗口实例、许可证占用或并行实例执行层，而不是 PowerShell 启动失败；
- Codex 只终止了自己启动的 PID 13032，未操作 PID 8672；
- 本轮临时 MOS 和空检查目录随后清理。

因此步骤2当前状态是“源码已修改，检查未完成”。在用户关闭现有 Dymola 后，可以再尝试由 Codex 启动单一无窗口检查；否则由用户在现有 Dymola 会话中手动重新加载并执行 `checkModel`。在检查通过前，不应进入参数校准或时间积分仿真。

#### 关闭现有 Dymola 后的单实例重试结果

用户随后关闭了现有 Dymola，并要求 Codex 使用唯一无窗口实例、明确超时和 PID 记录重新执行 `checkModel`。实际结果如下：

1. 用户界面关闭后仍短暂残留无窗口标题的 PID 3352。等待后仍未退出；根据用户“关闭现有 Dymola、只运行一个实例”的明确意图，只终止了该精确残留 PID，并确认系统中 Dymola/dymosim 数量为 0。
2. 创建带首行 `SCRIPT_STARTED` 文件标记的临时 MOS，并启动唯一 Dymola PID 3344：

```text
PID = 3344
启动时间 = 2026-07-27 09:47:28
超时上限 = 90 s
```

3. PID 3344 最终观察到的状态为：

```text
运行时间 = 273.8 s
CPU 时间 = 0.4375 s
Responding = true
started.log = 不存在
result.log = 不存在
```

这证明该进程没有执行到 MOS 第一行，而不是 `openModel`、`checkModel` 或模型方程检查耗时。超时后只终止 PID 3344。

4. 又采用独立非交互 PowerShell 包装进程进行一次调用方式不同的重试：

```text
PowerShell wrapper PID = 10984
启动时间 = 2026-07-27 09:52:59
```

包装进程在 5 s 内自行退出，没有留下 Dymola 进程，也没有生成 `SCRIPT_STARTED`。因此当前 Codex 执行环境不能可靠地把 MOS 文件参数传递给 Dymola CLI。该结论与 PowerShell 自身无关：当前 PowerShell、子 PowerShell、`cmd.exe` 和 `where.exe` 均已验证能正常启动和以退出码 0 返回。

按用户要求，第二种调用方式失败后立即暂停，不继续重复启动。所有临时 MOS、PowerShell 包装脚本和空检查目录均清理；正式源码、正式 MOS、MAT 和历史日志未删除。步骤2仍必须由用户在 Dymola 界面中手动重新加载并执行 `checkModel`，通过后才能进入初始化和阻力校准。

#### 用户手动检查结论与后续职责边界

用户随后在自己的 Dymola 会话中重新加载当前源码并执行顶层 `checkModel`，结果检查通过。因此步骤2的最终状态更新为：

- `SGNaturalCirculationPath` 已实际接入两台 SG；
- 顶层 `AP1000_SBLOCA_Accident_Top` 的 `checkModel` 通过；
- 尚未执行新的初始化；
- 尚未执行新的时间积分仿真；
- `dp_SG_shell_external_NC_nominal=3.5e4 Pa` 仍是待校准首轮估计，不是最终参数；
- 上层旧 `SGpump_cmd` 和 `in_m_flow` 兼容接口仍保留，但已经不能控制 SG 内部自然循环流量。

从本次检查后开始，职责边界调整为：

- Codex：修改源码、进行文本/结构静态核对、解释修改、分析用户提供的 Dymola 日志和结果、同步 HANDOFF；
- 用户：在 Dymola 中执行 `checkModel`、翻译、初始化和所有时间积分仿真；
- Codex 不再从 shell 启动 Dymola、dymosim 或 MOS；
- 每一步代码修改完成后先停止，由用户检查或运行并返回结果，再决定下一步。

因此步骤2现已完成。下一步应是由用户先执行零时刻初始化或极短时测试，读取自然循环初始流量、回路压差和初始化错误；在这些数据返回前，不应开始事故长时仿真，也不应清理旧 SG 控制接口。

### 14.16 2026-07-27：首次 100 s 短仿真日志定位与失效根因

用户在 Dymola 中自行执行了目标为 100 s 的短仿真。Codex 未启动 Dymola，只读取本次运行已经生成的日志、结果文件和翻译生成代码。文件位置如下：

- 完整时间积分日志：`D:\TRANSFORM_Codex\TRANSFORM\dslog.txt`
- 翻译、初始化问题规模和初始化警告：`D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\simulate_pumpcorrect_sbloca_2inch_600.log`
- 失败前短时结果：`D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\PumpCorrec_SBLOCA_2inch_600.mat`
- 本次运行输入：`D:\TRANSFORM_Codex\TRANSFORM\dsin.txt`
- 非线性方程映射：`D:\TRANSFORM_Codex\TRANSFORM\dsmodel.c`

本次不是初始化失败。`dslog.txt` 明确记录：

```text
CPU-time for initialization : 0.062 seconds
Integration terminated unsuccesfully at T = 0.0085153
Solver cannot take another step because the step size is too small
Tag: simulation.nonlinear[12]
```

时间积分统计为 145 个接受步、102 个拒绝步、98 次 Jacobian 计算和 4 个状态事件。也就是说，初始化已经求解完成，失败发生在开始积分后的 `8.5153 ms`。当前 `dslog.txt` 没有初始化非线性方程的逐次迭代明细，因为运行前未打开详细初始化诊断；`simulate_*.log` 只保存了初始化问题的规模、选取状态和警告。

由 `dsmodel.c` 可知，`simulation.nonlinear[12]` 是一个 9 未知量的耦合块，直接包含：

- 两台 SG 汽包液相和汽相的焓导数；
- SG1 汽包液相压力导数；
- 两台 SG 汽包液位导数；
- 两台 U 形管壳侧第 20 单元的焓导数。

该方程块前面还有两项由 `drum.riserPort.m_flow` 符号决定的离散分支，分别对应两台 SG。MAT 文件中失败前 9 个保存点给出：

```text
时间：0, 2.40e-12, 1.595e-3, 8.300e-3, 8.515e-3 s

两台 SG 自然循环状态 m_flow：
2973.24 -> 2973.20 -> 2971.18 -> 2971.03 kg/s

两台 SG 自然循环状态 der(m_flow)：
约 0 -> -48.35 -> -668.93 -> -695.50 kg/s2

两台 SG 的 U 形管壳侧出口/汽包上升段流量：
59459.8 -> 25109.7 -> 1561.9 -> 约 0 kg/s

两台 SG 汽包液位导数：
-1.007 -> +0.458 -> +0.849 -> +0.875 m/s
```

因此首轮自然循环改造暴露出的根因不是“自然循环状态本身在 8 ms 内发散”，而是初始化时存在两个互相不一致的循环流量：

1. `SGNaturalCirculationPath` 通过 `der(m_flow)=0` 和当前回路压差得到约 `2973 kg/s`；
2. U 形管壳侧出口与汽包上升段却由原有壳侧动量、汽包分离和端口流向方程得到约 `59460 kg/s`。

后者约为前者的 20 倍，并在最初 8.5 ms 内快速衰减到零。到零流量附近，汽包 `riserPort` 的流向分支切换，使两台汽包、两个壳侧末单元和液位导数组成的 `simulation.nonlinear[12]` 无法继续收敛。这也解释了 4 个状态事件和大量拒绝步。

当前判断：直接继续调整求解器、容差或给局部方程增加平滑项只会掩盖该初始流量不一致。下一步代码改造应优先让 SG 壳侧串联回路在初始化阶段满足同一个循环质量流量，并消除汽包上升段端口的巨大初始流量跳变，然后再由用户执行新的 `checkModel` 和极短仿真。此条记录仅更新诊断结论，本轮未修改 `.mo` 源码，也未删除正式日志或 MAT 结果。

### 14.17 2026-07-27：SG 壳侧初始化流量闭合修正

根据 14.16 的结果，本步只修改 `SteamGenerator` 内部壳侧回路的初始化条件，不改变 `t>0` 时的质量、能量和动量动态方程，也不修改 CMT、破口、RCS 或求解器设置。

#### 修改 1：下降段改为稳态初始化

修改前：

```modelica
Fluid.Volumes.MixingVolume downcomer_SG(
  redeclare package Medium = Medium,
  energyDynamics=system.energyDynamics,
  ...
);
```

修改后：

```modelica
Fluid.Volumes.MixingVolume downcomer_SG(
  redeclare package Medium = Medium,
  energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
  massDynamics=Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
  ...
);
```

含义：此前全局 `system.energyDynamics=DynamicFreeInitial`，下降段初始压力和焓导数完全由初始化求解器自由选择，因此它可以通过巨大的初始库存变化吸收入口、出口流量差。现在只在初始化时令下降段质量和能量状态导数为零，使其入口与出口质量流量一致；开始时间积分后仍使用原动态守恒方程，不会把下降段永久改成稳态组件。

#### 修改 2：只将 U 形管壳侧设为稳态初始化

修改前：

```modelica
energyDynamics={
  system.energyDynamics,
  system.energyDynamics,
  system.energyDynamics},
```

修改后：

```modelica
energyDynamics={
  Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
  system.energyDynamics,
  system.energyDynamics},
massDynamics={
  Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
  system.massDynamics},
```

`GenericDistributed_HX` 的三个能量动态位置依次是 `{shell, tube, tubeWall}`，两个质量动态位置依次是 `{shell, tube}`。因此这里只约束二次侧壳程：

- 壳侧 20 个控制体在初始化时满足零质量库存变化；
- 壳侧 20 个控制体在初始化时满足零能量库存变化；
- 一次侧传热管和管壁继续沿用全局 `DynamicFreeInitial`；
- `t>0` 后壳侧仍是完整的动态分布参数模型。

这样初始化时同一串联回路中的 `SGNaturalCirculationPath`、下降段、U 形管壳侧和汽包上升段不能再同时出现 `2973 kg/s` 与反向 `59460 kg/s` 两套互相矛盾的流量。

#### 修改 3：给壳侧两端和汽包循环端口增加正确方向的流量初猜

新增：

```modelica
port_a_shell(m_flow(start=data.m_flow_SG_recirc_nominal)),
port_b_shell(m_flow(start=-data.m_flow_SG_recirc_nominal)),
...
m_flow_a_start_shell=data.m_flow_SG_recirc_nominal,
m_flow_b_start_shell=-data.m_flow_SG_recirc_nominal,
```

以及：

```modelica
riserPort(m_flow(start=data.m_flow_SG_recirc_nominal)),
downcomerPort(m_flow(start=-data.m_flow_SG_recirc_nominal)),
```

Modelica 流体端口采用“流入组件为正”的符号规则。因此：

- U 形管壳侧入口 `port_a_shell` 为正；
- U 形管壳侧出口 `port_b_shell` 为负；
- 汽包上升段入口 `riserPort` 为正；
- 汽包下降段出口 `downcomerPort` 为负。

这些 `start` 不是额外方程，也不会把流量固定为 `2293.25 kg/s`；它们只是给初始化非线性求解器提供与设计流向一致的初猜。实际自然循环初始流量仍由静压头、U 形管壳侧阻力、外部回路阻力和 `der(SG_naturalCirculation.m_flow)=0` 共同求得。

#### 静态核对结果和验证边界

已完成文本级核对：

- 新增的 `energyDynamics` 数组顺序与 `GenericDistributed_HX` 的 `{shell,tube,tubeWall}` 定义一致；
- 新增的 `massDynamics` 数组顺序与 `{shell,tube}` 定义一致；
- 四个端口初猜符号与闭合自然循环设计方向一致；
- 没有修改 `SGNaturalCirculationPath` 的正常动量方程；
- 没有修改 `.mo` 文件中的其他子系统。

按用户约定，Codex 未启动 Dymola。下一步由用户重新加载源码并依次执行：

1. `checkModel(AP1000_SBLOCA_Accident_Top)`；
2. 若检查通过，先运行不超过 `0.1 s` 的极短仿真；
3. 返回新的 `dslog.txt` 和 MAT 结果，重点核对两台 `drum.riserPort.m_flow` 是否从正向且接近 `SG_naturalCirculation.m_flow` 起步，以及 `simulation.nonlinear[12]` 是否消失。

在这一步验证通过前，不应直接恢复 100 s 或更长仿真，也暂不校准 `dp_SG_shell_external_NC_nominal`。

### 14.18 2026-07-27：14.17 的稳态能量初始化方案失败，必须撤销

用户重新检查并尝试启动极短仿真后，模型在 `t=0` 初始化阶段失败，没有进入时间积分。最新文件为：

- `D:\TRANSFORM_Codex\TRANSFORM\dslog.txt`，时间戳 `2026-07-27 10:25:08`
- `D:\TRANSFORM_Codex\TRANSFORM\AP1000_test\simulate_pumpcorrect_sbloca_2inch_600.log`，时间戳 `2026-07-27 10:25:08`

失败顺序为：

1. `steamGenerator1.U_tube.shell.mediums[19]` 被求到 `T=44723.3 K`；
2. 壳侧换热物性状态出现 `d=-60.7288 kg/m3`；
3. `steamGenerator1.downcomer_SG.medium.h` 被求到 `4.72506e7 J/kg`；
4. 普通非线性求解、全局 homotopy 和 fixed-point 迭代依次失败；
5. 最终报出 `could not solve simplified initialization for homotopy method` 和 `Integrator failed to start model`。

因此这次错误不是新的时间积分卡点，也不是 `simulation.nonlinear[12]`。模型根本没有进入积分。

直接根因是 14.17 新增的以下稳态初始化：

```modelica
downcomer_SG(
  energyDynamics=SteadyStateInitial,
  massDynamics=SteadyStateInitial);

U_tube(
  energyDynamics={SteadyStateInitial, DynamicFreeInitial, DynamicFreeInitial},
  massDynamics={SteadyStateInitial, DynamicFreeInitial});
```

该方案要求下降段和壳侧 20 个控制体在固定汽包状态、当前传热边界和自然循环压差下同时达到完整的质量稳态与能量稳态。当前事故模型的初始温度、两相焓分布、一次侧换热和汽包边界并不是预先校准好的二次侧严格稳态，因此初始化求解器只能通过把焓推到极端值来尝试满足所有稳态方程，最终越出 IF97 有效域。

翻译统计也给出直接证据：

```text
14.16 之前初始化非线性系统：
{1, 1, 7, 7, 1, 1, 1, 6, 7}

14.17 修改后初始化非线性系统：
{1410, 7, 7, 5, 5, 1, 1, 1, 6, 7}

最大系统化简后仍为 125 个强耦合未知量；
simplified homotopy system 原始规模为 1408。
```

结论：14.17 中“给整个下降段和 U 形管壳侧设置 `SteadyStateInitial`”的做法已经被实际运行证明不可用，下一步必须撤销。14.17 新增的端口 `m_flow(start=...)` 和显式 `m_flow_b_start_shell` 只是初猜，不会增加初始化方程，可以保留。

下一步建议采用更窄的初始化约束：

- 恢复下降段和 U 形管壳侧原来的 `DynamicFreeInitial`；
- 不再强迫 20 个壳侧控制体满足能量稳态；
- 只在 `SteamGenerator` 的 `initial equation` 中约束闭合回路关键端口的初始质量流量连续，例如下降段两端流量和为零、U 形管壳侧两端流量和为零；
- 这样直接消除初始 `59460 kg/s` 反向库存流，同时允许壳侧焓导数由原动态能量方程求解，避免再次把焓推离 IF97 有效域。

本节只记录诊断结论，尚未执行上述撤销和替代修改。

### 14.19 2026-07-27：撤销 SG 壳侧整体稳态初始化，改为两个局部质量连续初始方程

用户授权直接撤销已证明失败的改动并实施替代修正。Codex 已修改 `AP1000_SBLOCA_LetfAndRight_PumpCorrect.mo`，但按既定职责边界未启动 Dymola。

#### 已撤销的代码

下降段由：

```modelica
energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
massDynamics=Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
```

恢复为：

```modelica
energyDynamics=system.energyDynamics,
```

U 形管由：

```modelica
energyDynamics={
  Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
  system.energyDynamics,
  system.energyDynamics},
massDynamics={
  Modelica.Fluid.Types.Dynamics.SteadyStateInitial,
  system.massDynamics},
```

恢复为：

```modelica
energyDynamics={
  system.energyDynamics,
  system.energyDynamics,
  system.energyDynamics},
```

这使下降段和壳侧 20 个控制体重新使用全局 `DynamicFreeInitial`，撤销了导致 1410 元初始化非线性系统和 IF97 越界的完整质量/能量稳态约束。

#### 保留的初值改进

14.17 新增的以下流量初猜继续保留：

```modelica
port_a_shell(m_flow(start=data.m_flow_SG_recirc_nominal)),
port_b_shell(m_flow(start=-data.m_flow_SG_recirc_nominal)),
m_flow_b_start_shell=-data.m_flow_SG_recirc_nominal,
riserPort(m_flow(start=data.m_flow_SG_recirc_nominal)),
downcomerPort(m_flow(start=-data.m_flow_SG_recirc_nominal)),
```

这些都是非约束性的 `start`，只帮助求解器选择正确的初始流向，不会固定自然循环流量。

#### 新增的局部初始方程

在 `SteamGenerator` 中增加：

```modelica
initial equation
  // 初始化时只消除下降段和上升段内部的质量库存突变。
  // 不约束壳侧能量稳态，避免求解器把焓推出 IF97 有效域。
  downcomer_SG.port_a[1].m_flow +
    downcomer_SG.port_b[1].m_flow = 0;
  U_tube.port_a_shell.m_flow +
    U_tube.port_b_shell.m_flow = 0;
```

第一条只要求下降段在 `t=0` 的入口、出口质量流量相等；第二条只要求 U 形管壳侧在 `t=0` 的入口、出口质量流量相等。结合已有连接方程，它们构成：

```text
SGNaturalCirculationPath.m_flow
  = 下降段初始流量
  = U 形管壳侧初始流量
  = 汽包 riserPort 初始流量
```

与失败的 14.17 方案相比，这两条方程：

- 不要求任意壳侧焓导数为零；
- 不要求任意壳侧压力导数为零；
- 不要求当前一次侧换热和二次侧焓分布已经达到严格能量稳态；
- 只消除原结果中由可压缩库存变化允许的 `2973 kg/s` 与反向 `59460 kg/s` 初始流量不一致；
- 仅在初始化问题中存在，`t>0` 后不继续约束入口、出口流量，所有动态质量库存和能量库存仍正常演化。

#### 静态核对与下一步

已核对：

- 14.17 引入到 `SteamGenerator` 的 `SteadyStateInitial` 已全部撤销；
- 源文件其他位置保留的 `SteadyStateInitial` 只属于原有 CMT 可选初始化逻辑，与本次 SG 修改无关；
- 两条 `initial equation` 位于 `SteamGenerator` 声明区之后、正常 `equation` 区之前；
- 端口流量符号和连接拓扑一致；
- 本轮没有修改 CMT、破口、RCS、SG 正常动量关系或阻力参数。

下一步由用户重新加载源码并执行 `checkModel`。若检查通过，先运行不超过 `0.1 s` 的极短仿真。若初始化仍失败，应首先查看新的初始化系统规模和失败变量；若能够进入积分，则读取四条自然循环/汽包上升段流量，确认是否已从同一正向数值起步。

用户同时明确授权：后续诊断发现问题并且修正范围明确时，Codex 可以先直接修改代码，再汇报修改内容；但 Dymola 检查和仿真仍由用户执行。

### 14.20 2026-07-27：固定 SG 下降段初始焓，保留压力自由初始化

用户运行 14.19 版本后，模型仍在 `t=0` 初始化失败。最新 `dslog.txt` 的首个物性越界为：

```text
PHS.steamGenerator1.downcomer_SG.medium.p = 6.0617e6 Pa
PHS.steamGenerator1.downcomer_SG.medium.h = -1.00704e6 J/kg
```

随后 homotopy 中下降段焓仍为负值，最终主蒸汽系统出现 `3.68447e20 J/kg` 的异常流入焓。后者是前面 SG 初始化已经失稳后的连锁结果，不是本轮首要根因。

翻译生成代码 `dsmodel.c` 显示，`initialization.nonlinear[2]` 化简后的 9 个未知量中明确包含：

```text
PHS.steamGenerator1.downcomer_SG.medium.h
PHS.steamGenerator1.downcomer_SG.medium.der(h)
PHS.steamGenerator1.downcomer_SG.medium.der(p)
PHS.steamGenerator1.downcomer_SG.medium.p
```

其中下降段焓的初始化向量原始初猜约为：

```text
1.200319868656438e6 J/kg
```

加入局部质量连续初始方程后，下降段焓被初始化非线性系统选作满足压力损失、静压头、流量连续和汽包方程的自由调节变量，随后被 Newton 迭代推成负值并越出 IF97 有效域。

#### 本轮代码修改

修改前：

```modelica
Fluid.Volumes.MixingVolume downcomer_SG(
  redeclare package Medium = Medium,
  energyDynamics=system.energyDynamics,
  p_start=data.p_shellSide,
  T_start=data.sat.Tsat,
  ...);
```

修改后：

```modelica
Fluid.Volumes.MixingVolume downcomer_SG(
  redeclare package Medium = Medium,
  energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
  massDynamics=system.massDynamics,
  p_start=data.p_shellSide,
  T_start=data.sat.Tsat,
  ...);
```

这里必须同时显式写出 `massDynamics=system.massDynamics`。`MixingVolume` 的默认规则是 `massDynamics=energyDynamics`；如果只把能量设置成 `FixedInitial`，压力也会被间接固定，从而可能与静压头和自然循环压差共同形成过约束。当前写法的含义是：

- 只把下降段初始焓固定在 `p_start`、`T_start=data.sat.Tsat` 对应的有效水物性状态；
- 下降段初始压力继续使用全局 `DynamicFreeInitial`，允许回路根据静压头和阻力自行求压；
- 焓导数仍由正常动态能量守恒方程计算；
- `t>0` 后下降段仍是完整动态容积，不是恒焓边界或稳态组件；
- 14.19 的两条局部质量连续初始方程继续保留；
- U 形管壳侧仍使用 `DynamicFreeInitial`，没有恢复失败的整体稳态能量初始化。

此次不修改 `initialization.nonlinear[3]`。生成代码表明该三元系统的未知量是两台汽包蒸汽焓导数和主蒸汽联箱焓；日志将其标为失败，是因为更早的下降段 IF97 越界已使初始化状态失真。

按用户授权，Codex 已直接修改源码再记录。本轮未启动 Dymola。下一步仍由用户重新加载、执行 `checkModel`，通过后运行不超过 `0.1 s` 的极短仿真。

### 14.21 2026-07-27：固定主蒸汽联箱初始焓并消除蒸汽侧初值冲突

用户运行 14.20 版本后，SG 下降段负焓错误已经消失，说明 14.20 的修正生效。新的初始化失败为：

```text
Tag: initialization.nonlinear[5]
PHS.MSSV_Valve.port_a.h_outflow_inStream = 3.37908e20 J/kg
```

生成代码 `dsmodel.c` 显示，`initialization.nonlinear[5]` 是以下三个未知量组成的三元系统：

```text
PHS.steamGenerator.drum.medium_vapor.der(h)
PHS.steamGenerator1.drum.medium_vapor.der(h)
PHS.mainSteamHeader.medium.h
```

因此安全阀入口的异常 `inStream` 焓不是安全阀自身产生的状态，而是与其直接相连的 `mainSteamHeader.medium.h` 被初始化求解器推到了无穷大的量级。

同时翻译日志明确报告 `mainSteamHeader.medium.h` 的别名初值冲突：

- 主蒸汽联箱：`h_start=data.h_vsat - 1e5`
- 上游 `Steam_massFlowRate`：`h_start=data.h_vsat`

联箱原来使用 `DynamicFreeInitial`，所以 `h_start` 只是初猜而不是初始方程。初始化求解器可以牺牲联箱焓来满足两台固定初始汽包、主蒸汽流量、汽轮机出口和关闭安全阀之间的耦合方程，最终导致 IF97 越界。

#### 本轮代码修改

修改前：

```modelica
Fluid.Volumes.SimpleVolume mainSteamHeader(
  redeclare package Medium = Medium,
  p_start=data.p_shellSide,
  use_T_start=false,
  h_start=data.h_vsat - 1e5,
  ...);
```

修改后：

```modelica
Fluid.Volumes.SimpleVolume mainSteamHeader(
  redeclare package Medium = Medium,
  energyDynamics=Modelica.Fluid.Types.Dynamics.FixedInitial,
  massDynamics=system.massDynamics,
  p_start=data.p_shellSide,
  use_T_start=false,
  h_start=data.h_vsat,
  ...);
```

物理和数值含义：

- 联箱初始焓与两台汽包蒸汽出口及 `Steam_massFlowRate.h_start` 统一为饱和蒸汽焓 `data.h_vsat`；
- 联箱焓不再是 `initialization.nonlinear[5]` 可任意牺牲的自由状态；
- `massDynamics=system.massDynamics` 显式保持压力为 `DynamicFreeInitial`，主蒸汽回路仍可根据两台 SG、汽轮机边界和安全阀状态自行求初始压力；
- 联箱的能量导数仍由正常动态能量平衡决定；
- `t>0` 后联箱仍保存质量和能量，不是恒焓边界；
- 没有修改 MSSV 开启逻辑、阀门阻力、汽轮机抽汽阻力或主蒸汽管路拓扑。

主蒸汽联箱与下降段采用相同的初始化原则：固定必须保持在 IF97 有效域内的初始焓，但不固定需要由网络静压和流量共同求得的压力。

按用户授权，Codex 已直接修改源码。本轮未启动 Dymola。下一步由用户重新加载、执行 `checkModel`，通过后继续运行不超过 `0.1 s` 的极短仿真。

### 14.22 2026-07-27：主蒸汽联箱增加初始总质量流量连续条件

用户运行 14.21 版本后，初始化成功并进入时间积分：

```text
CPU-time for initialization = 0.021 s
Integration started at 0
```

说明 SG 下降段焓和主蒸汽联箱焓的固定初值修正均已生效。但时间积分在 `1.53096e-8 s` 因 `simulation.nonlinear[12]` 失败。

本次 MAT 文件给出了决定性证据。`t=0` 时两台 SG 数据完全对称：

```text
SGNaturalCirculation.m_flow          = 3664.25 kg/s
drum.riserPort.m_flow                = 3664.25 kg/s
drum.downcomerPort.m_flow            = -3664.25 kg/s
U_tube.shell.port_a.m_flow           = 3664.25 kg/s
U_tube.shell.port_b.m_flow           = -3664.25 kg/s
```

因此 14.19 新增的 SG 内部初始质量连续条件达到了原目标，初始化时不存在原先 `2973 kg/s` 与反向 `59460 kg/s` 的流量矛盾。

真正的新问题位于两台 SG 之后的主蒸汽联箱：

```text
res_SGshellOutlet1.port_a.m_flow     = 731942.25 kg/s
Steam_massFlowRate.m_flow            = 731942.25 kg/s
turbineSteamOutletResistance.m_flow  = 1886.19 kg/s
MSSV_Valve.port_a.m_flow             = 0
mainSteamHeader.der(p)               = 7.71025e9 Pa/s
mainSteamHeader.der(h)               = 2.61324e8 J/(kg.s)
```

两台汽包各自的蒸汽出口流量为：

```text
steamGenerator.drum.steamPort.m_flow  = -365971.12 kg/s
steamGenerator1.drum.steamPort.m_flow = -365971.12 kg/s
```

这使汽包状态导数变为：

```text
drum level derivative       = 406.02 m/s
drum pressure derivative    = -1.79011e8 Pa/s
drum vapor enthalpy derivative = -6.06779e6 J/(kg.s2)
```

随后在最初 15 ns 内：

```text
U_tube shell inlet  ≈ 3663.5 kg/s
U_tube shell outlet → 0 kg/s
```

最终再次触发由两台汽包和两个 U 形管壳侧末单元组成的 `simulation.nonlinear[12]`。

根因不是 SG 内部初始流量连续方程被释放，而是 `mainSteamHeader` 使用 `DynamicFreeInitial` 质量状态时，初始化允许联箱通过巨大的初始质量库存变化吸收：

```text
731942 - 1886 ≈ 730056 kg/s
```

的流量差。SG 主蒸汽出口公共阻力在额定总流量下只有约 `1 Pa` 压降，因此汽包与联箱之间约 `388 Pa` 的初始压力差就产生了约 `7.32e5 kg/s` 的非物理蒸汽流量。

#### 本轮代码修改

在顶层 PHS 的正常 `equation` 区之前新增：

```modelica
initial equation
  // 主蒸汽联箱在事故前不应靠瞬时库存变化吸收两台SG的巨大流量差。
  // 仅在初始化时令总进入蒸汽流量等于汽轮机抽汽与MSSV泄放总流量。
  mainSteamHeader.port_a.m_flow +
    mainSteamHeader.port_b.m_flow = 0;
```

该方程只在初始化时要求联箱入口总流量等于出口总流量。由于 `mainSteamHeader.port_b` 与汽轮机出口阻力和 MSSV 位于同一连接集合，它自动包含汽轮机抽汽及安全阀泄放；事故前 MSSV 关闭，因此预期得到：

```text
Steam_massFlowRate.m_flow
  = turbineSteamOutletResistance.m_flow
  ≈ 1886.19 kg/s
```

两台对称 SG 应各自提供约 `943.1 kg/s`，与每台给水流量及原额定蒸汽流量同一数量级。

这不是正常仿真期间的永久稳态约束：

- `t>0` 后联箱仍可正常积累或释放蒸汽库存；
- 主蒸汽联箱的动态质量、压力和能量方程未删除；
- MSSV 开启后仍可形成额外泄放流量；
- 汽轮机抽汽边界、主蒸汽阻力和两台 SG 内部结构未修改；
- 仅消除事故前初始时刻的非物理 `730000 kg/s` 库存冲击。

按用户授权，Codex 已直接修改源码并同步记录。本轮未启动 Dymola。下一步由用户重新加载、执行 `checkModel`，通过后运行不超过 `0.1 s` 的极短仿真，并优先核对 `Steam_massFlowRate.m_flow`、两台 `drum.steamPort.m_flow`、`mainSteamHeader.der(p)` 和两台汽包液位导数。

### 14.23 2026-07-27：固定 U 形管壳侧初始焓，保持压力自由初始化

用户运行 14.22 版本后，模型再次在初始化阶段失败：

```text
Tag: initialization.nonlinear[4]
PHS.steamGenerator1.U_tube.shell.mediums[1].p = 5.86183e6 Pa
PHS.steamGenerator1.U_tube.shell.mediums[1].h = -1.1096e6 J/kg
```

随后出现负密度和 IF97 导热系数物性越界。生成代码 `dsmodel.c` 显示，`initialization.nonlinear[4]` 化简后的四个未知量为：

```text
PHS.steamGenerator1.downcomer_SG.medium.der(h)
PHS.steamGenerator1.downcomer_SG.medium.der(p)
PHS.steamGenerator1.U_tube.shell.mediums[1].der(h)
PHS.steamGenerator1.U_tube.shell.mediums[1].h
```

因此新增的主蒸汽联箱初始质量连续方程并没有直接产生 IF97 错误，但它改变了初始化自由度分配。下降段焓和主蒸汽联箱焓已经固定后，Dymola 又把 U 形管壳侧第一个控制体的焓选作满足 SG 回路初始化方程的自由调节量，homotopy 将其推成负值。

#### 本轮代码修改

修改前：

```modelica
HeatExchangers.GenericDistributed_HX U_tube(
  ...
  energyDynamics={
    system.energyDynamics,
    system.energyDynamics,
    system.energyDynamics},
  ...);
```

修改后：

```modelica
HeatExchangers.GenericDistributed_HX U_tube(
  ...
  energyDynamics={
    Modelica.Fluid.Types.Dynamics.FixedInitial,
    system.energyDynamics,
    system.energyDynamics},
  massDynamics={
    system.massDynamics,
    system.massDynamics},
  ...);
```

`GenericDistributed_HX.energyDynamics` 的顺序是：

```text
{shell, tube, tubeWall}
```

因此只把二次侧壳程的 20 个初始焓固定在已有 `hs_start_shell` 分布上。该分布已经由：

```modelica
h_a_start_shell=data.h_lsat;
h_b_start_shell=data.h_SG_riser_start;
```

定义为从饱和液体焓到初始 20% 含汽率焓的线性分布，全部位于 IF97 有效域内。

显式增加：

```modelica
massDynamics={system.massDynamics,system.massDynamics}
```

是为了避免 `GenericDistributed_HX` 默认令 `massDynamics=energyDynamics[1:2]`。如果不显式覆盖，壳侧 `FixedInitial` 能量设置会顺带把壳侧压力也固定，可能与下降段静压头、自然循环阻力和初始流量连续方程形成过约束。当前写法只固定壳侧焓，壳侧和一次侧压力仍为 `DynamicFreeInitial`。

与 14.17 已证明失败的方案不同，本轮不是：

```modelica
energyDynamics=SteadyStateInitial;
```

它不会要求壳侧达到能量稳态，也不会令 `der(h)=0`。它只规定 `t=0` 的有效焓值；焓导数仍由正常动态换热和能量守恒方程求解，`t>0` 后壳侧仍是完整动态分布参数模型。

14.19 的 SG 内部初始质量连续方程、14.20 的下降段固定初始焓、14.21 的主蒸汽联箱固定初始焓以及 14.22 的联箱初始总质量连续方程均继续保留。

按用户授权，Codex 已直接修改源码并记录。本轮未启动 Dymola。下一步由用户重新加载、执行 `checkModel`，通过后继续运行不超过 `0.1 s` 的极短仿真。

### 14.24 2026-07-27：固定 SG 自然循环的正向初始分支，并按循环倍率闭合初始出口含汽率

用户运行 14.23 版本后，初始化已经成功：

```text
CPU-time for initialization : 0.026 seconds
```

因此本轮错误不再是 `initialization.nonlinear`，而是积分开始后：

```text
Time: 0.01406411190844241
Tag: simulation.nonlinear[12]
Solver cannot take another step because the step size is too small
```

检查该次结果文件发现，两台 SG 的 `SG_naturalCirculation.m_flow` 在 `t=0` 被初始化到了约：

```text
-59882.9 kg/s
```

而设计的正向额定自然循环流量是：

```text
+2293.25 kg/s
```

同一时刻，U 形管壳侧入口/下降段底部压力约为 `29.73 MPa`，汽包及上升段顶部约为 `5.78 MPa`。这不是合理的稳态初值，而是自然循环动量关系的反向数学根。

原因是原来的初始化方程：

```modelica
initial equation
  der(m_flow) = 0;
```

只要求初始动量平衡，并没有指定流动方向。组件中的光滑有符号二次阻力关系允许求解器在初始化非线性系统里搜索正向或反向分支；本次 Newton/homotopy 选中了幅值很大的反向分支。积分开始后，`m_flow` 从约 `-59883 kg/s` 快速向零回摆，导数约为 `1.0×10^6` 至 `3.6×10^6 kg/s2`，导致包含 SG 壳侧热物性和流动关系的 `simulation.nonlinear[12]` 失去可解性。

#### 修改 1：明确选定正向自然循环初值

修改前：

```modelica
parameter SI.MassFlowRate m_flow_start=m_flow_nominal
  "自然循环质量流量初值";

initial equation
  der(m_flow) = 0;
```

修改后：

```modelica
parameter SI.MassFlowRate m_flow_start=m_flow_nominal
  "初始化时固定的正向自然循环质量流量";

initial equation
  m_flow = m_flow_start;
```

这不是在整个仿真期间固定流量。它只在 `t=0` 指定：

```text
m_flow = +2293.25 kg/s
```

从 `t>0` 开始，流量仍由原来的完整动量方程动态计算：

```modelica
dp = hydraulicInertance*der(m_flow) + dp_external;
```

其中 `dp=port_a.p-port_b.p`；下降段和上升段内部的重力静压头仍由相连的流体控制体计算，没有被删除或改写。

因此事故发生后的自然循环增强、衰减和可能反转仍然保留；本次修改只消除初始化阶段正负阻力根的歧义。与原来的 `der(m_flow)=0` 不同，新的初始条件也不再强迫初始流量导数为零，初始压力和温度若存在小偏差，可以通过正常动量动态自行调整。

#### 修改 2：按设计循环倍率计算 U 形管壳侧出口初始含汽率

修改前：

```modelica
parameter Real x_SG_riser_start(min=0, max=1)=0.20
  "SG壳侧出口初始质量含汽率";
```

修改后：

```modelica
parameter Real x_SG_riser_start(min=0, max=1)=
    m_flow_shellSide_total/m_flow_SG_recirc_nominal
  "SG壳侧出口初始质量含汽率；按额定蒸汽流量除以自然循环流量确定，使汽包初始分离蒸汽量与主蒸汽流量闭合";
```

模型数据中的 SG 自然循环倍率为 `2.43`，所以新的初始出口质量含汽率约为：

```text
x_SG_riser_start = 1/2.43 = 0.4115
```

原来的 `0.20` 在约 `2293 kg/s` 循环流量下只能向汽包输送约 `459 kg/s` 蒸汽质量，而单台 SG 的额定主蒸汽流量约为 `944 kg/s`，汽包初始分离蒸汽量与主蒸汽出口不闭合。新的 `0.4115` 使上升段携带的蒸汽质量接近额定主蒸汽流量，减少汽包在仿真开始瞬间为弥补这部分差额而产生的压力、液位和焓冲击。

`h_SG_riser_start` 和 U 形管壳侧的 20 节点初始焓分布仍使用已有关系：

```modelica
h_SG_riser_start =
  h_lsat + x_SG_riser_start*(h_vsat - h_lsat);
```

因此本轮没有增加新的壳侧状态、阻力组件或正则模型，只校正已有状态的初始分支和与循环倍率不一致的初始热力状态。

14.19 至 14.23 的 SG 内部质量连续、下降段初始焓、主蒸汽联箱初始焓和质量连续、U 形管壳侧有效初始焓继续保留。本轮没有启动 Dymola，也没有运行仿真。下一步由用户重新加载模型，先执行 `checkModel`，通过后建议先运行 `0.1 s` 极短仿真；若通过，再逐级增加到 `1 s` 和更长时间。

### 14.25 2026-07-27：将 U 形管壳侧初始质量连续从“两个端口”扩展到全部 20 个控制体

用户运行 14.24 版本后，初始化继续成功：

```text
CPU-time for initialization : 0.025 seconds
```

14.24 对自然循环初始方向的修正也已经生效。结果文件显示两台 SG 在 `t=0` 均为：

```text
SG_naturalCirculation.m_flow = +2293.2478 kg/s
```

不再出现上一轮约 `-59882.9 kg/s` 的反向数学根。但是积分在更早的时刻失败：

```text
Time: 7.235366090395518E-06
Tag: simulation.nonlinear[12]
Solver cannot take another step because the step size is too small
```

#### 根因追溯

14.19 增加的壳侧初始约束只有：

```modelica
U_tube.port_a_shell.m_flow + U_tube.port_b_shell.m_flow = 0;
```

该方程只能保证整个 U 形管壳侧的入口和出口流量在初始时刻相等，不能保证内部 20 个控制体之间的 19 个流动面质量流量相等。

本次 MAT 文件显示，虽然两个端口在 `t=0` 都是正确的 `2293.2478 kg/s`，壳侧内部各流动面却出现：

```text
2293, 29317, -4831, -3987, -3390, ...,
-1246, -1176, -9959, 2408 kg/s
```

这意味着初始化器利用各节点的自由压力，找到了一个“只有两端连续、内部大量蓄积和排空”的数学解。典型后果是：

```text
U_tube.shell.mediums[2].der(p)  = -3.90e7 Pa/s
U_tube.shell.mediums[19].der(p) = -3.70e8 Pa/s
U_tube.shell.mediums[19].der(h) = -5.17e6 J/(kg.s)
```

在约 `7.2 μs` 内：

```text
U_tube.port_a_shell.m_flow : 2293 -> 3580 kg/s
drum.riserPort.m_flow      : 2293 -> approximately 0 kg/s
```

因此汽包入口流量瞬间消失，而壳侧入口继续增加。这会把上升段末端的两相流动、热物性、汽包分离和压力方程一起推入 `simulation.nonlinear[12]` 的强烈不连续区域。报错点虽然在 nonlinear[12]，根因是壳侧分布式质量状态没有获得内部一致的初始流量。

#### 本轮代码修改

修改前：

```modelica
HeatExchangers.GenericDistributed_HX U_tube(
  ...
  energyDynamics={
    Modelica.Fluid.Types.Dynamics.FixedInitial,
    system.energyDynamics,
    system.energyDynamics},
  massDynamics={system.massDynamics,system.massDynamics},
  ...);

initial equation
  downcomer_SG.port_a[1].m_flow +
    downcomer_SG.port_b[1].m_flow = 0;
  U_tube.port_a_shell.m_flow +
    U_tube.port_b_shell.m_flow = 0;
```

修改后：

```modelica
HeatExchangers.GenericDistributed_HX U_tube(
  ...
  energyDynamics={
    Modelica.Fluid.Types.Dynamics.FixedInitial,
    system.energyDynamics,
    system.energyDynamics},
  massDynamics={system.massDynamics,system.massDynamics},
  ...);

initial equation
  downcomer_SG.port_a[1].m_flow +
    downcomer_SG.port_b[1].m_flow = 0;
  for i in 1:20 loop
    U_tube.shell.m_flows[i] =
      U_tube.shell.m_flows[i + 1];
  end for;
```

`U_tube.shell.m_flows[1:21]` 是 20 个壳侧控制体的 21 个边界流量。新增循环逐个施加：

```text
m_flows[1] = m_flows[2]
m_flows[2] = m_flows[3]
...
m_flows[20] = m_flows[21]
```

而 `GenericPipe_MultiTransferSurface` 中每个控制体的质量源项定义为：

```modelica
mbs[i] = m_flows[i] - m_flows[i + 1];
```

所以新方程直接令每个控制体在 `t=0` 满足 `mbs[i]=0`，使入口、19 个内部流动面和出口形成一致的初始质量流量。原来只约束两个外部端口总和的方程已删除，因为 20 个逐段连续方程求和后已经包含同一总质量连续关系；继续保留会形成重复初始化约束。

静态核对时曾考虑使用：

```modelica
massDynamics[1]=SteadyStateInitial;
```

但检查 TRANSFORM 的 `PartialDistributedVolume` 后确认，该选项实现的是：

```modelica
der(mediums.p) = zeros(nV);
```

它不是直接的 `der(ms)=0`，在初始焓导数仍由能量方程计算时，不能严格保证相邻质量流量相等。因此最终源码没有采用该间接方案，而是保留原来的动态质量模型并显式约束各面流量。

本轮没有设置：

```modelica
energyDynamics=SteadyStateInitial;
```

壳侧能量初始化仍是 14.23 的：

```modelica
energyDynamics[1]=FixedInitial;
```

即初始焓固定在有效的饱和液体至 `x≈0.4115` 两相焓分布上，但每个控制体的初始焓导数仍由正常能量守恒和换热方程求解。这与 14.17 已撤销的整套 SG 壳侧能量稳态方案不同。

壳程和一次侧管程的 `massDynamics` 都仍保持 `system.massDynamics`，所以这些压力和质量状态在 `t>0` 后仍为完整动态模型。下降段仍使用原有单控制体初始质量连续方程。14.24 的正向自然循环初值和按循环倍率计算的出口含汽率继续保留。

本轮没有启动 Dymola，也没有运行仿真。下一步由用户重新加载模型并执行 `checkModel`；通过后先运行不超过 `0.1 s` 的极短仿真，重点检查壳侧 `m_flows[1:21]` 是否在 `t=0` 附近保持同一正向数量级。

### 14.26 2026-07-27：14.25 版本400秒事故前稳态复核及下一步单参数校准建议（尚未实施）

用户直接将14.25版本运行到破口设定时刻 `400 s`，本次结果文件完整覆盖 `0～400 s`。取破口动作前 `t=399～399.9 s` 的平台值，与第3节基线对比如下：

| 指标 | 本次约399.9 s | 第3节参考 | 偏差 |
|---|---:|---:|---:|
| 反应堆总功率 | 3403.10 MW | 3415 MW | -0.35% |
| 稳压器顶部压力 | 15.5566 MPa | 15.513 MPa | +0.28% |
| 堆芯入口温度 | 282.323 degC | 280.667 degC | +1.656 K |
| 压力容器混合出口温度 | 321.797 degC | 321.111 degC | +0.686 K |
| 一回路总流量 | 15513.8 kg/s | 15170.15 kg/s | +2.27% |
| 每个等效泵组流量 | 7756.90 kg/s | 7585.07 kg/s | +2.27% |
| 主泵转速 | 1800 rpm | 1800 rpm | 0 |
| 主泵稳态 `qRel` | 1.02265 | 1.000 | +2.27% |
| 泵组主动压升 | 5.6055 bar | 5.84697 bar | -4.13% |
| 泵内被动压降 | 0.52418 bar | 0.50 bar | +4.84% |

注意 `PHS.T_Core_Inlet.y` 和 `PHS.T_Core_Outlet.y` 在结果文件中已经是摄氏度，不能再次减去 `273.15`。

`350～399 s` 内主要量的斜率已经非常小，例如：

```text
Q_total slope       ≈ -0.00645 MW/s
PZR pressure slope  ≈ -8.46 Pa/s
RCP group flow slope≈ -0.0035 kg/(s2)
```

因此上述差值不是“再多运行几十秒就会自动消失”的启动过渡，而是当前水力工作点的新平台。

#### 偏差关联和不应调整的量

当前最主要的独立偏差是一回路总流量高 `2.27%`。它直接解释：

- 两个泵组 `qRel` 同时为 `1.02265`；
- 泵曲线上流量高于额定点后，主动压升从额定锚点 `5.84697 bar` 降到 `5.6055 bar`；
- 二次阻力随流量增加，泵内被动压降从 `0.50 bar` 增至 `0.524 bar`；
- 堆芯质量流量偏高使温升偏小，入口温度相对偏高，而出口温度仍接近目标。

所以不应分别调整 `qRel`、主动泵压升、被动压降和堆芯入口温度。这些不是四个独立误差，而是同一个水力工作点偏高的联动表现。

功率仅低约 `0.35%`，继续满足第3节“约3.41 GW”的已接受基线；按既有决定，不调整 `reactivity_bias`，也不把核动力学改成固定功率。稳压器压力高约 `0.28%`，仍属于第3节已接受的小静差，不建议为此改喷淋、加热器或压力测点。SG自然循环在399.9 s约为 `2283.67 kg/s`，仅比名义值 `2293.25 kg/s` 低约 `0.42%`，也不应通过改SG循环流量来补偿一次侧总流量。

#### 建议的第一步校准

保留：

```modelica
RCP_Coastdown.dp_net_nominal  = 5.34697e5 Pa;
RCP_Coastdown.dp_loss_nominal = 5.0e4 Pa;
RCP_Coastdown.N_nominal       = 1800 rpm;
```

不要直接降低泵的 `dp_net_nominal`。若降低泵额定压升，虽然也能减少总流量，但会破坏第3节已经接受的：

```text
主动压升 = 5.84697 bar
泵内被动压降 = 0.50 bar
```

建议在每个等效泵组出口、分成两根冷管段之前，各增加一个两端口、无状态、有符号二次 `NominalLoss`，表示当前几何模型未覆盖的回路局部压降。初步参数为：

```modelica
parameter SI.PressureDifference
  dp_RCS_loop_calibration_nominal = 4.9e4
  "每个泵组额定流量下的附加回路局部压降";
```

每个阻力组件使用：

```modelica
dp_nominal=dp_RCS_loop_calibration_nominal;
m_flow_nominal=2*data.m_flow_single_nominal;
p_nominal=data.p_nominal;
T_nominal=data.T_core_inlet_nominal;
```

`4.9e4 Pa` 的估算过程为：

```text
当前每组流量       = 7756.90 kg/s
目标每组流量       = 7585.07 kg/s
当前泵组净压升     = 5.08130 bar
按二次阻力折算到目标流量的现有回路需求
                   = 5.08130*(7585.07/7756.90)^2
                   ≈ 4.859 bar
目标额定泵组净压升 = 5.34697 bar
缺少的回路压降     ≈ 0.488 bar
```

因此第一轮采用 `0.49 bar`，不要一次加入更大的阻力。预期效果是：

- 每组流量从约 `7757` 降至约 `7585 kg/s`；
- 总流量接近 `15170 kg/s`；
- `qRel` 回到约1；
- 主动压升回到泵曲线额定锚点约 `5.847 bar`；
- 泵内被动压降回到约 `0.50 bar`；
- 堆芯温升增大约2%，入口温度预计下降约 `0.8～1.0 K`，更接近第3节基线；
- 功率、稳压器压力和SG自然循环参数保持不动。

不建议直接增大现有四个 `SpecifiedResistance res_coldLeg*` 的线性 `R` 来完成这一步。线性阻力在低流量惰转尾段相对于二次阻力偏大，会改变已经通过验证的主泵前12秒惰转响应。额定局部损失应优先使用光滑、有符号的二次 `NominalLoss`。

本节只记录分析和推荐值，尚未修改源码。按“一步一停”的约定，待用户确认后再实施两个对称的无状态回路校准阻力，并在完成后由用户执行 `checkModel` 和新的400秒验证。

### 14.27 2026-07-27：实施左右两组一回路0.49 bar无状态二次校准阻力

用户同意实施14.26建议。本轮只校准事故前一回路水力工作点，不调整核功率、稳压器控制、SG自然循环、主泵额定参数或事故保护时序。

#### 新增数据参数

在公共数据记录的主泵参数附近增加：

```modelica
parameter SI.PressureDifference
  dp_RCS_loop_calibration_nominal=4.9e4
  "每个两泵等效泵组额定流量下的附加一回路局部压降，用于恢复DCD总流量工作点";
```

该值是每个两泵等效泵组总流量约 `7585.07 kg/s` 时的额外压降，不是每根冷管分别叠加0.49 bar。

#### 新增两个完全对称的无状态阻力

右侧泵组：

```modelica
Fluid.FittingsAndResistances.NominalLoss
  RCS_loopCalibrationLoss_right(
  redeclare package Medium = Medium_PHTS,
  from_dp=true,
  dp_nominal=data.dp_RCS_loop_calibration_nominal,
  m_flow_nominal=2*data.m_flow_single_nominal,
  p_nominal=data.p_nominal,
  T_nominal=data.T_core_inlet_nominal)
  "右侧泵组出口的无状态二次回路校准阻力";
```

左侧泵组：

```modelica
Fluid.FittingsAndResistances.NominalLoss
  RCS_loopCalibrationLoss_left(
  redeclare package Medium = Medium_PHTS,
  from_dp=true,
  dp_nominal=data.dp_RCS_loop_calibration_nominal,
  m_flow_nominal=2*data.m_flow_single_nominal,
  p_nominal=data.p_nominal,
  T_nominal=data.T_core_inlet_nominal)
  "左侧泵组出口的无状态二次回路校准阻力";
```

`NominalLoss` 继承 `PartialResistance`，没有独立介质容积，也没有质量、能量、压力或焓状态。其正向关系是按额定密度修正的二次压降；`regRoot_cinterp` 使零流量和反向流附近保持光滑，因此允许事故后的惰转、低流量和可能反向流动。

#### 连接修改

右侧修改前：

```modelica
connect(RCP_pump.port_b, res_coldLegBroken.port_a);
connect(RCP_pump.port_b, res_coldLegIntact.port_a);
```

右侧修改后：

```modelica
connect(RCP_pump.port_b,
  RCS_loopCalibrationLoss_right.port_a);
connect(RCS_loopCalibrationLoss_right.port_b,
  res_coldLegBroken.port_a);
connect(RCS_loopCalibrationLoss_right.port_b,
  res_coldLegIntact.port_a);
```

左侧修改前：

```modelica
connect(RCP_pump1.port_b, res_coldLegIntact1.port_b);
connect(RCP_pump1.port_b, res_coldLegIntact2.port_b);
```

左侧修改后：

```modelica
connect(RCP_pump1.port_b,
  RCS_loopCalibrationLoss_left.port_a);
connect(RCS_loopCalibrationLoss_left.port_b,
  res_coldLegIntact1.port_b);
connect(RCS_loopCalibrationLoss_left.port_b,
  res_coldLegIntact2.port_b);
```

因此最终拓扑是：

```text
SG一次侧出口
  -> 两泵等效RCP组
  -> 新增0.49 bar额定无状态二次校准阻力
  -> 两根并联冷管分支
  -> 压力容器入口
```

每个泵组只经过一个0.49 bar组件，随后才分为两根冷管，不会因为两根支路而将压降相加或减半。左右组件参数和结构完全对称。

#### 明确保留不变的内容

以下主泵参数未修改：

```modelica
dp_net_nominal=5.34697e5;
dp_loss_nominal=5e4;
N_nominal=1800;
m_flow_single_nominal=data.m_flow_single_nominal;
```

四个原有 `res_coldLegBroken/res_coldLegIntact/res_coldLegIntact1/res_coldLegIntact2` 仍只是极小的支路流量平衡阻力，没有用线性阻力承担0.49 bar校准。14.25的SG壳侧20段初始质量连续、14.24的正向自然循环初值和出口含汽率修正均未改动。

本轮只做源码静态检查：

- 左右校准阻力各声明一次；
- 每个阻力入口只接对应泵组出口；
- 每个阻力出口分别连接本组两根冷管支路；
- 原来绕过校准阻力的四条泵出口直连均已删除；
- 未启动Dymola，未运行 `checkModel` 或仿真。

下一步由用户重新加载模型并执行 `checkModel`。通过后可直接运行到400 s，取 `399～399.9 s` 复核：

```text
PHS.RCP_pump.RCP_m_flow
PHS.RCP_pump1.RCP_m_flow
PHS.RCP_pump.RCP_qRel
PHS.RCP_pump.RCP_dp_active
PHS.RCP_pump.RCP_dp_loss
PHS.RCS_pressurizer.y
PHS.T_Core_Inlet.y
PHS.T_Core_Outlet.y
PHS.coreSubchannel.kinetics.Q_total
PHS.RCS_loopCalibrationLoss_right.dp
PHS.RCS_loopCalibrationLoss_left.dp
```

若总流量仍有小偏差，下一轮只根据实测工作点微调 `dp_RCS_loop_calibration_nominal`，不同时修改其他控制参数。

### 14.28 2026-07-27：468.587 s 失败的根因追踪及事故后等效蒸汽排放/PORV通道

用户用14.27版本运行1000 s，积分在

```text
Time = 468.5866740708689 s
Tag  = simulation.nonlinear[14]
```

处因步长过小终止。事故前稳态数值已基本可接受。本轮没有把日志中早期被
Newton迭代拒绝的IF97试探状态当成最终根因，而是联合检查了：

- 完整Dymola日志；
- `PumpCorrec_SBLOCA_2inch_600.mat` 中400～468.587 s的接受步结果；
- 生成代码中 `simulation.nonlinear[14]` 的未知量组成；
- 两台SG的20段壳侧流量、含汽率、空泡率、压力、焓、换热量及汽包流量；
- 停堆、S信号、主泵惰转、给水隔离、CMT、ADS、汽轮机截止及MSSV时序。

#### 14.28.1 最终非线性系统的位置不是完整根因

`simulation.nonlinear[14]` 的未知量集中在两台SG的：

```text
U_tube.shell.mediums[20].der(h)
U_tube.port_b_shell.m_flow
drum.medium_liquid.der(p)
drum.medium_liquid.der(h)
drum.medium_vapor.der(h)
SG_drum_level.der(...)
```

因此最后失败的位置确实是两台SG对称的“U形管壳侧第20段出口—汽包”耦合，
但结果文件中最后一个接受状态仍是有效物性状态：

```text
主蒸汽母管压力          约 8.1215 MPa
壳侧第20段压力          约 8.141  MPa
壳侧第20段焓            约 1.884  MJ/kg
壳侧第20段绝对含汽率    约 0.391
```

所以不能把问题概括为“第20段IF97越界”，也不应在第20段夹住压力、焓或温度。

#### 14.28.2 完整触发链

本次2 inch结果中的关键实际时刻为：

```text
破口开始                400.0000 s
反应堆停堆              459.5459 s
等效汽轮机截止完成      约 465.5459 s
S信号                   467.1000 s
给水开始隔离            应为 469.1000 s
RCP开始惰转             应为 474.4000 s
积分失败                468.5867 s
```

失败发生在给水隔离和主泵惰转之前。此时CMT、ADS-1、ADS-4均未开启，RCP仍为
1800 rpm，因此这些系统不是468.587 s失败的触发源。

停堆后原模型只关闭等效汽轮机抽汽，没有提供汽轮机甩负荷后的蒸汽排放/PORV
负荷。两台SG共用MSSV虽然保留，但其设定值为8.515 MPa；在母管达到该压力以前，
二次侧几乎没有蒸汽出口。接受步数据清楚显示：

| 时刻 | 每台SG蒸汽排出 | 每台SG给水 | 每台SG一次侧传热 | 母管压力 |
|---:|---:|---:|---:|---:|
| 459.5 s | 约945 kg/s | 约948 kg/s | 约1712 MW | 约5.89 MPa |
| 464.0 s | 约167 kg/s | 约959 kg/s | 约1044 MW | 约6.76 MPa |
| 466.0 s | 约19.7 kg/s | 约970 kg/s | 约742 MW | 约7.61 MPa |
| 468.587 s | 约11.1 kg/s | 约984 kg/s | 约434 MW | 约8.12 MPa |

即每台SG在失败前同时处于：

```text
约984 kg/s给水继续进入
+ 约434 MW热量继续进入
+ 只有约11 kg/s蒸汽离开
```

这种质量和能量出口缺失使壳侧两相区被快速压缩。壳侧入口流量在最后仍约
1906 kg/s，而进入汽包的壳侧出口流量已降至约255 kg/s，约1650 kg/s的差额
在20个分布容积中形成快速质量积累。液相前沿从入口向出口推进：

```text
459.5 s：第5～20段为两相区
464.0 s：第8～20段为两相区
467.1 s：第11～20段为两相区
468.6 s：第12～20段为两相区
```

因此第20段/汽包非线性系统只是最终承受这股压缩波的求解分区。更上游的结构
根因是“汽轮机负荷已切除，但事故后SG二次侧没有与之接替的受控蒸汽/热量出口”。

现有 `Alphas_TwoPhase_3Region` 已用 `spliceTanh` 平滑液相、两相和汽相换热区，
本轮没有重新引入已撤销的SG壳侧物性正则模型，也没有修改壳侧换热关联式。

#### 14.28.3 本轮代码修改

本轮在 `Examples.AP1000_SBLOCA_Top` 的外部主蒸汽负荷边界增加一个无独立流体
状态的压力控制等效蒸汽排放/PORV通道。它与原汽轮机抽汽指令合并后仍通过同一个
顶层 `MassFlowSource_h` 抽出蒸汽，不给SG、母管或阀门增加新的介质容积。

新增参数：

```modelica
parameter Boolean use_SG_steamDump=true
  "停堆甩负荷后启用主蒸汽母管压力控制的等效蒸汽排放/PORV通道";
parameter SI.Pressure p_SG_steamDump_set=6.0e6
  "等效蒸汽排放开始调节的主蒸汽母管压力";
parameter SI.PressureDifference dp_SG_steamDump_full=4.0e5
  "等效蒸汽排放由全关到全开的压力调节带";
parameter Real SG_steamDump_capacity_frac(min=0, max=1)=0.40
  "等效蒸汽排放最大流量占事故前两台SG总蒸汽流量的比例";
```

压力开度先归一化到0～1，再使用端点斜率为零的三次S形函数：

```modelica
Real SG_steamDump_pressureProgress(min=0, max=1)=
  noEvent(min(1, max(0,
    (PHS.mainSteamHeader.medium.p - p_SG_steamDump_set)/
    dp_SG_steamDump_full)));

Real SG_steamDump_opening(min=0, max=1)=
  if use_SG_steamDump and PHS.CS.tripSignal then
    SG_steamDump_pressureProgress*SG_steamDump_pressureProgress*
    (3 - 2*SG_steamDump_pressureProgress)
  else 0;
```

这意味着：

- 停堆前无论母管压力如何，等效蒸汽排放均关闭；
- 停堆后在6.0 MPa开始连续开启；
- 6.4 MPa达到全开；
- `noEvent` 和S形曲线避免在调压带边界引入新的离散状态事件；
- 不直接夹紧母管压力，压力仍由完整质量/能量方程动态求解。

最大排放流量为事故前两台SG总蒸汽流量的40%，约为：

```text
0.40 × 1886.19 ≈ 754.5 kg/s
```

40%不是针对468.587 s随意调求解器的数值。在原失败轨迹的466～468.6 s，
两台SG总传热约为0.87～1.48 GW；按当时蒸汽与给水约1.81～1.86 MJ/kg的焓差，
需要约470～820 kg/s的二次侧排出量。原汽轮机边界在这段时间仍保留约
20～40 kg/s，40%等效排放与残余汽轮机流量合计覆盖这一量级，同时仍小于
事故前全负荷1886 kg/s。

修改前主蒸汽边界只有汽轮机截止阀指令：

```modelica
Modelica.Blocks.Sources.RealExpression turbineSteamDemand(
  y=-PHS.data.m_flow_shellSide_plant_total*
    PHS.CS.MSIV_opening_cmd.y);
```

修改后将汽轮机负荷和等效排放分别计算，并限制总抽汽不超过事故前全负荷：

```modelica
SI.MassFlowRate m_turbineSteamDemand_cmd=
  PHS.data.m_flow_shellSide_plant_total*
  PHS.CS.MSIV_opening_cmd.y;

SI.MassFlowRate m_SG_steamDumpDemand_cmd=
  PHS.data.m_flow_shellSide_plant_total*
  SG_steamDump_capacity_frac*SG_steamDump_opening;

SI.MassFlowRate m_mainSteamDemand_cmd=
  min(PHS.data.m_flow_shellSide_plant_total,
    m_turbineSteamDemand_cmd + m_SG_steamDumpDemand_cmd);

Modelica.Blocks.Sources.RealExpression turbineSteamDemand(
  y=-m_mainSteamDemand_cmd);
```

#### 14.28.4 明确保留不变的内容

本轮没有修改：

- 两台SG的20段几何、动态质量/能量方程及自然循环单流量状态；
- SG壳侧 `Alphas_TwoPhase_3Region` 换热模型；
- 已撤销的SG壳侧正则模型，没有重新加入；
- MSSV的8.515 MPa设定值、开启带宽和阀模型；
- 停堆时刻、S信号定值、RCP惰转时序、给水隔离时序；
- CMT、ACC、ADS、IRWST逻辑；
- 破口HF-RBF模型；
- 14.27新增的一回路0.49 bar左右对称校准阻力。

本轮没有启动Dymola，也没有运行仿真。只完成了源码级结构核对；下一步由用户：

1. 重新加载包并执行 `checkModel`；
2. 若通过，先运行到500 s，而不是立即运行1000 s；
3. 重点绘制：

```text
SG_steamDump_opening
m_turbineSteamDemand_cmd
m_SG_steamDumpDemand_cmd
m_mainSteamDemand_cmd
PHS.mainSteamHeader.medium.p
PHS.steamGenerator.steamPort.m_flow
PHS.steamGenerator1.steamPort.m_flow
PHS.steamGenerator.feedwaterPort.m_flow
PHS.steamGenerator.U_tube.port_a_shell.m_flow
PHS.steamGenerator.U_tube.port_b_shell.m_flow
PHS.steamGenerator1.U_tube.port_a_shell.m_flow
PHS.steamGenerator1.U_tube.port_b_shell.m_flow
PHS.MSSV_Valve.port_a.m_flow
```

第一判断标准不是“能否越过468.587 s”本身，而是459.5 s以后母管压力是否在
约6.0～6.4 MPa调节区内受控、壳侧入口与出口流量差是否不再扩大到约
1650 kg/s、两相区是否不再以原速度被压缩到第20段/汽包耦合处。若仍失败，
应先读取新的最终非线性系统和上述质量/能量链，不能直接继续修改SG第20段。

### 14.29 2026-07-27：论文时序澄清及2000 s长时积分取舍

用户确认论文中的原始动作顺序就是：

```text
停堆后汽轮机截止阀在6 s内关闭
S信号出现后主给水隔离阀才关闭
```

因此14.28增加的 `use_SG_steamDump` 不是论文规定的保护系统，也不应解释为
论文时序有误。当前源代码仍完整保留上述汽轮机截止和S后给水隔离逻辑。

该可选通道的定位改为：当前系统级简化模型为了完成2000 s长时积分而采用的
连续二次侧压力释放边界。它补偿了当前模型没有显式建模的甩负荷吸收能力，
避免两台SG在汽轮机负荷消失、给水尚未隔离的窗口内形成过强的分布两相压缩波。

当前用户的优先目标是尽快完成2000 s事故计算，对论文逐项严格复现不是第一
优先级，因此保留：

```modelica
use_SG_steamDump=true;
```

作为默认长时积分配置。若以后需要严格比较论文的原始二次侧边界，只需在顶层
修改中设置：

```modelica
use_SG_steamDump=false;
```

即可完全关闭该辅助通道，不需要删除代码，也不会改变原来的汽轮机截止、S信号、
主给水隔离和MSSV逻辑。

源代码参数和开度变量的说明文字已经同步改成“长时积分的系统级数值简化”，
明确注明它不是论文保护时序的一部分。本轮未改变任何方程、定值或默认开关，
仅澄清建模用途；未启动Dymola。

### 14.30 2026-07-27：撤销等效蒸汽排放，并解除SG壳侧末段与汽包的状态直连

14.28的等效蒸汽排放版本由用户重新运行后，在：

```text
Time = 492.0346916950212 s
Tag  = simulation.nonlinear[14]
```

再次失败。它只把失败时刻从468.587 s推迟到492.035 s，并没有消除同一个SG
出口/汽包非线性系统。同时它显著增加了二次侧事故后排热，使一回路压力偏离
论文2 inch参考：

```text
t = 492.03 s
模型稳压器压力 约 7.01 MPa
论文参考压力   约10.49 MPa
偏差           约-3.48 MPa
```

因此14.28～14.29的辅助蒸汽排放方案已被结果证伪。本轮已从源代码完整撤销：

```text
use_SG_steamDump
p_SG_steamDump_set
dp_SG_steamDump_full
SG_steamDump_capacity_frac
SG_steamDump_pressureProgress
SG_steamDump_opening
m_turbineSteamDemand_cmd
m_SG_steamDumpDemand_cmd
m_mainSteamDemand_cmd
```

顶层抽汽边界恢复为论文时序对应的原始关系：

```modelica
Modelica.Blocks.Sources.RealExpression turbineSteamDemand(
  y=-PHS.data.m_flow_shellSide_plant_total*
    PHS.CS.MSIV_opening_cmd.y)
  "不建模汽轮机时的等效负荷抽汽；负号表示从SG主蒸汽联箱抽出";
```

因此事故前稳态、6 s汽轮机截止、S信号后给水隔离、MSSV和一回路降压响应均不再
受到14.28辅助排放影响。

#### 两次失败对照得到的新根因

两次最终失败条件有很大差别：

| 工况 | 失败时刻 | SG母管压力 | SG1壳侧出口流量 | SG1末段含汽率 |
|---|---:|---:|---:|---:|
| 无辅助排放 | 468.587 s | 约8.12 MPa | 约255 kg/s | 约0.391 |
| 有辅助排放 | 492.035 s | 约6.08 MPa | 约1077 kg/s | 约0.063 |

第二次另一台SG的壳侧出口约741 kg/s、末段含汽率约0.033。两次压力、流量、
含汽率及热量边界均明显不同，但Dymola最终失败的非线性系统编号和10个未知量
完全相同，仍包含：

```text
两台 U_tube.shell.mediums[20].der(h)
U_tube.port_b_shell.m_flow
两台汽包液相/汽相焓导数
汽包压力导数
两台汽包液位导数
```

这证明高压或某个特定出口流量不是失败的必要条件。两次都存在的结构条件是：

```modelica
exposeState_b_shell=true;
connect(drum.riserPort, U_tube.port_b_shell);
```

即U形管壳侧第20个分布容积的压力/焓状态直接暴露在出口，又直接连接到本身具有
液相压力、液相焓、汽相焓和液位状态的 `BoilerDrum`。这使两个储能组件在连接点
直接共享热力学状态，并将末段质量/能量导数、出口流量和汽包导数组成同一个
强耦合高阶DAE。

`TRANSFORM.Fluid.Pipes.GenericPipe_MultiTransferSurface` 的模型结构说明明确指出：
把暴露热力学状态的分布管段直接连接到另一个带储能状态的组件，可能形成
high-index DAE；非暴露端口会在末控制体与相连组件之间设置一个半段动量平衡，
用代数端口压力/流量隔开两个储能状态。

#### 本轮结构修改

修改前：

```modelica
HeatExchangers.GenericDistributed_HX U_tube(
  ...
  exposeState_b_shell=true,
  exposeState_b_tube=true,
  ...);
```

修改后：

```modelica
HeatExchangers.GenericDistributed_HX U_tube(
  ...
  exposeState_b_shell=false,
  exposeState_b_tube=true,
  ...);
```

该设置也是 `GenericDistributed_HX` 对壳侧出口的库默认值。其含义不是删除第20段：

- 20个壳侧质量和能量控制体全部保留；
- 第20段压力、焓、密度和相态仍正常动态计算；
- 汽包液相、汽相和液位状态全部保留；
- 在第20段与汽包上升段端口之间增加已有流动模型的半段动量关系；
- `port_b_shell.m_flow` 由这段动量关系确定，不再由两个储能状态直接共享压力
  而进入同一高阶导数系统；
- 没有增加新的流体容积或人工储能状态；
- 原有 `port_b_shell(m_flow(start=...))` 正向流量初猜仍有效；
- 原有20段初始化质量流量连续方程仍适用于 `m_flows[1:21]`。

只修改壳侧出口。一次侧的 `exposeState_b_tube=true` 没有改变，因为两次最终
失败系统均不包含一次侧末段/出口未知量。

#### 保留不变

本轮没有修改：

- 论文的6 s汽轮机截止和S信号后给水隔离时序；
- 主蒸汽母管容积、MSSV或外部抽汽量；
- SG换热、几何、20段离散数和自然循环方程；
- 一回路、破口、CMT、ACC、ADS、IRWST和RCP方程；
- 事故前稳态校准参数。

本轮未启动Dymola。下一步由用户重新加载模型并执行 `checkModel`。通过后建议
直接运行目标2000 s；若仍失败，必须先查看新的最终 `simulation.nonlinear[*]`
未知量。如果修改生效，原来同时含“第20段焓导数+汽包导数+出口流量”的
`simulation.nonlinear[14]` 应消失或至少改变组成，不能只看新的系统编号数字。

### 14.31 2026-07-27：489 s长时间停滞不是原SG系统复发；统一解除SG入口及四根冷管出口状态直连

用户重新翻译14.30版本后运行，积分在约489 s附近长时间停滞。读取本次新生成的
`dsmodel.c` 后确认14.30修改已经生效：

原来10未知量的SG出口/汽包系统：

```text
两台 U_tube.shell.mediums[20].der(h)
U_tube.port_b_shell.m_flow
两台汽包液相/汽相焓导数
汽包压力和液位导数
```

已经从生成代码中消失。新的SG相关系统被拆成：

```text
simulation.nonlinear[10]
  只包含两台汽包的液相焓、汽相焓、压力和液位导数

simulation.nonlinear[11]
  SG2 downcomer + U_tube.shell.mediums[1] 导数

simulation.nonlinear[12]
  SG1 downcomer + U_tube.shell.mediums[1] 导数
```

原来的系统编号 `simulation.nonlinear[14]` 现在已经变成右侧RCP出口与冷管阻力
端口压力的2未知量系统，和旧的SG `nonlinear[14]` 没有任何关系。因此不能仅凭
时间仍在480～490 s区间就判断SG出口修正无效。

本次日志最后连续出现的非法Newton试探状态已经转移到：

```text
PHS.coldleg1.mediums[1]
PHS.coldleg.mediums[2]
PHS.pressurizer.drum2Phase
```

其中在约487.624 s的最后一条明确记录为：

```text
PHS.coldleg.mediums[2]:
p = 7.46943 MPa
h = -1.8514 MJ/kg
```

这是被求解器拒绝的试探焓，不是接受步物理状态，但它表明RCP在S+7.3 s开始惰转
以后，新的刚性集中在四根冷管末段及其汇流节点。新生成代码也对应出现：

```text
simulation.nonlinear[2]
  coldleg1.mediums[2].der(p/h)
  coldleg2.mediums[2].der(h)

simulation.nonlinear[5]
  coldleg.mediums[2].der(p/h)
  coldlegBroken.mediums[2].der(h)
```

四根冷管原来均设置：

```modelica
exposeState_b=true;
```

而每一对冷管出口又直接连接到无内部状态的 `MultiPort` 汇流节点。这样两个独立
末控制体的压力状态在汇流点被直接相等约束；当RCP惰转、分支流量快速变化或接近
换向时，两个末段的压力/焓导数被并入同一个强耦合系统。这与14.30发现的SG
“分布末段状态直接接动态汽包”属于同一类端口结构问题。

#### 本轮统一结构修改

不再逐个冷管试错，一次将四根冷管：

```text
coldleg
coldlegBroken
coldleg1
coldleg2
```

全部由：

```modelica
exposeState_b=true;
```

改为：

```modelica
exposeState_b=false;
```

每根冷管仍保留：

- 原来的2个质量/能量控制体；
- 原来的总几何体积、长度、直径和换热设置；
- 原来的两相流阻模型和名义黏度；
- 原来的泵后校准阻力、破口三通和压力容器汇流连接；
- 原来的流量初值和事故后流向变化能力。

区别仅在冷管第2段与汇流三通之间恢复管道模型自带的半段动量关系，使汇流节点
压力成为代数端口压力，不再强迫两根冷管末控制体共享同一个动态压力状态。

同时将SG壳侧入口显式设置为：

```modelica
exposeState_a_shell=false;
exposeState_b_shell=false;
```

14.30只解除了第20段与汽包的状态直连；本轮把第1段与动态下降段的状态直连也
按同一规则解除。SG仍保留20段壳侧、自然循环单流量状态、下降段和汽包；入口、
出口各增加已有流动模型的一段半长度动量关系，完整壳侧长度和静压头仍由
`GenericPipe_MultiTransferSurface` 的非暴露端口结构分配，不是额外添加阻力或
删除自然循环。

#### 明确保留和运行状态

- 14.28辅助蒸汽排放保持完全撤销；
- 论文6 s汽轮机截止及S后给水隔离保持不变；
- 没有减少SG的20段数，也没有修改换热关联式；
- 没有修改RCP惰转曲线、冷管几何、破口模型或稳压器方程；
- 本轮没有启动、停止或杀死用户的Dymola/dymosim进程。

核对时用户当前旧可执行文件对应的 `dymosim` PID为19084；该进程仍使用修改前
已经翻译好的方程，继续等待不会加载本轮源码。用户可在Dymola中取消当前仿真，
重新加载并执行 `checkModel`，通过后重新翻译运行2000 s。

下一次判断必须比较“最终非线性系统的未知量名称”，不能只比较卡住时刻。若本轮
结构生效，旧的冷管 `simulation.nonlinear[2]/[5]` 应消失或改变组成；如果新的
瓶颈转移到其他组件，再决定是否需要真正的SG整体降阶，而不是回退到已经消除的
SG出口/汽包系统。

### 14.32 2026-07-27：撤销冷管非暴露出口，改为四根冷管质量/能量稳态降阶

14.31版本在初始化后仅运行到：

```text
T = 9.016785758038731e-05 s
Tag = simulation.nonlinear[6]
```

即因步长过小终止。首个明确非法试探状态在：

```text
PHS.coldlegBroken.port_b.p = 15.5119 MPa
PHS.coldBreak_Junction.port_a.h_outflow = -0.716599 MJ/kg
```

14.31把 `coldlegBroken.exposeState_b` 改成 `false` 后，管道最后半段动量模型
必须用破口多端口节点提供的反向 `inStream(h_outflow)` 计算边界密度。在 `t≈0`
流向和流股焓尚未稳定时，该无状态多端口节点不能为这条反向边界提供可靠初猜，
Newton首先把焓试探到IF97有效域之外。其他三根冷管采用同一结构，也存在相同
风险。

因此14.31的四项冷管端口修改被结果立即证伪并已全部撤销：

```modelica
coldleg.exposeState_b=true;
coldlegBroken.exposeState_b=true;
coldleg1.exposeState_b=true;
coldleg2.exposeState_b=true;
```

SG壳侧入口/出口的：

```modelica
exposeState_a_shell=false;
exposeState_b_shell=false;
```

继续保留，因为SG两端连接的是有定义热力学状态的下降段和汽包，不是破口
`MultiPort`；14.30以后原SG出口/汽包10未知量系统已经确认消失。

#### 不再移动冷管端口状态，直接删除冷管动态库存

为避免继续在同一套端口结构上打补丁，并以完成2000 s工况为优先目标，本轮对
四根冷管执行真正的系统级降阶。每根冷管新增：

```modelica
energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,
massDynamics=Modelica.Fluid.Types.Dynamics.SteadyState,
```

适用于：

```text
coldleg
coldlegBroken
coldleg1
coldleg2
```

修改前，每根 `nV=2` 冷管保存两个控制体的质量和内能：

```modelica
der(ms[i]) = mbs[i];
der(Us[i]) = Ubs[i];
```

修改后仍保留两个空间段和流阻几何，但质量、能量采用：

```modelica
0 = mbs[i];
0 = Ubs[i];
```

因此四根冷管不再保存8个分布控制体的动态压力/焓库存；每一段要求瞬时质量和
能量流连续。冷管在当前模型中没有启用外部换热，所以稳态能量关系主要表示绝热
焓传递，不会人为增加或移除二次侧排热。

继续保留：

- 每根冷管的长度、直径、两段空间离散和两相流阻计算；
- 泵后0.49 bar校准阻力及各支路原有小阻力；
- 破口冷管与 `coldBreak_Junction`、HF-RBF破口的连接；
- 两侧冷管到压力容器下降段的汇流拓扑；
- 冷管流量、压力、焓及反向流能力；
- RCS其他容积中的动态质量和能量库存。

这是有意的降阶取舍：冷管自身的有限流体库存不再参与事故瞬态，因此不能用该
版本研究冷管局部压力波传播；但对当前2 inch、2000 s系统级事故目标，主要关注
的是整体RCS压力、破口流量、安注、堆芯和SG响应，删除四根短冷管的重复动态库存
可以显著降低RCP惰转阶段的刚性和计算量。

本轮未启动Dymola。下一步应先执行 `checkModel`；若通过，新的生成代码中不应再
出现包含 `coldleg*.mediums[1/2].der(p/h)` 的动态非线性系统。然后运行2000 s，
并核对事故前400 s稳态与破口后三条主要曲线是否仍在可接受范围：

```text
p_pzr_MPa.y
p_hotLeg_right
m_break
```

### 14.33 2026-07-27：因破口瞬态保真要求，完整撤销14.32冷管稳态化

用户指出本模型研究对象是破口瞬态事故，不能在未理解影响和未完成守恒验证前
删除冷管动态。该质疑成立。

14.32没有修改TRANSFORM库文件，只在四个冷管实例上临时设置了：

```modelica
massDynamics=Modelica.Fluid.Types.Dynamics.SteadyState;
energyDynamics=Modelica.Fluid.Types.Dynamics.SteadyState;
```

库仍使用同一套质量和能量守恒方程；上述实例参数只是从：

```modelica
der(ms[i]) = mbs[i];
der(Us[i]) = Ubs[i];
```

切换为：

```modelica
0 = mbs[i];
0 = Ubs[i];
```

后一种形式仍满足瞬时质量/能量流守恒，但删除了冷管内部的质量压缩和能量库存，
也删除了局部传播延迟。由于 `coldlegBroken` 紧邻破口三通，这会直接影响：

- 破口入口的局部压力和焓；
- HF-RBF临界流量输入及瞬时破口流量；
- RCP惰转后的完整/破损冷管流量重分配；
- RCS总库存和降压速率；
- 低压停堆、S信号以及CMT/ACC/ADS时刻；
- 与论文2 inch压力参考曲线的比较。

这些量正是当前事故分析的核心，因此不能仅为了越过489 s就把冷管改成无动态。
14.32新增的八行 `massDynamics/energyDynamics=SteadyState` 已从四根冷管全部删除，
四根冷管恢复继承系统的动态质量和能量守恒。

14.31的四项：

```modelica
exposeState_b=false;
```

也保持撤销，四根冷管出口恢复：

```modelica
exposeState_b=true;
```

此外，14.31同时增加但尚未独立验证的：

```modelica
exposeState_a_shell=false;
```

也恢复为：

```modelica
exposeState_a_shell=true;
```

因此当前源码回到已知能够运行到约489 s的结构基线，只保留14.30已经验证会消除
原10未知量SG出口/汽包系统的：

```modelica
exposeState_b_shell=false;
```

后续若需要降阶，必须遵守：

1. 保留每条物理支路的总流体容积；
2. 保留动态质量和能量守恒；
3. 可以把2个或20个动态控制体合并成更少的动态控制体；
4. 合并前后校核总库存、总内能、额定压降和热交换面积；
5. 不再采用把破口冷管改成完全稳态或无库存的方案。

本轮没有启动Dymola，没有修改 `Fluid/`、`Media/` 或其他TRANSFORM库文件。

### 14.34 2026-07-27：当前有效RCP诊断版与初始化修复

- 原完整泵类 `RCP_Coastdown` 保留且未改；当前左右实例改用
  `RCP_PrescribedCoastdownFlow`，直接规定流量以断开泵特性与闭合一回路的隐式反馈。
- 论文数字化参考仅覆盖惰转后 `0～12.0019 s`，末点 `qRel=0.32670`；
  表格之后的水平线只是 `HoldLastPoint`，不是长期厂家数据。
- 当前规定流量先跟随
  `1/(1 + (tau/6.2)^1.136)`，随后在原曲线 `0.16～0.14` 范围内
  C1连续转入 `qRel_min=0.15` 平台。按最近惰转时刻约474.4 s，平台约在
  501.1～505.0 s建立，因此平台本身不会改变489 s。
- 15%是2000 s稳健诊断用的等效残余循环，不是计算得到的一回路自然循环。
  当前一次侧U形管没有分别表示上升/下降腿静压头；一回路自然循环仍需以后用
  “无破口、撤去主动泵压头、保留衰变热和SG排热”的独立模型验证。
- 首次启动的负压IF97错误已通过补充泵两端额定压力、焓、流量初值消除；第二次
  运行仍在 `t≈9.84e-5 s` 卡在堆芯末段/压力容器旁路的3未知量系统。
- 核对确认额定总流量与“堆芯+旁路”初始流量严格相等，根因不是流量数值填错，
  而是无库存理想源把总流量瞬时刚性施加给两个动态并联支路。
- 新规定流量泵现改为“理想流量源 + 动态出口缓冲容积”。每个两泵组恢复
  `2*V_single=0.2 m3`，全厂共0.4 m3泵内等效库存；流量源到缓冲容积的流量
  仍严格跟随惰转指令，但缓冲容积到下游回路的瞬时流量可短暂不同。
- 新增诊断量：`RCP_m_flow_out` 为下游实际流量，`RCP_inventoryRate` 为缓冲
  容积净质量流入率。稳定后前者应接近规定的 `RCP_m_flow`，后者应接近零。
- 冷热管、SG、堆芯、下降段、破口和安全系统方程未修改；本轮未启动Dymola。

下一步由用户重新加载并执行 `checkModel`，随后短时运行。若仍在启动阶段失败，
先读取新的 `simulation.nonlinear[*]` 组成，不处理489 s尾段。

---

## 15. 2026-08-06 结构奇异性根因定位（Claude Code）

### 15.1 结论
模型当前**无法翻译**（不是"求解器卡住"），Dymola 报 `structurally singular`。
这与 8/4 之前"跑到 420 s 失败"是两个不同性质的问题，中间模型被改动过
（`AP1000_SBLOCA_LetfAndRight_PumpCorrect.mo` 时间戳 8/5 14:46，在 initial
commit 之前）。**8/4 的 420 s 失败日志已不代表当前模型状态**，不要再据此调参。

### 15.2 已修复：coldBreak_Junction 接线超定
Dymola 逐字点名（`check_translate_baseline.log:266-283`）：
```
Part of the problem for Real elements is overdetermined.
There are 2 scalar equations too many in the set:
  PHS.coldBreak_Junction.ports_b[2].p = PHS.breakmodel.port_b.p;
  PHS.coldBreak_Junction.ports_b[4].p = PHS.breakmodel.port_b.p;
  PHS.coldBreak_Junction.ports_b[5].p = PHS.breakmodel.port_b.p;
```
原接线有三处错误：`breakmodel.port_b` 被同时接到 `ports_b[2]/[4]/[5]`；
`port_a` 直接接到 `ports_b[3]`（节点自接自己）；`nPorts_b=5` 但只需 2 个。
`MultiPort.mo:29-35` 的断言明确禁止一个 ports_b 接多个组件，而这里是反向
违规（一个组件接多个 ports_b），断言拦不住，但 `ports_b.p = fill(port_a.p,
nPorts_b)` 强制三个端口等压 + 流量分配方程 → 并联零阻力路径流量不唯一。

已改为 `nPorts_b=2`，`ports_b[1]`→coldLegMerge，`ports_b[2]`→breakmodel，
删除 3 条冗余 connect。超定部分消除。

### 15.3 未解决：仍有 3 个方程欠定
同一份日志下半段（`:284` 起）：
```
Part of the problem for Real elements is underdetermined.
3 scalar Real equations are missing.
Indeterminate variables declared as inputs:
  PHS.ACC_Valve.opening / ACC_Valve1.opening
  PHS.actuatorBus.*（ACC/ADS4/ADS123/CMT_INJ/IRWST/PRHR/PZR_spray/...）
```
同时有警告：`Some connectors are not connected from the outside:
PHS.actuatorBus / PHS.sensorBus`，以及
```
There are no unknowns that can be solved from the equations:
  PHS.ED.actuatorBus.FWpump_m_flow = PHS.CS.actuatorBus.FWpump_m_flow;
  PHS.actuatorBus.FWpump_m_flow    = PHS.CS.actuatorBus.FWpump_m_flow;
```
指向控制总线：`PHS` 自身的 `actuatorBus/sensorBus` 对外悬空，而内部
`ED` 与 `CS` 又各自连了一份同名信号，形成"同一信号被两处驱动 + 外层无驱动"。
下一步应查 `AP1000_SBLOCA` 类内 actuatorBus/sensorBus 的连接结构，
而非继续调整流体侧状态/初值。

### 15.4 复现路线（已按论文修正顺序）
论文基准见 `AP1000_SBLOCA_XiaoLing_Benchmark_CN.md`（表 4.2 全序列）。
关键认知修正：**2inch 最慢（IRWST 4878 s），6inch 最快（1982 s）**，
历史脚本一律 `stopTime=600`，连 2inch 的 ACC（635 s）都到不了。
故顺序为 6inch → 4inch → 2inch，而非按尺寸从小到大。

已建三个专用入口（编译期修饰 `D_break`，避免运行时覆写结构参数的不确定性）：
`Examples.AP1000_SBLOCA_6inch_Top`（D=0.1524, StopTime=2400）
`Examples.AP1000_SBLOCA_4inch_Top`（D=0.1016, StopTime=4100）
`Examples.AP1000_SBLOCA_2inch_Top`（D=0.0508, StopTime=5400）

注：`Advanced.AssertNonLinearInsideMinMax = false`（8/4 脚本里有）经测试
**与本次奇异性无关**，加与不加报错完全相同。

### 15.5 待补能力
论文破口经历"欠冷喷放 → 两相喷放 → 饱和蒸汽喷放"三阶段。当前 HF 破口模型
按 HF_RBF 文档记载"有意拒绝入口两相和入口蒸汽状态"，只覆盖第一阶段。
2inch 工况 4878 s 里绝大部分是两相/蒸汽喷放，**此项必补**。

---

## 16. 2026-08-09 等效二回路协调控制与稳态复核（Codex）

### 16.1 修改原因

本模型不建立汽轮机、凝汽器和完整给水系统，但原等效边界存在两个结构问题：

- 总抽汽量长期固定在额定值，仅用时间函数表示隔离，普通停堆后仍按满功率抽汽；
- 单台给水采用固定额定偏置加液位P修正，没有蒸汽流量前馈和积分作用。

在无破口同步停堆的Step2中，旧控制使SG压力快速下降、汽包发生两相膨胀并在
约420.34 s出现满筒断言。该断言是失稳后的第一个越界位置，不是可以脱离上游
能量失配单独处理的根因。

### 16.2 当前等效二回路控制

主蒸汽总抽取采用：

```text
mSteamCmd = saturation(Q_SG_filtered/delta_h_secondary
                       + Kp_pressure*(p_SG_average-p_SG_set)
                       + steamPressureIntegral)
            * MSIV_opening
```

- `Q_SG_filtered`由两台SG一次侧实际流量和进出口焓降得到，滤波时间2 s；
- 压力PI维持两台SG平均蒸汽压力，积分时间20 s；
- 流量限制为0到额定总蒸汽流量的120%；
- 正常停堆时控制器按实际传热负荷自动减载，不再保持额定抽汽；
- S信号或显式`use_secondary_isolation_on_trip=true`时，主蒸汽阀用6 s S形曲线关闭；
- 隔离开始后冻结压力积分器，并带输出限幅抗积分饱和。

每台SG给水采用简化三冲量控制：

```text
mFW_i = saturation(mSteam_i
                   + K_level*(level_set-level_i)
                   + FWLevelIntegral_i)
        * FW_isolation_factor
```

- 本台实际蒸汽流量作为质量前馈；
- 汽包液位PI只负责库存修正，`K_FW_level=200 kg/(s.m)`、积分时间30 s；
- 给水限制为0到单台额定流量的150%，并带抗积分饱和；
- 隔离时积分器立即冻结；给水在信号后2 s开始关闭，随后5 s平滑关闭，
  即在信号后7 s完成，匹配handoff已记录的论文2--7 s窗口。

`use_MS_isolation/use_FW_isolation`现在表示S信号触发的真实隔离；普通停堆与
隔离不再混为同一个动作。无破口调试若确实要求停堆即隔离，必须显式设置
`use_secondary_isolation_on_trip=true`。

### 16.3 验证结果

修改后Step2模型检查通过，方程数与未知量均为30316，无新增可扩展总线警告。

固定主泵、普通停堆工况成功到450 s：

- SG平均压力最终回到约5.763 MPa；
- 总蒸汽指令由约1895 kg/s降至22.6 kg/s；
- 给水随蒸汽流量下降，随后由液位PI适当回升；
- 两台汽包均未满溢。

显式停堆隔离工况成功到430 s：

- 主蒸汽在406 s完全关闭；
- 给水按修正后的时序在407 s完全关闭；
- 隔离后PI积分项保持不变，无积分饱和；
- 430 s两台汽包液位约1.72 m，无满筒断言。

无扰动稳态延长到1200 s后，主要结果为：

|指标|1200 s结果|参考/判断|
|---|---:|---|
|堆芯功率|3419.3 MW|相对3415 MW为+0.125%，可接受|
|稳压器压力|15.505 MPa|相对15.513 MPa偏差约-0.008 MPa|
|压力容器入口温度|281.19 degC|DCD约280.67 degC|
|压力容器混合出口温度|321.85 degC|DCD约321.11 degC|
|一次侧温升|40.66 K|DCD对应约40.44 K|
|两等效泵组流量|各7583.6 kg/s|参考各7585.1 kg/s|
|SG平均蒸汽压力|5.76402 MPa|与控制定值基本一致|
|两台汽包液位|各约2.92315 m|定值2.92236 m|
|总蒸汽流量|约1894.8 kg/s|比名义值高约0.46%|
|单台给水流量|约947.08 kg/s|比名义值高约0.36%|

最后60 s汽包液位漂移约0.018%/min，小于0.1%/min判据。压力PI积分项约
3.59 kg/s，两台给水积分项约-0.16 kg/s，没有积分发散。600 s时液位环仍处于
低频小幅回摆，到约1000--1200 s才充分衰减；若事故必须从严格稳态开始，应使用
稳态初始化/重启动，或延长事故前稳态段后再平移事故时间。

### 16.4 Step2尚未解决的问题

使用新二回路控制后，Step2已接受结果推进到约426.8 s；在该时刻：

- SG平均压力仍约5.75 MPa；
- 两台汽包液位约2.24--2.30 m，没有满溢；
- 厂家参考有效窗口407.3--419.3 s内，左右泵组最大归一化流量误差约
  2.82%和2.74%，满足5%判据。

但是约419 s后一次侧出口联箱、堆芯出口等位置开始出现密集IF97拒绝试探和
连续缩步。当前证据说明剩余慢算已不能归因于固定蒸汽抽取或汽包满溢，下一步应
单独检查RCP惰转后的回路流量重分配、泵出口缓冲容积净库存、堆芯/出口联箱动态
压力与焓状态，以及相关非线性系统的未知量组成。不能根据最后出现的某一个IF97
函数直接修改该组件。

本轮一次性检查MOS、日志和MAT均已删除；正式模型改动只保留在
`AP1000_SBLOCA_LetfAndRight_PumpCorrect.mo`中，现有正式Step1--Step4脚本继续保留。

---

## 17. 2026-08-09 Step2约419 s慢算的修正定位与校准边界定型（Codex）

### 17.1 先纠正“第一个报错组件就是根因”的判断

重新运行`Step2_RCP_Coastdown_FixedSecondary`到430 s后，模型实际能够成功完成，
不是在419或420 s形成不可跨越的物理失败。基线统计约为：

- 积分CPU时间307.7 s；
- 3775个接受步、2209个拒绝步；
- 1883次Jacobian计算；
- 47个状态事件。

日志中约415--419 s出现的SG壳侧、堆芯、热管段和出口联箱IF97越界值均是
被求解器拒绝的Newton试探。它们说明非线性系统很硬，但不能把最先打印的组件
直接认定为根因。

对407.3--430 s全部已接受压力/焓导数排序后发现，最大项不是RCP泵内0.2 m3
缓冲容积，也不是堆芯出口联箱，而是两台SG的U形管二次侧壳程。两相/饱和前沿
依次穿过第6段到第20段，每到一个控制体就产生很尖的压力和焓导数。例如原
Step2中壳侧压力导数峰值约70 MPa/s；隔离对照中第10段峰值约117 MPa/s，随后
第11--20段按时间顺序出现峰值。汽包平均压力正常并不能排除这种壳程内部刚性。

因此16.4中“主要属于一次侧流量重分配及动态容积”的结论过于粗糙。更准确的
结论是：RCP惰转造成的一次侧换热与流量变化触发SG壳侧两相前沿移动；20个
动态壳程压力状态的离散相区切换是当前接受状态中最显著的刚性源，一回路
出口联箱/热管段的IF97错误多数是同一全局Newton迭代发散后的表现。

### 17.2 已做但否定的两个最小改法

#### 壳侧合并压力状态

试验设置`GenericDistributed_HX.useLumpedPressure_shell=true`。它仍保留20段
质量和能量方程，但把壳侧压力合并。430 s虽成功，统计变为：

- CPU 315.2 s；
- 3388个接受步、1967个拒绝步；
- 1770次Jacobian。

耗时没有改善，且非物理试探更多转移到一回路热管段/出口联箱；同时该选项会
削弱SG壳侧轴向静压和浮升力分布。因此已撤销，正式代码不保留。

#### 只平滑二次侧IF97相区

试验仅把二次侧`Medium`改为
`WaterIF97_ph(smoothModel=true, onePhase=false)`，一回路`Medium_PHTS`仍保持
`StandardWater`。该局部试验没有重现历史上一回路全局平滑在1 s内失败的问题，
但CPU超过414 s仍未完成430 s，明显劣于基线，已主动终止并撤销。

因此当前不能靠“压力合并”或“打开smoothModel”宣称通用低流量刚性已解决。
若以后要继续处理，应把等效二回路降阶作为独立结构任务：在保留总壳侧库存、
内能、换热面积、额定压降和自然循环浮升力的前提下，将20个二次侧动态控制体
守恒地聚合为更少的动态控制体，而不是把质量/能量方程直接改为SteadyState。

### 17.3 Step2正式边界为什么必须修改

原Step2在400 s人为停堆，但显式设置
`use_MS_isolation=false/use_FW_isolation=false`。即使新的负荷前馈PI会自动减载，
停堆后数秒SG换热和前馈滤波仍远高于衰变热，造成一次侧快速冷却收缩。407.3 s
主泵开始惰转前，接受状态已经出现：

- 稳压器汽相压力约14.70 MPa；
- 一回路出口联箱压力约9.01 MPa；
- 稳压器经浪涌管向一回路外排约548 kg/s；
- 当前未充分标定的二次浪涌管关系产生约5.7 MPa局部压差。

这不是适合单独标定主泵惰转曲线的近稳压边界。厂家参考曲线只覆盖
407.3--419.3 s，419.3 s以后`HoldLastPoint=0.3267`也不再是真实长期参考值，
所以让Step2继续跑到450 s既不能增加标定信息，反而把独立的SG低负荷两相
刚性混入主泵参数判定。

正式Step2现改为：

```modelica
use_MS_isolation=true;
use_FW_isolation=true;
use_secondary_isolation_on_trip=true;
StopTime=419.3;
```

400 s停堆立即触发等效汽轮机蒸汽边界关闭，6 s完成；给水按既定2 s延迟加
5 s行程关闭。该修改不改变0--400 s稳态，不改变RCP转速/流量模型参数，也不
改变正式SBLOCA中仍由S信号主导的二回路隔离逻辑。

### 17.4 最终Step2验证结果

使用Esdirk45a、容差`1e-4`、终点419.3 s的正式回归成功：

- DAE为30316个未知量/30316个方程；
- CPU 84.76 s；
- 1063个接受步、590个拒绝步；
- 20797次动态方程计算、338次Jacobian；
- 419.3 s稳压器压力14.093 MPa，一回路出口联箱压力14.053 MPa；
- 419.3 s右/左`qRel=0.32154/0.32200`，参考值0.32675；
- 右/左相对误差约-1.59%/-1.45%，满足小于5%的校准判据。

400 s事件前的稳态截面仍正常：堆芯功率3420.8 MW、稳压器压力15.488 MPa、
SG平均压力5.76375 MPa、两台汽包液位2.89846/2.89849 m、总蒸汽约1894.5 kg/s、
单台给水约970.1 kg/s、堆芯流量14315.7 kg/s。该400 s截面仍带有启动后液位PI
的低频衰减；严格稳态评价继续以16.3的1200 s结果为准，其指标没有被本次
仅作用于停堆后的Step2边界修改影响。

### 17.5 当前工作边界

- Step2主泵惰转标定现在可以按419.3 s结束，判定为通过；
- 430 s长算成功不能证明SG壳侧数值结构理想，只说明它不是硬失败；
- 419 s后的通用低流量刚性已完成根因修正定位，但尚未完成守恒降阶重构；
- 不要恢复本节两个已否定的试验开关；
- 后续若研究目标不需要二回路细节，优先设计并验证“守恒的少节点等效SG二次侧”，
  不要继续逐个给IF97报错位置加限幅。
