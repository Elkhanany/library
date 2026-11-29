"""Known-answer and coverage tests for the statistics module."""

import numpy as np
import pandas as pd
import pytest

from edgelab.stats import (bonferroni_z, breakeven_win_rate, expected_value,
                           sharpe, sharpe_standard_error, years_to_prove)


def test_expected_value_and_breakeven():
    assert expected_value(0.55, 1.2, 1.0) == pytest.approx(0.21)
    assert breakeven_win_rate(1.2, 1.0) == pytest.approx(1 / 2.2)
    assert expected_value(breakeven_win_rate(1.2, 1.0, 0.05), 1.2, 1.0, 0.05) == pytest.approx(0)


def test_sharpe_formula():
    r = pd.Series([0.01, -0.005] * 50)
    expected = r.mean() / r.std(ddof=1) * np.sqrt(252)
    assert sharpe(r) == pytest.approx(expected)


def test_standard_error_covers_truth():
    # 300 samples of 4 years of normal daily returns with a true Sharpe of 1.
    rng = np.random.default_rng(0)
    true_sr, n = 1.0, 1008
    mu, sigma = true_sr * 0.16 / 252, 0.16 / np.sqrt(252)
    hits = 0
    for _ in range(300):
        r = pd.Series(rng.normal(mu, sigma, n))
        hits += abs(sharpe(r) - true_sr) < 1.96 * sharpe_standard_error(r)
    assert 0.90 <= hits / 300 <= 0.99


def test_years_to_prove_and_bonferroni():
    assert bonferroni_z(1) == pytest.approx(1.959964, abs=1e-5)
    assert years_to_prove(0.04, 0.08) == pytest.approx((1.959964 * 2) ** 2, rel=1e-4)
    assert bonferroni_z(20) > bonferroni_z(1)


def test_years_to_prove_has_the_power_it_claims():
    # Simulate many samples of that length: the share that clears z is the power.
    rng = np.random.default_rng(1)
    alpha, te = 0.10, 0.10  # an information ratio of 1
    for power in (0.5, 0.8):
        years = years_to_prove(alpha, te, power=power)
        n = int(round(years * 252))
        draws = rng.normal(alpha / 252, te / np.sqrt(252), (2000, n))
        t = draws.mean(axis=1) / (te / np.sqrt(252) / np.sqrt(n))
        assert (t > 1.96).mean() == pytest.approx(power, abs=0.03)


# Session 17: autocorrelation and the √T rule

def ar1(n, rho, seed):
    rng = np.random.default_rng(seed)
    e = rng.normal(0, 0.01, n)
    x = np.empty(n)
    x[0] = e[0]
    for t in range(1, n):
        x[t] = rho * x[t - 1] + e[t]
    return pd.Series(x)


def test_vol_scales_with_root_t_only_without_autocorrelation():
    from edgelab.stats import vol_scaling

    independent = vol_scaling(ar1(20000, 0.0, 10), horizons=(1, 5, 20))
    trending = vol_scaling(ar1(20000, 0.3, 11), horizons=(1, 5, 20))
    assert independent.loc[20, "variance ratio"] == pytest.approx(1.0, abs=0.1)
    assert independent.loc[20, "p-value"] > 0.05
    # For AR(1), the long-horizon variance ratio tends to (1 + rho)/(1 - rho) = 1.86.
    assert trending.loc[20, "variance ratio"] == pytest.approx(1.86, abs=0.25)
    assert trending.loc[20, "p-value"] < 0.001


def test_lo_sharpe_is_the_usual_one_without_autocorrelation():
    from edgelab.stats import lo_sharpe

    out = lo_sharpe(ar1(20000, 0.0, 12) + 0.002, periods=12)
    assert out["Lo-adjusted"] == pytest.approx(out["usual"], rel=0.05)
    trending = lo_sharpe(ar1(20000, 0.3, 13) + 0.002, periods=12)
    assert trending["Lo-adjusted"] < 0.8 * trending["usual"]
