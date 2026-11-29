"""The audit tests catch a rule that peeks at the day it trades."""

import numpy as np
import pandas as pd

from edgelab.audit import annual_sharpe, lag_test, shuffle_test, strategy_returns


def _returns(seed=5, n=1000):
    return pd.Series(np.random.default_rng(seed).normal(0, 0.01, n),
                     index=pd.bdate_range("2016-01-01", periods=n))


def test_lag_test_exposes_look_ahead():
    r = _returns()
    peeking = np.sign(r)                  # position equals the sign of the same day's return
    sharpes = lag_test(peeking, r)
    assert sharpes["lag 0"] > 10
    assert abs(sharpes["lag 1"]) < 1.5


def trend_sharpe(r, lookback=20):
    return annual_sharpe(strategy_returns(np.sign(r.rolling(lookback).mean()).fillna(0), r))


def test_shuffle_test_on_a_rule_with_no_edge():
    # One sample can be lucky (seed 5 gives a Sharpe of 1.3 by chance). Across 20
    # samples with no edge, p-values below 0.05 should be rare, about 1 in 20.
    stat = lambda r: {"Sharpe": trend_sharpe(r)}
    small = sum(shuffle_test(stat, _returns(seed=s), n=40, seed=s).loc["Sharpe", "p-value"] < 0.05
                for s in range(20))
    assert small <= 4


def test_shuffle_test_must_repeat_the_search():
    # On noise, the best of 10 lookbacks tested against shuffles of that one rule
    # gets p-values that are too small. Repeating the search in every shuffle
    # gives p-values spread evenly between 0 and 1, as they should be with no edge.
    lookbacks = range(5, 55, 5)
    stat = lambda r: {"best": max(trend_sharpe(r, k) for k in lookbacks)}
    searched, naive = [], []
    for s in range(10):
        r = _returns(seed=s)
        best_k = max(lookbacks, key=lambda k: trend_sharpe(r, k))
        one = lambda x, k=best_k: {"best": trend_sharpe(x, k)}
        searched.append(shuffle_test(stat, r, n=30, seed=s).loc["best", "p-value"])
        naive.append(shuffle_test(one, r, n=30, seed=s).loc["best", "p-value"])
    assert all(a >= b for a, b in zip(searched, naive))
    assert 0.35 < np.mean(searched) < 0.65
    assert np.mean(naive) < np.mean(searched) - 0.15
