"""Out-of-sample tools on data where the right answer is known."""

import numpy as np
import pandas as pd
import pytest

from edgelab.validation import cpcv_sharpes, sharpe_posterior, walk_forward, win_rate_posterior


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


def test_win_rate_posterior():
    assert win_rate_posterior(0, 0)["posterior mean"] == pytest.approx(0.5)
    assert win_rate_posterior(55, 45)["posterior mean"] == pytest.approx(56 / 102)
