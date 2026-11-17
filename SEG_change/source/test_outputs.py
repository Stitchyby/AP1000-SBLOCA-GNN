from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"


def test_result_shape_and_unique_keys() -> None:
    frame = pd.read_csv(OUT / "SEG_change_all_points.csv")
    assert len(frame) == 638 * 3
    assert set(frame.scheme) == {"SEG-0", "SEG-A", "SEG-B"}
    assert not frame.duplicated(["point_key", "scheme"]).any()


def test_seg0_regression_and_successful_residuals() -> None:
    regression = pd.read_csv(OUT / "SEG0_oldSEG_regression.csv")
    assert regression.status_match.all()
    assert regression.relative_G_difference.abs().max() < 2e-6
    assert regression.relative_Pc_difference.abs().max() < 2e-6
    frame = pd.read_csv(OUT / "SEG_change_all_points.csv")
    internal = frame[frame.status.eq("OK")]
    assert internal.critical_residual_log.abs().max() < 2e-6
    success = frame[frame.status.isin(["OK", "OK_NO_INTERNAL_FLASH"])]
    assert success.pressure_residual_normalized.abs().max() < 2e-6


def test_unified_quality_and_no_flash_invariance() -> None:
    frame = pd.read_csv(OUT / "SEG_change_all_points.csv")
    internal = frame[frame.status.eq("OK")].copy()
    expected = internal.F_L * internal.N_c * internal.xE_c
    assert np.allclose(internal.x_c, expected, rtol=2e-11, atol=1e-13)
    noflash = frame[frame.status.eq("OK_NO_INTERNAL_FLASH")]
    spread = noflash.groupby("point_key").G.agg(lambda x: x.max() - x.min())
    assert (spread < 1e-8).all()


def test_requested_l31_and_failure_counts() -> None:
    l31 = pd.read_csv(OUT / "L3_1_21point_predictions.csv")
    assert len(l31) == 21
    failures = pd.read_csv(OUT / "failure_details.csv")
    counts = failures.groupby("facility").size().to_dict()
    assert counts == {"L3-1": 2, "Marviken": 10}


def test_marviken_experiment_table_reconciles() -> None:
    table = pd.read_csv(OUT / "Marviken_experiment_metrics.csv")
    assert len(table) == 11
    assert table.n_total.sum() == 546
    assert table.SEG_0_n_success.sum() == 546
    assert table.SEG_A_n_success.sum() == 546
    assert table.SEG_B_n_success.sum() == 536
    assert table.L_over_D.notna().all()
    assert np.allclose(table.L_over_D, table.L_channel_m / table.D_m)
    md = (OUT / "Marviken_experiment_metrics_CN.md").read_text(encoding="utf-8")
    assert "| 实验 | D/mm | L/mm | L/D |" in md
