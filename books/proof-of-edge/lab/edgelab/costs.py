"""What trading costs, how much a strategy can hold, and two backtest engines checked against each other.

Costs come in three layers: the spread you cross, the slippage between the
price you saw and the price you got, and market impact, which grows with
the size of your trade relative to what the market trades.
"""

from __future__ import annotations

import contextlib
import io

import numpy as np
import pandas as pd


def spread_cost(turnover: pd.Series, half_spread_bps: float) -> pd.Series:
    """Cost of crossing the spread: each dollar traded pays half the bid-ask spread."""
    return turnover * half_spread_bps / 10_000


def square_root_impact(trade_value: float, daily_volume_value: float,
                       daily_vol: float, y: float = 1.0) -> float:
    """Market impact as a fraction of the trade: y * sigma_daily * sqrt(Q / V).

    Q is the dollar size of the trade and V the dollar volume the market
    trades in a day. The square-root law is an empirical regularity found in
    many markets; y is of order 1 and differs by market and trader.
    """
    return y * daily_vol * np.sqrt(trade_value / daily_volume_value)


def net_returns(gross: pd.Series, turnover: pd.Series, cost_per_dollar: float) -> pd.Series:
    """Returns after charging `cost_per_dollar` on the turnover that produced them."""
    return gross - turnover.reindex(gross.index).fillna(0.0) * cost_per_dollar


def breakeven_cost(gross: pd.Series, turnover: pd.Series) -> float:
    """The cost per dollar traded at which the average net return is zero."""
    return float(gross.mean() / turnover.reindex(gross.index).fillna(0.0).mean())


def impact_shares(traded_fraction, daily_vol, daily_volume_value) -> np.ndarray:
    """Each asset's share of a strategy's total impact cost, at any size."""
    tau, sigma, v = (np.atleast_1d(np.asarray(x, dtype=float))
                     for x in (traded_fraction, daily_vol, daily_volume_value))
    cost = tau * sigma * np.sqrt(tau / v)
    return cost / cost.sum()


def capacity(annual_edge: float, rebalances_per_year: float, traded_fraction,
             daily_vol, daily_volume_value, y: float = 1.0,
             share_of_edge: float = 0.5) -> float:
    """Assets under management at which impact costs take `share_of_edge` of the edge.

    The last three arguments are one number per asset, or one number for a
    single asset. Each rebalance trades `traded_fraction` of the assets in
    each asset. The impact on asset i is y * sigma_i * sqrt(AUM * tau_i / V_i)
    per dollar traded, so the annual cost, as a share of AUM, is the sum over
    assets of rebalances * tau_i * y * sigma_i * sqrt(AUM * tau_i / V_i).
    Setting that equal to `share_of_edge` * `annual_edge` and solving gives
    sqrt(AUM) = s * E / sum(rebalances * tau_i * y * sigma_i * sqrt(tau_i / V_i)).
    """
    tau, sigma, v = (np.atleast_1d(np.asarray(x, dtype=float))
                     for x in (traded_fraction, daily_vol, daily_volume_value))
    per_root_dollar = (rebalances_per_year * tau * y * sigma * np.sqrt(tau / v)).sum()
    return float((share_of_edge * annual_edge / per_root_dollar) ** 2)


def crossover_position(close: pd.Series, fast: int, slow: int) -> pd.Series:
    """1 when the fast moving average is above the slow one, else 0, decided at the close."""
    return (close.rolling(fast).mean() > close.rolling(slow).mean()).astype(float)


def vectorized_backtest(close: pd.Series, position: pd.Series, fee: float = 0.0) -> pd.Series:
    """Equity of $1 that holds `position` from the close it was decided at.

    A position decided at today's close earns tomorrow's return, so it is
    shifted one day. A fee is charged on every change in position.
    """
    r = close.pct_change().fillna(0.0)
    held = position.shift(1).fillna(0.0)
    traded = position.diff().abs().fillna(position.abs())
    return (1 + held * r - traded.shift(1).fillna(0.0) * fee).cumprod()


def vectorbt_backtest(close: pd.Series, position: pd.Series, fee: float = 0.0,
                      cash: float = 1_000_000.0) -> pd.Series:
    """The same rule run in vectorbt, which fills each order at that bar's close."""
    import vectorbt as vbt

    entries = (position > 0) & (position.shift(1, fill_value=0) == 0)
    exits = (position == 0) & (position.shift(1, fill_value=0) > 0)
    pf = vbt.Portfolio.from_signals(close, entries, exits, fees=fee, init_cash=cash, freq="1D")
    return pf.value() / cash


def backtesting_py_backtest(prices: pd.DataFrame, fast: int, slow: int, fee: float = 0.0,
                            cash: float = 1_000_000.0) -> pd.Series:
    """The same rule as an event-driven strategy in backtesting.py, filled at the close.

    backtesting.py steps through the bars one at a time, as a live system
    would. `trade_on_close=True` fills at the signal bar's close, matching the
    other two engines. It buys whole shares only.
    """
    from backtesting import Backtest, Strategy

    class Cross(Strategy):
        def init(self):
            close = pd.Series(self.data.Close)
            self.fast = self.I(lambda: close.rolling(fast).mean().to_numpy())
            self.slow = self.I(lambda: close.rolling(slow).mean().to_numpy())

        def next(self):
            above = self.fast[-1] > self.slow[-1]
            if above and not self.position:
                self.buy()
            elif not above and self.position:
                self.position.close()

    ohlc = prices.rename(columns=str.capitalize)[["Open", "High", "Low", "Close", "Volume"]]
    bt = Backtest(ohlc, Cross, cash=cash, commission=fee, trade_on_close=True, exclusive_orders=True)
    with contextlib.redirect_stderr(io.StringIO()):     # silence its progress bar
        stats = bt.run()
    return stats["_equity_curve"]["Equity"] / cash
