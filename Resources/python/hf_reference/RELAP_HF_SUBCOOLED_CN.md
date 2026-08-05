# RELAP5 公开 Henry--Fauske 过冷入口分支

## 实现范围

`relap_hf.py` 根据 NUREG/IA-0457 式(5)实现过冷液体入口的 Henry--Fauske
临界流计算，并采用 NUREG/IA-0186 说明的非平衡关系：

```text
N = min(1, x_eq,t / CNE)
```

当前版本有意不实现入口两相和入口蒸汽分支。原因是这些分支需要继续逐项核对
原始式(4)中的蒸汽膨胀指数和冻结入口质量能量关系。在核对完成前，程序会对
这类输入明确报错，不会静默切换到未经验证的近似式。

## 与原有求解器的关系

- `solver.py`：原有 Henry--Fauske 型压力路径模型，继续作为全相态基线使用；
- `relap_hf.py`：新增的 RELAP5 公开 HF 过冷入口分支；
- 现有数据库、RBF 参数和 Modelica `Data.mo` 尚未替换。

因此，加入本模块不会改变现有 RBF 和 Modelica 仿真结果。

## 输入和输出

输入为：

- `p_up`：上游绝对压力，Pa；
- `h_up`：上游比焓，J/kg；
- `p_down`：下游绝对压力，Pa；
- `diameter`：圆形破口直径，m。

输出的 `Gc` 和 `m_flow` 是临界流容量。如果 `choked=False`，实际流量必须由
另外的非阻塞喷口模型计算，不能直接采用 `m_flow`。

## 使用示例

```python
from hf_reference import RELAPHenryFauskeSubcooledSolver

solver = RELAPHenryFauskeSubcooledSolver()
result = solver.solve(
    p_up=15.5e6,
    h_up=1.20e6,
    p_down=101325.0,
    diameter=0.0508,
)

print(result.critical_pressure)
print(result.Gc)
print(result.m_flow)
print(result.choked)
```

## 关于 L/D

HF 核心局部临界式不直接输入 `L/D`。当前模块只接收破口直径来计算面积，
不计算有限长度管道的沿程摩阻。若将来研究不同 `L/D`，应在 HF 临界截面上游
增加独立流道模型，或者依据多组不同 `L/D` 试验建立经过验证的 CNE/Cd 关联式，
不能把 `L/D` 任意乘入 HF 公式。
