# %% [markdown]
# # Session 8: Technical signals as time-series features

# %%
import numpy as np
import pandas as pd

from edgelab import data, factors as F, signals as SG
from edgelab import returns as R
from edgelab import stats as S

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: A moving average is a filter with a lag

# %%
import talib

spy = data.load_prices("SPY")
ours = SG.sma(spy["close"], 200)
theirs = pd.Series(talib.SMA(spy["close"].to_numpy(), 200), index=spy.index)
print("Largest gap between edgelab and TA-Lib:", f"{(ours - theirs).abs().max():.2e}")
print(pd.Series({n: SG.sma_lag(n) for n in (10, 50, 200)}, name="lag in days"))

# %% [markdown]
# ## Step 2: Is SPY a random walk? The variance-ratio test

# %%
logp = np.log(spy["adj_close"])
print(pd.DataFrame([SG.variance_ratio(logp, k) for k in (2, 5, 10, 20, 60)]).set_index("lags"))

# %% [markdown]
# ## Step 3: Candidate B, time-series momentum across five ETFs

# %%
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_m = F.to_monthly(data.load_factors())
trend, weights = SG.tsmom(etfs, rf=ff_m["rf"])
spy_m = F.to_monthly(R.simple_returns(spy["adj_close"])).reindex(trend.index)
print("Months:", len(trend), "from", trend.index[0].date(), "to", trend.index[-1].date())
print(pd.Series({
    "mean excess return (annual)": trend.mean() * 12,
    "volatility": trend.std() * np.sqrt(12),
    "Sharpe": S.sharpe(trend, periods=12),
    "max drawdown": R.max_drawdown((1 + trend).cumprod()),
    "correlation with SPY": trend.corr(spy_m),
    "average gross exposure": weights.abs().sum(axis=1).mean(),
}))
worst = spy_m.nsmallest(6).index
print(pd.DataFrame({"SPY": spy_m[worst], "trend": trend[worst]}).sort_index())

# %% [markdown]
# ## Step 4: Candidate C, weekly reversal across nine sector ETFs

# %%
sectors = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.SECTORS}, axis=1).dropna()
rows = {}
for bps in (0, 2, 5, 10):
    net, turnover = SG.reversal(sectors, cost_bps=bps)
    rows[f"{bps} bps"] = {"mean (annual)": net.mean() * 52, "volatility": net.std() * np.sqrt(52),
                          "Sharpe": S.sharpe(net, periods=52), "t-statistic": S.sharpe_t_stat(net)}
print(pd.DataFrame(rows).T)
print("Average weekly turnover:", f"{turnover.mean():.2f}", " weeks:", len(net))
