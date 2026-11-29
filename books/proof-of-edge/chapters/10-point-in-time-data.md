# Session 10: Point-in-time data and survivorship

Module III starts here: confirming an edge. Modules I and II produced candidates and a first look at each. Module III asks whether those first looks can be trusted. The first question is about the data itself.

## Module III: confirming an edge

Module III decides which candidates are real, by tests that can fail, applied by a rule written before the results. By the end of the module, Sessions 10 to 14, you can:

- check data for missing sessions, split errors, reporting lags and survivorship;
- reconcile two backtest engines, charge realistic costs and estimate capacity;
- keep a trial registry, and use SPA, StepM, the deflated Sharpe ratio and PBO to judge a search;
- run walk-forward and combinatorial purged cross-validation, and update an estimate with a prior;
- audit someone else's strategy with a checklist, a lag test and a shuffle test.

The module closes with a checkpoint project at the end of Session 14.

In this session, you check whether your data existed, in the form you have it, on the day a backtest would have used it. You check a price history against the exchange calendar. You see a stock split turn into a fake crash, and measure how long companies take to publish their accounts. Then you measure survivorship bias twice: on simulated stocks, where the truth is known, and on the S&P 500, against a fund that held each period's real members.

The question for the account: *would the account have earned what a backtest says, or only what the survivors earned?*

## Objectives

- Check a price history against the New York Stock Exchange (NYSE) calendar with exchange-calendars.
- Reconstruct the prices actually printed before a split, and see what unadjusted data does to returns.
- Detect a split that the data did not record, and join two downloads without inventing a return.
- Measure the delay between a fiscal year end and the 10-K that makes it public.
- Measure survivorship bias on simulated stocks with a known expected return.
- Split the survivorship bias in the S&P 500 into its parts, using a real equal-weight fund as the honest benchmark.

## Before you begin

- Complete Session 9.
- Allow about 2 to 3 hours. The first run downloads about 500 stocks and takes a few minutes.
- You create `edgelab/pit.py` and add `load_many` to `edgelab/data.py`.
- The notebook is `notebooks/s10_point_in_time.py`.

## Four ways data lies about the past

A backtest asks what would have happened if you had followed a rule. It can only answer if every input is what you could have known on each day. Four common failures break that:

- **Survivorship.** The database holds today's companies. Companies that went bankrupt, were acquired or were removed from an index are missing, and their losses go with them.
- **Selection.** A list chosen today, such as today's index members or today's best-known stocks, includes companies because of what they later became.
- **Reporting lag.** Accounts for a year ending December 31 are public weeks later. A test that uses them on January 1 uses the future.
- **Corporate actions.** Splits, dividends and ticker changes rewrite price histories. A history adjusted for a split that had not yet happened is not what anyone saw.

Free data has two more holes, which this session cannot fill. Yahoo keeps no prices for delisted companies, so their last return, the **delisting return**, is missing; research databases such as CRSP record it. And a ticker that changed hands can carry another company's history, or none.

Each section of this session measures one of the four.

## Check the calendar

A daily price history should have exactly one row for every trading session, and none for days the exchange was closed. A missing session hides a day's return. An extra row usually means bad data. The exchange-calendars library knows every NYSE session, holiday and early close.

Create `edgelab/pit.py` and start it with the calendar check:

```python
import io
import urllib.request

import numpy as np
import pandas as pd

from .data import cache_dir

SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"


def session_gaps(index, calendar="XNYS"):
    import exchange_calendars as xc

    sessions = xc.get_calendar(calendar).sessions_in_range(index[0], index[-1])
    sessions = pd.DatetimeIndex(sessions).tz_localize(None)
    return {"sessions": len(sessions), "rows": len(index),
            "missing": sessions.difference(index), "extra": index.difference(sessions)}
```

exchange-calendars was installed with the other libraries in Session 0. Run Step 1 of the notebook. The output is the following:

```
{'NYSE sessions': 2766, 'rows': 2766, 'missing': 0, 'extra': 0}
```

SPY has one row for each of the 2,766 NYSE sessions from 2015 to 2025, with nothing missing and nothing extra. Run this check on every new data source before you use it.

## Undo a split

Yahoo adjusts its closing prices for splits. On June 10, 2024, NVIDIA split each share into ten. Yahoo's history divides every earlier price by ten, so the series has no break. That is right for computing returns. It is not what a trader saw on June 7, 2024, when the screen showed a price of about $1,209.

