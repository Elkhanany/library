# %% [markdown]
# # Session 1: Open the account
#
# Build the $100,000 ledger, compute its returns, and check them against
# Yahoo's adjusted prices. Run each cell in order from the `lab` folder.

# %%
import pandas as pd

from edgelab import data, ledger
from edgelab import returns as R

pd.set_option("display.float_format", "{:,.4f}".format)
pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)

# %% [markdown]
# ## Step 1: Load SPY prices and dividends

# %%
spy = data.load_prices("SPY")
print(spy[["close", "adj_close", "dividends"]].head(3))
print("Trading days:", len(spy))
print("Dividends paid:", int((spy["dividends"] > 0).sum()))

# %% [markdown]
# ## Step 2: Run the account

# %%
account, daily = ledger.buy_and_hold(spy, "SPY", deposit=100_000)
print(account.journal().head(4)[["date", "kind", "quantity", "price", "amount", "cash_after"]])
print(daily.tail(1))

# %% [markdown]
# ## Step 3: Check your ledger against the library

# %%
_, exact = ledger.buy_and_hold(spy, "SPY", deposit=100_000, fractional=True)
check = pd.Series({
    "price only (close)": R.total_return(spy["close"]),
    "Yahoo adjusted close": R.total_return(spy["adj_close"]),
    "ledger, fractional shares": R.total_return(exact["equity"]),
    "ledger, whole shares": R.total_return(daily["equity"]),
})
print(check)
print("Gap, fractional ledger minus Yahoo:",
      f"{check['ledger, fractional shares'] - check['Yahoo adjusted close']:.5f}")

# %% [markdown]
# ## Step 4: Summarize the account

# %%
eq = daily["equity"]
r = R.simple_returns(eq)
summary = pd.Series({
    "final equity": eq.iloc[-1],
    "total return": R.total_return(eq),
    "CAGR": R.cagr(eq),
    "time-weighted return": R.time_weighted_return(eq, daily["flow"]),
    "money-weighted return (annual)": R.money_weighted_return(
        daily["flow"], eq.iloc[-1], eq.index[-1]),
    "annualized volatility": R.annualized_volatility(r),
    "maximum drawdown": R.max_drawdown(eq),
    "worst drawdown date": R.drawdown(eq).idxmin().date(),
})
print(summary)

# %% [markdown]
# ## Step 5: Read the four ledger numbers

# %%
last = {"SPY": spy["close"].iloc[-1]}
print(account.exposures(last))

# %% [markdown]
# ## Exercise: add $20,000 at the bottom of March 2020

# %%
_, topped = ledger.buy_and_hold(spy, "SPY", deposit=100_000,
                                deposits={"2020-03-23": 20_000})
teq = topped["equity"]
print(pd.Series({
    "final equity": teq.iloc[-1],
    "time-weighted return": R.time_weighted_return(teq, topped["flow"]),
    "money-weighted return (annual)": R.money_weighted_return(
        topped["flow"], teq.iloc[-1], teq.index[-1]),
    "CAGR of the original account": R.cagr(eq),
}))
