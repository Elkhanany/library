# %% [markdown]
# # Session 12: The trial registry and multiple testing

# %%
import numpy as np
import pandas as pd

from edgelab import costs as C
from edgelab import data, factors as F, signals as SG
from edgelab import registry as RG

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)
reg = RG.Registry("research/trials_s12.jsonl")
reg.path.unlink(missing_ok=True)          # start the demonstration from an empty registry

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
    reg.log("trend", {"lookback": name}, trend[name])
table = reg.table()[["params", "n", "sharpe", "skew", "kurtosis"]]
table["annual Sharpe"] = table["sharpe"] * np.sqrt(12)
print(table)
print("Trials logged:", reg.count(), " months each:", len(trend))

# %% [markdown]
# ## Step 2: Did any variant beat cash, after the search?

# %%
print("SPA p-values:", RG.spa_test(trend, reps=5000, seed=1))
print("StepM, variants that beat cash:", RG.stepm_test(trend, reps=5000, seed=1))

# %% [markdown]
# ## Step 3: Deflate the Sharpe ratio of the variant you chose

# %%
chosen = reg.table().iloc[-1]                 # the 12-month variant, Candidate B
dsr_inputs = {"per-period Sharpe": chosen["sharpe"], "months": chosen["n"],
              "trials": reg.count(), "variance of trial Sharpes": reg.table()["sharpe"].var(ddof=1)}
print(pd.Series(dsr_inputs))
print(pd.Series({
    "expected best Sharpe from luck (per month)": RG.expected_max_sharpe(reg.count(), dsr_inputs["variance of trial Sharpes"]),
    "probabilistic Sharpe ratio": RG.probabilistic_sharpe(chosen["sharpe"], chosen["n"], chosen["skew"], chosen["kurtosis"]),
    "deflated Sharpe ratio": RG.deflated_sharpe(chosen["sharpe"], chosen["n"], chosen["skew"], chosen["kurtosis"],
                                                reg.count(), dsr_inputs["variance of trial Sharpes"]),
}))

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
