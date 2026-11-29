# Session 9: Cointegration and pairs

In this session, you test Candidate D: a pairs trade between Eli Lilly and Novo Nordisk, the two leading makers of diabetes and obesity drugs. A pairs trade buys one and sells the other when their prices drift apart, betting that the gap closes. That bet needs a property stronger than correlation, called cointegration. You learn to test for it with statsmodels, measure how fast a gap closes, and let a Kalman filter estimate a hedge ratio that drifts.

The question for the account: *do these two prices move together closely enough that the gap between them comes back?*

## Objectives

- Explain why highly correlated prices can drift apart permanently.
- Test for cointegration with the Engle–Granger and Johansen tests.
- Measure how fast a spread reverts, and report a half-life only after a test rejects a unit root.
- Calibrate the tests on pairs that are never cointegrated.
- Estimate a time-varying hedge ratio with a Kalman filter in pykalman.
- Decide whether Candidate D goes to validation.

## Before you begin

- Complete Session 8.
- Allow about 2 hours.
- You create `edgelab/pairs.py`.
- The notebook is `notebooks/s09_pairs.py`.

## Correlated is not cointegrated

Two prices that both trend upward are highly correlated, whatever they are. Their correlation measures that they rose together, not that they stay together. Regressing one trending series on another produces a high R-squared even when the two are unrelated, which Clive Granger and Paul Newbold (1974) called a spurious regression.

A pairs trade needs the gap itself to be stable. Two prices are **cointegrated** if some combination of them, the **spread** y − β·x, is stationary. A stationary series has a fixed mean and variance, and its deviations come back. Cointegration is about the levels of the prices, not about their daily returns.

The opposite of stationary, for these tests, is a **unit root**. A series with a unit root keeps every shock forever: it wanders like a random walk and has no mean to return to. A cointegration test asks whether the spread has a unit root. Its null hypothesis is that it does, so a small p-value is evidence that the spread reverts.

β is the **hedge ratio**. This session uses log prices, so β is a ratio of dollar exposures: hold β dollars of x against each dollar of y. As prices move, the dollar amounts drift apart, and keeping the ratio requires rebalancing.

Robert Engle and Clive Granger (1987) gave the first test, in two steps:

1. Regress y on x to estimate β.
1. Test whether the residual spread is stationary.

Søren Johansen's test (1988) treats both prices symmetrically and counts how many cointegrating relations exist. With two prices, the answer is 0 or 1. For each candidate count r, its **trace statistic** measures how much better the data fit with more than r relations. A trace above its critical value rejects "at most r relations".

The second step of Engle–Granger has a trap. The hedge ratio was fitted to make the spread as small as possible, so the spread looks more stationary than it is. A plain augmented Dickey–Fuller (ADF) test of it rejects too often. statsmodels' `coint` uses critical values that allow for the fitting, and `engle_granger` reports its p-value. Keep the plain ADF test for a series you did not fit: a price, a return, or a spread whose hedge ratio was fixed in advance.

## Write the module

Create `edgelab/pairs.py`:

```python
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller, coint
from statsmodels.tsa.vector_ar.vecm import coint_johansen


def engle_granger(y, x):
    t_stat, pvalue, _ = coint(y, x)
    fit = sm.OLS(y, sm.add_constant(x)).fit()
    return {"t_stat": float(t_stat), "pvalue": float(pvalue),
            "hedge_ratio": float(fit.params.iloc[1]), "intercept": float(fit.params.iloc[0])}


def johansen(prices, lags=1):
    res = coint_johansen(prices, det_order=0, k_ar_diff=lags)
    return pd.DataFrame({"trace": res.lr1, "crit_95": res.cvt[:, 1],
                         "reject": res.lr1 > res.cvt[:, 1]},
                        index=[f"r <= {i}" for i in range(prices.shape[1])])


def reversion(spread):
    s = spread.dropna()
    fit = sm.OLS(s.diff().iloc[1:], sm.add_constant(s.shift(1).iloc[1:])).fit()
    b = float(fit.params.iloc[1])
    life = float(-np.log(2) / np.log(1 + b)) if -1 < b < 0 else float("inf")
    return {"b": b, "t_stat": float(fit.tvalues.iloc[1]), "half_life": life}


def adf_pvalue(series):
    return float(adfuller(series.dropna())[1])
```

