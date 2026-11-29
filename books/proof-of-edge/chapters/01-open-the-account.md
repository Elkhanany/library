# Session 1: Open the account

## Module I: what you already own

Module I measures the $100,000 SPY position exactly: what it earned, what it risked, and how sure any estimate of it can be. By the end of the module, Sessions 1 to 4, you can:

- build a ledger that reconciles to a library's adjusted prices within a stated tolerance;
- explain the difference between arithmetic and compound returns, and compute the volatility drag;
- fit a factor regression with Newey–West errors, and say what its alpha is relative to;
- compute a Sharpe ratio's standard error, and the years needed to prove an alpha.

The module closes with a checkpoint project at the end of Session 4.

In this session, you open the workshop's running account: $100,000 in the SPDR S&P 500 ETF Trust (SPY), bought at the close on January 2, 2015. You build the ledger that records every deposit, trade and dividend. You compute the account's returns from that ledger. Then you check your numbers against the adjusted prices that Yahoo Finance publishes.

Every later session compares a candidate strategy with this account. If the account's numbers are wrong, every comparison after it is wrong too.

## Objectives

- Load daily prices and dividends, and cache them so every run uses the same data.
- Write a ledger that records deposits, trades and dividends, and refuses to spend cash it does not have.
- Run a buy-and-hold account through 11 years of real prices.
- Check your ledger against a library's output with a known-answer test.
- Compute total return, compound annual growth, time-weighted and money-weighted returns, volatility and maximum drawdown.
- Keep four numbers apart for every position: capital used, notional, collateral and market exposure.

## Before you begin

- Complete Session 0. Your `my-edge` project has a working environment, and `pytest` runs.
- Allow about 2 hours.
- You create three files: `edgelab/data.py`, `edgelab/ledger.py` and `edgelab/returns.py`.
- The finished files are in `books/proof-of-edge/lab/edgelab/`. Write your own first, then compare.

## Why the ledger comes first

A price chart is not an account. It leaves out dividends, the cash that sits idle because you can only buy whole shares, and every fee. A trading desk computes performance from a record of transactions for that reason, and so does this workshop.

The ledger is also where later sessions add short options, margin and collateral. Those are the places where capital and exposure come apart. If the ledger reconciles from the first day, those additions have something solid to sit on.

## Load prices and dividends

Yahoo Finance reports two prices for each day. The `close` is the closing price, adjusted for splits but not for dividends. SPY did not split in this window, so its `close` is the price you could have traded at. For a stock that split, such as NVIDIA, the `close` before the split is not the price on the screen that day. Session 10 rebuilds those printed prices. The `adj_close` is a series that Yahoo adjusts backward for every dividend and split, so that its percentage changes include the dividends. Dividends themselves appear on their ex-dividend date: the first day a buyer of the shares no longer receives that payment.

Write `edgelab/data.py`. The function downloads once, saves a CSV file, and reads that file on every later run. A cache matters for two reasons. The workshop runs offline after the first download. Your numbers also stay the same if Yahoo revises its history. `cache_dir` finds the project's `data/cache` folder from the location of `data.py` itself. A notebook that runs from `notebooks/` therefore reads the same cache as one that runs from the project folder, instead of downloading a second copy.

```python
import os
from pathlib import Path

import pandas as pd

START = "2015-01-01"
END = "2025-12-31"
PRICE_COLUMNS = ["open", "high", "low", "close", "adj_close", "dividends", "volume"]


def cache_dir() -> Path:
    # The project's data/cache folder, wherever a notebook runs from.
    default = Path(__file__).resolve().parents[1] / "data" / "cache"
    path = Path(os.environ.get("EDGELAB_CACHE", default))
    path.mkdir(parents=True, exist_ok=True)
    return path


def load_prices(ticker, start=START, end=END, refresh=False):
    path = cache_dir() / f"{ticker}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    import yfinance as yf

    # yfinance treats `end` as exclusive, so ask for one more day.
    stop = (pd.Timestamp(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    raw = yf.Ticker(ticker).history(start=start, end=stop,
                                    auto_adjust=False, actions=True)
    prices = raw.rename(columns={
        "Open": "open", "High": "high", "Low": "low", "Close": "close",
        "Adj Close": "adj_close", "Dividends": "dividends", "Volume": "volume",
    })[PRICE_COLUMNS]
    prices.index = pd.DatetimeIndex(raw.index.tz_localize(None).normalize(), name="date")
    prices.to_csv(path)
    return prices
```

