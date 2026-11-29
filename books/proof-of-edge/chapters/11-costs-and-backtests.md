# Session 11: Execution, costs, capacity and realistic backtests

In this session, you ask whether an edge survives the act of trading it. You run one rule in three backtest engines: your own vectorized code, vectorbt and the event-driven backtesting.py. You check that all three agree before trusting any of them. Then you charge Candidate B for every dollar it trades and test Candidate A as a fund you could actually have bought. Finally, you estimate how much money each could manage before its own trades erase its edge.

The question for the account: *what is left of each candidate's edge after the costs of owning it?*

## Objectives

- Describe what a fill is, and when a backtest's assumed fill is realistic.
- Run one rule in a vectorized engine and an event-driven engine, and reconcile them to within a stated tolerance.
- Model costs as spread plus market impact, and compute a strategy's break-even cost.
- Compare a paper factor portfolio with an investable fund that tracks the same idea.
- Estimate capacity with the square-root impact law.

## Before you begin

- Complete Session 10.
- Allow about 2 to 3 hours.
- You create `edgelab/costs.py`.
- The notebook is `notebooks/s11_costs.py`.

## What a backtest assumes about fills

Every backtest assumes a price at which each trade happened. That price is a claim about the past, and it can be wrong.

- A **market order** trades immediately against the best available quote. A buyer pays the **ask**, a seller receives the **bid**, and the difference is the **spread**. Crossing it costs half the spread on each trade, compared with the midpoint.
- A **limit order** sets the worst acceptable price. It may not fill at all.
- A **market-on-close order** joins the exchange's closing auction, which sets the official close. For a liquid ETF, a fill at the close is realistic, provided the order was sent before the exchange's cutoff, a few minutes before the close.

This workshop's rules decide at the close and earn the next day's return. A rule that decides from the close and also fills at that same close is assuming a decision made in no time. For the slow rules in this workshop, that error is small, and market-on-close orders make it nearly true. For fast rules it is not small, as Session 14 shows.

Beyond the spread, a large order moves the price against itself. That is **market impact**. An empirical regularity found in many markets, the **square-root law**, says the impact of an order is about:

impact ≈ Y · σ_daily · √(Q / V)

Q is the order's dollar size, V the dollar volume the market trades in a day, σ_daily the daily volatility, and Y a constant of order 1. Doubling an order increases its cost per dollar by about 41%, not 100%.

## Write the cost module

Create `edgelab/costs.py`:

```python
import contextlib
import io

import numpy as np
import pandas as pd


def spread_cost(turnover, half_spread_bps):
    return turnover * half_spread_bps / 10_000


def square_root_impact(trade_value, daily_volume_value, daily_vol, y=1.0):
    return y * daily_vol * np.sqrt(trade_value / daily_volume_value)


def net_returns(gross, turnover, cost_per_dollar):
    return gross - turnover.reindex(gross.index).fillna(0.0) * cost_per_dollar


def breakeven_cost(gross, turnover):
    return float(gross.mean() / turnover.reindex(gross.index).fillna(0.0).mean())


def impact_shares(traded_fraction, daily_vol, daily_volume_value):
    tau, sigma, v = (np.atleast_1d(np.asarray(x, dtype=float))
                     for x in (traded_fraction, daily_vol, daily_volume_value))
    cost = tau * sigma * np.sqrt(tau / v)
    return cost / cost.sum()


def capacity(annual_edge, rebalances_per_year, traded_fraction, daily_vol,
             daily_volume_value, y=1.0, share_of_edge=0.5):
    tau, sigma, v = (np.atleast_1d(np.asarray(x, dtype=float))
                     for x in (traded_fraction, daily_vol, daily_volume_value))
    per_root_dollar = (rebalances_per_year * tau * y * sigma * np.sqrt(tau / v)).sum()
    return float((share_of_edge * annual_edge / per_root_dollar) ** 2)
```

**Turnover** is the fraction of capital traded in a period: buying 10% of the portfolio and selling another 10% is turnover of 0.2. The **break-even cost** is the cost per dollar traded at which the average net return falls to zero. Compare it with what trading actually costs: the further apart the two are, the safer the edge.

`capacity` solves the square-root law for the assets at which impact costs take a chosen share of the edge. A strategy usually trades several assets at once, and the impact costs add up. Suppose each rebalance trades a fraction τᵢ of assets A in asset i, which has daily volatility σᵢ and daily dollar volume Vᵢ. As a share of A, the annual impact cost is the sum over assets of R × τᵢ × Y·σᵢ·√(A·τᵢ/Vᵢ), where R is the number of rebalances a year. Setting that equal to a share s of the edge E and solving for A gives:

