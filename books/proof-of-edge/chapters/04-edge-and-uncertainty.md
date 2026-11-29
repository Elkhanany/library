# Session 4: Edge, expectancy and uncertainty

In this session, you put numbers on how sure you can be. You compute the expected value of a trade after costs. You measure the standard error of SPY's Sharpe ratio two ways: with a formula, and with arch's bootstrap. You compute how many years of returns Eli Lilly's alpha would need to be proven. Then you see how that changes if Lilly was one of many stocks you looked at. Then you see the best Sharpe ratio that 200 strategies with no edge produce.

The question for the account: *before any candidate enters the portfolio, how much evidence would it need?*

## Objectives

- Compute expected value per trade and the break-even win rate, after costs.
- Compute a Sharpe ratio, its standard error, and its t-statistic.
- Bootstrap a confidence interval for a Sharpe ratio with arch.
- Compute the years of data an alpha needs before its interval clears zero, and with what probability.
- Correct for the number of strategies tried, with the Bonferroni rule.

## Before you begin

- Complete Session 3.
- Allow about 2 hours.
- You create `edgelab/stats.py`.
- The notebook is `notebooks/s04_edge.py`.

## Expected value comes before everything

An **edge** is a positive expected value per trade, after costs, with a reason to persist. The expected value of a trade with a win rate p, an average win W and an average loss L is:

EV = p·W − (1 − p)·L − c

where c is the cost per trade. Setting EV to zero gives the **break-even win rate**, p* = (L + c)/(W + L). A strategy is worth testing only if its win rate is plausibly above p*.

Create `edgelab/stats.py` and start it with these two functions:

```python
import numpy as np
import pandas as pd
from arch.bootstrap import StationaryBootstrap
from scipy import stats as st

from .simulate import block_size


def expected_value(p_win, avg_win, avg_loss, cost=0.0):
    return p_win * avg_win - (1 - p_win) * avg_loss - cost


def breakeven_win_rate(avg_win, avg_loss, cost=0.0):
    return (avg_loss + cost) / (avg_win + avg_loss)
```

To compare two familiar trade shapes, run Step 1 of the notebook. An iron condor that wins 90% of the time collects 1 unit and risks 9.5. A trend trade that wins 35% of the time makes 3 units and risks 1. The output is similar to the following:

```
             p_win  avg_win  avg_loss      EV  EV after 0.10 cost  break-even win rate
iron condor 0.9000   1.0000    9.5000 -0.0500             -0.1500               0.9048
trend trade 0.3500   3.0000    1.0000  0.4000              0.3000               0.2500
```

The condor wins nine trades in ten and still loses money: it needs a win rate of 90.48% to break even. A cost of 0.10 a trade triples its loss. The trend trade loses two trades in three and earns 0.40 a trade, because its wins are three times its losses.

A win rate alone says nothing about edge. Read it only next to the payoff ratio and the cost.

## The Sharpe ratio and its standard error

The **Sharpe ratio** is the mean excess return divided by its standard deviation, scaled to a year:

SR = (mean(r − rf) / sd(r − rf)) × √252

It is the per-period signal-to-noise ratio, a standardized effect size. Its t-statistic is the per-period Sharpe ratio times √n, where n is the number of periods. That equals the annual Sharpe ratio times √years. So a Sharpe ratio of 0.5 needs 16 years of data to reach a t-statistic of 2.

An estimated Sharpe ratio has a standard error. For returns that are independent but may be skewed or fat-tailed, Elmar Mertens (2002) gives:

Var(SR) = (1 + SR²/2 − skew·SR + (kurtosis − 3)/4·SR²) / n

on per-period values. Negative skew and fat tails both widen it. The formula still assumes no autocorrelation. The stationary bootstrap from Session 2 drops that assumption too: it resamples blocks of real days and recomputes the Sharpe ratio thousands of times.

Add these functions to `edgelab/stats.py`:

```python
def _excess(returns, rf=0.0):
    if isinstance(rf, pd.Series):
        rf = rf.reindex(returns.index).fillna(0.0)
    return (returns - rf).dropna()


def sharpe(returns, rf=0.0, periods=252):
    ex = _excess(returns, rf)
    return float(ex.mean() / ex.std(ddof=1) * np.sqrt(periods))


def sharpe_standard_error(returns, rf=0.0, periods=252):
    ex = _excess(returns, rf)
    n = len(ex)
    sr = ex.mean() / ex.std(ddof=1)
    skew = st.skew(ex)
    kurt = st.kurtosis(ex, fisher=False)
    var = (1 + 0.5 * sr ** 2 - skew * sr + (kurt - 3) / 4 * sr ** 2) / n
    return float(np.sqrt(var * periods))


def sharpe_t_stat(returns, rf=0.0):
    ex = _excess(returns, rf)
    return float(ex.mean() / ex.std(ddof=1) * np.sqrt(len(ex)))


def bootstrap_sharpe(returns, rf=0.0, periods=252, reps=2000, seed=None, block=None):
    ex = _excess(returns, rf)
    bs = StationaryBootstrap(block or block_size(ex), ex.to_numpy(), seed=seed)

    def sr(x):
        return x.mean() / x.std(ddof=1) * np.sqrt(periods)

    draws = bs.apply(sr, reps).ravel()
    low, high = np.percentile(draws, [2.5, 97.5])
    return {"sharpe": float(sr(ex.to_numpy())), "se": float(draws.std(ddof=1)),
            "ci_low": float(low), "ci_high": float(high)}
```