Add two functions to `edgelab/pit.py`: one to load a ticker's splits, and one to reconstruct the printed prices. On a day before an n-for-1 split, the printed price was n times the adjusted one.

```python
def load_splits(ticker, refresh=False):
    path = cache_dir() / f"{ticker}_splits.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)["split"]
    import yfinance as yf

    s = yf.Ticker(ticker).splits
    s.index = pd.DatetimeIndex(s.index.tz_localize(None).normalize(), name="date")
    s = s.rename("split")
    s.to_csv(path)
    return s


def raw_from_adjusted(close, splits):
    ratio = splits.replace(0, 1.0).fillna(1.0)
    later = ratio[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    return close * later
```

`raw_from_adjusted` multiplies each day's price by every split ratio that comes after it. To see the result, run Step 2. The output is similar to the following:

```
date
2021-07-20    4.0000
2024-06-10   10.0000
Name: split, dtype: float64
            printed price  adjusted close  naive return  adjusted return
date
2024-06-07     1,208.8800        120.8880       -0.0009          -0.0009
2024-06-10       121.7900        121.7900       -0.8993           0.0075
Split-sized moves in the printed prices, with no split record: ['2021-07-20', '2024-06-10']
The same check, with Yahoo's split record: 0
```

From printed prices, June 10 looks like a fall of 89.93%. In fact NVIDIA rose 0.75% that day. Any return computed from unadjusted prices across a split is wrong, and the error is enormous. The opposite error is subtler. Adjusting for a split before its announcement uses information that did not yet exist. That matters for rules that use the price level itself, such as "stocks under $10".

## Detect a split nobody recorded

A data source that misses a split leaves a jump in its history that looks like a crash or a windfall. Such a jump has a signature: the price changes by a ratio close to a whole number n, or to 1/n. Real days almost never do. Add a detector to `edgelab/pit.py`:

```python
def split_errors(close, splits=None, tolerance=0.02, largest=20):
    ratio = (close / close.shift(1)).to_numpy()[:, None]
    n = np.arange(2, largest + 1)
    near = (np.abs(ratio * n - 1) < tolerance) | (np.abs(ratio / n - 1) < tolerance)
    hits = pd.Series(near.any(axis=1), index=close.index)
    if splits is not None:
        hits &= ~(splits.reindex(close.index).fillna(0.0) > 0)
    return close.index[hits.to_numpy()]
```

The last two lines of Step 2's output come from it. On NVIDIA's printed prices with no split record, it finds both splits: July 20, 2021, four-for-one, and June 10, 2024, ten-for-one. With Yahoo's record of splits, it finds nothing left to explain. Step 5 runs it on the adjusted history of every S&P 500 member. Run it on every new price source before you use it.

## Two downloads do not splice

Yahoo's adjusted close is not a fixed record. After every new dividend, Yahoo adjusts the whole history again, so every earlier price moves down a little. Two downloads of the same ticker, made months apart, therefore sit on different scales. Each is internally consistent: its returns agree with the other's to the last decimals. But joining their levels, one after the other, creates a return at the seam that never happened.

Session 13 needs exactly that join: prices from 2005 to 2014 added to the workshop's window. Add a function to `edgelab/pit.py` that joins returns instead of levels. Within each download it keeps that download's own returns. At the seam it rebuilds the return from the printed close plus any dividend paid that day:

```python
def splice_adjusted(early, late):
    r_early = early["adj_close"].pct_change()
    r_late = late["adj_close"].pct_change()
    r_late.iloc[0] = (late["close"].iloc[0] + late["dividends"].iloc[0]) / early["close"].iloc[-1] - 1
    returns = pd.concat([r_early, r_late]).fillna(0.0)
    return (1 + returns).cumprod().rename(late["adj_close"].name)
```

`test_splice_ignores_a_rescaled_history` builds two downloads whose adjusted closes differ by 10%, as if a dividend fell between them. Joined naively, the seam shows a fall of 9.1% that never happened. Spliced, every return matches the truth. Yahoo's `close` is adjusted for splits but not for dividends, so the seam return is wrong only if a split falls between the two downloads.

The same rule applies to any data you keep: freeze what a result was computed from, and record when you downloaded it. A cache, like the one Session 1 built, is a freeze.

## Measure the reporting lag

Add a function to `edgelab/pit.py` that reads a company's 10-K filings and measures the delay between each fiscal year end and its filing date:

