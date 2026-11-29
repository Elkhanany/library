# %% [markdown]
# # Session 19: Allocation and constrained optimization

# %%
import warnings

import numpy as np
import pandas as pd

from edgelab import allocation as A, data, factors as F, registry as RG, signals as SG
from edgelab import returns as R

warnings.filterwarnings("ignore")
pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: The holdings, as monthly excess returns

# %%
rf = F.to_monthly(data.load_factors())["rf"]


def monthly_excess(ticker):
    m = F.to_monthly(R.simple_returns(data.load_prices(ticker)["adj_close"]))
    return m - rf.reindex(m.index)


etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
b, _ = SG.tsmom(etfs, rf=rf)
X = pd.concat({"SPY": monthly_excess("SPY"), "QUAL": monthly_excess("QUAL"), "B": b}, axis=1).dropna()
print("Months:", X.index[0].date(), "to", X.index[-1].date(), f"({len(X)})")
print(pd.DataFrame({"mean (annual)": X.mean() * 12, "volatility (annual)": X.std() * np.sqrt(12),
                    "Sharpe": X.mean() / X.std() * np.sqrt(12)}))
print("\nCorrelations")
print(X.corr())

# %% [markdown]
# ## Step 2: Six methods, fully invested and long only

# %%
cov = X.cov()
weights = A.fit_weights(X, A.methods())
print(weights)
summary = {}
for name, w in weights.iterrows():
    rc = A.risk_contributions(w, cov)
    summary[name] = {"volatility (annual)": rc.sum() * np.sqrt(12),
                     "mean (annual)": float(w @ X.mean()) * 12,
                     **{f"risk share {k}": v for k, v in (rc / rc.sum()).items()}}
print()
print(pd.DataFrame(summary).T)

# %% [markdown]
# ## Step 3: Check skfolio against the textbook solution

# %%
print(pd.DataFrame({"skfolio MeanRisk": weights.loc["max Sharpe"],
                    "cvxpy tangency": A.tangency(X.mean(), cov)}).T)

# %% [markdown]
# ## Step 4: How much do the weights move with the sample?

# %%
resampled = A.resampled_weights(X, n=500, seed=0)
print(resampled.quantile([0.05, 0.25, 0.5, 0.75, 0.95]).T)

# %% [markdown]
# ## Step 5: Black–Litterman, with views from Module III

# %%
# The prior: the returns at which an investor would hold the account as it is,
# 100% SPY, with the market's Sharpe ratio before the window (1963 to 2014).
history = data.load_factors(start="1963-07-01", end="2014-12-31")["mkt_rf"]
market_sharpe = history.mean() / history.std() * np.sqrt(252)
spy_vol = X["SPY"].std() * np.sqrt(12)
delta = market_sharpe / spy_vol
holdings = pd.Series({"SPY": 1.0, "QUAL": 0.0, "B": 0.0})
# The views, from Session 13's posteriors (Step 7 there):
# B over cash after costs, 2007-2025: posterior Sharpe 0.3461, sd 0.2093.
# A as QUAL: posterior information ratio 0.0287, sd 0.2467.
b_vol = X["B"].std() * np.sqrt(12)
te = (X["QUAL"] - X["SPY"]).std() * np.sqrt(12)
P = np.array([[0.0, 0.0, 1.0], [-1.0, 1.0, 0.0]])
Q = np.array([0.3461 * b_vol, 0.0287 * te]) / 12
omega = np.diag((np.array([0.2093 * b_vol, 0.2467 * te]) / 12) ** 2)
mu_bl, cov_bl = A.black_litterman(cov, holdings, delta, P, Q, omega)
prior = delta * cov @ holdings
print(f"Market Sharpe ratio, 1963-2014: {market_sharpe:.4f}  risk aversion: {delta:.4f}")
print(pd.DataFrame({"prior (annual)": prior * 12, "views (annual)": [np.nan, np.nan, Q[0] * 12],
                    "Black-Litterman (annual)": mu_bl * 12, "sample (annual)": X.mean() * 12}))
print("\nTangency weights")
print(pd.DataFrame({"sample means": A.tangency(X.mean(), cov),
                    "Black-Litterman": A.tangency(mu_bl, cov_bl)}).T)

# %% [markdown]
# ## Step 6: Out of sample, walk-forward, with every method logged

# %%
oos = pd.DataFrame({name: A.walk_forward_returns(m, X, train=36, test=12)
                    for name, m in A.methods().items()})
oos["hold SPY"] = X["SPY"].reindex(oos.index)
print("Out-of-sample months:", oos.index[0].date(), "to", oos.index[-1].date(), f"({len(oos)})")
print(pd.DataFrame({"mean (annual)": oos.mean() * 12, "volatility (annual)": oos.std() * np.sqrt(12),
                    "Sharpe": oos.mean() / oos.std() * np.sqrt(12),
                    "max drawdown": [R.max_drawdown((1 + oos[c]).cumprod()) for c in oos]}))
reg = RG.Registry("research/trials_s19.jsonl")      # one file per session in the reference lab
for name in A.methods():
    reg.log("allocation method", {"method": name, "train": 36, "test": 12}, oos[name], periods=12)
earlier = RG.Registry("research/trials_s12.jsonl").count()
print(f"\nTrials: {earlier} before this session, {reg.count()} here, {earlier + reg.count()} in all")
# Compare Sharpe ratios on equal footing: scale each method to SPY's volatility.
matched = oos.drop(columns="hold SPY").apply(lambda r: r * oos["hold SPY"].std() / r.std())
print("SPA p-values against holding SPY, at SPY's volatility:",
      RG.spa_test(matched, benchmark=oos["hold SPY"], reps=2000, seed=1))
