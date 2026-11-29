# Session 14: Auditing a quant repository

In this session, you audit a strategy you did not write. GitHub holds thousands of trading strategies, many with impressive backtests. This session gives you a checklist and three tests that need no trust in the author: the lag test, the shuffle test and a count of the choices made. You apply them to a fictional repository, Rocket Momentum, whose code is in `lab/audit_case/rocket.py`. It is written to look like the real thing, flaws included.

Module III ends here. By its end you can take any backtest, your own or someone else's, and ask the questions that decide whether to believe it.

The question for the account: *if you found this strategy on GitHub, should any of the $100,000 follow it?*

## Objectives

- Reproduce a repository's headline result before judging it.
- Work through an eight-point audit checklist.
- Detect look-ahead bias with a lag test.
- Separate a rule's real effect from its market exposure, its universe and its costs.
- Use a shuffle test that repeats the author's search, and a deflated Sharpe ratio, to judge what is left.

## Before you begin

- Complete Session 13.
- Allow about 2 hours.
- You create `edgelab/audit.py`.
- Read `lab/audit_case/rocket.py` before you start. The notebook is `notebooks/s14_audit.py`.

## The case

Rocket Momentum holds, every day, the five strongest of ten leading stocks, measured by their return over the last five days. Its universe is NVIDIA, Broadcom, AMD, Meta, Tesla, Apple, Microsoft, Amazon, Netflix and Eli Lilly. Its lookback of five days is described as "the best of 1 to 60 days in our backtests". The core of the code is two functions:

```python
def positions(returns, lookback=LOOKBACK):
    momentum = (1 + returns).rolling(lookback).apply(np.prod, raw=True) - 1
    top = momentum.rank(axis=1, ascending=False) <= 5
    return top.astype(float) / 5


def backtest(returns, lookback=LOOKBACK):
    return (positions(returns, lookback) * returns).sum(axis=1)
```

Before you read further, look at those two functions and write in your journal what you think is wrong. Then run the audit and compare.

## Write the audit module

Create `edgelab/audit.py`. It holds the checklist and four helpers. The helpers treat a strategy as a black box that turns returns into positions:

```python
from typing import Callable

import numpy as np
import pandas as pd

CHECKLIST = [
    ("Data", "Where do prices come from, and do they include companies that no longer exist?"),
    ("Timing", "Is every input known before the trade it drives? Are signals lagged before they earn returns?"),
    ("Fills", "At what price is each trade assumed to fill, and could you have traded there?"),
    ("Costs", "Are spreads, commissions, slippage and borrowing charged? At what rate?"),
    ("Choices", "How many parameters were tuned, and how many variants were tried?"),
    ("Sample", "Is there an out-of-sample period that was not used to choose anything?"),
    ("Tests", "Does the repository have tests, and do they pass?"),
    ("Upkeep", "When was it last changed? Do its libraries still install? What is its licence?"),
]


def strategy_returns(position, returns, lag=1):
    held = position.shift(lag) * returns
    if isinstance(held, pd.DataFrame):
        return held.sum(axis=1, min_count=1).dropna()
    return held.dropna()


def annual_sharpe(r, periods=252):
    return float(r.mean() / r.std(ddof=1) * np.sqrt(periods))


def lag_test(position, returns, periods=252):
    return pd.Series({f"lag {k}": annual_sharpe(strategy_returns(position, returns, k), periods)
                      for k in (0, 1, 2)})


def shuffle_test(statistic: Callable, returns, n=200, seed=0):
    rng = np.random.default_rng(seed)
    real = pd.Series(statistic(returns), dtype=float)
    fake = []
    for _ in range(n):
        order = rng.permutation(len(returns))
        shuffled = returns.iloc[order].set_axis(returns.index)
        fake.append(pd.Series(statistic(shuffled), dtype=float))
    fake = pd.DataFrame(fake)
    return pd.DataFrame({"real": real, "shuffled median": fake.median(),
                         "shuffled 95th": fake.quantile(0.95),
                         "p-value": (1 + (fake >= real).sum()) / (n + 1)})
```

The **lag test** recomputes the strategy with its positions applied zero, one and two days after they are decided. A correct backtest uses a lag of one. If a strategy only works at a lag of zero, it is trading on information from the day it trades.

The **shuffle test** reorders whole days at random, many times, and recomputes a statistic of the rule on each shuffle. Shuffling keeps every day's returns, so the market's drift survives, but it destroys any pattern over time. If the rule does no better on real data than on shuffled data, its timing adds nothing.

