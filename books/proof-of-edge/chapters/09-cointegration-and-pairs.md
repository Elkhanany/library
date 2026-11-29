# Session 9: Cointegration and pairs

In this session, you test Candidate D: a pairs trade between Eli Lilly and Novo Nordisk, the two leading makers of diabetes and obesity drugs. A pairs trade buys one and sells the other when their prices drift apart, betting that the gap closes. That bet needs a property stronger than correlation, called cointegration. You learn to test for it with statsmodels, measure how fast a gap closes, and let a Kalman filter estimate a hedge ratio that drifts.

The question for the account: *do these two prices move together closely enough that the gap between them comes back?*

## Objectives

- Explain why highly correlated prices can drift apart permanently.
- Test for cointegration with the Engle–Granger and Johansen tests.
- Estimate the half-life of a spread from an AR(1) regression.
- Estimate a time-varying hedge ratio with a Kalman filter in pykalman.
- Decide whether Candidate D goes to validation.

## Before you begin

- Complete Session 8.
- Allow about 2 hours.
- You create `edgelab/pairs.py`.
- The notebook is `notebooks/s09_pairs.py`.

## Correlated is not cointegrated

Two prices that both trend upward are highly correlated, whatever they are. Their correlation measures that they rose together, not that they stay together. Regressing one trending series on another produces a high R-squared even when the two are unrelated, which Clive Granger and Paul Newbold (1974) called a spurious regression.

A pairs trade needs the gap itself to be stable. Two prices are **cointegrated** if some combination of them, the **spread** y − β·x, is stationary. A stationary series has a fixed mean and variance, and its deviations come back. β is the **hedge ratio**, the amount of x held against each unit of y. Cointegration is about the levels of the prices, not about their daily returns.

Robert Engle and Clive Granger (1987) gave the first test, in two steps:

1. Regress y on x to estimate β.
1. Test whether the residual spread is stationary.

Søren Johansen's test (1988) treats both prices symmetrically and counts how many cointegrating relations exist. With two prices, the answer is 0 or 1.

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


def half_life(spread):
    s = spread.dropna()
    fit = sm.OLS(s.diff().iloc[1:], sm.add_constant(s.shift(1).iloc[1:])).fit()
    b = float(fit.params.iloc[1])
    return float(-np.log(2) / np.log(1 + b)) if -1 < b < 0 else float("inf")


def adf_pvalue(series):
    return float(adfuller(series.dropna())[1])
```

The **half-life** comes from regressing each day's change in the spread on the previous day's level: Δs_t = a + b·s_(t−1) + e. If b is negative, the spread is pulled back toward its mean, and a deviation halves in −ln 2 / ln(1 + b) days. If b is zero or positive, nothing pulls it back, and the function returns infinity.

Next, the Kalman filter. This part is an optional deep dive: the verdict on Candidate D does not depend on it. A fixed hedge ratio assumes the relation never changes. A **Kalman filter** treats the hedge ratio and intercept as hidden states that drift a little each day. It updates its estimate of them as each new pair of prices arrives. It uses only past data at every step, so it is safe to trade on. Add it to `edgelab/pairs.py`:

```python
def kalman_hedge_ratio(y, x, delta=1e-5):
    from pykalman import KalmanFilter

    obs = np.vstack([x.to_numpy(), np.ones(len(x))]).T[:, np.newaxis, :]
    kf = KalmanFilter(n_dim_obs=1, n_dim_state=2,
                      initial_state_mean=np.zeros(2), initial_state_covariance=np.ones((2, 2)),
                      transition_matrices=np.eye(2),
                      transition_covariance=delta / (1 - delta) * np.eye(2),
                      observation_matrices=obs, observation_covariance=1.0)
    means, _ = kf.filter(y.to_numpy())
    return pd.DataFrame(means, index=y.index, columns=["hedge_ratio", "intercept"])
```

`delta` sets how fast the hedge ratio may move. A larger value tracks changes faster and is noisier. The model's observation equation is y_t = β_t·x_t + α_t + noise, written as a one-row matrix [x_t, 1] for each day.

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

To test for cointegration over the whole period and in each half, run Step 2. The output is similar to the following:

```
           t_stat  pvalue  hedge_ratio  intercept
