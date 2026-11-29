"""Point-in-time tools on cases with known answers."""

import numpy as np
import pandas as pd
import pytest

from edgelab.pit import (equal_weight, raw_from_adjusted, session_gaps, splice_adjusted, split_errors,
                         survivorship_simulation)


def test_equal_weight_buy_and_hold_and_rebalanced():
    idx = pd.to_datetime(["2020-03-30", "2020-03-31", "2020-04-01", "2020-04-02"])
    p = pd.DataFrame({"A": [100, 200, 200, 200], "B": [100, 100, 100, 50]}, index=idx, dtype=float)
    held = equal_weight(p)
    assert held.iloc[-1] == pytest.approx((2.0 + 0.5) / 2)
    rebal = equal_weight(p, rebalance="QE")     # rebalances at the end of March
    assert rebal.loc["2020-03-31"] == pytest.approx(1.5)
    assert rebal.iloc[-1] == pytest.approx(1.5 * (1.0 + 0.5) / 2)


def test_survivors_overstate_returns():
    out = survivorship_simulation(n_stocks=4000, seed=1)
    assert out["survivors only"] > out["full universe"] + 0.02
    assert out["survivors only"] > out["true expected growth"]
    assert 0 < out["share delisted"] < 1


def test_raw_prices_undo_a_split():
    idx = pd.bdate_range("2024-06-05", periods=4)
    adjusted = pd.Series([50.0, 51.0, 52.0, 53.0], index=idx)
    splits = pd.Series([0, 0, 2.0, 0], index=idx)          # 2-for-1 on the third day
    raw = raw_from_adjusted(adjusted, splits)
    assert raw.tolist() == pytest.approx([100.0, 102.0, 52.0, 53.0])


def test_split_errors_flag_an_unrecorded_split():
    idx = pd.bdate_range("2024-06-03", periods=6)
    printed = pd.Series([90.0, 91.0, 30.5, 31.0, 30.0, 30.6], index=idx)   # 3-for-1 on day three
    assert list(split_errors(printed)) == [idx[2]]
    recorded = pd.Series([0, 0, 3.0, 0, 0, 0], index=idx)
    assert len(split_errors(printed, recorded)) == 0
    ordinary = pd.Series([100.0, 103.0, 99.0, 101.0], index=idx[:4])
    assert len(split_errors(ordinary)) == 0


def test_splice_ignores_a_rescaled_history():
    idx = pd.bdate_range("2014-12-29", periods=6)
    close = pd.Series([100.0, 101.0, 102.0, 103.0, 104.0, 105.0], index=idx)
    divs = pd.Series(0.0, index=idx)
    # The later download was made after a new dividend, so its adjusted closes sit 10% lower.
    early = pd.DataFrame({"close": close, "adj_close": close, "dividends": divs}).iloc[:3]
    late = pd.DataFrame({"close": close, "adj_close": close * 0.9, "dividends": divs}).iloc[3:]
    naive = pd.concat([early["adj_close"], late["adj_close"]]).pct_change()
    assert naive.iloc[3] == pytest.approx(103 * 0.9 / 102 - 1)          # a fall that never happened
    spliced = splice_adjusted(early, late).pct_change()
    assert spliced.iloc[1:].to_numpy() == pytest.approx(close.pct_change().iloc[1:].to_numpy())


def test_session_gaps_find_a_missing_day():
    pytest.importorskip("exchange_calendars")
    idx = pd.bdate_range("2025-03-03", "2025-03-14")       # ten weekdays, all NYSE sessions
    gaps = session_gaps(idx.delete(4))
    assert list(gaps["missing"]) == [pd.Timestamp("2025-03-07")]
    assert len(gaps["extra"]) == 0
