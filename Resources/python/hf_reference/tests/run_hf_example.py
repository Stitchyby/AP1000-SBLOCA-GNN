from hf_reference import HFConfig, HenryFauskeSolver

# 建立求解器配置
config = HFConfig(
    nonequilibrium_constant=0.14,
    discharge_coefficient=1.0,
)

# 建立求解器
solver = HenryFauskeSolver(config)

# 计算2英寸破口
result = solver.solve(
    p_up=15.5e6,
    h_up=1.20e6,
    p_down=101325.0,
    diameter=0.0508*3,
)

print("是否发生临界阻塞：", result.choked)
print("临界压力：", result.critical_pressure / 1.0e6, "MPa")
print("实际喉部压力：", result.Pc / 1.0e6, "MPa")
print("喉部干度：", result.xc)
print("混合物密度：", result.rho_m, "kg/m3")
print("质量通量：", result.Gc, "kg/(m2·s)")
print("质量流量：", result.m_flow, "kg/s")
print("能量残差：", result.energy_residual, "J/kg")
print("临界残差：", result.critical_residual)