"""Transcribe the supplied Park table images and predict with original HF1971 nozzle.

The five user-supplied screenshots are the data authority.  Run 36--72 appears
twice (Park数据2.png and Park数据3.png); the latter is a visual cross-check, not a
second set of observations.  This script does not call the short-tube branch.
"""

from __future__ import annotations

import csv
import hashlib
import json
from collections import defaultdict
from pathlib import Path
import statistics
import sys


ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "Resources" / "python"))

from hf1971_original import HF1971Solver  # noqa: E402


SOURCE_DIR = Path(r"D:\TRANSFORM_Codex\HF\Park数据点")
OUT_DIR = Path(__file__).resolve().parent / "results"

# Each line is: Run No., stagnation pressure (MPa), stagnation temperature
# (deg C), measured critical mass flux (kg/m2/s).  Geometry is assigned below.
RAW_BLOCKS = {
    "Park数据.png": """
1 .503 151.8 7889
2 .513 150.0 9882
3 .503 145.0 11446
4 .498 140.4 13472
5 .504 130.0 16698
6 .497 120.0 18398
7 .499 110.2 19739
8 .504 104.0 20684
9 .503 81.3 22282
10 .506 25.0 23335
11 1.001 179.9 9847
12 1.019 178.0 12265
13 .998 174.0 14376
14 1.015 169.4 18721
15 1.032 160.0 23167
16 1.011 150.0 25221
17 .989 120.0 29364
18 1.009 103.4 31197
19 1.005 90.6 31735
20 1.000 60.0 33042
21 1.008 21.5 33637
22 1.491 198.0 12042
23 1.494 193.0 18955
24 1.500 188.0 22147
25 1.508 178.2 27129
26 1.502 168.7 30377
27 1.500 148.0 34067
28 1.495 128.0 37026
29 1.530 100.0 39516
30 1.503 82.8 39944
31 1.536 64.5 40875
32 1.508 16.6 41537
33 2.029 212.0 15218
34 1.981 206.8 20219
35 1.998 198.3 27090
""",
    "Park数据2.png": """
36 1.985 191.9 30583
37 1.988 184.9 32965
38 1.973 162.0 37892
39 2.007 139.9 42248
40 2.012 120.0 44023
41 2.023 103.2 45060
42 1.990 89.4 45245
43 2.000 62.8 46295
44 1.957 22.0 47214
45 .513 151.9 9891
46 .529 151.0 11406
47 .517 149.4 12451
48 .511 145.0 13716
49 .508 139.6 16261
50 .517 130.0 19647
51 .519 120.0 22259
52 .520 100.5 24103
53 .495 20.0 27464
54 1.003 180.0 13898
55 1.071 179.0 17177
56 1.009 170.0 21996
57 1.027 166.4 24724
58 .984 160.0 25260
59 1.011 151.4 28882
60 1.017 132.0 34498
61 1.042 103.0 37532
62 1.000 73.4 38509
63 1.016 20.0 39471
64 1.509 198.1 16573
65 1.517 198.0 16491
66 1.522 190.5 24333
67 1.493 190.0 26123
68 1.488 179.8 29718
69 1.500 175.3 33141
70 1.540 168.0 35291
71 1.485 150.0 37996
72 1.528 103.4 45150
""",
    "Park数据5.png": """
73 1.500 15.0 47277
74 .520 150.3 6972
75 .519 150.2 6886
76 .523 145.0 9075
77 .512 140.0 11460
78 .510 131.5 13574
79 .515 103.0 18044
80 .520 13.0 20552
81 .999 178.5 9782
82 1.021 175.5 11098
83 1.031 170.6 14501
84 1.039 165.8 16630
85 1.014 161.8 17589
86 1.030 109.3 27074
87 1.010 100.5 24103
88 1.004 20.0 27464
89 1.026 15.0 29528
90 1.010 14.0 28240
91 1.004 14.0 30143
92 1.016 13.0 28752
93 1.495 196.1 11050
94 1.492 189.6 14758
95 1.494 185.0 18940
96 1.561 174.0 24246
97 1.482 163.0 26196
98 1.498 151.6 28755
99 1.514 130.4 32236
100 1.530 102.0 33135
101 1.509 101.0 33386
102 1.506 18.0 35440
103 1.498 14.0 35177
104 2.024 213.0 12064
105 2.015 206.1 17226
106 1.974 200.0 20990
107 1.961 191.1 23921
108 1.987 183.8 26839
109 2.073 175.8 28960
""",
    "Park数据7.png": """
110 2.054 175.2 28508
111 1.993 170.8 29110
112 2.012 160.0 30966
113 1.980 150.6 31708
114 1.965 102.2 40496
115 2.049 102.0 39556
116 1.956 14.0 40685
117 1.996 13.0 42010
118 1.492 194.7 10683
119 1.480 190.2 12299
120 1.539 180.2 16932
121 1.497 174.7 18278
122 1.486 164.7 19486
123 1.503 150.3 22193
124 1.479 125.4 24091
125 1.526 102.4 25336
126 1.490 14.0 28042
127 .989 178.7 6722
128 .989 175.0 9090
129 1.001 171.0 10591
130 .998 166.0 12628
131 .996 150.2 16199
132 .999 130.2 18199
133 1.013 103.4 20707
134 .988 89.7 20387
135 1.000 15.0 22684
""",
}


