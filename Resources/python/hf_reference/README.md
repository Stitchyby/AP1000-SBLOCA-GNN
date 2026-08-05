# Henry--Fauske参考求解器

本目录包含用于建立AP1000小破口失水事故物理数据库的独立Python参考求解器。
程序不调用RELAP5，也不包含从商业程序复制的代码。

## 一、采用的物理模型

- 使用开源`iapws`软件包计算IAPWS-IF97水和蒸汽物性；
- 流动采用均相、绝热和无摩擦假设；
- 两相具有相同速度，但允许热力学非平衡闪蒸；
- Henry--Fauske不完全闪蒸关系为`dx=N dx_E`；
- 非平衡因子采用`N=min(1,x_E/C_ne)`；
- 默认热力非平衡常数`C_ne=0.14`；
- 通过搜索质量通量最大值确定临界压力；
- 根据下游背压自动判断临界阻塞流动或非阻塞流动；
- 排放系数和圆形破口面积分别处理。

本程序实现的是具有明确数学说明的Henry--Fauske均相非平衡参考形式，
不宣称与任何特定版本RELAP5的内部计算逐位一致。

进一步核对NUREG/IA-0457公式(4)、(5)后确认：本程序只借用了Henry--Fauske的
非平衡因子思想，临界质量通量采用均相动量积分和最大值搜索，并不是原始
Henry--Fauske局部临界质量通量公式。为避免混淆，正式文件应称其为
“Henry--Fauske型零维参考模型”。详细对应关系见
`AP1000_test/HF_validation/Henry-Fauske方程对应审计.md`。

## 二、输入参数

所有输入均采用国际单位制：

| 英文字段 | 中文含义 | 单位 |
|---|---|---|
| `p_up` | 上游绝对压力 | Pa |
| `h_up` | 上游比焓 | J/kg |
| `p_down` | 下游绝对压力或背压 | Pa |
| `diameter` | 圆形破口直径 | m |
| `discharge_coefficient` | 排放系数 | 无量纲 |
| `nonequilibrium_constant` | 热力非平衡常数 | 无量纲 |

## 三、输出参数

| 英文字段 | 中文含义 | 单位 |
|---|---|---|
| `critical_pressure` | 不受背压限制时的固有临界压力 | Pa |
| `Pc` | 实际喉部压力 | Pa |
| `xc` | 非平衡喉部质量含汽率（干度） | 无量纲 |
| `equilibrium_quality_c` | 相同压力下的平衡干度 | 无量纲 |
| `rho_m` | 喉部混合物密度 | kg/m³ |
| `hc` | 喉部总体静比焓 | J/kg |
| `velocity_c` | 喉部流速 | m/s |
| `Gc` | 实际质量通量 | kg/(m²·s) |
| `m_flow` | 破口质量流量 | kg/s |
| `choked` | 是否为临界阻塞流动 | 布尔量 |
| `regime` | 流动相区 | 文本 |
| `nonequilibrium_factor_c` | 喉部非平衡因子 | 无量纲 |
| `energy_residual` | 绝热能量方程残差 | J/kg |
| `mechanical_energy_residual` | 动量积分残差 | J/kg |
| `critical_residual` | 无量纲临界极值残差 | 无量纲 |
| `iterations` | 临界压力搜索迭代次数 | 次 |
| `converged` | 搜索是否收敛 | 布尔量 |

非平衡闪蒸状态下，`hc`由绝热总体能量平衡计算。不能根据`(Pc, xc)`将其
强制重构为平衡饱和混合物焓，否则会错误地消除Henry--Fauske模型所描述的
热力非平衡效应。

## 四、安装依赖

进入`Resources/python`目录后执行：

```text
python -m pip install -r hf_reference/requirements.txt
```

## 五、运行算例

以下命令计算15.5 MPa、1.20 MJ/kg、一个大气压背压和2英寸破口的泄放状态：

```text
python -m hf_reference --p-up 15500000 --h-up 1200000 \
  --p-down 101325 --diameter 0.0508
```

运行全部测试：

```text
python -m pytest hf_reference/tests -q
```

## 六、相区名称

| 程序输出 | 中文含义 |
|---|---|
| `subcooled_liquid` | 过冷液体 |
| `flashing_two_phase` | 由过冷液体开始的非平衡闪蒸两相流 |
| `two_phase` | 上游已经处于两相状态 |
| `vapor` | 蒸汽流动 |

## 七、技术依据

1. R. E. Henry和H. K. Fauske，单组分混合物在喷嘴、孔口和短管中的
   两相临界流，Journal of Heat Transfer，93卷第2期，1971年，
   DOI：10.1115/1.3449782。
2. C. Queral等，RELAP5/MOD3.2.2beta临界流模型分析及Marviken试验评估，
   NUREG/IA-0186，2000年。

## 八、使用范围

本程序是科研计算参考工具，不是核安全许可分析程序。在用于安全相关计算前，
还必须完成独立试验验证、不确定性量化和软件质量保证。
