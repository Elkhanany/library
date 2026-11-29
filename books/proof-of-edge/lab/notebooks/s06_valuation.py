# %% [markdown]
# # Session 6: Discounting and the expectations in a price

# %%
import os

import numpy as np
import pandas as pd

from edgelab import data, factors as F, fundamentals as FU
from edgelab import returns as R
from edgelab import events as E, valuation as V

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)
FU.set_identity(os.environ.get("EDGAR_IDENTITY", "Your Name your.email@example.com"))

# %% [markdown]
# ## Step 1: What was known on the filing date

# %%
filed, fin = FU.annual_report("LLY", 2024)
income, cash = FU.statement(fin, "income"), FU.statement(fin, "cash_flow")
P = "2024-12-31"
operating = FU.line(cash, "NetCashProvidedByUsedInOperatingActivities", P)
fcf0 = operating + FU.line(cash, "CapitalExpenses", P)
shares = FU.line(income, "SharesFullyDilutedAverage", P)
lly = data.load_prices("LLY")
price = lly["close"].asof(filed)
market_cap = price * shares
print(pd.Series({"filing date": filed.date(), "price": price, "diluted shares (millions)": shares / 1e6,
                 "market value ($ billions)": market_cap / 1e9, "free cash flow ($ billions)": fcf0 / 1e9,
                 "operating cash flow ($ billions)": operating / 1e9,
                 "free cash flow yield": fcf0 / market_cap}))

# %% [markdown]
# ## Step 2: A discount rate from data available on that date

# %%
ff = data.load_factors()
before = R.simple_returns(lly["adj_close"]).loc[:filed - pd.Timedelta(days=1)]
beta = F.factor_regression(before, ff.loc[:filed], F.CAPM).params["mkt_rf"]
rf, erp = 0.045, 0.05
r = V.cost_of_equity(rf, beta, erp)
print(pd.Series({"beta, 2015 to the filing date": beta, "risk-free rate (assumed)": rf,
                 "equity risk premium (assumed)": erp, "cost of equity": r}))

# %% [markdown]
# ## Step 3: The growth the price requires

# %%
g2, years = 0.03, 10
depreciation = FU.line(cash, "DepreciationDepletionAndAmortization", P)
implied = pd.Series({
    "from free cash flow": V.implied_growth(market_cap, fcf0, years, g2, r),
    "from operating cash flow less depreciation": V.implied_growth(market_cap, operating - depreciation,
                                                                   years, g2, r),
    "from operating cash flow": V.implied_growth(market_cap, operating, years, g2, r),
})
print(implied)
print("Share of value after year 10:", f"{V.terminal_share(fcf0, implied.iloc[0], years, g2, r):.3f}")

# %% [markdown]
# ## Step 4: How sensitive is that answer?

# %%
grid = pd.DataFrame({f"g2 = {g:.0%}": [V.implied_growth(market_cap, fcf0, years, g, rate)
                                        for rate in (0.07, 0.08, 0.09, 0.10)]
                     for g in (0.02, 0.03, 0.04)},
                    index=[f"r = {x:.0%}" for x in (0.07, 0.08, 0.09, 0.10)])
print(grid)

# %% [markdown]
# ## Step 5: What happened next (not known on the filing date)

# %%
filed25, fin25 = FU.annual_report("LLY", 2025)
cash25 = FU.statement(fin25, "cash_flow")
Q = "2025-12-31"
fcf1 = (FU.line(cash25, "NetCashProvidedByUsedInOperatingActivities", Q)
        + FU.line(cash25, "CapitalExpenses", Q))
print(pd.Series({"fiscal 2025 10-K filed": filed25.date(), "free cash flow 2025 ($ billions)": fcf1 / 1e9,
                 "growth over 2024": fcf1 / fcf0 - 1,
                 "growth the price required, per year": implied.iloc[0]}))

# %% [markdown]
# ## Step 6: Lilly's earnings releases, from EDGAR

# %%
releases = E.earnings_releases("LLY")
print(len(releases), "releases on Form 8-K, Item 2.02")
late = releases["accepted"].dt.time >= pd.Timestamp("09:30").time()
print(releases[late].to_string(index=False))

# %% [markdown]
# ## Step 7: How fast did the price absorb the news?

# %%
stock = R.simple_returns(lly["adj_close"])
market = R.simple_returns(data.load_prices("SPY")["adj_close"])
abnormal, sigma = E.abnormal_returns(stock, market, releases["event_day"])
print(E.summarize_events(abnormal, {"day 0": (0, 0), "days -1 to 1": (-1, 1),
                                    "days 2 to 20": (2, 20)}))
print("\nOrdinary day's surprise (median sigma):", f"{sigma.median():.4f}")
print("Ordinary days of variance in one earnings day:",
      f"{(abnormal.loc[0] ** 2).mean() / (sigma ** 2).mean():.1f}")
drift = E.cumulative(abnormal, 2, 20).groupby(abnormal.loc[0] > 0).agg(["mean", "std", "count"])
drift.index = ["after a fall on day 0", "after a rise on day 0"]
print("\nDays 2 to 20:")
print(drift)
