# Session 12: The trial registry and multiple testing

In this session, you count your trials. A backtest's p-value assumes it was the only test run, but research runs many: lookbacks, windows, universes, filters. You build a registry that logs every backtest, then use what it records to judge the best result honestly. You apply three tools to Candidate B's lookbacks and to the moving-average rules from Session 11: Hansen's test for superior predictive ability, the deflated Sharpe ratio, and the probability of backtest overfitting. Last, you log every trial the workshop has run so far, and see how the count changes the verdict.

The question for the account: *after counting every variant tried, is any edge left, and can you tell which variant has it?*

## Objectives

- Log every backtest to an append-only registry, with the statistics later tests need, and log each trial only once.
- Test whether any of several variants beats a benchmark, allowing for the search, with arch's SPA and StepM tests.
- Compute the deflated Sharpe ratio of the variant a search chose, and the probabilistic Sharpe ratio of a variant fixed in advance.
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

Create `edgelab/registry.py`. A registry is an append-only file with one line per backtest. It records the hypothesis, the parameters, the sample, the number of returns per year, and the per-period statistics the tests need: mean, standard deviation, Sharpe ratio, skew and kurtosis.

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

    def log(self, hypothesis, params, returns, periods, note=""):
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

    def table(self, hypothesis=None):
        if not self.path.exists():
            return pd.DataFrame()
        t = pd.read_json(self.path, lines=True)
        return t if hypothesis is None else t[t["hypothesis"] == hypothesis].reset_index(drop=True)

    def count(self, hypothesis=None):
        return len(self.table(hypothesis))
```

Append-only is the point. A registry you can edit is a registry you can edit after seeing results. Each trial's id joins its hypothesis, its parameters and its sample, so logging the same trial twice adds nothing. That lets you rerun a notebook without counting its trials twice, and without ever deleting the file. In your own project, log every backtest from now on, including the ones that disappoint you. Commit the file with your code.

`periods` is the number of returns per year: 12 for monthly, 52 for weekly, 252 for daily. Sharpe ratios of different frequencies can be compared only once annualized, so the registry stores both. Kurtosis here is Pearson's, for which a normal distribution has 3. The argument `fisher=False` asks SciPy for it. pandas' `.kurt()` reports excess kurtosis instead, for which a normal distribution has 0. The formulas below expect Pearson's, so add 3 to a pandas value, as Session 14 does.

The registry keeps summary statistics, not the returns themselves. The SPA, StepM and PBO tests below need the return series, so this notebook passes them from memory. Exercise 1 saves them.

To log Candidate B's lookbacks from 1 to 12 months, run Step 1. The output is similar to the following:

```
                params    n  sharpe    skew  kurtosis  annual_sharpe
0   {'lookback': '1m'}  119  0.0966  0.8299    6.3563         0.3347
1   {'lookback': '2m'}  119  0.1447  0.8163    7.4567         0.5012
2   {'lookback': '3m'}  119  0.1294  0.8339    6.6481         0.4481
3   {'lookback': '6m'}  119  0.1576  0.0383    3.7783         0.5459
4   {'lookback': '9m'}  119  0.0939 -0.2573    3.8757         0.3252
5  {'lookback': '12m'}  119  0.0450 -0.1644    3.5598         0.1560
Trend trials logged: 6  months each: 119
```

Candidate B, the 12-month lookback, was chosen in Session 8 from the published literature, before any of these were run. It has the lowest Sharpe ratio of the six. The 6-month lookback has the highest, 0.55. The temptation now is to switch to 6 months. The rest of this session shows why that switch would mostly be fitting noise.

## Test whether any variant beats its benchmark

Each variant's return is already in excess of cash, so against cash the benchmark is zero. Add wrappers for arch's two tests to `edgelab/registry.py`. arch works with losses, where lower is better, so the wrappers negate returns:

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
SPA p-values against cash: {'lower': 0.022, 'consistent': 0.022, 'upper': 0.022}
StepM, variants that beat cash: ['2m', '6m']
SPA p-values against the passive twin: {'lower': 0.6408, 'consistent': 0.939, 'upper': 0.946}
```

arch reports three SPA p-values. They differ in how they treat variants that look worse than the benchmark. The **upper** p-value assumes every variant could be as good as the benchmark, which is White's older Reality Check: conservative. The **lower** p-value ignores every variant that did worse: liberal. The **consistent** p-value drops only the variants that did clearly worse, and it is the one Hansen recommends you report.

Against cash, all three are 0.022. Even allowing for the search over six lookbacks, it is unlikely that none of them beats cash. StepM names the 2-month and 6-month variants.

Cash is not the only benchmark, though. The trend sleeve is net long on average, so it collects part of the return of simply holding its five ETFs. The third line tests the six lookbacks against the **passive twin** from Session 8: the same ETFs with the same volatility scaling, always long. Against it, the consistent p-value is 0.939. Over this decade, no lookback beat holding the twin, even after allowing for the search. Session 13 makes the twin Candidate B's benchmark.

The next two tests ask about a single variant.

