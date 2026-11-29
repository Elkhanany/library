"""Factor-research helpers on data where the answer is planted."""

import numpy as np
import pandas as pd
import pytest

from edgelab.factor_research import QUINTILES, information_coefficient, monotonic_share, spread


def test_spread_and_monotonic():
    idx = pd.date_range("2020-01-31", periods=3, freq="ME")
    p = pd.DataFrame([[0.01, 0.02, 0.03, 0.04, 0.05]] * 3, index=idx, columns=QUINTILES)
    assert spread(p).tolist() == pytest.approx([0.04] * 3)
    assert monotonic_share(p) == 1.0


def test_alphalens_recovers_a_planted_ic():
    # Tomorrow's return = 0.001 * today's signal + noise with sd 0.01.
    # The true correlation is 0.1, and a rank correlation of normal data is about 0.095.
    rng = np.random.default_rng(0)
    dates = pd.bdate_range("2020-01-01", periods=400)
    assets = [f"S{i}" for i in range(60)]
    sig = pd.DataFrame(rng.normal(size=(400, 60)), index=dates, columns=assets)
    ret = 0.001 * sig + rng.normal(0, 0.01, (400, 60))
    prices = (1 + ret.shift(1).fillna(0)).cumprod() * 100
    ic = information_coefficient(sig, prices)
    assert 0.06 < ic.mean() < 0.13
