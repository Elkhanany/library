"""From one company to a rule: sorted portfolios and the information coefficient.

A fundamental factor is a rule that ranks many companies by a measurement
and holds the top against the bottom. Testing it needs data on every
company as it was known at the time. The Kenneth R. French Data Library
publishes portfolios already sorted that way, from CRSP and Compustat,
including companies that later disappeared. That makes it the honest free
source for Session 7.
"""

from __future__ import annotations

import pandas as pd

SORTS = {
    "operating profitability": "Portfolios_Formed_on_OP",
    "investment": "Portfolios_Formed_on_INV",
    "book-to-market": "Portfolios_Formed_on_BE-ME",
    "accruals": "Portfolios_Formed_on_AC",
}
QUINTILES = ["Lo 20", "Qnt 2", "Qnt 3", "Qnt 4", "Hi 20"]


def load_sorted_portfolios(sort: str = "operating profitability",
                           start: str | None = None, end: str | None = None,
                           weighting: str = "value", refresh: bool = False) -> pd.DataFrame:
    """Monthly returns of quintile portfolios sorted on a characteristic, as decimals.

    `weighting` is "value" (table 0) or "equal" (table 1). Returns the five
    quintile columns, low to high.
    """
    from . import END, START
    from .data import cache_dir

    start, end = start or START, end or END
    path = cache_dir() / f"sorted_{SORTS[sort]}_{weighting}_{start}_{end}.csv"
    if path.exists() and not refresh:
        return pd.read_csv(path, index_col="date", parse_dates=True)

    import pandas_datareader.data as web

    tables = web.DataReader(SORTS[sort], "famafrench", start=start, end=end)
    df = tables[0 if weighting == "value" else 1][QUINTILES] / 100.0
    idx = df.index.to_timestamp(how="end").normalize() if isinstance(df.index, pd.PeriodIndex) else df.index
    df.index = pd.DatetimeIndex(idx, name="date")
    df.to_csv(path)
    return df


def spread(portfolios: pd.DataFrame) -> pd.Series:
    """High quintile minus low quintile: the long-short factor return."""
    return (portfolios["Hi 20"] - portfolios["Lo 20"]).rename("high minus low")


def monotonic_share(portfolios: pd.DataFrame) -> float:
    """Share of adjacent quintile pairs whose average returns rise from low to high.

    A real characteristic tends to order all five quintiles, not only the ends.
    """
    means = portfolios[QUINTILES].mean().to_numpy()
    return float((means[1:] > means[:-1]).mean())


def information_coefficient(factor: pd.DataFrame, prices: pd.DataFrame,
                            period: int = 1, quantiles: int = 5) -> pd.Series:
    """Daily rank correlation between a factor and the next `period` days' returns.

    `factor` and `prices` are wide tables (dates by assets). This wraps
    alphalens-reloaded, which aligns the factor with forward returns, drops
    missing values and computes the Spearman correlation each day.
    """
    import alphalens as al

    stacked = factor.stack()
    stacked.index.names = ["date", "asset"]
    data = al.utils.get_clean_factor_and_forward_returns(
        stacked, prices, periods=(period,), quantiles=quantiles, max_loss=0.5)
    return al.performance.factor_information_coefficient(data).iloc[:, 0]
