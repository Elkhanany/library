# Session 13: Out-of-sample tests, purged cross-validation and the verdicts

In this session, the two remaining candidates face the test the whole module has built toward. You write the decision rule first. Then you test Candidate B on 2007 to 2014, data the workshop never used to design it. You choose its lookback by walk-forward selection, which never sees its own test period. You run combinatorial purged cross-validation to get many out-of-sample results instead of one. You test Candidate A on six decades of data and on the fund an investor could have bought. Finally, you combine each estimate with a skeptical prior and apply the rule.

The question for the account: *which candidates earn a place on the shortlist, by a rule written before the answer was known?*

## Objectives

- Write a decision rule before running the tests it governs.
- Test a strategy on data from before its design window.
- Run walk-forward selection with skfolio's `WalkForward` splitter.
- Run combinatorial purged cross-validation with skfolio's `CombinatorialPurgedCV`, and read the spread of out-of-sample results.
- Update an estimated Sharpe ratio with a normal prior, and a win rate with a beta prior.
- Decide Candidates A and B.

## Before you begin

- Complete Session 12.
- Allow about 2 to 3 hours.
- You create `edgelab/validation.py`.
- The notebook is `notebooks/s13_validation.py`. It downloads data back to 2005 for the ETFs and to 1963 for the French portfolios.

## Write the rule first

A rule written after the results can always be written to fit them. Write this one in your journal and commit it before you run anything:

> A candidate's edge is the return it adds over what it replaces: over cash for B, and over the market for A. A candidate enters the shortlist only if all three hold:
>
> 1. Its edge is positive on data it was not designed on.
> 2. Its edge is positive with no hindsight in its parameters: walk-forward for B, and for A the fund you could have bought.
> 3. On all the data, the posterior probability that the edge's true Sharpe ratio (or information ratio) is above zero is at least 0.8.

The rule is a judgment, and other thresholds are defensible. What matters is that it exists before the evidence does. Clinical trials call this pre-registration, for the same reason.

## Write the validation module

Create `edgelab/validation.py`. Walk-forward selection uses skfolio's `WalkForward` splitter: train on 36 months, choose the best variant, hold it for the next 12, then move forward 12 months and repeat. Only the held months count.

```python
import numpy as np
import pandas as pd
from scipy import stats as st


def walk_forward(variants, train_size, test_size, periods=12):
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
```

Walk-forward gives one out-of-sample path. **Combinatorial purged cross-validation** (CPCV), from López de Prado, gives many. It cuts the data into blocks and uses every combination of test blocks, training on the rest. It also **purges** observations next to each test block from training, and **embargoes** some after it. That stops information from the test period leaking into training through overlapping returns or slowly changing signals. Add it to `edgelab/validation.py`:

```python
def cpcv_sharpes(variants, n_folds=6, n_test_folds=2, purge=1, embargo=1, periods=12):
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
```

With 6 folds and 2 test folds, there are 15 splits. Each produces an out-of-sample Sharpe ratio for whichever variant won its training set.

Last, add the Bayesian updates. A **prior** says what you believed before the data. For a strategy's true Sharpe ratio, a skeptical prior is a normal distribution centered on zero with a standard deviation of 0.5: most strategies have no edge, and few have a Sharpe ratio above 1. Combined with a normal likelihood, the **posterior** is normal. Its mean pulls the estimate toward the prior, more strongly when the estimate is noisy. Add both updates to `edgelab/validation.py`:

```python
def sharpe_posterior(sharpe, se, prior_mean=0.0, prior_sd=0.5):
    w = prior_sd ** 2 / (prior_sd ** 2 + se ** 2)
    mean = prior_mean + w * (sharpe - prior_mean)
    sd = float(np.sqrt(w) * se)
    return {"posterior mean": float(mean), "posterior sd": sd, "weight on data": float(w),
            "P(true Sharpe > 0)": float(1 - st.norm.cdf(0, mean, sd))}


def win_rate_posterior(wins, losses, a=1.0, b=1.0):
    post = st.beta(a + wins, b + losses)
    low, high = post.ppf([0.025, 0.975])
    return {"posterior mean": float(post.mean()), "ci_low": float(low), "ci_high": float(high)}
```

