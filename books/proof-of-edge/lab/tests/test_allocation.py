import numpy as np
import pandas as pd

from edgelab import allocation as A


def returns(n=240, seed=0):
    """Three holdings with known volatilities and correlations, monthly."""
    rng = np.random.default_rng(seed)
    cov = np.array([[0.0020, 0.0006, 0.0001],
                     [0.0006, 0.0010, 0.0000],
                     [0.0001, 0.0000, 0.0003]])
    x = rng.multivariate_normal([0.008, 0.005, 0.002], cov, n)
    return pd.DataFrame(x, columns=["a", "b", "c"],
                        index=pd.date_range("2000-01-31", periods=n, freq="ME"))


def test_risk_contributions_sum_to_total_risk():
    x = returns()
    cov = x.cov()
    w = pd.Series({"a": 0.5, "b": 0.3, "c": 0.2})
    rc = A.risk_contributions(w, cov)
    assert np.isclose(rc.sum(), np.sqrt(w @ cov @ w), rtol=1e-12)


def test_risk_parity_equalizes_contributions():
    x = returns()
    w = pd.Series(A.methods()["risk parity"].fit(x).weights_, index=x.columns)
    share = A.risk_contributions(w, x.cov())
    share = share / share.sum()
    assert np.allclose(share, 1 / 3, atol=1e-3)


def test_two_asset_minimum_variance_matches_the_closed_form():
    x = returns()[["a", "b"]]
    s = x.cov()
    closed = (s.loc["b", "b"] - s.loc["a", "b"]) / (s.loc["a", "a"] + s.loc["b", "b"] - 2 * s.loc["a", "b"])
    w = A.methods()["min variance"].fit(x).weights_
    assert abs(w[0] - closed) < 1e-4


def test_skfolio_max_sharpe_matches_cvxpy():
    x = returns()
    w_sk = A.methods()["max Sharpe"].fit(x).weights_
    w_cp = A.tangency(x.mean(), x.cov())
    assert np.allclose(w_sk, w_cp.to_numpy(), atol=1e-3)


def test_black_litterman_follows_the_confidence_of_its_view():
    x = returns()
    cov = x.cov()
    w_mkt = pd.Series({"a": 0.6, "b": 0.4, "c": 0.0})
    P, Q = np.array([[0.0, 0.0, 1.0]]), np.array([0.01])
    pi = 3.0 * cov @ w_mkt
    vague, _ = A.black_litterman(cov, w_mkt, 3.0, P, Q, np.array([[1e6]]))
    sure, _ = A.black_litterman(cov, w_mkt, 3.0, P, Q, np.array([[1e-12]]))
    assert np.allclose(vague, pi, atol=1e-8)           # no confidence: the prior survives
    assert abs(sure["c"] - 0.01) < 1e-8                # full confidence: the view wins


def test_walk_forward_trades_only_after_its_first_training_window():
    x = returns(n=100)
    oos = A.walk_forward_returns(A.methods()["equal weight"], x, train=36, test=12)
    assert oos.index[0] == x.index[36]
    assert len(oos) == 64
    assert np.allclose(oos, x.iloc[36:].mean(axis=1))