`reversion` regresses each day's change in the spread on the previous day's level: Δs_t = a + b·s_(t−1) + e. If b is negative, the spread is pulled back toward its mean, and a deviation halves in −ln 2 / ln(1 + b) days, the **half-life**. If b is zero or positive, nothing pulls it back, and the function returns infinity.

The t-statistic of b is the Dickey–Fuller statistic. Under a unit root it does not follow the normal distribution, so −1.96 is the wrong yardstick: the 5% critical value for a spread with a fitted hedge ratio is about −3.3. A half-life means something only after a test rejects a unit root. Without that, a negative b is just noise.

Add a function to `edgelab/pairs.py` that runs the tests on pairs of independent random walks, which are never cointegrated. It shows what the tests report when there is nothing to find:

```python
def random_walk_pairs(n, trials=200, seed=0):
    rng = np.random.default_rng(seed)
    coint_rejects, adf_rejects, lives = 0, 0, []
    for _ in range(trials):
        y = pd.Series(np.cumsum(rng.normal(0, 0.01, n)))
        x = pd.Series(np.cumsum(rng.normal(0, 0.01, n)))
        eg = engle_granger(y, x)
        spread = y - eg["hedge_ratio"] * x
        coint_rejects += eg["pvalue"] < 0.05
        adf_rejects += adf_pvalue(spread) < 0.05
        lives.append(reversion(spread)["half_life"])
    lives = np.array(lives)
    finite = lives[np.isfinite(lives)]
    return {"trials": trials, "coint rejects at 5%": coint_rejects / trials,
            "plain ADF rejects at 5%": adf_rejects / trials,
            "finite half-life": len(finite) / trials,
            "median finite half-life": float(np.median(finite))}
```

Next, the Kalman filter. This part is an optional deep dive: the verdict on Candidate D does not depend on it. A fixed hedge ratio assumes the relation never changes. A **Kalman filter** treats the hedge ratio and intercept as hidden states that drift a little each day. It updates its estimate of them as each new pair of prices arrives. Its estimate for a day uses that day's prices, and nothing later. A trading signal for a day must therefore use the previous day's estimate. Add it to `edgelab/pairs.py`:

```python
def kalman_hedge_ratio(y, x, delta=1e-5):
    from pykalman import KalmanFilter

    obs = np.vstack([x.to_numpy(), np.ones(len(x))]).T[:, np.newaxis, :]
    kf = KalmanFilter(n_dim_obs=1, n_dim_state=2,
                      initial_state_mean=np.zeros(2), initial_state_covariance=np.eye(2),
                      transition_matrices=np.eye(2),
                      transition_covariance=delta / (1 - delta) * np.eye(2),
                      observation_matrices=obs, observation_covariance=1.0)
    means, _ = kf.filter(y.to_numpy())
    return pd.DataFrame(means, index=y.index, columns=["hedge_ratio", "intercept"])
```

The model's observation equation is y_t = β_t·x_t + α_t + noise, written as a one-row matrix [x_t, 1] for each day. The noise variance is fixed at 1. `delta` sets the variance of each day's step in the hedge ratio and intercept, relative to that noise. Only the ratio matters to the estimates. A larger `delta` tracks changes faster and is noisier.

The initial state covariance is the identity matrix: at the start, the filter is unsure of both the hedge ratio and the intercept, and their errors are unrelated. The first version used a matrix of ones. That matrix is singular: it told the filter the two errors were perfectly correlated, so it could not separate them.

## Check the tools on pairs you understand

Before testing Lilly and Novo Nordisk, test the tools on two simulated pairs. In the first, y equals 2x + 5 plus a stationary noise term, so it is cointegrated with a hedge ratio of 2. In the second, y and x are independent random walks. To run the tests, run:

```bash
pytest tests/test_pairs.py
```

The tests require that:

- Engle–Granger finds the first pair (p < 0.01) and recovers its hedge ratio of 2 within 0.02.
- Engle–Granger does not find the second pair (p > 0.05).
- Johansen counts exactly one relation in the first pair.
- The half-life of an AR(1) process with coefficient 0.9 is ln 2 / −ln 0.9 = 6.6 periods, within 10%.
- On independent random walks, `coint` rejects close to 5% of the time, and a plain ADF test of the fitted spread rejects more often.
- The Kalman filter's hedge ratio settles near 2.

