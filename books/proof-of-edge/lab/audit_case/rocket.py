"""Rocket Momentum: hold the five strongest of ten leading stocks, rebalanced daily.

This file is a teaching case for Session 14. It imitates a strategy you might
find on GitHub, flaws included. Do not fix it here; audit it from the
notebook, and fix your own copy.
"""

import numpy as np
import pandas as pd

UNIVERSE = ["NVDA", "AVGO", "AMD", "META", "TSLA", "AAPL", "MSFT", "AMZN", "NFLX", "LLY"]
LOOKBACK = 5   # tuned: the best of 1 to 60 days in our backtests


def positions(returns: pd.DataFrame, lookback: int = LOOKBACK) -> pd.DataFrame:
    """Equal weights in the five stocks with the highest recent return."""
    momentum = (1 + returns).rolling(lookback).apply(np.prod, raw=True) - 1
    top = momentum.rank(axis=1, ascending=False) <= 5
    return top.astype(float) / 5


def backtest(returns: pd.DataFrame, lookback: int = LOOKBACK) -> pd.Series:
    """Daily strategy returns."""
    return (positions(returns, lookback) * returns).sum(axis=1)
