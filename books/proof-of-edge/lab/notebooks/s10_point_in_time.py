# %% [markdown]
# # Session 10: Point-in-time data and survivorship

# %%
import os

import numpy as np
import pandas as pd

from edgelab import data, pit
from edgelab import fundamentals as FU
from edgelab import returns as R

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: Does the data have every trading session, and nothing else?

# %%
spy = data.load_prices("SPY")
gaps = pit.session_gaps(spy.index)
print({"NYSE sessions": gaps["sessions"], "rows": gaps["rows"],
       "missing": len(gaps["missing"]), "extra": len(gaps["extra"])})

# %% [markdown]
# ## Step 2: A split that a naive dataset turns into a crash

# %%
nvda = data.load_prices("NVDA")
splits = pit.load_splits("NVDA").reindex(nvda.index).fillna(0.0)
raw = pit.raw_from_adjusted(nvda["close"], splits)
day = splits[splits > 0].index
print(splits[splits > 0])
print(pd.DataFrame({"printed price": raw, "adjusted close": nvda["close"],
                    "naive return": raw.pct_change(), "adjusted return": nvda["close"].pct_change()}
                   ).loc[day[-1] - pd.Timedelta(days=3):day[-1]])
print("Split-sized moves in the printed prices, with no split record:",
      [str(d.date()) for d in pit.split_errors(raw)])
print("The same check, with Yahoo's split record:", len(pit.split_errors(raw, splits)))

# %% [markdown]
# ## Step 3: How long after the year ends do the accounts become public?

# %%
FU.set_identity(os.environ.get("EDGAR_IDENTITY", "Your Name your.email@example.com"))
lags = pd.concat([pit.filing_lags(t, n=8) for t in ["LLY", "JNJ", "JPM", "XOM", "PG", "AAPL", "MSFT", "NVDA"]])
print(lags.groupby("ticker")["lag_days"].agg(["min", "median", "max"]))
print("All filings:", len(lags), " median lag:", lags["lag_days"].median(), "days")

# %% [markdown]
# ## Step 4: Survivorship on simulated stocks, where the truth is known

# %%
print(pd.Series(pit.survivorship_simulation(n_stocks=5000, seed=0)))

# %% [markdown]
# ## Step 5: Survivorship in the S&P 500

# %%
members = pit.sp500_members()
early = pit.joined_by(members, "2015-01-01")
print({"members on the list": len(members), "list downloaded": str(members["downloaded"].iloc[0].date()),
       "joined by 2015-01-01": len(early), "joined after": len(members) - len(early)})
prices, missing = data.load_many(members["yahoo"])
close = pd.DataFrame({t: p["adj_close"] for t, p in prices.items()})
traded_2015 = close.columns[close.iloc[0].notna()]
early_cols = [t for t in early["yahoo"] if t in traded_2015]
print({"with prices from 2015-01-02": len(traded_2015), "of those, joined by 2015": len(early_cols),
       "joined later": len(traded_2015) - len(early_cols), "no Yahoo data": len(missing)})
flagged = [t for t in close if len(pit.split_errors(close[t].dropna()))]
print("Adjusted histories with a split-sized move and no split:", len(flagged))
rsp = data.load_prices("RSP")["adj_close"]
spy_tr = spy["adj_close"]
paths = {
    "today's members, equal weight": pit.equal_weight(close[traded_2015], rebalance="QE"),
    "members by 2015, equal weight": pit.equal_weight(close[early_cols], rebalance="QE"),
    "RSP (the real equal-weight index fund)": rsp / rsp.iloc[0],
    "SPY": spy_tr / spy_tr.iloc[0],
}
print(pd.DataFrame({k: {"CAGR": R.cagr(v), "growth of $1": v.iloc[-1]} for k, v in paths.items()}).T)
