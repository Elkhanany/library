# %% [markdown]
# # Session 3: Beta, factors and alpha

# %%
import pandas as pd

from edgelab import data, factors as F
from edgelab import returns as R

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)
ff = data.load_factors()
ret = {t: R.simple_returns(data.load_prices(t)["adj_close"]) for t in ["SPY", "LLY", "XBI"]}

# %% [markdown]
# ## Step 1: Check the method on SPY, where you know the answer

# %%
spy_capm = F.summarize(F.factor_regression(ret["SPY"], ff, F.CAPM))
print(spy_capm)
print("R-squared:", f"{spy_capm.attrs['r_squared']:.4f}", " n:", spy_capm.attrs["n"])

# %% [markdown]
# ## Step 2: Eli Lilly against one factor, then six

# %%
for name, model in [("CAPM", F.CAPM), ("FF5 + momentum", F.FF5_MOM)]:
    t = F.summarize(F.factor_regression(ret["LLY"], ff, model))
    print(f"\nLLY, {name}  (R-squared {t.attrs['r_squared']:.3f})")
    print(t)

# %% [markdown]
# ## Step 3: How much of each stock is the market?

# %%
for tk in ["SPY", "LLY", "XBI"]:
    split = F.variance_split(F.factor_regression(ret[tk], ff, F.CAPM))
    print(tk, {k: round(v, 4) for k, v in split.items()})

# %% [markdown]
# ## Step 4: A short put through a straight line and a curve
#
# The Cboe S&P 500 PutWrite Index (^PUT) sells one-month at-the-money SPX
# puts and holds Treasury bills as collateral.

# %%
put = R.simple_returns(data.load_prices("^PUT")["adj_close"])
monthly_put = F.to_monthly(put)
monthly_ff = F.to_monthly(ff)
capm = F.summarize(F.factor_regression(monthly_put, monthly_ff, F.CAPM, hac_lags=3), periods=12)
print("PUT index, CAPM, monthly")
print(capm)
tm = F.treynor_mazuy(monthly_put, monthly_ff)
print("\nPUT index, Treynor–Mazuy, monthly")
print(F.summarize(tm, periods=12))

# Each term's average contribution, a year. The terms sum to the mean excess return.
X = pd.DataFrame(tm.model.exog, columns=tm.model.exog_names)
parts = X.mean() * tm.params.to_numpy() * 12
parts.index = ["intercept: premium at a flat market", "beta x mean market excess",
               "curvature x mean squared market excess"]
parts["sum: mean excess return"] = parts.sum()
print("\nWhere the index's excess return came from, a year")
print(parts)
