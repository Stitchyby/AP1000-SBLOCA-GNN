"""Extract the LOFT L3-1 point predictions from the Dymola result."""

from __future__ import annotations

import csv
import math
from pathlib import Path

from scipy.io import loadmat


HERE = Path(__file__).resolve().parent
DATABASE = Path(
    r"D:\TRANSFORM_Codex\HF\paper_need\data"
    r"\paper_critical_flow_experimental_database.csv"
)
RESULT = HERE / "L3_1_prediction.mat"
OUTPUT = HERE / "L3_1_prediction_results.csv"
SUMMARY = HERE / "L3_1_prediction_summary.txt"


def result_reader(path: Path):
    mat = loadmat(path, chars_as_strings=False)
    names = [
        "".join(mat["name"][:, column]).rstrip(" \0")
        for column in range(mat["name"].shape[1])
    ]
    lookup = {name: index for index, name in enumerate(names)}
    info = mat["dataInfo"].astype(int)

    def final_value(variable: str) -> float:
        index = lookup[variable]
        dataset = int(info[0, index])
        signed_row = int(info[1, index])
        sign = 1.0 if signed_row >= 0 else -1.0
        values = mat[f"data_{dataset}"][abs(signed_row) - 1, :]
        return sign * float(values[-1])

    return final_value


def main() -> None:
    with DATABASE.open(encoding="utf-8-sig", newline="") as stream:
        source_rows = [
            row for row in csv.DictReader(stream) if row["run_id"].startswith("L3-1_")
        ]
    if len(source_rows) != 21:
        raise ValueError(f"Expected 21 L3-1 records, found {len(source_rows)}")

    final_value = result_reader(RESULT)
    output_rows = []
    for index, source in enumerate(source_rows, start=1):
        experimental = float(source["G_exp_kgm2s"])
        prediction = final_value(f"Gc[{index}]")
        critical_pressure = final_value(f"Pc[{index}]")
        error = 100.0 * (prediction - experimental) / experimental
        output_rows.append(
            {
                "time_s": int(source["run_id"].split("t", 1)[1].rstrip("s")),
                "run_id": source["run_id"],
                "P0_Pa": float(source["P0_Pa"]),
                "h0_Jkg": float(source["h0_Jkg"]),
                "Pb_Pa": float(source["Pb_Pa"]),
                "G_exp_kgm2s": experimental,
                "G_pred_kgm2s": prediction,
                "Pc_pred_Pa": critical_pressure,
                "Pc_over_P0": critical_pressure / float(source["P0_Pa"]),
                "signed_error_pct": error,
                "abs_error_pct": abs(error),
                "inside_training_box": int(round(final_value(f"insideTrainingBox[{index}]"))),
            }
        )

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(output_rows[0]))
        writer.writeheader()
        writer.writerows(output_rows)

    errors = [row["signed_error_pct"] for row in output_rows]
    residuals = [row["G_pred_kgm2s"] - row["G_exp_kgm2s"] for row in output_rows]
    summary = {
        "points": len(output_rows),
        "inside_training_box": sum(row["inside_training_box"] for row in output_rows),
        "MAPE_pct": sum(abs(value) for value in errors) / len(errors),
        "mean_signed_error_pct": sum(errors) / len(errors),
        "RMSE_kgm2s": math.sqrt(sum(value * value for value in residuals) / len(residuals)),
        "max_abs_error_pct": max(abs(value) for value in errors),
    }
    SUMMARY.write_text(
        "\n".join(f"{key}={value}" for key, value in summary.items()) + "\n",
        encoding="utf-8",
    )
    print(SUMMARY.read_text(encoding="utf-8"), end="")
    print(f"results_csv={OUTPUT}")


if __name__ == "__main__":
    main()