The statistic is a function you pass in. It turns a frame of returns into one or more named numbers: a rule's Sharpe ratio, its information ratio, or the best information ratio of a whole search. That last case matters. If the author searched 60 lookbacks and reported the best, each shuffle must repeat the search of 60 and keep its best. Otherwise the real data gets the benefit of the search and the shuffles do not. The p-value is (k + 1)/(n + 1), where k of the n shuffles match or beat the real value. The real data counts as one more draw, so p is never zero.

To test the module, run:

```bash
pytest tests/test_audit.py
```

`test_lag_test_exposes_look_ahead` builds a rule whose position is the sign of the same day's return. Its Sharpe ratio is above 10 at lag 0 and near zero at lag 1. The shuffle test's own tests are worth reading too. One random sample of returns with no edge happened to give a Sharpe ratio of 1.32, and a shuffle p-value of 0.049. So `test_shuffle_test_on_a_rule_with_no_edge` checks 20 samples and requires small p-values to be about as rare as chance predicts. A single significant result can be luck. That is the multiple-testing problem again, inside a test. `test_shuffle_test_must_repeat_the_search` picks the best of 10 lookbacks on noise. Tested against shuffles of that one lookback, its p-values average about 0.2, too small. With the search repeated in every shuffle, they average about 0.5, as they should when there is no edge.

## Reproduce the headline

Run Step 1. The output is similar to the following:

```
Sharpe       6.1558
CAGR         4.9034
worst year   2.4380
```

The code reproduces a Sharpe ratio of 6.16, growth of 490% a year, and a worst year of +244%. Numbers like these are not a reason for excitement. They are a reason for suspicion: SPY's Sharpe ratio over the same decade was 0.69.

## Run the checklist

Run Step 2 to print the checklist, then answer each question for `rocket.py`:

- **Data.** Prices from Yahoo, for ten companies that exist today. No company that failed can be in the universe.
- **Timing.** `positions` measures momentum including today's return, and `backtest` multiplies today's positions by today's returns. Nothing is lagged.
- **Fills.** Implicitly at the close, at the same moment the decision is made.
- **Costs.** None.
- **Choices.** The lookback is the best of 60. The universe of ten is another choice, made in hindsight.
- **Sample.** No out-of-sample period.
- **Tests.** None.
- **Upkeep.** Not applicable to a teaching case. For a real repository, check the last commit date, whether its pinned libraries still install, and its licence.

Seven of the eight fail before you run a single test. The eighth does not apply.

## The lag test

Run Step 3. The output is similar to the following:

```
lag 0   6.1558
lag 1   1.4316
lag 2   1.3764
```

At the correct lag of one day, the Sharpe ratio falls from 6.16 to 1.43. Almost all of the headline was look-ahead: holding the stocks that rose today, today. A further day's delay changes little, so what remains is not about speed. Most of it is the universe: ten stocks chosen because they became the market's biggest winners.

## Fix the universe, the timing and the costs

A fair test needs a universe that nobody could have chosen with hindsight. The nine sector ETFs from Session 8 are one. A fair test also needs the right benchmark: the passive alternative of holding all nine equally, not cash. Run Step 4. The output is similar to the following:

```
Sharpe, rule on sector ETFs              0.8620
Sharpe, all nine held equally            0.7333
information ratio before costs           0.3974
information ratio after 5 bps a trade   -0.5749
average daily turnover                   0.3881
```

On sector ETFs, lagged correctly, the rule's Sharpe ratio is 0.86 against 0.73 for holding all nine. Its information ratio against that passive choice is 0.40 before costs. But it trades 39% of its capital every day. At a cost of 5 basis points per dollar traded, the information ratio becomes −0.57. After costs, the rule loses to doing nothing.

## How many lookbacks were tried?

The README says the lookback was the best of 60. Run Step 5, which repeats that search on the sector ETFs and deflates the winner. The output is similar to the following:

```
best lookback                  5.0000
best information ratio         0.3974
median information ratio      -0.1582
deflated Sharpe of the best    0.4994
```

The search finds the same five-day lookback, and the median lookback loses to the passive choice. After 60 trials, the deflated Sharpe ratio of the best is 0.50: no evidence of an edge, even before costs.

## The shuffle test, with the search inside it

Step 5 deflated the search with a formula. The shuffle test can repeat it directly. Rerunning `rocket.positions` 6,000 times would take too long, because its rolling product calls Python once per window. Step 6 first writes a vectorized copy that ranks the same stocks from summed log returns, and checks that the copy gives exactly the same positions. Rewriting a rule for speed is common in research. Proving the rewrite identical is the part people skip.

The statistic in Step 6 reports three numbers for each shuffle: the 5-day rule's Sharpe ratio, its information ratio against holding all nine ETFs, and the best information ratio of all 60 lookbacks. Run Step 6. It takes about 20 seconds. The output is similar to the following:

