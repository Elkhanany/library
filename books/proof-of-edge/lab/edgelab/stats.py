"""Edge and its uncertainty: expected value, the Sharpe ratio and how sure you can be."""

from __future__ import annotations

import numpy as np
import pandas as pd
from arch.bootstrap import StationaryBootstrap
from scipy import stats as st

from .simulate import block_size

TRADING_DAYS = 252


def expected_value(p_win: float, avg_win: float, avg_loss: float, cost: float = 0.0) -> float:
    """Expected profit per trade. `avg_loss` is a positive number."""
    return p_win * avg_win - (1 - p_win) * avg_loss - cost


def breakeven_win_rate(avg_win: float, avg_loss: float, cost: float = 0.0) -> float:
    """The win rate at which expected value is zero, after cost."""
    return (avg_loss + cost) / (avg_win + avg_loss)


def _excess(returns: pd.Series, rf=0.0) -> pd.Series:
    if isinstance(rf, pd.Series):
        rf = rf.reindex(returns.index).fillna(0.0)
    return (returns - rf).dropna()


def sharpe(returns: pd.Series, rf=0.0, periods: int = TRADING_DAYS) -> float:
    """Annualized Sharpe ratio: mean excess return over its volatility, times sqrt(periods)."""
    ex = _excess(returns, rf)
    return float(ex.mean() / ex.std(ddof=1) * np.sqrt(periods))


def sharpe_standard_error(returns: pd.Series, rf=0.0, periods: int = TRADING_DAYS) -> float:
    """Standard error of the annualized Sharpe ratio, allowing for skew and fat tails.

    Uses Mertens (2002): Var(SR) = (1 + SR^2/2 - skew*SR + (kurt - 3)/4 * SR^2) / n,
    on per-period values, then scales to annual. It assumes returns are not
    autocorrelated; bootstrap_sharpe relaxes that.
    """
    ex = _excess(returns, rf)
    n = len(ex)
    sr = ex.mean() / ex.std(ddof=1)
    skew = st.skew(ex)
    kurt = st.kurtosis(ex, fisher=False)
    var = (1 + 0.5 * sr ** 2 - skew * sr + (kurt - 3) / 4 * sr ** 2) / n
    return float(np.sqrt(var * periods))


def sharpe_t_stat(returns: pd.Series, rf=0.0) -> float:
    """Per-period Sharpe times sqrt(n). Equals annual Sharpe times sqrt(years)."""
    ex = _excess(returns, rf)
    return float(ex.mean() / ex.std(ddof=1) * np.sqrt(len(ex)))


def bootstrap_sharpe(returns: pd.Series, rf=0.0, periods: int = TRADING_DAYS,
                     reps: int = 2000, seed: int | None = None,
                     block: float | None = None) -> dict:
    """Sharpe ratio with a stationary-bootstrap standard error and 95% interval.

    The bootstrap keeps runs of consecutive days together, so it respects
    volatility clustering and fat tails without a formula for either.
    """
    ex = _excess(returns, rf)
    bs = StationaryBootstrap(block or block_size(ex), ex.to_numpy(), seed=seed)

    def sr(x):
        return x.mean() / x.std(ddof=1) * np.sqrt(periods)

    draws = bs.apply(sr, reps).ravel()
    low, high = np.percentile(draws, [2.5, 97.5])
    return {"sharpe": float(sr(ex.to_numpy())), "se": float(draws.std(ddof=1)),
            "ci_low": float(low), "ci_high": float(high)}


def bonferroni_z(n_tests: int, level: float = 0.05) -> float:
    """Two-sided critical z after a Bonferroni correction for `n_tests` tries."""
    return float(st.norm.ppf(1 - level / (2 * n_tests)))


def years_to_prove(alpha: float, tracking_error: float, z: float = 1.96,
                   power: float = 0.5) -> float:
    """Years of data before a true alpha clears the bar z with probability `power`.

    T = ((z + z_power) * TE / alpha)^2, where z_power is the normal quantile of
    `power`. At the default power of 0.5, z_power is 0: T is the point where
    the expected t-statistic just reaches z, so half of all samples of that
    length would still miss it. Use power=0.8 for the usual design standard.
    """
    return ((z + st.norm.ppf(power)) * tracking_error / alpha) ** 2


# Session 17: autocorrelation and the √T rule

def lo_sharpe(returns: pd.Series, rf=0.0, periods: int = 12, lags: int | None = None) -> dict:
    """The annual Sharpe ratio with Lo's (2002) correction for autocorrelation.

    The usual annual Sharpe ratio multiplies the per-period ratio by √q, where
    q = `periods`. That assumes no autocorrelation. Lo replaces √q with

        η(q) = q / sqrt(q + 2 Σ_{k=1}^{q−1} (q − k) ρ_k),

    where ρ_k is the k-th autocorrelation. Positive autocorrelation makes the
    usual figure too high, negative too low. `lags` limits the sum to the
    first few autocorrelations, which are the best measured.
    """
    from statsmodels.tsa.stattools import acf

    ex = _excess(returns, rf)
    q = periods
    k_max = q - 1 if lags is None else min(lags, q - 1)
    rho = acf(ex.to_numpy(), nlags=k_max, fft=False)[1:]
    eta = q / np.sqrt(q + 2 * sum((q - k) * rho[k - 1] for k in range(1, k_max + 1)))
    per_period = ex.mean() / ex.std(ddof=1)
    return {"usual": float(per_period * np.sqrt(q)), "Lo-adjusted": float(per_period * eta),
            "scale used": float(np.sqrt(q)), "scale corrected": float(eta)}


def vol_scaling(returns: pd.Series, horizons=(1, 5, 21, 63), periods: int = TRADING_DAYS) -> pd.DataFrame:
    """Does volatility grow with √T? Annualized volatility measured at several horizons.

    For each horizon h, returns are summed over non-overlapping blocks of h
    periods and annualized with √(periods / h). If returns are independent,
    every horizon gives the same figure. The variance ratio is the squared
    ratio to the one-period figure, and its p-value is arch's Lo–MacKinlay
    test, robust to changing volatility.
    """
    from arch.unitroot import VarianceRatio

    logr = np.log1p(returns.dropna())
    base = logr.std(ddof=1) * np.sqrt(periods)
    rows = {}
    for h in horizons:
        blocks = logr.groupby(np.arange(len(logr)) // h).sum()
        blocks = blocks.iloc[:-1] if len(logr) % h else blocks
        vol = blocks.std(ddof=1) * np.sqrt(periods / h)
        p = np.nan if h == 1 else float(VarianceRatio(logr.cumsum().to_numpy(), lags=h).pvalue)
        rows[h] = {"annualized vol": vol, "variance ratio": (vol / base) ** 2, "p-value": p}
    return pd.DataFrame(rows).T.rename_axis("horizon")
