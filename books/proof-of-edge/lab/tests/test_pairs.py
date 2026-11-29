"""Cointegration tools on pairs whose relation is known."""

import numpy as np
import pandas as pd
import pytest

from edgelab.pairs import engle_granger, half_life, johansen, kalman_hedge_ratio


def _pair(cointegrated=True, n=2000, seed=5):
    rng = np.random.default_rng(seed)
    x = np.cumsum(rng.normal(0, 1, n)) + 100
    if cointegrated:
        e = np.zeros(n)
        for t in range(1, n):
            e[t] = 0.9 * e[t - 1] + rng.normal(0, 1)
        y = 2.0 * x + 5 + e
    else:
        y = np.cumsum(rng.normal(0, 1, n)) + 100
    idx = pd.bdate_range("2015-01-01", periods=n)
    return pd.Series(y, idx, name="y"), pd.Series(x, idx, name="x")


def test_engle_granger_finds_a_real_pair():
    y, x = _pair(True)
    eg = engle_granger(y, x)
    assert eg["pvalue"] < 0.01
    assert eg["hedge_ratio"] == pytest.approx(2.0, abs=0.02)


def test_engle_granger_rejects_independent_walks():
    y, x = _pair(False)
    assert engle_granger(y, x)["pvalue"] > 0.05


def test_johansen_counts_one_relation():
    y, x = _pair(True)
    table = johansen(pd.concat([y, x], axis=1))
    assert table["reject"].tolist() == [True, False]


def test_half_life_of_an_ar1():
    rng = np.random.default_rng(6)
    s = np.zeros(20000)
    for t in range(1, 20000):
        s[t] = 0.9 * s[t - 1] + rng.normal()
    assert half_life(pd.Series(s)) == pytest.approx(np.log(2) / -np.log(0.9), rel=0.1)


def test_kalman_tracks_the_hedge_ratio():
    y, x = _pair(True)
    est = kalman_hedge_ratio(y, x)
    assert est["hedge_ratio"].iloc[-200:].mean() == pytest.approx(2.0, abs=0.1)