## Deflate the chosen Sharpe ratio

The **probabilistic Sharpe ratio** (PSR) is the probability that the true Sharpe ratio exceeds a benchmark, given the estimate, the number of observations, and the skew and kurtosis of returns. With a per-period Sharpe ratio SR, n observations, skew γ₃ and kurtosis γ₄:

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

All Sharpe ratios here are per period, monthly for Candidate B, not annualized.

Which of the two applies depends on how the variant was chosen. The deflated Sharpe ratio corrects the **maximum** of a search, because a maximum is biased upward. So apply it to the variant a search would choose: the one with the best backtest. A variant fixed before any of the trials ran was not chosen by them, so its estimate is not a maximum. Its PSR, against a benchmark of zero, is the right measure, provided it really was fixed first.

Run Step 3. The output is similar to the following:

```
variant with the best Sharpe       6m
trials                              6
variance of trial Sharpes      0.0017
dtype: object
                       per-period Sharpe  probabilistic Sharpe ratio  expected best from luck  deflated Sharpe ratio
6m, best of six                   0.1576                      0.9556                   0.0536                 0.8694
12m, fixed in advance             0.0450                      0.6869                      NaN                    NaN
```

The 6-month lookback has the best Sharpe ratio, 0.16 a month. On its own, its PSR is 0.96. But it is the best of six, and the best of six variants with this much spread would show a Sharpe ratio of 0.054 a month from luck alone. Measured against that, the deflated Sharpe ratio is 0.87. Bailey and López de Prado treat 0.95 as the threshold, the analog of a 5% significance level. So the best lookback falls short once the search is counted.

Candidate B's 12-month lookback was fixed from the published literature before these trials ran, so it needs no deflation. Its PSR is 0.69: a 69% probability that its true Sharpe ratio is above zero, on the design window alone. Session 13 adds data from before 2015.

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

The moving-average sweep teaches the benchmark lesson again, more sharply. Against cash, the SPA p-value is 0.013, apparently significant. But a rule that holds SPY most of the time beats cash because SPY beats cash. The right question is whether a timing rule beats holding SPY. Against that benchmark the p-value is 0.9965: none of the 20 rules did. Choosing the benchmark is part of stating the hypothesis, and it belongs in your journal before the test runs.

## Count every trial the workshop has run

The six lookbacks are not the only trials behind Candidate B. Every strategy the workshop has backtested is a draw from the same researchers' search, and the deflated Sharpe ratio asks for all of them. Step 5 logs the ones with return series: the 20 moving-average rules, Candidate A's top quintile from Session 7, and Candidate C's sector reversal from Session 8. Candidate D, the pair from Session 9, failed its cointegration test before any backtest, so it has no returns to log. It still counts as an idea tried. Because their frequencies differ, Step 5 measures the spread of the trials' annualized Sharpe ratios, then converts it to monthly units for the 6-month lookback. The output is similar to the following:

```
                    trials  best_annual_Sharpe
hypothesis
trend                    6              0.5459
SPY timing              20              0.9116
A: quality tilt          1              0.8397
C: sector reversal       1             -0.0991
                             expected best from luck (annual)  deflated Sharpe ratio of 6m
trend lookbacks only, N = 6                            0.1856                       0.8694
every trial logged, N = 28                             0.4241                       0.6479
```

With 28 trials logged, the best that luck alone would produce rises from an annual Sharpe ratio of 0.19 to 0.42, and the 6-month lookback's deflated Sharpe ratio falls from 0.87 to 0.65. The more you search, the higher the bar for whatever you find. That is why the registry must hold every trial, and why the count belongs to the whole project, not to one notebook.

This count mixes unlike strategies, so its spread is wider than a single family's, and the bar it sets is a rough one. The direction is not in doubt: each trial you forget to log makes your best result look better than it is.

## Exercises

1. Extend `log` to save each trial's returns as a CSV file beside the registry, named by a hash of its id. Then rerun Step 2's SPA test from the saved files instead of from memory.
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
- SPA's p-value of 0.022 says some trend lookback beats cash after the search. StepM names the 2-month and 6-month lookbacks. Against the passive twin, the p-value is 0.939: no lookback beat it.
- The best lookback, 6 months, has a deflated Sharpe ratio of 0.87 against six trials, and 0.65 against all 28 the workshop has logged. Both fall short of 0.95.
- Candidate B's 12-month lookback was fixed in advance, so it needs no deflation. Its probabilistic Sharpe ratio on 2016 to 2025 is 0.69.
- PBO of 0.75 says choosing the best lookback in sample is mostly fitting noise. Candidate B keeps the lookback it was given before the test.
- Against cash, 20 moving-average rules looked significant (p = 0.013). Against holding SPY they were not (p = 0.9965).

## Next session

In Session 13, you test Candidates A and B on data they were not designed on: 2007 to 2014 for B, and six decades of French data for A. You run walk-forward and combinatorial purged cross-validation, update each candidate's Sharpe ratio with a Bayesian prior, and apply a decision rule written down before any of it runs.
