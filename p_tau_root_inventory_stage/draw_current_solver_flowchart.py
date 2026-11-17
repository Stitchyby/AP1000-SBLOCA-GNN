"""Draw the current p-tau* Henry/SEG root-inventory solution flowchart."""
from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon


PARSER = argparse.ArgumentParser()
PARSER.add_argument("--output-dir", type=Path,
                    default=Path(__file__).resolve().parent / "numerical_solution_flowchart")
OUT = PARSER.parse_args().output_dir
OUT.mkdir(exist_ok=True)

plt.rcParams.update({
    "font.family": "Microsoft YaHei",
    "mathtext.fontset": "dejavusans",
    "svg.fonttype": "none",
    "pdf.fonttype": 42,
})

FIG, AX = plt.subplots(figsize=(9.3, 14.0))
AX.set_xlim(-.48, 10)
AX.set_ylim(-1.23, 13.0)
AX.axis("off")
FIG.patch.set_facecolor("white")

INK = "#193047"
INPUT_OUTPUT = "#DDEBF5"
CANDIDATE = "#DDF0EA"
ITERATION = "#EEE9F8"
NEUTRAL = "#F3F5F6"
DECISION = "#FFF0D3"
RED = "#F9E8E7"
LINE = "#4C6579"


def box(cx, cy, w, h, text, *, fc=NEUTRAL, fs=10.1, lw=1.0):
    patch = FancyBboxPatch((cx-w/2, cy-h/2), w, h,
                           boxstyle="round,pad=0.025,rounding_size=0.08",
                           linewidth=lw, edgecolor=LINE, facecolor=fc)
    AX.add_patch(patch)
    AX.text(cx, cy, text, ha="center", va="center", color=INK,
            fontsize=fs, linespacing=1.37, clip_on=False)


def diamond(cx, cy, w, h, text, *, fc=DECISION, fs=10.1):
    patch = Polygon(((cx, cy+h/2), (cx+w/2,cy), (cx,cy-h/2),
                     (cx-w/2,cy)), closed=True, facecolor=fc,
                    edgecolor=LINE, linewidth=1.0)
    AX.add_patch(patch)
    AX.text(cx, cy, text, ha="center", va="center", color=INK,
            fontsize=fs, linespacing=1.2)


def line(points, *, arrow=True, color=LINE, lw=1.15):
    for start, stop in zip(points[:-2], points[1:-1]):
        AX.plot((start[0], stop[0]), (start[1], stop[1]),
                color=color, linewidth=lw, solid_capstyle="round")
    start, stop = points[-2], points[-1]
    if arrow:
        AX.add_patch(FancyArrowPatch(start, stop, arrowstyle="-|>",
                                    mutation_scale=12, linewidth=lw,
                                    color=color, shrinkA=0, shrinkB=0))
    else:
        AX.plot((start[0], stop[0]), (start[1], stop[1]),
                color=color, linewidth=lw, solid_capstyle="round")


box(5, 12.45, 7.7, .64,
    "输入入口状态与几何、背压和模型参数\n"
    r"$P_0,\ T_0,\ P_b,\ D,\ L,\ K_{\rm entry},\ \varepsilon,\ p,\ \tau^*$",
    fc=INPUT_OUTPUT, fs=10.4)
box(5, 11.48, 7.7, .73,
    "计算入口液相物性、饱和性质及起始压力\n"
    r"$P_n=0.95P_{\rm sat}(T_0)$；各试算 $G$ 下按 Colebrook 更新 $f_D$",
    fs=10.0)
box(5, 10.48, 7.7, .71,
    "给定局部试算初值 $(G,P_c)$；"
    r"$P_b<P_c<\min(P_0,P_n)$" "\n"
    "局部非线性求解仅提供候选，不因找到根而停止扫描",
    fc=ITERATION, fs=9.8)
line([(5,12.13),(5,11.85)])
line([(5,11.11),(5,10.84)])

AX.text(5, 9.85, "分别建立三类候选根（全允许域网格扫描）", ha="center",
        va="center", fontsize=10.8, fontweight="bold", color=INK)
line([(5,10.12),(5,9.96)])
line([(5,9.72),(5,9.57)], arrow=False)
line([(1.68,9.57),(8.32,9.57)], arrow=False)
for x in (1.72, 5, 8.28):
    line([(x,9.57),(x,9.36)])

box(1.72, 8.78, 3.02, 1.12,
    "A  管内闪蒸\n"
    r"$0<l_{n,\rm raw}<L$" "\n"
    r"扫描 $u=l_n/L$ 与 $P_c$",
    fc=CANDIDATE, fs=9.3)
box(5.0, 8.78, 3.02, 1.12,
    "B  入口截断闪蒸\n"
    r"$l_{n,\rm raw}\leq0\;\Rightarrow\;l_{n,\rm used}=0$" "\n"
    r"扫描 $G$ 与 $P_c$",
    fc=CANDIDATE, fs=9.4)
