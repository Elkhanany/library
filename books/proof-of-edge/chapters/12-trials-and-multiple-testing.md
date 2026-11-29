# Session 12: The trial registry and multiple testing

In this session, you count your trials. A backtest's p-value assumes it was the only test run, but research runs many: lookbacks, windows, universes, filters. You build a registry that logs every backtest, then use what it records to judge the best result honestly. You apply three tools to Candidate B's lookbacks and to the moving-average rules from Session 11: Hansen's test for superior predictive ability, the deflated Sharpe ratio, and the probability of backtest overfitting.

The question for the account: *after counting every variant tried, is any edge left, and can you tell which variant has it?*

## Objectives

- Log every backtest to an append-only registry, with the statistics later tests need.
- Test whether any of several variants beats a benchmark, allowing for the search, with arch's SPA and StepM tests.
- Compute the deflated Sharpe ratio from the number of trials and the spread of their results.
- Estimate the probability of backtest overfitting by combinatorially symmetric cross-validation.
- Choose the right benchmark for a test, and see how the wrong one manufactures significance.

## Before you begin

- Complete Session 11.
- Allow about 2 to 3 hours. This session has more statistics than most. It works well in two sittings: the registry and the SPA test first, then the deflated Sharpe ratio and PBO.
- You create `edgelab/registry.py`.
- The notebook is `notebooks/s12_trials.py`.

## Why the best backtest lies

Session 4 showed that the best of 200 strategies with no edge has a 5-year Sharpe ratio of about 1.25. The same arithmetic applies to every search you run. If you try six lookbacks and keep the best, its Sharpe ratio is the maximum of six noisy estimates, and a maximum is biased upward. The bias grows with the number of trials and with how much their results vary.

Three questions follow, and each has its own tool:

- **Does any variant beat the benchmark at all, once the search is allowed for?** Hansen's test of superior predictive ability (SPA, 2005) answers this. It bootstraps all the variants together, so their correlation is respected. The Romano–Wolf stepdown (StepM) goes further, and names which variants beat the benchmark.
- **Is the chosen variant's Sharpe ratio more than luck would produce from this many trials?** The deflated Sharpe ratio of David Bailey and Marcos López de Prado (2014) answers this.
- **Does choosing the in-sample best help out of sample?** The probability of backtest overfitting (PBO) of Bailey, Jonathan Borwein, López de Prado and Qiji Jim Zhu (2017) answers this.

All three need the same input: every trial you ran, not only the one you kept. That is what the registry is for.

## Write the registry

Create `edgelab/registry.py`. A registry is an append-only file with one line per backtest. It records the hypothesis, the parameters, and the per-period statistics the tests need: mean, standard deviation, Sharpe ratio, skew and kurtosis.

```python
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as st

EULER_GAMMA = 0.5772156649015329


class Registry:
    def __init__(self, path="research/trials.jsonl"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def log(self, hypothesis, params, returns, note=""):
        r = returns.dropna()
        entry = {
            "time": pd.Timestamp.now().isoformat(timespec="seconds"),
            "hypothesis": hypothesis, "params": params, "n": int(len(r)),
            "mean": float(r.mean()), "sd": float(r.std(ddof=1)),
            "sharpe": float(r.mean() / r.std(ddof=1)),
            "skew": float(st.skew(r)), "kurtosis": float(st.kurtosis(r, fisher=False)),
            "note": note,
        }
        with open(self.path, "a") as f:
            f.write(json.dumps(entry) + "\n")
        return entry

    def table(self):
        if not self.path.exists():
            return pd.DataFrame()
        return pd.read_json(self.path, lines=True)

    def count(self, hypothesis=None):
        t = self.table()
        if t.empty:
            return 0
        return int(len(t) if hypothesis is None else (t["hypothesis"] == hypothesis).sum())
```

Append-only is the point. A registry you can edit is a registry you can edit after seeing results. In your own project, log every backtest from now on, including the ones that disappoint you. Commit the file with your code.

To log Candidate B's lookbacks from 1 to 12 months, run Step 1. The output is similar to the following:

```
                params    n  sharpe    skew  kurtosis  annual Sharpe
0   {'lookback': '1m'}  119  0.0966  0.8299    6.3563         0.3347
1   {'lookback': '2m'}  119  0.1447  0.8163    7.4567         0.5012
2   {'lookback': '3m'}  119  0.1294  0.8339    6.6481         0.4481
3   {'lookback': '6m'}  119  0.1576  0.0383    3.7783         0.5459
4   {'lookback': '9m'}  119  0.0939 -0.2573    3.8757         0.3252
5  {'lookback': '12m'}  119  0.0450 -0.1644    3.5598         0.1560
Trials logged: 6  months each: 119
```