```python
def filing_lags(ticker, form="10-K", n=10):
    from edgar import Company

    filings = Company(ticker).get_filings(form=form)
    rows = []
    for i in range(min(n, len(filings))):
        f = filings[i]
        period, filed = pd.Timestamp(f.period_of_report), pd.Timestamp(f.filing_date)
        rows.append({"ticker": ticker, "period_end": period, "filed": filed, "lag_days": (filed - period).days})
    return pd.DataFrame(rows)
```

To measure eight large companies over their last eight annual reports, run Step 3. The output is similar to the following:

```
        min  median  max
ticker
AAPL     33 34.0000   38
JNJ      45 46.5000   52
JPM      44 52.5000   57
LLY      43 50.0000   54
MSFT     27 29.5000   32
NVDA     24 26.0000   47
PG       35 36.0000   38
XOM      49 54.5000   59
All filings: 64  median lag: 43.5 days
```

Across 64 annual reports, the median delay was 43.5 days, and the longest was 59. These are among the largest companies in the market, which file fastest. Smaller companies are allowed up to 90 days. A rule that ranks companies on their accounts must use each company's filing date, not its fiscal year end. The French library's convention, forming portfolios each June with the previous year's accounts, is a conservative version of that rule.

## Survivorship on stocks whose truth you know

Before measuring survivorship in real data, measure it where you know the answer. Add a simulation to `edgelab/pit.py`, and run it on 5,000 stocks. Each follows geometric Brownian motion with an 8% drift, so its expected value grows by e^0.08 − 1 = 8.33% a year. Any stock that falls below a quarter of its starting price is delisted, and its holder keeps what is left.

```python
def survivorship_simulation(n_stocks=1000, years=10, mu=0.08, sigma=0.40,
                            delist_below=0.25, seed=0):
    rng = np.random.default_rng(seed)
    months = 12 * years
    dt = 1 / 12
    log = (mu - 0.5 * sigma ** 2) * dt + sigma * np.sqrt(dt) * rng.standard_normal((n_stocks, months))
    path = np.exp(np.cumsum(log, axis=1))
    dead = np.maximum.accumulate(path < delist_below, axis=1)
    first = np.where(dead.any(axis=1), dead.argmax(axis=1), months - 1)
    final = path[np.arange(n_stocks), first]
    survived = ~dead[:, -1]
    annual = lambda x: float(np.mean(x) ** (1 / years) - 1)
    return {"true expected growth": float(np.exp(mu) - 1), "full universe": annual(final),
            "survivors only": annual(final[survived]), "share delisted": float(1 - survived.mean())}
```

Before you run it, predict how much the survivors will overstate the truth. Then run Step 4. The output is similar to the following:

```
true expected growth   0.0833
full universe          0.0863
survivors only         0.1147
share delisted         0.2466
```

The full universe, including the 24.7% of stocks that were delisted, grew at 8.63% a year, within sampling error of the true 8.33%. The survivors alone grew at 11.47%. A database of today's companies would report a strategy of holding all of them as about 3 points a year better than it was.

## Survivorship in the S&P 500

Now the real case. Today's S&P 500 members are easy to get. The members on January 1, 2015 are harder, and they are the ones a backtest starting that day could have bought. Three comparisons take the bias apart:

1. **Today's members**, equal-weighted from 2015. This test has both biases: it includes companies added later because they grew, and it leaves out companies removed since 2015.
1. **Today's members that had joined by 2015.** This removes the companies added later. It still leaves out those removed since.
1. **RSP**, the Invesco S&P 500 Equal Weight ETF. It held the actual members of each period and rebalanced each quarter. It is the honest benchmark, with real costs: its expense ratio is 0.20% a year.

Add the functions to `edgelab/pit.py`. `sp500_members` reads the list from Wikipedia, with the date each company joined. The index changes every few weeks. By default, the function returns the snapshot in `snapshots/`, downloaded on November 29, 2026, so every participant gets the same list. `snapshot=False` downloads today's list instead. `joined_by` keeps the members that had joined by a date. `equal_weight` builds an equal-weight portfolio, rebalanced each quarter to match RSP.