box(8.28, 8.78, 3.02, 1.12,
    "C  出口/单相回退\n"
    r"$P_{\rm exit}=\max(P_b,P_n)$" "\n"
    "单相压降；无 Henry 临界条件",
    fc=CANDIDATE, fs=9.2)

line([(1.72,8.21),(1.72,8.04),(3.32,8.04),(3.32,7.85)])
line([(5.0,8.21),(5.0,8.04),(4.15,8.04),(4.15,7.85)])
box(3.74, 7.32, 7.05, 1.02,
    "对 A/B 的每个试算状态计算起始位置、品质和时间响应\n"
    r"$l_{n,\rm raw}=\frac{D}{f_D}[\frac{2(P_0-P_n)}{G^2v_{l,0}}-(1+K_{\rm entry})]$；"
    r"$L_{\rm dev}=L-l_{n,\rm used}$" "\n"
    r"$\tau_{\rm dev}=\rho_{l,0}L_{\rm dev}/G$；"
    r"$\Phi_R=\tau_{\rm dev}^{p}/[\tau_{\rm dev}^{p}+(\tau^*)^{p}]$",
    fc=ITERATION, fs=9.4)
line([(3.74,6.79),(3.74,6.60)])
box(3.74, 6.12, 7.05, .92,
    "修正 Henry 临界条件及轴向两相品质\n"
    r"$N_{\rm eff}=\Phi_R N_H$；$x_c=\Phi_R F_L(L_{\rm dev})N_Hx_E(P_c)$" "\n"
    r"$x(z)=\Phi_R F_L(z)N_H[x_E(z)]x_E(z)$",
    fc=ITERATION, fs=9.6)
line([(3.74,5.65),(3.74,5.45)])
box(3.74, 4.97, 7.05, .91,
    "构造双残差并细化 A/B 候选根\n"
    r"$R_{\rm crit}=\ln(G^2A_{\rm crit})$；"
    r"$R_P=[P_0-P_c-(\Delta P_{\rm entry}+\Delta P_{f,l}+\Delta P_{f,tp}+\Delta P_{\rm acc})]/P_0$" "\n"
    "网格变号用 Brent；同号近零极小值补查",
    fc=ITERATION, fs=9.2)
line([(3.74,4.50),(3.74,4.31)])
diamond(3.74, 3.96, 2.45, .69, "双残差收敛？", fs=9.7)
AX.text(2.32, 4.12, "否", fontsize=9.0, color=INK, ha="center")
line([(2.515,3.96),(2.13,3.96)])
box(.94, 3.96, 2.3, .72, "更新 $(G,P_c)$\n或转下一试算区间",
    fc=ITERATION, fs=9.1)
line([(-.24,3.96),(-.38,3.96),(-.38,7.32),(.19,7.32)],
     color="#756397", lw=1.4)
line([(3.74,3.615),(3.74,3.35),(5,3.35),(5,3.17)])
AX.text(4.17, 3.46, "是：记录候选，继续扫描", fontsize=8.5,
        color=INK, ha="center", va="bottom")
line([(8.28,8.21),(9.82,8.21),(9.82,3.33),(7.90,3.33),(7.90,3.17)])
box(5, 2.77, 8.15, .77,
    "遍历所有区间后，汇总 A/B/C 候选根，按 $(G,P_c)$ 去重并复核残差\n"
    "近重复管内候选保留较大 $G$；明显分离的多根继续保留",
    fs=9.6)
line([(5,2.36),(5,2.11)])
diamond(5, 1.67, 2.7, .86, "管内根数 > 1？", fs=10.3)
line([(6.35,1.67),(7.14,1.67)])
AX.text(6.68,1.81,"是",fontsize=9.2,color=INK,ha="center")
box(8.38, 1.67, 2.47, .70, "报告多管内根\n暂不选解", fc=RED, fs=10.0)
line([(5,1.24),(5,1.04)])
AX.text(5.17,1.14,"否",fontsize=9.2,color=INK)
box(5, .63, 7.7, .74,
    "按优先级选根：唯一管内根 → 入口截断根 → 出口回退根\n"
    "若有多个入口根，暂取 $G$ 最大者；均不可用则报告失败",
    fs=9.9)
line([(5,.24),(5,.03)])
box(5, -.38, 7.7, .70,
    r"输出 $G_c, P_c, l_{n,\rm raw}, l_{n,\rm used}, L_{\rm dev}, \tau_{\rm dev}, \Phi_R$" "\n"
    "及根分支、候选根数量和求解状态",
    fc=INPUT_OUTPUT, fs=10.1)
AX.text(5, -1.0, "注：有限网格给出数值候选清单，不构成根的数学完备性证明。",
        ha="center", va="center", fontsize=8.1, color=LINE)

FIG.savefig(OUT/"当前p_tau模型数值求解流程.png", dpi=300,
            bbox_inches="tight", pad_inches=.08)
FIG.savefig(OUT/"当前p_tau模型数值求解流程.svg",
            bbox_inches="tight", pad_inches=.08)
FIG.savefig(OUT/"当前p_tau模型数值求解流程.pdf",
            bbox_inches="tight", pad_inches=.08)
plt.close(FIG)
