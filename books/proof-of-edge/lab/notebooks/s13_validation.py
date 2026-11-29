# %% [markdown]
# # Session 13: Out-of-sample tests, purged cross-validation and the verdicts

# %%
import numpy as np
import pandas as pd
from scipy import stats as st

from edgelab import data, factors as F, factor_research as FR, pit, signals as SG
from edgelab import stats as S
from edgelab import validation as V

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: The rule
#
# A candidate's edge is the return it adds over the passive choice it would
# replace: for A, the market; for B, its passive twin, the same five ETFs
# with the same volatility scaling, always long. The edge is the alpha of a
# regression on that benchmark. A candidate enters the shortlist only if all
# three hold:
# 1. Its edge is positive on data it was not designed on.
# 2. Its edge is positive with no hindsight in its parameters: walk-forward
#    for B, and for A the fund you could have bought.
# 3. On all the data, after costs, the posterior probability that the edge's
#    true information ratio is above zero is at least 0.8.

# %% [markdown]
# ## Step 2: Candidate B before 2015, on data it was not designed on

# %%
def long_history(t):
    early = data.load_prices(t, start="2005-01-01", end="2014-12-31")
    return pit.splice_adjusted(early, data.load_prices(t))


def edge(returns, benchmark, lags=3):
    """The alpha of `returns` over `benchmark`, both already in excess of cash."""
    return F.factor_regression(returns, benchmark.rename("benchmark").to_frame(), ["benchmark"],
                               hac_lags=lags, zero_cost=True)


etfs = pd.concat({t: long_history(t) for t in SG.TREND_UNIVERSE}, axis=1).dropna()
ff_long = F.to_monthly(pd.concat([data.load_factors(start="2005-01-01", end="2014-12-31"), data.load_factors()]))
variants = pd.DataFrame({f"{lb}m": SG.tsmom(etfs, lookback=lb, rf=ff_long["rf"])[0]
                         for lb in (1, 2, 3, 6, 9, 12)}).dropna()
b, b_weights = SG.tsmom(etfs, rf=ff_long["rf"])
passive, _ = SG.tsmom(etfs, rf=ff_long["rf"], long_only=True)
print("Months:", variants.index[0].date(), "to", variants.index[-1].date())
rows = {}
for label, a, z in [("2007-2014 (before)", None, "2014"), ("2016-2025 (design window)", "2016-02", None)]:
    fit = edge(b.loc[a:z], passive)
    rows[label] = {"Sharpe against cash": S.sharpe(b.loc[a:z], periods=12),
                   "Sharpe of the passive twin": S.sharpe(passive.loc[a:z], periods=12),
                   "alpha over passive (annual)": fit.params["const"] * 12,
                   "t-statistic": fit.tvalues["const"], "months": fit.nobs}
print(pd.DataFrame(rows))
crisis = b.loc["2008-09":"2009-02"]
print("Trend sleeve, September 2008 to February 2009:", f"{(1 + crisis).prod() - 1:.4f}")

# %% [markdown]
# ## Step 3: Walk-forward selection of the lookback

# %%
oos, chosen = V.walk_forward(variants, train_size=36, test_size=12)
print("Out-of-sample months:", len(oos), " Sharpe:", f"{S.sharpe(oos, periods=12):.4f}")
print(chosen.value_counts())
print("Always 12 months, same months:", f"{S.sharpe(variants.loc[oos.index, '12m'], periods=12):.4f}")
wf = edge(oos, passive)
print("Walk-forward alpha over passive:", f"{wf.params['const'] * 12:.4f}",
      " t-statistic:", f"{wf.tvalues['const']:.4f}")

# %% [markdown]
# ## Step 4: Combinatorial purged cross-validation

# %%
cpcv = V.cpcv_sharpes(variants, n_folds=6, n_test_folds=2, purge=1, embargo=12)
print(cpcv.describe()[["count", "mean", "min", "50%", "max"]])
print("Share of splits with a positive out-of-sample Sharpe:", f"{(cpcv > 0).mean():.3f}")
print(V.fold_sharpes(variants["12m"], n_folds=6).rename(columns={"Sharpe": "12m Sharpe"}))

# %% [markdown]
# ## Step 5: Candidate A over 60 years, before and after publication

