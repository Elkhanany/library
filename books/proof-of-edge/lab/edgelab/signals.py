"""Technical signals as time-series features, and two candidate strategies built from them.

Every technical indicator is a function of past prices. This module treats
each one as a feature to be tested, not a pattern to be believed.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

TREND_UNIVERSE = ["SPY", "EFA", "TLT", "GLD", "DBC"]
SECTORS = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]


def sma(prices: pd.Series, n: int) -> pd.Series:
    """Simple moving average of the last n values."""
    return prices.rolling(n).mean()


def sma_lag(n: int) -> float:
    """How many periods a simple moving average lags a straight-line trend: (n - 1) / 2."""
    return (n - 1) / 2


def variance_ratio(log_prices: pd.Series, lags: int) -> dict:
    """Lo–MacKinlay variance-ratio test of a random walk, with robust standard errors.

    The ratio compares the variance of `lags`-period returns with `lags` times
    the variance of one-period returns. It is 1 for a random walk, above 1
    for trending prices and below 1 for mean-reverting prices.
    """
    from arch.unitroot import VarianceRatio

    vr = VarianceRatio(log_prices.dropna().to_numpy(), lags=lags)
    return {"lags": lags, "ratio": float(vr.vr), "stat": float(vr.stat), "pvalue": float(vr.pvalue)}


def month_end(prices: pd.DataFrame) -> pd.DataFrame:
    """Last price of each calendar month."""
    return prices.resample("ME").last()


def tsmom(prices: pd.DataFrame, lookback: int = 12, vol_target: float = 0.10,
          max_leverage: float = 2.0, rf: pd.Series | None = None,
          long_only: bool = False) -> tuple[pd.Series, pd.DataFrame]:
    """Time-series momentum: in each asset, long if its past-year return is positive, short if not.

    Monthly rebalancing. Each asset is scaled to `vol_target` annual
    volatility, measured on the past 12 months of daily returns, and the
    assets are equally weighted. The sleeve's gross exposure is capped at
    `max_leverage`. Weights are set at each month end and earn the next
    month's return, so no signal uses information from its own holding period.

    Pass `rf`, the monthly risk-free return, to get excess returns: each
    position then earns its asset's return over cash, which is what a
    long-short sleeve adds to a portfolio that would otherwise hold cash.

    Set `long_only=True` for the passive benchmark: the same assets and the
    same volatility scaling, always long. The difference between the two is
    what the trend signal itself adds.

    Returns the monthly strategy returns and the weights.
    """
    daily = prices.pct_change()
    monthly_px = month_end(prices)
    monthly = monthly_px.pct_change()
    if rf is not None:
        monthly = monthly.sub(rf.reindex(monthly.index).fillna(0.0), axis=0)
    past = monthly_px.pct_change(lookback)
    vol = daily.rolling(252).std().resample("ME").last() * np.sqrt(252)
    direction = 1.0 if long_only else np.sign(past)
    raw = direction * (vol_target / vol) / prices.shape[1]
    raw = raw.where(past.notna())
    gross = raw.abs().sum(axis=1)
    weights = raw.mul(np.minimum(1.0, max_leverage / gross), axis=0)
    returns = (weights.shift(1) * monthly).sum(axis=1, min_count=1)
    valid = weights.shift(1).notna().all(axis=1)
    return returns[valid].rename("trend"), weights.dropna(how="any")


def trend_feature(prices: pd.DataFrame, lookback: int = 12, vol_target: float = 0.10,
                  rf: pd.Series | None = None) -> pd.DataFrame:
    """The trend signal and the return it tries to predict, one row per month and asset.

    `signal` is the sign of the asset's past `lookback`-month return, known at
    the end of the previous month. `next_return` is the month's excess return
    of a position sized to `vol_target` volatility at that same month end.
    Each row therefore pairs a signal with the return that came after it.
    """
    monthly_px = month_end(prices)
    monthly = monthly_px.pct_change()
    if rf is not None:
        monthly = monthly.sub(rf.reindex(monthly.index).fillna(0.0), axis=0)
    vol = prices.pct_change().rolling(252).std().resample("ME").last() * np.sqrt(252)
    signal = np.sign(monthly_px.pct_change(lookback)).shift(1)
    scaled = monthly * (vol_target / vol).shift(1)
    table = pd.DataFrame({"signal": signal.stack(), "next_return": scaled.stack()}).dropna()
    table.index.names = ["date", "asset"]
    return table


def feature_regression(table: pd.DataFrame):
    """Pooled OLS of `next_return` on `signal`, with standard errors clustered by month.

    The assets in one month share the same shocks, so their rows are not
    independent. Clustering by month counts each month once.
    """
    import statsmodels.api as sm

    months = pd.factorize(table.index.get_level_values("date"))[0]
    X = sm.add_constant(table["signal"])
    return sm.OLS(table["next_return"], X).fit(cov_type="cluster", cov_kwds={"groups": months})


def reversal(prices: pd.DataFrame, cost_bps: float = 0.0) -> tuple[pd.Series, pd.Series]:
    """Weekly cross-sectional reversal: buy last week's losers, sell last week's winners.

    Each Friday, weights are the negative of each asset's weekly return minus
    the cross-sectional average, scaled so the long side and the short side
    each total 100% of capital. They earn the next week's return. `cost_bps`
    is charged on every dollar traded, in basis points.

    Returns the weekly net returns and the weekly turnover.
    """
    weekly = prices.resample("W-FRI").last().pct_change()
    demeaned = weekly.sub(weekly.mean(axis=1), axis=0)
    weights = -demeaned.div(demeaned.abs().sum(axis=1), axis=0) * 2
    gross = (weights.shift(1) * weekly).sum(axis=1, min_count=1)
    turnover = weights.diff().abs().sum(axis=1)
    net = gross - turnover.shift(1) * cost_bps / 10_000
    valid = weights.shift(1).notna().all(axis=1) & weights.shift(2).notna().all(axis=1)
    return net[valid].rename("reversal"), turnover[valid]
