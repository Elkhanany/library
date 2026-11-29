"""From forecast to position: volatility estimates, volatility targeting and buffering.

Session 16 builds this module. The two functions below are its contract with
later sessions: Session 20 holds SPY at a target volatility as one of the
three simple alternatives.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def ewma_vol(returns: pd.Series, span: int = 32, periods: int = 252) -> pd.Series:
    """Annualized volatility from an exponentially weighted mean of squared returns.

    This is the RiskMetrics estimator. A span of 32 days matches its decay
    factor of 0.94 for daily data. Each value uses returns up to and
    including its own date.
    """
    return np.sqrt((returns ** 2).ewm(span=span, min_periods=span).mean() * periods)


def vol_targeted(returns: pd.Series, target_vol: float, rf: pd.Series | float = 0.0,
                 span: int = 32, max_leverage: float = 2.0,
                 periods: int = 252) -> tuple[pd.Series, pd.Series]:
    """Hold an asset at a target volatility, rebalanced every period.

    The weight is target_vol divided by the EWMA volatility at the previous
    close, capped at `max_leverage`. The rest of the capital earns `rf`. A
    weight above 1 borrows at `rf`. Returns the total returns and the weights.
    """
    vol = ewma_vol(returns, span, periods)
    weight = (target_vol / vol).clip(upper=max_leverage).shift(1)
    rf = rf.reindex(returns.index).fillna(0.0) if isinstance(rf, pd.Series) else rf
    out = weight * returns + (1 - weight) * rf
    keep = weight.notna()
    return out[keep].rename("vol_targeted"), weight[keep].rename("weight")
