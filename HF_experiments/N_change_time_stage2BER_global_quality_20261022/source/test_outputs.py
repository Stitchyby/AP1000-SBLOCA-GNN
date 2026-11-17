import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
DATA = ROOT / "data"


def points():
    return pd.read_csv(OUT / "Stage2BER_both_terms_all_points_666.csv", low_memory=False)


def test_scope_and_frozen_hydraulics():
    d = points()
    assert len(d) == 666 * 2 * 2
    assert d.point_key.nunique() == 666
    l3 = d[d.facility.eq("L3-1")]
    assert np.allclose(l3.K_entry, 0.23)
    assert np.allclose(l3.epsilon_m, 25e-6)
    assert set(l3.friction_mode) == {"COLEBROOK_FROM_EPSILON"}
    excluded = pd.read_csv(DATA / "excluded_marviken_test23_4points.csv")
    assert len(excluded) == 4 and not d.point_key.isin(excluded.point_key).any()


def test_both_terms_and_axial_quality_scaled():
    d = points()
    required = ["x_t_base","x_t_effective","F_L","N_H","x_E","x_LT_c","x_c","N_c",
                "critical_term_first_original","critical_term_first_modified",
                "critical_term_second_original","critical_term_second_modified"]
    d = d[d.status.eq("OK_INTERNAL_FLASH")].dropna(subset=required)
    phi = np.where(d.model.eq("2B-E"), d.Phi_E, d.Phi_R)
    assert np.allclose(d.x_LT_c, phi*d.N_H*d.x_E, rtol=2e-10, atol=2e-12)
    assert np.allclose(d.x_c, phi*d.F_L*d.N_H*d.x_E, rtol=2e-10, atol=2e-12)
    assert np.allclose(d.x_t_base, d.F_L*d.N_H*d.x_E, rtol=2e-10, atol=2e-12)
    assert np.allclose(d.x_t_effective, phi*d.x_t_base, rtol=2e-10, atol=2e-12)
    assert np.allclose(d.N_c, phi*d.N_H, rtol=2e-10, atol=2e-12)
    assert np.allclose(d.critical_term_first_modified, phi*d.critical_term_first_original, rtol=2e-10, atol=2e-12)
    assert np.allclose(d.critical_term_second_modified, phi*d.critical_term_second_original, rtol=2e-10, atol=2e-12)


def test_baseline_and_candidate_selection():
    d = points()
    base = d[d.tau_star_ms.eq(0) & d.status.eq("OK_INTERNAL_FLASH")]
    assert np.allclose(base.loc[base.model.eq("2B-E"),"Phi_E"],1)
    assert np.allclose(base.loc[base.model.eq("2B-R_p2"),"Phi_R"],1)
    s = pd.read_csv(OUT / "Stage2BER_both_terms_training_selection.csv")
    picked = dict(zip(s.loc[s.selected,"model"],s.loc[s.selected,"tau_star_ms"]))
    assert set(picked) == {"2B-E", "2B-R_p2"}
    assert all(value in {0.0,0.1,0.25,0.5,0.75,1.0,1.5,2.0,3.0,5.0,10.0,11.0,12.0,13.0,14.0,15.0}
               for value in picked.values())


def test_success_acceptance_and_manifest():
    metrics = pd.read_csv(OUT / "Stage2BER_both_terms_metrics.csv")
    s = pd.read_csv(OUT / "Stage2BER_both_terms_training_selection.csv")
    for row in s[s.selected].itertuples():
        candidate = metrics[(metrics.model.eq(row.model)) & metrics.tau_star_ms.eq(row.tau_star_ms)]
        assert (candidate.success_rate_applicable_pct == 100).all()
    acc = pd.read_csv(OUT / "Stage2BER_both_terms_acceptance.csv")
    assert acc.GO.all()
    manifest = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["formal21_used"] is False
    assert manifest["Marviken_Test23_used"] is False
    assert manifest["L31_K_entry"] == 0.23
    assert set(manifest["selected"]) == {"2B-E", "2B-R_p2"}
