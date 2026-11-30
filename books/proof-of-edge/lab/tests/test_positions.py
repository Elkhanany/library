import numpy as np
import pandas as pd
import pytest

from edgelab import positions as P


def regime_returns(seed=0, years=20):
    """Daily returns whose volatility switches between 10% and 40% a year, every year."""
    rng = np.random.default_rng(seed)
    days = 252 * years
    vol = np.where((np.arange(days) // 252) % 2 == 0, 0.10, 0.40) / np.sqrt(252)
    return pd.Series(rng.normal(0.0, vol), index=pd.bdate_range("2000-01-03", periods=days))


def test_ewma_vol_finds_a_constant_volatility():
    rng = np.random.default_rng(1)
    r = pd.Series(rng.normal(0, 0.2 / np.sqrt(252), 5000), index=pd.bdate_range("2000-01-03", periods=5000))
    assert P.ewma_vol(r).iloc[500:].median() == pytest.approx(0.20, rel=0.05)


def test_vol_target_is_hit_when_volatility_changes():
    r = regime_returns()
    raw_vol = r.std() * np.sqrt(252)
    targeted, weights = P.vol_targeted(r, 0.15, max_leverage=10.0)
    realized = targeted.std() * np.sqrt(252)
    assert raw_vol > 0.25
    assert realized == pytest.approx(0.15, rel=0.10)
    # Each calm year and each wild year is close to the target on its own.
    by_year = targeted.groupby(np.arange(len(targeted)) // 252).std() * np.sqrt(252)
    assert by_year.iloc[1:].between(0.11, 0.20).all()


def test_vol_target_uses_yesterdays_volatility():
    r = regime_returns()
    _, weights = P.vol_targeted(r, 0.15)
    shocked = r.copy()
    shocked.iloc[-1] = -0.5
    _, weights2 = P.vol_targeted(shocked, 0.15)
    assert weights.iloc[-1] == weights2.iloc[-1]


def test_financing_is_charged_above_full_weight():
    r = pd.Series(0.0, index=pd.bdate_range("2020-01-01", periods=100))
    r.iloc[::2] = 0.001
    r.iloc[1::2] = -0.001
    out, w = P.vol_targeted(r, 0.5, rf=0.0001, max_leverage=2.0)
    # Daily volatility is tiny, so the weight sits at the cap and pays rf on the borrowed half.
    assert (w == 2.0).all()
    assert out.iloc[-1] == pytest.approx(2.0 * r.iloc[-1] - 1.0 * 0.0001)


def test_scaled_forecast_averages_ten_and_is_capped():
    rng = np.random.default_rng(2)
    raw = pd.DataFrame(rng.normal(0, 3.7, (2000, 4)))
    uncapped = P.scale_forecast(raw, cap=np.inf)
    assert uncapped.iloc[200:].abs().to_numpy().mean() == pytest.approx(10.0, rel=0.02)
    # The cap trims the largest forecasts, so the capped average falls a little below 10.
    scaled = P.scale_forecast(raw)
    assert scaled.abs().to_numpy().max() <= 20.0
    assert 9.0 < scaled.iloc[200:].abs().to_numpy().mean() < 10.0


def test_scaled_forecast_uses_no_future_data():
    rng = np.random.default_rng(3)
    raw = pd.Series(rng.normal(0, 1, 500))
    changed = raw.copy()
    changed.iloc[300:] *= 50
    assert P.scale_forecast(raw).iloc[:300].equals(P.scale_forecast(changed).iloc[:300])


def test_buffer_stays_near_the_target_and_trades_less():
    rng = np.random.default_rng(4)
    target = pd.Series(1.0 + np.cumsum(rng.normal(0, 0.03, 1000)))
    held = P.buffered(target, 0.1)
    assert (held - target).abs().max() <= 0.1 + 1e-12
    assert P.turnover(held) < 0.5 * P.turnover(target)