To test the module, run:

```bash
pytest tests/test_stats.py
```

Read `test_standard_error_covers_truth`. It simulates 300 four-year return series with a true Sharpe ratio of exactly 1. For each, it builds an interval of ±1.96 standard errors and counts how often the interval contains 1. A correct 95% interval contains the truth about 95% of the time, and the test requires between 90% and 99%. This is a **coverage test**, the most direct check that an uncertainty estimate means what it says.

## Measure SPY's Sharpe ratio

To measure the account's Sharpe ratio with the French risk-free rate, run Step 2:

```python
ff = data.load_factors()
spy = R.simple_returns(data.load_prices("SPY")["adj_close"])
rf = ff["rf"]
print(pd.Series({
    "Sharpe": S.sharpe(spy, rf),
    "standard error (Mertens)": S.sharpe_standard_error(spy, rf),
    "t-statistic": S.sharpe_t_stat(spy, rf),
    "years of data": len(spy) / 252,
}))
print(pd.Series(S.bootstrap_sharpe(spy, rf, reps=2000, seed=7)))
```

The output is similar to the following:

```
Sharpe                      0.6866
standard error (Mertens)    0.3051
t-statistic                 2.2743
years of data              10.9722
sharpe    0.6866
se        0.2817
ci_low    0.1769
ci_high   1.2705
```

Over nearly 11 years, SPY earned a Sharpe ratio of 0.69, with a t-statistic of 2.27. The two methods give similar standard errors, 0.31 and 0.28. The bootstrap's 95% interval runs from 0.18 to 1.27.

So even the equity premium, the best-documented premium in finance, is only about 2 standard errors from zero after 11 years. Any candidate that claims a Sharpe ratio of 0.69 from a shorter backtest is claiming more certainty than the market index itself can show.

## How long to prove an alpha

Session 3 found an alpha for Lilly of 19.35% a year. The volatility of what the factors leave unexplained is the **tracking error**, and alpha divided by tracking error is the **information ratio**. That is the definition Grinold and Kahn use. Many investors define tracking error differently: as the volatility of the return minus a benchmark's return, such as Lilly's return minus SPY's. Both are in use, so always say which one a number means. Step 3 computes both.

The t-statistic of an alpha after T years is the information ratio times √T. Setting it equal to the bar z and solving for T gives:

T = (z × tracking error / alpha)²

with z = 1.96 for one test. Read that number carefully. It is the point where the *expected* t-statistic just reaches z. If the alpha is real, half of all samples of that length would still fall short. A study designed to find a real effect usually asks for 80% power: an 80% chance of clearing the bar. That adds the normal quantile of the power, z_0.8 = 0.84, to the bar:

T = ((z + z_power) × tracking error / alpha)²

Clinical trials are sized the same way. At 80% power, the years roughly double. Add these two functions to `edgelab/stats.py`:

```python
def bonferroni_z(n_tests, level=0.05):
    return float(st.norm.ppf(1 - level / (2 * n_tests)))


def years_to_prove(alpha, tracking_error, z=1.96, power=0.5):
    return ((z + st.norm.ppf(power)) * tracking_error / alpha) ** 2
```

`test_years_to_prove_has_the_power_it_claims` checks the formula by simulation. It draws 2,000 samples of the computed length for a true information ratio of 1, and counts how many clear z = 1.96. The share must match the power: 50% at the default, 80% at `power=0.8`.

The **Bonferroni correction** divides the significance level by the number of tests. If you looked at 20 stocks and kept the best, each needs p < 0.0025 instead of p < 0.05. The critical z rises from 1.96 to 3.02.

Before you run the next step, write in your journal how many years you expect Lilly's alpha to need. To apply both functions to Lilly, run Step 3. It measures Lilly's edge two ways: as the six-factor alpha with the residual's volatility, and as its return minus SPY's with that difference's volatility. The output is similar to the following:

```
                            six-factor alpha  return minus SPY
edge (annual)                         0.1935            0.1672
tracking error                        0.2609            0.2705
information ratio                     0.7416            0.6181
years, 1 test                         6.9855           10.0544
years, 1 test, 80% power             14.2727           20.5429
years, 20 tests                      16.6212           23.9231
years, 20 tests, 80% power           27.1630           39.0961
Years in the sample: 10.97
```

