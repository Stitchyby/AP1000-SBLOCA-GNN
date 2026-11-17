"""Combine complete initial pass with targeted higher-coverage rechecks."""
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent
PASSES = [
    "audit_default_p2_tau3p25",
    "recheck_default_p2_tau3p25",
    "recheck2_default_p2_tau3p25",
    "recheck3_default_p2_tau3p25",
]
points = pd.DataFrame()
candidates = pd.DataFrame()
for name in PASSES:
    folder = ROOT / name
    p = pd.read_csv(folder / "density_legacy_points.csv")
    c = pd.read_csv(folder / "dense_root_candidates.csv")
    points = points.loc[~points.row_index.isin(p.row_index)] if not points.empty else points
    candidates = candidates.loc[~candidates.row_index.isin(p.row_index)] if not candidates.empty else candidates
    p["audit_pass"] = name
    c["audit_pass"] = name
    points = pd.concat([points, p], ignore_index=True)
    candidates = pd.concat([candidates, c], ignore_index=True)
points = points.sort_values("row_index")
candidates = candidates.sort_values(["row_index", "branch", "root_index"])
assert len(points) == 574 and points.row_index.nunique() == 574
out = ROOT / "audit_compiled_p2_tau3p25"
out.mkdir(exist_ok=True)
points.to_csv(out / "density_legacy_points.csv", index=False, encoding="utf-8-sig")
candidates.to_csv(out / "dense_root_candidates.csv", index=False, encoding="utf-8-sig")
print(points.groupby("source").agg(n=("row_index", "size"),
      unstable=("root_inventory_stable", lambda x: int((~x).sum())),
      unmatched=("legacy_matched_dense_root", lambda x: int((~x).sum())),
      old_negative=("legacy_ln_raw", lambda x: int((x<0).sum())),
      positive_internal=("dense_internal_count", lambda x: int((x>0).sum())),
      inlet_candidate=("dense_inlet_count", lambda x: int((x>0).sum())),
      multi_internal=("dense_internal_count", lambda x: int((x>1).sum()))).to_string())
print("pass counts", points.audit_pass.value_counts().to_dict())
