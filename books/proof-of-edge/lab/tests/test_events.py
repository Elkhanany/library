import numpy as np
import pandas as pd
import pytest

from edgelab import events as E


def ny(text):
    return pd.Timestamp(text, tz="America/New_York")


def test_event_day_follows_the_close():
    # Lilly's real cases: before the open, during the session, after the close.
    assert E.event_day(ny("2025-10-30 07:03")) == pd.Timestamp("2025-10-30")
    assert E.event_day(ny("2019-04-30 13:31")) == pd.Timestamp("2019-04-30")
    assert E.event_day(ny("2017-12-13 17:07")) == pd.Timestamp("2017-12-14")


def test_event_day_skips_holidays_and_weekends():
    # Thursday after the close, before Good Friday 2022: the market next opened on Monday.
    assert E.event_day(ny("2022-04-14 16:57")) == pd.Timestamp("2022-04-18")
    assert E.event_day(ny("2024-06-01 10:00")) == pd.Timestamp("2024-06-03")


def test_event_day_needs_a_time_zone():
    with pytest.raises(ValueError):
        E.event_day(pd.Timestamp("2025-10-30 07:03"))


def planted(seed=0, n=1500, jump=0.05):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2015-01-01", periods=n)
    market = pd.Series(rng.normal(0.0004, 0.01, n), index=dates)
    stock = 0.0001 + 1.2 * market + rng.normal(0, 0.008, n)
    days = dates[[100] + list(range(300, 1400, 100))]
    stock[days] += jump
    return stock, market, days


def test_abnormal_returns_recover_a_planted_jump():
    stock, market, days = planted()
    abnormal, sigma = E.abnormal_returns(stock, market, days)
    # The event on day 100 has no full estimation window, so it is left out.
    assert abnormal.shape == (22, 11)
    assert abs(abnormal.loc[0].mean() - 0.05) < 0.01
    assert abs(abnormal.drop(index=0).to_numpy().mean()) < 0.002
    assert sigma.between(0.007, 0.009).all()


def test_summary_finds_the_jump_and_no_drift():
    stock, market, days = planted()
    abnormal, _ = E.abnormal_returns(stock, market, days)
    table = E.summarize_events(abnormal, {"day 0": (0, 0), "days 2 to 20": (2, 20)})
    assert table.loc["day 0", "t-statistic"] > 10
    assert abs(table.loc["days 2 to 20", "t-statistic"]) < 3
