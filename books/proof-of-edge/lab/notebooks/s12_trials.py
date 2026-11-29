# %% [markdown]
# # Session 12: The trial registry and multiple testing

# %%
import numpy as np
import pandas as pd

from edgelab import costs as C
from edgelab import data, factors as F, factor_research as FR, signals as SG
from edgelab import registry as RG

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)
reg = RG.Registry("research/trials_s12.jsonl")     # append-only: a rerun logs nothing new

# %% [markdown]
# ## Step 1: Log every trend variant you tried

# %%
etfs = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_m = F.to_monthly(data.load_factors())
variants = {}
for lb in (1, 2, 3, 6, 9, 12):
    r, _ = SG.tsmom(etfs, lookback=lb, rf=ff_m["rf"])
    variants[f"{lb}m"] = r
trend = pd.DataFrame(variants).dropna()
for name in trend:
    reg.log("trend", {"lookback": name}, trend[name], periods=12)
table = reg.table("trend")[["params", "n", "sharpe", "skew", "kurtosis", "annual_sharpe"]]
print(table)
print("Trend trials logged:", reg.count("trend"), " months each:", len(trend))

# %% [markdown]
# ## Step 2: Did any variant beat cash, or the passive twin, after the search?

# %%
passive, _ = SG.tsmom(etfs, rf=ff_m["rf"], long_only=True)
print("SPA p-values against cash:", RG.spa_test(trend, reps=5000, seed=1))
print("StepM, variants that beat cash:", RG.stepm_test(trend, reps=5000, seed=1))
print("SPA p-values against the passive twin:", RG.spa_test(trend, benchmark=passive, reps=5000, seed=1))

# %% [markdown]
# ## Step 3: Deflate the Sharpe ratio of the variant a search would choose

# %%
t = reg.table("trend")
t.index = t["params"].map(lambda p: p["lookback"])
v_trend = t["sharpe"].var(ddof=1)
best, fixed = t.loc[t["sharpe"].idxmax()], t.loc["12m"]
print(pd.Series({"variant with the best Sharpe": t["sharpe"].idxmax(), "trials": len(t),
                 "variance of trial Sharpes": v_trend}))
print(pd.DataFrame({
    "6m, best of six": {
        "per-period Sharpe": best["sharpe"],
        "probabilistic Sharpe ratio": RG.probabilistic_sharpe(best["sharpe"], best["n"], best["skew"], best["kurtosis"]),
        "expected best from luck": RG.expected_max_sharpe(len(t), v_trend),
        "deflated Sharpe ratio": RG.deflated_sharpe(best["sharpe"], best["n"], best["skew"], best["kurtosis"],
                                                    len(t), v_trend)},
    "12m, fixed in advance": {
        "per-period Sharpe": fixed["sharpe"],
        "probabilistic Sharpe ratio": RG.probabilistic_sharpe(fixed["sharpe"], fixed["n"], fixed["skew"],
                                                              fixed["kurtosis"]),
        "expected best from luck": np.nan, "deflated Sharpe ratio": np.nan},
}).T)

# %% [markdown]
# ## Step 4: Probability of backtest overfitting

# %%
print("Trend variants:", RG.pbo(trend, n_blocks=10))
spy = data.load_prices("SPY")["adj_close"]
rf_d = data.load_factors()["rf"].reindex(spy.index).fillna(0.0)
excess = spy.pct_change().fillna(0.0) - rf_d
sweep = {}
for fast in (10, 20, 30, 40, 50):
    for slow in (100, 150, 200, 250):
        sweep[f"{fast}/{slow}"] = C.crossover_position(spy, fast, slow).shift(1) * excess
sweep = pd.DataFrame(sweep).iloc[260:]
sharpes = sweep.mean() / sweep.std() * np.sqrt(252)
print("Moving-average sweep: best", sharpes.idxmax(), f"{sharpes.max():.3f}", " median", f"{sharpes.median():.3f}")
print("Moving-average sweep:", RG.pbo(sweep, n_blocks=16))
print("SPA p-values against cash:", RG.spa_test(sweep, reps=2000, seed=1))
print("SPA p-values against holding SPY:", RG.spa_test(sweep, benchmark=excess.iloc[260:], reps=2000, seed=1))

# %% [markdown]
# ## Step 5: Count every trial the workshop has run

# %%
for name in sweep:
    reg.log("SPY timing", {"windows": name}, sweep[name], periods=252)
quintiles = FR.load_sorted_portfolios("operating profitability")
reg.log("A: quality tilt", {"portfolio": "Hi 20"}, quintiles["Hi 20"] - ff_m["rf"].reindex(quintiles.index),
        periods=12)
sectors = pd.concat({t: data.load_prices(t)["adj_close"] for t in SG.SECTORS}, axis=1).dropna()
reg.log("C: sector reversal", {"cost_bps": 0}, SG.reversal(sectors)[0], periods=52)
everything = reg.table()
print(everything.groupby("hypothesis", sort=False).agg(trials=("id", "size"),
                                                       best_annual_Sharpe=("annual_sharpe", "max")))
v_all = everything["annual_sharpe"].var(ddof=1) / 12       # in monthly units, like the trend variants
print(pd.DataFrame({
    f"trend lookbacks only, N = {len(t)}": {
        "expected best from luck (annual)": RG.expected_max_sharpe(len(t), v_trend) * np.sqrt(12),
        "deflated Sharpe ratio of 6m": RG.deflated_sharpe(best["sharpe"], best["n"], best["skew"],
                                                          best["kurtosis"], len(t), v_trend)},
    f"every trial logged, N = {len(everything)}": {
        "expected best from luck (annual)": RG.expected_max_sharpe(len(everything), v_all) * np.sqrt(12),
        "deflated Sharpe ratio of 6m": RG.deflated_sharpe(best["sharpe"], best["n"], best["skew"],
                                                          best["kurtosis"], len(everything), v_all)},
}).T)
