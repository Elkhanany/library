"""Event studies: how fast a price absorbs news.

Session 6 measures how Eli Lilly's price reacted to its earnings releases.
The dates come from SEC EDGAR. A company furnishes each earnings release on
Form 8-K under Item 2.02, and EDGAR records the minute it accepted the filing.
That timestamp decides which trading day first saw the news.

The market model and its abnormal returns follow MacKinlay (1997). No
maintained Python library implements them on pandas, so this module fits the
model with statsmodels and uses exchange-calendars for trading sessions.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import END, START
from .data import cache_dir

NEW_YORK = "America/New_York"


def event_day(timestamp, calendar: str = "XNYS") -> pd.Timestamp:
    """The first trading session whose closing price could reflect news released at `timestamp`.

    News released before a session's close reaches that session's close. News
    released after the close, or on a day with no session, reaches the next
    session. `timestamp` must carry a time zone.
    """
    import exchange_calendars as xcals

    ts = pd.Timestamp(timestamp)
    if ts.tzinfo is None:
        raise ValueError("Give the timestamp a time zone, for example America/New_York.")
    # A fixed first session: the library's default moves with today's date.
    cal = xcals.get_calendar(calendar, start="1990-01-01")
    day = ts.tz_convert(NEW_YORK).tz_localize(None).normalize()
    if cal.is_session(day):
        if ts < cal.session_close(day):
            return day
        return cal.next_session(day)
    return cal.date_to_session(day, direction="next")


def earnings_releases(ticker: str, start: str = START, end: str = END,
                      refresh: bool = False) -> pd.DataFrame:
    """A company's earnings releases: every Form 8-K that reports Item 2.02.

    Returns one row per release with the time EDGAR accepted it, in New York
    time, the items the filing reports and its event day. The list of filings
    is cached, so later runs need no network.
    """
    path = cache_dir() / f"{ticker}_8k_item_2.02.csv"
    if path.exists() and not refresh:
        found = pd.read_csv(path)
    else:
        from edgar import Company

        filings = Company(ticker).get_filings(form="8-K").to_pandas()
        hits = filings[filings["items"].str.contains("2.02", regex=False, na=False)]
        found = hits[["acceptanceDateTime", "items"]].rename(
            columns={"acceptanceDateTime": "accepted"})
        found.to_csv(path, index=False)
    accepted = pd.to_datetime(found["accepted"], utc=True).dt.tz_convert(NEW_YORK)
    out = pd.DataFrame({"accepted": accepted, "items": found["items"]})
    out["event_day"] = [event_day(t) for t in out["accepted"]]
    keep = out["event_day"].between(pd.Timestamp(start), pd.Timestamp(end))
    return out[keep].sort_values("event_day").reset_index(drop=True)


def abnormal_returns(stock: pd.Series, market: pd.Series, days,
                     estimation: tuple[int, int] = (-250, -30),
                     window: tuple[int, int] = (-1, 20)) -> tuple[pd.DataFrame, pd.Series]:
    """Market-model abnormal returns around each event day.

    `stock` and `market` are daily simple returns. For each event, the model
    stock = alpha + beta × market + error is fitted on the trading days from
    `estimation[0]` to `estimation[1]`, counted from the event. That window
    ends well before the event, so the event cannot leak into the fit. Earlier
    event days are dropped from it too, so their jumps do not count as
    ordinary noise. The abnormal return is the actual return minus the
    model's prediction.

    Returns (abnormal, sigma). `abnormal` has one row per event day, from
    `window[0]` to `window[1]`, and one column per event. `sigma` is each
    event's residual standard deviation in its estimation window: the size of
    an ordinary day's surprise. Events without a full estimation window and
    event window are left out.
    """
    import statsmodels.api as sm

    both = pd.concat({"stock": stock, "market": market}, axis=1).dropna()
    dates = both.index
    events = pd.DatetimeIndex(days)
    offsets = range(window[0], window[1] + 1)
    abnormal, sigma = {}, {}
    for day in events:
        if day not in dates:
            continue
        i = dates.get_loc(day)
        if i + estimation[0] < 0 or i + window[1] >= len(dates):
            continue
        fit_days = both.iloc[i + estimation[0]: i + estimation[1] + 1]
        fit_days = fit_days[~fit_days.index.isin(events)]
        fit = sm.OLS(fit_days["stock"], sm.add_constant(fit_days["market"])).fit()
        around = both.iloc[i + window[0]: i + window[1] + 1]
        predicted = fit.params["const"] + fit.params["market"] * around["market"]
        abnormal[day] = pd.Series((around["stock"] - predicted).to_numpy(), index=offsets)
        sigma[day] = float(np.sqrt(fit.scale))
    return pd.DataFrame(abnormal), pd.Series(sigma, dtype=float)


def cumulative(abnormal: pd.DataFrame, first: int, last: int) -> pd.Series:
    """Each event's cumulative abnormal return (CAR) from event day `first` to `last`."""
    return abnormal.loc[first:last].sum()


def summarize_events(abnormal: pd.DataFrame, spans: dict) -> pd.DataFrame:
    """The mean CAR over each span, its mean absolute size and a t-statistic.

    `spans` maps a name to (first, last) event days. The t-statistic divides
    the mean by the spread of the events' own CARs, so it stays honest when
    the event itself makes the stock more volatile (Brown and Warner 1985).
    """
    rows = {}
    for name, (first, last) in spans.items():
        car = cumulative(abnormal, first, last)
        rows[name] = {"mean": car.mean(), "mean absolute": car.abs().mean(),
                      "t-statistic": car.mean() / (car.std(ddof=1) / np.sqrt(len(car))),
                      "events": float(len(car))}
    return pd.DataFrame(rows).T
