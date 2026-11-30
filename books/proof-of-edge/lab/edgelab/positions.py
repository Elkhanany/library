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


def scale_forecast(raw: pd.Series | pd.DataFrame, target: float = 10.0,
                   cap: float = 20.0) -> pd.Series | pd.DataFrame:
    """Scale a raw forecast so its average absolute value is `target`, then cap it.

    This is Robert Carver's convention: a forecast of +10 is an average long,
    +20 a strong one, and nothing goes beyond ±`cap`. The scalar on each date
    is `target` divided by the mean absolute forecast up to and including that
    date, pooled across every column. It never uses a later value, so the
    scaled forecast on a date is known on that date.
    """
    frame = raw.to_frame() if isinstance(raw, pd.Series) else raw
    absolute = frame.abs()
    total = absolute.sum(axis=1).cumsum()
    count = absolute.notna().sum(axis=1).cumsum()
    scalar = target / (total / count)
    scaled = frame.mul(scalar, axis=0).clip(-cap, cap)
    return scaled.iloc[:, 0] if isinstance(raw, pd.Series) else scaled


def buffered(target: pd.Series, width: float) -> pd.Series:
    """Trade only when the target leaves a band of ±`width` around the current position.

    When it does, trade to the near edge of the band, not all the way to the
    target. Small changes in the target then cost nothing, and large ones are
    still followed.
    """
    out = np.empty(len(target))
    position = np.nan
    for i, t in enumerate(target.to_numpy(float)):
        if np.isnan(t):
            out[i] = position
            continue
        if np.isnan(position):
            position = t
        elif t > position + width:
            position = t - width
        elif t < position - width:
            position = t + width
        out[i] = position
    return pd.Series(out, index=target.index, name=target.name)


def turnover(weights: pd.Series | pd.DataFrame, periods: int = 252) -> float:
    """Capital traded per year, as a multiple of the capital: the mean absolute change in weight, annualized."""
    frame = weights.to_frame() if isinstance(weights, pd.Series) else weights
    return float(frame.diff().abs().sum(axis=1).iloc[1:].mean() * periods)


def continuous_trend(prices: pd.DataFrame, lookback: int = 12, vol_target: float = 0.10,
                     max_leverage: float = 2.0, rf: pd.Series | None = None,
                     cap: float = 20.0) -> tuple[pd.Series, pd.DataFrame]:
    """Candidate B with a continuous position instead of a long-or-short sign.

    The raw forecast for each asset is its past `lookback`-month return
    divided by its annualized volatility. It is scaled with `scale_forecast`,
    so a forecast of 10 holds the same position as Candidate B's +1, and 20
    holds twice as much. Everything else matches `signals.tsmom`: monthly
    rebalancing, each asset scaled to `vol_target`, equal weights, gross
    exposure capped at `max_leverage`, and weights that earn the next month.
    """
    from .signals import month_end

    daily = prices.pct_change()
    monthly_px = month_end(prices)
    monthly = monthly_px.pct_change()
    if rf is not None:
        monthly = monthly.sub(rf.reindex(monthly.index).fillna(0.0), axis=0)
    past = monthly_px.pct_change(lookback)
    vol = daily.rolling(252).std().resample("ME").last() * np.sqrt(252)
    forecast = scale_forecast((past / vol).where(past.notna() & vol.notna()), cap=cap)
    raw = forecast / 10.0 * (vol_target / vol) / prices.shape[1]
    gross = raw.abs().sum(axis=1)
    weights = raw.mul(np.minimum(1.0, max_leverage / gross), axis=0)
    returns = (weights.shift(1) * monthly).sum(axis=1, min_count=1)
    valid = weights.shift(1).notna().all(axis=1)
    return returns[valid].rename("continuous trend"), weights.dropna(how="any")
