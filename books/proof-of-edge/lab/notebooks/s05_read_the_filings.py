# %% [markdown]
# # Session 5: Read a business through its filings
#
# Set the EDGAR_IDENTITY environment variable to your own name and email
# address before you run this notebook, or edit the line below.

# %%
import os

import pandas as pd

from edgelab import fundamentals as FU

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)
FU.set_identity(os.environ.get("EDGAR_IDENTITY", "Your Name your.email@example.com"))

# %% [markdown]
# ## Step 1: Find the 10-K for fiscal 2024

# %%
filed, fin = FU.annual_report("LLY", 2024)
print("Filed with the SEC on", filed.date())
income = FU.statement(fin, "income")
balance = FU.statement(fin, "balance")
cash = FU.statement(fin, "cash_flow")
P, P0 = "2024-12-31", "2023-12-31"

# %% [markdown]
# ## Step 2: Read the income statement, in billions of dollars

# %%
rows = income[~income["concept"].str.contains("EarningsPerShare|WeightedAverage")]
print((rows.set_index("label")[[P, P0]] / 1e9).round(3))

# %% [markdown]
# ## Step 3: Check that the balance sheet balances

# %%
print(pd.DataFrame({p: FU.balance_check(balance, p) for p in [P, P0]}) / 1e9)

# %% [markdown]
# ## Step 4: Check that the cash flows reconcile

# %%
print(pd.DataFrame({p: FU.cash_check(cash, p) for p in [P, P0]}) / 1e9)

# %% [markdown]
# ## Step 5: Follow revenue to cash for shareholders

# %%
summary = pd.DataFrame({p: FU.shareholder_cash(income, cash, p) for p in [P, P0]})
money = summary.index[~summary.index.str.contains("margin|/")]
summary.loc[money] = summary.loc[money] / 1e9
print(summary)

# %% [markdown]
# ## Step 6: Free cash flow after buying drug candidates and companies

# %%
fcf = FU.line(cash, "NetCashProvidedByUsedInOperatingActivities", P) + FU.line(cash, "CapitalExpenses", P)
iprd = FU.line(cash, "PaymentsToAcquireInProcessResearchAndDevelopment", P)
deals = FU.line(cash, "OtherPaymentsToAcquireBusinesses", P)
print(pd.Series({"free cash flow": fcf, "purchases of in-process R&D": -iprd,
                 "acquisitions of businesses": -deals,
                 "free cash flow after both": fcf + iprd + deals}) / 1e9)