2015-2025 -0.2008  0.9800       1.3938     0.2649
2015-2019 -0.7637  0.9393       0.4743     2.9305
2020-2025  0.6707  0.9935       1.2091     1.0607

        trace  crit_95  reject
r <= 0 3.0696  15.4943   False
r <= 1 0.0335   3.8415   False
```

No test finds cointegration. The Engle–Granger p-values are 0.98, 0.94 and 0.99, far from any threshold. The Johansen trace statistic is 3.07 against a 95% critical value of 15.49, so even "no relation" cannot be rejected. The estimated hedge ratio changes from 0.47 in the first half to 1.21 in the second. A relation that cannot keep its own ratio steady is not one to trade.

To read the spread built from the full-period hedge ratio, run Step 3. The output is similar to the following:

```
ADF p-value of the spread       0.9386
half-life (days)            2,209.3140
spread mean, 2015-2019    0.1980
spread mean, 2020-2025    0.3208
spread sd, whole period   0.3137
```

The augmented Dickey–Fuller test cannot reject a unit root in the spread (p = 0.94). Its estimated half-life is 2,209 trading days, nearly nine years. The mean of the spread shifted between the two halves by 0.12 in log terms. A trader waiting for this gap to close would have waited longer than the whole sample.

To see how a Kalman filter tracks the relation, run Step 4. The output is similar to the following:

```
date
2015   1.0399
2016   1.0898
2017   1.0925
2018   1.1454
2019   1.1443
2020   1.1408
2021   1.1441
2022   1.1810
2023   1.1574
2024   1.1940
2025   1.3796
Name: hedge ratio at year end, dtype: float64
```

The filter's hedge ratio drifts from 1.04 to 1.38, with its largest move in 2025. A time-varying hedge can follow a relation that changes slowly. It cannot create a relation that is not there, and the tests in Step 2 say there is none.

## The verdict on Candidate D

Candidate D's hypothesis was that the spread between Lilly and Novo Nordisk is cointegrated and reverts. Every test rejects the premise, in every window. Candidate D is rejected here, before validation. Session 13 tests strategies whose premise holds, to see whether their edge does.

This is a result, not a failure of the session. The two companies sell similar drugs into the same markets, which is a good reason to expect their prices to move together. The data say that over this decade, the market priced their fortunes very differently. A story about why two prices should be linked is a hypothesis, and this one did not survive its first test.

Record the decision in your journal, with the p-values. Session 12 counts every hypothesis you tested, including this one.

## Exercises

1. Test the pair on weekly prices instead of daily. Do any of the results change?
2. Find a pair that is more plausible: two share classes of the same company, such as GOOGL and GOOG. Run Steps 2 and 3 on it. What half-life do you find?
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

1. What does a half-life of 2,209 trading days mean to a pairs trader?

    <details><summary>Answer</summary>

    A gap would take nearly nine years to halve. There is no reversion on any horizon a trade could wait for.

    </details>

1. Can a Kalman filter make a pairs trade work on a pair that is not cointegrated?

    <details><summary>Answer</summary>

    No. It can track a relation that changes slowly. It cannot create a relation that is not there.

    </details>

## Summary

- Correlation of prices is not cointegration. Lilly and Novo Nordisk's log prices had a correlation of 0.94, and their daily returns 0.41.
- No test found cointegration: Engle–Granger p-values of 0.98, 0.94 and 0.99, and a Johansen trace of 3.07 against a critical value of 15.49.
- The spread's half-life was 2,209 trading days, and the hedge ratio drifted from 1.04 to 1.38.
- Candidate D is rejected at its premise. Module II ends with Candidates A and B going to validation, and C and D rejected.

## Module II checkpoint

Write one new hypothesis of your own, in the form Module II uses:

- the hypothesis, in one sentence;
- the data that tests it, and whether that data was public on each date it is used;
- the benchmark it must beat;
- the result that would reject it.

Commit it to your journal before you test anything. Module III tests it with the same tools it applies to the workshop's candidates.

## Next session

Module III begins: confirming an edge. In Session 10, you ask whether your data existed on the day a backtest used it. You run a survivorship experiment, and see how corporate actions and restated accounts can create returns that no one could have earned.
