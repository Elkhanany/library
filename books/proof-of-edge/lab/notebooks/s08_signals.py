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
# ## Step 3: Candidate B, time-series momentum across five ETFs, and its passive twin

# %%
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_m = F.to_monthly(data.load_factors())
trend, weights = SG.tsmom(etfs, rf=ff_m["rf"])
passive, _ = SG.tsmom(etfs, rf=ff_m["rf"], long_only=True)
spy_m = F.to_monthly(R.simple_returns(spy["adj_close"])).reindex(trend.index)
print("Months:", len(trend), "from", trend.index[0].date(), "to", trend.index[-1].date())
sleeves = {"trend (Candidate B)": trend, "passive": passive}
print(pd.DataFrame({name: {
    "mean excess return (annual)": r.mean() * 12,
    "volatility": r.std() * np.sqrt(12),
    "Sharpe": S.sharpe(r, periods=12),
    "max drawdown": R.max_drawdown((1 + r).cumprod()),
    "correlation with SPY": r.corr(spy_m),
} for name, r in sleeves.items()}).T)
print("Trend sleeve exposure, average gross:", f"{weights.abs().sum(axis=1).mean():.2f}",
      " average net:", f"{weights.sum(axis=1).mean():.2f}")
worst = spy_m.nsmallest(6).index
print(pd.DataFrame({"SPY": spy_m[worst], "trend": trend[worst], "passive": passive[worst]}).sort_index())

# %% [markdown]
# ## Step 4: Does the trend signal predict? Test it as a feature

# %%
table = SG.trend_feature(etfs, rf=ff_m["rf"])
fit = SG.feature_regression(table)
print("Rows:", len(table), " months:", table.index.get_level_values("date").nunique())
print(pd.DataFrame({"estimate": fit.params, "t-statistic": fit.tvalues}))
print("\nNext month's return of a 10%-volatility position, annualized:")
print((table.groupby("signal")["next_return"].mean() * 12).rename({-1.0: "after a fall", 1.0: "after a rise"}))
over_passive = F.summarize(F.factor_regression(trend, passive.to_frame("passive"), ["passive"],
                                               hac_lags=3, zero_cost=True), periods=12)
print("\nTrend sleeve against its passive twin")
print(over_passive)
six = F.summarize(F.factor_regression(trend, ff_m, F.FF5_MOM, hac_lags=3, zero_cost=True), periods=12)
print("\nTrend sleeve against five factors and cross-sectional momentum")
print(six.loc[["alpha (annual)", "mkt_rf", "mom"]])
print("Momentum factor: mean (annual)", f"{ff_m['mom'].mean() * 12:.4f}",
      " correlation with the trend sleeve", f"{trend.corr(ff_m['mom']):.3f}")

# %% [markdown]
# ## Step 5: Candidate C, weekly reversal across nine sector ETFs

# %%
sectors = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.SECTORS}, axis=1).dropna()
rows = {}
for bps in (0, 2, 5, 10):
    net, turnover = SG.reversal(sectors, cost_bps=bps)
    rows[f"{bps} bps"] = {"mean (annual)": net.mean() * 52, "volatility": net.std() * np.sqrt(52),
                          "Sharpe": S.sharpe(net, periods=52), "t-statistic": S.sharpe_t_stat(net)}
print(pd.DataFrame(rows).T)
print("Average weekly turnover:", f"{turnover.mean():.2f}", " weeks:", len(net))