```python
from pathlib import Path

SNAPSHOT = Path(__file__).resolve().parents[1] / "snapshots" / "sp500_members_2026-11-29.csv"


def sp500_members(refresh=False, snapshot=True):
    if snapshot and SNAPSHOT.exists() and not refresh:
        return pd.read_csv(SNAPSHOT, parse_dates=["date_added", "downloaded"])
    path = cache_dir() / "sp500_members.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, parse_dates=["date_added", "downloaded"])
    req = urllib.request.Request(SP500_URL, headers={"User-Agent": "Mozilla/5.0 (edgelab workshop)"})
    html = urllib.request.urlopen(req, timeout=30).read().decode()
    table = pd.read_html(io.StringIO(html))[0]
    members = pd.DataFrame({
        "symbol": table["Symbol"],
        "yahoo": table["Symbol"].str.replace(".", "-", regex=False),
        "name": table["Security"],
        "sector": table["GICS Sector"],
        "date_added": pd.to_datetime(table["Date added"], errors="coerce"),
        "downloaded": pd.Timestamp.today().normalize(),
    })
    members.to_csv(path, index=False)
    return members


def joined_by(members, date):
    return members[members["date_added"] <= pd.Timestamp(date)]


def equal_weight(prices, rebalance=None):
    prices = prices.loc[:, prices.iloc[0].notna()].ffill()
    if rebalance is None:
        return (prices / prices.iloc[0]).mean(axis=1)
    returns = prices.pct_change().fillna(0.0)
    value, out = 1.0, []
    for _, block in returns.groupby(pd.Grouper(freq=rebalance)):
        growth = (1 + block).cumprod()
        path = value * growth.mean(axis=1)
        out.append(path)
        value = float(path.iloc[-1])
    return pd.concat(out)
```

Downloading 500 tickers one at a time is slow. Add a batch loader to `edgelab/data.py`. It downloads all missing tickers in one call, caches each one separately, and returns the list of tickers Yahoo has no data for:

```python
def _yahoo(symbol):
    return symbol.replace(".", "-")


def _inclusive_end(end):
    # yfinance treats `end` as exclusive, so ask for one more day.
    return (pd.Timestamp(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")


def load_many(tickers, start=START, end=END, refresh=False):
    tickers = [_yahoo(t) for t in tickers]
    out, missing = {}, []
    todo = [t for t in tickers if refresh or not (cache_dir() / f"{t}_{start}_{end}.csv").exists()]
    if todo:
        import yfinance as yf

        raw = yf.download(todo, start=start, end=_inclusive_end(end), auto_adjust=False,
                          actions=True, group_by="ticker", threads=True, progress=False)
        for t in todo:
            try:
                frame = raw[t].dropna(how="all")
            except KeyError:
                frame = pd.DataFrame()
            if frame.empty or frame["Close"].dropna().empty:
                continue
            frame = frame.rename(columns={
                "Open": "open", "High": "high", "Low": "low", "Close": "close",
                "Adj Close": "adj_close", "Dividends": "dividends", "Volume": "volume",
            })
            for col in PRICE_COLUMNS:
                if col not in frame:
                    frame[col] = 0.0
            frame = frame[PRICE_COLUMNS]
            frame.index = pd.DatetimeIndex(pd.to_datetime(frame.index).tz_localize(None).normalize(), name="date")
            frame.to_csv(cache_dir() / f"{t}_{start}_{end}.csv")
    for t in tickers:
        path = cache_dir() / f"{t}_{start}_{end}.csv"
        if path.exists():
            out[t] = pd.read_csv(path, index_col="date", parse_dates=True)
        else:
            missing.append(t)
    return out, missing
```

To run the comparison, run Step 5. It prints download messages for any ticker without data, then output similar to the following:

```
{'members on the list': 503, 'list downloaded': '2026-11-29', 'joined by 2015-01-01': 314, 'joined after': 189}
{'with prices from 2015-01-02': 457, 'of those, joined by 2015': 314, 'joined later': 143, 'no Yahoo data': 3}
Adjusted histories with a split-sized move and no split: 0
                                         CAGR  growth of $1
today's members, equal weight          0.1526        4.7654
members by 2015, equal weight          0.1362        4.0700
RSP (the real equal-weight index fund) 0.1011        2.8844
SPY                                    0.1343        3.9974
```

The first two lines come from the snapshot, downloaded on November 29, 2026. With `snapshot=False` they reflect the day you download the list. Of its 503 members, 189 joined after January 1, 2015. The three tickers with no data have no prices before 2026: they are recent listings. Of the rest, 457 have prices on January 2, 2015: all 314 early members, and 143 of the later ones. The other 46 later members were not yet trading, so `equal_weight` leaves them out. No adjusted history shows a split-sized move without a split.