def geometry(run_no: int) -> tuple[float, float]:
    """Return D and L in mm from the merged geometry cells in source table."""
    if 1 <= run_no <= 44:
        return 3.4, 100.0
    if 45 <= run_no <= 73:
        return 7.1, 100.0
    if 74 <= run_no <= 117:
        return 7.15, 200.0
    if 118 <= run_no <= 135:
        return 7.15, 400.0
    raise ValueError(f"no geometry for run {run_no}")


def source_rows() -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for image, block in RAW_BLOCKS.items():
        if not (SOURCE_DIR / image).is_file():
            raise FileNotFoundError(SOURCE_DIR / image)
        for line in block.strip().splitlines():
            words = line.split()
            if len(words) != 4:
                raise ValueError(f"bad transcription line in {image}: {line}")
            run_no = int(words[0])
            D_mm, L_mm = geometry(run_no)
            row = {
                "run_no": run_no,
                "D_mm": D_mm,
                "L_mm": L_mm,
                "L_over_D": L_mm / D_mm,
                "P0_MPa": float(words[1]),
                "T0_C": float(words[2]),
                "G_exp_kg_m2_s": int(words[3]),
                "source_image": image,
                "input_location": "REPORTED_STAGNATION",
                "transcription_note": (
                    "G equals Run 52 in screenshot; retain as printed, review source"
                    if run_no == 87 else
                    "G equals Run 53 in screenshot; retain as printed, review source"
                    if run_no == 88 else ""
                ),
            }
            rows.append(row)
    rows.sort(key=lambda row: int(row["run_no"]))
    ids = [int(row["run_no"]) for row in rows]
    if ids != list(range(1, 136)):
        raise ValueError("source transcription must have each Run 1--135 exactly once")
    for row in rows:
        if not (0 < row["P0_MPa"] < 22.064 and
                0 < row["T0_C"] < 374 and row["G_exp_kg_m2_s"] > 0):
            raise ValueError(f"invalid source value at Run {row['run_no']}")
    return rows


def predict(source: dict[str, object], solver: HF1971Solver) -> dict[str, object]:
    row = dict(source)
    P0 = float(row["P0_MPa"]) * 1e6
    T0 = float(row["T0_C"]) + 273.15
    sat = solver.properties.sat_liquid(P0)
    delta_t = sat.T - T0
    row.update({
        "D_m": float(row["D_mm"]) * 1e-3,
        "L_m": float(row["L_mm"]) * 1e-3,
        "P0_Pa": P0,
        "T0_K": T0,
        "T_sat_C": sat.T - 273.15,
        "subcooling_K": delta_t,
        "rho0_kg_m3": "",
        "h0_J_kg": "",
        "state_group": "",
        "HF_input_mode": "",
        "input_adjustment_note": "",
        "nozzle_status": "NOT_RUN",
        "nozzle_failure": "",
        "G_pred_nozzle_kg_m2_s": "",
        "nozzle_error_pct": "",
        "nozzle_abs_error_pct": "",
        "nozzle_eta_c": "",
        "nozzle_Pt_MPa": "",
        "nozzle_x_eq_t": "",
        "nozzle_N": "",
        "nozzle_N_formula_branch": "",
        "nozzle_warnings": "",
        "model_scope_note": "NOZZLE_ON_SHORT_PIPE; PBACK_UNKNOWN",
    })
    # Table temperature is printed to 0.1 deg C.  A value no more than half
    # that resolution above Tsat is indistinguishable from saturated liquid.
    # Keep the reported value and delta T untouched; mark the model fallback.
    if delta_t < -0.05:
        row["state_group"] = "T_ABOVE_TSAT_REVIEW"
        row["nozzle_status"] = "INPUT_OUTSIDE_LIQUID_BRANCH"
        row["nozzle_failure"] = "reported T0 exceeds IAPWS saturation T at P0"
        return row

    row["state_group"] = (
        "NEAR_SATURATED_LIQUID_DT_LE_1K" if delta_t <= 1.0
        else "SUBCOOLED_LIQUID_DT_GT_1K"
    )
    if delta_t <= 0:
        row["HF_input_mode"] = "P0_X0_SATURATED_LIQUID_ROUNDING"
        row["input_adjustment_note"] = (
            "reported T0 is slightly above Tsat within 0.1 C table rounding; "
            "HF uses saturated liquid x0=0"
        )
        solve_args = {"x0": 0.0}
        liquid = sat
    else:
        row["HF_input_mode"] = "P0_T0_LIQUID"
        solve_args = {"T0": T0}
        liquid = solver.properties.state_PT(P0, T0)
    row["rho0_kg_m3"] = liquid.rho
    row["h0_J_kg"] = liquid.h
    try:
        result = solver.solve(P0, geometry="ideal_nozzle", **solve_args)
    except (ValueError, ArithmeticError, RuntimeError) as error:
        row["nozzle_status"] = "MODEL_FAILED"
        row["nozzle_failure"] = f"{type(error).__name__}: {error}"
        return row
    measured = float(row["G_exp_kg_m2_s"])
    error = 100.0 * (result.Gc - measured) / measured
    row.update({
        "nozzle_status": "OK",
        "G_pred_nozzle_kg_m2_s": result.Gc,
        "nozzle_error_pct": error,
        "nozzle_abs_error_pct": abs(error),
        "nozzle_eta_c": result.eta_c,
        "nozzle_Pt_MPa": result.Pt * 1e-6,
        "nozzle_x_eq_t": result.x_eq_t if result.x_eq_t is not None else "",
        "nozzle_N": result.N if result.N is not None else "",
        "nozzle_N_formula_branch": (
            "CAPPED_N_EQ_1" if result.N == 1.0 else "X_EQ_T_OVER_0.14"
            if result.N is not None else ""
        ),
        "nozzle_warnings": "; ".join(result.warnings),
    })
    if result.Pt < 101_325:
        row["model_scope_note"] += "; PT_LT_1ATM"
    return row


