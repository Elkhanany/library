"""Factor regressions with statsmodels: beta, alpha and their uncertainty.

Alpha is the intercept of a regression on a stated set of factors. Change the
factors and alpha changes. Every result here therefore names its model.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import statsmodels.api as sm

CAPM = ["mkt_rf"]
FF3 = ["mkt_rf", "smb", "hml"]
FF5 = ["mkt_rf", "smb", "hml", "rmw", "cma"]
FF5_MOM = FF5 + ["mom"]


def to_monthly(returns: pd.Series | pd.DataFrame):
    """Compound daily simple returns into calendar-month returns."""
    return (1 + returns).resample("ME").prod() - 1


def factor_regression(returns: pd.Series, factors: pd.DataFrame,
                      model: list[str] = CAPM, hac_lags: int = 5, zero_cost: bool = False):
    """Regress excess returns on factor returns, with Newey–West standard errors.

    `returns` are the asset's simple returns. `factors` comes from
    data.load_factors and must include `rf`. The regression is

        r - rf = alpha + sum(beta_k * factor_k) + error.

    Set `zero_cost=True` for a long–short spread, which costs nothing to hold
    and is already an excess return: rf is then not subtracted.

    Newey–West (HAC) errors allow for heteroskedasticity and autocorrelation
    up to `hac_lags` periods. Returns a fitted statsmodels results object.
    """
    df = factors.join(returns.rename("ret"), how="inner").dropna()
    y = df["ret"] if zero_cost else df["ret"] - df["rf"]
    X = sm.add_constant(df[model])
    return sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags})


def summarize(results, periods: int = 252) -> pd.DataFrame:
    """Coefficients, t-statistics and 95% intervals, with alpha annualized.

    Alpha is multiplied by `periods` (252 for daily data, 12 for monthly).
    Betas are unitless and left as they are.
    """
    ci = results.conf_int()
    table = pd.DataFrame({
        "estimate": results.params,
        "t_stat": results.tvalues,
        "ci_low": ci[0],
        "ci_high": ci[1],
    })
    table.loc["const", ["estimate", "ci_low", "ci_high"]] *= periods
    table = table.rename(index={"const": "alpha (annual)"})
    table.attrs["r_squared"] = results.rsquared
    table.attrs["n"] = int(results.nobs)
    return table


def treynor_mazuy(returns: pd.Series, factors: pd.DataFrame, hac_lags: int = 3):
    """CAPM plus a squared market term, to detect option-like payoffs.

    A strategy that sells upside (a covered call) or sells crash insurance
    (a short put) earns a premium and has a negative coefficient on the
    squared market return. Leave that term out and the linear model blends
    the premium and the convexity cost into alpha and beta, so the CAPM alpha
    can be biased in either direction.
    """
    df = factors.join(returns.rename("ret"), how="inner").dropna().copy()
    df["mkt_rf_sq"] = df["mkt_rf"] ** 2
    y = df["ret"] - df["rf"]
    X = sm.add_constant(df[["mkt_rf", "mkt_rf_sq"]])
    return sm.OLS(y, X).fit(cov_type="HAC", cov_kwds={"maxlags": hac_lags})


def variance_split(results) -> dict:
    """How much of the variance the factors explain, and how much is the asset's own."""
    explained = float(results.rsquared)
    return {"systematic": explained, "idiosyncratic": 1 - explained,
            "residual_vol_daily": float(np.sqrt(results.mse_resid))}
