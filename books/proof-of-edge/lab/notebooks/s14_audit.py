# %% [markdown]
# # Session 14: Auditing a quant repository
#
# The case is in audit_case/rocket.py. Read it before you run this notebook.

# %%
import sys

import numpy as np
import pandas as pd

from edgelab import audit as A
from edgelab import data, signals as SG
from edgelab import registry as RG

sys.path.insert(0, "audit_case")
import rocket

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: Reproduce the headline

# %%
px = pd.concat({t: data.load_prices(t)["adj_close"] for t in rocket.UNIVERSE}, axis=1).dropna()
rets = px.pct_change().dropna()
claimed = rocket.backtest(rets)
print(pd.Series({"Sharpe": A.annual_sharpe(claimed), "CAGR": (1 + claimed).prod() ** (252 / len(claimed)) - 1,
                 "worst year": (1 + claimed).groupby(claimed.index.year).prod().min() - 1}))

# %% [markdown]
# ## Step 2: The checklist

# %%
for area, question in A.CHECKLIST:
    print(f"{area:8} {question}")

# %% [markdown]
# ## Step 3: The lag test

# %%
pos = rocket.positions(rets)
print(A.lag_test(pos, rets))

# %% [markdown]
# ## Step 4: Fix the universe, the timing and the costs, then compare with the passive choice

# %%
sectors = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.SECTORS}, axis=1).dropna().pct_change().dropna()
passive = sectors.mean(axis=1)                       # hold all nine equally
fixed_pos = rocket.positions(sectors)
fixed = A.strategy_returns(fixed_pos, sectors, lag=1)
turnover = fixed_pos.diff().abs().sum(axis=1).shift(1).reindex(fixed.index).fillna(0.0)
net = fixed - turnover * 5 / 1e4
active, active_net = fixed - passive.reindex(fixed.index), net - passive.reindex(net.index)
print(pd.Series({"Sharpe, rule on sector ETFs": A.annual_sharpe(fixed),
                 "Sharpe, all nine held equally": A.annual_sharpe(passive.reindex(fixed.index)),
                 "information ratio before costs": A.annual_sharpe(active),
                 "information ratio after 5 bps a trade": A.annual_sharpe(active_net),
                 "average daily turnover": turnover.mean()}))

# %% [markdown]
# ## Step 5: How many lookbacks were tried?

# %%
daily = pd.DataFrame({lb: A.strategy_returns(rocket.positions(sectors, lb), sectors, lag=1)
                      for lb in range(1, 61)}).dropna()
act = daily.sub(passive.reindex(daily.index), axis=0)
ir = act.mean() / act.std() * np.sqrt(252)
best = act[ir.idxmax()]
per_period = act.mean() / act.std()
# pandas reports excess kurtosis (normal = 0); the deflated Sharpe ratio expects Pearson's (normal = 3).
print(pd.Series({"best lookback": ir.idxmax(), "best information ratio": ir.max(),
                 "median information ratio": ir.median(),
                 "deflated Sharpe of the best": RG.deflated_sharpe(per_period.max(), len(best), float(best.skew()),
                                                                   float(best.kurt() + 3), 60, per_period.var())}))

# %% [markdown]
# ## Step 6: The shuffle test, with the search inside it

# %%
def fast_positions(r, lookback):
    """rocket.positions, vectorized: the same ranks from summed log returns, fast enough to run 6,000 times."""
    momentum = np.log1p(r).rolling(lookback).sum()
    return (momentum.rank(axis=1, ascending=False) <= 5).astype(float) / 5


print("Largest difference from rocket.positions:",
      max((fast_positions(sectors, lb) - rocket.positions(sectors, lb)).abs().max().max() for lb in (1, 5, 60)))


def audit_statistics(r):
    passive = r.mean(axis=1)
    def ir(lb):
        s = A.strategy_returns(fast_positions(r, lb), r)
        return A.annual_sharpe(s - passive.reindex(s.index))
    five = A.strategy_returns(fast_positions(r, 5), r)
    return {"5-day rule, Sharpe": A.annual_sharpe(five), "5-day rule, information ratio": ir(5),
            "best of 60, information ratio": max(ir(lb) for lb in range(1, 61))}


print(A.shuffle_test(audit_statistics, sectors, n=100, seed=2))
