"""``python -m hf_reference`` 对应的中文命令行入口。"""

from __future__ import annotations

import argparse

from .solver import HFConfig, solve_hf


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Henry--Fauske 水/蒸汽临界流求解器",
        add_help=False,
    )
    parser._positionals.title = "位置参数"
    parser._optionals.title = "输入参数"
    parser.add_argument("-h", "--help", action="help", help="显示本帮助信息并退出")
    parser.add_argument("--p-up", type=float, required=True, help="上游绝对压力 [Pa]")
    parser.add_argument("--h-up", type=float, required=True, help="上游比焓 [J/kg]")
    parser.add_argument("--p-down", type=float, required=True, help="下游绝对压力 [Pa]")
    parser.add_argument("--diameter", type=float, required=True, help="圆形破口直径 [m]")
    parser.add_argument("--cd", type=float, default=1.0, help="排放系数")
    parser.add_argument(
        "--c-ne", type=float, default=0.14, help="HF 热力非平衡常数"
    )
    args = parser.parse_args()
    result = solve_hf(
        args.p_up,
        args.h_up,
        args.p_down,
        args.diameter,
        config=HFConfig(
            discharge_coefficient=args.cd,
            nonequilibrium_constant=args.c_ne,
        ),
    )
    print(result.to_json())


if __name__ == "__main__":
    main()
