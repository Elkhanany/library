"""The audit tests catch a rule that peeks at the day it trades."""

import numpy as np
import pandas as pd

from edgelab.audit import lag_test, shuffle_test


def _returns(seed=5, n=1000):
    return pd.Series(np.random.default_rng(seed).normal(0, 0.01, n),
                     index=pd.bdate_range("2016-01-01", periods=n))


def test_lag_test_exposes_look_ahead():
    r = _returns()
    peeking = np.sign(r)                  # position equals the sign of the same day's return
    sharpes = lag_test(peeking, r)
    assert sharpes["lag 0"] > 10
    assert abs(sharpes["lag 1"]) < 1.5


def test_shuffle_test_on_a_rule_with_no_edge():
    # One sample can be lucky (seed 5 gives a Sharpe of 1.3 by chance). Across 20
    # samples with no edge, p-values below 0.05 should be rare, about 1 in 20.
    rule = lambda x: np.sign(x.rolling(20).mean()).fillna(0)
    small = sum(shuffle_test(rule, _returns(seed=s), n=40, seed=s)["p-value"] < 0.05 for s in range(20))
    assert small <= 4
