"""Run M1 with fitted geometry-level zeta_h values."""

from __future__ import annotations

import argparse
from pathlib import Path

try:
    from ._common import (
        HF1971M1Solver,
        PROJECT_ROOT,
        number,
        read_csv,
        solve_m1_row,
        truthy,
        write_csv,
    )
except ImportError:
    from _common import (
        HF1971M1Solver,
        PROJECT_ROOT,
        number,
        read_csv,
        solve_m1_row,
        truthy,
        write_csv,
    )


M1_FIELDS = [
    "fitted_zeta_h",
    "Pc_M1_Pa",
    "G_M1_kgm2s",
    "xeq_M1",
    "N_M1",
    "eta_M1",
    "residual_M1",
    "root_count_M1",
    "iterations_M1",
    "G_error_M1_pct",
    "Pc_error_M1_pct",
    "M1_status",
    "M1_warning",
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--input",
        type=Path,
        default=PROJECT_ROOT / "results/M0_all_points.csv",
    )
    parser.add_argument(
        "--zeta",
        type=Path,
        default=PROJECT_ROOT / "results/M1_geometry_zeta.csv",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "results/M0_M1_all_points.csv",
    )
    args = parser.parse_args()

    rows = read_csv(args.input)
    zeta_rows = read_csv(args.zeta)
    zeta_by_geometry = {
        row["geometry_id"]: float(row["zeta_h"])
        for row in zeta_rows
        if row.get("fit_status") == "OK" and row.get("zeta_h", "").strip()
    }
    solver = HF1971M1Solver()
    output: list[dict[str, object]] = []

    for source_row in rows:
        row: dict[str, object] = dict(source_row)
        for field in M1_FIELDS:
            row[field] = ""
        if not truthy(source_row.get("m1_applicable")):
            row["M1_status"] = "NOT_APPLICABLE_THIS_STAGE"
            row["M1_warning"] = "M0 retained; M1 liquid hydraulic relation not applied"
            output.append(row)
            continue
        zeta = zeta_by_geometry.get(source_row["geometry_id"])
        if zeta is None:
            row["M1_status"] = "NO_GEOMETRY_ZETA"
            output.append(row)
            continue
        row["fitted_zeta_h"] = zeta
        try:
            result = solve_m1_row(solver, source_row, zeta)
            experimental = number(source_row, "G_exp_kgm2s")
            pc_exp = number(source_row, "Pc_exp_Pa")
            row.update(
                {
                    "Pc_M1_Pa": result.Pt,
                    "G_M1_kgm2s": result.Gc,
                    "xeq_M1": result.x_eq_t,
                    "N_M1": result.N,
                    "eta_M1": result.eta_c,
                    "residual_M1": result.residual,
                    "root_count_M1": result.root_count,
                    "iterations_M1": result.iterations,
                    "G_error_M1_pct": "" if not experimental else 100.0 * (result.Gc - experimental) / experimental,
                    "Pc_error_M1_pct": "" if not pc_exp else 100.0 * (result.Pt - pc_exp) / pc_exp,
                    "M1_status": "OK",
                    "M1_warning": "; ".join(result.warnings),
                }
            )
            back_pressure = number(source_row, "Pb_Pa")
            if back_pressure is not None and result.Pt <= back_pressure:
                row["M1_warning"] = (
                    str(row["M1_warning"] + "; " if row["M1_warning"] else "")
                    + "CRITICAL_ROOT_BELOW_BACKPRESSURE"
                )
        except Exception as exc:  # Preserve the point and record the numerical failure.
            row["M1_status"] = "FAILED"
            row["M1_warning"] = f"{type(exc).__name__}: {exc}"
        output.append(row)

    fields = list(dict.fromkeys(list(rows[0].keys()) + M1_FIELDS))
    write_csv(args.output, fields, output)
    print(f"wrote {len(output)} rows to {args.output}")


if __name__ == "__main__":
    main()