In the reference package, `START` and `END` live in `edgelab/__init__.py`, so every module shares one study window.

To load the data, run Step 1 of `notebooks/s01_open_the_account.py`:

```python
from edgelab import data

spy = data.load_prices("SPY")
print(spy[["close", "adj_close", "dividends"]].head(3))
print("Trading days:", len(spy))
print("Dividends paid:", int((spy["dividends"] > 0).sum()))
```

The output is similar to the following:

```
               close  adj_close  dividends
date
2015-01-02  205.4300   169.2675     0.0000
2015-01-05  201.7200   166.2106     0.0000
2015-01-06  199.8200   164.6451     0.0000
Trading days: 2766
Dividends paid: 44
```

The adjusted close is about 18% below the close on the first day. That gap is every dividend paid between that day and the day of the download, folded back into the old prices. It even includes dividends paid after 2025: this workshop's cache was downloaded in November 2026, and on December 31, 2025, its adjusted close is 0.8% below the close.

Yahoo adjusts the whole history again after every new dividend. So the level of `adj_close` depends on the day you download it, while its percentage changes do not, apart from rounding. Two downloads made on different days therefore do not splice: joining them leaves a false jump where they meet. The cache freezes one download for that reason.

## Write the ledger

A ledger holds cash, a count of shares for each ticker, and a journal of every entry. Each method changes the cash and shares, then writes one line to the journal. Deposits are external flows: money that came from outside the account. Trades and dividends are not, and the difference matters when you measure returns.

Write `edgelab/ledger.py`. This listing omits docstrings and the `sell` and `withdraw` methods, which follow the same pattern. The reference file has them.

```python
import math
from dataclasses import dataclass, field

import pandas as pd


@dataclass
class Ledger:
    cash: float = 0.0
    shares: dict[str, float] = field(default_factory=dict)
    entries: list[dict] = field(default_factory=list)

    def _log(self, date, kind, ticker=None, quantity=0.0, price=0.0,
             amount=0.0, fee=0.0, flow=0.0):
        self.entries.append({
            "date": pd.Timestamp(date), "kind": kind, "ticker": ticker,
            "quantity": quantity, "price": price, "amount": amount,
            "fee": fee, "flow": flow, "cash_after": self.cash,
        })

    def deposit(self, date, amount):
        if amount <= 0:
            raise ValueError("A deposit must be positive.")
        self.cash += amount
        self._log(date, "deposit", amount=amount, flow=amount)

    def buy(self, date, ticker, quantity, price, fee=0.0):
        cost = quantity * price + fee
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
        if cost > self.cash + 1e-9:
            raise ValueError(f"Not enough cash: need {cost:,.2f}, have {self.cash:,.2f}.")
        self.cash -= cost
        self.shares[ticker] = self.shares.get(ticker, 0.0) + quantity
        self._log(date, "buy", ticker, quantity, price, -cost, fee)

    def dividend(self, date, ticker, per_share):
        amount = self.shares.get(ticker, 0.0) * per_share
        if amount > 0:
            self.cash += amount
            self._log(date, "dividend", ticker, self.shares[ticker], per_share, amount)
        return amount

    def market_value(self, prices):
        return sum(q * prices[t] for t, q in self.shares.items() if q)

    def equity(self, prices):
        return self.cash + self.market_value(prices)

    def journal(self):
        return pd.DataFrame(self.entries)

    def exposures(self, prices):
        rows = []
        for t, q in self.shares.items():
            if q:
                mv = q * prices[t]
                rows.append({"line": f"{t}, {q:g} shares", "capital": mv,
                             "notional": mv, "collateral": 0.0, "exposure": mv})
        rows.append({"line": "cash", "capital": self.cash, "notional": 0.0,
                     "collateral": 0.0, "exposure": 0.0})
        return pd.DataFrame(rows).set_index("line")
```

The `exposures` method reports four numbers for each line. The last section of this session explains them.

The `buy` method raises an error instead of letting cash go negative. A ledger that silently borrows produces returns from money you never had. Session 20 adds borrowing on purpose, with its cost.