The weight on the data is prior variance over prior variance plus squared standard error. A Sharpe ratio estimated from 10 years has a standard error of about 1/√10 = 0.32, so with a prior standard deviation of 0.5 the data gets a weight of 0.71. `win_rate_posterior` is the same idea for a win rate, with a beta prior. You use it in Session 33 for live trades.

To test the module, run:

```bash
pytest tests/test_validation.py
```

The tests build four variants, one of which always has a higher mean. Walk-forward must choose it in every window, and every CPCV split must give it a positive Sharpe ratio. The posterior tests check the weight formula and the beta-binomial mean against closed forms.

## Candidate B before 2015

The workshop chose Candidate B's rule in Session 8 using 2015 to 2025. Data from before 2015 played no part. The notebook joins 2005 to 2014 to the original window. Because the commodity ETF, DBC, started in 2006, and the rule needs a year of history, the combined sample starts in March 2007.

Run Step 2. The output is similar to the following:

```
Months: 2007-03-31 to 2025-12-31
        2007-2014 (before)  2016-2025 (design window)
Sharpe              1.0168                     0.1560
months             94.0000                   119.0000
Trend sleeve, September 2008 to February 2009: 0.0718
```

Before 2015, the 12-month rule had a Sharpe ratio of 1.02 over 94 months, against 0.16 over the design window. Much of that came in the 2008 crisis: from September 2008 to February 2009, the sleeve gained 7.18% while stocks fell.

One qualification belongs in the journal. The 12-month lookback comes from Moskowitz, Ooi and Pedersen's 2012 paper, whose data included 2008. So 2007 to 2014 is out of sample for this workshop's choices, but not for the idea's origin. This is common, and the honest response is to say so, not to discard the test.

## Choose the lookback without hindsight

To run walk-forward selection over the six lookbacks from 2007 to 2025, run Step 3. The output is similar to the following:

```
Out-of-sample months: 180  Sharpe: 0.2958
chosen
6m     4
3m     4
2m     4
12m    2
9m     1
Name: count, dtype: int64
Always 12 months, same months: 0.3908
```

Choosing the lookback every year from the past three years gave an out-of-sample Sharpe ratio of 0.30 over 180 months. The choice kept changing, as Session 12's PBO predicted. Holding the 12-month rule throughout did better, at 0.39. Selection added nothing, which supports keeping the lookback fixed.

To get the spread of out-of-sample results, run Step 4. The output is similar to the following:

```
count   15.0000
mean     0.3074
min     -0.0669
50%      0.3617
max      0.5590
Name: out-of-sample Sharpe, dtype: float64
Share of splits with a positive out-of-sample Sharpe: 0.933
```

Across 15 purged splits, the out-of-sample Sharpe ratio averaged 0.31 and was positive in 14 of 15. One number from one backtest could be luck. Fourteen positive results from fifteen different splits of the data are harder to dismiss.

## Candidate A over six decades

Candidate A's idea, that profitable companies earn more, was published by Novy-Marx in 2013. The French library's profitability portfolios start in July 1963. That allows a test before publication and after it. Run Step 5. The output is similar to the following:

```
1963-2012 (before Novy-Marx 2013)
                estimate  t_stat  ci_low  ci_high
top quintile      0.0138  2.1006  0.0009   0.0267
high minus low   -0.0107 -0.6310 -0.0439   0.0225

2013-2025 (after)
                estimate  t_stat  ci_low  ci_high
top quintile      0.0137  1.2665 -0.0075   0.0349
high minus low    0.0456  1.5664 -0.0115   0.1027
```

The rows are CAPM alphas. Over 50 years before publication, the most profitable quintile beat the market by 1.38% a year, with a t-statistic of 2.10. After publication it beat it by about the same, 1.37%, with too few years to be significant. The paper premium looks real and stable.

But Session 11 showed that the fund an investor could buy, QUAL, delivered none of it from 2015 to 2025.

## Update with a prior, and decide

