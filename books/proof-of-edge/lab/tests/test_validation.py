"""Out-of-sample tools on data where the right answer is known."""

import numpy as np
import pandas as pd
import pytest

from edgelab import data
from edgelab.registry import probabilistic_sharpe
from edgelab.validation import (cpcv_sharpes, fold_sharpes, min_track_record, sharpe_posterior,
                                walk_forward, win_rate_posterior)


def _variants(seed=4, n=240):
    rng = np.random.default_rng(seed)
    v = pd.DataFrame(rng.normal(0, 0.03, (n, 4)), columns=list("abcd"),
                     index=pd.date_range("2005-01-31", periods=n, freq="ME"))
    v["b"] += 0.02                      # b is always best
    return v


def test_walk_forward_keeps_choosing_the_real_winner():
    oos, chosen = walk_forward(_variants(), train_size=36, test_size=12)
    assert set(chosen) == {"b"}
    assert len(oos) == 12 * len(chosen)


def test_cpcv_split_count():
    sharpes = cpcv_sharpes(_variants(), n_folds=6, n_test_folds=2)
    assert len(sharpes) == 15            # 6 choose 2
    assert (sharpes > 0).all()


def test_sharpe_posterior_shrinks():
    post = sharpe_posterior(1.0, se=0.5, prior_sd=0.5)
    assert post["weight on data"] == pytest.approx(0.5)
    assert post["posterior mean"] == pytest.approx(0.5)


def test_fold_sharpes_cover_every_month():
    v = _variants()
    folds = fold_sharpes(v["b"], n_folds=6)
    assert len(folds) == 6
    assert folds["from"].iloc[0] == v.index[0].date() and folds["to"].iloc[-1] == v.index[-1].date()


def test_min_track_record_is_where_psr_reaches_the_confidence():
    # Normal returns with a per-period Sharpe of 0.1: 1 + (1 + 0.1**2 / 2) * (1.645 / 0.1)**2.
    n = min_track_record(0.1, skew=0.0, kurtosis=3.0)
    assert n == pytest.approx(1 + 1.005 * (1.6448536 / 0.1) ** 2, rel=1e-6)
    assert probabilistic_sharpe(0.1, n, 0.0, 3.0) == pytest.approx(0.95)
    assert min_track_record(0.1, skew=-1.0, kurtosis=6.0) > n     # crash risk needs longer
    assert min_track_record(0.0, 0.0, 3.0) == float("inf")


def test_sealed_prices_refuse_to_load(monkeypatch):
    monkeypatch.delenv("EDGELAB_UNSEAL", raising=False)
    with pytest.raises(data.SealedDataError):
        data.load_prices("SPY", end="2026-03-31")      # refused before any download
    data.require_unsealed("2025-12-31")                 # the workshop window is open
    monkeypatch.setenv("EDGELAB_UNSEAL", "1")
    data.require_unsealed("2026-03-31")


def test_win_rate_posterior():
    assert win_rate_posterior(0, 0)["posterior mean"] == pytest.approx(0.5)
    assert win_rate_posterior(55, 45)["posterior mean"] == pytest.approx(56 / 102)