Next, add a function to `edgelab/ledger.py` that runs an account through a price history. On the first day it deposits and buys at the close. On each ex-dividend date it credits the dividend and buys more shares with the cash. With `fractional=False` it buys whole shares only, as most brokers do for ETF purchases, and the remainder stays as cash.

```python
def buy_and_hold(prices, ticker, deposit=100_000.0, reinvest=True,
                 fractional=False, fee=0.0, deposits=None):
    extra = {pd.Timestamp(d): a for d, a in (deposits or {}).items()}
    missing = [d.date() for d in extra if d not in prices.index]
    if missing:
        raise ValueError(f"No prices on {missing}: a deposit must fall on a trading day.")
    ledger = Ledger()
    rows = []
    for i, (date, row) in enumerate(prices.iterrows()):
        flow = 0.0
        if i == 0:
            ledger.deposit(date, deposit)
            flow = deposit
            _invest(ledger, date, ticker, row["close"], fractional, fee)
        if row["dividends"] > 0 and i > 0:
            ledger.dividend(date, ticker, row["dividends"])
            if reinvest:
                _invest(ledger, date, ticker, row["close"], fractional, fee)
        if date in extra:
            ledger.deposit(date, extra[date])
            flow += extra[date]
            _invest(ledger, date, ticker, row["close"], fractional, fee)
        holdings = ledger.market_value({ticker: row["close"]})
        rows.append({"date": date, "cash": ledger.cash, "holdings": holdings,
                     "equity": ledger.cash + holdings, "flow": flow})
    return ledger, pd.DataFrame(rows).set_index("date")


def _invest(ledger, date, ticker, price, fractional, fee):
    budget = ledger.cash - fee
    quantity = budget / price if fractional else math.floor(budget / price)
    if quantity > 0:
        ledger.buy(date, ticker, quantity, price, fee)
```

The `deposits` argument adds money on later dates. You use it in the exercise at the end of this session.

The check at the top of the function came from a review, not from the first draft. The first version skipped any deposit dated on a day with no prices, such as a Sunday: the money vanished, and no error was raised. Now such a date raises an error, and `test_deposit_must_fall_on_a_trading_day` keeps it that way.

The function makes two simplifications, and both are conventions you should know. It credits each dividend on the ex-dividend date and reinvests it at that day's close. SPY actually pays about six weeks later, so a real account holds a little less stock for those weeks. It also ignores tax. In a taxable account, each dividend is taxed in the year it is paid, which a later exercise measures. Every return in this workshop is before tax, with dividends on the ex-date: the same convention as Yahoo's adjusted close.

To test the ledger, run:

```bash
pytest tests/test_ledger.py
```

The tests check the arithmetic of each entry, that an overspend raises an error, and one known answer that the next section explains. All of them pass before you continue.

To run the account, run Step 2 of the notebook:

```python
from edgelab import ledger

account, daily = ledger.buy_and_hold(spy, "SPY", deposit=100_000)
print(account.journal().head(4)[["date", "kind", "quantity", "price", "amount", "cash_after"]])
print(daily.tail(1))
```

The output is similar to the following:

```
        date      kind  quantity    price       amount   cash_after
0 2015-01-02   deposit    0.0000   0.0000 100,000.0000 100,000.0000
1 2015-01-02       buy  486.0000 205.4300 -99,838.9764     161.0236
2 2015-03-20  dividend  486.0000   0.9310     452.4660     613.4896
3 2015-03-20       buy    2.0000 210.4100    -420.8200     192.6696
               cash     holdings       equity   flow
date
2025-12-31 525.5895 398,923.1900 399,448.7795 0.0000
```

The account bought 486 shares and kept $161.02 in cash. The first dividend, $0.931 a share, bought 2 more shares. After 44 dividends, the account holds 585 shares and $525.59 in cash, and is worth $399,448.78.

## Check your ledger against the library

A known-answer test runs your code on a case where you already know the answer from somewhere else. Here, the somewhere else is Yahoo's adjusted close. If your ledger reinvests every dividend in fractional shares, its growth should match the adjusted series closely.

Decide the tolerance before you look. A reasonable rule is that the two total returns agree to within 0.5 percentage points over 11 years. Then run Step 3:

