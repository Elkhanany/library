# %% [markdown]
# # Session 20: Kelly, leverage, margin and regulation

# %%
import warnings

import numpy as np
import pandas as pd

from edgelab import allocation as A, data, factors as F, pit, positions as P, risk as K
from edgelab import returns as R, signals as SG, sizing as Z, stats as S, validation as V

warnings.filterwarnings("ignore")
pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: One bet, exact and approximate

# %%
p, b = 0.55, 1.2
f = Z.kelly_fraction(p, b)
print(f"Kelly fraction: {f:.4f}  (the quadratic approximation's optimum: "
      f"{(p * b - (1 - p)) / (p * b ** 2 + (1 - p)):.4f})")
print(pd.DataFrame({name: {"stake": x, "exact growth": Z.kelly_growth(x, p, b),
                           "quadratic growth": Z.quadratic_growth(x, p, b)}
                    for name, x in [("half Kelly", f / 2), ("full Kelly", f), ("twice Kelly", 2 * f)]}).T)

# %% [markdown]
# ## Step 2: How much leverage would Kelly put on SPY?

# %%
spy = R.simple_returns(data.load_prices("SPY")["adj_close"])
ff = data.load_factors()
excess = (spy - ff["rf"].reindex(spy.index)).dropna()
mu, vol = excess.mean() * 252, excess.std() * np.sqrt(252)
years = len(excess) / 252
sharpe = mu / vol
history = data.load_factors(start="1963-07-01", end="2014-12-31")["mkt_rf"]
h_sharpe, h_years = history.mean() / history.std() * np.sqrt(252), len(history) / 252
skeptical = V.sharpe_posterior(sharpe, 1 / np.sqrt(years), prior_sd=0.5)
from_history = V.sharpe_posterior(sharpe, 1 / np.sqrt(years), prior_mean=h_sharpe,
                                  prior_sd=1 / np.sqrt(h_years))
print(f"SPY over cash, {years:.1f} years: mean {mu:.4f}, volatility {vol:.4f}, Sharpe {sharpe:.4f}")
print(f"The market over cash, 1963-2014 ({h_years:.1f} years): Sharpe {h_sharpe:.4f}")
leverage = pd.DataFrame({
    "plug-in (2015-2025 only)": {"Sharpe used": sharpe},
    "skeptical prior, N(0, 0.5)": {"Sharpe used": skeptical["posterior mean"]},
    "prior from 1963-2014": {"Sharpe used": from_history["posterior mean"]},
}).T
leverage["full Kelly leverage"] = leverage["Sharpe used"] / vol
leverage["half Kelly leverage"] = leverage["full Kelly leverage"] / 2
print(leverage)

# %% [markdown]
# ## Step 3: What estimating the mean costs

# %%
s, T = from_history["posterior mean"], years
print(f"True Sharpe {s:.4f}, estimated from {T:.1f} years. Best fraction of plug-in Kelly: "
      f"{Z.best_fraction(s, T):.4f}")
rows = {}
for c in (0.25, 0.5, Z.best_fraction(s, T), 1.0, 2.0):
    sim = Z.simulate_plug_in(s, vol, T, fraction=c, n=200_000, seed=0)
    rows[f"{c:.2f} x plug-in Kelly"] = {"formula": Z.plug_in_growth(s, T, c),
                                        "simulated": sim["mean growth"],
                                        "share with negative growth": sim["share losing"]}
print(pd.DataFrame(rows).T)
print(f"Growth with the true mean known, full Kelly: {s ** 2 / 2:.4f}")

# %% [markdown]
# ## Step 4: Kelly weights for SPY and Candidate B

# %%
rf_m = F.to_monthly(ff)["rf"]
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
b_ret, b_w = SG.tsmom(etfs, rf=rf_m)
spy_m = F.to_monthly(spy) - rf_m
X = pd.concat({"SPY": spy_m, "B": b_ret}, axis=1).dropna()
cov = X.cov() * 12
gross_b = b_w.abs().sum(axis=1).mean()
per_unit = pd.Series({"SPY": 1.0, "B": gross_b})
# Posterior means: SPY from the history prior (Step 2); B from Session 13 (Step 7 there):
# posterior Sharpe ratio over cash after costs, 2007-2025, of 0.3461.
posterior = pd.Series({"SPY": from_history["posterior mean"] * np.sqrt(cov.loc["SPY", "SPY"]),
                       "B": 0.3461 * np.sqrt(cov.loc["B", "B"])})
sample = X.mean() * 12
print(f"B's gross exposure per unit of weight, on average: {gross_b:.4f}")
kelly = pd.DataFrame({
    "full Kelly, sample means": Z.kelly_weights(sample, cov),
    "full Kelly, posterior means": Z.kelly_weights(posterior, cov),
    "half Kelly, posterior means": Z.kelly_weights(posterior, cov, fraction=0.5),
    "half Kelly, posterior, Reg T": Z.kelly_weights(posterior, cov, fraction=0.5, max_gross=2.0,
                                                    gross_per_unit=per_unit),
}).T
kelly["gross exposure"] = kelly["SPY"] + kelly["B"] * gross_b
kelly["growth over cash"] = [Z.growth_rate(w[["SPY", "B"]], posterior, cov)
                                          for _, w in kelly.iterrows()]
