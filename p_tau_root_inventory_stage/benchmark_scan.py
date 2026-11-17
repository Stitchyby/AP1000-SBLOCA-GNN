import time
import pandas as pd
from run_selected_database import case_from_row
from rational_model import RationalDerivativeSolver

d = pd.read_csv(r"D:\TRANSFORM_Codex\HF\paper_need\data\paper_critical_flow_experimental_database.csv")
groups = ["PARK_D3.4_L100", "SOZZI_NOZZLE2_D12.7_LD8.5"]
for geometry in groups:
    case_row = d.loc[d.geometry_id.eq(geometry)].iloc[0]
    case = case_from_row(case_row.to_dict())
    for p, tau_ms in [(2, 0.2), (2, 0.4), (2, 0.6), (5, 10.0)]:
        solver = RationalDerivativeSolver(p=p, tau_star_s=tau_ms/1000)
        start = time.perf_counter()
        result, inventory = solver.solve_with_inventory(case, G_initial=50000,
            Pc_initial=case.P0*0.7, variant="SEG", grid_scale=1)
        print(geometry, p, tau_ms, result.status, len(inventory.internal),
              len(inventory.inlet_clamped), round(time.perf_counter()-start, 2), flush=True)
