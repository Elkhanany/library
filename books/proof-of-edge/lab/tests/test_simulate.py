"""Checks that the simulators produce what their models promise."""

import numpy as np
import pandas as pd
import pytest

from edgelab.returns import growth_decomposition
from edgelab.simulate import bootstrap_returns, gbm_returns, leveraged, wealth_paths


def test_gbm_growth_is_mu_minus_half_variance():
    # 40 paths of 100 years: the standard error of the growth rate is about 0.003.
    r = gbm_returns(0.08, 0.20, 252 * 100, 40, seed=3).ravel()
    g = growth_decomposition(pd.Series(r))
    assert g["log_growth"] == pytest.approx(0.08 - 0.02, abs=0.01)
    assert g["log_growth"] == pytest.approx(g["approximation"], abs=0.003)


def test_bootstrap_draws_only_real_days():
    data = pd.Series(np.random.default_rng(0).normal(0, 0.01, 500))
    paths = bootstrap_returns(data, 250, 20, seed=1)
    assert paths.shape == (20, 250)
    assert np.isin(paths, data.to_numpy()).all()


def test_wealth_paths_start_at_start():
    w = wealth_paths(np.array([[0.1, -0.1]]), start=100)
    np.testing.assert_allclose(w, [[100, 110, 99]])


def test_leverage_decays_in_a_choppy_market():
    r = pd.Series([0.10, -0.10])
    assert (1 + leveraged(r, 2)).prod() == pytest.approx(1.2 * 0.8)
    assert (1 + leveraged(r, 2)).prod() < (1 + r).prod()


def test_leverage_pays_interest_on_the_borrowed_part():
    r = pd.Series([0.01, 0.01])
    rf = pd.Series([0.0002, 0.0002])
    # 3x borrows 2 units at the risk-free rate; 1x borrows nothing.
    assert leveraged(r, 3, rf).iloc[0] == pytest.approx(0.03 - 2 * 0.0002)
    assert leveraged(r, 1, rf).iloc[0] == pytest.approx(0.01)