def summarize(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    groups: dict[tuple[object, ...], list[dict[str, object]]] = defaultdict(list)
    for row in rows:
        groups[(row["D_mm"], row["L_mm"], row["state_group"])].append(row)
    out: list[dict[str, object]] = []
    for (D_mm, L_mm, state), group in sorted(groups.items()):
        good = [r for r in group if r["nozzle_status"] == "OK"]
        errors = [float(r["nozzle_error_pct"]) for r in good]
        out.append({
            "D_mm": D_mm,
            "L_mm": L_mm,
            "L_over_D": L_mm / D_mm,
            "state_group": state,
            "n_source": len(group),
            "n_nozzle_ok": len(good),
            "n_unpredicted": len(group) - len(good),
            "P0_min_MPa": min(float(r["P0_MPa"]) for r in group),
            "P0_max_MPa": max(float(r["P0_MPa"]) for r in group),
            "subcooling_min_K": min(float(r["subcooling_K"]) for r in group),
            "subcooling_max_K": max(float(r["subcooling_K"]) for r in group),
            "nozzle_mean_error_pct": statistics.mean(errors) if errors else "",
            "nozzle_median_error_pct": statistics.median(errors) if errors else "",
            "nozzle_mape_pct": statistics.mean(abs(e) for e in errors) if errors else "",
        })
    return out


def write_csv(path: Path, rows: list[dict[str, object]]) -> None:
    if not rows:
        raise ValueError("cannot write empty CSV")
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    source = source_rows()
    solver = HF1971Solver()
    predicted = [predict(row, solver) for row in source]
    summary = summarize(predicted)
    if sum(int(r["n_source"]) for r in summary) != 135:
        raise AssertionError("summary source count mismatch")
    if sum(int(r["n_nozzle_ok"]) for r in summary) != sum(
        row["nozzle_status"] == "OK" for row in predicted
    ):
        raise AssertionError("summary prediction count mismatch")
    OUT_DIR.mkdir(exist_ok=True)
    write_csv(OUT_DIR / "park_source_transcribed.csv", source)
    write_csv(OUT_DIR / "park_nozzle_predictions.csv", predicted)
    write_csv(OUT_DIR / "park_nozzle_summary_by_geometry_state.csv", summary)
    (OUT_DIR / "workbook_payload.json").write_text(
        json.dumps({"points": predicted, "summary": summary}, ensure_ascii=False),
        encoding="utf-8",
    )
    audit = {
        "source_images_sha256": {
            p.name: hashlib.sha256(p.read_bytes()).hexdigest()
            for p in SOURCE_DIR.glob("Park数据*.png")
        },
        "source_count": len(source),
        "geometry_counts": {
            f"D={D:g}mm,L={L:g}mm": sum(
                row["D_mm"] == D and row["L_mm"] == L for row in source
            ) for D, L in ((3.4, 100), (7.1, 100), (7.15, 200), (7.15, 400))
        },
        "status_counts": {
            status: sum(row["nozzle_status"] == status for row in predicted)
            for status in sorted(set(row["nozzle_status"] for row in predicted))
        },
        "prediction_geometry": "ideal_nozzle",
        "model_file": str(ROOT / "Resources" / "python" / "hf1971_original" / "solver.py"),
        "model_file_sha256": hashlib.sha256(
            (ROOT / "Resources" / "python" / "hf1971_original" / "solver.py").read_bytes()
        ).hexdigest(),
        "input_location": "reported stagnation state; exact tap location not documented in screenshots",
        "transcription_review": "Runs 87 and 88 repeat measured flux of Runs 52 and 53 in supplied screenshots; not corrected",
    }
    (OUT_DIR / "processing_audit.json").write_text(
        json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(audit, ensure_ascii=False, indent=2))
    for row in summary:
        print(row)


if __name__ == "__main__":
    main()
