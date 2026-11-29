"""Many possible histories: model-based paths and paths resampled from real data."""

from __future__ import annotations

import numpy as np
import pandas as pd
from arch.bootstrap import StationaryBootstrap, optimal_block_length

TRADING_DAYS = 252


def gbm_returns(mu: float, sigma: float, n_days: int, n_paths: int,
                seed: int | None = None, periods: int = TRADING_DAYS) -> np.ndarray:
    """Daily simple returns from geometric Brownian motion, shape (n_paths, n_days).

    `mu` is the annual arithmetic mean return and `sigma` the annual volatility.
    The model has no fat tails and no volatility clustering: it is the
    controlled world that real data is compared against.
    """
    rng = np.random.default_rng(seed)
    dt = 1.0 / periods
    log = (mu - 0.5 * sigma ** 2) * dt + sigma * np.sqrt(dt) * rng.standard_normal((n_paths, n_days))
    return np.expm1(log)


def block_size(returns: pd.Series) -> float:
    """The stationary-bootstrap block length that arch estimates for this series.

    For data with no autocorrelation the estimate can fall below 1, which the
    bootstrap rejects, so the result is never less than 1.
    """
    return max(1.0, float(optimal_block_length(returns.to_numpy())["stationary"].iloc[0]))


def bootstrap_returns(returns: pd.Series, n_days: int, n_paths: int,
                      seed: int | None = None, block: float | None = None) -> np.ndarray:
    """Resample real returns into new paths, shape (n_paths, n_days).

    Uses arch's stationary bootstrap, which draws blocks of consecutive days so
    that calm and turbulent stretches stay together. `n_days` cannot exceed
    the length of `returns`.
    """
    data = returns.to_numpy()
    if n_days > len(data):
        raise ValueError(f"n_days ({n_days}) is longer than the data ({len(data)}).")
    bs = StationaryBootstrap(block or block_size(returns), data, seed=seed)
    out = np.empty((n_paths, n_days))
    for i, (pos, _) in enumerate(bs.bootstrap(n_paths)):
        out[i] = pos[0][:n_days]
    return out


def wealth_paths(returns: np.ndarray, start: float = 1.0) -> np.ndarray:
    """Compound each row of returns into wealth, with `start` in the first column."""
    growth = np.cumprod(1 + returns, axis=1)
    return start * np.hstack([np.ones((returns.shape[0], 1)), growth])


def percentile_bands(paths: np.ndarray, q=(10, 50, 90)) -> pd.DataFrame:
    """Percentiles across paths at each step, one column per percentile."""
    return pd.DataFrame(np.percentile(paths, q, axis=0).T, columns=[f"p{x}" for x in q])


def leveraged(returns: pd.Series, leverage: float, rf=0.0, annual_cost: float = 0.0,
              periods: int = TRADING_DAYS) -> pd.Series:
    """Daily returns of a fund that resets to `leverage` times exposure every day.

    The fund borrows the fraction `leverage - 1` of its capital and pays the
    daily risk-free rate `rf` on it, a number or a daily Series such as
    data.load_factors()["rf"]. `annual_cost` covers fees and any spread over
    the risk-free rate, spread evenly across days.
    """
    if isinstance(rf, pd.Series):
        rf = rf.reindex(returns.index).fillna(0.0)
    return leverage * returns - (leverage - 1) * rf - annual_cost / periods