To combine each estimate with the skeptical prior, run Step 6. For Candidate A, the estimate is QUAL's information ratio against the market: its alpha divided by its tracking error. The output is similar to the following:

```
                              posterior mean  posterior sd  weight on data  P(true Sharpe > 0)
B, 2016-2025                          0.1112        0.2681          0.7126              0.6608
B, 2007-2025                          0.4075        0.2093          0.8248              0.9743
A as QUAL, information ratio         -0.0179        0.2584          0.7328              0.4723
```

Apply the rule, one candidate at a time.

**Candidate B, the trend sleeve, passes.**

1. Its edge was positive before its design window, with a Sharpe ratio of 1.02.
2. Walk-forward selection earned a positive Sharpe ratio of 0.30 out of sample, and 14 of 15 purged splits were positive.
3. On all the data, 2007 to 2025, the posterior probability of a positive true Sharpe ratio is 0.97, above 0.8.

On the design window alone it would have failed condition 3, at 0.66. The decision uses all the data, as the rule says. Candidate B enters the shortlist with its 12-month lookback fixed, because Session 12 and Step 3 both showed that tuning the lookback adds nothing.

**Candidate A, the quality tilt, fails.**

1. Its edge was positive before publication: 1.38% a year over the market, with a t-statistic of 2.10.
2. The fund you could have bought earned an alpha of −0.09% a year.
3. The posterior probability of a positive information ratio for that fund is 0.47.

The premium may be real in the paper portfolio. It did not reach an investor at a cost this workshop can pay. Candidate A is rejected as an edge. Session 19 can still consider profitability as a factor exposure, judged by what it does to the portfolio's risk.

Record both decisions in your journal, with the numbers that decided them. The shortlist entering Module IV holds one candidate, B, beside the original SPY position. Holding only SPY would also have been a valid outcome.

## Exercises

1. Change the rule's threshold in condition 3 from 0.8 to 0.95. Would Candidate B still pass? Write the answer before you check.
2. Rerun Step 4 with 8 folds and 3 test folds. How many splits are there, and does the share of positive results change?
3. Use `win_rate_posterior` on Candidate B's monthly returns from 2007 to 2025: count the positive and negative months. What is the posterior win rate, and its interval?
4. Repeat Step 5 for the investment sort. Does the low-investment quintile show the same pattern before and after its factor was published in 2015?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 13: out-of-sample tests, purged CV, posteriors and verdicts"
```

## Check your understanding

1. Why must the decision rule be written before the tests run?

    <details><summary>Answer</summary>

    Afterward, a rule can always be chosen to admit or reject whatever the results favor. That turns the test into a description of the results. Writing the rule first makes the test capable of failing.

    </details>

1. Walk-forward selection gave a Sharpe ratio of 0.30 and the fixed 12-month rule gave 0.39 on the same months. What does that say about tuning the lookback?

    <details><summary>Answer</summary>

    Choosing the lookback from recent performance did worse than not choosing at all. The in-sample ranking of lookbacks did not persist, which is what Session 12's PBO of 0.75 predicted.

    </details>

1. With a prior standard deviation of 0.5 and a standard error of 0.5, how much weight does the data get?

    <details><summary>Answer</summary>

    0.25 / (0.25 + 0.25) = 0.5. The posterior mean is halfway between the prior mean and the estimate.

    </details>

## Summary

- The decision rule was written before the tests: positive out of sample, positive without hindsight in parameters, and a posterior probability of a positive edge of at least 0.8.
- Candidate B had a Sharpe ratio of 1.02 before its design window, 0.30 under walk-forward selection, and was positive in 14 of 15 purged splits. Its posterior probability of a positive edge is 0.97. It passes.
- Candidate A's paper premium was 1.38% a year over 50 years, but the fund an investor could buy had a posterior probability of 0.47. It fails.
- The shortlist for Module IV is SPY plus Candidate B.

## Next session

In Session 14, you audit someone else's strategy. A fictional repository claims a Sharpe ratio above 6. You reproduce its number, run the audit checklist and three tests that need no trust, and find what is left.