Tests on data with a known answer tell you the tools work. They also tell you what a positive result looks like, so you can recognize a negative one.

## Test the real pair

To compare correlation and growth, run Step 1. The output is similar to the following:

```
correlation of daily returns    0.4071
correlation of log prices       0.9418
LLY growth                     17.6977
NVO growth                      2.0066
```

The log prices have a correlation of 0.94, which looks like a close pair. It is the spurious kind. Both prices rose over the decade, so their levels moved together, but Lilly grew 1,770% and Novo Nordisk 201%. Their daily returns have a correlation of only 0.41.

Before you run Step 2, write in your journal whether you expect the two prices to be cointegrated. To test for cointegration over the whole period and in each half, run Step 2. The output is similar to the following:

```
           t_stat  pvalue  hedge_ratio  intercept
2015-2025 -0.2008  0.9800       1.3938     0.2649
2015-2019 -0.7637  0.9393       0.4743     2.9305
2020-2025  0.6707  0.9935       1.2091     1.0607

        trace  crit_95  reject
r <= 0 3.0696  15.4943   False
r <= 1 0.0335   3.8415   False
```

No test finds cointegration. The Engle–Granger p-values are 0.98, 0.94 and 0.99, far from any threshold. The Johansen trace statistic for "at most 0 relations" is 3.07, against a 95% critical value of 15.49. So the test cannot reject that there is no relation at all. The estimated hedge ratio changes from 0.47 in the first half to 1.21 in the second. A relation that cannot keep its own ratio steady is not one to trade.

To read the spread built from the full-period hedge ratio, run Step 3. The output is similar to the following:

```
Engle-Granger p-value       0.9800
b                          -0.0003
t-statistic of b           -0.1993
half-life (days)        2,209.3140
spread mean, 2015-2019    0.1980
spread mean, 2020-2025    0.3208
spread sd, whole period   0.3137
```

The coefficient b is slightly negative, so `reversion` returns a finite half-life of 2,209 trading days. Do not read it. The t-statistic of b is −0.20, nowhere near the critical value of about −3.3, and the Engle–Granger p-value is 0.98. The test cannot reject a unit root, so the spread has no measured mean to revert to. The mean of the spread also shifted between the two halves, by 0.12 in log terms.

To see what the same tests report when there is certainly nothing to find, run Step 4. It simulates 200 pairs of independent random walks, each as long as the real sample. The output is similar to the following:

```
trials                    200.0000
coint rejects at 5%         0.0650
plain ADF rejects at 5%     0.1450
finite half-life            0.9950
median finite half-life   246.7358
```

Three lessons follow:

- `coint` rejected in 6.5% of the pairs, close to the 5% it promises.
- A plain ADF test of the fitted spread rejected in 14.5%, nearly three times as often. That is the trap of testing a spread whose hedge ratio was fitted.
- A finite half-life appeared in 99.5% of pairs that never revert, with a median of 247 days. A half-life on its own is not evidence of anything. Lilly and Novo Nordisk's 2,209 days is slower than most of these random walks.

To see how a Kalman filter tracks the relation, run Step 5. The output is similar to the following:

```
date
2015   1.1277
2016   0.8223
2017   0.6612
2018   0.6687
2019   0.6963
2020   0.7546
2021   0.8257
2022   0.8834
2023   0.8924
2024   0.9434
2025   0.9467
Name: hedge ratio at year end, dtype: float64
```

The filter's hedge ratio falls from 1.13 to 0.66 by 2017, then climbs back to 0.95. A time-varying hedge can follow a relation that changes slowly. It cannot create a relation that is not there, and the tests in Step 2 say there is none.

## The verdict on Candidate D

Candidate D's hypothesis was that the spread between Lilly and Novo Nordisk is cointegrated and reverts. No test rejects a unit root in the spread, in any window, so the data give the premise no support. Candidate D is rejected here, before validation. Session 13 tests strategies whose premise holds, to see whether their edge does.

This is a result, not a failure of the session. The two companies sell similar drugs into the same markets, which is a good reason to expect their prices to move together. The data say that over this decade, the market priced their fortunes very differently. A story about why two prices should be linked is a hypothesis, and this one did not survive its first test.

Record the decision in your journal, with the p-values. Session 12 counts every hypothesis you tested, including this one.

## Exercises

