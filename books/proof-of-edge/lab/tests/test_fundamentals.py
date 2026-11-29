"""The accounting identities, checked on a small statement whose numbers are known."""

import pandas as pd
import pytest

from edgelab.fundamentals import balance_check, cash_check, line, shareholder_cash

P = "2024-12-31"


def _table(rows):
    return pd.DataFrame(rows, columns=["concept", "standard", "label", P])


BALANCE = _table([
    ("Assets", None, "Total assets", 100.0),
    ("LiabilitiesCurrent", None, "Total current liabilities", 30.0),
    ("LiabilitiesNoncurrent", None, "Total noncurrent liabilities", 45.0),
    ("StockholdersEquity", None, "Total equity", 25.0),
])

CASH = _table([
    ("NetIncomeLoss", "NetIncome", "Net income", 9.0),
    ("NetCashProvidedByUsedInOperatingActivities", None, "Operating", 12.0),
    ("PaymentsToAcquirePropertyPlantAndEquipment", "CapitalExpenses", "Capex", -5.0),
    ("NetCashProvidedByUsedInInvestingActivities", None, "Investing", -6.0),
    ("PaymentsOfDividends", "CommonDividendsPaid", "Dividends", -3.0),
    ("PaymentsForRepurchaseOfCommonStock", None, "Buybacks", -2.0),
    ("NetCashProvidedByUsedInFinancingActivities", None, "Financing", -4.0),
    ("EffectOfExchangeRateOnCashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", None, "FX", -0.5),
    ("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalentsPeriodIncreaseDecreaseIncludingExchangeRateEffect", None, "Change", 1.5),
    ("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", None, "Beginning cash", 10.0),
    ("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", None, "Ending cash", 11.5),
])

INCOME = _table([
    ("Revenues", "Revenue", "Revenue", 60.0),
    ("NetIncomeLoss", "NetIncome", "Net income", 9.0),
])


def test_balance_sheet_balances():
    check = balance_check(BALANCE, P)
    assert check["liabilities"] == 75.0
    assert check["gap"] == pytest.approx(0.0)


def test_cash_flows_reconcile():
    check = cash_check(CASH, P)
    assert check["flow_gap"] == pytest.approx(0.0)
    assert check["level_gap"] == pytest.approx(0.0)


def test_line_finds_by_standard_name_or_concept():
    assert line(CASH, "CapitalExpenses", P) == -5.0
    assert line(CASH, "PaymentsOfDividends", P) == -3.0
    with pytest.raises(KeyError):
        line(CASH, "NoSuchLine", P)


def test_shareholder_cash():
    s = shareholder_cash(INCOME, CASH, P)
    assert s["free cash flow"] == pytest.approx(7.0)
    assert s["paid out / free cash flow"] == pytest.approx(5.0 / 7.0)
    assert s["net margin"] == pytest.approx(0.15)
