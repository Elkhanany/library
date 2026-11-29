"""Company financial statements from SEC filings, and the checks that tie them together.

edgartools reads the XBRL data that companies file with the SEC. This module
adds three things it does not do for you: one tidy table per statement, the
accounting identities as checks, and a summary of how revenue becomes cash
for shareholders.
"""

from __future__ import annotations

import pandas as pd

STATEMENTS = {
    "income": "income_statement",
    "balance": "balance_sheet",
    "cash_flow": "cash_flow_statement",
}


def set_identity(identity: str) -> None:
    """Identify yourself to SEC EDGAR, as its fair-access policy requires.

    Use your own name and email address, for example "Ada Lovelace ada@example.com".
    """
    from edgar import set_identity as _set_identity

    _set_identity(identity)


def annual_report(ticker: str, fiscal_year: int | None = None):
    """The 10-K for one fiscal year, or the latest one.

    Returns (filing_date, financials). By the filing date the audited
    statements were certainly public, so it is the conservative date for a
    backtest to use them. The headline numbers often came earlier, in an
    earnings release on Form 8-K (see events.earnings_releases).
    """
    from edgar import Company, Financials

    filings = Company(ticker).get_filings(form="10-K")
    for i in range(len(filings)):
        filing = filings[i]
        if fiscal_year is None or str(filing.period_of_report).startswith(str(fiscal_year)):
            return pd.Timestamp(filing.filing_date), Financials.extract(filing)
    raise ValueError(f"No 10-K for {ticker} with fiscal year {fiscal_year}.")


def statement(financials, which: str) -> pd.DataFrame:
    """One statement as a tidy table: concept, standard name, label, one column per period.

    `which` is "income", "balance" or "cash_flow". Rows that are headings or
    breakdowns by segment are dropped. Period columns are named by their end
    date, for example "2024-12-31".
    """
    df = getattr(financials, STATEMENTS[which])().to_dataframe()
    df = df[~df["dimension"].astype(bool) & ~df["abstract"].astype(bool)]
    periods = [c for c in df.columns if c[:4].isdigit()]
    out = df[["concept", "standard_concept", "label"] + periods].copy()
    out["concept"] = out["concept"].str.replace(r"^[A-Za-z\-]+_", "", regex=True)
    out.columns = ["concept", "standard", "label"] + [c[:10] for c in periods]
    return out.reset_index(drop=True)


def line(table: pd.DataFrame, name: str, period: str, occurrence: int = 0) -> float:
    """The value of one line, found by its standard name or its XBRL concept."""
    rows = table[(table["standard"] == name) | (table["concept"] == name)]
    if len(rows) <= occurrence:
        raise KeyError(f"No line named {name!r} (occurrence {occurrence}).")
    return float(rows.iloc[occurrence][period])


def _has(table: pd.DataFrame, name: str) -> bool:
    return bool(((table["standard"] == name) | (table["concept"] == name)).any())


def balance_check(balance: pd.DataFrame, period: str) -> dict:
    """Assets must equal liabilities plus equity. Returns the parts and the gap."""
    assets = line(balance, "Assets", period)
    if _has(balance, "Liabilities"):
        liabilities = line(balance, "Liabilities", period)
    else:
        liabilities = (line(balance, "LiabilitiesCurrent", period)
                       + line(balance, "LiabilitiesNoncurrent", period))
    equity_name = "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"
    equity = line(balance, equity_name if _has(balance, equity_name) else "StockholdersEquity", period)
    return {"assets": assets, "liabilities": liabilities, "equity": equity,
            "gap": assets - liabilities - equity}


def cash_check(cash_flow: pd.DataFrame, period: str) -> dict:
    """Operating + investing + financing + exchange-rate effect must equal the change in cash.

    The change in cash must also equal ending cash minus beginning cash.
    Returns the parts and both gaps.
    """
    op = line(cash_flow, "NetCashProvidedByUsedInOperatingActivities", period)
    inv = line(cash_flow, "NetCashProvidedByUsedInInvestingActivities", period)
    fin = line(cash_flow, "NetCashProvidedByUsedInFinancingActivities", period)
    fx_name = "EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
    fx = line(cash_flow, fx_name, period) if _has(cash_flow, fx_name) else 0.0
    change = line(cash_flow, "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"
                             "PeriodIncreaseDecreaseIncludingExchangeRateEffect", period)
    levels = cash_flow[cash_flow["concept"].str.startswith("CashCashEquivalentsRestrictedCash")
                       & ~cash_flow["concept"].str.contains("PeriodIncreaseDecrease")]
    begin, end = float(levels.iloc[0][period]), float(levels.iloc[-1][period])
    return {"operating": op, "investing": inv, "financing": fin, "fx": fx,
            "change": change, "begin": begin, "end": end,
            "flow_gap": op + inv + fin + fx - change, "level_gap": change - (end - begin)}


def shareholder_cash(income: pd.DataFrame, cash_flow: pd.DataFrame, period: str) -> pd.Series:
    """How revenue becomes cash, and where that cash went, for one period.

    Free cash flow is operating cash flow less capital expenditure. Capital
    expenditure is reported as a negative number in the cash flow statement,
    so it is added.
    """
    revenue = line(income, "Revenue", period)
    net_income = line(income, "NetIncome", period)
    operating = line(cash_flow, "NetCashProvidedByUsedInOperatingActivities", period)
    capex = line(cash_flow, "CapitalExpenses", period)
    dividends = line(cash_flow, "CommonDividendsPaid", period)
    buybacks = line(cash_flow, "PaymentsForRepurchaseOfCommonStock", period)
    fcf = operating + capex
    return pd.Series({
        "revenue": revenue,
        "net income": net_income,
        "net margin": net_income / revenue,
        "operating cash flow": operating,
        "capital expenditure": -capex,
        "free cash flow": fcf,
        "dividends paid": -dividends,
        "buybacks": -buybacks,
        "paid out / free cash flow": -(dividends + buybacks) / fcf,
    })
