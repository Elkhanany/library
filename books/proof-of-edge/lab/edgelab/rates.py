"""Rates: the Treasury curve, bond prices, duration and the cash sleeve.

Session 15 builds this module. The yields come from FRED, the Federal
Reserve Bank of St. Louis database, through pandas-datareader. The bond
formulas are short enough to write and check by hand, and the tests check
them against QuantLib.

Two yield conventions appear here. Treasury constant-maturity yields (the
DGS series) are bond-equivalent yields: annual rates compounded twice a
year. The 3-month bill rate DTB3 is quoted on a discount basis, which
understates the return a buyer earns. `bill_price` and `tbill_returns`
convert it.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from . import END, START
from .data import cache_dir, require_unsealed

# FRED series and their maturities in years.
CURVE = {"DGS1MO": 1 / 12, "DGS3MO": 0.25, "DGS6MO": 0.5, "DGS1": 1.0, "DGS2": 2.0,
         "DGS3": 3.0, "DGS5": 5.0, "DGS7": 7.0, "DGS10": 10.0, "DGS20": 20.0, "DGS30": 30.0}


def load_fred(series, start: str = START, end: str = END, refresh: bool = False) -> pd.DataFrame:
    """FRED series as decimals (0.04 is 4%), cached, one column per series.

    FRED leaves holidays in its daily series as blanks. They are dropped
    row by row only where every series is blank.
    """
    require_unsealed(end)
    series = list(series)
    path = cache_dir() / f"fred_{'_'.join(series)}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)
    import pandas_datareader.data as web

    raw = web.DataReader(series, "fred", start, end) / 100.0
    raw.index = pd.DatetimeIndex(raw.index, name="date")
    out = raw.dropna(how="all")
    out.to_csv(path)
    return out


def treasury_curve(start: str = START, end: str = END, refresh: bool = False) -> pd.DataFrame:
    """Daily Treasury par yields, with one column per maturity in years."""
    raw = load_fred(CURVE, start, end, refresh)
    return raw.rename(columns=CURVE)


def cash_flows(coupon: float, years: float, freq: int = 2, face: float = 100.0):
    """The times in years and the amounts of a bond's remaining payments."""
    n = int(round(years * freq))
    times = np.arange(1, n + 1) / freq
    amounts = np.full(n, face * coupon / freq)
    amounts[-1] += face
    return times, amounts


def bond_price(coupon: float, years: float, ytm: float, freq: int = 2, face: float = 100.0) -> float:
    """Price of a bond on a coupon date: its cash flows discounted at the yield."""
    times, amounts = cash_flows(coupon, years, freq, face)
    return float(np.sum(amounts / (1 + ytm / freq) ** (times * freq)))


def modified_duration(coupon: float, years: float, ytm: float, freq: int = 2) -> float:
    """−(1/P) dP/dy: the percentage price change per unit change in yield."""
    times, amounts = cash_flows(coupon, years, freq)
    pv = amounts / (1 + ytm / freq) ** (times * freq)
    macaulay = np.sum(times * pv) / np.sum(pv)
    return float(macaulay / (1 + ytm / freq))


def convexity(coupon: float, years: float, ytm: float, freq: int = 2) -> float:
    """(1/P) d²P/dy²: how fast duration itself changes as the yield moves."""
    times, amounts = cash_flows(coupon, years, freq)
    pv = amounts / (1 + ytm / freq) ** (times * freq)
    return float(np.sum(pv * times * (times + 1 / freq)) / (np.sum(pv) * (1 + ytm / freq) ** 2))


def bootstrap_discount_factors(par_yields: pd.Series, freq: int = 2) -> pd.Series:
    """Discount factors on a grid of coupon dates, from one day's par yields.

    `par_yields` is indexed by maturity in years. The par yields are
    interpolated linearly onto every coupon date. A par bond prices at 100,
    so each new date's discount factor is the one that makes its par bond
    worth exactly 100, given the factors already found:

        D_n = (1 − c · (D_1 + … + D_(n−1))) / (1 + c), with c = par yield / freq.
    """
    curve = par_yields.dropna().sort_index()
    grid = np.arange(1, int(round(curve.index[-1] * freq)) + 1) / freq
    par = np.interp(grid, curve.index.to_numpy(float), curve.to_numpy(float))
    factors = np.empty(len(grid))
    for n, y in enumerate(par):
        c = y / freq
        factors[n] = (1 - c * factors[:n].sum()) / (1 + c)
    return pd.Series(factors, index=pd.Index(grid, name="years"), name="discount factor")


def zero_rates(discount_factors: pd.Series) -> pd.Series:
    """Continuously compounded zero rates implied by discount factors: −ln(D) / t."""
    t = discount_factors.index.to_numpy(float)
    return pd.Series(-np.log(discount_factors.to_numpy()) / t, index=discount_factors.index,
                     name="zero rate")


def bill_price(discount_yield: float, days: int = 91, face: float = 100.0) -> float:
    """Price of a Treasury bill from its discount yield: face × (1 − d × days / 360)."""
    return face * (1 - discount_yield * days / 360)


def tbill_returns(discount_yield: pd.Series, days: int = 91) -> pd.Series:
    """Daily returns of a sleeve that holds 3-month bills and earns their yield.

    Each day's return accrues the previous day's yield over the calendar days
    elapsed, so weekends and holidays earn interest too. The discount yield is
    first turned into the bill's own compound return: (face / price) to the
    power 365 / days, minus 1. The rate quoted on a day is only used for the
    days after it.
    """
    d = discount_yield.dropna()
    annual = (100.0 / bill_price(d, days)) ** (365 / days) - 1
    elapsed = d.index.to_series().diff().dt.days
    out = (1 + annual.shift(1)) ** (elapsed / 365) - 1
    return out.dropna().rename("T-bill sleeve")


def interest_on_cash(cash: pd.Series, rate: pd.Series) -> float:
    """Interest a daily cash balance would have earned: yesterday's cash × today's rate, summed."""
    rate = rate.reindex(cash.index).fillna(0.0)
    return float((cash.shift(1) * rate).sum())


def on_days(returns: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """Compound daily returns onto other dates, such as trading days.

    The return on each date in `index` is the growth since the previous date
    in `index`. The first date has no previous one and is dropped.
    """
    growth = (1 + returns).cumprod()
    return growth.reindex(index, method="ffill").pct_change().dropna()


def french_monthly_rf(start: str = START, end: str = END, refresh: bool = False) -> pd.Series:
    """The French library's monthly risk-free rate (the 1-month T-bill), as decimals."""
    require_unsealed(end)
    path = cache_dir() / f"ff_monthly_rf_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)["rf"]
    import pandas_datareader.data as web

    rf = web.DataReader("F-F_Research_Data_Factors", "famafrench", start=start, end=end)[0]["RF"] / 100.0
    rf.index = pd.DatetimeIndex(rf.index.to_timestamp(how="end").normalize(), name="date")
    rf = rf.rename("rf")
    rf.to_csv(path)
    return rf
