"""Relative value: cointegration tests, mean-reversion speed and a time-varying hedge ratio.

Two prices can be highly correlated and still drift apart forever.
Cointegration is the stronger property a pairs trade needs: some combination
of the two prices is stationary, so its deviations come back.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller, coint
from statsmodels.tsa.vector_ar.vecm import coint_johansen


def engle_granger(y: pd.Series, x: pd.Series) -> dict:
    """Engle–Granger test, with the hedge ratio from regressing y on x.

    The null hypothesis is no cointegration. A small p-value is evidence
    that the spread y - beta * x is stationary.
    """
    t_stat, pvalue, _ = coint(y, x)
    fit = sm.OLS(y, sm.add_constant(x)).fit()
    return {"t_stat": float(t_stat), "pvalue": float(pvalue),
            "hedge_ratio": float(fit.params.iloc[1]), "intercept": float(fit.params.iloc[0])}


def johansen(prices: pd.DataFrame, lags: int = 1) -> pd.DataFrame:
    """Johansen trace test for the number of cointegrating relations.

    Each row tests "at most r relations". Reject it when the trace statistic
    exceeds the 95% critical value.
    """
    res = coint_johansen(prices, det_order=0, k_ar_diff=lags)
    return pd.DataFrame({"trace": res.lr1, "crit_95": res.cvt[:, 1],
                         "reject": res.lr1 > res.cvt[:, 1]},
                        index=[f"r <= {i}" for i in range(prices.shape[1])])


def reversion(spread: pd.Series) -> dict:
    """The pull back to the mean, from an AR(1) fit: ds_t = a + b * s_(t-1) + e.

    Mean reversion needs b < 0, and the half-life of a deviation is then
    -ln(2) / ln(1 + b) periods. The t-statistic of b is the Dickey–Fuller
    statistic. Under the null of a unit root it does not follow the normal
    distribution, so compare it with a unit-root test, not with -1.96. A
    half-life means something only after that test rejects a unit root.
    """
    s = spread.dropna()
    fit = sm.OLS(s.diff().iloc[1:], sm.add_constant(s.shift(1).iloc[1:])).fit()
    b = float(fit.params.iloc[1])
    life = float(-np.log(2) / np.log(1 + b)) if -1 < b < 0 else float("inf")
    return {"b": b, "t_stat": float(fit.tvalues.iloc[1]), "half_life": life}


def adf_pvalue(series: pd.Series) -> float:
    """Augmented Dickey–Fuller p-value. Small means stationary.

    Use it on a series you did not fit: a price, a return, or a spread whose
    hedge ratio was fixed in advance. On a spread whose hedge ratio was
    estimated from the same data, its p-values are too small. Use the
    Engle–Granger p-value from `coint` there.
    """
    return float(adfuller(series.dropna())[1])


def random_walk_pairs(n: int, trials: int = 200, seed: int = 0) -> dict:
    """What the tests report on pairs of independent random walks, which are never cointegrated.

    For each trial, the hedge ratio is estimated by regression, as in the
    Engle–Granger test. Returns how often `coint` and a plain ADF test of
    the fitted spread reject at 5%, how often `reversion` finds a finite
    half-life, and the median of those half-lives.
    """
    rng = np.random.default_rng(seed)
    coint_rejects, adf_rejects, lives = 0, 0, []
    for _ in range(trials):
        y = pd.Series(np.cumsum(rng.normal(0, 0.01, n)))
        x = pd.Series(np.cumsum(rng.normal(0, 0.01, n)))
        eg = engle_granger(y, x)
        spread = y - eg["hedge_ratio"] * x
        coint_rejects += eg["pvalue"] < 0.05
        adf_rejects += adf_pvalue(spread) < 0.05
        lives.append(reversion(spread)["half_life"])
    lives = np.array(lives)
    finite = lives[np.isfinite(lives)]
    return {"trials": trials, "coint rejects at 5%": coint_rejects / trials,
            "plain ADF rejects at 5%": adf_rejects / trials,
            "finite half-life": len(finite) / trials,
            "median finite half-life": float(np.median(finite))}


def kalman_hedge_ratio(y: pd.Series, x: pd.Series, delta: float = 1e-5) -> pd.DataFrame:
    """A hedge ratio and intercept that drift over time, estimated by a Kalman filter.

    The state is [beta, alpha], following a random walk. Each day,
    y = beta * x + alpha + noise, with the noise variance fixed at 1.
    `delta` sets the variance of the state's daily step relative to that
    noise: only the ratio matters. Larger `delta` lets the ratio move faster.

    The estimate for day t uses day t's prices. A trading signal for day t
    must use the estimate from day t - 1. Uses pykalman.
    """
    from pykalman import KalmanFilter

    obs = np.vstack([x.to_numpy(), np.ones(len(x))]).T[:, np.newaxis, :]
    kf = KalmanFilter(n_dim_obs=1, n_dim_state=2,
                      initial_state_mean=np.zeros(2), initial_state_covariance=np.eye(2),
                      transition_matrices=np.eye(2),
                      transition_covariance=delta / (1 - delta) * np.eye(2),
                      observation_matrices=obs, observation_covariance=1.0)
    means, _ = kf.filter(y.to_numpy())
    return pd.DataFrame(means, index=y.index, columns=["hedge_ratio", "intercept"])
