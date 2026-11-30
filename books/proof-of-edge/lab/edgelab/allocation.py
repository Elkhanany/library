"""Allocation: how much of each holding, by mean–variance, Black–Litterman, risk parity and HRP.

skfolio provides the optimizers, PyPortfolioOpt the Black–Litterman update
and cvxpy the cross-check. This module adds what they do not give you
directly: Euler risk contributions in a table, a cvxpy tangency portfolio to
check skfolio against, bootstrap resampling of the weights, and one function
that runs any skfolio optimizer walk-forward and returns its out-of-sample
returns as a pandas Series.

Every input is a table of excess returns, one column per holding, so cash is
the asset with zero excess return.
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def risk_contributions(weights: pd.Series, cov: pd.DataFrame) -> pd.Series:
    """Euler risk contributions: each holding's share of the portfolio's volatility.

    The contribution of holding i is w_i × (Σw)_i / σ_p, where σ_p = √(wᵀΣw).
    The contributions sum to σ_p exactly, because volatility is homogeneous of
    degree one in the weights.
    """
    w = weights.reindex(cov.index).fillna(0.0)
    sigma = float(np.sqrt(w @ cov @ w))
    return w * (cov @ w) / sigma


def methods() -> dict:
    """Fresh skfolio optimizers, long-only and fully invested, keyed by name."""
    from skfolio.optimization import (EqualWeighted, HierarchicalRiskParity, InverseVolatility,
                                      MeanRisk, ObjectiveFunction, RiskBudgeting)

    return {
        "max Sharpe": MeanRisk(objective_function=ObjectiveFunction.MAXIMIZE_RATIO),
        "min variance": MeanRisk(),
        "risk parity": RiskBudgeting(),
        "HRP": HierarchicalRiskParity(),
        "equal weight": EqualWeighted(),
        "inverse volatility": InverseVolatility(),
    }


def fit_weights(returns: pd.DataFrame, models: dict) -> pd.DataFrame:
    """Fit each optimizer on the whole table and return its weights, one row per method."""
    return pd.DataFrame({name: pd.Series(m.fit(returns).weights_, index=returns.columns)
                         for name, m in models.items()}).T


def tangency(mu: pd.Series, cov: pd.DataFrame, long_only: bool = True) -> pd.Series:
    """The maximum-Sharpe portfolio, solved directly with cvxpy.

    Minimizing wᵀΣw subject to μᵀw = 1 gives the tangency direction. Scaling
    it to sum to 1 gives the fully invested weights. This is the textbook
    construction, used here to check skfolio's MeanRisk.
    """
    import cvxpy as cp

    w = cp.Variable(len(mu))
    cons = [mu.to_numpy() @ w == 1] + ([w >= 0] if long_only else [])
    cp.Problem(cp.Minimize(cp.quad_form(w, cov.to_numpy())), cons).solve(solver=cp.CLARABEL)
    x = np.asarray(w.value).ravel()
    return pd.Series(x / x.sum(), index=mu.index)


def resampled_weights(returns: pd.DataFrame, n: int = 500, seed: int = 0) -> pd.DataFrame:
    """Tangency weights refitted on n bootstrap resamples of the months.

    Michaud (1998) uses resampling to show how far mean–variance weights move
    when the inputs move by no more than their sampling error.
    """
    rng = np.random.default_rng(seed)
    rows = []
    for _ in range(n):
        sample = returns.iloc[rng.integers(0, len(returns), len(returns))]
        rows.append(tangency(sample.mean(), sample.cov()))
    return pd.DataFrame(rows).reset_index(drop=True)


def black_litterman(cov: pd.DataFrame, market_weights: pd.Series, risk_aversion: float,
                    P: np.ndarray, Q: np.ndarray, omega: np.ndarray,
                    tau: float = 0.05) -> tuple[pd.Series, pd.DataFrame]:
    """Black–Litterman expected returns and covariance, through PyPortfolioOpt.

    The prior is the equilibrium π = δΣw: the returns at which an investor
    with risk aversion δ would hold `market_weights`. Each row of P picks a
    view, Q holds its expected return and omega its variance. A small omega
    is a confident view.
    """
    from pypfopt import BlackLittermanModel

    pi = risk_aversion * cov @ market_weights.reindex(cov.index).fillna(0.0)
    bl = BlackLittermanModel(cov, pi=pi, P=P, Q=Q, omega=omega, tau=tau)
    return bl.bl_returns(), bl.bl_cov()


def walk_forward_returns(model, returns: pd.DataFrame, train: int = 36,
                         test: int = 12) -> pd.Series:
    """Out-of-sample returns of a skfolio optimizer, refitted every `test` periods.

    Each fit uses only the `train` periods before its test window, so no
    weight is chosen with knowledge of the returns it earns.
    """
    from skfolio.model_selection import WalkForward, cross_val_predict

    cv = WalkForward(test_size=test, train_size=train, reduce_test=True)
    pred = cross_val_predict(model, returns, cv=cv)
    return pd.Series(np.asarray(pred.returns), index=pd.DatetimeIndex(pred.observations))
