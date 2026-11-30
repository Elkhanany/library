"""Known-answer tests for value at risk, expected shortfall and the risk models."""

import numpy as np
import pandas as pd
import pytest
from scipy import stats as st

from edgelab import risk as K


def normal_days(n, seed=0, sigma=0.01):
    rng = np.random.default_rng(seed)
    return pd.Series(rng.normal(0, sigma, n), index=pd.bdate_range("2000-01-03", periods=n))


# Session 17

def test_var_and_es_of_normal_returns():
    # For a normal distribution, the 99% VaR is 2.326 sigma and the ES 2.665 sigma.
    r = normal_days(400_000)
    z, es = st.norm.ppf(0.99), st.norm.pdf(st.norm.ppf(0.01)) / 0.01
    for f, k in [(K.historical_var, z), (K.normal_var, z), (K.historical_es, es), (K.normal_es, es)]:
        assert f(r, 0.99) == pytest.approx(0.01 * k, rel=0.02)


def test_breaches_on_normal_data_match_the_expected_rate():
    r = normal_days(6000, seed=1)
    hits = K.breaches(r, K.rolling_var(r, 0.99, window=500))
    assert len(hits) == 5500
    assert 0.007 < hits.mean() < 0.013
    assert K.kupiec_test(hits, 0.99)["p-value"] > 0.05


def test_kupiec_on_a_hand_computed_case():
    # 5 breaches in 250 days at 99%:
    # LR = -2[245 ln 0.99 + 5 ln 0.01] + 2[245 ln 0.98 + 5 ln 0.02] = 1.9568.
    hits = pd.Series([True] * 5 + [False] * 245)
    out = K.kupiec_test(hits, 0.99)
    assert out["LR"] == pytest.approx(1.9568, abs=1e-4)
    assert out["p-value"] == pytest.approx(0.1618, abs=1e-4)


def test_christoffersen_sees_clustered_breaches():
    rng = np.random.default_rng(2)
    scattered = pd.Series(rng.random(2000) < 0.02)
    clustered = pd.Series(np.zeros(2000, dtype=bool))
    for start in range(100, 2000, 200):
        clustered.iloc[start:start + 4] = True
    assert K.christoffersen_test(scattered)["p-value"] > 0.05
    assert K.christoffersen_test(clustered)["p-value"] < 0.001


def test_filtered_var_does_not_look_ahead():
    r = normal_days(800, seed=3)
    before = K.filtered_var(r, min_obs=500, refit_every=100)
    changed = r.copy()
    changed.iloc[650:] *= 5
    after = K.filtered_var(changed, min_obs=500, refit_every=100)
    # Forecasts for days up to 650 use returns up to day 649 only.
    assert np.allclose(before.iloc[:151], after.iloc[:151])
    assert not np.allclose(before.iloc[151:], after.iloc[151:])


def test_drawdowns_of_a_series_that_only_rises_are_zero():
    r = pd.Series(np.full(300, 0.001))
    assert np.all(K.drawdown_distribution(r, 250, n_paths=20, seed=0) == 0)


# Session 18

def test_garch_recovers_a_simulated_model():
    from arch import arch_model

    # omega 0.05, alpha 0.10, beta 0.85: persistence 0.95, long-run variance 1 (percent squared).
    sim = arch_model(None, vol="GARCH", p=1, q=1).simulate([0.0, 0.05, 0.10, 0.85], 8000, burn=500)
    r = pd.Series(sim["data"].to_numpy() / 100)
    out = K.garch_summary(K.garch_fit(r, asymmetric=False, dist="normal"))
    assert out["persistence"] < 1
    assert out["persistence"] == pytest.approx(0.95, abs=0.03)
    assert out["long-run vol (annual)"] == pytest.approx(r.std() * np.sqrt(252), rel=0.15)


def test_principal_components_reproduce_the_covariance():
    rng = np.random.default_rng(4)
    x = pd.DataFrame(rng.multivariate_normal(np.zeros(4), np.diag([4.0, 2.0, 1.0, 0.5]) + 0.3, 500))
    shares, loadings = K.principal_components(x)
    variances = shares * np.trace(x.cov())
    rebuilt = loadings.to_numpy() @ np.diag(variances) @ loadings.to_numpy().T
    assert np.allclose(rebuilt, x.cov().to_numpy())
    assert shares.sum() == pytest.approx(1.0)


def test_shrinkage_beats_the_sample_covariance_with_few_observations():
    rng = np.random.default_rng(5)
    # 20 assets and 30 days: fewer than two observations per asset.
    n = 20
    true = 0.2 * np.ones((n, n)) + 0.8 * np.eye(n)
    errors = {"sample": [], "shrunk": []}
    for _ in range(30):
        x = pd.DataFrame(rng.multivariate_normal(np.zeros(n), true, 30))
        errors["sample"].append(np.linalg.norm(x.cov().to_numpy() - true))
        errors["shrunk"].append(np.linalg.norm(K.shrunk_cov(x)[0].to_numpy() - true))
    assert np.mean(errors["shrunk"]) < 0.8 * np.mean(errors["sample"])


def test_ewma_covariance_tracks_a_constant_covariance():
    rng = np.random.default_rng(6)
    true = np.array([[1.0, 0.6], [0.6, 2.0]]) * 1e-4
    x = pd.DataFrame(rng.multivariate_normal([0, 0], true, 20000), columns=["a", "b"])
    est = K.ewma_cov(x, lam=0.999)
    assert np.allclose(est.to_numpy(), true, atol=0.25e-4)


def test_factor_risk_shares_add_up_to_one():
    import statsmodels.api as sm

    rng = np.random.default_rng(7)
    f = pd.DataFrame(rng.normal(0, 0.01, (1000, 2)), columns=["m", "s"])
    y = 1.2 * f["m"] - 0.5 * f["s"] + rng.normal(0, 0.005, 1000)
    shares = K.factor_risk_shares(sm.OLS(y, sm.add_constant(f)).fit())
    assert shares.sum() == pytest.approx(1.0)
    assert shares["m"] > shares["s"] > 0


def test_orthogonalized_returns_are_uncorrelated_with_what_explained_them():
    rng = np.random.default_rng(8)
    existing = pd.DataFrame(rng.normal(0, 0.01, (500, 2)), columns=["a", "b"])
    y = (0.001 + 0.8 * existing["a"] + rng.normal(0, 0.01, 500)).rename("y")
    out = K.orthogonalize(y, existing)
    assert abs(out.corr(existing["a"])) < 1e-10 and abs(out.corr(existing["b"])) < 1e-10
    assert out.mean() == pytest.approx(0.001 + 0.0, abs=0.002)


def test_tail_correlations_are_biased_even_when_the_truth_is_constant():
    rng = np.random.default_rng(9)
    x = pd.DataFrame(rng.multivariate_normal([0, 0], [[1, 0.5], [0.5, 1]], 200_000), columns=["a", "b"])
    out = K.conditional_correlations(x, "a").loc["b"]
    assert out["all days"] == pytest.approx(0.5, abs=0.01)
    assert out["worst days"] < 0.3 and out["best days"] < 0.3
    assert out["worst days"] == pytest.approx(out["best days"], abs=0.03)