Lilly's information ratio against the six factors was 0.74, which is very high. If Lilly were the only stock anyone examined, 7 years would bring the expected t-statistic to 1.96, and the sample has 11. That is the 50% point. A real alpha of that size would clear the bar in 80% of 14.3-year samples. If Lilly were the best of 20 stocks examined, the bar would be 16.6 years at 50% power and 27.2 years at 80%.

Measured against SPY, Lilly's edge was 16.72% a year with a tracking error of 27.05%. That information ratio of 0.62 needs 10.1 years at 50% power. The two definitions answer different questions, and neither is wrong. The six-factor alpha asks what Lilly earned beyond factor exposures you could buy. The return over SPY asks whether holding Lilly beat holding the account.

The honest number of tests is not 1. The workshop chose Lilly after its decade was known, from among thousands of stocks that could have been chosen. Lilly's alpha is a fact about the past. It is not evidence that Lilly, or a rule that would have picked Lilly, has an edge going forward. That distinction is what Module III of the workshop is built to test.

## The best of 200 strategies with no edge

Run Step 4. It simulates 200 strategies with daily returns of mean zero and 1% daily volatility, over 5 years, and computes each one's Sharpe ratio. The output is similar to the following:

```
best Sharpe of 200    1.2520
median               -0.1137
share above 0.5       0.1250
```

None of these strategies has an edge. The best of them still shows a Sharpe ratio of 1.25 over 5 years, and one in eight shows more than 0.5. If you test 200 rules and report the best, a Sharpe ratio of 1.25 is what luck alone delivers.

The standard error of a 5-year Sharpe ratio is about 1/√5 = 0.45. The expected best of 200 independent draws is about 2.7 standard errors above zero, which is 1.2. Session 12 turns that arithmetic into the deflated Sharpe ratio. It then adds formal tests from arch: Hansen's test for superior predictive ability and the Romano–Wolf stepdown.

## Exercises

1. Find the win rate at which the iron condor breaks even after a cost of 0.10 a trade. How much would its average loss have to shrink for it to earn 0.10 a trade at a 90% win rate?
2. Compute the Sharpe ratio, standard error and bootstrap interval for XBI. Is its Sharpe ratio distinguishable from SPY's?
3. Rerun Step 4 with 20 strategies and with 2,000. Plot the best Sharpe ratio against the number of strategies. What shape does the curve have?
4. Set the true mean in Step 4 so that every strategy has a Sharpe ratio of 0.3. Does the best of 200 still look much better than the truth?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 4: expected value, Sharpe uncertainty and the cost of searching"
```

## Check your understanding

1. An iron condor wins 90% of its trades, making 1 unit and losing 9.5. Does it have an edge?

    <details><summary>Answer</summary>

    No. Its expected value is 0.9 × 1 − 0.1 × 9.5 = −0.05 a trade, and it needs a win rate of 90.48% to break even.

    </details>

1. A strategy's annual Sharpe ratio is 0.5. How many years of data does it need for a t-statistic of 2?

    <details><summary>Answer</summary>

    t = Sharpe × √years, so years = (2 / 0.5)² = 16.

    </details>

1. Lilly's alpha would be proven in 7 years as a single test, and the sample has 11. Why is that not enough?

    <details><summary>Answer</summary>

    Seven years is only the point where the expected t-statistic reaches 1.96: half of all samples that long would miss. At 80% power it is 14.3 years. More important, Lilly was chosen after its decade was known, from thousands of possible stocks. The honest number of tests is far more than one. Even as the best of 20, it would need 16.6 years at 50% power.

    </details>

## Summary

- A win rate means nothing without the payoff ratio and the cost. A 90% iron condor with a 9.5-to-1 loss ratio loses money.
- SPY's Sharpe ratio over 11 years was 0.69, with a bootstrap interval from 0.18 to 1.27.
- A Sharpe ratio's t-statistic is the annual Sharpe ratio times √years.
- Lilly's six-factor alpha would need 7 years of data as a single test and 16.6 years as the best of 20, at 50% power. At 80% power it would need 14.3 and 27.2 years. Chosen in hindsight, the true number of tests is unknown.
- Tracking error has two definitions in use. Against SPY, Lilly's information ratio was 0.62 instead of 0.74.
- The best of 200 strategies with no edge showed a Sharpe ratio of 1.25 over 5 years.

## Module I checkpoint

Run the whole of Module I on QQQ, the Nasdaq-100 ETF, instead of SPY: the ledger, the growth decomposition, the factor regressions and the Sharpe ratio's uncertainty. Then answer, in your journal:

- Which numbers differ from SPY's, and why?
- Is QQQ's alpha against the five-factor model distinguishable from zero?
- How many years would QQQ's alpha need to be proven, as one test and as the best of 20, at 50% and at 80% power?

Commit the notebook and the journal entry. If you are working with a partner, swap entries and check each other's explanations against the numbers.

## Next session

Module I ends here. You know what the account owns and how uncertain every estimate of it is. In Session 5, Module II begins: where hypotheses come from. You read Eli Lilly's financial statements from SEC filings with edgartools, and trace how revenue becomes cash for shareholders.