print(kelly)

# %% [markdown]
# ## Step 5: Three sizings, and what margin each needs

# %%
rp = A.methods()["risk parity"].fit(X).weights_
sizings = {
    "SPY 80%, sleeve 20%": pd.Series({"SPY": 0.8, "B": 0.2}),
    "risk parity": pd.Series(rp, index=X.columns),
    "half Kelly within Reg T": kelly.loc["half Kelly, posterior, Reg T", ["SPY", "B"]].astype(float),
}
print(pd.DataFrame(sizings).T)
classes = {t: "equity or narrow-based index" for t in SG.TREND_UNIVERSE}
classes["SPY"] = "high-cap broad-based index"
equity = 100_000
rows = {}
for name, w in sizings.items():
    need = []
    for _, row in b_w.loc["2016-01":"2025-11"].iterrows():
        pos = (row * w["B"]).add(pd.Series({"SPY": w["SPY"]}), fill_value=0.0) * equity
        rt = Z.reg_t(pos)
        need.append({"long": rt["long"], "Reg T initial": rt["initial"], "maintenance": rt["maintenance"],
                     "portfolio margin": Z.portfolio_margin(pos, classes)})
    need = pd.DataFrame(need)
    rows[name] = {"average long": need["long"].mean(), "largest long": need["long"].max(),
                  "months long > equity": int((need["long"] > equity).sum()),
                  "Reg T initial": need["Reg T initial"].max(),
                  "maintenance": need["maintenance"].max(),
                  "portfolio margin": need["portfolio margin"].max()}
print(f"\nPer ${equity:,} of equity, over the 119 month-ends from January 2016 to November 2025.")
print("The last three columns are the largest requirement in any month.")
print(pd.DataFrame(rows).T.to_string(float_format="{:,.0f}".format))

# %% [markdown]
# ## Step 6: The draft memo's numbers, 2016 to 2025

# %%
def long_history(t):
    early = data.load_prices(t, start="2005-01-01", end="2014-12-31")
    return pit.splice_adjusted(early, data.load_prices(t))


ff_long = pd.concat([data.load_factors(start="2005-01-01", end="2014-12-31"), ff])
rf_long = F.to_monthly(ff_long)["rf"]
etfs_long = pd.concat({t: long_history(t) for t in SG.TREND_UNIVERSE}, axis=1).dropna()
b_long, bw_long = SG.tsmom(etfs_long, rf=rf_long)
turnover = bw_long.diff().abs().sum(axis=1).shift(1).reindex(b_long.index).fillna(0.0)
short = bw_long.clip(upper=0).abs().sum(axis=1).shift(1).reindex(b_long.index)
b_net = b_long - turnover * 5 / 1e4 - short * rf_long.reindex(b_long.index)   # Session 13's costs
spy_d = R.simple_returns(long_history("SPY"))
spy_long = F.to_monthly(spy_d)
rsp_long = F.to_monthly(R.simple_returns(long_history("RSP")))
targeted, _ = P.vol_targeted(spy_d, 0.15, rf=ff_long["rf"])
total = pd.DataFrame({name: rf_long + w["SPY"] * (spy_long - rf_long) + w["B"] * b_net
                      for name, w in sizings.items()})
total["hold SPY"] = spy_long
total["hold RSP (equal weight)"] = rsp_long
total["SPY at 15% volatility"] = F.to_monthly(targeted)
total = total.dropna()
window = total.loc["2016-02":"2025-12"]
ex = window.sub(rf_long.reindex(window.index), axis=0)
print("Months:", window.index[0].date(), "to", window.index[-1].date(), f"({len(window)})")
print(pd.DataFrame({"mean (annual)": window.mean() * 12, "volatility (annual)": window.std() * np.sqrt(12),
                    "Sharpe": ex.mean() / ex.std() * np.sqrt(12),
                    "max drawdown": [R.max_drawdown((1 + window[c]).cumprod()) for c in window]}))
print("\nOne-month losses at 95%")
print(pd.DataFrame({"VaR": [K.historical_var(window[c], 0.95) for c in window],
                    "ES": [K.historical_es(window[c], 0.95) for c in window]}, index=window.columns))

# %% [markdown]
# ## Step 7: Stress replays

# %%
replays = {"Sep 2008 to Feb 2009": ("2008-09", "2009-02"), "Feb to Mar 2020": ("2020-02", "2020-03"),
           "2022": ("2022-01", "2022-12")}
print(pd.DataFrame({name: (1 + total.loc[a:z]).prod() - 1 for name, (a, z) in replays.items()}))
