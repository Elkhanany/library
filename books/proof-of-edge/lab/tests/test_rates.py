import numpy as np
import pandas as pd
import pytest

from edgelab import rates as RT


def test_price_is_the_discounted_cash_flows():
    # A 3-year 6% bond at an 8% yield, paid twice a year: six cash flows of 3, the last with 100.
    by_hand = sum(3 / 1.04 ** k for k in range(1, 7)) + 100 / 1.04 ** 6
    assert RT.bond_price(0.06, 3, 0.08) == pytest.approx(by_hand, abs=1e-12)
    assert RT.bond_price(0.05, 10, 0.05) == pytest.approx(100.0, abs=1e-10)


def test_duration_and_convexity_predict_a_small_move():
    p0 = RT.bond_price(0.04, 20, 0.05)
    d, c = RT.modified_duration(0.04, 20, 0.05), RT.convexity(0.04, 20, 0.05)
    for dy in (0.0001, -0.0001, 0.001):
        actual = RT.bond_price(0.04, 20, 0.05 + dy) / p0 - 1
        assert -d * dy == pytest.approx(actual, rel=0.05)
        assert -d * dy + 0.5 * c * dy ** 2 == pytest.approx(actual, rel=1e-3)


def test_zero_coupon_duration_is_its_maturity():
    # With no coupons, Macaulay duration is the maturity; modified divides by 1 + y/2.
    assert RT.modified_duration(0.0, 10, 0.04) == pytest.approx(10 / 1.02, abs=1e-12)


def test_matches_quantlib():
    ql = pytest.importorskip("QuantLib")
    today = ql.Date(15, 2, 2025)
    ql.Settings.instance().evaluationDate = today
    schedule = ql.Schedule(today, today + ql.Period(10, ql.Years), ql.Period(ql.Semiannual),
                           ql.NullCalendar(), ql.Unadjusted, ql.Unadjusted,
                           ql.DateGeneration.Backward, False)
    day_count = ql.Thirty360(ql.Thirty360.BondBasis)
    bond = ql.FixedRateBond(0, 100.0, schedule, [0.04], day_count)
    y = ql.InterestRate(0.05, day_count, ql.Compounded, ql.Semiannual)
    assert RT.bond_price(0.04, 10, 0.05) == pytest.approx(ql.BondFunctions.cleanPrice(bond, y), abs=1e-9)
    assert RT.modified_duration(0.04, 10, 0.05) == pytest.approx(
        ql.BondFunctions.duration(bond, y, ql.Duration.Modified), abs=1e-9)
    assert RT.convexity(0.04, 10, 0.05) == pytest.approx(ql.BondFunctions.convexity(bond, y), abs=1e-7)


def test_bootstrap_recovers_a_known_curve():
    # Start from known discount factors, compute each maturity's par yield, then bootstrap back.
    grid = np.arange(1, 61) / 2
    zero = 0.03 + 0.01 * (1 - np.exp(-grid / 5))
    factors = np.exp(-zero * grid)
    par = 2 * (1 - factors) / np.cumsum(factors)
    found = RT.bootstrap_discount_factors(pd.Series(par, index=grid))
    assert np.allclose(found.to_numpy(), factors, atol=1e-12)
    assert np.allclose(RT.zero_rates(found).to_numpy(), zero, atol=1e-10)


def test_par_bond_prices_at_par_on_the_curve():
    par = pd.Series({0.5: 0.045, 2.0: 0.042, 5.0: 0.040, 10.0: 0.043, 30.0: 0.047})
    d = RT.bootstrap_discount_factors(par)
    y10 = float(np.interp(10.0, par.index, par.values))
    price = 100 * y10 / 2 * d.loc[:10.0].sum() + 100 * d.loc[10.0]
    assert price == pytest.approx(100.0, abs=1e-10)


def test_bill_conversion():
    # A 91-day bill quoted at a 5% discount sells for 98.736; its compound return is above 5%.
    assert RT.bill_price(0.05) == pytest.approx(100 - 5 * 91 / 360, abs=1e-12)
    dates = pd.date_range("2024-01-01", periods=366, freq="D")
    r = RT.tbill_returns(pd.Series(0.05, index=dates))
    one_year = (1 + r).prod() - 1
    assert one_year == pytest.approx((100 / RT.bill_price(0.05)) ** (365 / 91) - 1, rel=1e-9)
    assert one_year > 0.05


def test_bill_returns_use_only_the_previous_quote():
    dates = pd.bdate_range("2024-01-01", periods=10)
    quotes = pd.Series(0.04, index=dates)
    jumped = quotes.copy()
    jumped.iloc[-1] = 0.20
    assert RT.tbill_returns(quotes).equals(RT.tbill_returns(jumped))


def test_weekends_earn_interest():
    dates = pd.to_datetime(["2024-01-05", "2024-01-08"])  # Friday, then Monday
    r = RT.tbill_returns(pd.Series(0.05, index=dates))
    daily = (100 / RT.bill_price(0.05)) ** (365 / 91) - 1
    assert r.iloc[0] == pytest.approx((1 + daily) ** (3 / 365) - 1, rel=1e-12)


def test_on_days_compounds_between_trading_days():
    calendar = pd.date_range("2024-01-01", periods=10, freq="D")
    daily = pd.Series(0.001, index=calendar)
    trading = calendar[[0, 3, 4, 9]]
    out = RT.on_days(daily, trading)
    assert out.iloc[0] == pytest.approx(1.001 ** 3 - 1, rel=1e-12)
    assert out.iloc[-1] == pytest.approx(1.001 ** 5 - 1, rel=1e-12)
