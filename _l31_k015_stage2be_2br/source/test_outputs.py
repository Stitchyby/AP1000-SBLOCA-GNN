import json
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
DATA = ROOT / "data"


def points():
    return pd.read_csv(OUT / "L31_K015_all_points_2BE_2BR_p2.csv", low_memory=False)


def test_scope_and_hydraulics():
    d = points()
    assert len(d) == 2 * 16 * 30
    assert d.point_key.nunique() == 30
    assert np.allclose(d.K_entry, 0.15)
    assert np.allclose(d.epsilon_m, 25e-6)
    assert set(d.friction_mode) == {"COLEBROOK_FROM_EPSILON"}


def test_derivative_only_closure():
    d = points()
    required = ["x_t", "F_L", "N_H", "x_E", "x_LT_c", "N_c", "tau_res_s", "rho_l0_kgm3", "L_dev", "G_c_kgm2s"]
    d = d[d.status.str.startswith("OK_")].dropna(subset=required)
    assert len(d) > 0
    assert np.allclose(d.x_t, d.F_L*d.N_H*d.x_E, rtol=2e-10, atol=2e-12)
    assert np.allclose(d.x_LT_c, d.N_H*d.x_E, rtol=2e-10, atol=2e-12)
    phi = np.where(d.model.eq("2B-E"), d.Phi_E, d.Phi_R)
    assert np.allclose(d.N_c, d.N_H*phi, rtol=2e-10, atol=2e-12)
    assert np.allclose(d.tau_res_s, d.rho_l0_kgm3*d.L_dev/d.G_c_kgm2s, rtol=2e-10, atol=2e-12)


def test_baseline_selection_and_counts():
    d = points()
    base = d[d.tau_star_ms.eq(0) & d.status.str.startswith("OK_")]
    assert np.allclose(base.loc[base.model.eq("2B-E"), "Phi_E"], 1)
    assert np.allclose(base.loc[base.model.eq("2B-R_p2"), "Phi_R"], 1)
    s = pd.read_csv(OUT / "L31_K015_training_selection.csv")
    picked = dict(zip(s.loc[s.selected, "model"], s.loc[s.selected, "tau_star_ms"]))
    assert picked == {"2B-E": 5.0, "2B-R_p2": 2.0}
    assert (s.loc[s.selected, "n_total"] == 21).all()
    assert (s.loc[s.selected, "n_success"] == 21).all()


def test_manifest_and_formal_scope():
    m = json.loads((OUT / "manifest.json").read_text(encoding="utf-8"))
    assert m["K_entry"] == 0.15
    assert m["formal21_used"] is False
    assert m["selected"] == {"2B-E": 5.0, "2B-R_p2": 2.0}
    inp = pd.read_csv(DATA / "L31_later30_inputs_K015.csv")
    assert len(inp) == 30 and np.allclose(inp.K_entry, 0.15)
