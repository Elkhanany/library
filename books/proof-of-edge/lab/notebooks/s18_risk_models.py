# %% [markdown]
# # Session 18: Covariance, GARCH, risk models and attribution

# %%
import numpy as np
import pandas as pd

from edgelab import data, factors as F, returns as R, risk as K, signals as SG
from edgelab import stats as S

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

spy = R.simple_returns(data.load_prices("SPY")["adj_close"]).dropna()

# %% [markdown]
# ## Step 1: GARCH and GJR-GARCH on SPY

# %%
fits = {"GARCH(1,1)": K.garch_fit(spy, asymmetric=False), "GJR-GARCH(1,1)": K.garch_fit(spy)}
for name, res in fits.items():
    print(name)
    print(pd.DataFrame({"estimate": res.params, "t-statistic": res.tvalues}))
    print(pd.Series({**K.garch_summary(res), "log-likelihood": res.loglikelihood}))
    print()
print("Sample volatility (annual):", f"{spy.std() * np.sqrt(252):.4f}")

# %% [markdown]
# ## Step 2: Which forecast of next month's volatility is best?

# %%
forecasts = K.monthly_vol_forecasts(spy)
print("Forecasts made at", len(forecasts), "month ends, from", forecasts.index[0].date(),
      "to", forecasts.index[-1].date())
errors = forecasts.drop(columns="realized").sub(forecasts["realized"], axis=0)
print(pd.DataFrame({"mean absolute error": errors.abs().mean(),
                    "root mean squared error": np.sqrt((errors ** 2).mean()),
                    "correlation with realized": forecasts.drop(columns="realized").corrwith(forecasts["realized"])}))

# %% [markdown]
# ## Step 3: The covariance of Candidate B's five ETFs

# %%
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
daily = etfs.pct_change().dropna()
print("Sample correlation, 2015 to 2025")
print(daily.corr())
latest = K.ewma_cov(daily)
vol = np.sqrt(np.diag(latest))
print("\nEWMA correlation on", daily.index[-1].date())
print(latest / np.outer(vol, vol))
print("\nAnnual volatility")
print(pd.DataFrame({"sample": daily.std() * np.sqrt(252), "EWMA, latest": vol * np.sqrt(252)}).T)
print("Ledoit–Wolf shrinkage on 2,765 days:", f"{K.shrunk_cov(daily)[1]:.4f}")

# %% [markdown]
# ## Step 4: Do correlations rise in sell-offs?

# %%
print("Correlation with SPY on SPY's worst and best 10% of days")
print(K.conditional_correlations(daily, "SPY", share=0.1))

# %% [markdown]
# ## Step 5: Shrinkage when observations are few

# %%
sectors = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.SECTORS}, axis=1).dropna().pct_change().dropna()
errors, shrinkage = {"sample": [], "Ledoit–Wolf": []}, []
for start in range(0, len(sectors) - 120, 60):
    window, following = sectors.iloc[start:start + 60], sectors.iloc[start + 60:start + 120]
    shrunk, k = K.shrunk_cov(window)
    target = following.cov().to_numpy()
    errors["sample"].append(np.linalg.norm(window.cov().to_numpy() - target))
    errors["Ledoit–Wolf"].append(np.linalg.norm(shrunk.to_numpy() - target))
    shrinkage.append(k)
errors = pd.DataFrame(errors)
print(len(errors), "windows of 60 days, nine sector ETFs; error against the next 60 days' covariance")
print((errors.mean() / errors["sample"].mean()).rename("mean error, relative to the sample covariance"))
print("Windows where Ledoit–Wolf was closer:", f"{(errors['Ledoit–Wolf'] < errors['sample']).mean():.4f}")
print("Mean shrinkage:", f"{np.mean(shrinkage):.4f}")

# %% [markdown]
# ## Step 6: Principal components of the nine sectors

# %%
shares, loadings = K.principal_components(sectors)
print(shares.head(4).rename("share of variance"))
print(loadings[["PC1", "PC2", "PC3"]])

# %% [markdown]
# ## Step 7: Where the risk comes from

# %%
ff_m = F.to_monthly(data.load_factors())
b = SG.tsmom(etfs, rf=ff_m["rf"])[0].rename("B")
spy_m = (F.to_monthly(spy) - ff_m["rf"]).reindex(b.index).rename("SPY")
portfolio = (spy_m + b).rename("SPY plus B")
shares_table = {}
for series in (spy_m, b, portfolio):
    fit = F.factor_regression(series, ff_m, F.FF5_MOM, hac_lags=3, zero_cost=True)
    shares_table[series.name] = K.factor_risk_shares(fit)
print("Share of monthly variance, 2016 to 2025, five factors and momentum")
print(pd.DataFrame(shares_table))
print(pd.Series({s.name: s.std() * np.sqrt(12) for s in (spy_m, b, portfolio)}).rename("annual volatility"))

# %% [markdown]
# ## Step 8: What does B add that the market and momentum do not?

# %%
existing = pd.concat({"SPY": spy_m, "momentum": ff_m["mom"].reindex(b.index)}, axis=1)
fit = F.factor_regression(b, existing.assign(rf=0.0), ["SPY", "momentum"], hac_lags=3, zero_cost=True)
print(F.summarize(fit, periods=12))
pure = K.orthogonalize(b, existing)
print(pd.Series({"B's Sharpe ratio": S.sharpe(b, periods=12),
                 "Sharpe ratio of B orthogonalized": S.sharpe(pure, periods=12),
                 "correlation of B with momentum": b.corr(existing["momentum"])}))
