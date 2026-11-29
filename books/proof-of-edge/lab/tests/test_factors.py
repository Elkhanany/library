"""Factor regressions on synthetic data, where the true alpha and betas are known."""

import numpy as np
import pandas as pd
import pytest

from edgelab.factors import FF3, FF5, factor_regression, summarize, to_monthly, treynor_mazuy


def _factors(n=2520, seed=1):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2010-01-01", periods=n, name="date")
    f = pd.DataFrame(rng.normal(0, 0.01, (n, 3)), index=idx, columns=FF3)
    f["rf"] = 0.0001
    return f, rng


def test_recovers_known_alpha_and_beta():
    f, rng = _factors()
    ret = f["rf"] + 0.0002 + 1.2 * f["mkt_rf"] + 0.3 * f["smb"] + rng.normal(0, 0.005, len(f))
    table = summarize(factor_regression(ret, f, FF3))
    assert table.loc["mkt_rf", "estimate"] == pytest.approx(1.2, abs=0.03)
    assert table.loc["alpha (annual)", "ci_low"] < 0.0002 * 252 < table.loc["alpha (annual)", "ci_high"]


def test_zero_cost_spread_is_not_charged_the_risk_free_rate():
    # A spread that is exactly the profitability factor: alpha 0, loading 1 on rmw.
    rng = np.random.default_rng(2)
    idx = pd.bdate_range("2010-01-01", periods=2520, name="date")
    f = pd.DataFrame(rng.normal(0, 0.01, (2520, 5)), index=idx, columns=FF5)
    f["rf"] = 0.0002
    res = factor_regression(f["rmw"], f, FF5, zero_cost=True)
    assert res.params["const"] == pytest.approx(0, abs=1e-12)
    assert res.params["rmw"] == pytest.approx(1, abs=1e-12)
    # Without zero_cost, rf is subtracted once too often and shows up as negative alpha.
    wrong = factor_regression(f["rmw"], f, FF5)
    assert wrong.params["const"] == pytest.approx(-0.0002, abs=1e-12)


def test_treynor_mazuy_flags_a_capped_payoff():
    f, _ = _factors()
    m = to_monthly(f[["mkt_rf", "rf"]])
    capped = m["rf"] + np.minimum(m["mkt_rf"], 0.02) + 0.004
    res = treynor_mazuy(capped, m)
    assert res.params["mkt_rf_sq"] < 0


def test_to_monthly_compounds():
    idx = pd.to_datetime(["2020-01-02", "2020-01-03"])
    s = pd.Series([0.10, 0.10], index=idx)
    assert to_monthly(s).iloc[0] == pytest.approx(0.21)