1. Test the pair on weekly prices instead of daily. Do any of the results change?
2. Find a pair that is more plausible: two share classes of the same company, such as GOOGL and GOOG. Run Steps 2 and 3 on it. Does `coint` reject a unit root? If it does, what half-life do you find?
3. Change `delta` in the Kalman filter to 1e-3 and to 1e-7. How do the year-end hedge ratios change, and which setting would you trade?
4. Use `adf_pvalue` on Lilly's log price alone, and on its daily returns. Which is stationary, and why does that matter for Session 3's regressions?

## Commit your work

```bash
git add edgelab tests notebooks research
git commit -m "Session 9: cointegration tests; Candidate D rejected"
```

## Check your understanding

1. Lilly's and Novo Nordisk's log prices have a correlation of 0.94, but they are not cointegrated. How?

    <details><summary>Answer</summary>

    Both trended upward, so their levels moved together, which is spurious correlation. Cointegration needs a stationary spread, and their spread drifted.

    </details>

1. `reversion` returned a half-life of 2,209 trading days for the spread. Why not use it?

    <details><summary>Answer</summary>

    Because no test rejected a unit root: the t-statistic of b was −0.20 and the Engle–Granger p-value 0.98. On pairs of independent random walks, the same function found a finite half-life 99.5% of the time. A half-life means something only after a unit root is rejected.

    </details>

1. Can a Kalman filter make a pairs trade work on a pair that is not cointegrated?

    <details><summary>Answer</summary>

    No. It can track a relation that changes slowly. It cannot create a relation that is not there.

    </details>

## Summary

- Correlation of prices is not cointegration. Lilly and Novo Nordisk's log prices had a correlation of 0.94, and their daily returns 0.41.
- No test found cointegration: Engle–Granger p-values of 0.98, 0.94 and 0.99, and a Johansen trace of 3.07 against a critical value of 15.49.
- The spread's t-statistic of b was −0.20, so its half-life of 2,209 trading days means nothing. On independent random walks, a finite half-life appeared 99.5% of the time.
- On a spread with a fitted hedge ratio, a plain ADF test rejected 14.5% of random-walk pairs at 5%, and `coint` 6.5%. Use `coint`.
- The Kalman filter's hedge ratio moved between 0.66 and 1.13.
- Candidate D is rejected at its premise. Module II ends with Candidates A and B going to validation, and C and D rejected.

## Module II checkpoint

Module II produced four candidates. Before Module III tests anything, write them down in one form, so that no result can change what they claimed. Create `research/candidates.md` with this table:

| Candidate | Hypothesis | Data, and when it was public | Benchmarks | Rejected if |
|---|---|---|---|---|
| A. Quality tilt | The most profitable quintile of US stocks earns more than its market exposure explains | French operating-profitability quintiles, formed each June from accounts public for months | SPY; the CAPM and five-factor models | Its CAPM alpha is not positive outside 2015 to 2025 or in the fund an investor could buy, or the posterior probability that the fund's alpha is positive after fees is below 0.8 |
| B. Trend sleeve | Twelve-month time-series momentum across five ETFs earns a premium over cash, beats its passive twin, and loses less in sell-offs | Daily adjusted closes, public at each close; the French risk-free rate | Cash; the passive twin | Its alpha over the passive twin is not positive before 2015 or under walk-forward selection, or the posterior probability that its edge over the twin is positive, from 2007 to 2025 after costs, is below 0.8 |
| C. Sector reversal | Last week's laggards among nine sector ETFs beat last week's leaders | Daily adjusted closes, public at each close | Zero, for a zero-cost long-short portfolio | It loses money before costs: rejected in Session 8 |
| D. LLY–NVO pair | The spread between Lilly's and Novo Nordisk's log prices reverts | Daily adjusted closes, public at each close | Zero, for a zero-cost spread | No test rejects a unit root: rejected in Session 9 |

Then add one new hypothesis of your own, in the same form:

- the hypothesis, in one sentence;
- the data that tests it, and whether that data was public on each date it is used;
- the benchmark it must beat;
- the result that would reject it.

Commit the file before you test anything. Module III tests your hypothesis with the same tools it applies to the workshop's candidates.

## Next session

Module III begins: confirming an edge. In Session 10, you ask whether your data existed on the day a backtest used it. You run a survivorship experiment, and see how corporate actions and restated accounts can create returns that no one could have earned.
