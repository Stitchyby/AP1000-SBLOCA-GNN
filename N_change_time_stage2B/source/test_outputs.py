from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"


def test_primary_output_shape_and_no_duplicate_scenarios():
    data = pd.read_csv(OUT / "Stage2B_all_points.csv")
    p2 = data[data.p.eq(2.0)]
    assert len(p2) == 670 * 9
    assert len(data) == 670 * 15
    assert p2.point_key.nunique() == 670
    assert not p2.duplicated(["point_key", "p", "tau_star_ms"]).any()
    assert set(data[data.p.eq(1.0)].tau_star_ms) == {0.0, 1.0, 1.5}
    assert set(data[data.p.eq(3.0)].tau_star_ms) == {0.0, 1.0, 1.5}


def test_three_l31_scopes_are_explicit():
    assert len(pd.read_csv(ROOT / "data" / "l31_formal21_inputs.csv")) == 21
    assert len(pd.read_csv(ROOT / "data" / "l31_selected21_keys.csv")) == 21
    primary = pd.read_csv(ROOT / "data" / "frozen_inputs_670.csv")
    assert primary.facility.eq("L3-1").sum() == 30


def test_phi_bounds_and_tau_zero_baseline():
    data = pd.read_csv(OUT / "Stage2B_all_points.csv")
    success = data.status.isin(["OK", "OK_NO_INTERNAL_FLASH"])
    assert data.loc[success, "Phi"].between(0.0, 1.0, inclusive="both").all()
    zero = data[success & data.tau_star_ms.eq(0.0)]
    assert (zero.Phi - 1.0).abs().max() < 1e-12


def test_acceptance_and_overlap_outputs():
    acceptance = pd.read_csv(OUT / "Stage2B_acceptance.csv")
    assert acceptance.tau_star_ms.tolist() == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0]
    assert len(pd.read_csv(OUT / "Stage2B_Sozzi7_overlap_keys.csv")) == 7


def test_root_audit_covers_full_p2_grid():
    audit = pd.read_csv(OUT / "Stage2B_root_path_audit.csv")
    assert len(audit) == 670 * 9
    assert not audit.duplicated(["point_key", "p", "tau_star_ms"]).any()

