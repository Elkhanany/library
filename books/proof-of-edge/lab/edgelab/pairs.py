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


def half_life(spread: pd.Series) -> float:
    """Days for a deviation to halve, from an AR(1) fit: ds_t = a + b * s_(t-1) + e.

    Mean reversion needs b < 0. The half-life is -ln(2) / ln(1 + b).
    Returns infinity when the spread does not revert.
    """
    s = spread.dropna()
    fit = sm.OLS(s.diff().iloc[1:], sm.add_constant(s.shift(1).iloc[1:])).fit()
    b = float(fit.params.iloc[1])
    return float(-np.log(2) / np.log(1 + b)) if -1 < b < 0 else float("inf")


def adf_pvalue(series: pd.Series) -> float:
    """Augmented Dickey–Fuller p-value. Small means stationary."""
    return float(adfuller(series.dropna())[1])


def kalman_hedge_ratio(y: pd.Series, x: pd.Series, delta: float = 1e-5) -> pd.DataFrame:
    """A hedge ratio and intercept that drift over time, estimated by a Kalman filter.

    The state is [beta, alpha], following a random walk whose variance is set
    by `delta`. Each day, y = beta * x + alpha + noise. Larger `delta` lets
    the ratio move faster. Uses pykalman.
    """
    from pykalman import KalmanFilter

    obs = np.vstack([x.to_numpy(), np.ones(len(x))]).T[:, np.newaxis, :]
    kf = KalmanFilter(n_dim_obs=1, n_dim_state=2,
                      initial_state_mean=np.zeros(2), initial_state_covariance=np.ones((2, 2)),
                      transition_matrices=np.eye(2),
                      transition_covariance=delta / (1 - delta) * np.eye(2),
                      observation_matrices=obs, observation_covariance=1.0)
    means, _ = kf.filter(y.to_numpy())
    return pd.DataFrame(means, index=y.index, columns=["hedge_ratio", "intercept"])
