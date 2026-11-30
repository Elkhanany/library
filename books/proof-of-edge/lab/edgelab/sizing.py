"""Sizing: the Kelly criterion, the cost of estimation error, and the margin rules that cap leverage.

SciPy and cvxpy do the numerical work. This module writes out the growth
formulas so that each can be checked against a known answer, solves the
many-asset Kelly problem with cvxpy, and computes the two US margin regimes
for a list of positions: Regulation T with FINRA's maintenance minimums, and
a simplified portfolio margin stress.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def kelly_growth(f: float, p: float, b: float) -> float:
    """Expected log growth per bet when you stake a fraction f of wealth.

    The bet wins b per unit staked with probability p and loses the stake
    otherwise: g(f) = p·ln(1 + b·f) + (1 − p)·ln(1 − f).
    """
    return float(p * np.log1p(b * f) + (1 - p) * np.log1p(-f))


def kelly_fraction(p: float, b: float) -> float:
    """The stake that maximizes kelly_growth: f* = p − (1 − p)/b (Kelly 1956)."""
    return p - (1 - p) / b


def quadratic_growth(f: float, p: float, b: float) -> float:
    """The second-order approximation ln(1 + x) ≈ x − x²/2: g(f) ≈ f·E[X] − f²·E[X²]/2."""
    m1 = p * b - (1 - p)
    m2 = p * b ** 2 + (1 - p)
    return float(f * m1 - f ** 2 * m2 / 2)


def growth_rate(weights, mu, cov) -> float:
    """Continuous-time growth of a portfolio of excess returns: μᵀw − ½·wᵀΣw, plus cash."""
    w = np.asarray(weights, dtype=float)
    return float(np.asarray(mu) @ w - 0.5 * w @ np.asarray(cov) @ w)


def kelly_weights(mu: pd.Series, cov: pd.DataFrame, fraction: float = 1.0,
                  max_gross: float | None = None, gross_per_unit: pd.Series | None = None,
                  long_only: bool = True) -> pd.Series:
    """Fractional Kelly weights for excess returns, solved with cvxpy.

    Maximizes μᵀw − wᵀΣw / (2·fraction). With no constraints the answer is
    fraction × Σ⁻¹μ. `max_gross` caps the sum of gross_per_unit × |w|, the
    gross exposure each unit of weight creates: 1 for an ETF, less for a
    long–short sleeve whose positions do not all point the same way.
    """
    import cvxpy as cp

    n = len(mu)
    w = cp.Variable(n)
    scale = (np.ones(n) if gross_per_unit is None
             else gross_per_unit.reindex(mu.index).to_numpy(dtype=float))
    cons = [w >= 0] if long_only else []
    if max_gross is not None:
        cons.append(scale @ cp.abs(w) <= max_gross)
    objective = mu.to_numpy() @ w - cp.quad_form(w, cov.to_numpy()) / (2 * fraction)
    cp.Problem(cp.Maximize(objective), cons).solve(solver=cp.CLARABEL)
    return pd.Series(np.asarray(w.value).ravel(), index=mu.index)


def plug_in_growth(sharpe: float, years: float, fraction: float = 1.0) -> float:
    """Expected annual growth of a fraction of the plug-in Kelly bet, with volatility known.

    The plug-in bet uses a mean estimated from `years` of data, so its
    estimate has standard error σ/√years. With true Sharpe ratio s, staking c
    times the plug-in Kelly bet grows on average at c·s² − c²·(s² + 1/years)/2.
    Full Kelly on perfect knowledge grows at s²/2.
    """
    s2 = sharpe ** 2
    return float(fraction * s2 - fraction ** 2 * (s2 + 1 / years) / 2)


def best_fraction(sharpe: float, years: float) -> float:
    """The fraction of plug-in Kelly that maximizes plug_in_growth: s² / (s² + 1/years)."""
    return sharpe ** 2 / (sharpe ** 2 + 1 / years)


def simulate_plug_in(sharpe: float, vol: float, years: float, fraction: float = 1.0,
                     n: int = 100_000, seed: int = 0) -> dict:
    """Simulate many investors who each estimate the mean from `years` of data and bet plug-in Kelly.

    Each draws an estimated mean from N(μ, σ²/years), bets fraction × μ̂/σ²,
    and earns the true growth of that bet. Returns the average growth and the
    share of investors whose bet has negative expected growth.
    """
    rng = np.random.default_rng(seed)
    mu = sharpe * vol
    mu_hat = rng.normal(mu, vol / np.sqrt(years), n)
    f = fraction * mu_hat / vol ** 2
    g = f * mu - 0.5 * f ** 2 * vol ** 2
    return {"mean growth": float(g.mean()), "share losing": float((g < 0).mean())}


# Portfolio margin ranges from FINRA Rule 4210(g): the largest move down and up
# at which each position is valued. Ten equidistant points span each range.
PM_RANGES = {
    "high-cap broad-based index": (0.08, 0.06),
    "non-high-cap broad-based index": (0.10, 0.10),
    "equity or narrow-based index": (0.15, 0.15),
}


def reg_t(positions: pd.Series) -> dict:
    """Regulation T and FINRA Rule 4210 requirements for stock and ETF positions, in dollars.

    `positions` maps a ticker to its market value: positive long, negative
    short. Regulation T requires equity of 50% of the value of each new long
    or short position. FINRA's maintenance minimum is 25% of long value and
    30% of short value for shares priced at $5 or more. Brokers often
    require more.
    """
    long = positions.clip(lower=0).sum()
    short = -positions.clip(upper=0).sum()
    return {"long": float(long), "short": float(short),
            "initial": float(0.5 * (long + short)),
            "maintenance": float(0.25 * long + 0.30 * short)}


def portfolio_margin(positions: pd.Series, classes: dict, points: int = 10) -> float:
    """A simplified portfolio margin: the largest loss across each position's valuation range.

    Each position is revalued at `points` equidistant moves, from its class's
    largest fall to its largest rise, and its worst loss is kept. The losses
    are added across positions, with no offsets between classes. That is
    conservative: the real method, run by the clearing house, allows some
    offsets within a product group.
    """
    total = 0.0
    for ticker, value in positions.items():
        down, up = PM_RANGES[classes[ticker]]
        moves = np.linspace(-down, up, points)
        total += float(max(0.0, -(value * moves).min()))
    return total
