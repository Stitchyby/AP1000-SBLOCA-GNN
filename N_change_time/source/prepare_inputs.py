"""Create the immutable cross-facility input snapshot for N inversion.

This script copies only previously frozen point data and hydraulic settings.
It does not refit or modify any experimental quantity.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
DATA = ROOT / "data"

HF_ROOT = Path(r"D:\TRANSFORM_Codex\HF")
SEG_CHANGE_INPUT = HF_ROOT / "SEG_change" / "data" / "frozen_inputs.csv"
OLD_SEG = HF_ROOT / "H_HYD_ZU_SEG_20261019" / "H_HYD_ZU_SEG_points.csv"
OLD_L31 = HF_ROOT / "L3_1_SEG_20261020" / "outputs" / "l31_seg_points.csv"
OLD_PARK = HF_ROOT / "PARK_D34_L100_SEG_20261020" / "outputs" / "park_d34_l100_points.csv"

L31_K = 0.5
L31_FD = 0.015


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_l31_marviken_sozzi() -> pd.DataFrame:
    data = pd.read_csv(SEG_CHANGE_INPUT)

    seg_old = pd.read_csv(OLD_SEG)[
        [
            "source_display",
            "geometry_id",
            "run_id",
            "H_HYD_ZU_SEG_l_n_raw",
            "H_HYD_ZU_SEG_l_n_used",
            "H_HYD_ZU_SEG_L_dev",
        ]
    ].rename(
        columns={
            "H_HYD_ZU_SEG_l_n_raw": "old_SEG_l_n_raw_m",
            "H_HYD_ZU_SEG_l_n_used": "old_SEG_l_n_used_m",
            "H_HYD_ZU_SEG_L_dev": "old_SEG_L_dev_m",
        }
    )
    non_l31 = ~data.facility.eq("L3-1")
    merged = data.loc[non_l31].merge(
        seg_old, on=["source_display", "geometry_id", "run_id"], how="left", validate="one_to_one"
    )

    l31_old = pd.read_csv(OLD_L31)[
        ["run_id", "SEG_l_n_raw_m", "SEG_l_n_used_m"]
    ].rename(
        columns={
            "SEG_l_n_raw_m": "old_SEG_l_n_raw_m",
            "SEG_l_n_used_m": "old_SEG_l_n_used_m",
        }
    )
    l31 = data.loc[~non_l31].merge(l31_old, on="run_id", how="left", validate="one_to_one")
    l31["old_SEG_L_dev_m"] = np.where(
        l31.old_SEG_l_n_used_m < l31.L_channel_m,
        l31.L_channel_m - l31.old_SEG_l_n_used_m,
        0.0,
    )
    data = pd.concat([l31, merged], ignore_index=True, sort=False)

    data["friction_mode"] = "COLEBROOK_FROM_EPSILON"
    data["f_D_fixed"] = np.nan
    is_l31 = data.facility.eq("L3-1")
    data.loc[is_l31, "K_entry"] = L31_K
    data.loc[is_l31, "K_method"] = "USER_FROZEN_K_0P5"
    data.loc[is_l31, "friction_mode"] = "FIXED_DARCY"
    data.loc[is_l31, "f_D_fixed"] = L31_FD
    data.loc[is_l31, "epsilon_m"] = np.nan
    data["source_snapshot"] = str(SEG_CHANGE_INPUT)
    return data


def load_park() -> pd.DataFrame:
    p = pd.read_csv(OLD_PARK)
    out = pd.DataFrame(
        {
            "source": "PARK",
            "source_display": "Park D3.4/L100",
            "facility": "Park",
            "geometry_id": p.geometry_id,
            "experiment_id": "PARK_D3P4_L100",
            "run_id": p.run_id,
            "time_s": np.nan,
            "entrance": p.entrance_branch,
            "data_quality_tag": "FROZEN_PARK_D34_L100",
            "validation_subset": "PARK_D34_L100_32",
            "P0_Pa": p.P0_Pa,
            "T0_K": p.T0_K,
            "Pb_Pa": p.Pb_Pa,
            "Pn_Pa": p.Pn_IF97_Pa,
            "D_m": p.D_m,
            "L_m": p.L_m,
            "L_channel_m": p.L_m,
            "L_hydraulic_m": p.L_m,
            "epsilon_m": p.epsilon_m,
            "K_entry": p.K_entry_selected,
            "K_method": "FROZEN_COLD_WATER_MEDIAN_RESIDUAL",
            "G_exp": p.G_exp_kgm2s,
            "input_applicable": p.P0_Pa > p.Pn_IF97_Pa,
            "old_SEG_status": p.SEG_status,
            "old_SEG_G": p.SEG_G,
            "old_SEG_Pc": p.SEG_Pc,
            "old_SEG_l_n_raw_m": p.SEG_l_n_raw,
            "old_SEG_l_n_used_m": p.SEG_l_n_used,
            "old_SEG_L_dev_m": p.SEG_L_dev,
            "friction_mode": "COLEBROOK_FROM_EPSILON",
            "f_D_fixed": np.nan,
            "source_snapshot": str(OLD_PARK),
        }
    )
    out["point_key"] = out.facility + "|" + out.geometry_id + "|" + out.run_id
    return out


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    frames = [load_l31_marviken_sozzi(), load_park()]
    data = pd.concat(frames, ignore_index=True, sort=False)
    data["point_key"] = data.facility.astype(str) + "|" + data.geometry_id.astype(str) + "|" + data.run_id.astype(str)
    data = data.sort_values(
        ["facility", "geometry_id", "time_s", "run_id"], na_position="last"
    ).reset_index(drop=True)
    if len(data) != 670 or data.point_key.duplicated().any():
        raise RuntimeError("frozen snapshot must contain 670 unique points")
    output = DATA / "frozen_inputs.csv"
    data.to_csv(output, index=False)

    source_files = [SEG_CHANGE_INPUT, OLD_SEG, OLD_L31, OLD_PARK]
    manifest = {
        "row_count": len(data),
        "facility_counts": data.facility.value_counts().sort_index().to_dict(),
        "L3_1_override": {"K_entry": L31_K, "f_D_fixed": L31_FD},
        "source_files": [
            {"path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size}
            for path in source_files
        ],
        "snapshot_sha256": sha256(output),
    }
    (DATA / "frozen_inputs_manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
