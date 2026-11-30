import numpy as np
import pandas as pd

from edgelab import sizing as Z


def test_discrete_kelly_known_answer():
    # A bet that wins 1.2 per unit with probability 0.55.
    f = Z.kelly_fraction(0.55, 1.2)
    assert np.isclose(f, 0.175)
    assert round(Z.kelly_growth(f / 2, 0.55, 1.2), 6) == 0.013710
    assert round(Z.kelly_growth(f, 0.55, 1.2), 6) == 0.018274
    assert round(Z.kelly_growth(2 * f, 0.55, 1.2), 6) == -0.000991


def test_kelly_fraction_is_the_maximum():
    f = Z.kelly_fraction(0.55, 1.2)
    grid = np.linspace(0.0, 0.5, 5001)
    best = grid[np.argmax([Z.kelly_growth(x, 0.55, 1.2) for x in grid])]
    assert abs(best - f) < 1e-3


def test_quadratic_approximation_is_close_for_small_stakes():
    assert abs(Z.quadratic_growth(0.01, 0.55, 1.2) - Z.kelly_growth(0.01, 0.55, 1.2)) < 1e-5


def test_unconstrained_kelly_weights_are_the_inverse_covariance_times_the_means():
    mu = pd.Series({"a": 0.06, "b": 0.02})
    cov = pd.DataFrame([[0.04, 0.004], [0.004, 0.0025]], index=mu.index, columns=mu.index)
    w = Z.kelly_weights(mu, cov, long_only=False)
    assert np.allclose(w, np.linalg.solve(cov, mu), atol=1e-5)
    half = Z.kelly_weights(mu, cov, fraction=0.5, long_only=False)
    assert np.allclose(half, w / 2, atol=1e-5)


def test_gross_cap_binds():
    mu = pd.Series({"a": 0.06, "b": 0.02})
    cov = pd.DataFrame([[0.04, 0.0], [0.0, 0.0025]], index=mu.index, columns=mu.index)
    w = Z.kelly_weights(mu, cov, max_gross=2.0, gross_per_unit=pd.Series({"a": 1.0, "b": 0.5}))
    assert abs(w["a"] + 0.5 * w["b"] - 2.0) < 1e-5


def test_simulated_plug_in_growth_matches_the_formula():
    for c in (0.5, 1.0, 2.0):
        sim = Z.simulate_plug_in(sharpe=0.4, vol=0.18, years=11, fraction=c, n=400_000, seed=1)
        exact = Z.plug_in_growth(0.4, 11, c)
        assert abs(sim["mean growth"] - exact) < 5e-4 + 0.01 * abs(exact)


def test_best_fraction_maximizes_plug_in_growth():
    c = Z.best_fraction(0.4, 11)
    grid = np.linspace(0.01, 2.0, 2000)
    assert abs(grid[np.argmax([Z.plug_in_growth(0.4, 11, x) for x in grid])] - c) < 1e-3


def test_reg_t_and_portfolio_margin():
    pos = pd.Series({"SPY": 100_000.0, "TLT": -20_000.0})
    rt = Z.reg_t(pos)
    assert rt["initial"] == 60_000.0
    assert rt["maintenance"] == 0.25 * 100_000 + 0.30 * 20_000
    classes = {"SPY": "high-cap broad-based index", "TLT": "equity or narrow-based index"}
    # SPY loses most in an 8% fall; the TLT short loses most in a 15% rise.
    assert np.isclose(Z.portfolio_margin(pos, classes), 8_000 + 3_000)
