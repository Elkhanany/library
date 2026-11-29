"""Known-answer tests for the ledger and returns. No network needed."""

import numpy as np
import pandas as pd
import pytest

from edgelab.ledger import Ledger, buy_and_hold
from edgelab.returns import (drawdown, max_drawdown, money_weighted_return,
                             time_weighted_return, total_return)


def test_ledger_arithmetic():
    led = Ledger()
    led.deposit("2020-01-02", 1_000)
    led.buy("2020-01-02", "SPY", 3, 300, fee=1)
    assert led.cash == pytest.approx(99)
    led.dividend("2020-03-20", "SPY", 1.5)
    assert led.cash == pytest.approx(103.5)
    assert led.equity({"SPY": 310}) == pytest.approx(103.5 + 930)


def test_cannot_overspend():
    led = Ledger()
    led.deposit("2020-01-02", 100)
    with pytest.raises(ValueError):
        led.buy("2020-01-02", "SPY", 1, 300)


def _prices_with_dividend():
    # A dividend of 2 on day 3, with the close falling by exactly the dividend.
    idx = pd.date_range("2020-01-01", periods=5, freq="B", name="date")
    close = pd.Series([100.0, 102.0, 100.0, 103.0, 104.0], index=idx)
    div = pd.Series([0, 0, 2.0, 0, 0], index=idx)
    # Yahoo-style adjustment: scale every close before the ex-date by 1 - D / C_prev.
    factor = pd.Series(1.0, index=idx)
    factor.iloc[:2] = 1 - 2.0 / 102.0
    return pd.DataFrame({"close": close, "dividends": div, "adj_close": close * factor})


def test_reinvested_ledger_matches_adjusted_close():
    prices = _prices_with_dividend()
    _, daily = buy_and_hold(prices, "X", deposit=10_000, fractional=True)
    assert total_return(daily["equity"]) == pytest.approx(total_return(prices["adj_close"]), abs=1e-12)


def test_time_weighted_return_ignores_deposits():
    idx = pd.date_range("2020-01-01", periods=3, freq="D")
    equity = pd.Series([100.0, 110.0, 149.0], index=idx)   # +10%, then -10% and a deposit of 50 at the close
    flows = pd.Series([100.0, 0.0, 50.0], index=idx)
    assert time_weighted_return(equity, flows) == pytest.approx(1.1 * 0.9 - 1)


def test_money_weighted_return_single_deposit():
    flows = pd.Series([100.0], index=[pd.Timestamp("2020-01-01")])
    r = money_weighted_return(flows, 121.0, "2022-01-01")
    assert r == pytest.approx(0.10, abs=1e-3)


def test_deposit_mid_period_keeps_twr_equal_to_buy_and_hold():
    prices = _prices_with_dividend()
    _, base = buy_and_hold(prices, "X", deposit=10_000, fractional=True)
    _, more = buy_and_hold(prices, "X", deposit=10_000, fractional=True,
                           deposits={prices.index[3]: 5_000})
    assert time_weighted_return(more["equity"], more["flow"]) == pytest.approx(
        time_weighted_return(base["equity"], base["flow"]), abs=1e-12)


def test_deposit_must_fall_on_a_trading_day():
    # A deposit dated on a weekend used to vanish without an error.
    prices = _prices_with_dividend()
    with pytest.raises(ValueError):
        buy_and_hold(prices, "X", deposit=10_000, deposits={"2020-01-04": 5_000})


def test_drawdown():
    equity = pd.Series([100.0, 120.0, 90.0, 130.0])
    assert max_drawdown(equity) == pytest.approx(-0.25)
    assert drawdown(equity).iloc[-1] == 0