Candidate B, the 12-month lookback, was chosen in Session 8 from the published literature, before any of these were run. It has the lowest Sharpe ratio of the six. The 6-month lookback has the highest, 0.55. The temptation now is to switch to 6 months. The rest of this session shows why that switch would mostly be fitting noise.

## Test whether any variant beats cash

Each variant's return is already in excess of cash, so the benchmark is zero. Add wrappers for arch's two tests to `edgelab/registry.py`. arch works with losses, where lower is better, so the wrappers negate returns:

```python
def spa_test(returns, benchmark=None, reps=2000, seed=0):
    from arch.bootstrap import SPA

    bench = benchmark if benchmark is not None else pd.Series(0.0, index=returns.index)
    df = returns.join(bench.rename("_bench"), how="inner").dropna()
    spa = SPA(-df["_bench"], -df.drop(columns="_bench"), reps=reps, seed=seed)
    spa.compute()
    return {k: float(v) for k, v in spa.pvalues.items()}


def stepm_test(returns, benchmark=None, reps=2000, seed=0):
    from arch.bootstrap import StepM

    bench = benchmark if benchmark is not None else pd.Series(0.0, index=returns.index)
    df = returns.join(bench.rename("_bench"), how="inner").dropna()
    sm = StepM(-df["_bench"], -df.drop(columns="_bench"), reps=reps, seed=seed)
    sm.compute()
    return list(sm.superior_models)
```

Run Step 2. The output is similar to the following:

```
SPA p-values: {'lower': 0.022, 'consistent': 0.022, 'upper': 0.022}
StepM, variants that beat cash: ['2m', '6m']
```

The SPA p-value is 0.022. Even allowing for the search over six lookbacks, it is unlikely that none of them beats cash. StepM names the 2-month and 6-month variants. So the family of trend rules shows evidence of an edge over this decade. The next two tests ask about the variant you actually chose.

## Deflate the chosen Sharpe ratio

The **probabilistic Sharpe ratio** is the probability that the true Sharpe ratio exceeds a benchmark, given the estimate, the number of observations, and the skew and kurtosis of returns. With a per-period Sharpe ratio SR, n observations, skew γ₃ and kurtosis γ₄:

PSR = Φ[(SR − SR*) √(n − 1) / √(1 − γ₃·SR + (γ₄ − 1)/4 · SR²)]

The **deflated Sharpe ratio** sets the benchmark SR* to the best Sharpe ratio that luck alone would produce from N trials whose Sharpe ratios have variance V:

SR* = √V · [(1 − γ)·Φ⁻¹(1 − 1/N) + γ·Φ⁻¹(1 − 1/(N·e))]

where γ ≈ 0.5772 is the Euler–Mascheroni constant. Add the three functions to `edgelab/registry.py`:

```python
def expected_max_sharpe(n_trials, sharpe_variance):
    if n_trials < 2:
        return 0.0
    z = st.norm.ppf
    return float(np.sqrt(sharpe_variance) * ((1 - EULER_GAMMA) * z(1 - 1 / n_trials)
                                             + EULER_GAMMA * z(1 - 1 / (n_trials * np.e))))


def probabilistic_sharpe(sharpe, n_obs, skew, kurtosis, benchmark=0.0):
    denom = np.sqrt(1 - skew * sharpe + (kurtosis - 1) / 4 * sharpe ** 2)
    return float(st.norm.cdf((sharpe - benchmark) * np.sqrt(n_obs - 1) / denom))


def deflated_sharpe(sharpe, n_obs, skew, kurtosis, n_trials, sharpe_variance):
    return probabilistic_sharpe(sharpe, n_obs, skew, kurtosis,
                                expected_max_sharpe(n_trials, sharpe_variance))
```

All Sharpe ratios here are per period, monthly for Candidate B, not annualized. Run Step 3. The output is similar to the following:

```
per-period Sharpe             0.0450
months                      119.0000
trials                        6.0000
variance of trial Sharpes     0.0017
dtype: float64
expected best Sharpe from luck (per month)   0.0536
probabilistic Sharpe ratio                   0.6869
deflated Sharpe ratio                        0.4632
```

On its own, the 12-month variant has a 69% probability of a true Sharpe ratio above zero. Against the best that six trials with this much spread would produce by luck, the probability falls to 46%. Bailey and López de Prado treat a deflated Sharpe ratio of 0.95 as the threshold, the analog of a 5% significance level. Candidate B is far from that on the design window alone. Session 13 adds data from before 2015.

## Measure the probability of overfitting

PBO asks whether picking the in-sample winner helps out of sample. Cut the data into S blocks. For every way of choosing half the blocks as the in-sample set, find the best variant in sample, then rank it out of sample. If the winner usually ranks in the bottom half out of sample, choosing it is overfitting. PBO is the share of splits where that happens. Add it to `edgelab/registry.py`:

