"""Point-in-time tools on cases with known answers."""

import numpy as np
import pandas as pd
import pytest

from edgelab.pit import equal_weight, raw_from_adjusted, session_gaps, survivorship_simulation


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


def test_session_gaps_find_a_missing_day():
    pytest.importorskip("exchange_calendars")
    idx = pd.bdate_range("2025-03-03", "2025-03-14")       # ten weekdays, all NYSE sessions
    gaps = session_gaps(idx.delete(4))
    assert list(gaps["missing"]) == [pd.Timestamp("2025-03-07")]
    assert len(gaps["extra"]) == 0
