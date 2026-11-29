"""Valuation formulas against their closed forms."""

import pytest

from edgelab.valuation import (cost_of_equity, gordon_value, implied_growth,
                               present_value, terminal_share, two_stage_value)


def test_two_stage_with_equal_growth_is_gordon():
    cf0, g, r = 10.0, 0.03, 0.08
    assert two_stage_value(cf0, g, 10, g, r) == pytest.approx(gordon_value(cf0 * (1 + g), r, g))


def test_annuity_present_value():
    r, n = 0.05, 20
    closed_form = (1 - (1 + r) ** -n) / r
    assert present_value([1.0] * n, r) == pytest.approx(closed_form)


def test_implied_growth_round_trips():
    value = two_stage_value(5.0, 0.18, 10, 0.03, 0.085)
    assert implied_growth(value, 5.0, 10, 0.03, 0.085) == pytest.approx(0.18, abs=1e-8)


def test_gordon_needs_rate_above_growth():
    with pytest.raises(ValueError):
        gordon_value(1.0, 0.03, 0.04)


def test_cost_of_equity_and_terminal_share():
    assert cost_of_equity(0.045, 0.73, 0.05) == pytest.approx(0.0815)
    assert 0 < terminal_share(5.0, 0.10, 10, 0.03, 0.08) < 1