# %%
q_long = FR.load_sorted_portfolios("operating profitability", start="1963-07-01", end="2025-12-31")
ff_monthly = pd.concat([F.to_monthly(data.load_factors(start="1963-07-01", end="2014-12-31")),
                        F.to_monthly(data.load_factors())])
for label, a, z in [("1963-2012 (before Novy-Marx 2013)", "1963", "2012"), ("2013-2025 (after)", "2013", "2025")]:
    t = F.summarize(F.factor_regression(q_long.loc[a:z, "Hi 20"], ff_monthly, F.CAPM, hac_lags=3), periods=12)
    s = F.summarize(F.factor_regression(FR.spread(q_long.loc[a:z]), ff_monthly, F.CAPM, hac_lags=3,
                                        zero_cost=True), periods=12)
    print(f"\n{label}")
    print(pd.DataFrame({"top quintile": t.loc["alpha (annual)"], "high minus low": s.loc["alpha (annual)"]}).T)

# %% [markdown]
# ## Step 6: Costs and financing for Candidate B

# %%
turnover = b_weights.diff().abs().sum(axis=1).shift(1).reindex(b.index).fillna(0.0)
short = b_weights.clip(upper=0).abs().sum(axis=1).shift(1).reindex(b.index)
no_interest = short * ff_long["rf"].reindex(b.index)        # short proceeds earn nothing
b_net = b - turnover * 5 / 1e4 - no_interest
print(pd.DataFrame({label: {"trading at 5 bps (annual)": (turnover * 5 / 1e4).loc[a:z].mean() * 12,
                            "no interest on short proceeds (annual)": no_interest.loc[a:z].mean() * 12,
                            "edge before costs (annual)": b.loc[a:z].mean() * 12}
                    for label, a, z in [("2007-2025", None, None), ("2016-2025", "2016-02", None)]}))

# %% [markdown]
# ## Step 7: Bayesian updating, and the verdicts

# %%
def posterior(fit, periods):
    return V.sharpe_posterior(V.information_ratio(fit, periods), 1 / np.sqrt(fit.nobs / periods), prior_sd=0.5)


def against_cash(r):
    return V.sharpe_posterior(S.sharpe(r, periods=12), 1 / np.sqrt(len(r) / 12), prior_sd=0.5)


qual = pd.concat([data.load_prices("QUAL", start="2013-07-01", end="2014-12-31"),
                  data.load_prices("QUAL")])["adj_close"].pct_change().dropna()
ff_qual = pd.concat([data.load_factors(start="2013-07-01", end="2014-12-31"), data.load_factors()])
fit_a = F.factor_regression(qual, ff_qual, F.CAPM)
print("QUAL from", qual.index[0].date(), " CAPM alpha:", f"{fit_a.params['const'] * 252:.4f}",
      " t-statistic:", f"{fit_a.tvalues['const']:.4f}")
print(pd.DataFrame({
    "B over passive, 2007-2025, after costs": posterior(edge(b_net, passive), 12),
    "B over passive, 2007-2025, before costs": posterior(edge(b, passive), 12),
    "B over cash, 2007-2025, after costs": against_cash(b_net),
    "B over cash, 2016-2025, before costs": against_cash(b.loc["2016-02":]),
    "A as QUAL, July 2013-2025": posterior(fit_a, 252),
    "A as the paper portfolio, 1963-2025": posterior(F.factor_regression(q_long["Hi 20"], ff_monthly, F.CAPM,
                                                                         hac_lags=3), 12),
}).T)

# %% [markdown]
# ## Step 8: How long a record would prove B's edge?

# %%
fit_b = edge(b_net, passive)
hedged = b_net - fit_b.params["benchmark"] * passive.reindex(b_net.index)
records = {"over passive, 2007-2025": hedged, "over cash, 2007-2025": b_net,
           "over cash, 2016-2025": b_net.loc["2016-02":]}
print(pd.DataFrame({k: {"monthly Sharpe": r.mean() / r.std(), "months observed": len(r),
                        "years needed at 95%": V.min_track_record(r.mean() / r.std(), st.skew(r),
                                                                  st.kurtosis(r, fisher=False)) / 12}
                    for k, r in records.items()}).T)

# %% [markdown]
# ## Step 9: Seal the future

# %%
try:
    data.load_prices("SPY", start="2026-01-01", end="2026-06-30")
except data.SealedDataError as err:
    print("Refused:", err)
