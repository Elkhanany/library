# %% [markdown]
# # Session 17: Sharpe, tails, drawdowns, value at risk and expected shortfall

# %%
import empyrical as ep
import numpy as np
import pandas as pd
from scipy import stats as st

from edgelab import data, factors as F, returns as R, risk as K, signals as SG
from edgelab import stats as S

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

spy = R.simple_returns(data.load_prices("SPY")["adj_close"]).dropna()
ff = data.load_factors()

# %% [markdown]
# ## Step 1: SPY's value at risk and expected shortfall, four ways

# %%
table = pd.DataFrame({
    f"{level:.1%}": {"historical VaR": K.historical_var(spy, level), "historical ES": K.historical_es(spy, level),
                     "normal VaR": K.normal_var(spy, level), "normal ES": K.normal_es(spy, level)}
    for level in (0.95, 0.975, 0.99)})
print("One-day loss, as a fraction of the account, 2015 to 2025")
print(table)
print("\nempyrical-reloaded at 99%:", f"VaR {-ep.value_at_risk(spy, cutoff=0.01):.4f}",
      f"ES {-ep.conditional_value_at_risk(spy, cutoff=0.01):.4f}")
print("Worst day:", spy.idxmin().date(), f"{spy.min():.4f}")

# %% [markdown]
# ## Step 2: Does volatility grow with the square root of time?

# %%
print(S.vol_scaling(spy, horizons=(1, 5, 21, 63)))
monthly = F.to_monthly(spy) - F.to_monthly(ff)["rf"]
print("\nSPY's monthly excess returns, first three autocorrelations:",
      np.round(pd.Series(monthly).autocorr(1), 3), np.round(pd.Series(monthly).autocorr(2), 3),
      np.round(pd.Series(monthly).autocorr(3), 3))
print(pd.DataFrame({"all 11 lags": S.lo_sharpe(monthly, periods=12),
                    "first 2 lags": S.lo_sharpe(monthly, periods=12, lags=2)}).T)

# %% [markdown]
# ## Step 3: Backtest two VaR forecasts, 2017 to 2025

# %%
historical = K.rolling_var(spy, 0.99, window=500)
filtered = K.filtered_var(spy, 0.99, min_obs=500, refit_every=21)
days = historical.index.intersection(filtered.index)
print("Forecasts from", days[0].date(), "to", days[-1].date())
rows, by_year = {}, {}
for name, forecast in [("historical, 500 days", historical), ("filtered, GJR-GARCH", filtered)]:
    hits = K.breaches(spy, forecast.loc[days])
    rows[name] = {**K.kupiec_test(hits, 0.99),
                  **{f"clustering {k}": v for k, v in K.christoffersen_test(hits).items()}}
    by_year[name] = hits.groupby(hits.index.year).sum()
print(pd.DataFrame(rows).T[["days", "breaches", "expected", "rate", "LR", "p-value"]])
print(pd.DataFrame(rows).T[["clustering breach after a breach", "clustering breach after a quiet day",
                            "clustering p-value"]])
print("\nBreaches by year")
print(pd.DataFrame(by_year).T.astype(int))

# %% [markdown]
# ## Step 4: Candidate B's tails

# %%
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
b, _ = SG.tsmom(etfs, rf=F.to_monthly(ff)["rf"])
print("Months:", b.index[0].date(), "to", b.index[-1].date(), f"({len(b)})")
print(pd.Series({"skew": st.skew(b), "kurtosis (normal = 3)": st.kurtosis(b, fisher=False),
                 "95% VaR, one month": K.historical_var(b, 0.95), "95% ES, one month": K.historical_es(b, 0.95),
                 "normal 95% VaR": K.normal_var(b, 0.95), "worst month": b.min()}))
print(pd.DataFrame({"all 11 lags": S.lo_sharpe(b, periods=12),
                    "first 2 lags": S.lo_sharpe(b, periods=12, lags=2)}).T)

# %% [markdown]
# ## Step 5: How deep could the account's drawdown have been?

# %%
realized = R.max_drawdown((1 + spy).cumprod())
paths = K.drawdown_distribution(spy, len(spy), n_paths=2000, seed=7)
print("Realized maximum drawdown, 2015 to 2025:", f"{realized:.4f}")
print(pd.Series(np.percentile(paths, [5, 25, 50, 75, 95]), index=["5%", "25%", "50%", "75%", "95%"]).rename(
    "bootstrapped 11-year maximum drawdowns"))
print("Share of paths with a deeper drawdown:", f"{(paths < realized).mean():.4f}")
