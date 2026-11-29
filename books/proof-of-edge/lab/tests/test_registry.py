"""The trial registry and the multiple-testing statistics."""

import numpy as np
import pandas as pd
import pytest

from edgelab.registry import (Registry, deflated_sharpe, expected_max_sharpe, pbo,
                              probabilistic_sharpe, spa_test)


def test_registry_logs_and_counts(tmp_path):
    reg = Registry(tmp_path / "trials.jsonl")
    r = pd.Series(np.random.default_rng(0).normal(0.001, 0.01, 500),
                  index=pd.bdate_range("2016-01-01", periods=500))
    reg.log("trend", {"lookback": 12}, r, periods=252)
    reg.log("trend", {"lookback": 6}, r, periods=252)
    reg.log("value", {}, r, periods=252)
    assert reg.count() == 3 and reg.count("trend") == 2
    assert len(reg.table("value")) == 1
    t = reg.table()
    assert t["sharpe"].iloc[0] == pytest.approx(r.mean() / r.std(ddof=1))
    assert t["annual_sharpe"].iloc[0] == pytest.approx(t["sharpe"].iloc[0] * np.sqrt(252))


def test_registry_logs_a_trial_once(tmp_path):
    reg = Registry(tmp_path / "trials.jsonl")
    r = pd.Series(np.random.default_rng(1).normal(0, 0.01, 100),
                  index=pd.bdate_range("2016-01-01", periods=100))
    reg.log("trend", {"lookback": 12}, r, periods=252)
    reg.log("trend", {"lookback": 12}, r, periods=252)        # a rerun: no new line
    assert reg.count() == 1
    reg.log("trend", {"lookback": 12}, r.iloc[10:], periods=252)  # a new sample is a new trial
    assert reg.count() == 2


def test_expected_max_grows_with_trials():
    assert expected_max_sharpe(1, 0.01) == 0.0
    assert 0 < expected_max_sharpe(10, 0.01) < expected_max_sharpe(1000, 0.01)


def test_psr_and_dsr():
    assert probabilistic_sharpe(0.0, 1000, 0.0, 3.0) == pytest.approx(0.5)
    psr = probabilistic_sharpe(0.05, 1000, 0.0, 3.0)
    dsr = deflated_sharpe(0.05, 1000, 0.0, 3.0, n_trials=100, sharpe_variance=0.03 ** 2)
    assert dsr < psr


def _variants(strong=False, n=1200, k=20, seed=3):
    rng = np.random.default_rng(seed)
    m = rng.normal(0, 0.01, (n, k))
    if strong:
        m[:, 0] += 0.003
    return pd.DataFrame(m, columns=[f"v{i}" for i in range(k)])


def test_pbo_noise_and_signal():
    assert 0.3 < pbo(_variants(), n_blocks=10)["pbo"] < 0.7
    assert pbo(_variants(strong=True), n_blocks=10)["pbo"] < 0.1


def test_spa_noise_and_signal():
    assert spa_test(_variants(), reps=300)["consistent"] > 0.1
    assert spa_test(_variants(strong=True), reps=300)["consistent"] < 0.05
