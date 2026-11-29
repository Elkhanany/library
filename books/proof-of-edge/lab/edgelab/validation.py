"""Out-of-sample discipline: walk-forward selection, purged cross-validation and Bayesian updating.

In-sample results choose; out-of-sample results judge. Every function here
keeps the choosing and the judging on different data.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats as st


def walk_forward(variants: pd.DataFrame, train_size: int, test_size: int,
                 periods: int = 12) -> tuple[pd.Series, pd.Series]:
    """Choose the best variant on each training window, then hold it on the next test window.

    `variants` has one column of returns per parameter setting. The splits
    come from skfolio's WalkForward. Returns the stitched out-of-sample
    returns and the variant chosen for each test window.
    """
    from skfolio.model_selection import WalkForward

    data = variants.dropna()
    oos, chosen = [], {}
    for train, test in WalkForward(train_size=train_size, test_size=test_size).split(data.to_numpy()):
        t = data.iloc[train]
        best = (t.mean() / t.std(ddof=1)).idxmax()
        piece = data.iloc[test][best]
        oos.append(piece)
        chosen[piece.index[0]] = best
    return pd.concat(oos).rename("walk-forward"), pd.Series(chosen, name="chosen")


def cpcv_sharpes(variants: pd.DataFrame, n_folds: int = 6, n_test_folds: int = 2,
                 purge: int = 1, embargo: int = 1, periods: int = 12) -> pd.Series:
    """Out-of-sample Sharpe of the in-sample winner, across combinatorial purged splits.

    skfolio's CombinatorialPurgedCV makes every split of `n_folds` blocks
    into training and test sets, and removes `purge` observations next to
    each test block and `embargo` after it, so overlapping information cannot
    leak from test into training. Returns one annualized Sharpe ratio per split.
    """
    from skfolio.model_selection import CombinatorialPurgedCV

    data = variants.dropna()
    out = []
    cv = CombinatorialPurgedCV(n_folds=n_folds, n_test_folds=n_test_folds,
                               purged_size=purge, embargo_size=embargo)
    for train, tests in cv.split(data.to_numpy()):
        t = data.iloc[train]
        best = (t.mean() / t.std(ddof=1)).idxmax()
        test = data.iloc[np.concatenate(tests)][best]
        out.append(test.mean() / test.std(ddof=1) * np.sqrt(periods))
    return pd.Series(out, name="out-of-sample Sharpe")


def sharpe_posterior(sharpe: float, se: float, prior_mean: float = 0.0,
                     prior_sd: float = 0.5) -> dict:
    """Combine an estimated Sharpe ratio with a normal prior on the true one.

    With a normal prior and a normal likelihood, the posterior is normal. Its
    mean pulls the estimate toward the prior in proportion to how noisy the
    estimate is: weight = prior_var / (prior_var + se^2).
    """
    w = prior_sd ** 2 / (prior_sd ** 2 + se ** 2)
    mean = prior_mean + w * (sharpe - prior_mean)
    sd = float(np.sqrt(w) * se)
    return {"posterior mean": float(mean), "posterior sd": sd, "weight on data": float(w),
            "P(true Sharpe > 0)": float(1 - st.norm.cdf(0, mean, sd))}


def win_rate_posterior(wins: int, losses: int, a: float = 1.0, b: float = 1.0) -> dict:
    """Beta-binomial posterior for a win rate, starting from a Beta(a, b) prior."""
    post = st.beta(a + wins, b + losses)
    low, high = post.ppf([0.025, 0.975])
    return {"posterior mean": float(post.mean()), "ci_low": float(low), "ci_high": float(high)}
