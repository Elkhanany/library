# %% [markdown]
# # Session 2: Compounding, distributions and path dependence

# %%
import numpy as np
import pandas as pd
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
rows = {}
for L in [1, 2, 3]:
    lr = simulate.leveraged(r, L)
    d = R.growth_decomposition(lr)
    rows[f"{L}x"] = {"arithmetic": d["arithmetic"], "log_growth": d["log_growth"],
                     "drag": d["drag"], "max_drawdown": R.max_drawdown((1 + lr).cumprod())}
print(pd.DataFrame(rows).T)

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
print(end.describe(percentiles=[0.05, 0.5, 0.95]).loc[["mean", "5%", "50%", "95%"]])
print("Share of paths below $100,000 after 10 years:")
print((end < 100_000).mean())