Read the gaps from the top down:

- Today's 457 members with 2015 prices, equal-weighted, compounded at 15.26% a year.
- Dropping the 143 that joined later lowers that to 13.62%. The 1.64-point gap is **selection**: companies join the index because they grew.
- RSP, which held the real members, compounded at 10.11%. The further 3.51-point gap is a residual. This test does not separate its parts:
    - **Survivorship.** Members removed since 2015, many after falling, are missing from the second line.
    - **Later members.** RSP held each company added after 2015 while it was in the index.
    - **Takeovers.** Members that were acquired left at a premium. RSP earned it, and the second line does not include them, which pushes the gap the other way.
    - **Costs.** RSP's expense ratio of 0.20% a year, and its trading costs.
    - **Method.** RSP rebalances on its own schedule. The method matters: Exercise 4 shows that buy-and-hold instead of quarterly rebalancing moves the second line by more than 2 points.
    - **The list itself.** Wikipedia's date added is the latest one, so a company that left and rejoined, or a successor company, can be misdated.

In total, a backtest on today's members overstates the honest result by 5.15 points a year. Over 11 years, a dollar grows to $4.77 in that backtest and to $2.88 in the fund that held the real members. Selection explains a third of the gap. The rest mixes survivorship with other effects that only point-in-time membership data could separate.

This is why Session 7 tested Candidate A on the French library's portfolios, which include delisted companies, and not on stocks from Yahoo.

## Exercises

1. Rerun Step 4 with `delist_below=0.5`. How do the share delisted and the survivors' return change?
2. Run `session_gaps` on LLY and on the PUT index from Session 3. Do index series follow the same calendar as stocks?
3. Add 20 smaller companies to the list in Step 3. Find their tickers in the S&P 500 list's sector column. Is their median filing lag longer?
4. Change `rebalance="QE"` to `None` in Step 5, for buy-and-hold. Which comparison changes most, and why?
5. Set `EDGELAB_CACHE` to a new, empty folder and download SPY again. Compare the new adjusted close with your cached one on January 2, 2015, and compare their daily returns. Which differs, and why does that matter for splicing?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 10: calendar, splits, filing lags and survivorship"
```

## Check your understanding

1. A backtest from 2015 uses today's S&P 500 members. Name the two biases it contains, and which way each one pushes the result.

    <details><summary>Answer</summary>

    Selection: it includes companies added later because they grew, which pushes the result up. Survivorship: it leaves out companies removed since 2015, many after falling, which also pushes it up. In this session the backtest beat the fund that held the real members by 5.15 points a year. Selection explained 1.64 points. The rest mixes survivorship with costs, takeovers and differences in method.

    </details>

1. A company's fiscal year ends on December 31. When is the earliest date a backtest may use its annual accounts?

    <details><summary>Answer</summary>

    The 10-K's filing date, which for the large companies in Step 3 came 24 to 59 days later. The fiscal year end itself is too early.

    </details>

1. Why is RSP a better benchmark for this test than an equal-weight portfolio you build yourself?

    <details><summary>Answer</summary>

    It actually held each period's members, including those later removed, and it paid real costs. It cannot have survivorship or selection bias, because nobody could choose its holdings with hindsight.

    </details>

## Summary

- SPY's price history has exactly one row for each of the 2,766 NYSE sessions from 2015 to 2025.
- Unadjusted prices turned NVIDIA's ten-for-one split into a fake fall of 89.93%. A detector for split-sized moves found both of NVIDIA's splits when the record was removed, and no unrecorded split among 457 adjusted histories.
- Yahoo re-adjusts its history after every dividend, so two downloads made on different dates join by their returns, never by their levels.
- The median 10-K arrived 43.5 days after the fiscal year ended, for eight of the largest companies.
- On simulated stocks, the survivors overstated true growth by about 3 points a year.
- On the S&P 500, a backtest on today's members overstated the honest result by 5.15 points a year. Selection explained 1.64 points. The residual of 3.51 mixes survivorship with costs, takeovers and differences in method.

## Next session

In Session 11, you ask whether an edge survives trading it. You run one rule in three backtest engines and check that they agree. Then you charge Candidate B for every trade, test Candidate A as a fund you could have bought, and estimate how much money each could manage.
