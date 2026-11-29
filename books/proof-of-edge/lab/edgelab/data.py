"""Download market data once, cache it, and load it the same way every time.

Two free sources cover Module I:

- Yahoo Finance, through yfinance, for daily prices and dividends.
- The Kenneth R. French Data Library, through pandas-datareader, for factor
  returns and the risk-free rate.

yfinance is an unofficial scraper. It has no delisted stocks and no
point-in-time fundamentals, so it is fine for learning and for ETFs, but not
for evidence about stock-picking rules. Session 10 explains why.
"""

from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from . import END, SEALED_FROM, START

PRICE_COLUMNS = ["open", "high", "low", "close", "adj_close", "dividends", "volume"]

FACTOR_NAMES = {
    "Mkt-RF": "mkt_rf",
    "SMB": "smb",
    "HML": "hml",
    "RMW": "rmw",
    "CMA": "cma",
    "RF": "rf",
    "Mom": "mom",
}


def cache_dir() -> Path:
    """The folder that holds downloaded data. Set EDGELAB_CACHE to move it.

    The default is `data/cache` in the project folder, wherever the code runs
    from, so a notebook started from `notebooks/` uses the same cache.
    """
    default = Path(__file__).resolve().parents[1] / "data" / "cache"
    path = Path(os.environ.get("EDGELAB_CACHE", default))
    path.mkdir(parents=True, exist_ok=True)
    return path


def _inclusive_end(end: str) -> str:
    # yfinance treats `end` as exclusive. Add one day so END is included.
    return (pd.Timestamp(end) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")


class SealedDataError(RuntimeError):
    """Raised when code asks for data from the sealed holdout."""


def require_unsealed(end) -> None:
    """Refuse any request for data on or after SEALED_FROM.

    The sealed period is kept for one final test in Session 31. Set the
    environment variable EDGELAB_UNSEAL to 1 to open it, then and only then.
    """
    if pd.Timestamp(end) >= pd.Timestamp(SEALED_FROM) and os.environ.get("EDGELAB_UNSEAL") != "1":
        raise SealedDataError(f"Data from {SEALED_FROM} on is sealed until Session 31. "
                              "Set EDGELAB_UNSEAL=1 only for that test.")


def load_prices(ticker: str, start: str = START, end: str = END,
                refresh: bool = False) -> pd.DataFrame:
    """Daily prices and dividends for one ticker, from the cache if present.

    Returns a DataFrame indexed by date with the columns in PRICE_COLUMNS.
    `close` is the price you could have traded at. `adj_close` is Yahoo's
    series adjusted for dividends and splits. `dividends` is the cash paid per
    share, on the ex-dividend date. Data from the sealed period is refused.
    """
    require_unsealed(end)
    path = cache_dir() / f"{ticker}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    import yfinance as yf

    raw = yf.Ticker(ticker).history(start=start, end=_inclusive_end(end),
                                    auto_adjust=False, actions=True)
    if raw.empty:
        raise ValueError(f"No data for {ticker} between {start} and {end}.")
    prices = raw.rename(columns={
        "Open": "open", "High": "high", "Low": "low", "Close": "close",
        "Adj Close": "adj_close", "Dividends": "dividends", "Volume": "volume",
    })[PRICE_COLUMNS]
    prices.index = pd.DatetimeIndex(raw.index.tz_localize(None).normalize(), name="date")
    prices.to_csv(path)
    return prices


def load_factors(start: str = START, end: str = END, momentum: bool = True,
                 refresh: bool = False) -> pd.DataFrame:
    """Daily Fama–French five factors, momentum and the risk-free rate.

    Values are decimals (0.01 is 1%), converted from the library's percent
    units. Columns: mkt_rf, smb, hml, rmw, cma, rf and, if requested, mom.
    """
    path = cache_dir() / f"ff5{'_mom' if momentum else ''}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    import pandas_datareader.data as web

    ff = web.DataReader("F-F_Research_Data_5_Factors_2x3_daily", "famafrench",
                        start=start, end=end)[0]
    if momentum:
        mom = web.DataReader("F-F_Momentum_Factor_daily", "famafrench",
                             start=start, end=end)[0]
        mom.columns = [c.strip() for c in mom.columns]
        ff = ff.join(mom, how="inner")
    factors = (ff / 100.0).rename(columns=FACTOR_NAMES)
    # The reader returns a PeriodIndex of days. Convert it to timestamps so it
    # joins with price data.
    idx = factors.index
    if isinstance(idx, pd.PeriodIndex):
        idx = idx.to_timestamp()
    factors.index = pd.DatetimeIndex(idx, name="date")
    factors.to_csv(path)
    return factors


def _yahoo(symbol: str) -> str:
    """Yahoo writes share classes with a dash: BRK.B becomes BRK-B."""
    return symbol.replace(".", "-")


def load_many(tickers, start: str = START, end: str = END,
              refresh: bool = False) -> tuple[dict, list]:
    """Prices for many tickers at once, cached one file per ticker.

    Returns a dict of ticker to the same frame `load_prices` returns, and a
    list of tickers Yahoo has no data for. Missing tickers are themselves a
    finding: Session 10 counts them.
    """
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