```
Largest difference from rocket.positions: 0.0
                                real  shuffled median  shuffled 95th  p-value
5-day rule, Sharpe            0.8620           0.6941         0.8140   0.0198
5-day rule, information ratio 0.3974          -0.0237         0.4214   0.1089
best of 60, information ratio 0.3974           0.4069         0.8078   0.5149
```

Read the rows from the top down. Each asks a fairer question than the one before.

- **The Sharpe ratio, against shuffles of one rule.** The shuffled median, 0.69, is what the rule earns from market exposure alone. The real 0.86 beats 99 of 100 shuffles, with a p-value of 0.020. Taken alone, this row would suggest a real pattern.
- **The information ratio, against the passive choice.** Measuring the edge over holding all nine ETFs removes the market exposure. The real 0.40 beats 90 of 100 shuffles: a p-value of 0.11.
- **The best of 60, with the search repeated.** On shuffled data with no pattern at all, the best of 60 lookbacks typically shows an information ratio of 0.41. The real best, 0.40, is ordinary. The p-value is 0.51.

Once the search is counted, the real data look like shuffled data. That agrees with the deflated Sharpe ratio of 0.50 from Step 5. The first row was not wrong. It answered a narrower question than the one that matters: whether a lookback found by searching 60 has an edge over the passive choice.

## The verdict

Rocket Momentum's headline Sharpe ratio of 6.16 came from four sources, and the audit removed each in turn:

1. Look-ahead: 6.16 at a lag of zero, 1.43 at a lag of one.
2. A universe chosen in hindsight: on a neutral universe, the rule's edge over the passive choice was an information ratio of 0.40.
3. A search over 60 lookbacks: the deflated Sharpe ratio of the best was 0.50, and with the search repeated in every shuffle, the shuffle test's p-value was 0.51.
4. No costs: after 5 basis points a trade, the information ratio was −0.57.

None of the $100,000 follows it. Write the audit in your journal. In Session 31, a partner audits your repository with the same checklist.

## Exercises

1. Fix `rocket.py` in your own copy: lag the positions and exclude today's return from momentum. Confirm that your fix reproduces the lag-1 result.
2. Find a public momentum strategy repository on GitHub. Run the checklist on it without running its code. How many of the eight questions can you answer from the README alone?
3. Rerun Step 4 with a cost of 1 basis point. At what cost does the information ratio cross zero?
4. Apply the lag test to Candidate B from Session 8. What does it show, and why is that reassuring?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 14: audit checklist, lag and shuffle tests, Rocket Momentum audited"
```

## Check your understanding

1. A strategy's Sharpe ratio is 5 at a lag of zero and 0.3 at a lag of one. What is the most likely explanation?

    <details><summary>Answer</summary>

    Look-ahead bias: the strategy's positions use information from the same day whose return they earn. A real edge does not depend on acting before the information exists.

    </details>

1. Why does the shuffle test's median Sharpe ratio not come out near zero for a long-only rule?

    <details><summary>Answer</summary>

    Shuffling keeps every day's returns, so the market's upward drift survives. A long-only rule earns that drift whatever the order of days. The shuffled median measures the market exposure, and only the excess over it is evidence of timing skill.

    </details>

1. A pattern is statistically real before costs and unprofitable after them. Is it an edge?

    <details><summary>Answer</summary>

    Not for an investor who pays those costs. An edge is a positive expected value after costs, as Session 4 defined it.

    </details>

## Summary

- The headline Sharpe ratio of 6.16 was reproduced, then taken apart.
- Seven of the eight checklist questions failed on reading the code. The eighth did not apply.
- The lag test cut the Sharpe ratio from 6.16 to 1.43: look-ahead.
- On a neutral universe, the rule's information ratio over the passive choice was 0.40 before costs and −0.57 after 5 basis points a trade.
- The best of 60 lookbacks had a deflated Sharpe ratio of 0.50. With the search repeated in every shuffle, the shuffle test's p-value was 0.51: no evidence of a pattern, even before costs.

## Module III checkpoint

Apply the Session 13 decision rule to your own Module II hypothesis, with every trial you run logged in your registry. Then exchange results with a partner and audit each other's work with the Session 14 checklist, lag test and shuffle test. Record the verdict, the deflated Sharpe ratio and the audit's findings in your journal.

## Next session

Module IV begins: from forecast to portfolio. In Session 15, you start with the asset every portfolio holds and every Sharpe ratio subtracts: cash. You build the Treasury yield curve, measure duration, and set up the account's cash sleeve. Session 16 then turns Candidate B's signal into position sizes.
