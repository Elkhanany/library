"""Count every trial, then test what is left.

A backtest's p-value assumes it was the only test run. Research runs many.
The registry records every backtest you run, so that the number of trials
and the spread of their Sharpe ratios are known when the time comes to
judge the best one.
"""

from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

EULER_GAMMA = 0.5772156649015329


class Registry:
    """An append-only log of backtests, one JSON line per trial.

    Each trial has an id made of its hypothesis, its parameters and its
    sample. Logging the same trial again changes nothing, so a notebook can
    be rerun without counting its trials twice, and nothing is ever deleted.
    """

    def __init__(self, path="research/trials.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, hypothesis: str, params: dict, returns: pd.Series, periods: int,
            note: str = "") -> dict:
        """Record one trial: its hypothesis, parameters, sample and per-period statistics.

        `periods` is the number of returns per year: 12 for monthly, 52 for
        weekly, 252 for daily. Kurtosis is Pearson's, for which a normal
        distribution has 3, as the probabilistic Sharpe ratio expects.
        """
        r = returns.dropna()
        start, end = str(r.index[0].date()), str(r.index[-1].date())
        trial_id = f"{hypothesis}|{json.dumps(params, sort_keys=True)}|{start}|{end}"
        old = self.table()
        if not old.empty and trial_id in set(old["id"]):
            return old[old["id"] == trial_id].iloc[0].to_dict()
        sharpe = float(r.mean() / r.std(ddof=1))
        entry = {
            "id": trial_id, "time": pd.Timestamp.now().isoformat(timespec="seconds"),
            "hypothesis": hypothesis, "params": params, "start": start, "end": end,
            "periods": int(periods), "n": int(len(r)),
            "mean": float(r.mean()), "sd": float(r.std(ddof=1)), "sharpe": sharpe,
            "annual_sharpe": sharpe * float(np.sqrt(periods)),
            "skew": float(st.skew(r)), "kurtosis": float(st.kurtosis(r, fisher=False)),
            "note": note,
        }
        with open(self.path, "a") as f:
            f.write(json.dumps(entry) + "\n")
        return entry

    def table(self, hypothesis: str | None = None) -> pd.DataFrame:
        """Every trial logged, or only those of one hypothesis."""
        if not self.path.exists():
            return pd.DataFrame()
        t = pd.read_json(self.path, lines=True)
        return t if hypothesis is None else t[t["hypothesis"] == hypothesis].reset_index(drop=True)

    def count(self, hypothesis: str | None = None) -> int:
        return len(self.table(hypothesis))


def expected_max_sharpe(n_trials: int, sharpe_variance: float) -> float:
    """Expected best Sharpe ratio among n trials with no skill (per period).

    Bailey and López de Prado (2014): sqrt(V) * ((1 - g) * Z^-1(1 - 1/N) + g * Z^-1(1 - 1/(N e))),
    where g is the Euler–Mascheroni constant.
    """
    if n_trials < 2:
        return 0.0
    z = st.norm.ppf
    return float(np.sqrt(sharpe_variance) * ((1 - EULER_GAMMA) * z(1 - 1 / n_trials)
                                             + EULER_GAMMA * z(1 - 1 / (n_trials * np.e))))


def probabilistic_sharpe(sharpe: float, n_obs: int, skew: float, kurtosis: float,
                         benchmark: float = 0.0) -> float:
    """Probability that the true per-period Sharpe exceeds `benchmark`, given skew and fat tails."""
    denom = np.sqrt(1 - skew * sharpe + (kurtosis - 1) / 4 * sharpe ** 2)
    return float(st.norm.cdf((sharpe - benchmark) * np.sqrt(n_obs - 1) / denom))


def deflated_sharpe(sharpe: float, n_obs: int, skew: float, kurtosis: float,
                    n_trials: int, sharpe_variance: float) -> float:
    """The probabilistic Sharpe ratio against the best Sharpe that luck alone produces.

    All Sharpe ratios are per period, not annualized. `sharpe_variance` is
    the variance of the Sharpe ratios across all the trials you ran.
    """
    return probabilistic_sharpe(sharpe, n_obs, skew, kurtosis,
                                expected_max_sharpe(n_trials, sharpe_variance))


def pbo(returns: pd.DataFrame, n_blocks: int = 16) -> dict:
    """Probability of backtest overfitting, by combinatorially symmetric cross-validation.

    `returns` has one column per strategy variant. Rows are cut into
    `n_blocks` blocks. For every way of choosing half the blocks as the
    in-sample set, the best in-sample variant is ranked out of sample. PBO is
    the share of splits in which that variant ranks in the bottom half.
    Bailey, Borwein, López de Prado and Zhu (2017).
    """
    m = returns.dropna().to_numpy()
    blocks = np.array_split(np.arange(len(m)), n_blocks)
    n_var = m.shape[1]
    logits = []
    for chosen in combinations(range(n_blocks), n_blocks // 2):
        ins = np.concatenate([blocks[i] for i in chosen])
        oos = np.concatenate([blocks[i] for i in range(n_blocks) if i not in chosen])
        sr_in = m[ins].mean(0) / m[ins].std(0, ddof=1)
        sr_out = m[oos].mean(0) / m[oos].std(0, ddof=1)
        best = int(np.argmax(sr_in))
        rank = (sr_out < sr_out[best]).sum() + 1          # 1 = worst, n_var = best
        w = rank / (n_var + 1)
        logits.append(np.log(w / (1 - w)))
    logits = np.array(logits)
    return {"pbo": float((logits <= 0).mean()), "splits": len(logits), "median_logit": float(np.median(logits))}


def spa_test(returns: pd.DataFrame, benchmark: pd.Series | None = None,
             reps: int = 2000, seed: int | None = 0) -> dict:
    """Hansen's test of superior predictive ability, from arch.

    Null hypothesis: no variant beats the benchmark. `returns` has one column
    per variant; the benchmark defaults to zero (cash, if the returns are
    excess returns). arch works with losses, so returns are negated.
    """
    from arch.bootstrap import SPA

    bench = benchmark if benchmark is not None else pd.Series(0.0, index=returns.index)
    df = returns.join(bench.rename("_bench"), how="inner").dropna()
    spa = SPA(-df["_bench"], -df.drop(columns="_bench"), reps=reps, seed=seed)
    spa.compute()
    return {k: float(v) for k, v in spa.pvalues.items()}


def stepm_test(returns: pd.DataFrame, benchmark: pd.Series | None = None,
               reps: int = 2000, seed: int | None = 0) -> list:
    """Romano–Wolf stepwise test from arch: which variants beat the benchmark, controlling for the search."""
    from arch.bootstrap import StepM

    bench = benchmark if benchmark is not None else pd.Series(0.0, index=returns.index)
    df = returns.join(bench.rename("_bench"), how="inner").dropna()
    sm = StepM(-df["_bench"], -df.drop(columns="_bench"), reps=reps, seed=seed)
    sm.compute()
    return list(sm.superior_models)
