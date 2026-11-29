# %% [markdown]
# # Session 7: Fundamental factors

# %%
import numpy as np
import pandas as pd

from edgelab import data, factors as F, factor_research as FR
from edgelab import returns as R
from edgelab import stats as S

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: Five portfolios sorted on operating profitability

# %%
q = FR.load_sorted_portfolios("operating profitability")
ff_m = F.to_monthly(data.load_factors())
table = pd.DataFrame({
    "mean (annual)": q.mean() * 12,
    "volatility": q.std() * np.sqrt(12),
    "Sharpe": [S.sharpe(q[c], ff_m["rf"], periods=12) for c in q],
})
print(table)
print("Months:", len(q), " adjacent pairs that rise:", FR.monotonic_share(q))

# %% [markdown]
# ## Step 2: The long-short factor, and what explains it

# %%
hml_op = FR.spread(q)
for name, model in [("CAPM", F.CAPM), ("FF3", F.FF3), ("FF5", F.FF5)]:
    t = F.summarize(F.factor_regression(hml_op, ff_m, model, hac_lags=3, zero_cost=True), periods=12)
    print(f"\nHigh minus low profitability, {name}  (R-squared {t.attrs['r_squared']:.3f})")
    print(t.loc[["alpha (annual)"] + model])

# %% [markdown]
# ## Step 3: Candidate A, the most profitable quintile, against SPY

# %%
spy_m = F.to_monthly(R.simple_returns(data.load_prices("SPY")["adj_close"]))
a = q["Hi 20"]
both = pd.concat({"Candidate A": a, "SPY": spy_m}, axis=1).dropna()
print(pd.DataFrame({
    "CAGR": [(1 + both[c]).prod() ** (12 / len(both)) - 1 for c in both],
    "volatility": both.std() * np.sqrt(12),
    "Sharpe": [S.sharpe(both[c], ff_m["rf"], periods=12) for c in both],
    "max drawdown": [R.max_drawdown((1 + both[c]).cumprod()) for c in both],
}, index=both.columns))
print("Correlation with SPY:", f"{both.corr().iloc[0, 1]:.3f}")
for name, model in [("CAPM", F.CAPM), ("FF5", F.FF5)]:
    t = F.summarize(F.factor_regression(a, ff_m, model, hac_lags=3), periods=12)
    print(f"\nCandidate A, {name}")
    print(t.loc[["alpha (annual)"] + model])

# %% [markdown]
# ## Step 4: The information coefficient, on data with a known answer

# %%
rng = np.random.default_rng(0)
dates = pd.bdate_range("2020-01-01", periods=400)
assets = [f"S{i}" for i in range(60)]
signal = pd.DataFrame(rng.normal(size=(400, 60)), index=dates, columns=assets)
ret = 0.001 * signal + rng.normal(0, 0.01, (400, 60))
prices = (1 + ret.shift(1).fillna(0)).cumprod() * 100
ic = FR.information_coefficient(signal, prices)
print(pd.Series({"mean daily IC": ic.mean(), "standard error": ic.std() / np.sqrt(len(ic)),
                 "days": len(ic)}))
