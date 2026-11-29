# %% [markdown]
# # Session 11: Execution, costs, capacity and realistic backtests

# %%
import numpy as np
import pandas as pd

from edgelab import costs as C
from edgelab import data, factors as F, signals as SG
from edgelab import returns as R
from edgelab import stats as S

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: Three engines, one rule

# %%
spy = data.load_prices("SPY")
close = spy["adj_close"]
pos = C.crossover_position(close, 50, 200)
prices = spy[["open", "high", "low", "close", "volume"]].assign(close=close, open=close, high=close, low=close)
rows = {}
for fee in (0.0, 0.0005):
    rows[f"fee {fee:.2%}"] = {
        "edgelab (vectorized)": C.vectorized_backtest(close, pos, fee).iloc[-1],
        "vectorbt": C.vectorbt_backtest(close, pos, fee).iloc[-1],
        "backtesting.py (event-driven)": C.backtesting_py_backtest(prices, 50, 200, fee).iloc[-1],
    }
print(pd.DataFrame(rows))
print("Buy and hold:", f"{(close.iloc[-1] / close.iloc[0]):.4f}", " trades:", int(pos.diff().abs().sum()))

# %% [markdown]
# ## Step 2: What costs do to Candidate B

# %%
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_m = F.to_monthly(data.load_factors())
trend, weights = SG.tsmom(etfs, rf=ff_m["rf"])
turnover = weights.diff().abs().sum(axis=1).shift(1).reindex(trend.index).fillna(0.0)
print("Average monthly turnover:", f"{turnover.mean():.3f}", " per year:", f"{turnover.mean() * 12:.2f}")
print(pd.DataFrame({f"{bps} bps": {"mean (annual)": C.net_returns(trend, turnover, bps / 1e4).mean() * 12,
                                   "Sharpe": S.sharpe(C.net_returns(trend, turnover, bps / 1e4), periods=12)}
                    for bps in (0, 5, 10, 25)}).T)
print("Break-even cost per dollar traded:", f"{C.breakeven_cost(trend, turnover) * 1e4:.1f} bps")

# %% [markdown]
# ## Step 3: Candidate A as a fund you can buy

# %%
qual = R.simple_returns(data.load_prices("QUAL")["adj_close"])
spy_r = R.simple_returns(close)
both = pd.concat({"QUAL": qual, "SPY": spy_r}, axis=1).dropna()
print(pd.DataFrame({c: {"CAGR": (1 + both[c]).prod() ** (252 / len(both)) - 1,
                        "Sharpe": S.sharpe(both[c], data.load_factors()["rf"])} for c in both}).T)
ff = data.load_factors()
for name, model in [("CAPM", F.CAPM), ("FF5", F.FF5)]:
    t = F.summarize(F.factor_regression(qual, ff, model))
    print(f"\nQUAL, {name}")
    print(t.loc[["alpha (annual)"] + model])

# %% [markdown]
# ## Step 4: How much could Candidate B hold?

# %%
last_year = {t: data.load_prices(t).loc["2025"] for t in SG.TREND_UNIVERSE}
liq = pd.DataFrame({t: {"daily dollar volume ($ millions)": (p["close"] * p["volume"]).mean() / 1e6,
                        "daily volatility": p["adj_close"].pct_change().std()} for t, p in last_year.items()}).T
liq["capacity ($ millions)"] = [C.capacity(annual_edge=0.0078, rebalances_per_year=12,
                                            traded_fraction=turnover.mean() / len(SG.TREND_UNIVERSE),
                                            daily_vol=row["daily volatility"],
                                            daily_volume_value=row["daily dollar volume ($ millions)"] * 1e6) / 1e6
                                 for _, row in liq.iterrows()]
print(liq)
