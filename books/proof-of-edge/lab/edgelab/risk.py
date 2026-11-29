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


# Session 18: volatility forecasts, covariance and risk models

def ewma_cov(returns: pd.DataFrame, lam: float = 0.94) -> pd.DataFrame:
    """RiskMetrics covariance: each day, Σ = λ·Σ + (1 − λ)·r·rᵀ, with zero mean.

    Starts from the sample covariance of the first 20 days and returns the
    estimate after the last day, per period (not annualized).
    """
    r = returns.dropna().to_numpy()
    sigma = np.cov(r[:20], rowvar=False)
    for row in r[20:]:
        sigma = lam * sigma + (1 - lam) * np.outer(row, row)
    return pd.DataFrame(sigma, index=returns.columns, columns=returns.columns)


def garch_fit(returns: pd.Series, asymmetric: bool = True, dist: str = "t"):
    """Fit GJR-GARCH(1,1), or GARCH(1,1) if `asymmetric` is False, with arch.

    Returns are scaled to percent for the optimizer. The result's parameters
    are therefore in percent units: ω in percent squared.
    """
    from arch import arch_model

    am = arch_model(returns.dropna() * 100, mean="Constant", vol="GARCH",
                    p=1, o=1 if asymmetric else 0, q=1, dist=dist)
    return am.fit(disp="off")


def garch_summary(result, periods: int = 252) -> dict:
    """Persistence and long-run volatility of a fitted GARCH or GJR model.

    Persistence is α + β + γ/2: how much of today's variance shock survives
    to tomorrow. Below 1, variance reverts to ω / (1 − persistence).
    """
    p = result.params
    persistence = p["alpha[1]"] + p["beta[1]"] + p.get("gamma[1]", 0.0) / 2
    long_run = p["omega"] / (1 - persistence) if persistence < 1 else np.inf
    return {"persistence": float(persistence),
            "half-life of a shock (days)": float(np.log(0.5) / np.log(persistence)),
            "long-run vol (annual)": float(np.sqrt(long_run * periods) / 100)}


def monthly_vol_forecasts(returns: pd.Series, min_obs: int = 500, horizon: int = 21,
                          periods: int = 252) -> pd.DataFrame:
    """Forecasts of the next `horizon` days' volatility, made at each month end.

    Three forecasters, each using data up to the month end only: GJR-GARCH
    refitted that day, EWMA with λ = 0.94, and the trailing year's standard
    deviation. `realized` is what followed. All values are annualized.
    """
    from arch import arch_model

    r = returns.dropna()
    am = arch_model(r * 100, mean="Constant", vol="GARCH", p=1, o=1, q=1, dist="t")
    month_ends = r.groupby(r.index.to_period("M")).tail(1).index
    rows = {}
    for day in month_ends:
        i = r.index.get_loc(day)
        if i < min_obs or i + horizon >= len(r):
            continue
        res = am.fit(last_obs=r.index[i + 1], disp="off")
        fc = res.forecast(horizon=horizon, start=day, reindex=False)
        rows[day] = {
            "GJR-GARCH": np.sqrt(fc.variance.iloc[0].mean() * periods) / 100,
            "EWMA": np.sqrt((r.iloc[: i + 1] ** 2).ewm(alpha=0.06).mean().iloc[-1] * periods),
            "trailing year": r.iloc[i - 251: i + 1].std() * np.sqrt(periods),
            "realized": np.sqrt((r.iloc[i + 1: i + 1 + horizon] ** 2).mean() * periods),
        }
    return pd.DataFrame(rows).T


def shrunk_cov(returns: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Ledoit–Wolf (2004) shrinkage covariance, with scikit-learn, and the shrinkage used."""
    from sklearn.covariance import LedoitWolf

    lw = LedoitWolf().fit(returns.dropna().to_numpy())
    return pd.DataFrame(lw.covariance_, index=returns.columns, columns=returns.columns), float(lw.shrinkage_)


def principal_components(returns: pd.DataFrame):
    """Principal components of returns, with scikit-learn.

    Returns the share of variance each component explains, and the loadings:
    one column per component, one row per asset.
    """
    from sklearn.decomposition import PCA

    pca = PCA().fit(returns.dropna().to_numpy())
    names = [f"PC{i + 1}" for i in range(pca.n_components_)]
    return (pd.Series(pca.explained_variance_ratio_, index=names),
            pd.DataFrame(pca.components_.T, index=returns.columns, columns=names))


def factor_risk_shares(results) -> pd.Series:
    """Split a regression's variance into each factor's share and the idiosyncratic share.

    With betas β and factor covariance Σ_f, the fitted variance is βᵀ Σ_f β.
    Factor k's share is β_k (Σ_f β)_k, so the shares add up. With an intercept
    in the regression, the fitted and residual variance add up to the total.
    """
    X = pd.DataFrame(results.model.exog, columns=results.model.exog_names).drop(columns="const")
    beta = results.params.drop("const")
    cov = X.cov()
    total = np.var(results.model.endog, ddof=1)
    shares = beta * (cov @ beta) / total
    shares["idiosyncratic"] = np.var(results.resid, ddof=1) / total
    return shares


def orthogonalize(returns: pd.Series, existing: pd.DataFrame) -> pd.Series:
    """The part of `returns` that `existing` return series do not explain: alpha plus residual."""
    import statsmodels.api as sm

    df = existing.join(returns.rename("y"), how="inner").dropna()
    fit = sm.OLS(df["y"], sm.add_constant(df.drop(columns="y"))).fit()
    return (fit.params["const"] + fit.resid).rename(f"{returns.name} orthogonalized")


def conditional_correlations(returns: pd.DataFrame, on: str, share: float = 0.1) -> pd.DataFrame:
    """Correlation of each column with `on`, on its worst days, its best days and all days.

    Selecting days by the size of a move changes the correlation you measure,
    even when the true correlation is constant (Forbes and Rigobon 2002). The
    worst and best tails are biased the same way when returns are symmetric,
    so compare them with each other, not with all days.
    """
    r = returns.dropna()
    low, high = r[on].quantile(share), r[on].quantile(1 - share)
    groups = {"worst days": r[r[on] <= low], "best days": r[r[on] >= high], "all days": r}
    return pd.DataFrame({name: g.corr()[on].drop(on) for name, g in groups.items()})
