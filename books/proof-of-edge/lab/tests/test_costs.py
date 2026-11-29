"""Cost formulas and three backtest engines that must agree."""

import numpy as np
import pandas as pd
import pytest

from edgelab.costs import (backtesting_py_backtest, breakeven_cost, capacity, crossover_position,
                           net_returns, square_root_impact, vectorbt_backtest, vectorized_backtest)


def test_square_root_impact():
    # Trading 1% of daily volume in a stock with 2% daily volatility costs 0.2%.
    assert square_root_impact(1e6, 1e8, 0.02) == pytest.approx(0.002)


def test_capacity_round_trips():
    aum = capacity(annual_edge=0.04, rebalances_per_year=12, traded_fraction=0.5,
                   daily_vol=0.015, daily_volume_value=5e8)
    per_trade = square_root_impact(aum * 0.5, 5e8, 0.015)
    assert 12 * 0.5 * per_trade == pytest.approx(0.5 * 0.04)


def test_capacity_sums_impact_across_assets():
    tau, vol, volume = [0.1, 0.05], [0.01, 0.02], [5e9, 2e7]
    aum = capacity(annual_edge=0.02, rebalances_per_year=12, traded_fraction=tau,
                   daily_vol=vol, daily_volume_value=volume)
    cost = sum(12 * t * square_root_impact(aum * t, v, s) for t, s, v in zip(tau, vol, volume))
    assert cost == pytest.approx(0.5 * 0.02)
    # Each asset alone would allow more than the sleeve as a whole.
    alone = [capacity(0.02, 12, t, s, v) for t, s, v in zip(tau, vol, volume)]
    assert aum < min(alone)


def test_breakeven_cost():
    gross = pd.Series([0.002, 0.001, 0.003])
    turnover = pd.Series([1.0, 1.0, 1.0])
    c = breakeven_cost(gross, turnover)
    assert net_returns(gross, turnover, c).mean() == pytest.approx(0.0)


def _prices(n=750, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2018-01-01", periods=n)
    close = pd.Series(100 * np.cumprod(1 + rng.normal(0.0003, 0.012, n)), idx)
    return pd.DataFrame({"open": close, "high": close, "low": close, "close": close, "volume": 1e6})


@pytest.mark.parametrize("fee", [0.0, 0.001])
def test_three_engines_agree(fee):
    pytest.importorskip("vectorbt")
    pytest.importorskip("backtesting")
    p = _prices()
    pos = crossover_position(p["close"], 20, 50)
    ours = vectorized_backtest(p["close"], pos, fee)
    vbt = vectorbt_backtest(p["close"], pos, fee)
    bt = backtesting_py_backtest(p, 20, 50, fee)
    assert vbt.iloc[-1] == pytest.approx(ours.iloc[-1], rel=0.003)
    assert bt.iloc[-1] == pytest.approx(ours.iloc[-1], rel=0.003)