√A = s·E / Σᵢ (R × τᵢ × Y × σᵢ × √(τᵢ/Vᵢ))

For a single asset this is the same formula in fewer symbols. `impact_shares` splits the total cost by asset, which shows where capacity runs out. `test_capacity_round_trips` plugs the answer back into the impact formula and checks that the cost equals half the edge. `test_capacity_sums_impact_across_assets` does the same for two assets, and checks that the pair can hold less than either asset alone.

## Three engines, one rule

A **vectorized** backtest computes every day at once, with array arithmetic. It is fast, which makes it good for sweeping parameters, and it makes look-ahead easy to write by accident. An **event-driven** backtest steps through the bars one at a time, as a live system would. It is slower, and it makes the timing of every decision explicit.

Use both. If they disagree on a simple rule, one of them is wrong, or they assume different fills. Add a moving-average crossover rule and three ways to backtest it to `edgelab/costs.py`:

```python
def crossover_position(close, fast, slow):
    return (close.rolling(fast).mean() > close.rolling(slow).mean()).astype(float)


def vectorized_backtest(close, position, fee=0.0):
    r = close.pct_change().fillna(0.0)
    held = position.shift(1).fillna(0.0)
    traded = position.diff().abs().fillna(position.abs())
    return (1 + held * r - traded.shift(1).fillna(0.0) * fee).cumprod()


def vectorbt_backtest(close, position, fee=0.0, cash=1_000_000.0):
    import vectorbt as vbt

    entries = (position > 0) & (position.shift(1, fill_value=0) == 0)
    exits = (position == 0) & (position.shift(1, fill_value=0) > 0)
    pf = vbt.Portfolio.from_signals(close, entries, exits, fees=fee, init_cash=cash, freq="1D")
    return pf.value() / cash


def backtesting_py_backtest(prices, fast, slow, fee=0.0, cash=1_000_000.0):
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
    with contextlib.redirect_stderr(io.StringIO()):
        stats = bt.run()
    return stats["_equity_curve"]["Equity"] / cash
```

All three fill at the close of the day the signal appears. In your own engine, that is the position decided at today's close earning tomorrow's return. In vectorbt, `from_signals` fills orders at the bar's close by default. In backtesting.py, `trade_on_close=True` does the same; its default is the next bar's open. Step 1 scales Yahoo's open, high and low by the same adjustment factor as the close, adj_close / close, so that a fill at the next open would be at a real adjusted price. backtesting.py buys whole shares only, so start it with $1 million to make the rounding negligible. Its licence is the AGPL, which matters if you build a product on it.

To test the module, run:

```bash
pytest tests/test_costs.py
```

`test_three_engines_agree` runs the three engines on a simulated price series, with and without a fee, and requires them to agree within 0.3%. To run them on SPY's 50-day and 200-day averages, run Step 1. The output is similar to the following:

```
                               fee 0.00%  fee 0.05%
edgelab (vectorized)              2.3939     2.3808
vectorbt                          2.3939     2.3808
backtesting.py (event-driven)     2.3937     2.3806
Buy and hold: 3.9974  trades: 11
```

The engines agree to within 0.01%. The remaining gap is backtesting.py's whole shares. Having checked the engines, you can read the result. The crossover rule turned $1 into $2.39 with 11 trades, while holding SPY turned it into $4.00. Leaving the market when the short average dips below the long one cost far more than the crashes it avoided, over this decade.

## Charge Candidate B for its trades

Candidate B rebalances monthly. Its turnover is the change in its weights. To compute it and charge four cost levels, run Step 2. The output is similar to the following:

```
Average monthly turnover: 0.175  per year: 2.10
        mean (annual)  Sharpe
0 bps          0.0078  0.1560
5 bps          0.0067  0.1351
10 bps         0.0057  0.1141
25 bps         0.0025  0.0508
Break-even cost per dollar traded: 37.0 bps
```

The sleeve trades 2.10 times its capital a year. Its break-even cost is 37 basis points per dollar traded. Liquid ETFs cost about 1 to 5 basis points to trade, so costs reduce Candidate B's edge but do not erase it. Compare Candidate C from Session 8, which traded 274% of its capital every week.

## Candidate A as a fund you could buy

Candidate A was a paper portfolio: the most profitable fifth of US stocks, rebuilt each June, with no costs. An investor could not buy that portfolio directly. The iShares MSCI USA Quality Factor ETF (QUAL) is the closest fund you could have bought. It holds large and mid-sized US companies with high profitability, stable earnings and low debt, and charges 0.15% a year.

Before you run it, predict whether QUAL beat SPY over 2015 to 2025. Then run Step 3. The output is similar to the following:

