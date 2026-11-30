# %% [markdown]
# # Session 16: From forecast to position

# %%
import numpy as np
import pandas as pd

from edgelab import costs as C, data, factors as F, positions as P, registry as RG
from edgelab import returns as R, signals as SG, stats as S

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

spy = R.simple_returns(data.load_prices("SPY")["adj_close"])
rf = data.load_factors()["rf"]

# %% [markdown]
# ## Step 1: SPY's volatility, day by day

# %%
vol = P.ewma_vol(spy)
print(pd.Series({"median": vol.median(), "lowest": vol.min(), "highest": vol.max()}, name="EWMA volatility"))
print("Highest on", vol.idxmax().date(), "  lowest on", vol.idxmin().date())
print("Realized volatility over the whole window:", f"{spy.std() * np.sqrt(252):.4f}")

# %% [markdown]
# ## Step 2: SPY at a 15% target


# %%
def summary(r, weights):
    equity = (1 + r).cumprod()
    return {"realized volatility": r.std() * np.sqrt(252), "Sharpe": S.sharpe(r, rf),
            "growth a year": equity.iloc[-1] ** (252 / len(r)) - 1, "max drawdown": R.max_drawdown(equity),
            "mean weight": weights.mean(), "share of days above 1": (weights > 1).mean(),
            "turnover a year": P.turnover(weights)}


targeted, weight = P.vol_targeted(spy, 0.15, rf)
days = targeted.index
print(f"{days[0].date()} to {days[-1].date()}, {len(days)} days")
print(pd.DataFrame({"SPY": summary(spy.loc[days], pd.Series(1.0, index=days)),
                    "SPY at 15%": summary(targeted, weight)}).T)
borrowed = (weight - 1).clip(lower=0)
print("Financing paid, a year:", f"{(borrowed * rf.reindex(days)).sum() / (len(days) / 252):.4f}")
print("Weight at the low of March 2020:", f"{weight.loc['2020-03-23']:.4f}")

# %% [markdown]
# ## Step 3: A buffer around the target

# %%
rows = {}
for width in (0.0, 0.05, 0.10, 0.20):
    held = P.buffered(weight, width) if width else weight
    r = held * spy.reindex(days) + (1 - held) * rf.reindex(days)
    rows[f"±{width:.2f}"] = summary(r, held)
print(pd.DataFrame(rows).T[["realized volatility", "Sharpe", "turnover a year"]])

# %% [markdown]
# ## Step 4: Candidate B, a sign or a continuous position

# %%
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_m = F.to_monthly(data.load_factors())
rows, results = {}, {}
for name, (r, w) in {"B, sign": SG.tsmom(etfs, rf=ff_m["rf"]),
                     "B, continuous": P.continuous_trend(etfs, rf=ff_m["rf"])}.items():
    traded = w.diff().abs().sum(axis=1).shift(1).reindex(r.index).fillna(0.0)
    net = C.net_returns(r, traded, 5 / 1e4)
    results[name] = r
    rows[name] = {"mean over cash, a year": r.mean() * 12, "Sharpe": S.sharpe(r, periods=12),
                  "Sharpe after 5 bps": S.sharpe(net, periods=12), "turnover a year": traded.mean() * 12,
                  "mean gross exposure": w.abs().sum(axis=1).mean()}
print(pd.DataFrame(rows).T)
both = pd.DataFrame(results)
print(f"Months: {len(both)}, from {both.index[0].date()}   correlation: {both.corr().iloc[0, 1]:.4f}")

# %% [markdown]
# ## Step 5: Log the trial

# %%
reg = RG.Registry("research/trials_s16.jsonl")
reg.log("B: continuous position", {"lookback": 12, "cap": 20}, results["B, continuous"], periods=12)
earlier = RG.Registry("research/trials_s12.jsonl").count()
print("Trials in Session 12's registry:", earlier, "  logged here:", reg.count(),
      "  project total:", earlier + reg.count())