```python
def pbo(returns, n_blocks=16):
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
        rank = (sr_out < sr_out[best]).sum() + 1
        w = rank / (n_var + 1)
        logits.append(np.log(w / (1 - w)))
    logits = np.array(logits)
    return {"pbo": float((logits <= 0).mean()), "splits": len(logits), "median_logit": float(np.median(logits))}
```

With 10 blocks there are 252 ways to choose 5; with 16 blocks there are 12,870. To run the tests, run:

```bash
pytest tests/test_registry.py
```

The tests check PBO on two cases with known answers. For 20 variants of pure noise, PBO is near 0.5. When one variant has a real drift, PBO is below 0.1. The SPA tests check the same two cases.

Now run Step 4. It computes PBO for Candidate B's lookbacks, then for 20 moving-average rules on SPY: fast windows from 10 to 50 days and slow windows from 100 to 250. The output is similar to the following:

```
Trend variants: {'pbo': 0.753968253968254, 'splits': 252, 'median_logit': -0.9162907318741551}
Moving-average sweep: best 10/100 0.912  median 0.654
Moving-average sweep: {'pbo': 0.6774669774669775, 'splits': 12870, 'median_logit': -0.6931471805599454}
SPA p-values against cash: {'lower': 0.013, 'consistent': 0.013, 'upper': 0.013}
SPA p-values against holding SPY: {'lower': 0.741, 'consistent': 0.9965, 'upper': 0.9965}
```

The PBO for the trend lookbacks is 0.75. In three splits out of four, the lookback that looked best in sample ranked in the bottom half out of sample. The family has an edge, by SPA. Choosing a member of the family by its backtest does not find that edge. It finds noise. Switching Candidate B from 12 months to 6 months would be overfitting.

The moving-average sweep teaches a different lesson: about the benchmark. Against cash, the SPA p-value is 0.013, apparently significant. But a rule that holds SPY most of the time beats cash because SPY beats cash. The right question is whether a timing rule beats holding SPY. Against that benchmark the p-value is 0.9965: none of the 20 rules did. Choosing the benchmark is part of stating the hypothesis, and it belongs in your journal before the test runs.

## Exercises

1. Add the 20 moving-average rules from Session 11's exercise to your registry. How does the deflated Sharpe ratio of the best one change as the trial count rises?
2. arch also provides `MCS`, the model confidence set. Read its documentation and run it on the six trend variants with losses equal to negative returns. Which variants does the set keep?
3. Rerun Step 4's PBO with 6 and with 16 blocks. Is the estimate stable?
4. Write down, before running it, the result you expect for a lookback of 18 months. Then log and run it. Was your prediction closer than the registry's average?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 12: trial registry, SPA, deflated Sharpe and PBO"
```

## Check your understanding

1. SPA says some trend variant beats cash, and PBO says choosing the best variant is overfitting. Can both be true?

    <details><summary>Answer</summary>

    Yes. SPA is about the family: at least one variant has an edge. PBO is about selection within the family: the in-sample ranking does not predict the out-of-sample ranking. Together they suggest holding the family's idea without tuning its parameter.

    </details>

1. What two numbers from the registry does the deflated Sharpe ratio need, beyond the chosen strategy's own statistics?

    <details><summary>Answer</summary>

    The number of trials, N, and the variance of the trials' Sharpe ratios, V. Both raise the luck benchmark as they grow.

    </details>

1. Why was the moving-average sweep significant against cash and not against SPY?

    <details><summary>Answer</summary>

    The rules are long SPY most of the time, so they inherit SPY's premium over cash. That premium is real but is not an edge of the timing rule. Against holding SPY, the timing adds nothing.

    </details>

## Summary

- The registry logs every backtest. The trial count and the spread of results feed every later test.
- SPA's p-value of 0.022 says some trend lookback beats cash after the search. StepM names the 2-month and 6-month lookbacks.
- Candidate B's 12-month lookback has a deflated Sharpe ratio of 0.46 on 2016 to 2025, well below the usual 0.95.
- PBO of 0.75 says choosing the best lookback in sample is mostly fitting noise. Candidate B keeps the lookback it was given before the test.
- Against cash, 20 moving-average rules looked significant (p = 0.013). Against holding SPY they were not (p = 0.9965).

## Next session

In Session 13, you test Candidates A and B on data they were not designed on: 2007 to 2014 for B, and six decades of French data for A. You run walk-forward and combinatorial purged cross-validation, update each candidate's Sharpe ratio with a Bayesian prior, and apply a decision rule written down before any of it runs.
