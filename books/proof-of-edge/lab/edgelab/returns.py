"""Returns, growth rates and drawdowns, computed from prices or a ledger."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq

DAYS_PER_YEAR = 365.25
TRADING_DAYS = 252


def simple_returns(prices: pd.Series) -> pd.Series:
    """r_t = P_t / P_(t-1) - 1."""
    return prices.pct_change().dropna()


def log_returns(prices: pd.Series) -> pd.Series:
    """ln(P_t / P_(t-1)). Log returns add across time; simple returns compound."""
    return np.log(prices).diff().dropna()


def total_return(prices: pd.Series) -> float:
    """Growth from the first value to the last, as a fraction."""
    return float(prices.iloc[-1] / prices.iloc[0] - 1)


def years_between(start, end) -> float:
    return (pd.Timestamp(end) - pd.Timestamp(start)).days / DAYS_PER_YEAR


def annualize(growth: float, years: float) -> float:
    """Turn total growth over `years` into a compound annual rate."""
    return (1 + growth) ** (1 / years) - 1


def cagr(values: pd.Series) -> float:
    """Compound annual growth rate of a price or equity series, by calendar time."""
    return annualize(total_return(values), years_between(values.index[0], values.index[-1]))


def annualized_volatility(returns: pd.Series, periods: int = TRADING_DAYS) -> float:
    """Standard deviation of periodic returns, scaled by the square root of periods.

    The square-root scaling assumes returns are uncorrelated from one period to
    the next. Session 17 tests that assumption.
    """
    return float(returns.std(ddof=1) * np.sqrt(periods))


def time_weighted_return(equity: pd.Series, flows: pd.Series) -> float:
    """Growth of the account with the effect of deposits and withdrawals removed.

    `flows[t]` is money added at the close of day t, after that day's prices
    have moved, which is how the ledger invests a deposit. Each day's return is
    (equity_t - flow_t) / equity_(t-1) - 1, and the days are chained. The
    first day only opens the account.
    """
    flows = flows.reindex(equity.index, fill_value=0.0)
    daily = (equity - flows) / equity.shift(1) - 1
    return float((1 + daily.iloc[1:]).prod() - 1)


def money_weighted_return(flows: pd.Series, final_value: float, final_date) -> float:
    """The annual internal rate of return of the investor's own cash flows.

    `flows` holds deposits (positive) and withdrawals (negative), indexed by
    date. It solves final_value = sum(flow_i * (1 + r) ** years_i), where
    years_i runs from each flow to `final_date`.
    """
    flows = flows[flows != 0]
    years = np.array([years_between(d, final_date) for d in flows.index])
    amounts = flows.to_numpy()

    def gap(r):
        return final_value - np.sum(amounts * (1 + r) ** years)

    return float(brentq(gap, -0.99, 10.0))


def drawdown(equity: pd.Series) -> pd.Series:
    """Fall from the running peak, as a fraction. Zero at every new high."""
    return equity / equity.cummax() - 1


def max_drawdown(equity: pd.Series) -> float:
    return float(drawdown(equity).min())


def growth_decomposition(returns: pd.Series, periods: int = TRADING_DAYS) -> dict:
    """Arithmetic mean, volatility and compound growth of a return series, annualized.

    The compound growth rate is the mean log return. It is close to the
    arithmetic mean minus half the variance: g = mu - sigma^2 / 2. The gap is
    the volatility drag.
    """
    mu = float(returns.mean() * periods)
    sigma = float(returns.std(ddof=1) * np.sqrt(periods))
    g = float(np.log1p(returns).mean() * periods)
    return {"arithmetic": mu, "volatility": sigma, "log_growth": g,
            "approximation": mu - sigma ** 2 / 2, "drag": mu - g}
