# %% [markdown]
# # Session 4: Edge, expectancy and uncertainty

# %%
import numpy as np
import pandas as pd

from edgelab import data, factors as F
from edgelab import returns as R
from edgelab import stats as S

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: Expected value per trade

# %%
trades = pd.DataFrame({
    "p_win": [0.90, 0.35],
    "avg_win": [1.0, 3.0],
    "avg_loss": [9.5, 1.0],
}, index=["iron condor", "trend trade"])
trades["EV"] = [S.expected_value(*row) for row in trades[["p_win", "avg_win", "avg_loss"]].to_numpy()]
trades["EV after 0.10 cost"] = [S.expected_value(*row, cost=0.10)
                                for row in trades[["p_win", "avg_win", "avg_loss"]].to_numpy()]
trades["break-even win rate"] = [S.breakeven_win_rate(w, l) for w, l in
                                 trades[["avg_win", "avg_loss"]].to_numpy()]
print(trades)

# %% [markdown]
# ## Step 2: How sure are you of SPY's Sharpe ratio?

# %%
ff = data.load_factors()
spy = R.simple_returns(data.load_prices("SPY")["adj_close"])
rf = ff["rf"]
years = len(spy) / 252
print(pd.Series({
    "Sharpe": S.sharpe(spy, rf),
    "standard error (Mertens)": S.sharpe_standard_error(spy, rf),
    "t-statistic": S.sharpe_t_stat(spy, rf),
    "years of data": years,
}))
print(pd.Series(S.bootstrap_sharpe(spy, rf, reps=2000, seed=7)))

# %% [markdown]
# ## Step 3: How long to prove Lilly's alpha?

# %%
lly = R.simple_returns(data.load_prices("LLY")["adj_close"])
res = F.factor_regression(lly, ff, F.FF5_MOM)
active = (lly - spy).dropna()
measures = {"six-factor alpha": (res.params["const"] * 252, np.sqrt(res.mse_resid * 252)),
            "return minus SPY": (active.mean() * 252, active.std(ddof=1) * np.sqrt(252))}
z20 = S.bonferroni_z(20)
print(pd.DataFrame({name: {
    "edge (annual)": a, "tracking error": te, "information ratio": a / te,
    "years, 1 test": S.years_to_prove(a, te),
    "years, 1 test, 80% power": S.years_to_prove(a, te, power=0.8),
    "years, 20 tests": S.years_to_prove(a, te, z20),
    "years, 20 tests, 80% power": S.years_to_prove(a, te, z20, power=0.8),
} for name, (a, te) in measures.items()}))
print("Years in the sample:", f"{len(res.resid) / 252:.2f}")

# %% [markdown]
# ## Step 4: The best of 200 strategies with no edge

# %%
rng = np.random.default_rng(11)
noise = pd.DataFrame(rng.normal(0, 0.01, (252 * 5, 200)))
sharpes = noise.apply(S.sharpe)
print(pd.Series({"best Sharpe of 200": sharpes.max(),
                 "median": sharpes.median(),
                 "share above 0.5": (sharpes > 0.5).mean()}))
