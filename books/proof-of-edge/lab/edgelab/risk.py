"""Risk: value at risk, expected shortfall, volatility forecasts and risk models.

Sessions 17 and 18 build this module. The two functions below are its
contract with later sessions. Both report a loss as a positive fraction of
the portfolio's value.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def historical_var(returns: pd.Series, level: float = 0.99) -> float:
    """Value at risk from the empirical distribution: the loss exceeded with probability 1 − level."""
    return float(-np.quantile(returns.dropna(), 1 - level))


def historical_es(returns: pd.Series, level: float = 0.99) -> float:
    """Expected shortfall: the average loss on the days at or beyond the VaR."""
    r = returns.dropna()
    return float(-r[r <= np.quantile(r, 1 - level)].mean())
