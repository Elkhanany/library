"""Discounting, and the growth a price already assumes.

A valuation model is a present-value calculation. Run forward, it turns
assumed cash flows into a value. Run backward, it turns a market price into
the cash-flow growth that price requires, which is usually the more useful
question.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import brentq


def cost_of_equity(rf: float, beta: float, erp: float) -> float:
    """CAPM discount rate: the risk-free rate plus beta times the equity risk premium."""
    return rf + beta * erp


def present_value(cash_flows, rate: float) -> float:
    """Value today of cash flows received at the end of years 1, 2, 3 and so on."""
    cf = np.asarray(cash_flows, dtype=float)
    years = np.arange(1, len(cf) + 1)
    return float(np.sum(cf / (1 + rate) ** years))


def gordon_value(next_cash_flow: float, rate: float, growth: float) -> float:
    """Value of a cash flow growing forever at `growth`: CF_1 / (r - g). Needs r > g."""
    if rate <= growth:
        raise ValueError("The discount rate must exceed the growth rate.")
    return next_cash_flow / (rate - growth)


def two_stage_value(cf0: float, growth: float, years: int,
                    terminal_growth: float, rate: float) -> float:
    """Value with `years` of growth at `growth`, then `terminal_growth` forever.

    `cf0` is the most recent year's cash flow. Year t's cash flow is
    cf0 * (1 + growth) ** t for t up to `years`. After that, a Gordon terminal
    value is discounted back from the end of year `years`.
    """
    flows = cf0 * (1 + growth) ** np.arange(1, years + 1)
    terminal = gordon_value(flows[-1] * (1 + terminal_growth), rate, terminal_growth)
    return present_value(flows, rate) + terminal / (1 + rate) ** years


def implied_growth(value: float, cf0: float, years: int,
                   terminal_growth: float, rate: float) -> float:
    """The first-stage growth rate at which two_stage_value equals `value`."""
    def gap(g):
        return two_stage_value(cf0, g, years, terminal_growth, rate) - value

    return float(brentq(gap, -0.5, 2.0))


def terminal_share(cf0: float, growth: float, years: int,
                   terminal_growth: float, rate: float) -> float:
    """Fraction of the two-stage value that comes from after year `years`."""
    total = two_stage_value(cf0, growth, years, terminal_growth, rate)
    flows = cf0 * (1 + growth) ** np.arange(1, years + 1)
    return 1 - present_value(flows, rate) / total
