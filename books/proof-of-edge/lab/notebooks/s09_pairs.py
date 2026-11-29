# %% [markdown]
# # Session 9: Cointegration and pairs

# %%
import numpy as np
import pandas as pd

from edgelab import data, pairs as PR
from edgelab import returns as R

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: Correlated is not the same as cointegrated

# %%
px = pd.concat({t: data.load_prices(t)["adj_close"] for t in ["LLY", "NVO"]}, axis=1).dropna()
logp = np.log(px)
print(pd.Series({
    "correlation of daily returns": R.simple_returns(px["LLY"]).corr(R.simple_returns(px["NVO"])),
    "correlation of log prices": logp.corr().iloc[0, 1],
    "LLY growth": R.total_return(px["LLY"]),
    "NVO growth": R.total_return(px["NVO"]),
}))

# %% [markdown]
# ## Step 2: Test for cointegration in three windows

# %%
windows = {"2015-2025": ("2015", "2025"), "2015-2019": ("2015", "2019"), "2020-2025": ("2020", "2025")}
print(pd.DataFrame({k: PR.engle_granger(logp.loc[a:b, "LLY"], logp.loc[a:b, "NVO"])
                    for k, (a, b) in windows.items()}).T)
print()
print(PR.johansen(logp))

# %% [markdown]
# ## Step 3: Read the spread

# %%
eg = PR.engle_granger(logp["LLY"], logp["NVO"])
spread = logp["LLY"] - eg["hedge_ratio"] * logp["NVO"]
print(pd.Series({"ADF p-value of the spread": PR.adf_pvalue(spread),
                 "half-life (days)": PR.half_life(spread)}))
first, second = spread.loc[:"2019"], spread.loc["2020":]
print(pd.Series({"spread mean, 2015-2019": first.mean(), "spread mean, 2020-2025": second.mean(),
                 "spread sd, whole period": spread.std()}))

# %% [markdown]
# ## Step 4: Let the hedge ratio drift

# %%
k = PR.kalman_hedge_ratio(logp["LLY"], logp["NVO"])
year_end = k["hedge_ratio"].resample("YE").last()
year_end.index = year_end.index.year
print(year_end.rename("hedge ratio at year end"))