```python
from edgelab import returns as R

_, exact = ledger.buy_and_hold(spy, "SPY", deposit=100_000, fractional=True)
check = pd.Series({
    "price only (close)": R.total_return(spy["close"]),
    "Yahoo adjusted close": R.total_return(spy["adj_close"]),
    "ledger, fractional shares": R.total_return(exact["equity"]),
    "ledger, whole shares": R.total_return(daily["equity"]),
})
print(check)
```

The output is similar to the following:

```
price only (close)          2.3195
Yahoo adjusted close        2.9974
ledger, fractional shares   3.0009
ledger, whole shares        2.9945
```

Read the four lines in order:

- The price alone grew 231.95%. Leaving out dividends understates the account by 68 percentage points over 11 years.
- The fractional ledger grew 300.09% and Yahoo's adjusted close 299.74%. The gap is 0.34 percentage points, inside the tolerance you set.
- The whole-share ledger grew 299.45%. The 0.64-point gap to the fractional ledger is the cost of idle cash.

The remaining gap is a difference of convention, not an error. On an ex-dividend date, the ledger's return is (C_ex + D) / C_prev, where C_prev is the previous close, C_ex the close on the ex-date and D the dividend. Yahoo's adjustment implies C_ex / (C_prev − D). The two agree exactly when the price falls by exactly the dividend, and differ slightly on every other day. The test `test_reinvested_ledger_matches_adjusted_close` builds that exact case and requires agreement to 12 decimal places.

This is the habit the whole workshop runs on. Before you trust a library's number, find a case where you can compute the answer another way, and state in advance how close is close enough.

## Measure the account

Write `edgelab/returns.py`. Each function is short. The work is in knowing which one answers which question.

```python
import numpy as np
import pandas as pd
from scipy.optimize import brentq

DAYS_PER_YEAR = 365.25


def simple_returns(prices):
    return prices.pct_change().dropna()


def total_return(prices):
    return float(prices.iloc[-1] / prices.iloc[0] - 1)


def years_between(start, end):
    return (pd.Timestamp(end) - pd.Timestamp(start)).days / DAYS_PER_YEAR


def cagr(values):
    years = years_between(values.index[0], values.index[-1])
    return (1 + total_return(values)) ** (1 / years) - 1


def annualized_volatility(returns, periods=252):
    return float(returns.std(ddof=1) * np.sqrt(periods))


def time_weighted_return(equity, flows):
    flows = flows.reindex(equity.index, fill_value=0.0)
    daily = (equity - flows) / equity.shift(1) - 1
    return float((1 + daily.iloc[1:]).prod() - 1)


def money_weighted_return(flows, final_value, final_date):
    flows = flows[flows != 0]
    years = np.array([years_between(d, final_date) for d in flows.index])
    amounts = flows.to_numpy()
    return float(brentq(lambda r: final_value - np.sum(amounts * (1 + r) ** years),
                        -0.99, 10.0))


def drawdown(equity):
    return equity / equity.cummax() - 1


def max_drawdown(equity):
    return float(drawdown(equity).min())
```

The definitions behind them:

- **Simple return** for one day is r_t = P_t / P_(t−1) − 1.
- **Compound annual growth rate (CAGR)** is the constant yearly rate that turns the first value into the last over the same calendar time.
- **Time-weighted return** chains each day's growth and removes the effect of deposits and withdrawals. A deposit made at the close of day t is subtracted before that day's growth is computed. It measures the strategy.
- **Money-weighted return** is the internal rate of return of your own cash flows. It solves V_final = Σ F_i (1 + r)^(years from F_i to the end). It measures what you earned, including when you chose to add money.
- **Annualized volatility** multiplies the daily standard deviation by √252. That scaling assumes one day's return tells you nothing about the next. Session 17 tests the assumption.
- **Drawdown** is the fall from the highest value reached so far. The maximum drawdown is the worst of them.

To summarize the account, run Step 4. The output is similar to the following:

```
final equity                     399,448.7795
total return                           2.9945
CAGR                                   0.1342
time-weighted return                   2.9945
money-weighted return (annual)         0.1342
annualized volatility                  0.1778
maximum drawdown                      -0.3369
worst drawdown date                2020-03-23
```

Two lines are a second known-answer test. With one deposit and no withdrawals, the time-weighted return must equal the total return. The money-weighted return must equal the CAGR. Both pairs agree, so the flow handling is right.

