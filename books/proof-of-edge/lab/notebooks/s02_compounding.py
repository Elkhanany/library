# %% [markdown]
# # Session 2: Compounding, distributions and path dependence

# %%
import numpy as np
import pandas as pd
from arch.unitroot import VarianceRatio
from scipy import stats as st

from edgelab import data, simulate
from edgelab import returns as R

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)
spy = data.load_prices("SPY")
r = R.simple_returns(spy["adj_close"])

# %% [markdown]
# ## Step 1: Arithmetic mean against compound growth

# %%
g = R.growth_decomposition(r)
print(pd.Series(g))
print("CAGR from prices:", f"{R.cagr(spy['adj_close']):.4f}")

# %% [markdown]
# ## Step 2: Leverage and volatility drag

# %%
# Borrowing at 2% a year, about the average Treasury bill rate over the window.
# Session 3 loads the daily rate.
rf = 0.02 / 252
rows = {}
for L in [1, 2, 3]:
    lr = simulate.leveraged(r, L, rf)
    d = R.growth_decomposition(lr)
    rows[f"{L}x"] = {"arithmetic": d["arithmetic"], "log_growth": d["log_growth"],
                     "drag": d["drag"], "max_drawdown": R.max_drawdown((1 + lr).cumprod())}
print(pd.DataFrame(rows).T)
print("Growth-maximizing leverage, (mu - r) / sigma^2:",
      f"{(g['arithmetic'] - rf * 252) / g['volatility'] ** 2:.2f}")

# %% [markdown]
# ## Step 3: How fat are the tails?

# %%
z = (r - r.mean()) / r.std(ddof=1)
n = len(z)
tails = pd.DataFrame({
    "observed": [(z.abs() > k).sum() for k in (3, 4, 5)],
    "normal expects": [n * 2 * st.norm.sf(k) for k in (3, 4, 5)],
}, index=["beyond 3 sd", "beyond 4 sd", "beyond 5 sd"])
print(tails)
print("skew:", f"{st.skew(r):.3f}", " excess kurtosis:", f"{st.kurtosis(r):.2f}")
df_t, loc_t, scale_t = st.t.fit(r)
print("Student-t degrees of freedom:", f"{df_t:.2f}")

# %% [markdown]
# ## Step 4: Ten years, two thousand times

# %%
ten = 252 * 10
boot = simulate.wealth_paths(simulate.bootstrap_returns(r, ten, 2000, seed=42), start=100_000)
mu, sigma = g["arithmetic"], g["volatility"]
gbm = simulate.wealth_paths(simulate.gbm_returns(mu, sigma, ten, 2000, seed=42), start=100_000)
print("Block length chosen by arch:", f"{simulate.block_size(r):.1f} days")
end = pd.DataFrame({"bootstrap": boot[:, -1], "GBM": gbm[:, -1]})
table = end.describe(percentiles=[0.05, 0.5, 0.95]).loc[["mean", "5%", "50%", "95%"]]
T, drift = 10, mu - sigma ** 2 / 2
table["GBM formula"] = [100_000 * np.exp(mu * T)] + [
    100_000 * np.exp(drift * T + st.norm.ppf(q) * sigma * np.sqrt(T)) for q in (0.05, 0.5, 0.95)]
print(table)
print("Share of paths below $100,000 after 10 years:")
below = (end < 100_000).mean()
below["GBM formula"] = st.norm.cdf(-drift * T / (sigma * np.sqrt(T)))
print(below)

# %% [markdown]
# ## Step 5: Why the bootstrap is narrower

# %%
logs = pd.Series({"bootstrap": np.log(boot[:, -1] / 100_000).std(),
                  "GBM": np.log(gbm[:, -1] / 100_000).std(),
                  "GBM formula": sigma * np.sqrt(T)})
print("Standard deviation of 10-year log growth:")
print(logs)
print("Lag-1 autocorrelation of daily returns:", f"{r.autocorr(1):.3f}")
print("The same, without February 15 to May 31, 2020:",
      f"{r.drop(r.loc['2020-02-15':'2020-05-31'].index).autocorr(1):.3f}")
print("Variance ratio over 15 days:", f"{VarianceRatio(np.log(spy['adj_close']), 15).vr:.3f}")
