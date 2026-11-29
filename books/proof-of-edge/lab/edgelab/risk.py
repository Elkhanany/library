"""Risk: value at risk, expected shortfall, volatility forecasts and risk models.

Session 17 adds value at risk (VaR), expected shortfall (ES), their rolling
forecasts and the tests that backtest them. Session 18 adds volatility
forecasts, covariance estimates and risk attribution. Every loss is reported
as a positive fraction of the portfolio's value.

arch fits the GARCH models and scikit-learn the shrinkage and principal
components. This module adds the forecasts without look-ahead, the backtests
and the attribution, which no maintained library provides in this form.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st

from .returns import max_drawdown
from .simulate import bootstrap_returns, wealth_paths


# Session 17: value at risk and expected shortfall

def historical_var(returns: pd.Series, level: float = 0.99) -> float:
    """Value at risk from the empirical distribution: the loss exceeded with probability 1 − level."""
    return float(-np.quantile(returns.dropna(), 1 - level))


def historical_es(returns: pd.Series, level: float = 0.99) -> float:
    """Expected shortfall: the average loss on the days at or beyond the VaR."""
    r = returns.dropna()
    return float(-r[r <= np.quantile(r, 1 - level)].mean())


def normal_var(returns: pd.Series, level: float = 0.99) -> float:
    """VaR if returns were normal, with the sample mean and standard deviation."""
    r = returns.dropna()
    return float(-(r.mean() + st.norm.ppf(1 - level) * r.std(ddof=1)))


def normal_es(returns: pd.Series, level: float = 0.99) -> float:
    """ES if returns were normal: the mean loss beyond the normal VaR."""
    r = returns.dropna()
    tail = 1 - level
    return float(-(r.mean() - r.std(ddof=1) * st.norm.pdf(st.norm.ppf(tail)) / tail))


def rolling_var(returns: pd.Series, level: float = 0.99, window: int = 500,
                method: str = "historical") -> pd.Series:
    """A one-day-ahead VaR forecast for each day, from the `window` days before it.

    The value on day t uses returns up to day t − 1 only, so it can be
    compared with day t's return.
    """
    f = {"historical": historical_var, "normal": normal_var}[method]
    past = returns.rolling(window).apply(lambda x: f(pd.Series(x), level), raw=True)
    return past.shift(1).dropna().rename(f"{method} VaR")


def filtered_var(returns: pd.Series, level: float = 0.99, min_obs: int = 500,
                 refit_every: int = 21) -> pd.Series:
    """Filtered historical simulation: GJR-GARCH volatility times the empirical quantile of shocks.

    The model is refitted every `refit_every` days on all returns so far. Its
    one-day-ahead volatility forecast for each day uses returns up to the day
    before. The shocks are the standardized residuals of the latest fit, so
    the VaR keeps their fat tails while its scale follows current volatility.
    """
    from arch import arch_model

    pct = returns.dropna() * 100
    am = arch_model(pct, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="normal")
    out = []
    for start in range(min_obs, len(pct), refit_every):
        res = am.fit(last_obs=pct.index[start], disp="off")
        z = res.std_resid.dropna()
        q = np.quantile(z, 1 - level)
        stop = min(start + refit_every, len(pct))
        fc = res.forecast(horizon=1, start=pct.index[start - 1], reindex=False)
        sigma = np.sqrt(fc.variance["h.1"].iloc[: stop - start].to_numpy())
        var = -(res.params["mu"] + sigma * q) / 100
        out.append(pd.Series(var, index=pct.index[start:stop]))
    return pd.concat(out).rename("filtered VaR")


def breaches(returns: pd.Series, var: pd.Series) -> pd.Series:
    """True on each day whose loss exceeded that day's VaR forecast."""
    both = pd.concat({"r": returns, "var": var}, axis=1).dropna()
    return (both["r"] < -both["var"]).rename("breach")


def kupiec_test(hits: pd.Series, level: float = 0.99) -> dict:
    """Kupiec's (1995) proportion-of-failures test: is the breach rate 1 − level?

    The likelihood ratio compares the expected rate p with the observed rate
    x/n. Under the null it is chi-squared with 1 degree of freedom.
    """
    n, x, p = len(hits), int(hits.sum()), 1 - level
    observed = x / n

    def loglik(rate):
        if rate in (0.0, 1.0):
            return 0.0 if x in (0, n) else -np.inf
        return (n - x) * np.log(1 - rate) + x * np.log(rate)

    lr = -2 * (loglik(p) - loglik(observed))
    return {"days": n, "breaches": x, "expected": n * p, "rate": observed,
            "LR": lr, "p-value": float(st.chi2.sf(lr, 1))}


def christoffersen_test(hits: pd.Series) -> dict:
    """Christoffersen's (1998) independence test: do breaches cluster?

    It compares the chance of a breach after a breach with the chance after a
    quiet day. Under independence they are equal, and the likelihood ratio is
    chi-squared with 1 degree of freedom.
    """
    h = hits.astype(int).to_numpy()
    prev, curr = h[:-1], h[1:]
    n00, n01 = np.sum((prev == 0) & (curr == 0)), np.sum((prev == 0) & (curr == 1))
    n10, n11 = np.sum((prev == 1) & (curr == 0)), np.sum((prev == 1) & (curr == 1))
    p01, p11 = n01 / max(n00 + n01, 1), n11 / max(n10 + n11, 1)
    p = (n01 + n11) / (n00 + n01 + n10 + n11)

    def ll(counts_probs):
        return sum(c * np.log(q) for c, q in counts_probs if c > 0)

    lr = -2 * (ll([(n00 + n10, 1 - p), (n01 + n11, p)])
               - ll([(n00, 1 - p01), (n01, p01), (n10, 1 - p11), (n11, p11)]))
    return {"breach after a breach": p11, "breach after a quiet day": p01,
            "LR": float(lr), "p-value": float(st.chi2.sf(lr, 1))}


def drawdown_distribution(returns: pd.Series, n_days: int, n_paths: int = 2000,
                          seed: int | None = None) -> np.ndarray:
    """Maximum drawdowns of bootstrapped paths of `n_days`, as negative fractions."""
    paths = wealth_paths(bootstrap_returns(returns, n_days, n_paths, seed=seed))
    return np.array([max_drawdown(pd.Series(p)) for p in paths])
