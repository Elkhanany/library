"""Point-in-time data: did the data exist, in this form, on the day it was used?

Four ways a backtest uses data that did not exist on the day:

- Survivorship: testing on the companies that exist today.
- Selection: choosing names because of what they later became.
- Reporting lag: using accounts before they were filed.
- Corporate actions: prices adjusted with splits that had not happened yet.
"""

from __future__ import annotations

import io
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

from .data import cache_dir

SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"


SNAPSHOT = Path(__file__).resolve().parents[1] / "snapshots" / "sp500_members_2026-11-29.csv"


def sp500_members(refresh: bool = False, snapshot: bool = True) -> pd.DataFrame:
    """S&P 500 members and the date each joined, from Wikipedia.

    The list changes as the index changes. By default this returns the
    snapshot shipped with the workshop, downloaded on November 29, 2026, so
    every participant's results match the guide. Pass `snapshot=False` for
    today's list, which is cached with its download date. The page is
    licensed CC BY-SA 4.0.
    """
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


def joined_by(members: pd.DataFrame, date) -> pd.DataFrame:
    """Today's members that were already in the index on `date`."""
    return members[members["date_added"] <= pd.Timestamp(date)]


def equal_weight(prices: pd.DataFrame, rebalance: str | None = None) -> pd.Series:
    """Value of $1 split equally across the columns of `prices`.

    With `rebalance` None, the portfolio buys once and holds. With a pandas
    frequency such as "QE", it resets to equal weights at each period end.
    Columns that start later than the first date are excluded, because they
    could not have been bought on it.
    """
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


def survivorship_simulation(n_stocks: int = 1000, years: int = 10, mu: float = 0.08,
                            sigma: float = 0.40, delist_below: float = 0.25,
                            seed: int = 0) -> dict:
    """What a test on survivors reports, against the truth it is sampling.

    Each stock follows geometric Brownian motion with drift `mu`, so its
    expected value grows by e^mu - 1 a year. A stock that falls below `delist_below` times its starting price is
    delisted and its holder keeps that value. The full universe is the
    honest test. The survivors are the stocks still listed at the end, which
    is all that a database of today's companies contains.
    """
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


def raw_from_adjusted(close: pd.Series, splits: pd.Series) -> pd.Series:
    """Undo split adjustment: the prices actually printed on each day.

    Yahoo's close is adjusted for every later split. On a day before an
    n-for-1 split, the printed price was n times higher. `splits` holds the
    split ratio on its date and 0 elsewhere, as yfinance reports it.
    """
    ratio = splits.replace(0, 1.0).fillna(1.0)
    later = ratio[::-1].cumprod()[::-1].shift(-1).fillna(1.0)
    return close * later


def split_errors(close: pd.Series, splits: pd.Series | None = None, tolerance: float = 0.02,
                 largest: int = 20) -> pd.DatetimeIndex:
    """Days whose price changed by a whole-number split ratio, with no split recorded.

    A close-to-close ratio within `tolerance` of n or 1/n, for n from 2 to
    `largest`, is the signature of a split the data did not adjust for: a
    2-for-1 split halves the price, and a 1-for-10 reverse split multiplies
    it by ten. `splits` holds the recorded splits, as `load_splits` returns
    them. Days with a recorded split are not flagged.
    """
    ratio = (close / close.shift(1)).to_numpy()[:, None]
    n = np.arange(2, largest + 1)
    near = (np.abs(ratio * n - 1) < tolerance) | (np.abs(ratio / n - 1) < tolerance)
    hits = pd.Series(near.any(axis=1), index=close.index)
    if splits is not None:
        hits &= ~(splits.reindex(close.index).fillna(0.0) > 0)
    return close.index[hits.to_numpy()]


def splice_adjusted(early: pd.DataFrame, late: pd.DataFrame) -> pd.Series:
    """One total-return index from two downloads, even if they were made on different dates.

    Yahoo re-adjusts its whole adjusted-close history after every dividend,
    so adjusted closes downloaded on different dates sit on different
    scales. Joining their levels creates a return at the seam that never
    happened. This joins returns instead: each download's own adjusted
    returns, and at the seam the return from the printed close plus any
    dividend paid that day.
    """
    r_early = early["adj_close"].pct_change()
    r_late = late["adj_close"].pct_change()
    r_late.iloc[0] = (late["close"].iloc[0] + late["dividends"].iloc[0]) / early["close"].iloc[-1] - 1
    returns = pd.concat([r_early, r_late]).fillna(0.0)
    return (1 + returns).cumprod().rename(late["adj_close"].name)


def session_gaps(index: pd.DatetimeIndex, calendar: str = "XNYS") -> dict:
    """Trading sessions with no data, and dates with data that were not sessions."""
    import exchange_calendars as xc

    sessions = xc.get_calendar(calendar).sessions_in_range(index[0], index[-1])
    sessions = pd.DatetimeIndex(sessions).tz_localize(None)
    return {"sessions": len(sessions), "rows": len(index),
            "missing": sessions.difference(index), "extra": index.difference(sessions)}


def filing_lags(ticker: str, form: str = "10-K", n: int = 10) -> pd.DataFrame:
    """Days between each fiscal year end and the filing that made it public."""
    from edgar import Company

    filings = Company(ticker).get_filings(form=form)
    rows = []
    for i in range(min(n, len(filings))):
        f = filings[i]
        period, filed = pd.Timestamp(f.period_of_report), pd.Timestamp(f.filing_date)
        rows.append({"ticker": ticker, "period_end": period, "filed": filed, "lag_days": (filed - period).days})
    return pd.DataFrame(rows)


def load_splits(ticker: str, refresh: bool = False) -> pd.Series:
    """Stock splits for one ticker, as ratios on their dates (2.0 for 2-for-1)."""
    path = cache_dir() / f"{ticker}_splits.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)["split"]
    import yfinance as yf

    s = yf.Ticker(ticker).splits
    s.index = pd.DatetimeIndex(s.index.tz_localize(None).normalize(), name="date")
    s = s.rename("split")
    s.to_csv(path)
    return s