The account compounded at 13.42% a year with 17.78% annualized volatility. At its worst, on March 23, 2020, it was 33.69% below its previous peak.

## Separate the four ledger numbers

To print the ledger's view of each line, run Step 5:

```python
last = {"SPY": spy["close"].iloc[-1]}
print(account.exposures(last))
```

The output is similar to the following:

```
                     capital     notional  collateral     exposure
line
SPY, 585 shares 398,923.1900 398,923.1900      0.0000 398,923.1900
cash                525.5895       0.0000      0.0000       0.0000
```

For shares bought with cash, the capital used, the notional value and the market exposure are the same number, and no collateral is posted. They come apart in Session 23, when the account sells put options on the S&P 500. A short put brings in a premium instead of spending cash. It adds notional exposure equal to the strike times the contract size. It requires collateral: the whole strike for a cash-secured put, or a fraction of it on margin. It also adds market exposure that grows as the market falls. Keeping four columns from the first day means that overlay has somewhere honest to go.

## Worked exercise: add $20,000 at the March 2020 low

Suppose you had added $20,000 at the close on March 23, 2020, the day of the worst drawdown. Before you run it, predict which of the two returns changes, and in which direction.

Run the exercise cell:

```python
_, topped = ledger.buy_and_hold(spy, "SPY", deposit=100_000,
                                deposits={"2020-03-23": 20_000})
```

The output is similar to the following:

```
final equity                     466,094.7461
time-weighted return                   2.9975
money-weighted return (annual)         0.1403
CAGR of the original account           0.1342
```

The time-weighted return barely moves: 299.75% against 299.45%. The small difference is idle cash, because the extra $20,000 reduced the leftover after buying whole shares. The money-weighted return rises from 13.42% to 14.03% a year, because you added money shortly before a strong recovery.

So the two measures answer different questions. To compare strategies, report the time-weighted return: it does not reward the timing of deposits. To tell an investor what they earned, report the money-weighted return.

## Exercises

1. Measure the dividend tax. Before you run it, write in your journal how many percentage points of growth a 15% tax on dividends will cost over 11 years. Then run the account on `spy.assign(dividends=spy["dividends"] * 0.85)`, which reinvests only what is left after tax, and compare its total return with the untaxed account's.
2. Try `deposits={"2020-03-22": 20_000}`, a Sunday. Read the error, then move the deposit to the next trading day.
3. Run the account on QQQ instead of SPY. Does the known-answer check against Yahoo's adjusted close still pass your tolerance?

## Commit your work

A research project is a history of decisions. Version control is how quant teams keep that history. To save this session's work, run:

```bash
git add edgelab tests notebooks research
git commit -m "Session 1: ledger, returns and the known-answer check"
```

## Check your understanding

1. Your fractional-share ledger and Yahoo's adjusted close differ by 0.34 percentage points over 11 years. Is that a bug?

    <details><summary>Answer</summary>

    No. On an ex-dividend date the ledger's return is (C_ex + D) / C_prev and Yahoo's adjustment implies C_ex / (C_prev − D). The two agree when the price falls by exactly the dividend, and the gap is inside the tolerance set in advance.

    </details>

1. You add money just before a strong rally. Which return rises: time-weighted or money-weighted?

    <details><summary>Answer</summary>

    The money-weighted return. The time-weighted return removes the effect of deposits, so it measures the strategy, not the timing of your money.

    </details>

1. Why does the ledger refuse to buy with cash it does not have?

    <details><summary>Answer</summary>

    A ledger that borrows silently produces returns from money you never had. Borrowing must be explicit, with its cost, which Session 20 adds.

    </details>

## Summary

- The ledger is the source of truth. Returns, risk and attribution are computed from it.
- A known-answer test compares your code with an independent result, against a tolerance you set in advance.
- Over 2015 to 2025, the $100,000 account grew to $399,448.78: 13.42% a year, with 17.78% volatility and a worst drawdown of 33.69%.
- Leaving out dividends understates that growth by 68 percentage points.
- Time-weighted return measures a strategy. Money-weighted return measures an investor's experience.

## Next session

In Session 2, you take the account's daily returns apart. You see why the average daily return overstates growth, how leverage turns volatility into a cost, and how 2,000 possible ten-year histories of the same account spread out.
