"""Signals: filter lag, the variance-ratio test, and strategies that cannot see the future."""

import numpy as np
import pandas as pd
import pytest

from edgelab.signals import reversal, sma, sma_lag, tsmom, variance_ratio


def test_sma_lags_a_ramp_by_half_its_window():
    ramp = pd.Series(np.arange(100, dtype=float))
    for n in (5, 20, 50):
        assert (ramp - sma(ramp, n)).dropna().unique() == pytest.approx([sma_lag(n)])


def test_sma_matches_talib():
    talib = pytest.importorskip("talib")
    x = pd.Series(np.random.default_rng(1).normal(100, 5, 300))
    np.testing.assert_allclose(sma(x, 20).to_numpy(), talib.SMA(x.to_numpy(), 20), equal_nan=True)


def test_variance_ratio_sees_mean_reversion():
    rng = np.random.default_rng(2)
    walk = pd.Series(np.cumsum(rng.normal(0, 0.01, 3000)))
    ar = np.zeros(3000)
    for t in range(1, 3000):
        ar[t] = 0.5 * ar[t - 1] + rng.normal(0, 0.01)
    assert abs(variance_ratio(walk, 5)["ratio"] - 1) < 0.15
    assert variance_ratio(pd.Series(ar), 5)["ratio"] < 0.6


def _prices(n_days=900, seed=3, drift=(0.0005, -0.0005)):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2015-01-01", periods=n_days)
    r = np.column_stack([rng.normal(d, 0.01, n_days) for d in drift])
    return pd.DataFrame(100 * np.cumprod(1 + r, axis=0), index=idx, columns=["UP", "DOWN"])


def test_tsmom_goes_with_the_trend():
    # Drift of 0.2% a day, about 50% a year, against 1% daily noise: the trend dominates.
    _, w = tsmom(_prices(drift=(0.002, -0.002)))
    assert (w["UP"].iloc[-6:] > 0).all() and (w["DOWN"].iloc[-6:] < 0).all()


def test_tsmom_does_not_look_ahead():
    p = _prices()
    _, w1 = tsmom(p)
    changed = p.copy()
    changed.iloc[-30:] *= 3          # rewrite the last 30 days
    _, w2 = tsmom(changed)
    cutoff = p.index[-30] - pd.offsets.MonthEnd(1)
    pd.testing.assert_frame_equal(w1.loc[:cutoff], w2.loc[:cutoff])


def test_reversal_costs_scale_with_turnover():
    p = _prices(seed=4, drift=(0.0, 0.0))
    gross, turnover = reversal(p, cost_bps=0)
    net, _ = reversal(p, cost_bps=10)
    assert (gross - net).mean() == pytest.approx(turnover.shift(1).dropna().mean() * 0.001, rel=0.05)