```
       CAGR  Sharpe
QUAL 0.1285  0.6525
SPY  0.1346  0.6866

QUAL, CAPM
                estimate   t_stat  ci_low  ci_high
alpha (annual)   -0.0009  -0.0847 -0.0218   0.0200
mkt_rf            0.9558 110.9195  0.9390   0.9727

QUAL, FF5
                estimate   t_stat  ci_low  ci_high
alpha (annual)   -0.0103  -1.1115 -0.0285   0.0079
mkt_rf            0.9779 100.4146  0.9588   0.9970
smb              -0.0710  -5.6736 -0.0955  -0.0464
hml              -0.0257  -2.1832 -0.0488  -0.0026
rmw               0.1597  15.6798  0.1398   0.1797
cma               0.0023   0.1294 -0.0328   0.0375
```

QUAL compounded at 12.85% a year against SPY's 13.46%, with a lower Sharpe ratio. Its CAPM alpha was −0.09% a year. It did load on profitability, with an RMW beta of 0.16, but the exposure did not pay over this decade. The paper portfolio's lead of 1.23 points a year, from Session 7, did not reach an investor in the fund. Part of the gap is different rules: QUAL's index is not the French sort. Part is the fee and the costs of rebalancing. Part is luck. The decision only needs the total.

## How much could Candidate B manage?

To estimate the capacity of Candidate B's whole sleeve, run Step 4. It uses 2025's dollar volume and volatility for each ETF, and the share of the sleeve each ETF trades at an average rebalance. The output is similar to the following:

```
     daily dollar volume ($ millions)  daily volatility  traded per rebalance  share of impact cost
SPY                       44,779.3107            0.0123                0.0196                0.0081
EFA                        1,331.8050            0.0104                0.0306                0.0779
TLT                        3,256.1254            0.0075                0.0409                0.0558
GLD                        3,880.9306            0.0125                0.0487                0.1103
DBC                           19.1233            0.0096                0.0353                0.7479
Annual edge before costs: 0.0078  sleeve capacity: $274 million
```

At about $274 million, impact costs across the five ETFs would take half of the sleeve's edge of 0.78% a year. The commodity ETF, DBC, trades about $19 million a day, and it alone would cause 75% of the impact cost. The $100,000 account is far from that limit. Capacity matters for a fund. For you, the lesson is to add up the costs across every market a strategy trades, and to look first at the thinnest one.

## Exercises

1. Rerun Step 1 with backtesting.py's default fill at the next open, by setting `trade_on_close=False` in your copy. How much does the result change, and why?
2. Sweep the crossover's windows: fast from 10 to 50 and slow from 100 to 250. Log every result in your journal. Session 12 asks how many you tried.
3. Find Candidate B's turnover for the 3-month lookback. Is its break-even cost higher or lower than the 12-month version's?
4. Compute the impact cost of selling $100,000 of DBC in one day. Is it larger or smaller than the spread?
5. This session assumes spreads of a few basis points. Estimate DBC's spread instead, from the daily highs and lows you already have, with the estimator of Corwin and Schultz (2012). How does it compare with SPY's?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 11: three engines, costs, Candidate A as a fund, capacity"
```

## Check your understanding

1. Two backtest engines give different results for the same rule. What should you check first?

    <details><summary>Answer</summary>

    The fill assumption: at which bar's price, and which price (open or close), each engine fills an order. Then share rounding and how fees are charged. Only after those match is a remaining difference a bug.

    </details>

1. A strategy earns 4% a year before costs and trades 8 times its capital a year. What is its break-even cost per dollar traded?

    <details><summary>Answer</summary>

    0.04 / 8 = 0.005, or 50 basis points per dollar traded.

    </details>

1. Under the square-root law, an order four times larger costs how much more per dollar?

    <details><summary>Answer</summary>

    Twice as much: √4 = 2. In total dollars it costs eight times as much, because it is also four times larger.

    </details>

## Summary

- Three engines agreed on SPY's 50/200-day crossover to within 0.01%. The rule turned $1 into $2.39, against $4.00 for holding SPY.
- Candidate B trades 2.10 times its capital a year and breaks even at 37 basis points per dollar, far above the cost of trading liquid ETFs.
- QUAL, the investable version of Candidate A, compounded at 12.85% a year against SPY's 13.46%, with a CAPM alpha of −0.09%.
- Candidate B's sleeve could hold about $274 million before impact took half its edge. Its thinnest market, DBC, would cause 75% of that cost.

## Next session

In Session 12, you count your trials. You build a registry that logs every backtest, then use it with arch's tests and the deflated Sharpe ratio to ask whether anything survives the search that produced it.
