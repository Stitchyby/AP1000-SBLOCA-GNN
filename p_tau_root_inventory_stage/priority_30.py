"""Reproduce internal > inlet-clamped > outlet selection from the root CSV."""
from pathlib import Path
import pandas as pd

source = Path(r"D:\TRANSFORM_Codex\HF\p_tau_decide\results\default_p2_tau3p25")
old = pd.read_csv(source / "density_legacy_points.csv")
roots = pd.read_csv(source / "dense_root_candidates.csv")
roots["priority"] = roots.branch.map({"INTERNAL_FLASH": 0,
                                       "NEGATIVE_LN_CLAMPED": 1, "OUTLET": 2})
chosen = roots.sort_values(["row_index", "priority", "G"],
                           ascending=[True, True, False]).drop_duplicates("row_index")
all_points = old.merge(chosen[["row_index", "branch", "G", "Pc", "l_n_raw", "error_pct"]],
                       on="row_index", validate="one_to_one")
all_points["delta_G_pct"] = 100 * (all_points.G / all_points.legacy_G - 1)
selected = all_points[(all_points.source == "MARVIKEN") &
                      (all_points.legacy_status == "OK_OUTLET_FLASH_FALLBACK")].copy()
selected["grid_sensitive"] = ~selected.root_inventory_stable
columns = ["row_index", "run_id", "geometry_id", "branch", "legacy_G", "G",
           "delta_G_pct", "legacy_Pc", "Pc", "legacy_error_pct", "error_pct",
           "l_n_raw", "grid_sensitive"]
out = Path(__file__).resolve().parent / "audit_compiled_p2_tau3p25" / "Marviken_30_priority_comparison.csv"
selected[columns].to_csv(out, index=False, encoding="utf-8-sig")
print(out, len(selected), selected.branch.value_counts().to_dict())
