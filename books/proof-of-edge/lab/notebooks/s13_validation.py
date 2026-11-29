# %% [markdown]
# # Session 13: Out-of-sample tests, purged cross-validation and the verdicts

# %%
import numpy as np
import pandas as pd

from edgelab import data, factors as F, factor_research as FR, signals as SG
from edgelab import stats as S
from edgelab import validation as V

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: The rule, written down before the test
#
# A candidate's edge is the return it adds over what it replaces: over cash
# for B, over the market for A. A candidate enters the shortlist only if
# all three hold:
# 1. Its edge is positive on data it was not designed on.
# 2. Its edge is positive with no hindsight in its parameters: walk-forward
#    for B, and for A the fund you could have bought.
# 3. On all the data, the posterior probability that the edge's true Sharpe
#    ratio (or information ratio) is above zero is at least 0.8.

# %% [markdown]
# ## Step 2: Candidate B before 2015, on data it was not designed on

# %%
def long_history(t):
    early = data.load_prices(t, start="2005-01-01", end="2014-12-31")
    return pd.concat([early, data.load_prices(t)])["adj_close"]

etfs = pd.concat({t: long_history(t) for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_long = F.to_monthly(pd.concat([data.load_factors(start="2005-01-01", end="2014-12-31"), data.load_factors()]))
variants = pd.DataFrame({f"{lb}m": SG.tsmom(etfs, lookback=lb, rf=ff_long["rf"])[0]
                         for lb in (1, 2, 3, 6, 9, 12)}).dropna()
pre, post = variants.loc[:"2014", "12m"], variants.loc["2016-02":, "12m"]
print("Months:", variants.index[0].date(), "to", variants.index[-1].date())
print(pd.DataFrame({"2007-2014 (before)": {"Sharpe": S.sharpe(pre, periods=12), "months": len(pre)},
                    "2016-2025 (design window)": {"Sharpe": S.sharpe(post, periods=12), "months": len(post)}}))
crisis = variants.loc["2008-09":"2009-02", "12m"]
print("Trend sleeve, September 2008 to February 2009:", f"{(1 + crisis).prod() - 1:.4f}")

# %% [markdown]
# ## Step 3: Walk-forward selection of the lookback

# %%
oos, chosen = V.walk_forward(variants, train_size=36, test_size=12)
print("Out-of-sample months:", len(oos), " Sharpe:", f"{S.sharpe(oos, periods=12):.4f}")
print(chosen.value_counts())
print("Always 12 months, same months:", f"{S.sharpe(variants.loc[oos.index, '12m'], periods=12):.4f}")

# %% [markdown]
# ## Step 4: Combinatorial purged cross-validation

# %%
cpcv = V.cpcv_sharpes(variants, n_folds=6, n_test_folds=2, purge=1, embargo=1)
print(cpcv.describe()[["count", "mean", "min", "50%", "max"]])
print("Share of splits with a positive out-of-sample Sharpe:", f"{(cpcv > 0).mean():.3f}")

# %% [markdown]
# ## Step 5: Candidate A over 60 years, before and after publication

# %%
q_long = FR.load_sorted_portfolios("operating profitability", start="1963-07-01", end="2025-12-31")
ff_monthly = pd.concat([F.to_monthly(data.load_factors(start="1963-07-01", end="2014-12-31")),
                        F.to_monthly(data.load_factors())])
for label, a, b in [("1963-2012 (before Novy-Marx 2013)", "1963", "2012"), ("2013-2025 (after)", "2013", "2025")]:
    t = F.summarize(F.factor_regression(q_long.loc[a:b, "Hi 20"], ff_monthly, F.CAPM, hac_lags=3), periods=12)
    s = F.summarize(F.factor_regression(FR.spread(q_long.loc[a:b]), ff_monthly, F.CAPM, hac_lags=3), periods=12)
    print(f"\n{label}")
    print(pd.DataFrame({"top quintile": t.loc["alpha (annual)"], "high minus low": s.loc["alpha (annual)"]}).T)

# %% [markdown]
# ## Step 6: Bayesian updating, and the verdicts

# %%
se_b = 1 / np.sqrt(len(post) / 12)
post_b = V.sharpe_posterior(S.sharpe(post, periods=12), se_b, prior_sd=0.5)
long_b = variants.loc[:, "12m"]
post_b_long = V.sharpe_posterior(S.sharpe(long_b, periods=12), 1 / np.sqrt(len(long_b) / 12), prior_sd=0.5)
qual = data.load_prices("QUAL")["adj_close"].pct_change().dropna()
alpha_a = F.factor_regression(qual, data.load_factors(), F.CAPM)
ir_a = alpha_a.params["const"] * 252 / np.sqrt(alpha_a.mse_resid * 252)
post_a = V.sharpe_posterior(ir_a, 1 / np.sqrt(len(qual) / 252), prior_sd=0.5)
print(pd.DataFrame({"B, 2016-2025": post_b, "B, 2007-2025": post_b_long, "A as QUAL, information ratio": post_a}).T)
